"""Retry a timed-out Maven detector once when its baseline passed."""
import fcntl
import json
import time
from concurrent.futures import ThreadPoolExecutor

from scope_a import OUT, detect_id, detect_od, git_output, repo_dir, write_json


def retry(path):
    state = json.loads(path.read_text())
    if state["state"] != "detector-incomplete" or state.get("timeout_retry"):
        return
    baseline = next((s for s in state["stages"] if s["stage"] == "baseline" and s["returncode"] == 0), None)
    timed_out = any(s["stage"] in {"nondex", "idflakies", "idflakies-relaxed"} and s["returncode"] == 124
                    for s in state["stages"])
    if not baseline or not timed_out:
        return
    repo, sha, module, category = state["subject"]
    checkout = repo_dir(repo, sha) / "checkout"
    if git_output(checkout, "rev-parse", "HEAD") != sha or git_output(checkout, "status", "--porcelain", "--untracked-files=no"):
        return
    module_path = checkout / module
    attempt = path.parent / f"{category}-timeout-retry-{time.time_ns()}"
    write_json(attempt / "previous-status.json", state)
    stages = list(state["stages"])
    rounds = 22 if category == "OD" else 11
    duration = min(1800, max(600, int(baseline["seconds"] * rounds * 1.25 + 60)))
    mvn = ["mvn", "-B", "-ntp", "-Dformatter.skip=true"]
    if state.get("timezone_retry"):
        mvn = ["env", "TZ=Asia/Shanghai", *mvn, "-Duser.timezone=Asia/Shanghai"]
    detector = detect_od if category == "OD" else detect_id
    result = detector(mvn, module_path, attempt, stages, baseline["jdk"], limit=duration)
    candidates = {candidate["test"]: candidate for candidate in state.get("candidates", [])}
    for candidate in result.get("candidates", []):
        earlier = candidates.get(candidate["test"])
        if not earlier or candidate["confirmed"] or not earlier["confirmed"]:
            candidates[candidate["test"]] = candidate
    result["candidates"] = list(candidates.values())
    if git_output(checkout, "status", "--porcelain", "--untracked-files=no"):
        result["state"] = "tracked-changes"
        for candidate in result["candidates"]:
            candidate["confirmed"] = False
    write_json(path, dict(state, **result, timeout_retry=True))


if __name__ == "__main__":
    with (OUT / "execute.lock").open("w") as lock:
        fcntl.flock(lock, fcntl.LOCK_EX)
        statuses = sorted((OUT / "repos").glob("*/*/runs/*/*.json"))
        with ThreadPoolExecutor(max_workers=2) as pool:
            for _ in pool.map(retry, statuses):
                pass
