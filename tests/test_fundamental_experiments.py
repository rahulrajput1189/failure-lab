import importlib.util
import json
import socket
import unittest
from pathlib import Path
from unittest.mock import patch

ROOT = Path(__file__).resolve().parent.parent

spec = importlib.util.spec_from_file_location(
    "fundamental_experiments",
    ROOT / "scripts/fundamental_experiments.py",
)
lab = importlib.util.module_from_spec(spec)
spec.loader.exec_module(lab)


class FundamentalExperimentTests(unittest.TestCase):

    def test_socket_timeout_compatibility(self):
        with patch.object(
            lab.urllib.request,
            "urlopen",
            side_effect=socket.timeout("timed out"),
        ):
            result = lab.request("http://localhost:8080")

        self.assertEqual(result["status"], 0)
        self.assertIn("timed out", result["body"])

    def test_seeded_workload_is_deterministic(self):
        self.assertEqual(lab.workload(44), lab.workload(44))
        self.assertNotEqual(lab.workload(44), lab.workload(45))
        self.assertEqual(len(lab.workload(44)), 12)
        self.assertTrue(
            all(1 <= n <= 4 for n in lab.workload(44))
        )

    def test_restart_persistence(self):
        result = lab.classify("003", {
            "before_restart": 7,
            "after_restart": 7,
            "database_stock": 7,
        })
        self.assertIn("FAILURE PREVENTED", result)

    def test_restart_state_loss(self):
        result = lab.classify("003", {
            "before_restart": 7,
            "after_restart": 10,
            "database_stock": 7,
        })
        self.assertIn("FAILURE REPRODUCED", result)

    def test_concurrency_protection(self):
        result = lab.classify("004", {
            "statuses": [200] * 5 + [400] * 15,
            "remaining_stock": 0,
        })
        self.assertIn("no overselling", result)

    def test_concurrency_violation(self):
        result = lab.classify("004", {
            "statuses": [200] * 6 + [400] * 14,
            "remaining_stock": -1,
        })
        self.assertIn("VIOLATION", result)

    def test_concurrency_transport_failure(self):
        with self.assertRaises(RuntimeError):
            lab.classify("004", {
                "statuses": [200] * 5 + [400] * 14 + [0],
                "remaining_stock": 0,
            })

    def test_duplicate_side_effects(self):
        result = lab.classify("005", {
            "responses": [{"status": 201}] * 2,
            "state": {
                "orders": 2,
                "payments": 2,
                "stock": 8,
            },
        })
        self.assertIn("FAILURE REPRODUCED", result)

    def test_idempotent_side_effects(self):
        result = lab.classify("005", {
            "responses": [{"status": 201}] * 2,
            "state": {
                "orders": 1,
                "payments": 1,
                "stock": 9,
            },
        })
        self.assertIn("FAILURE PREVENTED", result)

    def test_deadline_gap(self):
        result = lab.classify("006", {
            "downstream_received_request": True,
            "gateway_healthy": True,
            "response": {
                "status": 0,
                "duration_ms": 2002,
            },
        })
        self.assertIn("DEADLINE GAP", result)

    def test_dependency_must_be_exercised(self):
        with self.assertRaises(RuntimeError):
            lab.classify("006", {
                "downstream_received_request": False,
                "gateway_healthy": True,
                "response": {
                    "status": 0,
                    "duration_ms": 2002,
                },
            })

    def test_dependency_failure_isolation(self):
        result = lab.classify("007", {
            "responses": [{"status": 502}] * 3,
            "gateway_healthy": True,
        })
        self.assertIn("FAILURE PREVENTED", result)

    def test_dependency_failure_unhealthy_gateway(self):
        with self.assertRaises(RuntimeError):
            lab.classify("007", {
                "responses": [{"status": 502}] * 3,
                "gateway_healthy": False,
            })

    def test_reproducible_outcomes(self):
        run = {
            "quantities": lab.workload(44),
            "statuses": [200] * 9 + [400] * 3,
            "remaining_stock": 0,
        }
        result = lab.classify("009", {
            "seed": 44,
            "first": run,
            "second": dict(run),
        })
        self.assertIn("REPRODUCIBLE", result)

    def test_nonreproducible_outcomes(self):
        run = {
            "quantities": lab.workload(44),
            "statuses": [200] * 9 + [400] * 3,
            "remaining_stock": 0,
        }
        result = lab.classify("009", {
            "seed": 44,
            "first": run,
            "second": dict(run, remaining_stock=1),
        })
        self.assertIn("REPRODUCIBILITY GAP", result)

    def test_invalid_deployment_exit_code(self):
        result = lab.classify("010", {
            "invalid_exit_code": 0,
            "configuration_error_logged": True,
            "recovered_healthy": True,
        })
        self.assertIn("DEPLOYMENT GAP", result)

    def test_invalid_deployment_detected(self):
        result = lab.classify("010", {
            "invalid_exit_code": 1,
            "configuration_error_logged": True,
            "recovered_healthy": True,
        })
        self.assertIn("RECOVERY VERIFIED", result)

    def test_catalog_integrity(self):
        entries = json.loads(
            (ROOT / "scenarios/catalog.json").read_text()
        )
        self.assertEqual(len(entries), 100)
        self.assertEqual(len({e["id"] for e in entries}), 100)

        for index, entry in enumerate(entries, 1):
            self.assertEqual(entry["number"], f"{index:03d}")
            self.assertEqual(entry["level"], (index - 1) // 10 + 1)
            self.assertTrue(entry["id"].startswith(
                entry["number"] + "-" + entry["category"] + "-"
            ))

    def test_all_fundamental_manifests_exist(self):
        entries = json.loads(
            (ROOT / "scenarios/catalog.json").read_text()
        )

        for entry in entries[:10]:
            manifest = (
                ROOT / "scenarios" / entry["id"] / "scenario.yaml"
            )
            self.assertTrue(manifest.is_file(), str(manifest))

    def test_python_experiment_registration(self):
        self.assertEqual(
            set(lab.SCENARIOS),
            {"003", "004", "005", "006", "007", "009", "010"},
        )


if __name__ == "__main__":
    unittest.main()
