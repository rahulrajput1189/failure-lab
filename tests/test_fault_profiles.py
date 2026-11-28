import unittest

from scripts.fault_profiles import build_latency_toxics, build_timeout_toxics, build_connection_failure_toxics


class LatencyToxicTests(unittest.TestCase):
    def test_builds_both_directions(self):
        toxics = build_latency_toxics("inventory", 500, 50)
        self.assertEqual(len(toxics), 2)
        self.assertEqual(
            {toxic["stream"] for toxic in toxics},
            {"upstream", "downstream"}
        )
        for toxic in toxics:
            self.assertEqual(toxic["type"], "latency")
            self.assertEqual(toxic["attributes"]["latency"], 500)
            self.assertEqual(toxic["attributes"]["jitter"], 50)
            self.assertEqual(toxic["toxicity"], 1.0)

    def test_default_jitter_is_zero(self):
        toxics = build_latency_toxics("postgres", 250)
        self.assertTrue(all(t["attributes"]["jitter"] == 0 for t in toxics))

    def test_rejects_unknown_dependency(self):
        with self.assertRaises(ValueError):
            build_latency_toxics("unknown", 100)

    def test_rejects_zero_latency(self):
        with self.assertRaises(ValueError):
            build_latency_toxics("redis", 0)

    def test_rejects_negative_latency(self):
        with self.assertRaises(ValueError):
            build_latency_toxics("redis", -10)

    def test_rejects_negative_jitter(self):
        with self.assertRaises(ValueError):
            build_latency_toxics("redis", 100, -1)


class TimeoutToxicTests(unittest.TestCase):
    def test_builds_both_directions(self):
        toxics = build_timeout_toxics("inventory", 5000)
        self.assertEqual(len(toxics), 2)
        self.assertEqual(
            {toxic["stream"] for toxic in toxics},
            {"upstream", "downstream"}
        )
        for toxic in toxics:
            self.assertEqual(toxic["type"], "timeout")
            self.assertEqual(toxic["attributes"]["timeout"], 5000)
            self.assertEqual(toxic["toxicity"], 1.0)

    def test_rejects_unknown_dependency(self):
        with self.assertRaises(ValueError):
            build_timeout_toxics("unknown", 1000)

    def test_rejects_zero_timeout(self):
        with self.assertRaises(ValueError):
            build_timeout_toxics("redis", 0)

    def test_rejects_negative_timeout(self):
        with self.assertRaises(ValueError):
            build_timeout_toxics("redis", -100)

    def test_rejects_non_integer_timeout(self):
        with self.assertRaises(ValueError):
            build_timeout_toxics("redis", 1.5)

    def test_rejects_boolean_timeout(self):
        with self.assertRaises(ValueError):
            build_timeout_toxics("redis", True)


class ConnectionFailureToxicTests(unittest.TestCase):
    def test_builds_both_directions(self):
        toxics = build_connection_failure_toxics("inventory")
        self.assertEqual(len(toxics), 2)
        self.assertEqual(
            {toxic["stream"] for toxic in toxics},
            {"upstream", "downstream"}
        )
        for toxic in toxics:
            self.assertEqual(toxic["type"], "reset_peer")
            self.assertEqual(toxic["attributes"]["timeout"], 0)
            self.assertEqual(toxic["toxicity"], 1.0)

    def test_supports_delayed_reset(self):
        toxics = build_connection_failure_toxics("postgres", 250)
        self.assertTrue(all(t["attributes"]["timeout"] == 250 for t in toxics))

    def test_rejects_unknown_dependency(self):
        with self.assertRaises(ValueError):
            build_connection_failure_toxics("unknown")

    def test_rejects_negative_delay(self):
        with self.assertRaises(ValueError):
            build_connection_failure_toxics("redis", -1)

    def test_rejects_non_integer_delay(self):
        with self.assertRaises(ValueError):
            build_connection_failure_toxics("redis", 1.5)

    def test_rejects_boolean_delay(self):
        with self.assertRaises(ValueError):
            build_connection_failure_toxics("redis", True)


if __name__ == "__main__":
    unittest.main()
