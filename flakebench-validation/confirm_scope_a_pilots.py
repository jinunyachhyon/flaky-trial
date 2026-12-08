"""Recheck outstanding pilot candidates without writing into the original pilot trees."""
import json
from pathlib import Path

from scope_a import ID, OD, OUT, ROOT, command, log_text, write_json

PILOT = ROOT / "pilot"
WORK = OUT / "pilot-confirmation"


def prepare(name, module):
    source = PILOT / name / "checkout"
    folder = WORK / name
    checkout = folder / "checkout"
    folder.mkdir(parents=True, exist_ok=True)
    if not checkout.exists():
        result = command(folder, "clone", ["git", "clone", "--no-hardlinks", str(source), "checkout"], folder, 45)
        if result["returncode"]:
            raise RuntimeError(result)
    path = checkout / module
    result = command(folder, "compile", ["mvn", "-B", "-ntp", "-DskipTests", "test-compile"], path, 100, 8)
    if result["returncode"]:
        raise RuntimeError(result)
    return folder, path


def mapper():
    folder, module = prepare("mapper-core", "core")
    tests = {
        "tk.mybatis.mapper.mapperhelper.ComplexEntityTest#test": 20261208,
        "tk.mybatis.mapper.mapperhelper.FieldHelperTest#testUser": 20261208,
        "tk.mybatis.mapper.mapperhelper.FieldHelperTest#testComplex": 20592760,
        "tk.mybatis.mapper.mapperhelper.SqlHelperTest#testLogicDeleteSql": 20344096,
    }
    for test, seed in tests.items():
        out = folder / test.replace("#", ".")
        if (out / "result.json").exists():
            continue
        trials = []
        for attempt in range(3):
            result = command(out, "replay", [
                "mvn", "-B", "-ntp", ID, f"-Dtest={test}", "-DnondexMode=ONE",
                f"-DnondexSeed={seed}", "-DnondexRuns=1",
            ], module, 80, 8)
            artifact = module / ".nondex"
            if artifact.exists():
                artifact.rename(out / f"artifacts-{attempt}-{Path(result['log']).stem}")
            text = log_text(result)
            trials.append(dict(result, reproduced="All tests pass without NonDex shuffling" in text
                               and test in text.partition("Across all seeds:")[2]))
        write_json(out / "result.json", {"test": test.replace("#", "."), "seed": seed, "trials": trials,
                                         "confirmed": all(r["reproduced"] for r in trials)})


def marine():
    folder, module = prepare("marine-retry", ".")
    source = PILOT / "marine-retry/checkout/.dtfixingtools/detection-results/random-class-method/round2.json"
    round_data = json.loads(source.read_text())
    victim = "net.sf.marineapi.ais.parser.AISMessageFactoryTest.testCreateWithTwo"
    polluter = "net.sf.marineapi.nmea.parser.SentenceFactoryTest.testRegisterParserWithAlternativeBeginChar"
    assert any(c["name"] == victim for c in round_data["filteredTests"]["dts"])
    trials = []
    for trial in range(3):
        for label, sequence in (("pass", [victim]), ("fail", [polluter, victim])):
            order = folder / f"{label}.order"
            order.write_text("\n".join(sequence) + "\n")
            outcome = folder / f"{label}-{trial}.json"
            result = command(folder, "replay", [
                "mvn", "-B", "-ntp", OD + ":replay",
                f"-Dreplay.path={order}", f"-Dreplay.output_path={outcome}",
            ], module, 100, 8)
            status = json.loads(outcome.read_text())["results"][victim]["result"] if outcome.exists() else None
            trials.append(dict(result, reproduced=status == ("PASS" if label == "pass" else "ERROR"), outcome=status))
    write_json(folder / "result.json", {"test": victim, "trials": trials, "confirmed": all(r["reproduced"] for r in trials)})


if __name__ == "__main__":
    import sys
    {"mapper": mapper, "marine": marine}[sys.argv[1]]()
