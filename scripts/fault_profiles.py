import json
import os
import sys
import urllib.request
import urllib.error
from pathlib import Path
from urllib.parse import quote

ROOT = Path(__file__).resolve().parent.parent
CONFIG_PATH = ROOT / "configs" / "fault-profiles.json"
API = os.environ.get("TOXIPROXY_API", "http://localhost:8474")
CONFIG = json.loads(CONFIG_PATH.read_text())


def build_latency_toxics(target, latency_ms, jitter_ms=0):
    if target not in CONFIG["targets"]:
        raise ValueError("Unknown dependency: " + target)
    if not isinstance(latency_ms, int) or latency_ms <= 0:
        raise ValueError("Latency must be a positive integer in milliseconds.")
    if not isinstance(jitter_ms, int) or jitter_ms < 0:
        raise ValueError("Jitter must be a non-negative integer in milliseconds.")

    return [
        {
            "name": "latency_downstream",
            "type": "latency",
            "stream": "downstream",
            "toxicity": 1.0,
            "attributes": {"latency": latency_ms, "jitter": jitter_ms}
        },
        {
            "name": "latency_upstream",
            "type": "latency",
            "stream": "upstream",
            "toxicity": 1.0,
            "attributes": {"latency": latency_ms, "jitter": jitter_ms}
        }
    ]



def build_timeout_toxics(target, timeout_ms):
    if target not in CONFIG["targets"]:
        raise ValueError("Unknown dependency: " + target)
    if not isinstance(timeout_ms, int) or isinstance(timeout_ms, bool) or timeout_ms <= 0:
        raise ValueError("Timeout must be a positive integer in milliseconds.")

    return [
        {
            "name": "timeout_downstream",
            "type": "timeout",
            "stream": "downstream",
            "toxicity": 1.0,
            "attributes": {"timeout": timeout_ms}
        },
        {
            "name": "timeout_upstream",
            "type": "timeout",
            "stream": "upstream",
            "toxicity": 1.0,
            "attributes": {"timeout": timeout_ms}
        }
    ]


def build_connection_failure_toxics(target, reset_delay_ms=0):
    if target not in CONFIG["targets"]:
        raise ValueError("Unknown dependency: " + target)
    if not isinstance(reset_delay_ms, int) or isinstance(reset_delay_ms, bool) or reset_delay_ms < 0:
        raise ValueError("Reset delay must be a non-negative integer in milliseconds.")

    return [
        {
            "name": "connection_failure_downstream",
            "type": "reset_peer",
            "stream": "downstream",
            "toxicity": 1.0,
            "attributes": {"timeout": reset_delay_ms}
        },
        {
            "name": "connection_failure_upstream",
            "type": "reset_peer",
            "stream": "upstream",
            "toxicity": 1.0,
            "attributes": {"timeout": reset_delay_ms}
        }
    ]

def request(method, path, body=None):
    data = None if body is None else json.dumps(body).encode()
    req = urllib.request.Request(
        API + path,
        data=data,
        method=method,
        headers={"Content-Type": "application/json"}
    )
    try:
        with urllib.request.urlopen(req, timeout=5) as response:
            raw = response.read().decode()
            return json.loads(raw) if raw else None
    except urllib.error.HTTPError as error:
        if method == "DELETE" and error.code == 404:
            return None
        raise


def proxy_path(target):
    if target not in CONFIG["targets"]:
        raise ValueError("Unknown dependency: " + target)
    return "/proxies/" + quote(target, safe="")


def remove_latency(target):
    base = proxy_path(target) + "/toxics"
    for name in ("latency_downstream", "latency_upstream"):
        request("DELETE", base + "/" + name)



def remove_timeout(target):
    base = proxy_path(target) + "/toxics"
    for name in ("timeout_downstream", "timeout_upstream"):
        request("DELETE", base + "/" + name)


def remove_connection_failure(target):
    base = proxy_path(target) + "/toxics"
    for name in ("connection_failure_downstream", "connection_failure_upstream"):
        request("DELETE", base + "/" + name)

def show_list():
    print("DEPENDENCY TARGETS")
    for name, target in CONFIG["targets"].items():
        print(f"  {name:12} {target['upstream']} -> localhost:{target['host_port']}")
    print("\nFAULT PROFILES")
    for name, profile in CONFIG["profiles"].items():
        print(f"  {name:20} {profile['description']}")


