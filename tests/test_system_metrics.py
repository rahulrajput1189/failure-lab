import sys
import time
import unittest
from pathlib import Path

sys.path.insert(0, str(Path("scripts").resolve()))
import system_metrics as sm

class SystemMetricsTests(unittest.TestCase):
    def test_preserves_samples_and_missing_services(self):
        end = time.time() - 10
        start = end - 5

        def fetch(base, expression, at):
            return [{
                "metric": {"job": "gateway", "service": "gateway"},
                "values": [[end, "7"]],
            }]

        data = sm.collect(start, end, sleep=lambda _: None, fetch=fetch)
        self.assertEqual(data["status"], "partial")
        series = data["services"]["gateway"]["requests_total"]
        self.assertEqual(series[0]["samples"], [[end, 7.0]])
        self.assertIsNone(data["services"]["orders"]["requests_total"])

    def test_unavailable_is_not_zero(self):
        def fail(*args):
            raise OSError("Prometheus unavailable")

        end = time.time() - 10
        data = sm.collect(end-5, end, sleep=lambda _: None, fetch=fail)
        self.assertEqual(data["status"], "unavailable")
        self.assertEqual(len(data["errors"]), len(sm.SELECTORS))
        self.assertIsNone(data["services"]["gateway"]["requests_total"])

if __name__ == "__main__":
    unittest.main()
