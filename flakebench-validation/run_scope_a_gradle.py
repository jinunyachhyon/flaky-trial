"""Try the official legacy iDFlakies adapter on the verified Gradle OD modules."""
import fcntl
import json
import time
import xml.etree.ElementTree as ET

from scope_a import OUT, ROOT, command, git_output, repo_dir, write_json


def run(row):
    repo, sha, module = row["repo"], row["sha"], row["module"]
    folder = repo_dir(repo, sha)
    checkout = folder / "checkout"
    status_path = folder / "runs" / (module.replace("/", "__") if module != "." else "root") / "OD.json"
    status_path.parent.mkdir(parents=True, exist_ok=True)
    if status_path.exists():
        previous = json.loads(status_path.read_text())
        if previous["state"] != "unsupported":
            return
        write_json(status_path.parent / f"gradle-{time.time_ns()}" / "previous-status.json", previous)
    attempt = status_path.parent / f"gradle-{time.time_ns()}"
    status = {"subject": [repo, sha, module, "OD"], "stages": [], "adapter": "iDFlakies 1.1.0, testrunner-gradle-plugin 1.2"}
    if not (checkout / "gradlew").exists() or git_output(checkout, "rev-parse", "HEAD") != sha:
        write_json(status_path, dict(status, state="unsupported"))
        return
    jdk = 11 if repo.endswith("/armeria") else 8
    module_path = checkout / module
    prefix = ":" if module == "." else ":" + module.replace("/", ":") + ":"
    wrapper = ["env", f"GRADLE_USER_HOME={OUT / 'gradle-home'}", "bash", "gradlew", "--no-daemon",
               "--max-workers=2", "--console=plain"]
    baseline = command(attempt, "gradle-baseline", wrapper + [prefix + "test"], checkout, 480, jdk)
    status["stages"].append(baseline)
    if baseline["returncode"]:
        write_json(status_path, dict(status, state="baseline-timeout" if baseline["returncode"] == 124 else "baseline-failed"))
        return
    tests = set()
    reports = attempt / "baseline-reports"
    reports.mkdir()
    for result in (module_path / "build/test-results/test").glob("TEST-*.xml"):
        (reports / result.name).write_bytes(result.read_bytes())
        for test in ET.parse(result).iter("testcase"):
            if test.find("skipped") is None and test.get("classname") and test.get("name"):
                tests.add(f"{test.get('classname')}.{test.get('name').split('[')[0]}")
    if not tests:
        write_json(status_path, dict(status, state="baseline-coverage-unverified"))
        return
    adapter = wrapper + ["-I", str(ROOT / "scope_a_gradle.init.gradle"), f"-DscopeA.project={prefix.rstrip(':') or ':'}"]
    detector = command(attempt, "idflakies-gradle", adapter + [
        "-Dtestplugin.className=edu.illinois.cs.dt.tools.detection.DetectorPlugin",
        "-Ddetector.detector_type=random-class-method", "-Ddt.randomize.rounds=20", "-Ddt.seed=42",
        "-Ddt.detector.original_order.all_must_pass=false", prefix + "testplugin",
    ], checkout, 900, jdk)
    status["stages"].append(detector)
    outputs = module_path / ".dtfixingtools"
    saved = attempt / "od-artifacts"
    if outputs.exists():
        outputs.rename(saved)
    rounds = list(saved.glob("detection-results/random-class-method/round*.json"))
    found = {}
    for path in rounds:
        data = json.loads(path.read_text())
        for candidate in data.get("filteredTests", {}).get("dts", []):
            name = candidate["name"]
            found.setdefault(name, (path, candidate))
    confirmations = []
    for name, (path, candidate) in sorted(found.items()):
        outcomes = []
        for variant in ("intended", "revealed"):
            observed = candidate[variant]
            run_file = saved / "test-runs" / "results" / observed["testRunId"]
            sequence = json.loads(run_file.read_text())["testOrder"] if run_file.exists() else observed["order"]
            order = attempt / f"candidate-{len(confirmations)}-{variant}.order"
            replay = order.with_suffix(".json")
            order.write_text("\n".join(sequence if name in sequence else [*sequence, name]) + "\n")
            status["stages"].append(command(attempt, "gradle-od-replay", adapter + [
                "-Dtestplugin.className=edu.illinois.cs.dt.tools.utility.ReplayPlugin",
                f"-Dreplay.path={order}", f"-Dreplay.output_path={replay}", prefix + "testplugin",
            ], checkout, 150, jdk))
            outcomes.append(json.loads(replay.read_text())["results"].get(name, {}).get("result") if replay.exists() else None)
        verifications = list(saved.glob(f"detection-results/random-class-method-verify/{path.name}/{name}-*.json"))
        confirmations.append({
            "test": name, "replay": outcomes, "evidence": str(path.relative_to(ROOT)),
            "confirmed": all(outcomes) and (outcomes[0] == "PASS") != (outcomes[1] == "PASS") and len(verifications) >= 2,
        })
    state = "complete" if detector["returncode"] == 0 and len(rounds) == 20 else "detector-incomplete"
    changed = git_output(checkout, "status", "--porcelain", "--untracked-files=no")
    if changed:
        state = "tracked-changes"
        for candidate in confirmations:
            candidate["confirmed"] = False
    write_json(status_path, dict(status, state=state, rounds=len(rounds), tracked_changes=changed,
                                 candidates=confirmations, baseline_tests=sorted(tests)))


def main():
    payload = json.loads((OUT / "resolution.json").read_text())
    modules = {}
    for row in payload["verified"] + payload.get("subject_only", []):
        repo, sha, module = row["repo"], row["sha"], row["module"]
        target = repo_dir(repo, sha) / "checkout" / module
        if row["category"] == "OD" and not (target / "pom.xml").exists() and (target / "build.gradle").exists():
            modules[repo, sha, module] = row
    with (OUT / "execute.lock").open("w") as lock:
        fcntl.flock(lock, fcntl.LOCK_EX)
        for row in modules.values():
            try:
                run(row)
            except (OSError, ValueError, KeyError, ET.ParseError) as error:
                write_json(OUT / f"gradle-runner-error-{time.time_ns()}.json", {"subject": row, "reason": str(error)})


if __name__ == "__main__":
    main()
