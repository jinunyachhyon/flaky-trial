# Findings

Experiment IDs (E1–E17) refer to notes/lab-log.md.

1. **IDoFT's category mix is skewed, and OD subjects are scarce (E1).** 64% of the 8,075 tests are ID. After filtering, 150 (project, SHA) pairs have ID tests and only 26 have OD tests. The mix probably reflects which tools were run at scale, which matters for anyone training classifiers on IDoFT.

2. **The JDK is an unrecorded reproduction variable (E2).** marine-api at its SHA Detected builds only on Java 8, but IDoFT records the SHA and not the JDK.

3. **NonDex reproduces IDoFT on jxpath and finds 4 more tests (E4, E5).** All 11 listed ID tests are flagged, plus 4 unlisted ones that inherit from the same base class. The 4 fail in 3–8 of 10 seeds, and in 15–25 of 30 with a new start seed. At its own SHA, IDoFT's list depends on how many seeds were run.

4. **The jxpath flakiness is still present upstream, and the open IDoFT PR fixes it (E9, E10).** At the latest HEAD, the same 14 tests are flaky. PR #205's 3-line change (HashSet to LinkedHashSet), applied to HEAD, gives 0 failures in 30 seeds, including the 4 unlisted tests. The PR has been open since 2024-11-16.

5. **iDFlakies detect: 12/12 victims, but each fails in only 2 of 20 random orders (E6).** All 12 first fail in round 3, so with fewer rounds all 12 could have been missed.

6. **iDFlakies minimize: one polluter for all 12 victims, and most of the cost is cleaner search (E7).**
   - Polluter search took 6.6–17.8 s per victim (1% of the total).
   - The exhaustive cleaner search took 83% of 214 min. It was repeated for 12 victims that share the same polluter and the same 15 cleaners.
   - Reusing the results across victims that share a polluter would remove most of this cost. marine-api is also subject M20 in RankF.

7. **NonDex debug did not localize the jxpath failure (E8).** The failure needs several shuffled calls together, and invocation indices were not stable across JVM runs.

8. **FlakyLens RQ1 reproduces closely with the shipped weights (E12).** The printed macro-F1 is identical (0.675) and per-category F1 is within 0.05.

9. **Non-flaky and flaky snippets differ in formatting, and the shipped model depends on it (E13–E15).**
   - 98.9% of non-flaky snippets are indented; 0 of 280 flaky snippets are.
   - Dedenting the test sets alone takes non-flaky recall from 1.0 to 0.005 and macro-F1 to 0.060.
   - RQ3 ranks a blank-line token first for non-flaky, and blank lines appear in 0 of 280 flaky snippets.
   - Caveat: no model was retrained on normalized data.

10. **On the tool-confirmed tests, the flaky/non-flaky decision follows indentation, while the category tracks the tools (E16).**
    - All 87 tests are predicted non-flaky when indented, and all 87 change prediction when dedented.
    - Dedented, the flagged tests get the matching category (15/15 UC, 12/12 OD), but unflagged controls are also predicted flaky.

11. **Some "non-flaky" labels are flaky tests (E13).**
    - 9 of the 12 marine-api tests that iDFlakies confirmed as OD are labeled non-flaky in the dataset.
    - 16 SHA-named OD flaky tests have an identical-code twin labeled non-flaky.
    - Reruns in the default order cannot expose OD victims, and the same-class filter cannot match SHA-named tests.

12. **RankFO on these orders: the polluter is top-scored but heavily tied (E17).** With only 2 failing orders out of 21, the polluter shares the top Plus One score with 98–167 of 925 tests and ranks 73–81 after alphabetical tie-breaking. RankFO's effectiveness depends on how many failing orders detection produces, which suggests choosing the next order to run so as to break ties.
