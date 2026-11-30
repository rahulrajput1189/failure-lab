import sys
import tempfile
import unittest
from pathlib import Path
from types import SimpleNamespace

sys.path.insert(0, str(Path("scripts").resolve()))
import load_diagnostics as d

class DiagnosticsTests(unittest.TestCase):
    def test_trace_deduplication(self):
        def fetch(url):
            return {"data": [{"traceID": "abc", "spans": []}]}
        result = d.collect_traces(10, 20, fetch)
        self.assertEqual(result["trace_count"], 1)
        self.assertEqual(result["status"], "available")

    def test_trace_outage(self):
        def fail(url):
            raise OSError("offline")
        result = d.collect_traces(10, 20, fail)
        self.assertEqual(result["status"], "unavailable")
        self.assertEqual(result["trace_count"], 0)

    def test_only_new_log_bytes(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            logs = root / ".local" / "logs"
            logs.mkdir(parents=True)
            source = logs / "orders.log"
            source.write_text("old\n")
            snapshots = d.snapshot_logs(root)
            with source.open("a") as f:
                f.write("new\n")
            artifacts = SimpleNamespace(path=root / "run")
            artifacts.path.mkdir()
            result = d.collect_logs(artifacts, snapshots)
            self.assertEqual(
                (artifacts.path / "service-logs/orders.log").read_text(),
                "new\n",
            )
            self.assertEqual(
                result["services"]["gateway"]["status"], "unavailable"
            )

if __name__ == "__main__":
    unittest.main()
