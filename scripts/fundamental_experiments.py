
import concurrent.futures
import contextlib
import http.server
import json
import os
import random
import socket
import subprocess
import sys
import threading
import time
import urllib.request
import urllib.error
import uuid
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
BIN = ROOT / "bin"
INVENTORY = "http://127.0.0.1:8082"
ORDERS = "http://127.0.0.1:8081"


def require(condition, message):
    if not condition:
        raise RuntimeError(message)


def sql(statement):
    result = subprocess.run([
        "docker", "compose", "-f", str(ROOT / "compose.yaml"),
        "exec", "-T", "postgres", "psql",
        "-X", "-qAt", "-v", "ON_ERROR_STOP=1",
        "-U", "lab", "-d", "failurelab"
    ], input=statement, text=True, capture_output=True,
       check=True, timeout=20, cwd=ROOT)
    return result.stdout.strip()


def request(url, method="GET", body=None,
            headers=None, timeout=8):
    data = None if body is None else json.dumps(body).encode()
    req = urllib.request.Request(
        url, data=data, method=method,
        headers={
            "Content-Type": "application/json",
            **(headers or {})
        }
    )

    started = time.monotonic()

    try:
        with urllib.request.urlopen(req, timeout=timeout) as response:
            status = response.status
            content = response.read(8192).decode()
    except urllib.error.HTTPError as exc:
        status = exc.code
        content = exc.read(8192).decode()
    except (TimeoutError, socket.timeout, urllib.error.URLError) as exc:
        status = 0
        content = str(exc)

    return {
        "status": status,
        "body": content,
        "duration_ms": round(
            (time.monotonic() - started) * 1000, 2
        )
    }


def healthy(base):
    return request(base + "/health", timeout=1)["status"] == 200


def free_port():
    with socket.socket() as sock:
        sock.bind(("127.0.0.1", 0))
        return sock.getsockname()[1]


@contextlib.contextmanager
def fixture(stock):
    token = uuid.uuid4().hex

    data = json.loads(sql(f"""
    WITH u AS (
        INSERT INTO users(email)
        VALUES ('fundamental-{token}@failurelab.local')
        RETURNING id
    ), p AS (
        INSERT INTO products(name, price_cents, stock)
        VALUES ('fundamental-{token}', 1000, {int(stock)})
        RETURNING id
    )
    SELECT json_build_object(
        'user_id', u.id, 'product_id', p.id
    ) FROM u CROSS JOIN p;
    """))

    uid = int(data["user_id"])
    pid = int(data["product_id"])

    print("Fixture:", data, flush=True)

    try:
        yield uid, pid
    finally:
        # Delete only records owned by this experiment.
        sql(f"""
        BEGIN;
        DELETE FROM payments WHERE order_id IN (
            SELECT id FROM orders WHERE user_id={uid}
        );
        DELETE FROM order_items WHERE order_id IN (
            SELECT id FROM orders WHERE user_id={uid}
        );
        DELETE FROM orders WHERE user_id={uid};
        DELETE FROM inventory_stock_operations
            WHERE product_id={pid};
        DELETE FROM products WHERE id={pid};
        DELETE FROM users WHERE id={uid};
        COMMIT;
        """)
        print("Fixture cleaned:", data, flush=True)


def stock_of(pid):
    return int(sql(
        f"SELECT stock FROM products WHERE id={int(pid)};"
    ))


@contextlib.contextmanager
def service(name, directory, label, extra=None):
    port = free_port()
    env = dict(os.environ)
    env.update({
        f"{name.upper()}_HTTP_PORT": str(port),
        "DB_HOST": "127.0.0.1",
        "DB_PORT": "5432",
        "DB_USER": "lab",
        "DB_PASSWORD": "lab",
        "DB_NAME": "failurelab",
    })
    env.update(extra or {})

    binary = BIN / f"experiment-{name}"
    require(binary.is_file(), f"Missing binary: {binary}")

    with (directory / f"{label}.log").open("w") as log:
        proc = subprocess.Popen(
            [str(binary)], env=env, cwd=ROOT,
            stdout=log, stderr=subprocess.STDOUT
        )

        base = f"http://127.0.0.1:{port}"

        try:
            deadline = time.monotonic() + 15
            while time.monotonic() < deadline:
                if proc.poll() is not None:
                    raise RuntimeError(
                        f"{name} exited: {proc.returncode}"
                    )
                if healthy(base):
                    break
                time.sleep(0.15)
            else:
                raise RuntimeError(f"{name} startup timed out")

            yield base, proc.pid
        finally:
            if proc.poll() is None:
                proc.terminate()
                try:
                    proc.wait(timeout=5)
                except subprocess.TimeoutExpired:
                    proc.kill()
                    proc.wait(timeout=5)


def reserve(base, pid, quantity):
    return request(
        f"{base}/products/{pid}/reserve",
        "POST", {"quantity": quantity}
    )


def read_stock(base, pid):
    result = request(f"{base}/products/{pid}")
    require(result["status"] == 200, "Product read failed")
    return int(json.loads(result["body"])["Stock"])


