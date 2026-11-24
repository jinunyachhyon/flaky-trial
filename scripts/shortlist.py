#!/usr/bin/env python3
"""Shortlist IDoFT (project, SHA Detected) pairs for NonDex (ID) and iDFlakies (OD) runs.

Filters: Module Path == ".", Status in {"", "Accepted", "Opened"}.
Outputs two rankings (ID count; OD+OD-Vic+OD-Brit count) to stdout and results/shortlist_{id,od}.csv.
"""
import csv
import sys
from collections import defaultdict
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
CSV = ROOT / "tools/idoft/pr-data.csv"
OUT = ROOT / "results"
OK_STATUS = {"", "Accepted", "Opened"}
OD_CATS = {"OD", "OD-Vic", "OD-Brit"}
TOP = int(sys.argv[1]) if len(sys.argv) > 1 else 25

rows = list(csv.DictReader(open(CSV, newline="", encoding="utf-8")))
TEST = "Fully-Qualified Test Name (packageName.ClassName.methodName)"
kept = [r for r in rows if r["Module Path"].strip() == "." and r["Status"].strip() in OK_STATUS]
print(f"rows total={len(rows)} kept(module='.', status ok)={len(kept)}")

def rank(cats, name):
    groups = defaultdict(lambda: {"tests": set(), "classes": set(), "status": defaultdict(int)})
    for r in kept:
        # Category can be compound (e.g. "NDOD;TD"); count a row if any part matches.
        if set(c.strip() for c in r["Category"].split(";")) & cats:
            g = groups[(r["Project URL"].strip(), r["SHA Detected"].strip())]
            t = r[TEST].strip()
            g["tests"].add(t)
            g["classes"].add(t.rsplit(".", 1)[0])
            g["status"][r["Status"].strip() or "blank"] += 1
    ranked = sorted(groups.items(), key=lambda kv: -len(kv[1]["tests"]))
    path = OUT / f"shortlist_{name}.csv"
    OUT.mkdir(exist_ok=True)
    with open(path, "w", newline="") as f:
        w = csv.writer(f)
        w.writerow(["project_url", "sha_detected", "n_tests", "n_classes", "status_counts"])
        for (url, sha), g in ranked:
            w.writerow([url, sha, len(g["tests"]), len(g["classes"]),
                        ";".join(f"{k}={v}" for k, v in sorted(g["status"].items()))])
    print(f"\n== {name.upper()} ({'/'.join(sorted(cats))}): {len(ranked)} (project, sha) pairs -> {path.relative_to(ROOT)}")
    for (url, sha), g in ranked[:TOP]:
        st = ",".join(f"{k}={v}" for k, v in sorted(g["status"].items()))
        print(f"{len(g['tests']):4d} tests {len(g['classes']):3d} cls  {sha[:10]}  {url}  [{st}]")

rank({"ID"}, "id")
rank(OD_CATS, "od")
