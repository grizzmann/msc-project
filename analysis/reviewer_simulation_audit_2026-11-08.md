# Reviewer comments: simulation evidence audit and revision plan

Audit date: 8 November 2026. This is an analysis of the submitted PDF and the files currently saved in this project, not a claim that new performance experiments have been completed. No simulator source or experiment configuration was changed during this audit.

## Assessment

The project has made substantial progress beyond the submitted 20-second, 24-UE experiment. It implements multi-carrier discovery, has much better instrumentation, and contains useful repeated single-cell isolation experiments. It does **not yet support closing all simulation-related reviewer comments**. In particular, the current proposed configuration still produces extreme measured SINR samples; some validation and calibration results belong to an older topology and H-ARQ configuration; the principal matched baseline comparison is absent from the current configuration file; and realistic handover failure/RLF behavior is not implemented.

More runs can strengthen an implementation/evaluation contribution. They cannot by themselves turn the beacon correction into a new mobility algorithm or slicing framework. The manuscript should either adopt that narrower contribution or undertake a separate algorithmic extension and evaluate it accordingly.

## Evidence examined

- Submitted manuscript: `/Users/grishanpradhan/Downloads/Enabling_Service_Isolation_In_Integrated_Terrestrial_Satellite_Networks__A_Carrier_Aggregation_Approach.pdf`, especially sections 3.3-3.9, 4 and 5. The PDF already calls Baseline 1 qualitative and marks extreme Baseline 2 SINR entries N/A. Those explanations partially acknowledge the concerns but do not provide the missing experiments or diagnostic evidence.
- Current `simulations/omnetpp.ini`, `ItNtnSlicingNetwork.ned`, `SingleCellSlicingNetwork.ned`, `capacity.ini`, `isolation.ini`, `validation.ini`, launcher and README.
- All saved `.sca` file locations and repetition identifiers; representative saved parameter sets; existing single-cell summaries and paired cross-slice results.
- `analysis/ntn_results.py`, `handover_metrics.py`, `handover_records.py`, `carrier_cell_metrics.py`, `aggregate_runs.py`, and `tests/validate_topology.py`.
- Adjacent Simu5G source, particularly `PhyEnb`, `ConnectionControlUe`, `NtnChannelModel`, `StochasticChannelModel`, MAC scheduler defaults, and NTN model documentation. The engine checkout was clean at `1cf6272`; this project was at `bdf0110`. The saved results do not contain a complete source/binary provenance manifest.
- Fresh post-processing of **repetition 0 only** of each of the four current `Stress_*` cases. This included procedure/application records and four existing checks: layout, radius, satellite-edge coverage and traffic mapping. It was not a full test-suite run or a 40-run statistical analysis.
- Fresh streaming checks of measured/received DL SINR in those four runs and the older `Validate_Coverage/0` run.

Temporary audit scripts, JSON evidence, CSVs and logs are in `/private/tmp/ntn-reviewer-audit/`. Original result files were not overwritten.

## What actually exists

| Experiment | Saved evidence | What it establishes |
|---|---|---|
| Four `Isolation_SingleCell*` cases | 20 repetitions each, 80 runs total; summaries, SDs, 95% CIs, paired cross-slice comparisons | Useful evidence of limited cross-service effects with separate carriers in a stationary terrestrial cell, for the recorded engine/configuration |
| Four `Stress_*` cases | Repetitions 0-9 each, 40 raw runs total; current two-TN/20-satellite topology, 71 UEs, 60 s | Repeated integrated mobility/overload data are available; existing result folders had no derived handover reports or aggregate summaries. This audit processed repetition 0 of each |
| Four `Validate_*` cases | One saved repetition each | Saved runs use the earlier three-TN layout, rather than today's two-TN layout; their CSVs contain basic carrier/handover records, not the full new KPI fields |
| Integrated capacity sweeps | CC0: nine rates; CC1: thirteen rates; one repetition per rate | Pilot calibration, from the older integrated layout and H-ARQ settings, not a repeated current-topology capacity estimate |
| Single-cell capacity sweeps | Eight rates per carrier, one repetition per rate | Pilot calibration for the older single-cell configuration |
| `Isolation_Both_High` | One saved repetition | An integrated pilot, not a statistically complete isolation comparison |
| `Proposed` | One older saved run | Historical experiment with different UE naming/layout; cannot substitute for the current principal comparison |
| `Integrated_64UE`, scalability 32/128/256, mobility sensitivity | Configurations exist; no matching result directories found | Planned experiments, not completed evidence |
| Current primary-only versus all-carrier beacon baseline | No runnable matched pair found in the current INI | Needs restoration as a controlled ablation |

