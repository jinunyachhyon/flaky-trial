"""Resolve Scope A at historical source, then run only the assigned detectors."""
import argparse
import csv
import fcntl
import json
import os
import re
import shlex
import subprocess
import time
import xml.etree.ElementTree as ET
from collections import defaultdict
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

ROOT = Path(__file__).resolve().parent
OUT = ROOT / "scope-a"
ID = "edu.illinois:nondex-maven-plugin:2.2.1:nondex"
OD = "edu.illinois.cs:idflakies-maven-plugin:2.0.0"
SHA = re.compile(r"[a-f0-9]{40}")
TEST_DIR = re.compile(r"/src/(?:test|it|integration-test)/java/")
PILOTS = {
    ("https://github.com/ktuukkan/marine-api", "af0003847db9ba822f67d4f1dceb8de3fe63250a", ".", "OD"): "marine-retry",
    ("https://github.com/abel533/Mapper", "1764748eedb2f320a0d1c43cb4f928c4ccb1f2f5", "core", "ID"): "mapper-core",
}


def write_json(path, value):
    path.parent.mkdir(parents=True, exist_ok=True)
    tmp = path.with_suffix(".tmp")
    tmp.write_text(json.dumps(value, indent=2) + "\n")
    tmp.replace(path)


def rows():
    with (ROOT / "data/FlakeBench_dataset.csv").open() as source:
        snippets = [row["full_code"] for row in csv.DictReader(source)]
    with (ROOT / "subjects.csv").open() as source:
        return [
            dict(row, snippet=snippets[int(row["row_number"]) - 1])
            for row in csv.DictReader(source) if row["scope_A_seed"] == "1"
        ]


def repo_dir(repo, sha):
    return OUT / "repos" / repo.removeprefix("https://github.com/").replace("/", "__") / sha


def command(folder, stage, args, cwd, seconds, jdk=None):
    folder.mkdir(parents=True, exist_ok=True)
    stamp = str(time.time_ns())
    log = folder / f"{stage}-{stamp}.log"
    env = dict(os.environ, GIT_TERMINAL_PROMPT="0")
    if jdk:
        env["JAVA_HOME"] = f"/usr/lib/jvm/java-{jdk}-openjdk-amd64"
        env["PATH"] = f'{env["JAVA_HOME"]}/bin:{env["PATH"]}'
    start = time.monotonic()
    with log.open("w") as output:
        result = subprocess.run(
            ["/usr/bin/time", "-v", "timeout", "-k", "10s", f"{seconds}s", *args],
            cwd=cwd, env=env, stdout=output, stderr=subprocess.STDOUT, check=False,
        )
    status = {
        "stage": stage, "cwd": str(cwd), "command": shlex.join(args), "jdk": jdk,
        "returncode": result.returncode, "seconds": round(time.monotonic() - start, 2),
        "log": str(log.relative_to(ROOT)),
    }
    write_json(log.with_suffix(".json"), status)
    return status


def git_output(checkout, *args):
    return subprocess.run(["git", *args], cwd=checkout, text=True, capture_output=True, check=False).stdout.strip()


def checkout_revision(repo, sha):
    folder = repo_dir(repo, sha)
    checkout = folder / "checkout"
    checkout.mkdir(parents=True, exist_ok=True)
    if git_output(checkout, "rev-parse", "HEAD") == sha and (checkout / ".git").is_dir():
        return checkout
    if not (checkout / ".git").exists():
        if command(folder, "init", ["git", "init"], checkout, 15)["returncode"]:
            return None
    local = ROOT.parent / "projects/marine-api"
    remote = str(local) if "ktuukkan/marine-api" in repo and local.is_dir() else repo + ".git"
    if command(folder, "fetch", ["git", "fetch", "--depth=1", "--no-tags", remote, sha], checkout, 105)["returncode"]:
        return None
    command(folder, "checkout", ["git", "checkout", "--detach", sha], checkout, 45)
    return checkout if git_output(checkout, "rev-parse", "HEAD") == sha else None


