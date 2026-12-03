from pathlib import Path
import json
import os
import re
import socket
import subprocess
import sys
import time
import urllib.request
import urllib.error

ROOT = Path(__file__).resolve().parents[1]
ACTION = sys.argv[1]
ARTIFACT = Path(sys.argv[2]).resolve()
ARTIFACT.mkdir(parents=True, exist_ok=True)

PAYLOAD = b'{"user_id":'
PROCESSES = []


def require(condition, message):
    if not condition:
        raise RuntimeError(message)


def save(name, value):
    (ARTIFACT / name).write_text(
        json.dumps(value, indent=2) + "\n"
    )


def read(name):
    return (ARTIFACT / name).read_text()


def command(args):
    subprocess.run(
        args, cwd=ROOT, check=True, timeout=180
    )


def free_port():
    with socket.socket() as sock:
        sock.bind(("127.0.0.1", 0))
        return sock.getsockname()[1]


def request(port, path, body=None):
    req = urllib.request.Request(
        f"http://127.0.0.1:{port}{path}",
        data=body,
        headers={"Content-Type": "application/json"}
    )

    started = time.monotonic()

    try:
        response = urllib.request.urlopen(req, timeout=10)
    except urllib.error.HTTPError as exc:
        response = exc

    with response:
        return {
            "status": response.status,
            "body": response.read().decode(errors="replace"),
            "requestId": response.headers.get("X-Request-ID"),
            "durationMs": round(
                (time.monotonic() - started) * 1000, 2
            )
        }


def health(port):
    return request(port, "/health")["status"]


def start(binary, log, env, port):
    config = dict(os.environ)
    config.update(env)

    with (ARTIFACT / log).open("w") as output:
        process = subprocess.Popen(
            [str(ARTIFACT / binary)],
            cwd=ROOT,
            env=config,
            stdout=output,
            stderr=subprocess.STDOUT
        )

    PROCESSES.append(process)

    for _ in range(80):
        require(
            process.poll() is None,
            f"{binary} exited; inspect {log}"
        )
        try:
            if health(port) == 200:
                return process
        except OSError:
            pass
        time.sleep(0.25)

    raise RuntimeError(f"{binary} startup timed out")


def stop(process):
    if process.poll() is None:
        process.terminate()
        try:
            process.wait(timeout=10)
        except subprocess.TimeoutExpired:
            process.kill()
            process.wait(timeout=5)


def metrics(port, filename):
    result = request(port, "/metrics")
    require(result["status"] == 200, "Metrics unavailable")
    (ARTIFACT / filename).write_text(result["body"])

    counts = {}

    for line in result["body"].splitlines():
        if not line.startswith("http_server_requests_total{"):
            continue

        if 'method="POST"' not in line:
            continue

        if 'route="/orders"' not in line:
            continue

        match = re.search(r'status="(\d+)"', line)
        if match:
            status = match.group(1)
            counts[status] = counts.get(status, 0) + int(
                float(line.rsplit(" ", 1)[1])
            )

    return counts


def build():
    source = ROOT / "services/orders/main.go"
    original = source.read_text()

    pattern = (
        r'if err := json\.NewDecoder\(r\.Body\)'
        r'\.Decode\(&req\); err != nil \{\s*'
        r'http\.Error\(w, "invalid JSON", '
        r'http\.StatusBadRequest\)\s*return\s*\}'
    )

    modified, count = re.subn(
        pattern,
        "if err := json.NewDecoder(r.Body).Decode(&req); "
        "err != nil {\n\t\tpanic(err)\n\t}",
        original
    )

    require(count == 1, "Expected input handler not found")

    overlay_source = ARTIFACT / "orders-main-broken.go"
    overlay_source.write_text(modified)

    save("overlay.json", {
        "Replace": {
            str(source): str(overlay_source)
        }
    })

    command([
        "go", "build",
        "-overlay", str(ARTIFACT / "overlay.json"),
        "-o", str(ARTIFACT / "orders-broken"),
        "./services/orders"
    ])

    command([
        "go", "build",
        "-o", str(ARTIFACT / "orders-fixed"),
        "./services/orders"
    ])

    command([
        "go", "build",
        "-o", str(ARTIFACT / "gateway"),
        "./services/gateway"
    ])


