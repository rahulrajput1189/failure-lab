import unittest
from unittest.mock import patch
from scripts import fault_config as fc


def config(fault="latency", parameters=None):
    if parameters is None:
        parameters = {"latency_ms": 250, "jitter_ms": 0}
    return {"version": 1, "target": "inventory",
            "fault": fault, "parameters": parameters}


class FaultConfigTests(unittest.TestCase):
    def test_valid_configs(self):
        for c in (config(), config("timeout", {"timeout_ms": 5000}),
                  config("connection-failure", {"delay_ms": 0})):
            self.assertEqual(fc.validate(c), c)

    def test_invalid_configs(self):
        cases = [
            {**config(), "version": 2},
            {**config(), "target": "unknown"},
            {**config(), "fault": "unknown"},
            config(parameters={"latency_ms": True, "jitter_ms": 0}),
            config(parameters={"latency_ms": 0, "jitter_ms": 0}),
            config(parameters={"latency_ms": 250}),
            config("timeout", {"timeout_ms": -1}),
            config("connection-failure", {"delay_ms": -1}),
        ]
        for c in cases:
            with self.subTest(config=c), self.assertRaises(ValueError):
                fc.validate(c)

    def test_expected_is_repeatable(self):
        c = config()
        self.assertEqual(fc.expected(c), fc.expected(c))
        self.assertEqual(len(fc.expected(c)), 2)

    def test_verify_detects_mismatch(self):
        with patch.object(fc, "active", return_value=[]):
            with self.assertRaises(RuntimeError):
                fc.verify(config())

    def test_verify_accepts_matching_toxics(self):
        c = config()
        with patch.object(fc, "active", return_value=fc.expected(c)):
            fc.verify(c)

    def test_apply_uses_exact_parameters(self):
        c = config()
        with patch.object(fc, "run_manager") as run, patch.object(fc, "verify"):
            fc.apply(c)
            run.assert_called_once_with("latency", "inventory", 250, 0)


if __name__ == "__main__":
    unittest.main()