def normalized(source):
    source = re.sub(
        r'"(?:\\.|[^"\\])*"|\'(?:\\.|[^\'\\])*\'|//[^\n]*|/\*.*?\*/|\s+',
        lambda match: match[0] if match[0][0] in "\"'" else "",
        source,
        flags=re.DOTALL,
    )
    return re.sub(r"^@Test(?:\([^()]*\))?", "", source).replace("ResultFlag.ID", "ID")


def row_names(row):
    parts = row["test_name"].rstrip(".").split(".")
    if parts[-1].isdigit():
        parts.pop()
    cls = parts[-2] if len(parts) > 1 and not SHA.fullmatch(parts[-2]) else ""
    return cls, parts[-1]


def resolve_revision(item):
    (repo, sha), candidates = item
    checkout = checkout_revision(repo, sha)
    if checkout is None:
        return []
    paths = git_output(checkout, "ls-files", "*.java").splitlines()
    by_class = defaultdict(list)
    test_paths = []
    for path in paths:
        if TEST_DIR.search("/" + path) or "/test/" in "/" + path:
            test_paths.append(path)
            by_class[Path(path).stem].append(path)
    source_cache = {}
    found = []
    for row in candidates:
        cls, method = row_names(row)
        declared = re.search(r"\bvoid\s+(\w+)\s*\(", row["snippet"])
        if declared and row["sha"] == sha and not cls:
            method = declared[1]
        links = [m for m in json.loads(row["source_matches"]) if m[0] == sha and m[2]]
        linked_classes = {m[2].split(".")[-2] for m in links}
        if cls:
            search = by_class[cls]
        elif linked_classes:
            search = [path for name in linked_classes for path in by_class[name]]
        else:
            search = test_paths
        snippet = normalized(row["snippet"])
        for path in search:
            if path not in source_cache:
                source_cache[path] = (checkout / path).read_text(errors="replace")
            source = source_cache[path]
            if not re.search(r"\b" + re.escape(method) + r"\s*\(", source):
                continue
            package = re.search(r"(?m)^\s*package\s+([\w.]+)\s*;", source)
            if not package:
                continue
            test = f"{package[1]}.{Path(path).stem}.{method}"
            snippet_match = len(snippet) > 20 and snippet in normalized(source)
            from_source = row["sha"] == sha and any(m[2] == test for m in links)
            if not (snippet_match or from_source):
                continue
            module = Path(path).parent
            while module != Path(".") and not any(
                (checkout / module / name).is_file() for name in ("pom.xml", "build.gradle", "build.gradle.kts")
            ):
                module = module.parent
            if not TEST_DIR.search("/" + path) and row["module"]:
                module = Path(row["module"])
            found.append({
                "row": int(row["row_number"]), "repo": repo, "sha": sha, "module": str(module),
                "category": "OD" if row["category"] == "4" else "ID", "test": test, "source": path,
                "evidence": "historical source snippet" if snippet_match else "historical source and source-dataset FQN",
            })
    write_json(repo_dir(repo, sha) / "resolution.json", found)
    return found


def resolve(workers, cached=False):
    candidates = defaultdict(list)
    selected = rows()
    for row in selected:
        _, method = row_names(row)
        if not method:
            continue
        embedded = row["test_name"].split(".")[0]
        shas = [row["sha"]] if row["sha"] else (
            [embedded] if SHA.fullmatch(embedded) else row["candidate_repository_shas"].split(";")
        )
        for sha in shas:
            if SHA.fullmatch(sha):
                candidates[row["repository"], sha].append(row)
    evidence = defaultdict(list)
    if cached:
        for repo, sha in candidates:
            path = repo_dir(repo, sha) / "resolution.json"
            if path.exists():
                for match in json.loads(path.read_text()):
                    evidence[match["row"]].append(match)
    else:
        with ThreadPoolExecutor(max_workers=workers) as executor:
            for found in executor.map(resolve_revision, sorted(candidates.items())):
                for match in found:
                    evidence[match["row"]].append(match)
    recovered = OUT / "historical-recovery/matches.json"
    if recovered.exists():
        for match in json.loads(recovered.read_text()):
            literal = evidence[match["row"]]
            # The source dataset's documented fix and matching pre-fix test
            # disambiguate identical bodies at unrelated companion SHAs.
            if len(literal) != 1:
                evidence[match["row"]] = [match]
    verified = [matches[0] for matches in evidence.values() if len(matches) == 1]
    subject_only = []
    for matches in evidence.values():
        triples = {(match["repo"], match["sha"], match["module"]) for match in matches}
        if len(matches) > 1 and len(triples) == 1:
            subject_only.append(dict(matches[0], test="", evidence="unique module; ambiguous test identity"))
    payload = {
        "verified": sorted(verified, key=lambda x: x["row"]),
        "subject_only": sorted(subject_only, key=lambda x: x["row"]),
        "ambiguous": {str(k): v for k, v in evidence.items() if len(v) > 1},
        "unresolved": [int(r["row_number"]) for r in selected if int(r["row_number"]) not in evidence],
    }
    write_json(OUT / "resolution.json", payload)
    return payload


