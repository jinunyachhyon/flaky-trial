# FlakeBench dataset audit

The CSV on FlakyLens main contains 8,574 rows and 98 distinct project strings, representing 98 repository identities after the observed alias mapping. It contains 280 known-flaky rows and 8,294 rows labelled non-flaky. The paper and README report 97 projects. The current files show 97 project strings among flaky rows and one additional project, apache/jackrabbit, among controls. There are 8,508 distinct values of the id field, with 66 values appearing twice, and 8,245 distinct raw project/test-name pairs. Use the manifest row number for CSV identity and the resolved repository, SHA, module and test FQN for executable identity.

| Category code | Literal label | Rows |
|---|---|---:|
| 0 | async wait | 76 |
| 1 | concurrency | 37 |
| 2 | time | 33 |
| 3 | unordered collections | 41 |
| 4 | test order dependency | 93 |
| 5 | non-flaky | 8,294 |

Table 1 of the paper agrees with the CSV mapping for OD and unordered collections. For the corrected assignment, the UC label is the benchmark ID category. Experimental confirmation of ID requires reproducible perturbation evidence. The current CSV is byte-identical to the local copy used in the trial. See [FlakeBench](https://github.com/UT-SE-Research/FlakyLens/tree/ec87cc2a8734eb03c9b13e6a9eed6b4ad2f10086/FlakeBench) and [paper, §3](https://www.cs.cornell.edu/~saikatd/papers/flakylens-oopsla25.pdf).

The dataset is extracted Java code. The paper specifies JUnit and TestNG extraction and describes 100 executions for negative controls. Exact module suite coverage, original runner settings and per-control revision are absent from the CSV. FlakyCat supplies upstream category, commit, filenames and some modules through its labelled snippets and workbook. The IDoFT snapshot supplies independent metadata and existing OD/ID designations at matching revisions. See [FlakyCat artifact](https://github.com/Amal-AK/FLAKYCAT/tree/main/data) and [IDoFT](https://github.com/TestingResearchIllinois/idoft/tree/4903dc9233eead4e4191c66f9ed0b14eea091052).

The companion CSV is headerless and contains 98 repository entries with semicolon-separated values. We normalize the unique short project alias commercetools-project-sync to commercetools/commercetools-project-sync and remove the literal commit prefix on one Pulsar SHA. The RxJava path token and two SVN-looking Jackrabbit numbers remain in the raw input for manual review. The manifest retains candidate repository revisions, source matches, original names and labels, and provisional test-level resolution. SHA-like class tokens found in the companion list supply row-level revision evidence. Other linked revisions require unique FlakyCat agreement on project and test name. A source path supplies a module hint when it contains src/test/java. IDoFT provides supporting build and module hints. Names ending in a numerical suffix are probed without that suffix. Ambiguity stays visible. Workbook short-name joins and source directory prefixes require checkout confirmation before scheduling.

The downloaded benchmark CSV has SHA-256 55a727177cfcfb97494feafa98a80fe22635a344e2a98881d2b9e6f3be867998. The companion SHA-256 is 2b4be34373dd5a98ff5434a78963994894588ad409bec53ab023d787b2dac9f6. Reproduce the manifest with `python3 flakebench-validation/audit.py` from the workspace. Two historical SHAs were checked out for the pilots. The remaining candidate commits have unverified remote availability.

## Previous work

The existing public repository organizes work under scripts, notes, results and logs. Its shortlist ranks IDoFT subjects, and its lab log gives commands and failure fixes. Locally the data, JDKs, plugins and marine-api checkout are available. The four previous extra JXPath detections were BeanModelTest.testAxisPrecedingSibling and DynaBeanModelTest.testAxisFollowingSibling, testAxisPrecedingSibling and testBooleanPredicate. Both runtime classes inherit from BeanModelTestCase. The previous NonDex localization attempt could not replay the failure. Prior marine-api runs reported 12 OD victims and a shared SentenceFactory polluter. JXPath is outside the current benchmark. See [previous trial and artifact layout](https://github.com/jinunyachhyon/flaky-trial).

Among rows with a linked SHA and uniquely matched FQN, 49 OD rows match IDoFT OD-Vic; 22 UC rows match IDoFT ID, and another two UC rows match ID;NIO. These are provisional cross-dataset links from the locally pinned Maven/Gradle indexes. They supply corroborating labels for those rows and coexist with the raw UC labels.

## Scope A historical checkout verification

The original audit manifest remains the provenance input for the checkout resolver. The [verified mappings and ambiguity evidence](scope-a/resolution.json) recover 123 unique row identities and nine additional module-only links, including pre-fix source reconstruction where the original source identifies a repair commit. The [row-level results](scope-a/validation.csv) join these mappings to execution and confirmation outcomes. See [corrected overlap and tool counts](scope_comparison.md).

The resolver recovered two ID rows at the source-matching parents of the provided repair commits. The FlakyCat workbook’s Hadoop SVN references were linked to Git commits through git-svn-id metadata. Their pre-fix identities were validated from matching snippets or the fix diff and the parent source. [Recovery evidence](scope-a/historical-recovery/fix-links.json) records the original repair IDs alongside the [selected execution SHAs](scope-a/resolution.json).
