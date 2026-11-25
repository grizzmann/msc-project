# Simulation revision work plan

Use the **current** parameter family as the reference. The submitted 20-second
study is historical evidence; do not mix its parameter settings or results with
the revised experiments. Reviewer 1 comment 1 and Reviewer 2 comment 1 (novelty)
are excluded from this implementation plan at the author's request.

A configured experiment, a passing software check and a completed performance
experiment are separate milestones. Close a reviewer comment only after its
required result tables and uncertainty estimates exist.

| Order | Work package | Reviewer comments | Completion requirement |
|---|---|---|---|
| 1 | Measurement validity: SINR and link budget | R1.7, R2.6, part of R2.8 | Explain artifact using evaluated-link traces; retain raw evidence; report valid-link SINR and coverage loss separately; verify power/noise/bandwidth conventions before final figures |
| 2 | Handover correctness and service metrics | R1.2/6, R2.3/5 | Resolve near-edge/out-of-coverage targets; record successful data with cell identity; report service and transition categories, outages, gaps, loss/deadlines and sustained recovery; explicitly qualify simplified HOF/RLF |
| 3 | Consistent packet accounting and calibration | R2.7, part of R2.2/4 | Distinguish horizon delivery, deadline miss, permanent drop and residual backlog; parameterize measurement/traffic/drain intervals; recalibrate final carrier/cell conditions |
| 4 | Matched comparison and run statistics | R1.4, R2.7/9 | Same parameters/engine and only beacon treatment changed; paired effects, SDs and run-based CIs; measured precision; original sparse and controlled-load traffic |
| 5 | Resource isolation and mMTC trade-offs | R1.9/10, R2.2, traffic minor comment | Current single-cell and integrated cross-load experiments; train/background/per-UE analysis; practical equivalence margins; on-time messages; explicit static-partition scope and measured/analytical signaling cost |
| 6 | Duration and channel robustness | R1.3/8, R2.4/8 | Valid continuing coverage/traffic at longer durations; LOS/NLOS sensitivity independently for TN and NTN; KPI stability and uncertainty |
| 7 | Operational mobility comparator | R1.5 | One validated, literature-grounded mobility comparator with working discovery and a matched resource budget; beacon ablation alone is insufficient |
| 8 | Population, geometry and traffic breadth | R2.4 and remaining sensitivity requests | Execute population and mobility sweeps; separate density from offered load; vary overlap/geometry; carrier-role swap and sparse/synchronized traffic where relevant |

## Work package 1: current implementation

`simulations/sinr_diagnostics.ini` opts into a study-owned C++ observer of the
existing channel model. Main configurations are unchanged. The observer calls
the inherited computation once, returns its original results, consumes no new
random draws, and retains original measurements. It records the desired-link
attenuation **during the original evaluation**, without re-evaluating fading or
shadowing. It records one shared CSV per run, with the actual evaluated cell,
serving cell, frequency, positions, coverage, numeric validity, sentinel,
received power, denominator and SINR. The denominator is inferred from the
original received power minus SINR; it is a diagnostic, not an independent
validation of the interference implementation.

`validMeasuredSinrDl` is a new, explicitly conditional statistic. A sample is
valid when the evaluated link is covered and its budget is finite. There is no
SINR threshold filter. Weak covered links remain in the data. The reported
arithmetic band mean in dB matches the inherited measurement convention; it is
not a new effective-SINR or linear-power averaging definition.

`analysis/sinr_audit.py` reports raw and conditional distributions together with
all invalid counts and source records. Its below-minus-200-dB counter is only a
diagnostic screen. Its sample fractions are **not time-weighted outage
probabilities**, and feedback samples are **not successful decoded packets**.
Those require work package 2. Run-based uncertainty comes in work package 4.

`analysis/compare_sinr_observer.py` checks the observer against a same-seed
control. It checks original vector event/time/value tuples, scalar/statistic
records and input parameters, allowing the instrumentation type/output path
substitutions. This checks computational passivity for the compared run,
not channel calibration or every possible configuration.

Build with the documented OMNeT++, INET and Simu5G environment loaded:

```sh
# From the project root. Use an absolute directory for compiled outputs.
bash tests/build_sinr_observer.sh /private/tmp/ntn-sinr-build release
cd simulations
./run -u Cmdenv -f sinr_diagnostics.ini -c Sinr_Validate_TN_NTN_Handover -r 0 \
  -l /private/tmp/ntn-sinr-build/sinr_observer
cd ..
python3 -B analysis/sinr_audit.py \
  simulations/results/sinr_diagnostics/Sinr_Validate_TN_NTN_Handover/0.sinr.csv \
  -o simulations/results/sinr_diagnostics/validation-summary.json
```

Use a fresh results directory for each evidence family; archive the actual
parameter snapshots, executable/library hashes, source revisions, command,
seed and analysis definitions. The observer can also run each `Sinr_Stress_*`
case. Do not replace the main channel-model type or launch all repetitions
until the link-budget and coverage checks are resolved.

The [independent budget/coverage verification](revision/sinr_verification_2026-11-08/README.md)
has now completed the initial power/noise audit with 120 controlled cases,
normalization controls and a passive current stress reproduction. It confirms
fixed noise independent of RB count/numerology, disabled ordinary inter-cell
interference, sub-10-m UMa samples in the high tail and 15 unavailable-target
handover completions. The report specifies the required normalization,
interference, geometry and handover corrections. Implementing those corrections,
recalibrating capacity and regenerating final evidence remain open; the main
configuration was not changed by the verification.

The first investigation and exact passivity comparisons are recorded in
[revision/step01_sinr/README.md](revision/step01_sinr/README.md). The extreme
negative samples were traced to the coverage marker in current validation
and stress runs; the follow-up verification above distinguishes sound budget
arithmetic from the reference/coverage problems that still require corrections.

The current TN frequency/RB/numerology choices and the NTN propagation,
frequency use, TDD and control abstractions should be documented separately
in the final parameter table. Selecting standards-based radio values does
not itself validate every channel or protocol abstraction.
