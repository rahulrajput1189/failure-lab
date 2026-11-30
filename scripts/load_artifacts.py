"""Persistent evidence for FailureLab load executions."""

import json
import subprocess
import time
import uuid
from contextlib import contextmanager
from datetime import datetime, timezone
from pathlib import Path


def utc_now():
    return datetime.now(timezone.utc).isoformat()


def normalize_metrics(summary):
    metrics = summary["metrics"]

    def get(metric, field):
        return metrics.get(metric, {}).get(field)

    def latency(metric):
        return {
            "avg_ms": get(metric, "avg"),
            "min_ms": get(metric, "min"),
            "median_ms": get(metric, "med"),
            "max_ms": get(metric, "max"),
            "p90_ms": get(metric, "p(90)"),
            "p95_ms": get(metric, "p(95)"),
            "p99_ms": get(metric, "p(99)"),
        }

    return {
        "schema_version": 1,
        "requests": get("http_reqs", "count"),
        "requests_per_second": get("http_reqs", "rate"),
        "iterations": get("iterations", "count"),
        "dropped_iterations": get("dropped_iterations", "count"),
        "http_error_rate": get("http_req_failed", "value"),
        "check_pass_rate": get("checks", "value"),
        "checks_passed": get("checks", "passes"),
        "checks_failed": get("checks", "fails"),
        "latency": latency("http_req_duration"),
        "scenario_latency": {
            key: latency(key)
            for key in metrics
            if key.startswith("http_req_duration{scenario:")
        },
    }


class LoadArtifacts:
    def __init__(self, root, profile):
        self.root = Path(root)
        self.started = time.monotonic()
        stamp = datetime.now(timezone.utc).strftime(
            "%Y%m%dT%H%M%S%fZ"
        )
        self.run_id = f"{stamp}-{profile}-{uuid.uuid4().hex[:8]}"
        self.path = self.root / ".local" / "load-runs" / self.run_id
        self.path.mkdir(parents=True, exist_ok=False)

        revision = subprocess.run(
            ["git", "rev-parse", "HEAD"],
            cwd=self.root, text=True, capture_output=True,
        )
        dirty = subprocess.run(
            ["git", "status", "--porcelain"],
            cwd=self.root, text=True, capture_output=True,
        )

        self.metadata = {
            "schema_version": 1,
            "run_id": self.run_id,
            "profile": profile,
            "started_at": utc_now(),
            "git_revision": (
                revision.stdout.strip()
                if revision.returncode == 0 else None
            ),
            "git_dirty": (
                bool(dirty.stdout.strip())
                if dirty.returncode == 0 else None
            ),
        }
        self.write("metadata.json", self.metadata)
        self.write("result.json", {"status": "running"})
        self.write("verification.json", {"status": "pending"})
        print(f"Artifacts: {self.path}", flush=True)

    def write(self, name, data):
        target = self.path / name
        temp = target.with_suffix(target.suffix + ".tmp")
        temp.write_text(json.dumps(data, indent=2) + "\n")
        temp.replace(target)

    def update_metadata(self, **fields):
        self.metadata.update(fields)
        self.write("metadata.json", self.metadata)

    @contextmanager
    def directory(self):
        yield str(self.path)

    def run_process(self, args, **kwargs):
        with (self.path / "output.log").open("w") as log:
            with subprocess.Popen(
                args,
                stdout=subprocess.PIPE,
                stderr=subprocess.STDOUT,
                text=True,
                errors="replace",
                bufsize=1,
                **kwargs,
            ) as process:
                try:
                    for line in process.stdout:
                        print(line, end="", flush=True)
                        log.write(line)
                        log.flush()
                    code = process.wait()
                except BaseException:
                    process.terminate()
                    process.wait()
                    raise

        self.update_metadata(k6_exit_code=code)
        return subprocess.CompletedProcess(args, code)

    def capture_summary(self):
        summary = self.path / "summary.json"
        if summary.is_file():
            data = json.loads(summary.read_text())
            self.write("metrics.json", normalize_metrics(data))

    def finish(self, status, error=None):
        self.write("result.json", {
            "schema_version": 1,
            "run_id": self.run_id,
            "status": status,
            "finished_at": utc_now(),
            "duration_seconds": round(
                time.monotonic() - self.started, 3
            ),
            "error": error,
        })
        print(f"Evidence retained: {self.path}", flush=True)
