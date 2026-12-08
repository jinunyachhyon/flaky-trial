# Runtime and active effort

The local host has an Intel i5-7200U (two physical cores, four logical CPUs), 15 GiB RAM with roughly 10 GiB available at preflight, 4 GiB swap and 221 GiB available disk. Maven 3.8.7 and JDK 8, 11 and 21 are installed. The existing Maven cache was about 311 MiB before the pilot and already contained both detector releases. The pilot used Java 8 for both subjects. Existing JXPath work verified Java 11. JDK selection follows each historical build. Two concurrent Maven jobs completed together during parts of the pilot. CPU is the likely bottleneck on these Java suites and RAM should be monitored on heavy reactors. Existing hardware suffices for the initial batch. GPU computation is unnecessary for these detector runs.

The two deliberately tractable modules span 29 and 926 tests. Their observed screening costs, using one completed execution of each stage and excluding confirmation, were about 1.8 min for warm Mapper core and 5.0 min for marine-api. Mapper's separate reactor setup, compile and baseline consumed roughly 2.1 min. The initial strict marine detector failure added 38 s. Representative confirmations used 0.7–1.5 minutes of summed command wall time. The previous marine minimization took 214.6 minutes and is excluded from first-pass estimates.

## Scenario assumptions

| Scenario | Serial compute per triple | Active per triple | Assumptions |
|---|---:|---:|---|
| Optimistic | 3–6 min | 3–5 min | Cache warm, known modules, fast test suites, mostly automatic triage |
| Realistic planning range | 10–30 min | 10–20 min | Extra baseline repeats, slower suites, some historical build fixes and selected replays |
| Pessimistic | 45–120 min | 25–60 min | Slow reactors, retries, tool crashes, targeted confirmation and timeouts |

The active estimates add two hours of one-time manifest, runner and reporting work. These are modelling assumptions. The pilots measured runtime and resource usage, with no active-time stopwatch. Active and unattended work can overlap. Confirmation density, availability of original profiles, CPU contention and unresolved mappings can dominate these estimates.

| Workload listed in scope comparison | Compute h, optimistic / realistic / pessimistic | Active h, optimistic / realistic / pessimistic |
|---|---|---|
| A · 43 inferred triples | 2.2–4.3 / 7.2–21.5 / 32–86 | 4.2–5.6 / 9.2–16.3 / 20–45 |
| B · 82 inferred triples | 4.1–8.2 / 13.7–41 / 62–164 | 6.1–8.8 / 15.7–29.3 / 36–84 |
| C · 82 linked triples only | 4.1–8.2 / 13.7–41 / 62–164 | 6.1–8.8 / 15.7–29.3 / 36–84 |

Compute totals are summed stage wall times at one worker. Two mildly contending workers might cut elapsed queue time by around 20–40%, a planning assumption to validate against the first batch. Scope C's total cannot be estimated exactly without linking the controls. As a sensitivity example, one eligible module at each of the 172 candidate pairs would mean 29–86 serial compute hours at realistic rates, with multi-module or unsupported revisions moving the workload in either direction. A and B also have unresolved rows beyond the linked triples. Allow roughly 7–30 MiB of checkout and logs per pilot-like subject, with repositories, large dependency trees and retained repeats able to consume much more. Retention can be estimated from early queue measurements.

For 4–8 initial eligible modules, realistic compute is approximately 0.7–4 hours serial plus any new metadata recovery. The one-time overhead plus routine per-module active work fits within six active hours with allowance for unexpected triage. Full Scope A fits only under favourable assumptions. A first pass through verified eligible subjects can run unattended. Infrastructure beyond this machine becomes relevant if slow suites, OS-specific integration tests or concurrent larger reactors become common.

## Corrected Scope A assignments

The cost table above describes the earlier feasibility scenario with both detectors per module. The corrected queue has 25 iDFlakies and 31 NonDex assignments over 56 verified modules. It reuses one qualifying full-suite pilot per detector. This removes 56 screening invocations versus the prior dual-tool policy on the same modules. Setup and baseline still occur once for each newly evaluated module, and confirmation costs depend on findings.

Pilot-sized direct costs for setup, compilation, baseline and one detector were approximately 1–4 wall minutes per module. For the 54 new module assignments, this implies roughly 1–4 serial hours in a uniformly warm, small-suite scenario. Budget 5.4–18 serial hours at approximately 6–20 minutes per assignment when historical builds and selected replays dominate. A pessimistic 30–90 minutes per assignment gives about 27–81 serial hours, typically driven by large reactors and candidate confirmation. These scenarios describe compute, with actual stage measurements in the [execution report](scope_a_report.md).

Plan around 2–4 hours of active work for automated first-pass triage and evidence review on straightforward subjects. Budget additional active time for historically unavailable dependencies, alternate build adapters, and unresolved row provenance. The first-pass queue does not require continuous human monitoring.

Gradle wrappers, old Maven reactors, and fixed-seed confirmations can each add minutes per module. One longer timeout retry is queued after the first pass. The current estimates therefore apply to the automated workload, including work that continues beyond active research time.
