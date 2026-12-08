import csv
import json
import re
import xml.etree.ElementTree as ET
from collections import Counter, defaultdict
from pathlib import Path
from zipfile import ZipFile

ROOT = Path(__file__).resolve().parent
DATA = ROOT / "data"
SHA = re.compile(r"[0-9a-f]{40}")
NS = {"x": "http://schemas.openxmlformats.org/spreadsheetml/2006/main"}


def read_csv(path):
    with path.open(newline="", encoding="utf-8-sig") as source:
        return list(csv.DictReader(source))


def short_name(name):
    return ".".join(name.strip().rsplit(".", 2)[-2:])


def project_key(owner):
    return owner.lower().replace("/", "_")


def workbook_rows():
    with ZipFile(DATA / "FlakyCat.xlsx") as workbook:
        strings = [
            "".join(element.text or "" for element in cell.findall(".//x:t", NS))
            for cell in ET.fromstring(workbook.read("xl/sharedStrings.xml"))
        ]
        for sheet in (1, 3, 4, 5):
            xml = ET.fromstring(workbook.read(f"xl/worksheets/sheet{sheet}.xml"))
            for row in xml.findall(".//x:row", NS)[1:]:
                values = {}
                for cell in row:
                    value = cell.findtext("x:v", namespaces=NS)
                    if value is not None:
                        values[cell.get("r").rstrip("0123456789")] = (
                            strings[int(value)] if cell.get("t") == "s" else value
                        )
                yield sheet, values


def source_matches(repos):
    matches = defaultdict(set)
    for filename, build in (("pr-data.csv", "Maven"), ("gr-data.csv", "Gradle")):
        for row in read_csv(DATA / "idoft" / filename):
            owner = row["Project URL"].removeprefix("https://github.com/")
            sha = row["SHA Detected"]
            test = row["Fully-Qualified Test Name (packageName.ClassName.methodName)"]
            if sha in repos.get(project_key(owner), (None, set()))[1]:
                matches[project_key(owner), short_name(test)].add(
                    (sha, row["Module Path"], test, f"IDoFT:{row['Category']}", build)
                )

    by_sha = defaultdict(list)
    for key, (_, shas) in repos.items():
        for sha in shas:
            by_sha[sha].append(key)
    for sheet, row in workbook_rows():
        if sheet == 4:
            sha, test = row.get("B", ""), row.get("D", "")
            for key in by_sha[sha]:
                if key.split("_", 1)[-1] == row.get("A", "").lower():
                    matches[key, short_name(test)].add(
                        (sha, row.get("C", ""), test, f"FlakyCat4:{row.get('G', '')}", "")
                    )
            continue
        if sheet == 1:
            sha, path, method = (row.get(column, "") for column in ("K", "J", "L"))
        elif sheet == 5:
            sha, path, method = (row.get(column, "") for column in ("B", "D", "E"))
        else:
            sha, test = row.get("B", ""), row.get("E", "")
            for key in by_sha[sha]:
                if key == project_key(row.get("A", "")):
                    matches[key, short_name(test)].add((sha, "", "", "FlakyCat3:commit", ""))
            continue
        if not path or not method:
            continue
        marker = "/src/test/java/"
        prefix, delimiter, source = ("/" + path.lstrip("/")).partition(marker)
        if delimiter and source.endswith(".java"):
            fqcn = source.removesuffix(".java").replace("/", ".")
            module = prefix.strip("/") or "."
        else:
            fqcn = path.rsplit("/", 1)[-1].removesuffix(".java")
            module = ""
        for key in by_sha[sha]:
            matches[key, short_name(f"{fqcn}.{method}")].add(
                (sha, module, f"{fqcn}.{method}" if "." in fqcn else "", f"FlakyCat{sheet}:source", "")
            )
    return matches


