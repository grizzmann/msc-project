# Reviewer response table (draft)

Carrier separation is what isolates the slices in this model. When only the
other slice's train goes from 10% to 140% load, the delivery of every UE group
changes by less than 0.1 points on separate carriers. On one shared carrier it
drops by up to 5.15 points for the train and 4.41 points for the satellite
background UEs.

"Status" says what is left:
- **Answered:** simulation evidence is ready.
- **Partly:** the evidence covers some of the comment.
- **Text:** needs your writing; no simulation can answer it.
- **Out of scope:** explain in the paper why not.

All numbers come from the 80 revision runs:
- 8 scenarios: separate carriers or one shared carrier, each with both trains light, mMTC overloaded, eMBB overloaded and both overloaded.
- 10 runs of 90 s for each scenario.

Each number is the mean over the 10 runs, with its 95% interval. The tables and
the plain-language summary (`results_summary.md`) are in
`simulations/results/revision/analysis/`; the scripts are in `analysis/stress/`.

## Evidence

Change in train delivery, in percentage points, when only the other slice's
train goes from 10% to 140%:

| This slice's train | eMBB, separate carriers | eMBB, shared carrier | mMTC, separate carriers | mMTC, shared carrier |
|---|---|---|---|---|
| at 10% | −0.02 ±0.05 | **−2.62 ±0.35** | +0.02 ±0.13 | **−0.66 ±0.13** |
| at 140% | −0.00 ±0.01 | **−5.15 ±0.55** | +0.00 ±0.01 | **−3.51 ±0.45** |

Satellite background UEs, same comparison:

| Slice | This slice's train | Separate carriers | Shared carrier |
|---|---|---|---|
| eMBB | at 10% | +0.03 ±0.04 | **−4.41 ±0.72** |
| mMTC | at 10% | +0.06 ±0.08 | **−4.27 ±0.79** |
| eMBB | at 140% | +0.01 ±0.05 | −0.18 ±0.15 |
| mMTC | at 140% | −0.04 ±0.10 | −0.05 ±0.09 |

- **Tower background UEs:** no change (0.00) in any comparison.
- **Separate carriers:** every change above lies within ±1 point by the equivalence test (p < 0.001).
- **Shared carrier:** the changes in bold are significant (paired t, p < 0.001).

Other results used below:

- **Delay of the eMBB train when the mMTC train goes to 140%** (eMBB at 10%):
  - Separate carriers: median 18.5 → 18.4 ms, p95 772 → 769 ms.
  - Shared carrier: median 50 → 140 ms, p95 1,399 → 1,508 ms.
- **Delay of the satellite background UEs (p95) when the other slice's train goes to 140%:**
  - Separate carriers: eMBB 255 → 257 ms, mMTC 635 → 641 ms.
  - Shared carrier: eMBB 534 → 817 ms, mMTC 650 → 934 ms.
- **Same slice:** overloading a slice costs its own train 67.9 points for eMBB (78.4 → 10.5%) and 67.4 points for mMTC (77.8 → 10.4%) on separate carriers. On a shared carrier it costs 56.7 and 61.0 points.
- **Same slice, satellite background UEs:** on separate carriers only their own slice's train load matters.
  - With the train's eMBB at 140%, satellite eMBB falls from 88.7 to 81.2% and satellite mMTC stays at 81.1%.
  - With the train's mMTC at 140%, satellite mMTC falls from 81.0 to 72.9% and satellite eMBB stays at 88.8%.
- **A shared carrier lets an overloaded slice borrow** the other slice's idle blocks. Compared with separate carriers:
  - With the other slice light, the overloaded mMTC train gets 16.9 instead of 12.8 Mbit/s (+31%), and the overloaded eMBB train 17.5 instead of 15.5 Mbit/s (+13%).
  - With both overloaded, the eMBB train gets 9.9 instead of 15.5 Mbit/s (−36%).
- **The two setups at light load:** with both trains at 10%, the shared carrier delivers less (shared against separate):
  - Train: eMBB 68.5 against 78.4%, mMTC 74.6 against 77.8%.
  - Satellite background UEs: eMBB 80.4 against 88.7%, mMTC 78.7 against 81.0%.
- **Tower background UEs:** 99.99–100% delivery in every run of every scenario. They have a delay tail when their own slice is overloaded: on separate carriers TN2's p99 goes from 2.7 to 112 ms for eMBB and from 2.3 to 160 ms for mMTC.

## Reviewer 1

