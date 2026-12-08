"""Consolidate Scope A evidence without counting unresolved rows as negatives."""
import csv
import json
import os
import re
from collections import Counter, defaultdict
from pathlib import Path

from scope_a import OUT, PILOTS, ROOT, SHA, group_sets, normalized, repo_dir, row_names, rows

CATEGORY = {"OD": "4", "ID": "3"}


def read_csv(path):
    with path.open() as source:
        return list(csv.DictReader(source))


def read_json(path):
    return json.loads(path.read_text())


def write_csv(path, columns, entries):
    temporary = path.with_suffix(f".{os.getpid()}.tmp")
    with temporary.open("w", newline="") as target:
        writer = csv.DictWriter(target, fieldnames=columns)
        writer.writeheader()
        writer.writerows(entries)
    temporary.replace(path)


def pilot_candidates(tool):
    pilot = ROOT / "pilot"
    replay = OUT / "pilot-confirmation"
    if tool == "OD":
        round_path = pilot / "marine-retry/checkout/.dtfixingtools/detection-results/random-class-method/round2.json"
        verify = round_path.parent.parent / "random-class-method-verify/round2.json"
        for entry in read_json(round_path)["filteredTests"]["dts"]:
            name = entry["name"]
            checks = [(status, list(verify.glob(f"{name}-{status}-*.json"))) for status in ("PASS", "ERROR")]
            confirmed = all(paths for _, paths in checks)
            if name.endswith(".testCreateWithTwo") and (replay / "marine-retry/result.json").exists():
                confirmed = confirmed and read_json(replay / "marine-retry/result.json")["confirmed"]
            yield {"test": name, "confirmed": confirmed, "evidence": str(round_path.relative_to(ROOT))}
    else:
        report = pilot / "mapper-core/nondex.log"
        summary = report.read_text(errors="replace").partition("Across all seeds:")[2]
        for test in re.findall(r"(?m)^\[INFO\] (\S+#\S+)$", summary):
            name = test.replace("#", ".")
            if test.endswith("#testCompositeKeys"):
                evidence = pilot / "mapper-core/confirmation"
                confirmed = all("All tests pass without NonDex shuffling" in
                                (evidence / f"isolated-{i}.log").read_text(errors="replace") for i in (1, 2, 3))
            else:
                evidence = replay / "mapper-core" / name / "result.json"
                confirmed = evidence.exists() and read_json(evidence)["confirmed"]
            yield {"test": name, "confirmed": confirmed, "evidence": str(evidence.relative_to(ROOT))}


def known_datasets():
    idoft = defaultdict(set)
    for filename in ("pr-data.csv", "gr-data.csv"):
        for row in read_csv(ROOT / "data/idoft" / filename):
            name = row["Fully-Qualified Test Name (packageName.ClassName.methodName)"]
            idoft[row["Project URL"].rstrip("/").lower(), name].add((row["SHA Detected"], row["Category"]))
    cat = defaultdict(set)
    tree = read_json(ROOT / "data/flakycat-tree.json")
    for entry in tree["tree"]:
        if "/test_files_v0/" not in entry["path"]:
            continue
        key, _, label = Path(entry["path"]).stem.partition("@")
        project, _, suffix = key.partition(".")
        cat[(project.lower(), suffix)].add(label.strip())
    return idoft, cat


def benchmark_links(repo, sha, name, checkout, by_repo, resolved_index):
    cls, method = name.split(".")[-2:]
    source_path = None
    for path in checkout.rglob(f"{cls}.java"):
        if "target" not in path.parts and "/test/" in str(path):
            package = re.search(r"(?m)^\s*package\s+([\w.]+)\s*;", path.read_text(errors="replace"))
            if package and name.startswith(f"{package[1]}.{cls}."):
                source_path = path
                break
    source = normalized(source_path.read_text(errors="replace")) if source_path else ""
    linked = []
    possible = []
    resolved = resolved_index.get((repo, sha, name), set())
    for row in by_repo[repo]:
        number = int(row["row_number"])
        if number in resolved:
            linked.append(row)
            continue
        cls_hint, method_hint = row_names(row)
        if method_hint != method or (cls_hint and cls_hint != cls):
            continue
        embedded = row["test_name"].split(".")[0]
        if SHA.fullmatch(embedded) and embedded != sha:
            continue
        snippet = normalized(row["full_code"])
        if len(snippet) > 20 and snippet in source:
            linked.append(row)
        else:
            possible.append(str(number))
    return linked, possible