def test_count(log):
    return max((int(n) for n in re.findall(r"Tests run: (\d+)", log)), default=0)


def log_text(result):
    return (ROOT / result["log"]).read_text(errors="replace")


def execute_revision(item):
    (repo, sha), selected = item
    checkout = repo_dir(repo, sha) / "checkout"
    by_module = defaultdict(list)
    for row in selected:
        by_module[row["module"]].append(row)
    for module, subjects in sorted(by_module.items()):
        try:
            run_module(repo, sha, checkout, module, subjects)
        except (OSError, ValueError, KeyError, ET.ParseError) as error:
            write_json(repo_dir(repo, sha) / f"runner-error-{time.time_ns()}.json",
                       {"module": module, "reason": str(error)})


def run_module(repo, sha, checkout, module, subjects):
    folder = repo_dir(repo, sha) / "runs" / (module.replace("/", "__") if module != "." else "root")
    module_path = checkout / module
    tools = sorted({r["category"] for r in subjects})
    for tool in tools:
        status_path = folder / f"{tool}.json"
        if status_path.exists():
            continue
        key = repo, sha, module, tool
        status = {"subject": key, "rows": [r["row"] for r in subjects if r["category"] == tool]}
        if git_output(checkout, "rev-parse", "HEAD") != sha:
            status.update(state="checkout-mismatch")
        elif git_output(checkout, "status", "--porcelain", "--untracked-files=no"):
            status.update(state="tracked-changes", reason="Tracked files differ from the historical checkout")
        elif key in PILOTS:
            status.update(state="reused", evidence=f"pilot/{PILOTS[key]}")
        elif not (module_path / "pom.xml").exists():
            status.update(state="unsupported", reason="No historical Maven module POM for the pinned detector adapter")
        else:
            attempt = folder / f"{tool}-{time.time_ns()}"
            status.update(run_tool(checkout, module_path, module, tool, attempt))
            changed = git_output(checkout, "status", "--porcelain", "--untracked-files=no")
            if changed:
                status.update(state="tracked-changes", tracked_changes=changed)
                for candidate in status.get("candidates", []):
                    candidate["confirmed"] = False
        write_json(status_path, status)


