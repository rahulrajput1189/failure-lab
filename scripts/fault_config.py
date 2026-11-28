import argparse
import json
import subprocess
import sys
from pathlib import Path

try:
    from . import fault_profiles as fp
except ImportError:
    import fault_profiles as fp

ROOT = Path(__file__).resolve().parent.parent
MANAGER = ROOT / "scripts" / "fault_profiles.py"
SPECS = {
    "latency": (("latency_ms", 1), ("jitter_ms", 0)),
    "timeout": (("timeout_ms", 1),),
    "connection-failure": (("delay_ms", 0),),
}
PREFIX = {
    "latency": "latency_",
    "timeout": "timeout_",
    "connection-failure": "connection_failure_",
}


def validate(config):
    if not isinstance(config, dict) or set(config) != {"version", "target", "fault", "parameters"}:
        raise ValueError("Expected exactly: version, target, fault, parameters")
    if type(config["version"]) is not int or config["version"] != 1:
        raise ValueError("Unsupported configuration version")
    target, fault, params = config["target"], config["fault"], config["parameters"]
    if not isinstance(target, str) or target not in fp.CONFIG["targets"]:
        raise ValueError("Unknown dependency")
    if not isinstance(fault, str) or fault not in SPECS:
        raise ValueError("Unsupported fault type")
    spec = SPECS[fault]
    if not isinstance(params, dict) or set(params) != {name for name, _ in spec}:
        raise ValueError("Incorrect parameters for " + fault)
    for name, minimum in spec:
        value = params[name]
        if type(value) is not int or value < minimum:
            raise ValueError(f"{name} must be an integer >= {minimum}")
    return config


def load(path):
    return validate(json.loads(Path(path).read_text()))


def expected(config):
    target, fault, p = config["target"], config["fault"], config["parameters"]
    if fault == "latency":
        return fp.build_latency_toxics(target, p["latency_ms"], p["jitter_ms"])
    if fault == "timeout":
        return fp.build_timeout_toxics(target, p["timeout_ms"])
    return [
        {"name": "connection_failure_" + stream, "type": "reset_peer",
         "stream": stream, "toxicity": 1.0,
         "attributes": {"timeout": p["delay_ms"]}}
        for stream in ("downstream", "upstream")
    ]


def active(config):
    toxics = fp.request("GET", fp.proxy_path(config["target"]) + "/toxics")
    return [t for t in toxics if t["name"].startswith(PREFIX[config["fault"]])]


def normalized(toxics):
    keys = ("name", "type", "stream", "toxicity", "attributes")
    return sorted(
        [{k: t[k] for k in keys} for t in toxics],
        key=lambda t: t["name"]
    )


def run_manager(*args):
    subprocess.run([sys.executable, str(MANAGER), *map(str, args)], check=True)


def verify(config):
    if normalized(active(config)) != normalized(expected(config)):
        raise RuntimeError("Active toxics do not match the saved configuration")
    print("PASS: active fault matches configuration")


def apply(config):
    fault, target, p = config["fault"], config["target"], config["parameters"]
    values = [p[name] for name, _ in SPECS[fault]]
    run_manager(fault, target, *values)
    verify(config)


def clear(config):
    run_manager("clear-" + config["fault"], config["target"])
    if active(config):
        raise RuntimeError("Fault cleanup verification failed")
    print("PASS: configured fault cleared")


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("command", choices=("show", "apply", "verify", "clear"))
    parser.add_argument("file")
    args = parser.parse_args()
    config = load(args.file)
    if args.command == "show":
        print(json.dumps(config, indent=2, sort_keys=True))
    else:
        {"apply": apply, "verify": verify, "clear": clear}[args.command](config)


if __name__ == "__main__":
    try:
        main()
    except (ValueError, OSError, RuntimeError, subprocess.CalledProcessError) as e:
        print("ERROR:", e, file=sys.stderr)
        sys.exit(1)
