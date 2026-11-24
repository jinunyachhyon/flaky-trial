# Lab log

The runs are listed in the order they were done, including the ones that failed. Wall times are measured durations.

## Environment
- Ubuntu 24.04.2 LTS, kernel 7.0.0-38, 4 cores, 15 GiB RAM.
- OpenJDK 11.0.32/11.0.33 (default), OpenJDK 1.8.0_512 (set through JAVA_HOME for each session where noted), Maven 3.8.7.
- FlakyLens: Google Colab, T4 GPU.

---

## E1. IDoFT shortlist
- Command: `python3 scripts/shortlist.py 30` (log: logs/shortlist-idoft-run1.txt)
- pr-data.csv has 8,075 tests: ID 5,191 (~64%), OD 1,074, NOD 664, OD-Vic 470, NIO 198, UD 158, TD 129, NDOD;TD 32, OD-Brit 29, NDOD 16.
- Filter: Module Path "." and Status blank/Accepted/Opened leaves 1,295 rows.
  That gives 150 (project, SHA) pairs with ID tests and 26 with OD/OD-Vic/OD-Brit tests (results/shortlist_{id,od}.csv).
  Two projects dominate the OD list: tairjedis-sdk with 134 tests and ormlite-core with 87.
- Status meanings (tools/idoft readme):
  - Blank: detected, not yet inspected.
  - Opened: a fix PR is open.
  - Accepted: the fix PR was merged.
  - Other statuses (Deleted, Rejected, DeveloperWontFix, ...) describe what happened after detection. They do not mean the test was not flaky.
- Status counts: Accepted 2,303, blank 1,961, Opened 1,508, Deleted 459, DeveloperFixed 340, DeveloperWontFix 334, Unmaintained 304, MovedOrRenamed 245, RepoArchived 204, InspiredAFix 162, Rejected 105, MovedToGradle 93, others small.
- Observation: ID dominates, probably because NonDex is cheap to run at scale. The category mix may reflect which tools were run, not how common each category really is.

