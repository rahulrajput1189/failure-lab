from pathlib import Path
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
import json, os, re, socket, subprocess, time, urllib.request, urllib.error, threading
ROOT=Path(__file__).resolve().parents[1]
D=ROOT/'.local/ui-001'
P={}
state={'phase':'idle','result':None}
lock=threading.Lock()
activity=[]
job={'busy':False,'error':None,'action':None}
def note(message):
    activity.append({'time':time.strftime('%H:%M:%S'),'message':message})
    del activity[:-60]
def snapshot():
    return {**state,**job,'activity':list(activity),'services':{n:p.poll() is None for n,p in list(P.items())}}
source=ROOT/'services/orders/main.go'

def request(port,path,body=None):
    req=urllib.request.Request(f'http://127.0.0.1:{port}{path}',data=body,headers={'Content-Type':'application/json'})
    try: r=urllib.request.urlopen(req,timeout=10)
    except urllib.error.HTTPError as e: r=e
    with r: return {'status':r.status,'body':r.read().decode(errors='replace'),'requestId':r.headers.get('X-Request-ID')}

def stop(name):
    p=P.pop(name,None)
    if p and p.poll() is None:
        p.terminate()
        try:p.wait(timeout=5)
        except subprocess.TimeoutExpired:p.kill();p.wait()

def reset():
    for name in list(P):stop(name)
    state.update(phase='idle',result=None)

def build(name,overlay=False):
    note('Building '+name)
    args=['go','build']
    if overlay:args+=['-overlay',str(D/'overlay.json')]
    subprocess.run(args+['-o',str(D/name),f'./services/{name}'],cwd=ROOT,check=True,timeout=180)

def start(name,port,env):
    note('Starting '+name+' on port '+str(port))
    with (D/f'{name}.log').open('a') as log:
        P[name]=subprocess.Popen([str(D/name)],cwd=ROOT,env={**os.environ,**env},stdout=log,stderr=subprocess.STDOUT)
    for _ in range(80):
        if P[name].poll() is not None:raise RuntimeError(f'{name} exited; inspect {D}/{name}.log')
        try:
            if request(port,'/health')['status']==200:
                note(name+' health check passed');return
        except OSError:pass
        time.sleep(.25)
    raise RuntimeError(f'{name} health timeout')

def trigger():
    result=request(18080,'/orders',b'{"user_id":')
    note('POST /orders returned HTTP '+str(result['status']))
    return result

def reload_orders():
    # Build before stopping the current process; compile errors leave it running.
    build('orders',True)
    stop('orders')
    start('orders',18081,{'ORDERS_HTTP_PORT':'18081'})
    state.update(phase='active',result=None)

def scenario_001_action(a):
    if a=='reset':reset();note('Scenario processes stopped');return
    if a=='reproduce':
        if state['phase']!='idle':raise RuntimeError('Reset first')
        for port in (18080,18081):
            with socket.socket() as s:s.bind(('127.0.0.1',port))
        D.mkdir(parents=True,exist_ok=True)
        original=source.read_text()
        pattern=r'if err := json\.NewDecoder\(r\.Body\)\.Decode\(&req\); err != nil \{\s*http\.Error\(w, "invalid JSON", http\.StatusBadRequest\)\s*return\s*\}'
        broken,n=re.subn(pattern,'if err := json.NewDecoder(r.Body).Decode(&req); err != nil {\n\t\tpanic(err)\n\t}',original)
        if n!=1:raise RuntimeError('Expected Orders handler not found; no source modified')
        (D/'orders-main.go').write_text(broken)
        (D/'original.go.txt').write_text(original)
        (D/'overlay.json').write_text(json.dumps({'Replace':{str(source):str(D/'orders-main.go')}}))
        for name in ('orders','gateway'):(D/f'{name}.log').write_text('')
        try:
            build('orders',True);build('gateway')
            start('orders',18081,{'ORDERS_HTTP_PORT':'18081'})
            start('gateway',18080,{'GATEWAY_HTTP_PORT':'18080','ORDERS_SERVICE_URL':'http://127.0.0.1:18081'})
            result=trigger()
            if result['status']!=502:raise RuntimeError(f'Expected 502, got {result}')
            state.update(phase='active',result=result)
        except BaseException:reset();raise
        return
    if state['phase']=='idle':raise RuntimeError('Reproduce first')
    if a=='trigger':state['result']=trigger()
    elif a=='reload':reload_orders()
    elif a=='fix':
        (D/'orders-main.go').write_text((D/'original.go.txt').read_text());reload_orders()
    elif a=='verify':
        results=[trigger() for _ in range(6)]
        healthy=request(18081,'/health')['status']==200
        passed=healthy and all(r['status']==400 and r['body'].strip()=='invalid JSON' for r in results)
        state.update(phase='verified' if passed else 'active',result={'passed':passed,'ordersHealthy':healthy,'responses':results,'scope':'Malformed JSON behavior only; normal order regression test is separate'})
    else:raise RuntimeError('Unknown action')

SCENARIO_HANDLERS = {'001': scenario_001_action}

def action(a, scenario='001'):
    if scenario not in SCENARIO_HANDLERS:
        raise ValueError('Scenario lifecycle not implemented')
    return SCENARIO_HANDLERS[scenario](a)

class Handler(BaseHTTPRequestHandler):
    def send_json(self,data,status=200):
        b=json.dumps(data).encode();self.send_response(status);self.send_header('Content-Type','application/json');self.send_header('Content-Length',str(len(b)));self.end_headers();self.wfile.write(b)
    def do_GET(self):
        if self.path=='/api/catalog':
            data=json.loads((ROOT/'scenarios/catalog.json').read_text());rows=data if isinstance(data,list) else data['scenarios']; self.send_json([{**row,'interactive':str(row['number']).zfill(3) in SCENARIO_HANDLERS} for row in rows])
        elif self.path=='/api/state':self.send_json(snapshot())
        else:self.send_json({'error':'Not found'},404)
    def do_POST(self):
        if self.path!='/api/action':return self.send_json({'error':'Not found'},404)
        if self.headers.get('Origin') not in (None,'http://localhost:5173','http://127.0.0.1:5173'):return self.send_json({'error':'Invalid origin'},403)
        if self.headers.get('Content-Type')!='application/json':return self.send_json({'error':'JSON required'},415)
        try:
            n=int(self.headers.get('Content-Length','0'))
            if not 0<n<=4096:raise ValueError('Invalid request size')
            payload=json.loads(self.rfile.read(n)); a=payload['action']; scenario=str(payload.get('scenario','001'))
            if scenario not in SCENARIO_HANDLERS:raise ValueError('Scenario lifecycle not implemented')
            if a not in ('reproduce','trigger','reload','fix','verify','reset'):raise ValueError('Unknown action')
            if not lock.acquire(blocking=False):return self.send_json({'error':'Action already running'},409)
            job.update(busy=True,error=None,action=a)
            def work():
                try:
                    note('Started '+a);action(a, scenario);note('Finished '+a)
                except Exception as e:
                    job['error']=str(e);note('Error: '+str(e))
                finally:
                    job['busy']=False;lock.release()
            threading.Thread(target=work,daemon=True).start()
            self.send_json(snapshot(),202)
        except Exception as e:self.send_json({'error':str(e)},400)

if __name__=='__main__':
    server=ThreadingHTTPServer(('127.0.0.1',8099),Handler)
    print('FailureLab control API: http://127.0.0.1:8099',flush=True)
    try:server.serve_forever()
    except KeyboardInterrupt:pass
    finally:
        with lock:reset()
        server.server_close()