| # | Comment (short) | Status | Response |
|---|---|---|---|
| Intro | Novelty limited to a Simu5G workaround; no new algorithm | Text | Reframe the paper as a controlled test of whether carrier separation provides isolation, with a shared-carrier control. Do not claim a new algorithm. |
| 1 | Literature review descriptive | Text | Yours to write: position the work against existing NTN mobility and slicing studies. |
| 2 | No justification that carrier preservation shows slice continuity | Answered | It does not, and the paper should say so. Preservation is 100% by construction, because each UE has one carrier. The evidence is the service-level comparison above. Add a short argument in the text. |
| 3 | 20 s is too short | Partly | Runs are now 90 s, with about 1,195 handover attempts per run (11,950 per scenario). The train is served by 2 towers and 16–18 satellites per run. The satellites start 2.4 km further along their track in each repetition, so the 10 runs cover one satellite spacing (24 km). A full satellite pass and long-term behaviour are not evaluated: state this. |
| 4 | No statistics | Answered | 10 seeded runs per scenario, paired by repetition: every scenario uses the same random numbers. Methods: 95% t intervals, paired t, Wilcoxon, equivalence tests (±1 point margin, our choice, must be stated), and Bonferroni correction for multiple tests. Handover ratios use a cluster bootstrap over runs. |
| 5 | No comparison with conditional handover, dual connectivity | Out of scope | Dual connectivity, multi-connectivity and conditional handover are not simulated. Explain why, and compare with published results in the text if possible. |
| 6 | Missing handover KPIs | Partly | The runs measure interruption, failure rate, ping-pong, lost connections and time on a cell that does not cover the UE (see Handover numbers below). Radio link failure and its probability are **not modelled**: state this. |
| 7 | SINR of −666 and −840 dB | Answered | The −828 to −860 dB samples come from the 999 dB attenuation beyond a satellite's beam edge: the UE's serving satellite no longer covers it. About 337,600 of the 10.6 million samples per scenario (3.2%) are below −500 dB. Of these, 105 are labelled in coverage (100 on the shared carrier), all for train UEs on a satellite. No −666 dB value appears. Report in-coverage SINR and outage separately. |
| 8 | Idealised line of sight | Answered | Every scenario now draws line of sight from the 3GPP probabilities: TR 38.901 Urban Macro for towers and TR 38.811 Urban for satellites, with spatial consistency (TR 38.901 section 7.6.3). Every scenario also adds downlink interference from all cells and four neighbour sites. |
| 9 | Static mapping ignores dynamic management | Out of scope | The study deliberately tests static mapping. State that admission control, orchestration and QoS-aware management are not covered. |
| 10 | mMTC gains small | Text | Drop the mMTC-gain claim: no run compares with unmodified Simu5G. Beacons on every carrier are a method detail, needed so that UEs can hand over on their own carrier; they are not a result. |

### Handover numbers (comment 6, and Reviewer 2 comment 5)

Every UE takes its own handover decisions, the 20 train UEs included (A3 on
their own carrier). The 20 train UEs share one position, and through spatial
consistency one line-of-sight state and shadowing towards each cell. Each keeps
its own fast fading.

Counts are per run. Ratios use a cluster bootstrap over runs, because the 20
train UEs stand at one point and do not hand over independently. Decisions use
beacon strength, which does not depend on load or interference. With the same
random numbers, the handovers are therefore the same at all four loads of a
setup.

Separate carriers, both light → both overloaded:

| Type | Attempts over 10 runs | Reception gap (s) | Delivery ±0.5 s around handover (%) |
|---|---|---|---|
| Tower → tower | 1,488 | 0.67 → 0.67 | 29 → 11 |
| Tower → satellite | 1,898 | 0.36 → 0.37 | 54 → 14 |
| Satellite → tower | 1,876 | 0.27 → 0.29 | 50 → 13 |
| Satellite → satellite | 6,687 | 0.35 → 0.51 | 71 → 53 |

The shared carrier has nearly the same counts (1,500, 1,885, 1,864 and 6,700).

- **Who hands over, per run:**
  - The train: 723 times, 36 per UE (one every 2.5 s).
  - The satellite background UEs: 472 times, 28 per UE, 97% of them satellite → satellite.
  - The tower background UEs: never.
