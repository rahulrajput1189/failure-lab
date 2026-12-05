from pathlib import Path
import subprocess, sys, time, urllib.request
web=Path(__file__).resolve().parent
root=web.parent
children=[]
try:
    subprocess.run(['docker','compose','-p','failurelab-ui-observability','-f',str(web/'observability/compose.yaml'),'up','-d'],check=True)
    children.append(subprocess.Popen([sys.executable,'-u',str(web/'server.py')],cwd=root))
    for _ in range(50):
        if children[0].poll() is not None: raise RuntimeError('Control API exited')
        try:
            with urllib.request.urlopen('http://127.0.0.1:8099/api/state',timeout=1): break
        except OSError: time.sleep(.2)
    else: raise RuntimeError('Control API not ready')
    children.append(subprocess.Popen(['npm','run','dev'],cwd=web))
    print('Workspace: http://127.0.0.1:5173',flush=True)
    while all(p.poll() is None for p in children): time.sleep(.5)
except KeyboardInterrupt: pass
finally:
    import signal
    for p in reversed(children):
        if p.poll() is None: p.send_signal(signal.SIGINT)
    for p in children:
        if p.poll() is None: p.wait()
