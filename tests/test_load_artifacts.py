import sys
import unittest
from pathlib import Path

sys.path.insert(
    0, str(Path(__file__).resolve().parent.parent / "scripts")
)

from load_artifacts import normalize_metrics


class LoadMetricsTests(unittest.TestCase):
    def test_normalization(self):
        result = normalize_metrics({"metrics": {
            "http_reqs": {"count": 25, "rate": 5},
            "iterations": {"count": 25},
            "http_req_failed": {"value": 0},
            "checks": {"value": 1, "passes": 100, "fails": 0},
            "http_req_duration": {
                "avg": 10, "p(95)": 20, "p(99)": 30,
            },
            "http_req_duration{scenario:spike}": {
                "p(95)": 40,
            },
        }})

        self.assertEqual(result["requests"], 25)
        self.assertEqual(result["requests_per_second"], 5)
        self.assertEqual(result["http_error_rate"], 0)
        self.assertEqual(result["checks_passed"], 100)
        self.assertEqual(result["latency"]["p95_ms"], 20)
        self.assertEqual(result["latency"]["p99_ms"], 30)
        self.assertEqual(
            result["scenario_latency"][
                "http_req_duration{scenario:spike}"
            ]["p95_ms"], 40
        )

    def test_missing_metrics_are_not_fabricated(self):
        result = normalize_metrics({"metrics": {}})
        self.assertIsNone(result["requests"])
        self.assertIsNone(result["dropped_iterations"])
        self.assertIsNone(result["latency"]["p99_ms"])
        self.assertEqual(result["scenario_latency"], {})


if __name__ == "__main__":
    unittest.main()
