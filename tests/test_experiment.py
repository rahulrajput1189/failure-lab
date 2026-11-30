import json
import sys
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

sys.path.insert(0, str(Path("scripts").resolve()))
import experiment as e

class FakeArtifacts:
    def __init__(self, root):
        self.root = root
        self.path = root / "run"
        self.path.mkdir()
        self.run_id = "test-run"
        self.metadata = {"git_revision": "abc", "git_dirty": False}

    def write(self, name, data):
        (self.path / name).write_text(json.dumps(data))

class ExperimentTests(unittest.TestCase):
    def test_manifest_and_evidence(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            p = root / "load/profiles/smoke.js"
            p.parent.mkdir(parents=True)
            p.write_text("export default function() {}")
            a = FakeArtifacts(root)
            with patch.object(e, "command", return_value={"status":"available"}), \
                 patch.object(e, "faults", return_value={
                     "status":"available", "proxies":{}
                 }):
                x = e.Experiment(a, "smoke", None)
                a.write("result.json", {"status":"passed"})
                x.finish()
            data = json.loads((a.path / "experiment.json").read_text())
            self.assertEqual(data["status"], "passed")
            self.assertTrue(data["fault_endpoints_match"])
            self.assertEqual(data["profile"]["sha256"],
                             data["profile"]["saved_sha256"])
            self.assertIn("result.json", data["evidence"])

    def test_fault_outage_is_not_healthy(self):
        with patch.object(e.urllib.request, "urlopen",
                          side_effect=OSError("offline")):
            self.assertEqual(e.faults()["status"], "unavailable")

if __name__ == "__main__":
    unittest.main()
