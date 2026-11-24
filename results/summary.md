# Results summary (every number links to a file in this repo)

## 1. IDoFT selection
| Item | Value | Source |
|---|---|---|
| Rows in pr-data.csv | 8,075 | scripts/shortlist.py output (logs/shortlist-idoft-run1.txt) |
| Kept (module ".", status blank/Accepted/Opened) | 1,295 | scripts/shortlist.py output (logs/shortlist-idoft-run1.txt) |
| (project, SHA) pairs with ID tests / with OD tests | 150 / 26 | results/shortlist_id.csv, shortlist_od.csv |
| ID project | commons-jxpath @ 75897943ad (11 ID tests, status Opened, PR #205) | results/shortlist_id.csv |
| OD project | marine-api @ af0003847d (12 OD-Vic tests, status Accepted) | results/shortlist_od.csv |

## 2. NonDex on commons-jxpath (Java 11)
| Run | Tests | Seeds | Wall time | Flagged | Source |
|---|---|---|---|---|---|
| SHA Detected | 411 | 10 | 1m29s | 15 = 11/11 IDoFT + 4 extra | results/nondex-jxpath-run2-tests.csv |
| Confirmation (4 extras, new start seed) | 4 | 30 | | 15/30, 15/30, 15/30, 25/30 | logs/nondex-commons-jxpath-run3.txt |
| Latest HEAD 2cc68c36 | | 30 | 3m17s | same 14 bean-model tests, 13-28/30 each | results/nondex-jxpath-HEAD-run1-tests.csv |
| HEAD + PR #205 change (HashSet -> LinkedHashSet) | | 30 | 2m59s | 0 | logs/nondex-commons-jxpath-HEAD-pr205-run1.txt |

The 4 extras are inherited from BeanModelTestCase, like the listed tests. NonDex `debug` could not localize the failure (replay passed).

## 3. iDFlakies on marine-api (Java 8; Java 11 build fails on tools.jar)
| Step | Result | Source |
|---|---|---|
| detect, 20 random-class-method rounds, 3m59s | 12/12 IDoFT OD-Vic tests, no extras; each victim fails in only 2 of 20 orders (all 12 in round 3; then round 5 or 11) | results/idflakies-marine-run1-*.{json,txt} |
| minimize (2.0.1-SNAPSHOT built from source; 2.0.0 on Central lacks it), 214m37s | 1 polluter for all 12 victims; 15 cleaners each (same 15) | results/idflakies-marine-minimize-summary.csv |
| Polluter search | 6.6-17.8 s per victim, 133 s total (1%) | same |
| Cleaner search | 10,558 s total (83%) | same |

RankFO Plus One (combined class score; reimplemented from the RankF paper, scripts/rankfo_plusone.py) on the 21 detect orders (original + 20 rounds): for every victim the polluter has the top score but ties with 98–167 of 925 candidates (only 2 failing orders); rank with alphabetical tie-break 73–81, expected rank under random tie order 50–84.5. Source: results/rankfo-plusone-marine.csv

Root cause: `testRegisterParserWithAlternativeBeginChar` unregisters the default VDM parser from the singleton SentenceFactory; `reset()` runs only in `@Before`.

## 4. FlakyLens artifact (Colab T4, shipped weights)
RQ1 per-category F1, ours vs authors' result file (results/flakylens-rq1-colab-run1.csv):

| | Async | Conc | Time | UC | OD | Non-flaky | printed macro-F1 |
|---|---|---|---|---|---|---|---|
| Ours | .599 | .342 | .660 | .755 | .584 | 1.000 | 0.675 |
| Authors' file | .608 | .360 | .704 | .754 | .634 | 1.000 | 0.675 |
| Ours, every snippet dedented | .112 | .122 | .101 | .048 | .034 | .016 | 0.060 |

Dedented: Non-flaky recall 1.0 -> 0.005.

Dataset (FlakyLens_dataset_with_nonflaky_indented.csv from the FlakyLens artifact): 8,574 tests, 280 flaky. Leading indentation 0/280 flaky vs 98.9% non-flaky; blank lines 0/280 vs 50.5%. A one-line whitespace rule gets non-flaky F1 0.9945.

Linking experiment (results/flakylens-linking-summary.txt), group-4 model (marine-api unseen; jxpath not in dataset), 87 tests:

| Set | n | Indented -> non-flaky | Dedented prediction |
|---|---|---|---|
| jxpath NonDex-flagged | 15 | 15 | 15 UC |
| jxpath not flagged | 30 | 30 | 18 OD, 10 UC, 2 Conc |
| marine-api iDFlakies OD | 12 | 12 | 12 OD |
| marine-api not flagged | 30 | 30 | 28 OD, 2 UC |

Flips: group 4 87/87; groups 1-3: 65, 71, 71.
RQ3: top non-flaky token is 'ĊĊ' (blank line), rank 1 of 12,145.

Label noise: of the 12 marine-api tests iDFlakies confirmed as OD, FlakeBench labels 2 OD, 9 non-flaky, 2 absent (one test appears twice with both labels). 16 SHA-named flaky OD tests have an identical-code twin labeled non-flaky.