def audit():
    with (DATA / "filtered_tests_with_owner_sha.csv").open(newline="") as source:
        repos = {
            project_key(owner): (owner, {sha.removeprefix("commit ") for sha in values.split(";") if SHA.fullmatch(sha.removeprefix("commit "))})
            for owner, values in csv.reader(source)
        }
    repos["commercetools-project-sync"] = repos["commercetools_commercetools-project-sync"]
    matches = source_matches(repos)
    records = []
    for row in read_csv(DATA / "FlakeBench_dataset.csv"):
        key = row["project"].lower()
        owner, shas = repos.get(key, ("", set()))
        name = row["test_name"]
        parts = name.split(".")
        embedded = parts[0] if SHA.fullmatch(parts[0]) and parts[0] in shas else ""
        if parts[-1].isdigit():
            parts.pop()
        flaky = row["category"] != "5"
        if embedded:
            candidates = {
                match for (project, _), values in matches.items() if project == key
                for match in values if match[0] == embedded and match[2].endswith("." + parts[-1])
            }
        else:
            candidates = matches.get((key, short_name(".".join(parts))), set())
        # A FlakyCat source link or SHA embedded in the row can establish revision.
        # IDoFT alone is cross-dataset corroboration at a candidate revision.
        source_shas = {m[0] for m in candidates if m[3].startswith("FlakyCat")}
        sha = embedded or (next(iter(source_shas)) if flaky and len(source_shas) == 1 else "")
        aligned = {m for m in candidates if m[0] == sha}
        ids = {m[2] for m in aligned if m[2]}
        modules = {m[1] for m in aligned if m[1]}
        builds = {m[4] for m in aligned if m[4]}
        if len(ids) != 1 or not flaky:
            modules = set()
        records.append({
            "row_number": len(records) + 1, "id": row["id"], "project": row["project"], "test_name": name,
            "label": row["label"], "category": row["category"],
            "repository": f"https://github.com/{owner}" if owner else "",
            "sha": sha, "module": next(iter(modules)) if len(modules) == 1 else "",
            "fully_qualified_test": next(iter(ids)) if len(ids) == 1 else "",
            "build_hint": ";".join(sorted(builds)),
            "candidate_repository_shas": ";".join(sorted(shas)),
            "source_matches": json.dumps(sorted(candidates), ensure_ascii=False),
            "scope_A_seed": int(row["category"] in {"3", "4"}),
            "scope_B_seed": int(flaky),
        })

    with (ROOT / "subjects.csv").open("w", newline="", encoding="utf-8") as output:
        writer = csv.DictWriter(output, fieldnames=list(records[0]))
        writer.writeheader()
        writer.writerows(records)

    for name, rows in (
        ("A", [r for r in records if r["scope_A_seed"]]),
        ("B", [r for r in records if r["scope_B_seed"]]),
        ("C", records),
    ):
        repos_with_sha = {(r["repository"], r["sha"]) for r in rows if r["sha"]}
        triples = {(r["repository"], r["sha"], r["module"]) for r in rows if r["module"]}
        candidate_pairs = {
            (r["repository"], sha)
            for r in rows for sha in r["candidate_repository_shas"].split(";") if sha
        }
        print(name, json.dumps({
            "rows": len(rows), "flaky_rows": sum(r["scope_B_seed"] for r in rows),
            "project_labels": len({r["project"] for r in rows}),
            "named_repos": len({r["repository"] for r in rows if r["repository"]}),
            "candidate_pairs": len(candidate_pairs), "linked_pairs": len(repos_with_sha),
            "linked_triples": len(triples), "rows_linked_sha": sum(bool(r["sha"]) for r in rows),
            "rows_linked_triple": sum(bool(r["module"]) for r in rows),
            "triples_with_build_hint": dict(Counter(
                build for _, _, _, build in {
                    (r["repository"], r["sha"], r["module"], r["build_hint"])
                    for r in rows if r["module"] and r["build_hint"]
                }
            )),
        }))

    print("labels", Counter((r["category"], r["label"]) for r in records))
    print("IDs", len({r["id"] for r in records}))
    print("Unlinked projects", Counter(r["project"] for r in records if not r["repository"]))


if __name__ == "__main__":
    audit()

