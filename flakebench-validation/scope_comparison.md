# Corrected Scope A workload

For this assignment, the benchmark's unordered-collection label is the ID category. The selection includes the 93 OD and 41 ID rows. Use iDFlakies on the OD modules and NonDex on the ID modules. A module shared at the same repository and SHA would receive both. Exact counts below apply to the current evidence and the deduplicated executable queue. The missing mappings leave the full benchmark workload open.

| Selection | Unit | OD | ID | Overlap | Union |
|---|---|---:|---:|---:|---:|
| Original audit seed rows | Repository | 17 | 28 | 1 | 44 |
| Original audit linked rows | Repository–SHA | 14 | 30 | 0 | 44 |
| Original audit inferred rows | Repository–SHA–module | 14 | 29 | 0 | 43 |
| Historical checkout verified | Repository | 16 | 28 | 1 | 43 |
| Historical checkout verified | Repository–SHA | 24 | 31 | 0 | 55 |
| Historical checkout verified | Repository–SHA–module | 25 | 31 | 0 | 56 |

Apache Hadoop is the original repository overlap. The OD Hadoop subjects recovered from FlakyCat’s SVN fix references are at different revisions from the ID Hadoop subject, so there is no shared module assignment. The two ID rows initially missing historical test source match the parents of the associated published fixes. The recovered mappings record both commit IDs. Some identical snippets occur at multiple candidate revisions. Nine OD rows have a unique historical revision and module with more than one source test identity. Their modules are queued once, and the rows retain ambiguous test identities. Two OD rows have unresolved source links. The Hadoop PathData row matches multiple historical revisions, and CDAP’s method body differs at all three companion revisions. All 41 ID rows now have verified links.

The queue specifies **25 iDFlakies and 31 NonDex assignments**, including one reused pilot result per detector. The old dual-tool plan would have assigned 112 detector executions on these 56 modules. The new assignment has **54 remaining detector slots** after eligible pilot reuse. A build failure, unsupported runner or absent suite can prevent a scheduled detector from starting. The execution ledger records these separately.

Scopes B and C from the feasibility assessment are outside the execution queue. See [historical mappings](scope-a/resolution.json), [execution ledger](scope-a/executions.csv), and [consolidated report](scope_a_report.md).
