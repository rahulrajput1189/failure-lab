"""Retain timestamped Prometheus samples around a k6 execution."""

import json
import math
import os
import time
import urllib.parse
import urllib.request
from contextlib import contextmanager
from datetime import datetime, timezone

SERVICES = ("gateway", "orders", "inventory", "payment")
PADDING_SECONDS = 5
TIMEOUT_SECONDS = 4

SELECTORS = {
    "requests_total": "http_server_requests_total",
    "duration_seconds_sum": "http_server_request_duration_seconds_sum",
    "duration_seconds_count": "http_server_request_duration_seconds_count",
    "requests_in_flight": "http_server_requests_in_flight",
    "target_up": "up",
}

def iso(timestamp):
    return datetime.fromtimestamp(
        timestamp, timezone.utc
    ).isoformat()

def query(base, expression, at):
    params = urllib.parse.urlencode({
        "query": expression,
        "time": f"{at:.3f}",
    })
    url = base.rstrip("/") + "/api/v1/query?" + params
    with urllib.request.urlopen(url, timeout=TIMEOUT_SECONDS) as response:
        body = json.load(response)
    if body.get("status") != "success":
        raise RuntimeError(body.get("error", "Prometheus query failed"))
    data = body["data"]
    if data.get("resultType") != "matrix":
        raise RuntimeError("expected Prometheus matrix")
    return data["result"]

def finite_number(value):
    number = float(value)
    return number if math.isfinite(number) else None

def collect(start, end, base=None, sleep=time.sleep, fetch=query):
    base = base or os.environ.get(
        "PROMETHEUS_URL", "http://localhost:9090"
    )
    window_start = start - PADDING_SECONDS
    window_end = end + PADDING_SECONDS
    sleep(max(0, window_end - time.time()))

    result = {
        "schema_version": 1,
        "source": "prometheus",
        "status": "available",
        "load_started_at": iso(start),
        "load_finished_at": iso(end),
        "collection_started_at": iso(window_start),
        "collection_finished_at": iso(window_end),
        "scrape_interval_seconds": 5,
        "services": {
            service: {key: None for key in SELECTORS}
            for service in SERVICES
        },
        "errors": {},
    }

    # A range selector returns actual stored samples, not interpolated
    # query_range evaluation points. One extra millisecond includes
    # samples on the otherwise left-open range boundary.
    width_ms = math.ceil((window_end - window_start) * 1000) + 1
    jobs = "|".join(SERVICES)

    for key, metric in SELECTORS.items():
        expression = f'{metric}{{job=~"{jobs}"}}[{width_ms}ms]'
        try:
            rows = fetch(base, expression, window_end)
            grouped = {service: [] for service in SERVICES}
            for row in rows:
                labels = row.get("metric", {})
                service = labels.get("service") or labels.get("job")
                if service not in grouped:
                    continue
                samples = []
                for timestamp, value in row.get("values", []):
                    timestamp = float(timestamp)
                    if window_start <= timestamp <= window_end:
                        samples.append([timestamp, finite_number(value)])
                if samples:
                    grouped[service].append({
                        "labels": labels,
                        "samples": samples,
                    })
            for service, series in grouped.items():
                result["services"][service][key] = series or None
        except Exception as exc:
            result["errors"][key] = str(exc)

    available = sum(
        value is not None
        for service in result["services"].values()
        for value in service.values()
    )
    total = len(SERVICES) * len(SELECTORS)
    if available == 0:
        result["status"] = "unavailable"
    elif available < total or result["errors"]:
        result["status"] = "partial"
    return result

@contextmanager
def capture_system_metrics(artifacts):
    start = time.time()
    try:
        yield
    finally:
        end = time.time()
        try:
            evidence = collect(start, end)
        except Exception as exc:
            evidence = {
                "schema_version": 1,
                "status": "unavailable",
                "load_started_at": iso(start),
                "load_finished_at": iso(end),
                "errors": {"collector": str(exc)},
            }
        try:
            artifacts.write("system-metrics.json", evidence)
            print("System metrics:", evidence["status"], flush=True)
        except Exception as exc:
            # Evidence failure must not replace the k6 outcome.
            print(f"WARNING: could not save system metrics: {exc}",
                  flush=True)
