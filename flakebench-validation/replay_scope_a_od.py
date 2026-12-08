"""Repair or retry OD confirmations using the full recorded passing and failing orders."""
import argparse
import fcntl
import json
import time

from scope_a import OUT, ROOT, git_output, replay_od_orders, repo_dir, write_json


def replay(path):
    record = json.loads(path.read_text())
    if record.get("full_order_replayed"):
        return
    names = {c["test"] for c in record.get("candidates", []) if not c["confirmed"]}
    if not names:
        return
    repo, sha, module, _ = record["subject"]
    checkout = repo_dir(repo, sha) / "checkout"
    if git_output(checkout, "rev-parse", "HEAD") != sha or git_output(checkout, "status", "--porcelain", "--untracked-files=no"):
        return
    detector = next((d for d in reversed(record["stages"]) if d["stage"] in {"idflakies", "idflakies-relaxed"}), None)
    if not detector:
        return
    artifacts = (ROOT / detector["log"]).parent / "od-artifacts"
    if not artifacts.exists():
        return
    attempt = path.parent / f"full-order-replay-{time.time_ns()}"
    write_json(attempt / "previous-status.json", record)
    stages = list(record["stages"])
    _, outcomes = replay_od_orders(
        ["mvn", "-B", "-ntp", "-Dformatter.skip=true"], checkout / module, artifacts, attempt, stages, detector["jdk"], names,
    )
    repaired = {x["test"]: x for x in outcomes}
    candidates = [repaired.get(c["test"], c) for c in record["candidates"]]
    write_json(path, dict(record, stages=stages, candidates=candidates, full_order_replayed=True))


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--completed-repository", help="Run only against a completed, inactive checkout")
    args = parser.parse_args()
    if args.completed_repository:
        for path in sorted((OUT / "repos").glob(f"{args.completed_repository}/*/runs/*/OD.json")):
            replay(path)
    else:
        with (OUT / "execute.lock").open("w") as lock:
            fcntl.flock(lock, fcntl.LOCK_EX)
            for path in sorted((OUT / "repos").glob("*/*/runs/*/OD.json")):
                replay(path)
