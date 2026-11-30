"""Best-effort, time-windowed trace and service-log evidence."""

import json
import os
import time
import urllib.parse
import urllib.request
from contextlib import contextmanager
from pathlib import Path

SERVICES = ("gateway", "orders", "inventory", "payment")
TRACE_LIMIT = 100
LOG_LIMIT = 256 * 1024

def get_json(url):
    with urllib.request.urlopen(url, timeout=5) as response:
        return json.load(response)

def collect_traces(start, end, fetch=get_json):
    base = os.environ.get(
        "JAEGER_QUERY_URL", "http://localhost:16686"
    ).rstrip("/")
    traces = {}
    queries = {}
    for service in SERVICES:
        params = urllib.parse.urlencode({
            "service": service,
            "start": int(start * 1_000_000),
            "end": int(end * 1_000_000),
            "limit": TRACE_LIMIT,
        })
        try:
            body = fetch(base + "/api/traces?" + params)
            if body.get("errors"):
                raise RuntimeError(str(body["errors"]))
            rows = body.get("data")
            if not isinstance(rows, list):
                raise RuntimeError("invalid Jaeger trace response")
            queries[service] = {
                "status": "available",
                "returned": len(rows),
                "limit_reached": len(rows) >= TRACE_LIMIT,
            }
            for trace in rows:
                trace_id = trace.get("traceID")
                if trace_id:
                    traces[trace_id] = trace
        except Exception as exc:
            queries[service] = {
                "status": "unavailable", "error": str(exc)
            }

    successes = sum(q["status"] == "available" for q in queries.values())
    status = ("unavailable" if successes == 0 else
              "available" if successes == len(SERVICES) else "partial")
    return {
        "schema_version": 1,
        "status": status,
        "window_start_unix": start,
        "window_end_unix": end,
        "correlation": "time-window-only",
        "limit_per_service": TRACE_LIMIT,
        "queries": queries,
        "trace_count": len(traces),
        "traces": list(traces.values()),
    }

def snapshot_logs(root):
    result = {}
    for service in SERVICES:
        path = Path(root) / ".local" / "logs" / f"{service}.log"
        try:
            st = path.stat()
            result[service] = {
                "path": path, "identity": (st.st_dev, st.st_ino),
                "offset": st.st_size,
            }
        except OSError as exc:
            result[service] = {"path": path, "error": str(exc)}
    return result

def collect_logs(artifacts, snapshots):
    manifest = {"schema_version": 1, "services": {}}
    destination = artifacts.path / "service-logs"
    destination.mkdir(exist_ok=True)
    for service, before in snapshots.items():
        entry = {"source": str(before["path"])}
        try:
            if "error" in before:
                raise RuntimeError("source unavailable at load start: " +
                                   before["error"])
            with before["path"].open("rb") as source:
                st = os.fstat(source.fileno())
                if (st.st_dev, st.st_ino) != before["identity"]:
                    raise RuntimeError("source rotated or replaced")
                if st.st_size < before["offset"]:
                    raise RuntimeError("source truncated")
                added = st.st_size - before["offset"]
                source.seek(before["offset"])
                data = source.read(min(added, LOG_LIMIT))
            entry.update({
                "status": "captured" if data else "no_new_bytes",
                "observed_bytes": added,
                "captured_bytes": len(data),
                "truncated": added > len(data),
            })
            if data:
                target = destination / f"{service}.log"
                target.write_bytes(data)
                entry["file"] = f"service-logs/{service}.log"
        except Exception as exc:
            entry.update(status="unavailable", error=str(exc))
        manifest["services"][service] = entry
    return manifest

def safely(label, action):
    try:
        action()
    except Exception as exc:
        print(f"WARNING: {label} collection failed: {exc}", flush=True)

@contextmanager
def capture_diagnostics(artifacts):
    snapshots = snapshot_logs(artifacts.root)
    start = time.time()
    try:
        yield
    finally:
        end = time.time()
        # Item 68 normally finishes its post-load scrape wait before
        # this context exits. Use its recorded k6 interval for Jaeger.
        try:
            system = json.loads(
                (artifacts.path / "system-metrics.json").read_text()
            )
            from datetime import datetime
            start = datetime.fromisoformat(
                system["load_started_at"]
            ).timestamp()
            end = datetime.fromisoformat(
                system["load_finished_at"]
            ).timestamp()
        except Exception:
            pass

        safely("service logs", lambda: artifacts.write(
            "service-logs.json", collect_logs(artifacts, snapshots)
        ))
        safely("traces", lambda: artifacts.write(
            "traces.json", collect_traces(start, end)
        ))
