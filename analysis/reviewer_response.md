# Reviewer response table (draft)

Carrier separation is what isolates the slices in this model. When only the
other slice is overloaded, train delivery changes by at most 0.33 points on
separate carriers, and drops by up to 20.82 points on one shared carrier.

"Status" says what is left: **Answered** (simulation evidence is ready),
**Partly** (evidence covers some of the comment), **Text** (needs your writing,
no simulation can answer it), **Out of scope** (explain in the paper why not).

All numbers are means over 10 runs of 90 s (20 for the timing runs) with 95%
intervals. Tables and scripts: `simulations/results/stress90/analysis/` and
`analysis/stress/`.

## Evidence

Change in train delivery, in percentage points, when only the other slice's
train goes to 140%:

| Setup | Scenario | eMBB, separate carriers | eMBB, shared carrier | mMTC, separate carriers | mMTC, shared carrier |
|---|---|---|---|---|---|
| Normal radio | this slice at 40% | −0.05 ±0.13 | **−6.11 ±0.73** | +0.33 ±0.59 | **−5.18 ±0.79** |
| Normal radio | this slice at 140% | −0.07 ±0.22 | **−20.82 ±0.70** | +0.04 ±0.33 | **−11.14 ±1.01** |
| Light baseline (10%) | this slice at 10% | −0.06 ±0.13 | **−5.06 ±0.92** | −0.07 ±0.15 | **−2.27 ±0.23** |
| Harsher radio | this slice at 40% | −0.07 ±1.09 | not run | +0.02 ±0.50 | not run |
| Harsher radio | this slice at 140% | −0.00 ±0.25 | not run | −0.10 ±0.27 | not run |

Satellite background UEs at the light baseline, same comparison:

| Slice | Separate carriers | Shared carrier |
|---|---|---|
| eMBB | +0.09 ±0.29 | **−6.95 ±1.33** |
| mMTC | −0.00 ±0.10 | **−7.49 ±0.91** |

Other results used below:

- **Delay, train eMBB p95, mMTC overloaded, light baseline:** 19.8 → 19.7 ms on
  separate carriers, 15.4 → 981 ms on a shared carrier.
- **Same slice, normal radio:** overloading a slice costs its own train 44.3
  points (eMBB) and 47.7 points (mMTC).
- **Same slice, satellite background UEs:** while the train is on their
  satellite, they get 72% (eMBB) and 52% (mMTC) of their packets at 40% train
  load, against 92.5% while it is not; at 10% train load there is no drop
  (92%). On separate carriers only their own slice's train load matters: with
  the train's eMBB at 140% and mMTC at 10%, satellite eMBB falls to 74% and
  mMTC stays at 92%; with mMTC at 140% and eMBB at 10%, satellite mMTC falls to
  50% and eMBB stays at 92%.
- **Tower background UEs:** 99.6–100% delivery in every run of every setup,
  but with a delay tail when their own slice is overloaded (TN2 eMBB p99
  1.9 ms → 2.30 s).
- **Harsher radio, same slice:** train delivery 83.8 → 55.1% (eMBB) and
  88.1 → 59.6% (mMTC) at baseline.

## Reviewer 1

