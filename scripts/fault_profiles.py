import json
import os
import sys
import urllib.request
import urllib.error
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
CONFIG = json.loads((ROOT / "configs" / "fault-profiles.json").read_text())
API = os.environ.get("TOXIPROXY_API", "http://localhost:8474")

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
            return response.read().decode()
    except urllib.error.HTTPError as e:
        if method == "DELETE" and e.code == 404:
            return ""
        raise

command = sys.argv[1] if len(sys.argv) > 1 else "list"
profile = sys.argv[2] if len(sys.argv) > 2 else None

if command == "list":
    print("DEPENDENCY TARGETS")
    for name, target in CONFIG["targets"].items():
        print(f"  {name:12} {target['upstream']} -> localhost:{target['host_port']}")
    print("\nFAULT PROFILES")
    for name, value in CONFIG["profiles"].items():
        print(f"  {name:20} {value['description']}")

elif command == "show":
    if profile not in CONFIG["profiles"]:
        sys.exit("Unknown profile. Use list to see available profiles.")
    print(json.dumps({
        "name": profile,
        **CONFIG["profiles"][profile],
        "targets": CONFIG["targets"]
    }, indent=2))

elif command == "setup":
    for name, target in CONFIG["targets"].items():
        request("DELETE", "/proxies/" + name)
        proxy = {
            "name": name,
            "listen": target["listen"],
            "upstream": target["upstream"],
            "enabled": True
        }
        request("POST", "/proxies", proxy)
        print(f"Configured {name}: {target['listen']} -> {target['upstream']}")

    print("\nProxy setup complete.")

else:
    sys.exit("Usage: python3 scripts/fault_profiles.py [list|show PROFILE|setup]")
