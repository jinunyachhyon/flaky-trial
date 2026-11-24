#!/usr/bin/env python3
"""Build the FlakyLens linking input: source code of our tool-confirmed flaky tests + non-flagged controls.

Each test is emitted in two formats that differ ONLY in indentation:
  - indented: as it appears in the source file (class-member indentation), like FlakyLens's non-flaky snippets
  - dedented: common leading indentation removed (textwrap.dedent), like FlakyLens's flaky snippets
JUnit 3 methods (no @Test) get "@Test" prepended in both variants so they match FlakyLens's input distribution.

Output: results/flakylens-linking-input.csv
"""
import csv
import random
import re
import textwrap
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
OUT = ROOT / "results" / "flakylens-linking-input.csv"
N_CONTROLS = 30
random.seed(0)

SIG = re.compile(r"^\s*public\s+void\s+(\w+)\s*\(")


def method_blocks(path):
    """Yield (method_name, source_text) for every public void method in a Java file."""
    lines = path.read_text(encoding="utf-8", errors="replace").split("\n")
    for i, line in enumerate(lines):
        m = SIG.match(line)
        if not m:
            continue
        start = i
        while start > 0 and lines[start - 1].strip().startswith("@"):
            start -= 1
        text = "\n".join(lines[start:])
        body_start = text.find("{", text.find(m.group(1)))
        if body_start < 0:
            continue
        depth, j, n = 0, body_start, len(text)
        while j < n:
            c = text[j]
            if text.startswith("//", j):
                j = text.find("\n", j)
                j = n if j < 0 else j
                continue
            if text.startswith("/*", j):
                j = text.find("*/", j + 2)
                j = n if j < 0 else j + 2
                continue
            if c in "\"'":
                k = j + 1
                while k < n and text[k] != c:
                    k += 2 if text[k] == "\\" else 1
                j = k + 1
                continue
            if c == "{":
                depth += 1
            elif c == "}":
                depth -= 1
                if depth == 0:
                    yield m.group(1), text[: j + 1]
                    break
            j += 1


def index_tests(test_root):
    """Map simple class name -> {method: code}; also keep file path for superclass lookup."""
    idx = {}
    for f in test_root.rglob("*.java"):
        idx[f.stem] = {"path": f, "methods": dict(method_blocks(f))}
    return idx


def resolve(idx, cls, meth):
    """Find method code in the class or its superclasses (via 'extends')."""
    seen = set()
    while cls and cls in idx and cls not in seen:
        seen.add(cls)
        if meth in idx[cls]["methods"]:
            return cls, idx[cls]["methods"][meth]
        m = re.search(r"class\s+\w+\s+extends\s+(\w+)", idx[cls]["path"].read_text(errors="replace"))
        cls = m.group(1) if m else None
    return None, None


def variants(code):
    if "@Test" not in code:
        first = len(code) - len(code.lstrip())
        code = code[:first] + "@Test\n" + code[:first] + code.lstrip()
    return {"indented": code, "dedented": textwrap.dedent(code)}


rows, seen_code = [], set()


def add(project, fq_name, tool_label, idx):
    cls, meth = fq_name.split(".")[-2:]
    owner, code = resolve(idx, cls, meth)
    if code is None:
        print("NOT FOUND:", project, fq_name)
        return
    key = (project, code)
    dup = key in seen_code
    seen_code.add(key)
    for v, c in variants(code).items():
        rows.append({"project": project, "test_name": fq_name, "defined_in": owner, "tool_label": tool_label,
                     "variant": v, "duplicate_code": dup, "full_code": c})


# commons-jxpath: 15 NonDex-flagged (ID) tests
jx = index_tests(ROOT / "projects/commons-jxpath/src/test")
nd = list(csv.DictReader(open(ROOT / "results/nondex-jxpath-run2-tests.csv")))
flagged_jx = {r["test"] for r in nd}
for r in nd:
    add("commons-jxpath", r["test"], "ID(NonDex)", jx)
cands = sorted(f"{c}.{m}" for c, d in jx.items() for m in d["methods"]
               if m.startswith("test") and not any(t.endswith(f"{c}.{m}") for t in flagged_jx)
               and c.endswith("Test"))
for t in random.sample(cands, min(N_CONTROLS, len(cands))):
    add("commons-jxpath", t, "not_flagged(NonDex,10 seeds)", jx)

# marine-api: 12 iDFlakies-confirmed OD tests
ma = index_tests(ROOT / "projects/marine-api/src/test")
od = open(ROOT / "results/idflakies-marine-run1-list.txt").read().split()
for t in od:
    add("marine-api", t, "OD(iDFlakies)", ma)
od_short = {".".join(t.split(".")[-2:]) for t in od}
cands = sorted(f"{c}.{m}" for c, d in ma.items() for m, code in d["methods"].items()
               if "@Test" in code and f"{c}.{m}" not in od_short)
for t in random.sample(cands, min(N_CONTROLS, len(cands))):
    add("marine-api", t, "not_flagged(iDFlakies,20 rounds)", ma)

OUT.parent.mkdir(exist_ok=True)
with open(OUT, "w", newline="", encoding="utf-8") as f:
    w = csv.DictWriter(f, fieldnames=list(rows[0].keys()))
    w.writeheader()
    w.writerows(rows)
print(f"wrote {len(rows)} rows ({len(rows)//2} tests x 2 variants) -> {OUT.relative_to(ROOT)}")