def reproduce():
    print("SCENARIO 001: Malformed input handler panic")

    build()

    gateway_port = free_port()
    orders_port = free_port()

    while orders_port == gateway_port:
        orders_port = free_port()

    save("ports.json", {
        "gateway": gateway_port,
        "orders": orders_port
    })

    orders_env = {
        "ORDERS_HTTP_PORT": str(orders_port)
    }

    print("\n[1] ESTABLISH HEALTHY BASELINE")

    orders = start(
        "orders-fixed", "orders-baseline.log",
        orders_env, orders_port
    )

    start(
        "gateway", "gateway.log",
        {
            "GATEWAY_HTTP_PORT": str(gateway_port),
            "ORDERS_SERVICE_URL":
                f"http://127.0.0.1:{orders_port}"
        },
        gateway_port
    )

    baseline = request(gateway_port, "/orders", PAYLOAD)
    require(baseline["status"] == 400, "Baseline failed")

    baseline_counts = metrics(
        gateway_port, "metrics-baseline.txt"
    )

    print("Baseline: malformed input -> HTTP 400")

    print("\n[2] INJECT FAULT INTO ACTUAL ORDERS SERVICE")

    stop(orders)

    orders = start(
        "orders-broken", "orders-broken.log",
        orders_env, orders_port
    )

    print("\n[3] DETECT FAILURE")

    broken = request(gateway_port, "/orders", PAYLOAD)

    require(
        broken["status"] == 502,
        f"Expected HTTP 502, got {broken['status']}"
    )

    print("Customer response: HTTP 502")

    broken_health = health(orders_port)
    broken_alive = orders.poll() is None

    broken_counts = metrics(
        gateway_port, "metrics-broken.txt"
    )

    require(broken_health == 200, "Orders unhealthy")
    require(broken_alive, "Orders process exited")

    require(
        broken_counts.get("502", 0)
        - baseline_counts.get("502", 0) == 1,
        "Expected exactly one additional HTTP 502"
    )

    print("Gateway recorded one additional HTTP 502")
    print("Orders process alive; health HTTP 200")

    print("\n[4] ISOLATE AND DIAGNOSE")

    gateway_log = read("gateway.log")
    orders_log = read("orders-broken.log")

    require("panic serving" in orders_log, "Panic missing")
    require("unexpected EOF" in orders_log, "EOF missing")
    require("main.createOrder" in orders_log, "Frame missing")
    require("proxy request failed" in gateway_log,
            "Gateway error missing")

    gateway_events = []

    for line in gateway_log.splitlines():
        try:
            gateway_events.append(json.loads(line))
        except json.JSONDecodeError:
            pass

    failures = [
        event for event in gateway_events
        if event.get("msg") == "proxy request failed"
        and event.get("path") == "/orders"
    ]

    require(len(failures) == 1, "Unexpected proxy failures")

    failure = failures[0]
    request_id = failure.get("request_id")

    require(failure.get("error") == "EOF",
            "Unexpected proxy error")

    require(request_id and request_id in orders_log,
            "Cross-service request correlation failed")

    frame = re.search(
        r"services/orders/main\.go:\d+", orders_log
    )

    require(frame is not None, "Source location missing")

    print("Gateway error: EOF")
    print("Correlated request ID:", request_id)
    print("Orders error: panic serving, unexpected EOF")
    print("Root cause location:", frame.group())
    print("Root cause: panic on JSON decoding error")
    print("Failure scope: request handler, not process")

    print("\n[5] APPLY CORRECTION")

    stop(orders)

    orders = start(
        "orders-fixed", "orders-fixed.log",
        orders_env, orders_port
    )

    print("Restored controlled HTTP 400 error handling")

    print("\n[6] REPEAT IDENTICAL WORKLOAD")

    fixed = [
        request(gateway_port, "/orders", PAYLOAD)
        for _ in range(6)
    ]

    for index, response in enumerate(fixed, 1):
        print(f"Request {index}: HTTP {response['status']}")

    fixed_counts = metrics(
        gateway_port, "metrics-fixed.txt"
    )

    fixed_health = health(orders_port)

    print("\n[7] VERIFY RECOVERY")

    evidence = {
        "scenario": "001",
        "seed": os.environ.get("FAILURELAB_SEED"),
        "baseline": baseline,
        "broken": broken,
        "brokenHealth": broken_health,
        "brokenProcessAlive": broken_alive,
        "requestId": request_id,
        "sourceLocation": frame.group(),
        "fixed": fixed,
        "fixedHealth": fixed_health,
        "metrics": {
            "baseline": baseline_counts,
            "broken": broken_counts,
            "fixed": fixed_counts
        }
    }

    save("diagnostic-evidence.json", evidence)


def verify():
    evidence = json.loads(read("diagnostic-evidence.json"))

    require(evidence["baseline"]["status"] == 400,
            "Baseline failed")

    require(evidence["broken"]["status"] == 502,
            "Failure not reproduced")

    require(evidence["brokenHealth"] == 200,
            "Unexpected service health")

    require(evidence["brokenProcessAlive"],
            "Unexpected process crash")

    require(len(evidence["fixed"]) == 6,
            "Incomplete verification")

    require(all(
        response["status"] == 400
        and response["body"].strip() == "invalid JSON"
        for response in evidence["fixed"]
    ), "Controlled rejection failed")

    before = evidence["metrics"]["broken"]
    after = evidence["metrics"]["fixed"]

    require(
        after.get("502", 0) == before.get("502", 0),
        "Additional HTTP 502 errors detected"
    )

    require(
        after.get("400", 0) - before.get("400", 0) == 6,
        "HTTP 400 counter did not increase by six"
    )

    require(evidence["fixedHealth"] == 200,
            "Fixed service unhealthy")

    require("panic serving" not in read("orders-fixed.log"),
            "Panic detected after correction")

    print("Running existing malformed-input regression test")

    command([
        "go", "test", "-count=1", "-v",
        "./services/orders",
        "-run", "^TestCreateOrder(InvalidJSON|Success)$"
    ])

    save("finding.json", {
        "failureReproduced": True,
        "handlerPanic": True,
        "processCrash": False,
        "rootCause": "Unsafe JSON decoding error handling",
        "fixVerified": True,
        "controlledRejections": 6,
        "additional502Errors": 0,
        "regressionTestPassed": True,
        "normalOrderCreationTestPassed": True
    })

    print("\nFAILURE REPRODUCED AND FIX VERIFIED")


try:
    if ACTION == "reproduce":
        reproduce()
    elif ACTION == "verify":
        verify()
    else:
        raise RuntimeError(f"Unknown action: {ACTION}")
finally:
    for process in reversed(PROCESSES):
        stop(process)