def scenario003(directory, seed):
    with fixture(10) as (_, pid):
        with service("inventory", directory, "inventory-before") as (base, first_pid):
            require(read_stock(base, pid) == 10, "Initial stock")
            result = reserve(base, pid, 3)
            require(result["status"] == 200, "Reservation failed")
            before = read_stock(base, pid)

        with service("inventory", directory, "inventory-after") as (base, second_pid):
            after = read_stock(base, pid)

        return {
            "initial_stock": 10,
            "before_restart": before,
            "after_restart": after,
            "first_process": first_pid,
            "second_process": second_pid,
            "database_stock": stock_of(pid),
        }


def scenario004(directory, seed):
    require(healthy(INVENTORY), "Inventory unavailable")

    with fixture(5) as (_, pid):
        barrier = threading.Barrier(20)

        def worker(_):
            barrier.wait(timeout=10)
            return reserve(INVENTORY, pid, 1)

        with concurrent.futures.ThreadPoolExecutor(
            max_workers=20
        ) as executor:
            responses = list(executor.map(worker, range(20)))

        return {
            "initial_stock": 5,
            "attempts": 20,
            "statuses": [r["status"] for r in responses],
            "remaining_stock": stock_of(pid),
            "responses": responses,
        }


def scenario005(directory, seed):
    require(healthy(ORDERS), "Orders unavailable")
    require(healthy(INVENTORY), "Inventory unavailable")
    require(healthy("http://127.0.0.1:8083"), "Payment unavailable")

    with fixture(10) as (uid, pid):
        payload = {
            "user_id": uid,
            "product_id": pid,
            "quantity": 1,
        }

        key = uuid.uuid4().hex
        headers = {"Idempotency-Key": key}

        responses = [
            request(
                ORDERS + "/orders",
                "POST", payload, headers
            )
            for _ in range(2)
        ]

        state = json.loads(sql(f"""
        SELECT json_build_object(
            'orders', (
                SELECT count(*) FROM orders
                WHERE user_id={uid}
            ),
            'payments', (
                SELECT count(*) FROM payments
                WHERE order_id IN (
                    SELECT id FROM orders WHERE user_id={uid}
                )
            ),
            'stock', (
                SELECT stock FROM products WHERE id={pid}
            )
        );
        """))

        return {
            "initial_stock": 10,
            "idempotency_key": key,
            "responses": responses,
            "state": state,
        }


@contextlib.contextmanager
def slow_dependency(delay):
    received = threading.Event()

    class Handler(http.server.BaseHTTPRequestHandler):
        def do_GET(self):
            received.set()
            time.sleep(delay)
            try:
                self.send_response(200)
                self.send_header("Content-Type", "application/json")
                self.end_headers()
                self.wfile.write(b'{"status":"ok"}')
            except (BrokenPipeError, ConnectionResetError):
                pass

        def log_message(self, *args):
            pass

    server = http.server.ThreadingHTTPServer(
        ("127.0.0.1", 0), Handler
    )

    thread = threading.Thread(
        target=server.serve_forever, daemon=True
    )
    thread.start()

    try:
        yield (
            f"http://127.0.0.1:{server.server_port}",
            received
        )
    finally:
        server.shutdown()
        server.server_close()
        thread.join(timeout=2)


def scenario006(directory, seed):
    with slow_dependency(5) as (target, received):
        with service(
            "gateway", directory, "gateway-slow",
            {"ORDERS_SERVICE_URL": target}
        ) as (base, _):
            result = request(
                base + "/orders/1", timeout=2
            )

            return {
                "downstream_delay_ms": 5000,
                "client_deadline_ms": 2000,
                "downstream_received_request": received.is_set(),
                "response": result,
                "gateway_healthy": healthy(base),
            }


def scenario007(directory, seed):
    # Keep the port bound but not listening, so connections
    # fail without touching the real Orders service.
    with socket.socket() as unavailable:
        unavailable.bind(("127.0.0.1", 0))
        port = unavailable.getsockname()[1]

        with service(
            "gateway", directory, "gateway-unavailable",
            {"ORDERS_SERVICE_URL": f"http://127.0.0.1:{port}"}
        ) as (base, _):
            responses = [
                request(base + "/orders/1")
                for _ in range(3)
            ]

            return {
                "responses": responses,
                "gateway_healthy": healthy(base),
            }


def workload(seed):
    rng = random.Random(seed)
    return [rng.randint(1, 4) for _ in range(12)]


def scenario009(directory, seed):
    require(healthy(INVENTORY), "Inventory unavailable")

    def execute():
        quantities = workload(seed)

        with fixture(20) as (_, pid):
            statuses = [
                reserve(INVENTORY, pid, quantity)["status"]
                for quantity in quantities
            ]

            return {
                "quantities": quantities,
                "statuses": statuses,
                "remaining_stock": stock_of(pid),
            }

    return {
        "seed": seed,
        "first": execute(),
        "second": execute(),
    }