The current common configuration uses 3.9 and 2.595 GHz, numerology 2 on both carriers, 51 RBs each and simplified TDD. The submitted paper uses 4 and 2 GHz, different numerologies and RB counts, and FDD. Consequently, current results require a rewritten parameter table and regenerated figures/tables; they are not interchangeable with the original results.

The existing single-cell runs use five H-ARQ processes, whereas the new stress runs record 16 at TN cells and 32 at satellite cells, with UE NR support for 32. A coordinate translation of the isolated single-cell experiment is not itself a substantive problem, but the changed H-ARQ settings and engine history require an equivalence check or recalibration/rerun before treating old and new results as one experiment family.

## Reviewer-by-reviewer disposition

Status terms: **partial** means some implementation or evidence exists but the comment cannot yet be closed; **missing** means no sufficient matching evidence was found; **writing** means new runs alone cannot answer it. No broad simulation-related comment is fully closed for the final, current integrated study.

| Comment | Simulation requirement | Current disposition | Required action |
|---|---|---|---|
| R1 overall novelty objection | Mixed: positioning plus new evidence; a new algorithm only if claimed | Writing / unresolved | Describe the contribution as enabling and validating carrier-group mobility in Simu5G. Establish generalizable findings about when resource partitioning survives mobility. If algorithmic novelty is required, define and evaluate an actual new policy; extra seeds do not create novelty |
| R1.1 literature positioning | Primarily writing | Writing | Compare the exact problem, mechanism, assumptions and KPIs with CA slicing, predictive/conditional handover and multi-connectivity. State what the correction enables and what existing algorithms already solve |
| R1.2 carrier preservation versus slice continuity | Both analytical definition and service measurements | Partial | Replace the implication 'same carrier therefore service continuity' with separate mapping, resource and service criteria. Evaluate PDR, deadline compliance, successful-data gaps, recovery and outage alongside carrier invariance |
| R1.3 duration | New experiments | Partial | 60 s improves on 20 s but does not establish long-term behavior. Add a longer-duration study with persistent coverage, sufficient transitions and independent repetitions; report KPI stability across durations |
| R1.4 repeated statistics | Analysis plus repeated experiments | Partial | Single-cell statistics exist. Aggregate the integrated runs, complete the intended repetitions, and compute paired effect estimates/CIs for the actual treatment-baseline comparison |
| R1.5 state-of-the-art mobility comparator | New policy implementation/experiments | Missing | Keep the beacon ablation, but add at least one operational, literature-grounded NTN mobility comparator. Apply carrier discovery support to all policies so a comparator is not disabled by the simulator defect |
| R1.6 handover KPIs | Instrumentation, valid model and new reporting | Partial | Interruption/loss/recovery/ping-pong scripts exist, and current raw events exist. Correct their interpretation, report per service and transition type, and implement or explicitly qualify failure/RLF mechanisms |
| R1.7 unrealistic SINR | Diagnosis and recalculation | Unresolved | Extreme samples persist in the new proposed runs. Trace coverage/feedback state and distinguish invalid/out-of-coverage measurements from connected-link SINR; report outages separately and regenerate results |
| R1.8 ideal LOS | Channel sensitivity experiments | Missing | Current runs still fix LOS for both domains. Add independently controlled TN LOS/NLOS and NTN LOS/NLOS/dynamic cases; document fading assumptions and observed LOS transitions |
| R1.9 dynamic slicing | Scope decision; new implementation if broad slicing claims retained | Missing by design | Explicitly limit the study to static carrier partitioning. Full orchestration is a separate contribution. If broad practical slicing claims remain, implement admission/resource/QoS control and measure its benefits and overhead |
| R1.10 small mMTC benefit versus overhead | Service reliability and overhead experiments | Partial | Existing isolation work is relevant, but raw throughput is weak for sparse traffic. Report delivered/on-time messages, outage, starvation and overhead. Zero-duration beacons do not yield a real airtime cost |
| R2.1 originality | Primarily writing, informed by comparison experiments | Writing / unresolved | Distinguish CA at gNBs, single-carrier UEs, static resource partitioning, existing handover policy and the simulator change. Avoid claiming a new end-to-end slicing or mobility framework |
| R2.2 service isolation | Controlled load/isolation experiments | Partial, with useful completed evidence | Retain and update single-cell overload tests; complete integrated phase/cell/service analysis, define practical equivalence margins and measure shared infrastructure effects. Frequency separation alone does not prove QoS guarantees |
| R2.3 mechanism detail | Source-backed explanation and event validation | Partial | Document beacon frequency selection/filtering, candidate ranking, hysteresis/TTT, report/start/completion, forwarding/release and TN/NTN classification. Distinguish simulator calls from timed over-the-air messages |
| R2.4 varied configuration/traffic | New experiments and justification | Partial | Current topology and stress loads broaden the study. Execute the configured population and mobility sweeps; vary at least one structural overlap/geometry condition and include the original sparse workload |
| R2.5 handover performance | New reporting and model validity | Partial | Raw current runs can supply application loss/gaps and recovery. Report valid success/failure definitions and opportunities missed without a handover start; do not present the configured 50 ms as measured user-plane interruption |
| R2.6 SINR verification | Trace investigation and corrected tables | Unresolved | Same work as R1.7; replacing entries with N/A does not establish the cause or eliminate the artifact |
| R2.7 throughput/delay variability | Repeated metrics and distributions | Partial | Single-cell CIs exist; integrated summaries do not. Add delay CDF/tails, per-UE fairness/starvation, on-time delivery, censored backlog and paired comparisons, not just four representative UEs |
| R2.8 propagation modeling | Documentation, formula/runtime validation and sensitivity | Partial | Current engine is a large-scale TR 38.811-based model with shared Simu5G fading, not the full report channel. State versions, units, link budget, geometry, coverage, delay, band approximations, stochastic settings and omissions |
| R2.9 baseline fairness | Controlled experiment plus explanation | Partial in manuscript, missing as current reproducible pair | The PDF already limits Baseline 1 to context. Restore a principal pair with identical radio/mobility/traffic/engine settings and only beacon policy changed. Compare service/carrier role swaps to assess frequency advantages |
| R2 minor: traffic rationale | Writing and traffic sensitivity | Partial | Explain why these proxies were selected. Separate sporadic 500-B bursts from the continuous synthetic overload workload; the latter is not evidence of realistic massive IoT traffic |
| R2 minor: limitations | Writing tied to observed evidence | Writing | State static mapping, one carrier per UE, simplified handover/RLF/control timing, finite linear satellite train, LOS, unbounded queues, band approximation and limited population/topology |
| R2 minor: conclusion strength | Writing after valid evaluation | Writing | Limit conclusions to the mechanisms and conditions actually tested. Carrier-preserving attachment does not establish seamless or lossless service |