def run_tool(checkout, module_path, module, tool, attempt, timezone=None, detector_limit=420):
    jdk = 8
    mvn = ["mvn", "-B", "-ntp", "-Dformatter.skip=true",
           "-Dmaven.wagon.http.connectionTimeout=15000", "-Dmaven.wagon.rto=30000"]
    if timezone:
        mvn = ["env", f"TZ={timezone}", *mvn, f"-Duser.timezone={timezone}"]
    compile_args = mvn + ["-DskipTests", "test-compile"]
    result = command(attempt, "compile", compile_args, module_path, 180, jdk)
    stages = [result]
    if result["returncode"] and module != "." and (checkout / "pom.xml").exists():
        result = command(
            attempt, "reactor", mvn + ["-pl", module, "-am", "-DskipTests", "-Dmaven.javadoc.skip=true", "install"],
            checkout, 300, jdk,
        )
        stages.append(result)
    if result["returncode"] and re.search(r"invalid (?:target|source) release|requires Java (?:11|17|21)|UnsupportedClassVersionError", log_text(result), re.I):
        jdk = 21 if re.search(r"(?:release|Java) (?:17|21)\b|class file version (?:61|65)\.", log_text(result)) else 11
        result = command(attempt, f"compile-jdk{jdk}", compile_args, module_path, 180, jdk)
        stages.append(result)
    if result["returncode"]:
        return {"state": "build-timeout" if result["returncode"] == 124 else "build-failed", "stages": stages}
    baseline = command(attempt, "baseline", mvn + ["test"], module_path, 220, jdk)
    stages.append(baseline)
    if baseline["returncode"] or not test_count(log_text(baseline)):
        return {"state": "baseline-timeout" if baseline["returncode"] == 124 else "baseline-failed", "stages": stages}
    covered = set()
    reports = attempt / "baseline-reports"
    reports.mkdir()
    for report in (module_path / "target/surefire-reports").glob("TEST-*.xml"):
        data = report.read_bytes()
        (reports / report.name).write_bytes(data)
        for test in ET.fromstring(data).iter("testcase"):
            if test.find("skipped") is None and test.get("classname") and test.get("name"):
                covered.add(f"{test.get('classname')}.{test.get('name').split('[')[0]}")
    if tool == "OD":
        result = detect_od(mvn, module_path, attempt, stages, jdk, detector_limit)
    else:
        result = detect_id(mvn, module_path, attempt, stages, jdk, detector_limit)
    return dict(result, baseline_tests=sorted(covered))


def detect_od(mvn, module, attempt, stages, jdk, limit=420):
    artifacts = module / ".dtfixingtools"
    args = mvn + [
        OD + ":detect", "-Ddetector.detector_type=random-class-method", "-Ddt.randomize.rounds=20", "-Ddt.seed=42",
    ]
    for retry in (False, True):
        if artifacts.exists():
            artifacts.rename(attempt / f"od-preserved-{time.time_ns()}")
        result = command(
            attempt, "idflakies-relaxed" if retry else "idflakies",
            args + (["-Ddt.detector.original_order.all_must_pass=false"] if retry else []),
            module, limit, jdk,
        )
        stages.append(result)
        if retry or "NoPassingOrderException" not in log_text(result):
            break
    output = attempt / "od-artifacts"
    if artifacts.exists():
        artifacts.rename(output)
    rounds, confirmations = replay_od_orders(mvn, module, output, attempt, stages, jdk)
    return {"state": "complete" if result["returncode"] == 0 and rounds == 20 else "detector-incomplete",
            "rounds": rounds, "stages": stages, "candidates": confirmations}


def replay_od_orders(mvn, module, output, attempt, stages, jdk, names=None):
    rounds = sorted(output.glob("detection-results/random-class-method/round*.json"),
                    key=lambda p: int(p.stem.removeprefix("round")))
    candidates = {}
    for path in rounds:
        for candidate in json.loads(path.read_text())["filteredTests"]["dts"]:
            candidates.setdefault(candidate["name"], (path.stem, candidate))
    confirmations = []
    for name, (round_name, candidate) in candidates.items():
        if names is not None and name not in names:
            continue
        prefix = attempt / f"od-confirm-{len(confirmations)}"
        outcomes = []
        for variant in ("intended", "revealed"):
            order = prefix.with_suffix(f".{variant}.order")
            output_json = prefix.with_suffix(f".{variant}.json")
            observed = candidate[variant]
            saved_run = output / "test-runs" / "results" / observed["testRunId"]
            if saved_run.exists():
                sequence = json.loads(saved_run.read_text())["testOrder"]
            else:
                sequence = observed["order"]
                if name not in sequence:
                    sequence = [*sequence, name]
            order.write_text("\n".join(sequence) + "\n")
            replay = command(
                attempt, "od-replay", mvn + [OD + ":replay", f"-Dreplay.path={order}", f"-Dreplay.output_path={output_json}"],
                module, 110, jdk,
            )
            stages.append(replay)
            outcome = json.loads(output_json.read_text())["results"].get(name, {}).get("result") if output_json.exists() else None
            outcomes.append(outcome)
        verified = list(output.glob(f"detection-results/random-class-method-verify/{round_name}.json/{name}-*.json"))
        confirmations.append({
            "test": name, "orders": round_name, "replay": outcomes, "tool_verifications": len(verified),
            "confirmed": outcomes[0] is not None and outcomes[1] is not None and
            ((outcomes[0] == "PASS") != (outcomes[1] == "PASS")) and len(verified) >= 2,
        })
    return len(rounds), confirmations