- **Failure rate:** tower → satellite fails in 40 of 1,898 attempts (2.1%; success 97.9%, 95% interval 95.3–100%).
  - It is all or nothing per run: in 2 of the 10 runs (repetitions 1 and 9) all 20 train UEs fail together, and in the others none fail.
  - Every failure is a handover from TN2 to a satellite that covered the train when the handover started but not when it completed 50 ms later. The UEs stayed on it for 0.45 s without coverage, then moved to the next satellite at the next beacon round.
  - The other types have no failures in 10,051 attempts.
- **Lost connections:** none on separate carriers. On the shared carrier, satellite background UEs lost their connection 8 times in 10 runs (7 of them mMTC UEs), each for 3.0 to 3.5 s. Each time, their satellite fell below −14 dB and no other cell was above it.
- **Ping-pong** (back to the previous cell within 1 s): 2,395 of 11,949 attempts (20%), and 2,410 on the shared carrier.
  - All of them are by the train: a third of its handovers.
  - The cause is the rule: a UE switches as soon as another cell is 1 dB stronger, with no time-to-trigger and no filtering, and each link fades on its own.
  - Where two cells are about equally strong, the train switches back and forth. This happens between TN1 and TN2 near 48.6 km and at the tower/satellite borders.
- **Interruption** (from the last downlink frame from the old cell to the first from the new one), median per handover: train 71 ms and satellite background UEs 332 ms (shared carrier: 105 and 342 ms).
  - For the satellite UEs, most of it comes before the switch: the old satellite stops delivering a median 242 ms before the handover starts.
  - This is because a UE acts only at the next beacon round, every 0.5 s.
- **Time on a cell that does not cover the UE:** 9.0% for satellite background UEs, 3.9% for the train.
- **Throughput recovery:** 0.08 → 0.14 s overall.
- **Floor:** the 50 ms handover execution is a setting, not a measurement.

## Reviewer 2

| # | Comment (short) | Status | Response |
|---|---|---|---|
| 1 | Novelty not established | Text | Same as Reviewer 1 intro. |
| 2 | Isolation, QoS, cross-service interference | Partly | Resource isolation is tested (Evidence table). **QoS differentiation is out of scope.** Both carriers use the same max-C/I scheduler. A slice gets no protection from its own overload, and that overload also reaches the slice's background UEs on the train's satellite. Interference between cells on the same carrier is modelled (all cells and four neighbour sites). Interference between the two carriers is not, because the model has no adjacent-channel leakage. |
| 3 | Explain handover signalling | Text | Facts to use: <ul><li>Beacons on every carrier every 0.5 s.</li><li>The UE decides 10 ms after a beacon round, so that the satellite beacons of the same round have arrived.</li><li>A3 event, 1 dB hysteresis, no time-to-trigger, no layer-3 filter; the target is the strongest candidate.</li><li>Below −14 dB the UE moves at once to the best cell above −14 dB, or detaches until one qualifies.</li><li>122 X2 links: TN1–TN2, each tower to all 31 satellites, and each satellite to its two nearest neighbours on each side.</li><li>Preparation takes no simulated time and always admits; execution takes 50 ms.</li><li>No RACH or RRC messages are simulated.</li></ul> |
| 4 | Short run, few cells, 24 UEs; vary conditions | Partly | 2 towers, 31 satellites, 4 interfering neighbour sites, 71 UEs, 90 s. Varied: <ul><li>each slice's train load (10% or 140%);</li><li>the carrier setup (separate or shared);</li><li>the satellites' starting positions (10 over one satellite spacing).</li></ul> Other layouts (towers, satellites, orbit, speed) are not simulated: state this. Justify the 500 km/h train and the background rates in the text. |
| 5 | Interruption, loss, success rate, recovery | Answered | See Handover numbers. Note that radio link failure is not modelled. |
| 6 | Verify SINR | Answered | Same as Reviewer 1 comment 7. Median SINR in coverage on separate carriers, with interference included: <ul><li>tower background UEs: 50–52 dB (46–49 dB on received data);</li><li>train on towers: 10–11 dB (8–9 dB);</li><li>satellites: 9–11 dB (9–13 dB).</li></ul> The first figure is the feedback SINR. Values up to about 89 dB (97 dB on received data) remain for background UEs close to a tower. |
| 7 | Repeated-run statistics, delay distribution | Answered | Delivery, p5/p50/p95/p99 delay, throughput and Jain fairness per UE group, with intervals. |
| 8 | Propagation model details | Answered | <ul><li>Channel: TR 38.811 for satellites (Urban), TR 38.901 for towers (Urban Macro), with line of sight drawn from the 3GPP probabilities and spatial consistency.</li><li>Carriers: 3900 and 2595 MHz, 60 kHz, 51 RBs each (102 RBs at 3900 MHz on the shared carrier), TDD with 7 downlink and 7 uplink symbols per slot.</li><li>Power: towers 46 dBm total (28.92 dBm per RB); satellites 51.65 dBm (34.57 dBm per RB, from the TR 38.821 LEO-600 S-band EIRP density of 34 dBW/MHz); UEs 23 dBm.</li><li>Antennas: 18 dBi (towers), 30 dBi (satellites), 0 dBi (UEs); 2 dB cable loss.</li><li>Noise: −115.43 dBm per RB; noise figures 7 dB (UE) and 5 dB (gNodeB).</li><li>Coverage: satellites cover the 50 km TR 38.821 reference beam, with a hard cut-off (999 dB) beyond it; towers have no coverage limit.</li></ul> |
| 9 | Baseline fairness | Answered | The shared-carrier control keeps total spectrum, power per RB, numerology, UEs, routes, neighbour sites and traffic the same. One difference remains: mMTC moves from 2595 to 3900 MHz (about 3.5 dB more path loss). Each setup is compared with itself, not across setups. |