## Specific findings that change the revision priorities

### 1. Extreme SINR is still present in the current proposed configuration

The following are fresh checks of repetition 0, not the original manuscript's baseline:

| Case | Minimum measured DL SINR | Samples below -200 dB / measured samples | Minimum received-DL diagnostic SINR |
|---|---:|---:|---:|
| `Stress_LowLow` | -844.5466 dB | 19,791 / 709,847 (2.788%) | -13.7750 dB |
| `Stress_mMtcHigh` | -844.5466 dB | 19,266 / 709,844 (2.714%) | -11.9231 dB |
| `Stress_eMbbHigh` | -844.5466 dB | 19,796 / 709,841 (2.789%) | -10.3470 dB |
| `Stress_BothHigh` | -844.5466 dB | 20,295 / 709,845 (2.859%) | -6.8524 dB |

The -200 dB threshold above is only an audit screen for pathological samples; it is not a proposed physical validity rule. Do not fix this by clipping samples at that threshold.

Source inspection identifies a strong candidate explanation: `NtnChannelModel` returns the numeric attenuation sentinel `ATT_OUT_OF_COVERAGE = 999.0`, and the feedback SINR calculation can emit numerical values after attenuation is applied. This is consistent with the magnitudes observed. It does **not yet establish the exact causal history of the original -666/-840 dB means**; that requires the original trace/version or a controlled reproduction.