def detect_id(mvn, module, attempt, stages, jdk, limit=420):
    output = attempt / "id-artifacts"
    artifacts = module / ".nondex"
    if artifacts.exists():
        artifacts.rename(attempt / "id-preserved")
    args = mvn + [ID, "-DnondexMode=ONE"]
    result = command(attempt, "nondex", args + [
        "-DnondexRuns=10", "-DnondexSeed=20261208",
    ], module, limit, jdk)
    stages.append(result)
    if artifacts.exists():
        artifacts.rename(output)
    candidates = defaultdict(set)
    for failed in output.glob("*/failures"):
        config = failed.with_name("config")
        match = re.search(r"(?m)^nondexSeed=(\d+)", config.read_text()) if config.exists() else None
        if match:
            for test in failed.read_text().splitlines():
                if "#" in test:
                    candidates[test].add(int(match[1]))
    text = log_text(result)
    complete = "Across all seeds:" in text and "All tests pass without NonDex shuffling" in text and len(
        re.findall(r"(?m)^nondexSeed=", text)
    ) >= 11
    confirmations = []
    for test, seeds in sorted(candidates.items()):
        seed = min(seeds)
        outcomes = []
        for repetition in range(3):
            replay = command(attempt, "id-replay", args + [
                "-DnondexRuns=1", f"-DnondexSeed={seed}", f"-Dtest={test}",
            ], module, 100, jdk)
            stages.append(replay)
            if artifacts.exists():
                artifacts.rename(attempt / f"id-confirm-{len(confirmations)}-{repetition}")
            text = log_text(replay)
            outcomes.append("All tests pass without NonDex shuffling" in text and
                            test in text.partition("Across all seeds:")[2])
        confirmations.append({"test": test.replace("#", "."), "seed": seed, "screening_seeds": sorted(seeds),
                              "replay": outcomes, "confirmed": all(outcomes)})
    return {"state": "complete" if complete else "detector-incomplete", "stages": stages, "candidates": confirmations}


def group_sets(records):
    result = {}
    for keys in (("repo",), ("repo", "sha"), ("repo", "sha", "module")):
        od, id_ = (
            {tuple(row[k] for k in keys) for row in records if row["category"] == category}
            for category in ("OD", "ID")
        )
        result["/".join(keys)] = [len(od), len(id_), len(od & id_), len(od | id_)]
    return result


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("phase", choices=["resolve", "execute", "inventory"])
    parser.add_argument("--workers", type=int, default=2)
    parser.add_argument("--cached", action="store_true", help="Rebuild the mapping from recorded checkout checks")
    parser.add_argument("--wait-for-lock", action="store_true", help="Wait for the earlier execution queue to finish")
    args = parser.parse_args()
    if args.phase == "inventory":
        inventory = [
            dict(repo=r["repository"], sha=r["sha"], module=r["module"], category="OD" if r["category"] == "4" else "ID")
            for r in rows()
        ]
        for level in (1, 2, 3):
            keys = ("repo", "sha", "module")[:level]
            print("/".join(keys), group_sets([r for r in inventory if all(r[k] for k in keys)])["/".join(keys)])
    elif args.phase == "resolve":
        payload = resolve(args.workers, args.cached)
        print(group_sets(payload["verified"] + payload["subject_only"]), flush=True)
    else:
        with (OUT / "execute.lock").open("w") as lock:
            fcntl.flock(lock, fcntl.LOCK_EX | (0 if args.wait_for_lock else fcntl.LOCK_NB))
            payload = json.loads((OUT / "resolution.json").read_text())
            revisions = defaultdict(list)
            for row in payload["verified"] + payload.get("subject_only", []):
                revisions[row["repo"], row["sha"]].append(row)
            with ThreadPoolExecutor(max_workers=args.workers) as executor:
                for _ in executor.map(execute_revision, sorted(revisions.items())):
                    pass


if __name__ == "__main__":
    main()
