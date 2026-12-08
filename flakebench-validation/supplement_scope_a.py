"""Check original fix references when the companion points at the repaired test."""
import concurrent.futures
import json
import re
import subprocess
from collections import defaultdict
from pathlib import Path
from urllib.parse import urlencode
from xml.etree import ElementTree as ET
from zipfile import ZipFile

from scope_a import OUT, ROOT, SHA, command, git_output, repo_dir, resolve_revision, row_names, rows, write_json

PROVENANCE = OUT / "historical-recovery"
HADOOP = "https://github.com/apache/hadoop"
NS = {"x": "http://schemas.openxmlformats.org/spreadsheetml/2006/main"}


def svn_revisions():
    with ZipFile(ROOT / "data/FlakyCat.xlsx") as source:
        strings = [
            "".join(piece.text or "" for piece in item.findall(".//x:t", NS))
            for item in ET.fromstring(source.read("xl/sharedStrings.xml"))
        ]
        data = ET.fromstring(source.read("xl/worksheets/sheet2.xml"))
    revisions = {}
    for row in data.findall(".//x:row", NS):
        cells = {}
        for cell in row:
            value = cell.findtext("x:v", namespaces=NS)
            if value is not None:
                cells[cell.get("r").rstrip("0123456789")] = strings[int(value)] if cell.get("t") == "s" else value
        if cells.get("A") == "hadoop" and cells.get("C") == "Test order dependency":
            for method in cells["H"].split(";"):
                revisions[method.strip()] = cells["B"]
    return revisions


def find_fix(revision):
    endpoint = "https://api.github.com/search/commits?" + urlencode({
        "q": f"{revision} repo:apache/hadoop", "per_page": 10,
    })
    result = command(PROVENANCE, f"svn-{revision}",
                     ["curl", "-fsSL", "--max-time", "35", "-H", "Accept: application/vnd.github+json", endpoint],
                     ROOT, 45)
    if result["returncode"]:
        return None
    response, _ = json.JSONDecoder().raw_decode((ROOT / result["log"]).read_text().lstrip())
    hits = [entry["sha"] for entry in response.get("items", []) if
            re.search(r"git-svn-id: .*@" + revision + r"\b", entry["commit"]["message"])]
    return hits[0] if len(hits) == 1 else None


def find_parent(repo, sha):
    checkout = repo_dir(repo, sha) / "checkout"
    if checkout.exists() and git_output(checkout, "rev-parse", "HEAD") == sha:
        return next((line.split()[1] for line in git_output(checkout, "cat-file", "-p", sha).splitlines()
                     if line.startswith("parent ")), None)
    for log in sorted(PROVENANCE.glob(f"parent-{sha[:12]}-*.log"), reverse=True):
        text = log.read_text().lstrip()
        if text.startswith("{"):
            response, _ = json.JSONDecoder().raw_decode(text)
            if response.get("sha") == sha:
                return next((entry["sha"] for entry in response.get("parents", [])), None)
    endpoint = f"https://api.github.com/repos/{repo.removeprefix('https://github.com/')}/commits/{sha}"
    result = command(PROVENANCE, f"parent-{sha[:12]}",
                     ["curl", "-fsSL", "--max-time", "35", endpoint], ROOT, 45)
    if result["returncode"]:
        return None
    response, _ = json.JSONDecoder().raw_decode((ROOT / result["log"]).read_text().lstrip())
    return next((entry["sha"] for entry in response.get("parents", [])), None)


def recover(item):
    (repo, fix), selected = item
    parent = find_parent(repo, fix)
    if not parent or not SHA.fullmatch(parent):
        return []
    matches = resolve_revision(((repo, parent), selected))
    results = [dict(match, recovery_fix=fix, evidence="pre-fix parent with matching historical source snippet")
               for match in matches if match["evidence"] == "historical source snippet"]
    matched = {r["row"] for r in results}
    logs = sorted(PROVENANCE.glob(f"parent-{fix[:12]}-*.log"), reverse=True)
    if repo != HADOOP or not logs:
        return results
    response, _ = json.JSONDecoder().raw_decode(logs[0].read_text().lstrip())
    checkout = repo_dir(repo, parent) / "checkout"
    for row in selected:
        number = int(row["row_number"])
        if number in matched:
            continue
        cls, method = row_names(row)
        files = [
            f["filename"] for f in response.get("files", [])
            if f["filename"].endswith(f"/{cls}.java")
            and re.search(r"\b" + re.escape(method) + r"\s*\(", f.get("patch", ""))
            and (checkout / f["filename"]).is_file()
        ]
        if len(files) != 1:
            continue
        source = (checkout / files[0]).read_text(errors="replace")
        package = re.search(r"(?m)^\s*package\s+([\w.]+)\s*;", source)
        if not package or not re.search(r"\bvoid\s+" + re.escape(method) + r"\s*\(", source):
            continue
        module = files[0].split("/src/test/java/", 1)[0]
        if not (checkout / module / "pom.xml").is_file():
            continue
        results.append({"row": number, "repo": repo, "sha": parent, "module": module,
                        "category": "OD", "test": f"{package[1]}.{cls}.{method}", "source": files[0],
                        "recovery_fix": fix, "evidence": "FlakyCat SVN repair links exact test in diff and pre-fix source"})
    return results


def main(cached=False):
    all_rows = {int(row["row_number"]): row for row in rows()}
    queue = defaultdict(list)
    for number, repo, fix in (
        (13, "https://github.com/MundaneImmortal/pair-distribution-app", "885a3c7c68ec496f28bb038c652f370d37e09c26"),
        (84, "https://github.com/stanfordnlp/CoreNLP", "a53d57c1518d78eb8364553b8d75c53021e46f8d"),
    ):
        queue[repo, fix].append(all_rows[number])
    if cached:
        for link in json.loads((PROVENANCE / "fix-links.json").read_text()):
            queue[link["repo"], link["fix_sha"]] = [all_rows[int(n)] for n in link["rows"]]
    else:
        svn = svn_revisions()
        by_revision = defaultdict(list)
        for row in all_rows.values():
            _, method = row_names(row)
            if row["repository"] == HADOOP and row["category"] == "4" and method in svn:
                by_revision[svn[method]].append(row)
        for revision, selected in sorted(by_revision.items()):
            fix = find_fix(revision)
            if fix:
                queue[HADOOP, fix].extend(selected)
    write_json(PROVENANCE / "fix-links.json", [
        {"repo": repo, "fix_sha": fix, "rows": [r["row_number"] for r in selected]}
        for (repo, fix), selected in queue.items()
    ])
    with concurrent.futures.ThreadPoolExecutor(max_workers=2) as pool:
        results = [r for matches in pool.map(recover, queue.items()) for r in matches]
    write_json(PROVENANCE / "matches.json", results)
    print(f"Recovered {len(results)} source matches at documented fix parents.")


if __name__ == "__main__":
    import sys
    main("--cached" in sys.argv)