Required instrumentation: time, UE, evaluated source/target cell, carrier, coverage status, LOS, path loss, desired received power, interference/noise, sample purpose, serving state and decoder result. Associate the validity decision with the actual evaluated link, not merely the UE's serving-cell ID. Represent no valid link/out-of-coverage explicitly. Report connected-link SINR distributions conditional on valid links, and separately report outage duration/probability and excluded sample counts. This avoids making the worse baseline look artificially good by deleting its outage periods.

Also inspect the high SINR tail (roughly 97-103 dB maxima in these measured traces), using the configured noise bandwidth, near-cell distances and transmit-power convention. These maxima are not automatically proof of a bug, but the link budget needs verification.

### 2. Completed handovers coexist with substantial service interruption

For `Stress_LowLow`, repetition 0:

- 463 attempts completed: 20 TN->TN, 21 TN->NTN, 21 NTN->TN and 401 NTN->NTN. The implemented outcome rule reports 463 successes, zero failures and one ping-pong.
- All 463 satisfy the configured carrier-preservation predicate. Only 448 have a target-interval DL-frame diagnostic sample; 15 have configured-carrier evidence only.
- The existing geometry reconstruction places the target outside its configured coverage at completion in 15 TN->NTN records.
- Application reception gaps around handovers have medians of **301.75 ms for eMBB** and **310.25 ms for the synthetic mMTC load**, among records with arrivals on both sides. These are traffic-dependent gaps, not calibrated 3GPP interruption measurements.
- The existing per-packet accounting over the resolved whole-run cohort reports PDR 0.9767 for eMBB and 0.9766 for mMTC. All its unmatched packets in this low-load repetition lie in the union of the handover windows; outside those windows it reports PDR 1.0. These observations identify a problem worth investigating, not a repeated-run effect estimate or a causal drop classification.
- For the separate measurement cohort sent in [5,59) s, PDR is 0.9748 and 0.9758. Do not mix these denominators with whole-run figures.

This example is direct evidence against equating carrier preservation with uninterrupted service. Use it to motivate a layered evaluation: mapping preserved, resource partition preserved, and application requirements met are three different questions.

The radius check also fails on one near-edge completed attachment in each of `Stress_eMbbHigh/0` and `Stress_BothHigh/0`: at 42.050 s a UE attaches to TN2 at about 2.501 km, outside the 2.500 km cutoff. This could arise from measurement/execution timing and movement across the boundary; it is not enough evidence to diagnose the exact implementation defect. Reproduce it and examine target validity at measurement, decision and completion. Do not report the current validation as fully passing.

### 3. Some nominal radio-interruption metrics are not successful-delivery metrics

`handover_metrics.py` infers its DL radio gap from `rcvdSinrDl` timestamps. In the current engine, `StochasticChannelModel::error()` emits that signal **before** its random reception-failure return. The trace therefore records evaluated reception attempts, including failures; it is not a trace of successfully decoded PDUs. It also lacks an explicit source-cell tag for the last-source/first-target attribution.