## E2. Project selection and builds
- ID project: apache/commons-jxpath @ 75897943adb7f868df47ced0915b273af1af0272. It has 11 ID tests in 3 classes, IDoFT status Opened (PR #205).
  Backup: stleary/JSON-java @ 8353b9c3f0.
- OD project: ktuukkan/marine-api @ af0003847db9ba822f67d4f1dceb8de3fe63250a. It has 12 OD-Vic tests in 2 classes, IDoFT status Accepted.
  Backup: j256/ormlite-core @ 632b87c2a4.
- Rejected:
  - tairjedis-sdk: needs Redis.
  - jnr-posix: native, OS-dependent.
  - rrd4j: long-running and font tests.
  - mybatis-dynamic-sql: needs Java 17.
- Checkout: `git fetch --depth 1 origin <SHA>` then `git checkout FETCH_HEAD`. HEAD was verified to equal SHA Detected.
- Build: `mvn -B -DskipTests install`.
  - commons-jxpath, Java 11: success in 4m37s.
  - marine-api, Java 11: FAILURE in 1m26s. The pom depends on `com.sun:tools` through `${java.home}/../lib/tools.jar`, which exists only in JDK 8 and earlier.
  - marine-api, Java 8: success in 54.6s.
  - Logs: logs/build-*.txt
- Observation: IDoFT records SHA Detected but not the JDK, so at old SHAs the build JDK is an unrecorded variable. All marine-api runs below use Java 8.

## E3. NonDex, commons-jxpath, single known test
- Command: `mvn -B edu.illinois:nondex-maven-plugin:2.2.1:nondex -Dtest=BeanModelTest#testAxisDescendant -DnondexRuns=10`
- Java 11.0.33. Wall time 56.4s.
- Result: failed in 8 of 10 seeds (it passed at seeds 1098954 and 1223286) and passes without shuffling. This matches IDoFT. Seeds: results/nondex-jxpath-run1-seeds.csv.
- Depending on the seed, the assertion fails at BeanModelTestCase.java:393 or at :388.

## E4. NonDex, commons-jxpath, full module
- First attempt (`-DnondexRuns=10`) failed after 7.1s because apache-rat-plugin reported "55 files with unapproved license". All 55 were NonDex's own output in `.nondex/` from E3. Log: logs/nondex-commons-jxpath-run2-ratfail.txt
- Rerun with `-Drat.skip=true`. The project itself was not modified.
- Command: `mvn -B edu.illinois:nondex-maven-plugin:2.2.1:nondex -DnondexRuns=10 -Drat.skip=true`
- Java 11.0.33. Wall time 1m29s.
- Result:
  - 411 tests; the clean run has 0 failures; each seed has 9–11 failures.
  - 15 distinct tests flagged. All 11 IDoFT ID tests at this SHA are among them.
  - 4 flagged tests are not listed in IDoFT:
    - BeanModelTest.testAxisPrecedingSibling, 3/10 seeds
    - DynaBeanModelTest.testAxisFollowingSibling, 8/10
    - DynaBeanModelTest.testAxisPrecedingSibling, 6/10
    - DynaBeanModelTest.testBooleanPredicate, 4/10
  - Per-test table: results/nondex-jxpath-run2-tests.csv
- Observation: BeanModelTest and DynaBeanModelTest both inherit their test methods from BeanModelTestCase. IDoFT lists some of the inherited instances but not their siblings. Some flag rates are low (3–4 of 10), so a run with few seeds can miss them.

## E5. NonDex confirmation of the 4 unlisted tests
- Command: `mvn -B edu.illinois:nondex-maven-plugin:2.2.1:nondex -Drat.skip=true -DnondexRuns=30 -DnondexSeed=20261118 -Dtest='BeanModelTest#testAxisPrecedingSibling,DynaBeanModelTest#testAxisFollowingSibling+testAxisPrecedingSibling+testBooleanPredicate'`
- Java 11.0.33. Wall time 36.1s. This run uses a different start seed from E4.
- Result:
  - BeanModelTest.testAxisPrecedingSibling 15/30
  - DynaBeanModelTest.testAxisPrecedingSibling 15/30
  - DynaBeanModelTest.testBooleanPredicate 15/30
  - DynaBeanModelTest.testAxisFollowingSibling 25/30
  - All 4 pass without shuffling, so all 4 are confirmed.

## E6. iDFlakies detect, marine-api
- Command: `mvn -B edu.illinois.cs:idflakies-maven-plugin:2.0.0:detect -Ddetector.detector_type=random-class-method -Ddt.randomize.rounds=20 -Ddt.detector.original_order.all_must_pass=false`
- Java 1.8.0_512. Wall time 3m58.8s, of which detection took ~141s.
- Result:
  - 12 tests, all classified OD and verified. They match IDoFT's 12 OD-Vic tests exactly: none missed, no extras.
    The 12 are 3 AISMessageFactoryTest methods and 9 AbstractAISMessageListenerTest methods.
  - All 12 were first found in round 3. Each victim fails in exactly 2 of the 20 rounds (round 3, plus round 5 or 11); iDFlakies reports only new flaky tests per round. The victims fail with ERROR (an exception), not an assertion failure.
  - Output: results/idflakies-marine-run1-{flaky-lists.json,list.txt,original-order.txt}
- Observation: only 2 of 20 random orders exposed each victim and none did before round 3, so a budget of 1–2 rounds would have missed all 12. Twelve victims surfacing in the same round suggests they share a polluter.

## E7. iDFlakies minimize, marine-api
- First attempt: `...:2.0.0:minimize` failed with "Could not find goal 'minimize' ... among available goals bulk, detect, help, replay, testTime".
  - The README documents minimize, but the latest release on Maven Central is 2.0.0, which predates it.
  - minimize exists only in source (2.0.1-SNAPSHOT).
- Built iDFlakies from source in a separate copy with Java 8: 3m19s (logs/build-idflakies-local-run1.txt).
- Command: `mvn -B edu.illinois.cs:idflakies-maven-plugin:2.0.1-SNAPSHOT:minimize`
- Java 1.8.0_512. Wall time 214m37s. Log: logs/idflakies-marine-api-minimize-run2.txt.gz
- Result (results/idflakies-marine-minimize-summary.csv and results/idflakies-marine-minimized-json/):
  - All 12 victims have exactly one polluter, the same one: nmea.parser.SentenceFactoryTest.testRegisterParserWithAlternativeBeginChar.
  - The victims pass in isolation and ERROR after the polluter.
  - Each victim has 15 cleaners, identical across all 12: the other 15 SentenceFactoryTest methods.
- Time split, summed over victims (12,680 s): polluter search took 133 s (1.0%; 6.6–17.8 s per victim) and cleaner search took 10,558 s (83.3%).
- Root cause, from the source:
  - SentenceFactory is a global singleton. The polluter ends with `unregisterParser(VDMParser.class)`, which removes the default "VDM" parser.
  - SentenceFactoryTest calls `reset()` only in `@Before`. The victims parse "!AIVDM..." through the singleton, so after the polluter they throw.
  - Every other SentenceFactoryTest method runs `reset()` first, which is why all 15 cleaners are SentenceFactoryTest methods.
  - The fix (`reset()` in `@After`) matches IDoFT's Accepted status.

## E8. NonDex debug, commons-jxpath (inconclusive)
- Attempt 1: `mvn -B edu.illinois:nondex-maven-plugin:2.2.1:debug -Drat.skip=true -Dtest=BeanModelTest#testAxisDescendant -DnondexRuns=10`
  - `debug` works on the failures of the latest NonDex execution (here E5) and ignores `-Dtest`.
  - After 38 min and 2,767 test runs it was still cycling over the same windows on the first test. Stopped. Log: logs/nondex-commons-jxpath-debug-run1.txt.gz
- Attempt 2 first ran NonDex (3 runs) on testAxisDescendant alone, then `debug` (58 s).
  - It narrowed the failure at seed 1016066 to shuffled invocations 85–86 of 90.
  - But invocation 85 alone and 86 alone both pass, and the printed repro command was empty. Log: logs/nondex-commons-jxpath-debug-run2.txt
- Attempt 3 replayed the same seed with `-DnondexStart=85 -DnondexEnd=86 -DnondexPrintstack=true`. It passed. Log: logs/nondex-commons-jxpath-debug-run3.txt
- Observation: the failure needs more than one shuffled call, and invocation indices are not stable across JVM runs, so delta-debugging over indices did not reproduce it. An earlier hypothesis (overloaded getter plus Introspector method order) was ruled out by E10.

## E9. NonDex, commons-jxpath at current HEAD
- Clone: HEAD 2cc68c36d8fa2806e761717926114fee01346bc4, the latest commit when this was run. The test base class is now named AbstractBeanModelTest.
- Command: `mvn -B edu.illinois:nondex-maven-plugin:2.2.1:nondex -Drat.skip=true -Denforcer.skip=true -Djapicmp.skip=true -DnondexRuns=30 -DnondexSeed=20261118 -Dtest='BeanModelTest,DynaBeanModelTest'`
- Java 11.0.33. Wall time 3m17.6s.
- Result:
  - 101 tests; the clean run has 0 failures; all 30 seeds have 8–10 failures.
  - 14 distinct tests are flagged (13–28 of 30 seeds each). They are exactly the 14 BeanModelTest/DynaBeanModelTest tests from E4: 10 IDoFT-listed plus the 4 unlisted ones.
  - Table: results/nondex-jxpath-HEAD-run1-tests.csv
- ExtensionFunctionTest, the 15th flagged test in E4, is outside this `-Dtest` filter.

## E10. IDoFT fix PR #205 applied to HEAD
- PR #205 (apache/commons-jxpath, opened 2024-11-16, still open) changes HashSet to LinkedHashSet in TestBean.java (3 lines). Patch: results/jxpath-pr205.patch.
- The patch does not apply cleanly to HEAD because the context has drifted, so the same 3-line change was applied by hand to a separate copy.
- Command: identical to E9. Java 11.0.33. Wall time 2m58.7s.
- Result: 30 of 30 seeds report "Tests run: 101, Failures: 0", and the clean run passes. All 14 tests from E9 are fixed, including the 4 unlisted ones.
- Root cause confirmed by intervention: the iteration order of the HashSet in TestBean.getSet(), a set of mixed String, Integer and NestedTestBean values.

## E11. FlakyLens artifact setup (Colab, no Docker)
- Zenodo 10.5281/zenodo.15761937. The image layers were unpacked into /content/rootfs, with symlinks for /opt/conda and /app.
- The image's own conda env "flakylens" runs as is: torch 2.3.1+cu121, transformers 4.40.1, T4 GPU.
- RQ1 entry point: rq1.sh → per_project_prediction.sh → Testing_per_project.py, with 4 project groups of about 25 test projects each.

## E12. FlakyLens RQ1 with shipped weights
- Command: `PATH=/opt/conda/envs/flakylens/bin:$PATH bash rq1.sh`. Wall time 5m43s.
- Result (results/flakylens-rq1-colab-run1.csv), F1 ours / authors' result file:
  - Async .599/.608
  - Conc .342/.360
  - Time .660/.704
  - UC .755/.754
  - OD .584/.634
  - Non-flaky 1.0/1.0
- The printed macro-F1 is identical in both (0.675).
- Paper Table 2 reports 65.79 for FlakyLens, while the mean of its six per-category values is 67.50. This is a minor reporting difference.

## E13. FlakyLens dataset audit (FlakyLens_dataset_with_nonflaky_indented.csv, from the artifact)
- 8,574 tests: 280 flaky (3.3%) and 8,294 non-flaky. Flaky by category: OD 93, Async 76, UC 41, Conc 37, Time 33.
- Formatting:
  - Leading whitespace in 0/280 flaky snippets vs 8,203/8,294 (98.9%) non-flaky.
  - Blank lines in 0/280 flaky vs 50.5% non-flaky.
  - The rule "leading whitespace ⇒ non-flaky" alone gives non-flaky F1 0.9945.
  - In the RQ1 test files, the leading-whitespace rate is 0.980/0.998/0.987/0.993 for non-flaky (groups 1–4) and 0.000 for every flaky category.
  - Testing_per_project.py passes full_code to the tokenizer without stripping whitespace.
- Test names: 64 of 280 flaky names have the form "<40-hex SHA>.method"; no non-flaky names do.
  - For flaky tests named "Class.method", no non-flaky test shares their class, so the same-class filter worked.
  - 16 flaky tests have an identical-code twin (same project, same method, ignoring whitespace) labeled non-flaky. All 16 are SHA-named and all are OD.
- marine-api is in the dataset (102 rows, only in group 4's test set); commons-jxpath is not.
  - Of the 12 OD tests iDFlakies confirmed (E6), 2 are labeled OD, 9 non-flaky and 2 are absent.
  - testSequenceListenerWithIncorrectOrder appears twice, once labeled OD and once non-flaky.

## E14. FlakyLens dedent experiment
- Change: every line of full_code in test_set_1..4.csv is left-stripped, for all rows. Training data, weights and rq1.sh are unchanged. The original files were restored afterwards.
- Result (results/flakylens-rq1-colab-run1.csv, row ours_colab_T4_DEDENTED):
  - Non-flaky: P 1.0, R 0.0054, F1 0.016 (was 1.0/1.0/1.0).
  - Flaky recall is roughly unchanged:
    - Async .748 vs .766
    - Conc .188 vs .275
    - Time .609 vs .668
    - UC .684 vs .703
    - OD .667 vs .535
  - Flaky precision drops: Async .062, Conc .141, Time .055, UC .026, OD .014.
  - Printed macro-F1 0.0596 (was 0.675).
- Caveat: this tests the shipped model under a formatting change. It does not test a model retrained on normalized data, which was not done.

## E15. FlakyLens RQ3 attribution
- Command: `per_project_prediction.sh FlakyLens BERT calculate_gradient`. Wall time 45m05s on the T4.
- For non-flaky, the top-attributed token is 'ĊĊ' (a blank line), rank 1 of 12,145. No whitespace-like tokens appear in categories 0–4.

## E16. Linking experiment: FlakyLens on the tool-confirmed tests
- Input (scripts/extract_tests_for_flakylens.py → results/flakylens-linking-input.csv): 87 tests, each in 2 formats (indented as in the source, and textwrap.dedent).
  - jxpath: the 15 NonDex-flagged tests plus 30 random unflagged tests.
  - marine-api: the 12 iDFlakies OD tests plus 30 random unflagged tests.
  - Controls drawn with `random.seed(0)`. JUnit 3 methods get "@Test" prepended in both formats.
- Inference: scripts/flakylens_link_infer.py, all 4 shipped models. The main model is group 4, which never saw marine-api in training; jxpath is in no group.
- Result (results/flakylens-linking-summary.txt), group-4 model:
  - Indented: 87/87 predicted non-flaky, including all 15 NonDex and all 12 iDFlakies tests.
  - Dedented: 0/87 non-flaky. Flagged tests get the matching category (15/15 UC, 12/12 OD).
  - Controls are also called flaky: jxpath 18 OD, 10 UC, 2 Conc; marine-api 28 OD, 2 UC.
  - Predictions that change with indentation alone: group 4 87/87; groups 1–3: 65, 71, 71.

## E17. RankFO Plus One on the detect orders (marine-api)
- Script: `python3 scripts/rankfo_plusone.py <marine-api>/.dtfixingtools results/idflakies-marine-minimize-summary.csv`.
  This reimplements RankFO's Plus One heuristic with the combined class strategy, following the RankF paper; it is not the authors' code.
- Input: 21 orders (original order + 20 detect rounds), 925 candidate tests per victim. Each victim fails in 2 of the 21 orders.
- Result (results/rankfo-plusone-marine.csv):
  - For all 12 victims, the polluter found by `minimize` has the highest score.
  - It is tied with 98 to 167 other tests (99–168 tests share the top score).
  - Rank with RankF's alphabetical tie-break: 73–81. Expected rank under a random tie order: 50–84.5.
  - Searching one by one in random order would give an expected rank of about 463.
- Observation: with only 2 failing orders the scores cannot separate the polluter from tests that happened to precede the victim in both failing orders. The paper reports that its 20-order setting never needed tie-breaking; here it is decisive.
