#!/usr/bin/env python3
import json
import subprocess
import sys
from load_artifacts import LoadArtifacts
from experiment import Experiment, finish_safely
from system_metrics import capture_system_metrics
from load_diagnostics import capture_diagnostics
import uuid
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent

# None means the profile does not create orders.
PROFILES = {
    "smoke": None,
    "normal": None,
    "normal-orders": (30, 25, 25),
    "heavy": (220, 200, 200),
    "spike": (600, 550, 553),
    "sustained": (3100, 3000, 3002),
}

def sql(statement):
    return subprocess.run([
        "docker", "compose", "-f", str(ROOT / "compose.yaml"),
        "exec", "-T", "postgres", "psql", "-X", "-qAt",
        "-v", "ON_ERROR_STOP=1", "-U", "lab", "-d", "failurelab",
    ], input=statement, text=True, capture_output=True,
       check=True, cwd=ROOT).stdout.strip()

def metric_count(metrics, name):
    value = metrics[name]["count"]
    if not isinstance(value, (int, float)) or value < 0 or int(value) != value:
        raise RuntimeError(f"invalid {name} count: {value}")
    return int(value)

def execute(name, artifacts):
    if name not in PROFILES:
        raise RuntimeError(f"unknown profile: {name}")
    if not (ROOT / "load" / "profiles" / f"{name}.js").is_file():
        raise RuntimeError(f"profile file missing: {name}")

    artifacts.update_metadata(profile=name)
    config = PROFILES[name]
    uid = pid = None
    env = []

    if config:
        stock, low, high = config
        token = uuid.uuid4().hex
        fixture = json.loads(sql(f"""
WITH u AS (
  INSERT INTO users(email)
  VALUES ('k6-{name}-{token}@failurelab.local') RETURNING id
), p AS (
  INSERT INTO products(name, price_cents, stock)
  VALUES ('k6-{name}-{token}', 1000, {stock}) RETURNING id
)
SELECT json_build_object('user_id',u.id,'product_id',p.id)
FROM u CROSS JOIN p;
"""))
        uid, pid = int(fixture["user_id"]), int(fixture["product_id"])
        print(f"Fixture: user={uid}, product={pid}, initial_stock={stock}",
              flush=True)
        env = ["-e", f"USER_ID={uid}", "-e", f"PRODUCT_ID={pid}"]
        artifacts.update_metadata(
            user_id=uid, product_id=pid, initial_stock=stock
        )

    try:
        with artifacts.directory() as tmp:
            summary = Path(tmp) / "summary.json"
            with capture_diagnostics(artifacts), capture_system_metrics(artifacts):
                result = artifacts.run_process([
                    "docker", "compose", "-p", "failure-lab-k6",
                    "-f", str(ROOT / "compose.k6.yaml"),
                    "run", "--rm", "--no-deps",
                    "-v", f"{tmp}:/results", *env,
                    "k6", "run", "--quiet",
                    "--summary-trend-stats=avg,min,med,max,p(90),p(95),p(99)",
                    "--summary-export=/results/summary.json",
                    f"/work/load/profiles/{name}.js",
                ], cwd=ROOT)

            artifacts.capture_summary()

            if config:
                state = json.loads(sql(f"""
SELECT json_build_object(
  'orders', (SELECT count(*) FROM orders WHERE user_id={uid}),
  'stock', (SELECT stock FROM products WHERE id={pid})
);
"""))
                orders = int(state["orders"])
                remaining = int(state["stock"])
                print(f"Database: orders={orders}, remaining_stock={remaining}",
                      flush=True)

            if config:
                artifacts.write("verification.json", {
                    "orders": orders,
                    "remaining_stock": remaining,
                    "stock_consumed": stock - remaining,
                    "status": "observed",
                })

            if result.returncode:
                raise RuntimeError(f"k6 exited {result.returncode}")
            if not summary.is_file():
                raise RuntimeError("k6 summary missing")

            metrics = json.loads(summary.read_text())["metrics"]
            iterations = metric_count(metrics, "iterations")
            requests = metric_count(metrics, "http_reqs")
            if iterations == 0 or requests == 0:
                raise RuntimeError("profile produced no completed workload")

            if config:
                print(f"Iterations={iterations}, requests={requests}, "
                      f"orders={orders}, stock_consumed={stock-remaining}",
                      flush=True)
                if not (low <= iterations <= high
                        and requests == iterations
                        and orders == iterations
                        and stock - remaining == iterations):
                    raise RuntimeError("order/stock invariant failed")

        artifacts.write("verification.json", {
            "status": "passed",
            "iterations": iterations,
            "requests": requests,
            "database_checked": bool(config),
            **({
                "orders": orders,
                "initial_stock": stock,
                "remaining_stock": remaining,
                "stock_consumed": stock - remaining,
            } if config else {}),
        })
        print(f"PASS: load profile {name}", flush=True)
    except BaseException:
        if uid is not None:
            print(f"Fixture retained: user={uid}, product={pid}",
                  file=sys.stderr, flush=True)
        raise

def main():
    if len(sys.argv) != 2:
        raise RuntimeError("usage: load_runner.py <profile>")
    name = sys.argv[1]
    if name not in PROFILES:
        raise RuntimeError(f"unknown profile: {name}")

    artifacts = LoadArtifacts(ROOT, name)
    experiment = None
    try:
        experiment = Experiment(artifacts, name, PROFILES[name])
        execute(name, artifacts)
    except BaseException as exc:
        artifacts.finish("failed", str(exc))
        raise
    else:
        artifacts.finish("passed")
    finally:
        finish_safely(experiment)

if __name__ == "__main__":
    try:
        main()
    except Exception as exc:
        print(f"FAIL: {exc}", file=sys.stderr)
        sys.exit(1)