def main():
    payload = read_json(OUT / "resolution.json")
    verified = payload["verified"]
    selected = verified + payload.get("subject_only", [])
    records = {}
    for path in (OUT / "repos").glob("*/*/runs/*/*.json"):
        status = read_json(path)
        key = tuple(status["subject"])
        records[key] = dict(status, evidence=str(path.relative_to(ROOT)))
    queue = {
        (r["repo"], r["sha"], r["module"], r["category"])
        for r in selected
    }
    index = {r["row"]: r for r in verified}
    resolved_index = defaultdict(set)
    for r in verified:
        resolved_index[r["repo"], r["sha"], r["test"]].add(r["row"])
    for key, pilot in PILOTS.items():
        if key in queue:
            records[key] = dict(records.get(key, {}), state="reused", evidence=f"pilot/{pilot}",
                                candidates=list(pilot_candidates(key[3])))

    manifest = read_csv(ROOT / "subjects.csv")
    raw = read_csv(ROOT / "data/FlakeBench_dataset.csv")
    by_repo = defaultdict(list)
    for row, source in zip(manifest, raw, strict=True):
        by_repo[row["repository"]].append(dict(row, full_code=source["full_code"]))
    idoft, cat = known_datasets()

    results = []
    candidates = {}
    for key, status in sorted(records.items()):
        repo, sha, module, tool = key
        checkout = repo_dir(repo, sha) / "checkout"
        for candidate in status.get("candidates", []):
            name = candidate["test"]
            related, possible = benchmark_links(repo, sha, name, checkout, by_repo, resolved_index)
            confirmed = candidate["confirmed"]
            categories = sorted({row["label"] for row in related})
            labels = []
            if any(row["category"] == CATEGORY[tool] for row in related):
                labels.append("same category")
            if any(row["category"] not in {"5", CATEGORY[tool]} for row in related):
                labels.append("other flaky category")
            if any(row["category"] == "5" for row in related):
                labels.append("non-flaky label")
            if not related:
                labels.append("possible benchmark match" if possible else "no benchmark match")
            previous = sorted(idoft[repo.lower(), name])
            if any(s == sha for s, _ in previous):
                known = "same SHA"
            elif previous:
                known = "other SHA"
            else:
                known = ""
            short = ".".join(name.split(".")[-2:])
            upstream = sorted(cat[repo.rsplit("/", 1)[-1].lower(), short] |
                              cat[repo.rsplit("/", 1)[-1].lower(), sha + "." + name.split(".")[-1]])
            results.append({
                "category": tool, "state": "confirmed" if confirmed else "unconfirmed",
                "repository": repo, "sha": sha, "module": module, "test": name,
                "benchmark_relationship": "; ".join(labels), "benchmark_labels": "; ".join(categories),
                "benchmark_rows": "; ".join(row["row_number"] for row in related),
                "possible_benchmark_rows": "; ".join(possible), "idoft": known,
                "idoft_entries": json.dumps(previous), "flakycat_name_match": "; ".join(upstream),
                "potentially_undocumented": "yes" if confirmed and not (previous or upstream or related or possible) else "",
                "evidence": candidate.get("evidence", status["evidence"]),
            })
            candidates[(*key, name)] = confirmed

    decisions = []
    for row in rows():
        n = int(row["row_number"])
        category = "OD" if row["category"] == "4" else "ID"
        link = index.get(n)
        state = "ambiguous historical mapping" if str(n) in payload["ambiguous"] else "unresolved historical mapping"
        evidence = ""
        if link:
            key = link["repo"], link["sha"], link["module"], category
            record = records.get(key, {})
            state = record.get("state", "pending")
            evidence = record.get("evidence", "")
            detection = candidates.get((*key, link["test"]))
            if detection is True:
                state = "reproduced"
            elif detection is False:
                state = "unconfirmed candidate"
            elif state in {"complete", "reused"}:
                state = "unreproduced" if link["test"] in record.get("baseline_tests", []) else "suite coverage unverified"
        decisions.append({
            "row": n, "id": row["id"], "category": category, "original_test": row["test_name"],
            "repository": row["repository"], "sha": link["sha"] if link else row["sha"],
            "module": link["module"] if link else row["module"], "test": link["test"] if link else "",
            "state": state, "evidence": evidence,
        })

    write_csv(OUT / "validation.csv", list(decisions[0]), decisions)
    columns = [
        "category", "state", "repository", "sha", "module", "test", "benchmark_relationship",
        "benchmark_labels", "benchmark_rows", "possible_benchmark_rows", "idoft", "idoft_entries",
        "flakycat_name_match", "potentially_undocumented", "evidence",
    ]
    write_csv(OUT / "detections.csv", columns, results)
    executions = Counter((key[3], records.get(key, {}).get("state", "pending")) for key in queue)
    write_csv(OUT / "executions.csv", ["repository", "sha", "module", "category", "state", "evidence"], [
        dict(zip(("repository", "sha", "module", "category"), key),
             state=records.get(key, {}).get("state", "pending"), evidence=records.get(key, {}).get("evidence", ""))
        for key in sorted(queue)
    ])
    stats = group_sets(selected)
    report = [
        "# Scope A execution report", "",
        "Scope A comprises 93 OD and 41 ID benchmark rows. The raw ID label in FlakeBench is unordered collections.",
        "The unit of execution is one assigned detector per repository, full SHA and module.", "",
        "| Verified selection | OD | ID | Overlap | Union |", "|---|---:|---:|---:|---:|",
    ]
    for key, counts in stats.items():
        report.append("| " + key + " | " + " | ".join(map(str, counts)) + " |")
    report += ["", f"The resolved queue assigns **{len(queue)} detector invocations**, including two qualifying pilot executions when mapped.",
               f"There are {len(payload['ambiguous'])} ambiguous rows and {len(payload['unresolved'])} unresolved rows.",
               "Additional assignments may follow resolution of those rows.", "", "## Outcome counts", "",
               "| Detector execution state | OD | ID |", "|---|---:|---:|"]
    for state in sorted({s for _, s in executions}):
        report.append(f"| {state} | {executions['OD', state]} | {executions['ID', state]} |")
    complete_count = sum(n for (_, state), n in executions.items() if state in {"complete", "reused"})
    report += ["", f"**{complete_count} of {len(queue)} assigned detector executions** completed, including reused pilot evidence."]
    report += ["", "| Benchmark row outcome | OD | ID |", "|---|---:|---:|"]
    decisions_counts = Counter((d["category"], d["state"]) for d in decisions)
    for state in sorted({s for _, s in decisions_counts}):
        report.append(f"| {state} | {decisions_counts['OD', state]} | {decisions_counts['ID', state]} |")
    report += ["", "### What did we confirm?", "",
               "Each case is a test at a specific commit. Confirmed means we verified the flakiness. "
               "The total includes tests already listed in FlakeBench.", "",
               "| Result | OD | ID |", "|---|---:|---:|"]
    for label, predicate in (
        ("Total confirmed flaky cases", lambda r: r["state"] == "confirmed"),
        ("Same flaky label only", lambda r: r["state"] == "confirmed" and r["benchmark_relationship"] == "same category"),
        ("Both the same flaky label and a non-flaky label",
         lambda r: r["state"] == "confirmed" and r["benchmark_relationship"] == "same category; non-flaky label"),
        ("Non-flaky label only", lambda r: r["state"] == "confirmed" and r["benchmark_relationship"] == "non-flaky label"),
        ("No matching test found in FlakeBench",
         lambda r: r["state"] == "confirmed" and r["benchmark_relationship"] == "no benchmark match"),
        ("Possible FlakeBench match still to check",
         lambda r: r["state"] == "confirmed" and r["benchmark_relationship"] == "possible benchmark match"),
    ):
        counts = Counter(r["category"] for r in results if predicate(r))
        report.append(f"| {label} | {counts['OD']} | {counts['ID']} |")
    report += ["", "Each case appears in one group below the total. A possible match looks like the same test by name, but its identity is still uncertain. See detections.csv for case details."]
    logical = {
        (r["category"], r["repository"], r["module"], r["test"])
        for r in results if r["state"] == "confirmed"
    }
    report += ["", f"Collapsing revisions by repository, module and test yields {sum(r[0] == 'OD' for r in logical)} unique confirmed OD tests and {sum(r[0] == 'ID' for r in logical)} unique confirmed ID tests."]
    novelty = {
        (r["category"], r["repository"], r["module"], r["test"])
        for r in results if r["potentially_undocumented"] == "yes"
    }
    report += ["", f"The potentially undocumented cases represent {sum(r[0] == 'OD' for r in novelty)} OD and {sum(r[0] == 'ID' for r in novelty)} ID tests after collapsing revisions.",
               "Benchmark reproduction counts require the assigned historical revision. The detection table can also link matching benchmark source at other evaluated revisions."]
    confirmed_counts = Counter(r["category"] for r in results if r["state"] == "confirmed")
    report += ['', '**How to read the table**', '', f"- **Total confirmed:** We verified {confirmed_counts['OD']} OD and {confirmed_counts['ID']} ID cases, counting each commit separately. This includes tests already listed in FlakeBench.", '- **Same flaky label only:** We confirmed the OD or ID label FlakeBench already gave the test.', '- **Both labels:** Two FlakeBench rows match the test, one labelled OD and one labelled non-flaky. We confirmed OD.', '- **Non-flaky label only:** FlakeBench says non-flaky. We confirmed OD or ID.', '- **No match found:** We confirmed the test and found no matching entry in FlakeBench.', '- **Possible match:** We confirmed the flakiness. We still need to check whether the FlakeBench entry refers to the same test.']
    timed = [read_json(f) for f in OUT.rglob("*.json") if f.with_suffix(".log").exists()]
    phases = Counter()
    for entry in timed:
        phases[entry["stage"]] += entry["seconds"]
    report += ["", "## Measured command runtime", "",
               f"Completed Scope A commands used **{sum(phases.values()) / 60:.1f} summed wall minutes**, including fetches, builds, retries, detector runs and confirmations. Concurrent commands overlap in elapsed clock time. The reused pilot durations are recorded in the pilot report.",
               "", "| Stage | Summed wall seconds |", "|---|---:|"]
    report.extend(f"| {stage} | {seconds:.1f} |" for stage, seconds in sorted(phases.items()))
    detector_stamps = [
        int(Path(entry["log"]).stem.rsplit("-", 1)[1]) / 1e9
        for entry in timed if "/runs/" in entry["log"]
    ]
    if detector_stamps:
        report += ["", f"The recorded execution commands span {(max(detector_stamps) - min(detector_stamps)) / 60:.1f} elapsed minutes between first and latest completed command starts."]
    report += ["", "## Coverage and evidence", "",
               "The validation table distinguishes failed executions, incomplete test coverage and benchmark rows screened without reproduction. Original control revisions are unavailable; source-matched controls flag potential mislabelling at the evaluated revision.",
               "Novelty is provisional after checking the pinned IDoFT Maven and Gradle indexes and the FlakyCat file index. Parameterized and inherited names may still require manual reconciliation.",
               "Source resolution uses exact commit checkouts, whitespace-normalized snippet matching and corroborated source-dataset FQNs. Identical source across candidate revisions stays ambiguous. Results apply to evaluated modules and configurations.",
               "When the source record identifies a repair revision, the matching pre-fix parent is an explicit historical reconstruction. Both the repair SHA and execution SHA are preserved in the mapping.",
               "", "- [Row-level validation](scope-a/validation.csv)", "- [Detector executions](scope-a/executions.csv)",
               "- [All detections and dataset links](scope-a/detections.csv)", "- [Historical source resolution](scope-a/resolution.json)",
               "- [Reviewed findings and linked replays](scope-a/observations.md)",
               "- [Runner and reproduction commands](scope_a.py)", "- [Original pilot](pilot_results.md)", ""]
    destination = ROOT / "scope_a_report.md"
    temporary = destination.with_suffix(f".{os.getpid()}.tmp")
    temporary.write_text("\n".join(report))
    temporary.replace(destination)
    print(f"Reported {len(queue)} assignments, {len(records)} recorded executions and {len(results)} detections.")


if __name__ == "__main__":
    main()
