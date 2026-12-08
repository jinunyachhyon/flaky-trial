# FlakeBench Scope A validation and expansion

Start with the [consolidated report](scope_a_report.md), [methodology](methodology.md) and [reviewed examples](scope-a/observations.md).

We mapped FlakeBench's 93 OD and 41 unordered-collection (ID) rows to historical tests. We checked the companion SHA list against source and used the pre-fix parent where the original repair and historical test could be established. The verified queue covers 56 modules. Detector runs used the whole build-defined module suite after a passing baseline. We replayed passing and failing orders for OD and compared clean controls with repeated fixed-seed failures for ID.

- **Coverage.** 20 of 56 full screens completed, including two reused pilots. Some incomplete screens still produced independently confirmed candidates.
- **Benchmark validation.** 10 OD rows and 11 ID rows reproduced at their assigned revisions. Eight additional ID rows were screened without reproduction.
- **Expansion.** 21 OD and 208 ID cases confirmed across evaluated revisions, corresponding to 21 OD and 174 ID tests after deduplicating revisions. There were 11 OD and 187 ID cases outside their corresponding benchmark category, plus seven ID cases with possible benchmark matches. The 46 potentially undocumented ID cases represent 33 unique tests after revision deduplication.

## Evidence and reproduction

The [validation ledger](scope-a/validation.csv), [execution ledger](scope-a/executions.csv), [detections](scope-a/detections.csv) and [historical mappings](scope-a/resolution.json) are included as recorded. The compressed evidence contains command metadata, logs, seed configurations and order and replay files. Extract it in a separate working copy of this directory to restore its original relative paths.

```sh
tar -xzf scope-a/evidence.tar.gz
bash fetch_inputs.sh
python3 audit.py
```

Run those commands from this directory. The pinned inputs are fetched from their original repositories. The generated report is already included. Rebuilding all source comparisons requires restoring the exact project checkouts with `python3 scope_a.py resolve` before running `python3 report_scope_a.py`. The runner uses the workstation paths recorded in the methodology, including its JDK layout. The original pilot scripts also refer to the local marine-api and Mapper checkout chain. Use the command and order records in the evidence archive to reproduce individual outcomes in a fresh checkout.

Original checkout trees, build caches and full generated test report directories remain in the local research workspace.