def scenario010(directory, seed):
    env = dict(os.environ)
    env.update({
        "GATEWAY_HTTP_PORT": str(free_port()),
        "ORDERS_SERVICE_URL": "invalid-url",
    })

    with (directory / "gateway-invalid.log").open("w") as log:
        result = subprocess.run(
            [str(BIN / "experiment-gateway")],
            env=env, cwd=ROOT,
            stdout=log, stderr=subprocess.STDOUT,
            timeout=15,
        )

    invalid_log = (
        directory / "gateway-invalid.log"
    ).read_text()

    with service(
        "gateway", directory, "gateway-recovered",
        {"ORDERS_SERVICE_URL": ORDERS}
    ) as (base, _):
        return {
            "invalid_exit_code": result.returncode,
            "configuration_error_logged":
                "failed to configure service" in invalid_log,
            "recovered_healthy": healthy(base),
        }


def classify(number, data):
    if number == "003":
        require(data["before_restart"] == 7, "Unexpected stock")
        require(data["database_stock"] == 7, "Database mismatch")
        return (
            "FAILURE PREVENTED: stock survives restart"
            if data["after_restart"] == 7
            else "FAILURE REPRODUCED: restart changed state"
        )

    if number == "004":
        statuses = data["statuses"]
        require(len(statuses) == 20, "Incomplete workload")
        require(all(s == 200 or 400 <= s <= 599 for s in statuses),
                "Transport failure makes result inconclusive")

        successful = statuses.count(200)
        remaining = data["remaining_stock"]

        if successful == 5 and remaining == 0:
            return "FAILURE PREVENTED: no overselling"

        return "CONCURRENCY INVARIANT VIOLATION OBSERVED"

    if number == "005":
        state = data["state"]
        statuses = [r["status"] for r in data["responses"]]

        require(all(200 <= s < 300 for s in statuses),
                "Duplicate request workload did not succeed")

        if state["orders"] == 2 and state["stock"] == 8:
            return "FAILURE REPRODUCED: duplicate order side effects"

        if state["orders"] == 1 and state["stock"] == 9:
            return "FAILURE PREVENTED: duplicate request deduplicated"

        return "UNEXPECTED BUSINESS STATE OBSERVED"

    if number == "006":
        require(data["downstream_received_request"],
                "Slow dependency was not exercised")
        require(data["gateway_healthy"], "Gateway unhealthy")

        response = data["response"]

        if response["status"] == 0:
            require(response["duration_ms"] >= 1800,
                    "Transport failed before deadline")
            return "DEADLINE GAP: caller timed out before Gateway responded"

        require(response["status"] in (502, 503, 504),
                "Unexpected slow dependency response")
        return "SERVER-SIDE FAILURE RESPONSE OBSERVED"

    if number == "007":
        require(len(data["responses"]) == 3, "Incomplete workload")
        require(all(r["status"] == 502 for r in data["responses"]),
                "Expected HTTP 502")
        require(data["gateway_healthy"], "Gateway unhealthy")
        return "FAILURE PREVENTED: dependency outage isolated"

    if number == "009":
        require(data["first"]["quantities"] == workload(data["seed"]),
                "Incorrect seeded workload")

        for run in (data["first"], data["second"]):
            require(len(run["statuses"]) == 12, "Incomplete workload")
            require(all(s == 200 or 400 <= s <= 599
                        for s in run["statuses"]),
                    "Transport failure during replay")

        return (
            "REPRODUCIBLE: normalized outcomes match"
            if data["first"] == data["second"]
            else "REPRODUCIBILITY GAP: outcomes differ"
        )

    if number == "010":
        require(data["configuration_error_logged"],
                "Expected configuration error missing")
        require(data["recovered_healthy"], "Recovery failed")

        if data["invalid_exit_code"] == 0:
            return "DEPLOYMENT GAP: invalid configuration exits successfully"

        return "STARTUP FAILURE DETECTED AND RECOVERY VERIFIED"

    raise RuntimeError("Unknown scenario")


SCENARIOS = {
    "003": scenario003,
    "004": scenario004,
    "005": scenario005,
    "006": scenario006,
    "007": scenario007,
    "009": scenario009,
    "010": scenario010,
}


def main():
    action, number, seed, directory = sys.argv[1:]
    seed = int(seed)
    directory = Path(directory)
    directory.mkdir(parents=True, exist_ok=True)
    path = directory / "observations.json"

    if action == "reproduce":
        data = SCENARIOS[number](directory, seed)

        path.write_text(json.dumps({
            "number": number,
            "seed": seed,
            "data": data,
        }, indent=2))

        print(json.dumps(data, indent=2), flush=True)

    elif action == "verify":
        evidence = json.loads(path.read_text())

        require(evidence["number"] == number,
                "Scenario evidence mismatch")
        require(evidence["seed"] == seed,
                "Seed evidence mismatch")

        finding = classify(number, evidence["data"])

        (directory / "finding.json").write_text(
            json.dumps({
                "number": number,
                "seed": seed,
                "finding": finding,
                "experimentVerified": True,
            }, indent=2)
        )

        print(finding, flush=True)

    else:
        raise RuntimeError("Unknown action")


if __name__ == "__main__":
    main()
