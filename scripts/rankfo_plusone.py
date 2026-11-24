#!/usr/bin/env python3
"""RankFO "Plus One" (combined: failing-order score minus passing-order score) on our own iDFlakies detect orders.

For each victim, every other test gets +1 for each failing order in which it runs before the victim and -1 for each
passing order in which it runs before the victim (RankF, ICSE 2025, Sec. on RankFO). We then report the rank of the
polluter found by iDFlakies minimize (iFixFlakies delta debugging). Ties are reported as best / worst / expected rank, and with RankF's alphabetical tie-break.

Usage: python3 scripts/rankfo_plusone.py <marine-api>/.dtfixingtools results/idflakies-marine-minimize-summary.csv
"""
import csv
import json
import sys
from pathlib import Path

dt, summ = Path(sys.argv[1]), sys.argv[2]
runs = dt / "test-runs" / "results"
ids = [(dt / "detection-results" / "original-results-ids").read_text().split()[0]]
for i in range(100):
    f = dt / "detection-results" / "random-class-method" / f"round{i}.json"
    if f.exists():
        ids.append(json.loads(f.read_text())["testRunIds"][0])
orders = [json.loads((runs / i).read_text()) for i in ids]
print(f"orders used: {len(orders)} (original + {len(orders) - 1} detect rounds)")

out = []
for r in csv.DictReader(open(summ)):
    full = next(t for t in orders[0]["testOrder"] if t.endswith("." + r["victim"]))
    pol = next(t for t in orders[0]["testOrder"] if t.endswith("." + r["polluter"]))
    score, nfail = {t: 0 for t in orders[0]["testOrder"] if t != full}, 0
    for o in orders:
        res = o["results"].get(full, {}).get("result")
        if res is None:
            continue
        sign = 1 if res != "PASS" else -1
        nfail += sign == 1
        for t in o["testOrder"][: o["testOrder"].index(full)]:
            score[t] += sign
    s = score[pol]
    better = sum(v > s for v in score.values())
    ties = sum(v == s for v in score.values())
    best, worst = better + 1, better + ties
    alpha = better + 1 + sum(v == s and t < pol for t, v in score.items())  # RankF breaks ties alphabetically
    out.append((r["victim"], nfail, len(score), s, best, worst, (best + worst) / 2, alpha))

print("victim,failing_orders,candidates,polluter_score,rank_best,rank_worst,rank_expected,rank_alphabetical_tiebreak")
for row in out:
    print(",".join(map(str, row)))
