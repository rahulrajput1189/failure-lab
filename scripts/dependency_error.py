import argparse
import json
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

TARGETS = ("inventory", "payment")


def make_handler(target, status):
    if target not in TARGETS:
        raise ValueError("Unknown HTTP dependency: " + target)
    if type(status) is not int or not 500 <= status <= 599:
        raise ValueError("Status must be an integer from 500 to 599.")

    class Handler(BaseHTTPRequestHandler):
        def respond(self):
            body = json.dumps({
                "error": "injected_dependency_error",
                "dependency": target,
                "status": status
            }).encode()
            self.send_response(status)
            self.send_header("Content-Type", "application/json")
            self.send_header("Content-Length", str(len(body)))
            self.send_header("Connection", "close")
            self.end_headers()
            if self.command != "HEAD":
                self.wfile.write(body)
            self.close_connection = True

        do_GET = respond
        do_POST = respond
        do_PUT = respond
        do_PATCH = respond
        do_DELETE = respond
        do_HEAD = respond
        do_OPTIONS = respond

        def log_message(self, format, *args):
            pass

    return Handler


def main():
    parser = argparse.ArgumentParser(description="Local HTTP dependency error stub")
    parser.add_argument("target", choices=TARGETS)
    parser.add_argument("--status", type=int, default=503)
    parser.add_argument("--port", type=int, default=19082)
    args = parser.parse_args()
    try:
        handler = make_handler(args.target, args.status)
        if not 1 <= args.port <= 65535:
            raise ValueError("Port must be between 1 and 65535.")
    except ValueError as error:
        parser.error(str(error))

    with ThreadingHTTPServer(("127.0.0.1", args.port), handler) as server:
        print(f"{args.target}: injecting HTTP {args.status} at "
              f"http://127.0.0.1:{args.port}", flush=True)
        try:
            server.serve_forever()
        except KeyboardInterrupt:
            pass


if __name__ == "__main__":
    main()