| # | Comment (short) | Status | Response |
|---|---|---|---|
| Intro | Novelty limited to a Simu5G workaround; no new algorithm | Text | Reframe the paper as a controlled test of whether carrier separation provides isolation, with a shared-carrier control. Do not claim a new algorithm. |
| 1 | Literature review descriptive | Text | Yours to write: position the work against existing NTN mobility and slicing studies. |
| 2 | No justification that carrier preservation shows slice continuity | Answered | It does not, and the paper should say so. Preservation is 100% by construction, because each UE has one carrier. The evidence is the service-level comparison above. Add a short argument in the text. |
| 3 | 20 s is too short | Partly | Now 90 s, about 7,190 handover attempts per scenario, with the train crossing 2 towers and 10 satellites. Long-term behaviour is still not evaluated: state this. |
| 4 | No statistics | Answered | 10 seeded runs per scenario (20 for the timing runs), paired by repetition. 95% t intervals, paired t, Wilcoxon, equivalence tests (±1 point margin, our choice, must be stated), Bonferroni correction for multiple tests. Handover ratios use a cluster bootstrap over runs. |
| 5 | No comparison with conditional handover, dual connectivity | Out of scope | Not simulated. Explain why, and compare with published results in text if possible. |
| 6 | Missing handover KPIs | Partly | Interruption, failure rate and ping-pong are measured (see Handover numbers below). Radio link failure is **not modelled**: state this. |
| 7 | SINR of −666 and −840 dB | Answered | The −822 to −851 dB samples come from a 999 dB out-of-coverage marker, from a serving cell no longer covering the UE. None of about 316,000 per scenario is labelled in coverage on normal radio; under harsher radio 3–10 of about 370,000 are, and the values reach −882 dB. No −666 dB appears. Report in-coverage SINR and outage separately. |
| 8 | Idealised line of sight | Partly | `Harsh_*` draws line of sight from 3GPP probabilities and adds downlink interference, on separate carriers only. Isolation holds; absolute performance falls sharply. |
| 9 | Static mapping ignores dynamic management | Out of scope | The study deliberately tests static mapping. State that admission control, orchestration and QoS-aware management are not covered. |
| 10 | mMTC gains small | Text | The new study reports no gain from the signalling change, so drop or quantify the earlier claim. The beacon change is needed so that UEs can hand over on their own carrier. |

### Handover numbers (comment 6, and Reviewer 2 comment 5)

Every UE takes its own handover decisions, the 20 train UEs included (A3 on
their own carrier). Counts are per run; ratios use a cluster bootstrap over
runs, because the 20 train UEs stand at one point and do not hand over
independently.

Normal radio, baseline → both overloaded, mean per run:

| Type | Attempts over 40 runs | Reception gap (s) | Delivery ±0.5 s around handover (%) |
|---|---|---|---|
| Tower → tower | 800 | 0.07 → 0.26 | 100 → 52 |
| Tower → satellite | 826 | 0.05 → 0.79 (5 of 10 runs) | 26 → 6 |
| Satellite → tower | 826 | 0.04 → 0.13 | 69 → 52 |
| Satellite → satellite | 26,298 | 0.38 → 0.40 | 66 → 62 |

- **Failure rate:** tower → satellite fails in 20.0% over train start times
  spanning one satellite spacing (82 of 410; 95% interval 4.9–39.3%). It is all
  or nothing per start time: at 4 of the 20 start times all 20 train UEs fail
  together, at 1 more 2 of 21 fail, and at the rest none. Every failure is the
  target satellite no longer covering the UE when the handover completes. The
  96% (792 of 826) from the fixed start time is one repeated timing event: do
  not report it as a general rate. The other types have no failures in 27,924
  attempts on normal radio, and 3 in 13,732 in the timing runs.
- **Ping-pong:** 100 of 28,750 attempts (0.35%). Under harsher radio, 778–811
  per scenario.
- **Throughput recovery:** 0.05 → 0.11 s overall, tower → tower 0.01 → 1.11 s.
- **Floor:** the 50 ms handover execution is a setting, not a measurement.

## Reviewer 2

| # | Comment (short) | Status | Response |
|---|---|---|---|
| 1 | Novelty not established | Text | Same as Reviewer 1 intro. |
| 2 | Isolation, QoS, cross-service interference | Partly | Resource isolation is tested (Evidence table). **QoS differentiation is not provided:** both carriers use the same max-C/I scheduler, and a slice gets no protection from its own overload, which also reaches that slice's background UEs on the train's satellite. Cross-carrier interference is absent because the model has no adjacent-channel leakage. |
| 3 | Explain handover signalling | Text | Facts to use: beacons on every carrier every 0.5 s; A3 event, 1 dB hysteresis, no time-to-trigger; target is the strongest candidate; 91 X2 links; preparation takes no simulated time and always admits; 50 ms execution; no RACH or RRC messages simulated. |
| 4 | Short run, few cells, 24 UEs; vary conditions | Answered | 2 towers, 31 satellites, 71 UEs, 90 s. Varied: load (10/40/140%), carrier setup, radio, and train timing. Justify the 500 km/h train and the background rates in text. |
| 5 | Interruption, loss, success rate, recovery | Answered | See Handover numbers. Note that radio link failure is not modelled. |
| 6 | Verify SINR | Answered | Same as Reviewer 1 comment 7. Medians in coverage: towers 67–71 dB, train on towers 35–40 dB, satellites 14–18 dB (feedback SINR; 15–21 dB on received data). High tower values (up to about 94 dB) remain because interference is off in the baseline, so this is really signal-to-noise. |
| 7 | Repeated-run statistics, delay distribution | Answered | Delivery, p5/p50/p95/p99 delay, throughput and Jain fairness per UE group, with intervals. |
| 8 | Propagation model details | Answered | TR 38.811 for satellites (Suburban), TR 38.901 for towers (Urban Macro). 3900 and 2595 MHz, 60 kHz, 51 RBs, TDD. Power 46 and 57 dBm total (28.92 and 39.92 dBm per RB). Antennas 18, 30 and 0 dBi. Noise −115.43 dBm per RB. Hard coverage cut-offs at the 999 dB marker. |
| 9 | Baseline fairness | Answered | The shared-carrier control keeps total spectrum, power per RB, numerology, UEs, routes and traffic the same. One difference remains: mMTC moves from 2595 to 3900 MHz. Each setup is compared with itself, not across setups. |

