"""Retry Fastjson with the timezone its historical baseline assertions expect."""
import fcntl
import json
import time
from concurrent.futures import ThreadPoolExecutor

from scope_a import OUT, ROOT, git_output, repo_dir, run_tool, write_json


def run(path):
    record = json.loads(path.read_text())
    if record["state"] != "baseline-failed" or record.get("timezone_retry"):
        return
    baseline = next((s for s in record["stages"] if s["stage"] == "baseline"), None)
    if not baseline:
        return
    log = (ROOT / baseline["log"]).read_text(errors="replace")
    if "test_cast_to_Timestamp_1970_01_01_00_00_00" not in log and "Asia/Shanghai" not in log:
        return
    repo, sha, module, tool = record["subject"]
    checkout = repo_dir(repo, sha) / "checkout"
    if git_output(checkout, "rev-parse", "HEAD") != sha or git_output(checkout, "status", "--porcelain", "--untracked-files=no"):
        return
    attempt = path.parent / f"timezone-retry-{time.time_ns()}"
    write_json(attempt / "previous-status.json", record)
    result = run_tool(checkout, checkout / module, module, tool, attempt,
                      timezone="Asia/Shanghai", detector_limit=1800)
    result["stages"] = [*record["stages"], *result["stages"]]
    write_json(path, dict(record, **result, timezone_retry=True))


if __name__ == "__main__":
    with (OUT / "execute.lock").open("w") as lock:
        fcntl.flock(lock, fcntl.LOCK_EX)
        with ThreadPoolExecutor(max_workers=2) as pool:
            for _ in pool.map(run, sorted((OUT / "repos").glob("alibaba__fastjson/*/runs/*/ID.json"))):
                pass