Add a success-tagged PHY/MAC delivery event carrying the source cell and packet/PDU identity. Measure successful source-to-target gaps, and retain application interruption separately. Continue to mark sparse-traffic gaps unresolved; a quiet sensor can have a long inter-arrival gap without a handover interruption. For an interruption experiment, use a separately labeled low-rate probe with sufficiently dense timing, account for its load, and retain the real sparse traffic for service outcomes.

### 4. Failure and RLF need mechanisms, not just counters

Preparation is implemented through same-time direct calls and always admits the UE. Started handovers complete after configured detach/attach timers (50 ms total here); no full RRC/RACH exchange is simulated. The analysis defines a failure primarily through noncompletion or a detach within one second after completion.

Consequently, a 100% completion/success rate does not establish robust handover or a realistic HOF probability. A primary-only beacon baseline may miss a necessary transition without starting any attempt at all, which also evades an attempt-based failure denominator.

At minimum, measure missed required transitions, time with no usable link, coverage loss, post-handover connection loss and recovery under clearly declared operational definitions. For a claim of standards-based RLF/HOF, implement and validate the relevant link monitoring/timers, access/preparation failures and recovery behavior. TS 38.331 defines mechanisms such as N310/N311/T310 and reconfiguration failure, rather than equating one SINR threshold or serving-cell zero with all RLF cases: [ETSI TS 138 331](https://www.etsi.org/deliver/etsi_ts/138300_138399/138331/16.20.00_60/ts_138331v162000p.pdf).

Do not inject arbitrary failure probabilities merely to obtain nonzero results. Derive failure from modeled conditions or identify a calibrated abstraction. Censor late events without a full observation window. Report pending, unobserved and not-recovered cases explicitly.

### 5. Isolation evidence is useful but narrower than the paper's title

The existing 20-run single-cell data report:

- eMBB at 40% offered load: 49.7977 Mbit/s delivered and PDR 1.0 both with low mMTC load and overloaded mMTC. Its p95 delay is about 2.453 ms in both cases.
- mMTC at 40% offered load: 49.2864 Mbit/s delivered with low eMBB load and 49.2714 Mbit/s with overloaded eMBB. The paired difference is -0.01503 Mbit/s with a 95% CI half-width of 0.03090 Mbit/s; PDR remains 1.0.
- Overloading both carriers produces growing queues and p95 delays around 24 s in the saved 60-second runs. This is not a stationary low-delay operating point.

These results support weak cross-service coupling under the tested separate-carrier conditions. They do not demonstrate dynamic admission/orchestration, standardized QoS differentiation, or protection against every shared-resource bottleneck. A CI containing zero is not proof of equality. Define a practically acceptable degradation margin, then show the entire CI lies within it (or use a suitable equivalence test).

In the integrated case, analyze the train and stationary background separately, then split by actual serving TN/NTN cell and transition category. Network-wide totals and large stationary populations can conceal severe degradation for the mobile UEs. Use per-UE distributions and starvation as well as service totals; MAXCI is the current default scheduler and can favor stronger channels under overload.

### 6. End-of-run accounting can mistake queued traffic for irreversible loss

The service analysis counts packets sent before end minus one second and labels unmatched packets lost. A one-second grace period cannot establish irreversible loss when delivered-packet p95 delay is around 24 seconds and RLC queues are unbounded. Even packets sent well before the final second may remain queued.

Choose the claim first: deadline misses, delivery by the observation horizon, or permanent drop. For permanent loss, stop traffic, drain queues sufficiently, and reconcile application IDs with queue/H-ARQ/release drops and residual backlog. For service reliability, report delivery by a declared deadline; queued packets past their deadline are failures of that service criterion even if later delivered. Report delay conditional on delivery together with the deadline-miss fraction to avoid survivor bias.

`carrier_cell_metrics.py` also hard-caps its analysis at 60 s (`T_END_MAX`), and the eMBB sender finishes at 60 s in the common INI. A longer `sim-time-limit` alone would produce a misleading duration extension. Parameterize measurement end, traffic end and drain interval together.

### 7. Additional beacon cost is not currently modeled as radio airtime

`PhyEnb::createBeaconMessage()` sets beacon duration to zero; the extra broadcasts do not consume scheduled PRBs. Similar average served-block counts cannot establish negligible over-the-air signaling cost.

For the current 22-cell, two-carrier scenario and 0.5 s beacon interval, the source implies approximately **44 extra beacon transmissions/s**, or 2,640 over 60 s, before endpoint counting conventions. This is an analytic event-count prediction, not measured byte/airtime overhead. Record beacon transmissions, receiver processing, control messages and simulator runtime. To claim real radio cost, implement a justified message/resource/airtime model or provide a clearly labeled analytical bound. For sparse mMTC, normalize useful delivered/on-time messages against that cost, not just kbps.

## Recommended experiment sequence

### Priority 0: make the evidence valid before a large campaign

1. Freeze and archive the engine/configuration versions, actual loaded binary, build mode, seeds, parameter snapshots, scripts and analysis windows. Separate historical result families from the current study. Use explicit RNG streams for geometry, channel and traffic where matched exogenous realizations are intended; equal seed-set numbers alone do not guarantee identical future channel draws when different workloads consume RNG calls differently.
2. Diagnose the extreme SINR path and add validity/source/success tagging. Validate link budgets and coverage-boundary behavior. Reproduce the near-edge attachment failures and the 15 out-of-coverage completions; decide whether a correctness fix or a declared timing abstraction is needed.
3. Correct packet censoring, interruption and recovery definitions. The present 90%-of-source-throughput recovery metric can be unattainable after moving from a higher-capacity TN link to a lower-capacity NTN link, and a single 100 ms burst can report immediate recovery. Report source-relative recovery separately from attainment of a target-link/SLA reference, and require a declared sustained interval. Keep not-recovered events in the denominator.
4. Recalibrate each carrier under the final topology/H-ARQ/channel settings. Capacity is location-, scheduler-, service- and mobility-dependent; the old network-wide per-UE capacity is not a universal cell capacity. Treat 40%/140% as calibrated offered-load scenarios and verify actual RB saturation/backlog per cell. The stress constants 108.5/87.0 Mbit/s also need a reproducible saved calibration and uncertainty assessment.
5. Run the current four validation scenarios and current stress checks again. Distinguish geometrical coverage, successful decoding and application delivery; passing one does not prove the others.

### Priority 1: complete the minimum defensible revision

| Experiment | Design | Main purpose |
|---|---|---|
| Beacon ablation | Same corrected engine and full configuration; primary-only vs all-carrier beacons. Original sparse traffic and controlled-load conditions. Same population, spectrum, numerology, powers, scheduler, H-ARQ and geometry | Causal effect of the implementation change; R2.9 and mMTC benefit |
| Resource isolation | Update the four single-cell cases, then analyze all four integrated stress load cases by mobile/background cohort and actual serving phase | R1.2/R1.9/R2.2: quantify cross-service impact rather than assert it |
| Service continuity | Every service x TN->TN, TN->NTN, NTN->TN and NTN->NTN category, with opportunities/attempts/completions/outages, successful-data/application gaps, delivery/deadlines and recovery | R1.6/R2.5/R2.7 |
| Repetition/statistics | Begin with the 10 existing stress repetitions after validity checks; complete 20, or more if needed to meet a predeclared precision target. Pair differences by seed and resample independent runs | R1.4/R2.7; a practical initial plan, not a universal sufficiency rule |
| Duration | A practical starting sweep is 60/300/600 s, extending to 1,200 s for selected conditions if precision or stability remains poor. Keep sufficient coverage and traffic throughout, plus a drain period | R1.3 and R2.4; measure sensitivity, not simply elapsed wall time |
| Channel robustness | Independently vary TN LOS/NLOS and NTN LOS/NLOS/dynamic, using the same calibration rules and matched conditions across treatments | R1.8/R2.8 |
| NTN mobility comparator | One implemented and validated literature/standards-grounded conditional or predictive handover comparator, plus a tuned measurement-based reference | R1.5 and contribution positioning |

The existing linear satellite train travels 450 km in 60 s. At 600 s the leading platform would travel 4,500 km and the finite train would no longer supply the same local coverage; current coordinate bounds would also be exceeded. Extending duration therefore requires an explicit ongoing satellite/beam/coverage model or a sufficiently extended validated train, appropriate motion mapping and constraints. Do not let boundary reflection create artificial long-term mobility. A 500 km/h stress train is a useful accelerated test, but retain ordinary pedestrian/vehicle cases as well.

CHO and multi-connectivity address a different layer of the problem from making carrier groups discoverable. For example, Rel-17 describes NTN CHO conditions involving measurements and time/location in [TS 38.300, section 16.14.3.2.2](https://www.etsi.org/deliver/etsi_ts/138300_138399/138300/17.00.00_60/ts_138300v170000p.pdf). Merely changing hysteresis or time-to-trigger is not a full CHO implementation: candidates must be prepared and their conditional execution semantics modeled. The cited [Al-Ansi et al. work](https://orbilu.uni.lu/handle/10993/62165) combines multi-connectivity, conditional/location-based handover and packet duplication. A reproduction must account for simultaneous links and duplicated resource use; matching a paper's algorithm name is insufficient.

All operational mobility comparators should have working carrier discovery and the same underlying channel/radio assumptions. The deliberately limited primary-only case remains an implementation ablation, not the sole scientific competitor. If predictive eligibility is added to fix/avoid target exits, evaluate it separately so its benefit is not attributed to broadcasting alone.

### Priority 2: demonstrate breadth and practical trade-offs

- Execute `Scalability_32UE`, `Scalability_128UE`, `Scalability_256UE` and `Mobility_Sensitivity`; evaluate population density separately from offered load. At fixed per-UE load, increasing UE count changes both variables.
- Add at least one structural sensitivity: TN overlap width, satellite coverage/spacing, altitude/elevation or satellite phase. Adding satellites merely to extend the same train's duration is not a structural scalability evaluation.
- Sweep beacon interval and a small declared set of hysteresis/TTT settings after controlling sample-age rules. Separate parameter tuning from final held-out evaluation.
- Add a resource-sharing comparator with a matched total spectrum/power budget and explicit UE capability assumptions. Avoid comparing two dedicated 40 MHz carriers against one shared 40 MHz carrier and attributing the difference to slicing. A shared-carrier/pooled scheduling comparator may change carrier capabilities; declare that limitation. Use a service-to-carrier swap to assess the influence of 2.595 versus 3.9 GHz independently of labels.
- Preserve the original sporadic mMTC workload and add synchronized bursts/alarms. Continuous multi-Mbit/s traffic on the mMTC carrier is a resource stress workload, not a realistic sensor model. Practical massive-access claims would additionally need uplink/access-load evaluation and an appropriate device population.
- If retaining practical dynamic-slicing claims, implement a declared admission/resource/QoS controller; compare it to static reservation under time-varying demand using utilization, blocking, SLA violations and control cost. This is a larger scope choice, not a mandatory addition to a clearly limited static-partitioning paper.

## Analysis/reporting requirements

For each principal comparison, give the independent-run count, mean, SD, 95% CI and paired treatment difference with CI. Treat UEs, packets and handovers within one run as dependent observations. The current run-level t intervals and cluster resampling are a good foundation. The existing 30-events/10-runs flag is a heuristic and is not a precision guarantee, especially for rare failures. A bootstrap of all-success runs returning [1,1] cannot establish impossibility of failure.

Add service x handover-category groups, rather than reporting only service groups and category groups separately. Show event counts, UE exposure, usable-data fractions, sparse/unresolved events and not-recovered cases. Report failures per attempted handover and missed-transition/outage outcomes separately. Test sensitivity to the declared ping-pong window, and distinguish planned train return journeys from undesirable rapid reversals.

Predeclare service requirements or study-specific acceptable degradation margins. Suitable outcomes include delivered and on-time packet ratios, deadline-miss ratio, service outage fraction, per-UE goodput, worst-user/starvation rates, delay median/p95/p99 and backlogs/drops by cause. These are empirical criteria for this emulation; do not label them complete standardized slice continuity.

For propagation, state TR revision, FSPL units (the manuscript's constant 32.45 with GHz requires distance in metres), geometry, endpoint gains, bandwidth/noise, LOS/SF/fading parameters, service-link flight time, Doppler assumptions and hard coverage cutoffs. In current saved stress parameters, shadowing and fading are enabled despite fixed LOS, service-link propagation delay is enabled, and satellite Doppler is disabled. Fixed LOS is therefore not the same as a deterministic channel. The 2.595/3.9 GHz satellite use and S-band table mapping are research approximations; a TR-based large-scale model is not a full standards-conformant NTN channel or frequency plan.

Useful revision figures/tables are: parameter/provenance table; implementation-only signaling sequence; matched-baseline effect table with CIs; valid SINR CDF plus outage/sample-validity table; handover KPI table by service and transition; event-aligned successful goodput with run-based uncertainty; victim-service degradation versus other-service load; delay/deadline/fairness distributions; duration/channel/population sensitivities; and overhead-versus-service-benefit results. Avoid relying on four selected UE plots as the statistical evaluation.

## Where the work belongs

| Location | Required work |
|---|---|
| `simulations/omnetpp.ini` and experiment INIs | Restore matched beacon treatment pair; explicitly record relevant defaults; add channel/duration/overlap cases; parameterize traffic end and measurement/drain windows |
| `ItNtnSlicingNetwork.ned` / satellite mobility | Supply validated coverage for longer experiments; provide structural topology variants |
| Simu5G `PhyEnb` | Controlled beacon-policy ablation; beacon count/size/resource instrumentation if overhead is claimed |
| Simu5G `NtnChannelModel` / `StochasticChannelModel` | Source/validity-tagged SINR; prevent sentinel contamination of physical statistics; successful-decoding trace |
| Simu5G `ConnectionControlUe` and mobility control | Investigate coverage at decision/completion; explicit outage/missed-transition outcomes; failure/RLF model or clearly limited operational alternatives; CHO/predictive comparator if selected |
| `handover_metrics.py` / `ntn_results.py` | Successful-data/source-based gaps; censoring and cohort consistency; robust recovery reference; no-data intervals and explicit opportunity denominator |
| `carrier_cell_metrics.py` | Remove fixed 60 s analysis cap through explicit parameters; queue/drain/deadline accounting; cohort/serving-phase isolation |
| `aggregate_runs.py` and comparison analysis | Joint service/category summaries; paired baseline effects; not-recovered/unresolved fractions; practical equivalence and exposure/precision reporting |
| `tests/validate_topology.py` | Re-run current scenarios; add focused regressions for observed edge/censoring/measurement issues rather than interpreting stale results as current validation |

Existing commands can produce the present analysis files once the definitions and data family are finalized:

```sh
# From the project root, with the documented OMNeT++ environment loaded:
python3 tests/validate_topology.py --run
python3 tests/validate_topology.py --stress --results simulations/results
python3 analysis/handover_records.py simulations/results/Stress_LowLow
python3 analysis/aggregate_runs.py simulations/results/Stress_LowLow
```

The validation command writes per-handover CSVs; use a separate result directory/archive when preserving an earlier family. The proposed long-duration and CHO experiments do not yet have runnable configurations; do not claim those commands already exist. Complete the measurement/model corrections before using large campaigns as final paper evidence.

## Defensible conclusion after the recommended work

The present implementation enables single-carrier UE groups to discover and change between TN/NTN cells while retaining their configured carrier. Existing single-cell experiments support resource separation under the tested load changes. Current integrated traces also show that mapping and handover completion can survive while application delivery degrades. A revised paper should quantify those conditions and limits. Claims of seamless continuity, robust RLF performance, end-to-end slicing, or superior NTN mobility need the additional mechanisms and comparisons described above.
