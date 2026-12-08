# Pilot results

Both Maven suites ran at the selected historical commits with OpenJDK 8u514 and Maven 3.8.7. iDFlakies 2.0.0 used 20 random-class-method rounds and seed 42 in the completed runs. NonDex 2.2.1 used 10 ONE-mode perturbations beginning at seed 20261208, plus its clean control. The tracked trees were clean after execution.

| Subject | SHA · module | Surefire baseline | iDFlakies | NonDex |
|---|---|---|---|---|
| ktuukkan/marine-api | af0003847db9ba822f67d4f1dceb8de3fe63250a · root | 926 listed, 925 passed, 1 skipped | 12 tool-verified OD in 20 rounds | 0 candidates in 10 seeds |
| abel533/Mapper | 1764748eedb2f320a0d1c43cb4f928c4ccb1f2f5 · core | 29 passed | 0 candidates in 20 rounds | 5 candidates in 10 seeds |

## Benchmark validation

- **marine-api** reproduced both prior OD-labelled tests, rows 76 and 160 (CSV IDs 84 and 204). The iDFlakies verification JSON preserves intended PASS and revealed ERROR orders for both. The candidates all appeared in the third shuffled round. A separate replay tested row 76, AbstractAISMessageListenerTest.testSequenceListenerWithIncorrectOrder, three times alone and three times after SentenceFactoryTest.testRegisterParserWithAlternativeBeginChar. It passed 3/3 alone and errored 3/3 after the polluter. Row 160, AISMessageFactoryTest.testCreateWithTwo, has the detector’s pass/error verification and full order artifacts. The prior trial also minimized both.
- **Mapper core** confirmed row 275 (CSV ID 364), IdTest.testCompositeKeys, as ID. It failed in 4/10 full-suite seeds. At isolated seed 20344096 it failed 3/3 while each clean control passed. The failure reverses the two primary-key predicates in generated SQL. The source passes reflection field order from FieldHelper through entity resolution into SQL generation, consistent with the observed perturbation. The benchmark snippet differs from the checked-out source in formatting and the qualification of the ID enum constant, with the test identity, assertion and SHA corroborated by FlakyCat and IDoFT.

## Label conflicts and expansion

Nine marine-api controls have indentation/blank-line-normalized source matching detected OD test methods at the pilot SHA. This includes row 3907, which duplicates the executable method and normalized code of OD row 76. The ten marine detections outside the OD-labelled set contain eight other controls and two methods absent by project plus class/method name. All 12 detections were already listed in IDoFT at this SHA.

Four Mapper core detections match FlakeBench controls by class, method and normalized code. All four are already listed as ID in IDoFT at the same SHA. The screening results support reclassifying these controls for review. The corrective Scope A follow-up reproduced all four in three isolated fixed-seed trials apiece with passing clean controls. The extraction revisions of the controls are unresolved in the public CSV.

| Mapper control | CSV row | Full-suite seeds failing |
|---|---:|---:|
| ComplexEntityTest.test | 8498 | 10/10 |
| FieldHelperTest.testUser | 8499 | 6/10 |
| FieldHelperTest.testComplex | 8500 | 1/10 |
| SqlHelperTest.testLogicDeleteSql | 8501 | 8/10 |

There were zero newly documented tests in the pilot. The sample was chosen for known evidence and local practicality. Its yield cannot estimate prevalence across FlakeBench.

## Measured cost

Wall seconds from GNU time. Compilation includes dependency resolution where applicable.

| Stage | marine-api | Mapper |
|---|---:|---:|
| First exact checkout, local for marine and remote for Mapper | 1.07 | 2.81 |
| First compile and resolve, Mapper full reactor | 27.76 | 65.67 |
| First baseline, Mapper full reactor | 17.26 | 57.04 |
| Isolated follow-up compile | 18.45 | 16.48 |
| Isolated follow-up baseline | 15.71 | 11.17 |
| Completed iDFlakies | 182.44 | 51.45 |
| First completed full-module NonDex | 82.70 | 29.77 |
| Representative candidate confirmation, all fresh commands | 88.31 | 41.23 |

The first strict marine iDFlakies attempt consumed 38.46 s and emitted NoPassingOrderException after three tries, even though Surefire passed and Maven returned success. The retry continued with the previously used relaxed original-order setting and required verified pass/fail comparisons. The initial Mapper reactor compile and baseline passed. Its root is an aggregator, so detector execution used a separate checkout targeting core. NonDex returned exit 1 on Mapper core because it found test failures. The corresponding clean control passed. Mapper's direct module build, marine's retry, and replay ran concurrently with other pilot stages, so each wall time includes the contention present at that stage. Targeted troubleshooting included inspecting the root POM, verifying the core profile, reading the original-order error and finding the replay goal. Active troubleshooting was not stopwatch-instrumented.

Peak single-process RSS in the measured major phases rose to 584,000 KiB on marine and 596,404 KiB on the Mapper reactor. Typical tool commands consumed 123–161% of one logical CPU in the initial trials and completed iDFlakies/NonDex stages above. Mapper core grew from 3,956 to 7,096 KiB by end of screening. The first marine checkout grew from 2,740 to 30,420 KiB. The shared Maven cache grew from roughly 311 MiB to 339 MiB during the pilot. These figures include checkout/build artifacts and tool logs. GNU time peak RSS is a process statistic and does not measure the sum of JVMs active concurrently.

## Reproduction and raw evidence

From the workspace, the measured collection commands are in [run_pilot.sh](run_pilot.sh), [run_pilot_followup.sh](run_pilot_followup.sh) and [confirm_pilot.sh](confirm_pilot.sh). The marine scripts fetch from the existing local checkout. The Mapper core script fetches from the pilot reactor checkout. Each stage has a command, exit status, resource measurement and log under pilot. Tool outputs are in each checkout's .dtfixingtools and .nondex directories, with Mapper's outputs beneath core. Keep the checkouts or archive these directories before cleaning. The independent replay JSON and order files are under pilot/marine/confirmation. Fixed-seed outcomes and timings are under pilot/mapper-core/confirmation. The full marine pass/fail order and per-test verification results are under pilot/marine-retry/checkout/.dtfixingtools/detection-results. See [marine-api SHA](https://github.com/ktuukkan/marine-api/tree/af0003847db9ba822f67d4f1dceb8de3fe63250a), [Mapper SHA](https://github.com/abel533/Mapper/tree/1764748eedb2f320a0d1c43cb4f928c4ccb1f2f5), [marine IDoFT fix](https://github.com/ktuukkan/marine-api/pull/109) and [Mapper IDoFT fix](https://github.com/abel533/Mapper/pull/896).

The marine follow-up NonDex invocation also completed with zero candidates across the same 10 seeds. It took 73.46 s at 189% CPU and 567,168 KiB peak RSS. The follow-up checkout occupied 45,756 KiB after both tools. The repeat is useful for a timing comparison and does not add independent seed coverage.

## Reuse in corrected Scope A

The corrected queue reuses marine-api iDFlakies and Mapper core NonDex. The cross-tool runs above are historical pilot context. The follow-up independently replayed the second marine-api OD benchmark test three times per order and completed all four outstanding Mapper fixed-seed confirmations. See [follow-up command source](confirm_scope_a_pilots.py) and [Scope A report](scope_a_report.md).