## Minor comments

| Comment | Status | Response |
|---|---|---|
| Traffic rationale | Partly | Facts: eMBB is CBR with 1400 B packets; mMTC is Poisson with 500 B messages. The train load is 10% or 140% of TN2's capacity measured at one point: 105.4 Mbit/s (eMBB) and 88.1 Mbit/s (mMTC), measured under the earlier radio settings. The background rates (0.741 and 1.593 Mbit/s per UE) are inherited from the earlier layout: say so, and add why these traffic models were chosen. |
| Limitations | Text | Use the list below. |
| Conclusion too strong | Text | Claim only that carrier separation isolates the slices from each other **in this model**, and that it does not protect a slice from its own overload. |

## Limits the paper must state

- **Isolation is partly built into the model.** Each carrier has its own
  scheduler and full power, and there is no adjacent-channel leakage. The
  shared-carrier comparison shows that the effect is real in the model, not
  that a real network would match it.
- **The shared carrier has no slice protection.** The comparison is against no
  protection at all, not against slicing inside one carrier.
- **The shared carrier also moves mMTC from 2595 to 3900 MHz**, which makes its
  signal about 3.5 dB weaker, and no matched-frequency control was run. Part of
  the shared setup's lower delivery at light load may come from this change of
  frequency rather than from the sharing.
- **The satellites are nearly full even at the 10% train load,** because of the
  satellite background UEs. They use 42 and 47 of 51 blocks on separate
  carriers, and 95 of 102 on the shared carrier.
- **Satellite background UEs lose 11% (eMBB) and 19% (mMTC) at the 10% train
  load** on separate carriers. They spend 9.0% of the time attached to a
  satellite that does not cover them. Each UE hands over 28 times per run, and
  its median downlink interruption per handover is 0.33 s, mostly before the
  switch.
- **The handover rule makes the train ping-pong** (1 dB hysteresis, no
  time-to-trigger, no filtering), and the train loses about 22% even at light
  load on separate carriers. State that the absolute train numbers depend on
  this rule. The cross-slice comparison holds the handovers fixed, as they are
  the same at every load.
- **The loads are relative to capacities measured under the earlier radio
  settings** (105.4 and 88.1 Mbit/s). TN2's capacity was not re-measured with
  the current radio and interference.
- **Simu5G was modified.** The fork is based on Simu5G 1.8.0 and is at
  `9db4ff5`. Among other changes, it adds:
  - the TR 38.811 channel model;
  - handover beacons on every carrier;
  - a separate line-of-sight state and shadowing per terrestrial link, with spatial consistency;
  - a fix for very small grants on poor links (`78fc9d0`). A few-byte mismatch between scheduler and RLC is not fully explained.

  Describe these changes as methods, not results. The first repetition of the
  two light scenarios matched earlier check runs exactly.
- **The topology validator was not run on these runs:**
  `tests/validate_topology.py` still expects the old 2.5 km tower coverage
  limit.
- **Only the 80 revision runs are current;** all older results were deleted.
  `omnetpp.ini` still defines other configurations, none of which was run on
  this setup. Examples: the 40% `Stress_*` and `SharedCarrier_*` scenarios,
  `Scalability_*`, `Isolation_*`, `Integrated_64UE`, `Harsh_*`,
  `Timing_LowLow`, `Train20_*` and `Mmtc3800_*`.
