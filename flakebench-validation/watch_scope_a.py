"""Refresh the on-disk report while any Scope A worker holds the queue lock."""
import fcntl
import time

from report_scope_a import main as report
from scope_a import OUT


def busy():
    with (OUT / "execute.lock").open("a") as lock:
        try:
            fcntl.flock(lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
        except BlockingIOError:
            return True
    return False


def snapshot():
    records = (OUT / "repos").glob("*/*/runs/*/*.json")
    return sorted((str(p), p.stat().st_mtime_ns) for p in records)


if __name__ == "__main__":
    previous = None
    idle_checks = 0
    while idle_checks < 2:
        current = snapshot()
        if current != previous:
            report()
            previous = current
        idle_checks = 0 if busy() else idle_checks + 1
        if idle_checks < 2:
            time.sleep(30)
    report()