def main():
    args = sys.argv[1:]
    command = args[0] if args else "list"

    if command == "list":
        show_list()

    elif command == "show":
        if len(args) != 2 or args[1] not in CONFIG["profiles"]:
            raise ValueError("Usage: show PROFILE")
        name = args[1]
        print(json.dumps({
            "name": name,
            **CONFIG["profiles"][name],
            "targets": CONFIG["targets"]
        }, indent=2))

    elif command == "setup":
        for name, target in CONFIG["targets"].items():
            request("DELETE", "/proxies/" + name)
            request("POST", "/proxies", {
                "name": name,
                "listen": target["listen"],
                "upstream": target["upstream"],
                "enabled": True
            })
            print(f"Configured {name}: {target['listen']} -> {target['upstream']}")

    elif command == "latency":
        if len(args) not in (3, 4):
            raise ValueError("Usage: latency DEPENDENCY MILLISECONDS [JITTER_MS]")

        target = args[1]
        latency_ms = int(args[2])
        jitter_ms = int(args[3]) if len(args) == 4 else 0
        toxics = build_latency_toxics(target, latency_ms, jitter_ms)
        base = proxy_path(target) + "/toxics"

        # Replace existing latency toxics so the command is repeatable.
        remove_latency(target)

        for toxic in toxics:
            request("POST", base, toxic)

        print(
            f"Applied {latency_ms}ms latency with {jitter_ms}ms jitter "
            f"to both directions of {target}."
        )

    elif command == "clear-latency":
        if len(args) > 2:
            raise ValueError("Usage: clear-latency [DEPENDENCY|all]")

        target = args[1] if len(args) == 2 else "all"
        targets = list(CONFIG["targets"]) if target == "all" else [target]

        for name in targets:
            remove_latency(name)
            print("Removed latency from " + name)

    elif command == "timeout":
        if len(args) != 3:
            raise ValueError("Usage: timeout DEPENDENCY MILLISECONDS")

        target = args[1]
        timeout_ms = int(args[2])
        toxics = build_timeout_toxics(target, timeout_ms)
        base = proxy_path(target) + "/toxics"

        # Replace existing timeout toxics without touching latency toxics.
        remove_timeout(target)

        for toxic in toxics:
            request("POST", base, toxic)

        print(f"Applied {timeout_ms}ms timeout to both directions of {target}.")

    elif command == "clear-timeout":
        if len(args) > 2:
            raise ValueError("Usage: clear-timeout [DEPENDENCY|all]")

        target = args[1] if len(args) == 2 else "all"
        targets = list(CONFIG["targets"]) if target == "all" else [target]

        for name in targets:
            remove_timeout(name)
            print("Removed timeout from " + name)

    elif command == "connection-failure":
        if len(args) not in (2, 3):
            raise ValueError("Usage: connection-failure DEPENDENCY [RESET_DELAY_MS]")

        target = args[1]
        reset_delay_ms = int(args[2]) if len(args) == 3 else 0
        toxics = build_connection_failure_toxics(target, reset_delay_ms)
        base = proxy_path(target) + "/toxics"

        # Replace only existing connection-failure toxics.
        remove_connection_failure(target)

        for toxic in toxics:
            request("POST", base, toxic)

        print(
            f"Applied TCP connection resets to both directions of {target} "
            f"(delay: {reset_delay_ms}ms)."
        )

    elif command == "clear-connection-failure":
        if len(args) > 2:
            raise ValueError("Usage: clear-connection-failure [DEPENDENCY|all]")

        target = args[1] if len(args) == 2 else "all"
        targets = list(CONFIG["targets"]) if target == "all" else [target]

        for name in targets:
            remove_connection_failure(name)
            print("Removed connection failure from " + name)

    elif command == "toxics":
        if len(args) != 2:
            raise ValueError("Usage: toxics DEPENDENCY")
        target = args[1]
        toxics = request("GET", proxy_path(target) + "/toxics")
        print(json.dumps(toxics, indent=2))

    else:
        raise ValueError(
            "Commands: list, show, setup, latency, clear-latency, timeout, clear-timeout, connection-failure, clear-connection-failure, toxics"
        )


if __name__ == "__main__":
    try:
        main()
    except (ValueError, urllib.error.URLError, urllib.error.HTTPError) as error:
        print("ERROR:", error, file=sys.stderr)
        sys.exit(1)
