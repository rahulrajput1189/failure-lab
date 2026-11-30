"""Record declared and observed load-experiment conditions."""

import hashlib
import json
import os
import shutil
import subprocess
import urllib.request
from datetime import datetime, timezone
from pathlib import Path

def now():
    return datetime.now(timezone.utc).isoformat()

def sha256(path):
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()

def command(root, *args):
    try:
        p = subprocess.run(args, cwd=root, text=True, capture_output=True,
                           timeout=8, check=True)
        return {"status": "available", "value": p.stdout.strip()}
    except Exception as exc:
        return {"status": "unavailable", "error": type(exc).__name__}

def faults():
    base = os.environ.get("TOXIPROXY_API", "http://localhost:8474")
    try:
        with urllib.request.urlopen(
            base.rstrip("/") + "/proxies", timeout=4
        ) as response:
            data = json.load(response)
        if not isinstance(data, dict):
            raise ValueError("expected proxy map")
        return {"status": "available", "observed_at": now(), "proxies": data}
    except Exception as exc:
        return {"status": "unavailable", "observed_at": now(),
                "error": type(exc).__name__}

def file_record(root, relative):
    path = root / relative
    if not path.is_file():
        return {"status": "unavailable", "path": relative}
    return {"status": "available", "path": relative, "sha256": sha256(path)}

class Experiment:
    def __init__(self, artifacts, profile, fixture_config):
        self.a = artifacts
        root = artifacts.root
        relative = f"load/profiles/{profile}.js"
        original = root / relative
        saved = artifacts.path / "experiment-profile.js"
        shutil.copyfile(original, saved)

        self.data = {
            "schema_version": 1,
            "run_id": artifacts.run_id,
            "recorded_at": now(),
            "git_revision": artifacts.metadata.get("git_revision"),
            "git_dirty": artifacts.metadata.get("git_dirty"),
            "profile": {
                **file_record(root, relative),
                "name": profile,
                "saved_copy": saved.name,
                "saved_sha256": sha256(saved),
            },
            "configuration_files": [
                file_record(root, name) for name in (
                    "compose.yaml", "compose.k6.yaml",
                    "configs/fault-profiles.json",
                    "scripts/load_runner.py",
                )
            ],
            "fixture_plan": None if fixture_config is None else {
                "initial_stock": fixture_config[0],
                "minimum_iterations": fixture_config[1],
                "maximum_iterations": fixture_config[2],
                "policy": "create fresh user and product",
            },
            "tools": {
                "go": command(root, "go", "version"),
                "docker": command(root, "docker", "version",
                                  "--format", "{{.Server.Version}}"),
                "compose": command(root, "docker", "compose",
                                   "version", "--short"),
                "k6_image": command(
                    root, "docker", "image", "inspect",
                    "grafana/k6:0.54.0", "--format", "{{.Id}}"
                ),
            },
            "faults_before": faults(),
            "status": "running",
        }
        self.save()

    def save(self):
        self.a.write("experiment.json", self.data)

    def finish(self):
        self.data["faults_after"] = faults()
        before = self.data["faults_before"]
        after = self.data["faults_after"]
        self.data["fault_endpoints_match"] = (
            before["proxies"] == after["proxies"]
            if before["status"] == after["status"] == "available"
            else None
        )
        self.data["fixture_observed"] = {
            key: self.a.metadata[key]
            for key in ("user_id", "product_id", "initial_stock")
            if key in self.a.metadata
        }
        result_path = self.a.path / "result.json"
        result = json.loads(result_path.read_text())
        self.data["status"] = result["status"]
        self.data["finished_at"] = now()
        self.data["evidence"] = {
            name: {"path": name, "sha256": sha256(self.a.path / name)}
            for name in (
                "metadata.json", "result.json", "verification.json",
                "summary.json", "metrics.json", "system-metrics.json",
                "traces.json", "service-logs.json", "output.log",
            )
            if (self.a.path / name).is_file()
        }
        self.save()

def finish_safely(experiment):
    if experiment is None:
        return
    try:
        experiment.finish()
    except Exception as exc:
        print(f"WARNING: experiment manifest finalization failed: {exc}",
              flush=True)