## Minor comments

| Comment | Status | Response |
|---|---|---|
| Traffic rationale | Partly | Facts: eMBB CBR 1400 B, mMTC Poisson 500 B messages. Train load is set from measured TN2 capacity (105.4 and 88.1 Mbit/s). The background rates (0.741 and 1.593 Mbit/s per UE) are inherited from the earlier layout: say so, and add why these models were chosen. |
| Limitations | Text | Use the list below. |
| Conclusion too strong | Text | Claim only that carrier separation isolates the slices from each other **in this model**, and that it does not protect a slice from its own overload. |

## Limits the paper must state

- **Isolation is partly built into the model:** each carrier has its own
  scheduler and full power, and there is no adjacent-channel leakage. The
  shared-carrier comparison shows the effect is real in the model, not that a
  real network would match it.
- **The shared carrier has no slice protection.** The comparison is against no
  protection at all, not against slicing inside one carrier.
- **Harsher radio is a worst case, and has no shared-carrier control.** All
  cells reuse the same frequencies. Towers are already nearly full at its 40%
  baseline (about 46–50 of 51 blocks), so it is weaker evidence.
- **Satellite "40%" is not light.** It nearly fills them (about 45 of 51
  blocks), which is why the 10% baseline exists (23 and 31 of 51 blocks).
- **Satellite background UEs lose about 7% at the 10% train load** and are out
  of coverage about 9% of the time. The sizes match, but this is not proven
  packet by packet. At 40% they lose 13% (eMBB) and 19% (mMTC), because the
  train on their satellite takes most of their own slice's carrier.
- **The satellite background comparisons are often inconclusive** at the ±1
  point margin (4 of 16 delivery comparisons on normal radio, 3 of 16 on
  harsher radio, all of them satellite groups): say "no harm detected", not
  "proven equal".
- **Simu5G was modified** (`78fc9d0`) to stop a crash on very small grants on
  poor links. A few-byte mismatch between scheduler and RLC is not fully
  explained. Reruns of 4 runs matched exactly.
- **Validator, all 200 runs:**
  - Check 11 (application continuity) fails in 144 runs, warns in 26 and
    passes in 30. On separate carriers, it fails wherever the train's eMBB is
    at 40% or more, because satellite background eMBB UEs get nothing after a
    satellite → satellite handover while the train is on their satellite
    (28 of 40 normal-radio runs, 14 of 20 timing runs, 8 of 10 with eMBB at
    140% and mMTC at 10%; the rest warn). With the train's eMBB at 10% it
    passes, even with mMTC at 140%, while on a shared carrier mMTC at 140%
    makes it fail (9 of 10).
  - Check 4 fails in all 40 harsher-radio runs. The check expects a tower →
    satellite handover where a train UE leaves TN2's coverage; under harsher
    radio, 707 times over the 40 runs a train UE leaves it with no such
    handover following. The cause was not inspected in these runs.
  - Checks 1 and 5 pass in every run.
  - Checks 7 and 13 assume separate carriers, so they were not run on shared-carrier
    scenarios.
- **Do not use** `Scalability_*`, `Isolation_*` or `Integrated_64UE` results.
  They are from older setups or were not run on this layout.
