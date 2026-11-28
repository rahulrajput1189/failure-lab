import json
import threading
import unittest
import urllib.error
import urllib.request
from http.server import ThreadingHTTPServer

from scripts.dependency_error import make_handler


class DependencyErrorTests(unittest.TestCase):
    def test_rejects_unknown_target(self):
        with self.assertRaises(ValueError):
            make_handler("redis", 503)

    def test_rejects_invalid_status(self):
        for status in (200, 499, 600, True, "503"):
            with self.subTest(status=status), self.assertRaises(ValueError):
                make_handler("inventory", status)

    def test_real_http_errors(self):
        for target, status in (("inventory", 503), ("payment", 500)):
            with self.subTest(target=target, status=status):
                server = ThreadingHTTPServer(
                    ("127.0.0.1", 0), make_handler(target, status)
                )
                thread = threading.Thread(target=server.serve_forever, daemon=True)
                thread.start()
                try:
                    url = f"http://127.0.0.1:{server.server_port}/test"
                    req = urllib.request.Request(url, data=b"{}", method="POST")
                    with self.assertRaises(urllib.error.HTTPError) as caught:
                        urllib.request.urlopen(req, timeout=2)
                    with caught.exception as response:
                        self.assertEqual(response.code, status)
                        self.assertEqual(json.load(response), {
                            "error": "injected_dependency_error",
                            "dependency": target,
                            "status": status
                        })
                finally:
                    server.shutdown()
                    server.server_close()
                    thread.join(timeout=2)


if __name__ == "__main__":
    unittest.main()
