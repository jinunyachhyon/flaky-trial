# Scope A execution report

Scope A comprises 93 OD and 41 ID benchmark rows. The raw ID label in FlakeBench is unordered collections.
The unit of execution is one assigned detector per repository, full SHA and module.

| Verified selection | OD | ID | Overlap | Union |
|---|---:|---:|---:|---:|
| repo | 16 | 28 | 1 | 43 |
| repo/sha | 24 | 31 | 0 | 55 |
| repo/sha/module | 25 | 31 | 0 | 56 |

The resolved queue assigns **56 detector invocations**, including two qualifying pilot executions when mapped.
There are 9 ambiguous rows and 2 unresolved rows.
Additional assignments may follow resolution of those rows.

## Outcome counts

| Detector execution state | OD | ID |
|---|---:|---:|
| baseline-coverage-unverified | 1 | 0 |
| baseline-failed | 5 | 4 |
| build-failed | 12 | 9 |
| build-timeout | 1 | 1 |
| complete | 4 | 14 |
| detector-incomplete | 1 | 2 |
| reused | 1 | 1 |

**20 of 56 assigned detector executions** completed, including reused pilot evidence.

| Benchmark row outcome | OD | ID |
|---|---:|---:|
| ambiguous historical mapping | 9 | 0 |
| baseline-coverage-unverified | 1 | 0 |
| baseline-failed | 7 | 5 |
| build-failed | 62 | 13 |
| build-timeout | 1 | 1 |
| detector-incomplete | 1 | 3 |
| reproduced | 10 | 11 |
| unreproduced | 0 | 8 |
| unresolved historical mapping | 2 | 0 |

### What did we confirm?

Each case is a test at a specific commit. Confirmed means we verified the flakiness. The total includes tests already listed in FlakeBench.

| Result | OD | ID |
|---|---:|---:|
| Total confirmed flaky cases | 21 | 208 |
| Same flaky label only | 4 | 14 |
| Both the same flaky label and a non-flaky label | 6 | 0 |
| Non-flaky label only | 8 | 27 |
| No matching test found in FlakeBench | 3 | 160 |
| Possible FlakeBench match still to check | 0 | 7 |

Each case appears in one group below the total. A possible match looks like the same test by name, but its identity is still uncertain. See detections.csv for case details.

Collapsing revisions by repository, module and test yields 21 unique confirmed OD tests and 174 unique confirmed ID tests.

The potentially undocumented cases represent 0 OD and 33 ID tests after collapsing revisions.
Benchmark reproduction counts require the assigned historical revision. The detection table can also link matching benchmark source at other evaluated revisions.

**How to read the table**

- **Total confirmed:** We verified 21 OD and 208 ID cases, counting each commit separately. This includes tests already listed in FlakeBench.
- **Same flaky label only:** We confirmed the OD or ID label FlakeBench already gave the test.
- **Both labels:** Two FlakeBench rows match the test, one labelled OD and one labelled non-flaky. We confirmed OD.
- **Non-flaky label only:** FlakeBench says non-flaky. We confirmed OD or ID.
- **No match found:** We confirmed the test and found no matching entry in FlakeBench.
- **Possible match:** We confirmed the flakiness. We still need to check whether the FlakeBench entry refers to the same test.

## Measured command runtime

Completed Scope A commands used **496.9 summed wall minutes**, including fetches, builds, retries, detector runs and confirmations. Concurrent commands overlap in elapsed clock time. The reused pilot durations are recorded in the pilot report.

| Stage | Summed wall seconds |
|---|---:|
| baseline | 1791.9 |
| checkout | 141.1 |
| clone | 1.5 |
| compile | 2192.6 |
| fetch | 511.8 |
| gradle-baseline | 309.1 |
| id-replay | 9549.4 |
| idflakies | 1784.0 |
| init | 1.2 |
| nondex | 10183.6 |
| od-replay | 889.6 |
| parent-19befa07488f | 1.3 |
| parent-31cb5a7fa554 | 0.9 |
| parent-4e74c52e6021 | 0.9 |
| parent-8bd4a22a26c4 | 0.7 |
| parent-9c060fe22905 | 0.8 |
| parent-a577f757f7c8 | 0.8 |
| parent-a6ff2270c5ea | 0.8 |
| parent-ce73b3b01f31 | 0.8 |
| parent-fb60303c8eea | 1.0 |
| reactor | 2260.9 |
| replay | 179.2 |
| svn-1374312 | 1.4 |
| svn-1374322 | 0.9 |
| svn-1374349 | 0.8 |
| svn-1374447 | 1.1 |
| svn-1402660 | 0.8 |
| svn-1404985 | 0.9 |
| svn-1437680 | 1.1 |
| svn-1477344 | 0.8 |
| svn-1513368 | 0.9 |

The recorded execution commands span 271.0 elapsed minutes between first and latest completed command starts.

## Coverage and evidence

The validation table distinguishes failed executions, incomplete test coverage and benchmark rows screened without reproduction. Original control revisions are unavailable; source-matched controls flag potential mislabelling at the evaluated revision.
Novelty is provisional after checking the pinned IDoFT Maven and Gradle indexes and the FlakyCat file index. Parameterized and inherited names may still require manual reconciliation.
Source resolution uses exact commit checkouts, whitespace-normalized snippet matching and corroborated source-dataset FQNs. Identical source across candidate revisions stays ambiguous. Results apply to evaluated modules and configurations.
When the source record identifies a repair revision, the matching pre-fix parent is an explicit historical reconstruction. Both the repair SHA and execution SHA are preserved in the mapping.

- [Row-level validation](scope-a/validation.csv)
- [Detector executions](scope-a/executions.csv)
- [All detections and dataset links](scope-a/detections.csv)
- [Historical source resolution](scope-a/resolution.json)
- [Reviewed findings and linked replays](scope-a/observations.md)
- [Runner and reproduction commands](scope_a.py)
- [Original pilot](pilot_results.md)
