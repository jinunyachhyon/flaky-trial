# Flaky-test trial task: NonDex, iDFlakies, FlakyLens

The results tables, the scripts and the raw logs for the runs reported in my email. Start with
[`results/summary.md`](results/summary.md), which lists every number and the file it comes from.

## Layout
| Path | Contents |
|---|---|
| `results/summary.md` | All results in one page, each with its source file |
| `notes/findings.md` | One-paragraph findings, including the caveats |
| `notes/lab-log.md` | Every run: command, Java version, wall time, result, problems and fixes (failed runs included) |
| `logs/` | Raw tool output, one file per run |
| `results/` | NonDex per-test results, iDFlakies flaky lists and minimize output, FlakyLens predictions |
| `scripts/shortlist.py` | Ranks IDoFT (project, SHA Detected) pairs by number of ID and OD tests |
| `scripts/extract_tests_for_flakylens.py` | Extracts tool-confirmed tests and random controls, writing each in indented and dedented form |
| `scripts/rankfo_plusone.py` | Applies RankFO Plus One scoring (reimplemented from the RankF paper) to the iDFlakies detect orders |
| `scripts/flakylens_link_infer.py` | Runs the four shipped FlakyLens fold models on that input (Colab, inside the artifact image) |

## Subjects
- **commons-jxpath** @ `75897943adb7f868df47ced0915b273af1af0272` (IDoFT SHA Detected): NonDex 2.2.1, Java 11.
  Also run at HEAD `2cc68c36d8fa2806e761717926114fee01346bc4`, with and without the change from IDoFT PR #205 (`results/jxpath-pr205.patch`).
- **marine-api** @ `af0003847db9ba822f67d4f1dceb8de3fe63250a` (IDoFT SHA Detected): iDFlakies, Java 8 (it does not build on Java 11).
  `detect` uses 2.0.0 from Maven Central. `minimize` uses 2.0.1-SNAPSHOT built from the iDFlakies source, because 2.0.0 does not include it.
- **FlakyLens** artifact (Zenodo 10.5281/zenodo.15761937): the Docker image was unpacked on Google Colab (T4 GPU) and run with the shipped weights. Nothing was retrained.

## Key commands
```
# NonDex (jxpath; RAT is skipped because .nondex/ files fail the license check)
mvn -B edu.illinois:nondex-maven-plugin:2.2.1:nondex -DnondexRuns=10 -Drat.skip=true
mvn -B edu.illinois:nondex-maven-plugin:2.2.1:nondex -Drat.skip=true -DnondexRuns=30 -DnondexSeed=20261118 -Dtest=...

# iDFlakies (marine-api, JAVA_HOME = JDK 8)
mvn -B edu.illinois.cs:idflakies-maven-plugin:2.0.0:detect -Ddetector.detector_type=random-class-method \
    -Ddt.randomize.rounds=20 -Ddt.detector.original_order.all_must_pass=false
mvn -B edu.illinois.cs:idflakies-maven-plugin:2.0.1-SNAPSHOT:minimize
```
Exact commands, seeds and timings for every run are in `notes/lab-log.md`.

## Not included
The paper PDFs and the FlakyLens dataset are not included; both are available from the authors' artifact.

## FlakeBench follow-up

The [Scope A research package](flakebench-validation/README.md) contains the historical subject mappings, validation and expansion results, and reproduction evidence.
