# Reviewer response table (draft)

Carrier separation is what isolates the slices in this model. When only the
other slice is overloaded, train delivery changes by at most 0.23 points on
separate carriers, and drops by up to 26.93 points on one shared carrier.

"Status" says what is left: **Answered** (simulation evidence is ready),
**Partly** (evidence covers some of the comment), **Text** (needs your writing,
no simulation can answer it), **Out of scope** (explain in the paper why not).

All numbers are means over 10 runs with 95% intervals. Tables and scripts:
`simulations/results/stress_analysis/` and `analysis/stress/`.

## Evidence

Change in train delivery, in percentage points, when only the other slice's
train goes to 140%:

| Setup | Scenario | eMBB, separate carriers | eMBB, shared carrier | mMTC, separate carriers | mMTC, shared carrier |
|---|---|---|---|---|---|
| Normal radio | this slice at 40% | +0.09 ±0.11 | **−9.83 ±0.91** | −0.03 ±0.30 | **−6.68 ±1.07** |
| Normal radio | this slice at 140% | +0.14 ±0.28 | **−26.93 ±1.19** | −0.23 ±0.60 | **−17.24 ±1.34** |
| Light baseline (10%) | this slice at 10% | +0.00 ±0.04 | **−4.07 ±0.76** | −0.02 ±0.10 | **−4.90 ±1.03** |
| Harsher radio | this slice at 40% | −0.46 ±0.98 | not run | −0.47 ±1.33 | not run |
| Harsher radio | this slice at 140% | −0.37 ±0.63 | not run | −0.04 ±0.50 | not run |

Satellite background UEs at the light baseline, same comparison:

| Slice | Separate carriers | Shared carrier |
|---|---|---|
| eMBB | −0.20 ±0.44 | **−2.25 ±1.33** |
| mMTC | −0.03 ±0.18 | **−3.43 ±0.73** |

Other results used below:

- **Delay, train eMBB p95, mMTC overloaded, light baseline:** 5.6 → 5.6 ms on
  separate carriers, 4.8 → 555 ms on a shared carrier.
- **Same slice, normal radio:** overloading a slice costs its own train 47.0
  points (eMBB) and 45.2 points (mMTC).
- **Tower background UEs:** 100% delivery in every setup, but with a delay tail
  when their own slice is overloaded (TN2 eMBB p99 2 ms → 3.43 s).
- **Harsher radio, same slice:** train delivery 96.7 → 68.7% (eMBB) and
  96.8 → 69.8% (mMTC) at baseline.

## Reviewer 1

| # | Comment (short) | Status | Response |
|---|---|---|---|
| Intro | Novelty limited to a Simu5G workaround; no new algorithm | Text | Reframe the paper as a controlled test of whether carrier separation provides isolation, with a shared-carrier control. Do not claim a new algorithm. |
| 1 | Literature review descriptive | Text | Yours to write: position the work against existing NTN mobility and slicing studies. |
| 2 | No justification that carrier preservation shows slice continuity | Answered | It does not, and the paper should say so. Preservation is 100% by construction, because each UE has one carrier. The evidence is the service-level comparison above. Add a short argument in the text. |
| 3 | 20 s is too short | Partly | Now 60 s, about 4,630 handover attempts per scenario, with the train crossing 2 towers and 5 satellites. Long-term behaviour is still not evaluated: state this. |
| 4 | No statistics | Answered | 10 seeded runs per scenario, paired by repetition. 95% t intervals, paired t, Wilcoxon, equivalence tests (±1 point margin, our choice, must be stated), Bonferroni correction for multiple tests. Handover ratios use a cluster bootstrap over runs. |
| 5 | No comparison with conditional handover, dual connectivity | Out of scope | Not simulated. Explain why, and compare with published results in text if possible. |
| 6 | Missing handover KPIs | Partly | Interruption, failure rate and ping-pong are measured (see Handover numbers below). Radio link failure is **not modelled**: state this. |
| 7 | SINR of −666 and −840 dB | Answered | The −822 to −851 dB samples come from a 999 dB out-of-coverage marker, from a serving cell no longer covering the UE. Only 10 of about 200,000 per scenario are labelled in coverage. No −666 dB appears. Report in-coverage SINR and outage separately. |
| 8 | Idealised line of sight | Partly | `Harsh_*` draws line of sight from 3GPP probabilities and adds downlink interference, on separate carriers only. Isolation holds; absolute performance falls sharply. |
| 9 | Static mapping ignores dynamic management | Out of scope | The study deliberately tests static mapping. State that admission control, orchestration and QoS-aware management are not covered. |
| 10 | mMTC gains small | Text | The new study reports no gain from the signalling change, so drop or quantify the earlier claim. The beacon change is needed so that UEs can hand over on their own carrier. |

### Handover numbers (comment 6, and Reviewer 2 comment 5)

Normal radio, baseline → both overloaded, mean per run:

| Type | Attempts over 40 runs | Reception gap (s) | Delivery ±0.5 s around handover (%) |
|---|---|---|---|
| Tower → tower | 800 | 0.06 → 0.24 | 100 → 54 |
| Tower → satellite | 823 | 0.16 → 0.33 | 46 → 12 |
| Satellite → tower | 823 | 0.03 → 0.08 | 85 → 54 |
| Satellite → satellite | 16,081 | 0.34 → 0.57 | 76 → 66 |

- **Failure rate:** tower → satellite is 16.7% over train start times spanning
  one satellite spacing (34 of 204), ranging 0–60% by start time. The 73% from
  the fixed start time is one repeated timing event: do not report it as a
  general rate. The other types have 1 failure in about 17,700 attempts.
- **Ping-pong:** 33 of 18,527 attempts (0.18%). Under harsher radio, over 340
  per scenario.
- **Throughput recovery:** 0.03 → 0.13 s overall, tower → tower 0 → 1.50 s.
- **Floor:** the 50 ms handover execution is a setting, not a measurement.

## Reviewer 2

| # | Comment (short) | Status | Response |
|---|---|---|---|
| 1 | Novelty not established | Text | Same as Reviewer 1 intro. |
| 2 | Isolation, QoS, cross-service interference | Partly | Resource isolation is tested (Evidence table). **QoS differentiation is not provided:** both carriers use the same max-C/I scheduler, and a slice gets no protection from its own overload. Cross-carrier interference is absent because the model has no adjacent-channel leakage. |
| 3 | Explain handover signalling | Text | Facts to use: beacons on every carrier every 0.5 s; A3 event, 1 dB hysteresis, no time-to-trigger; target is the strongest candidate; 58 X2 links; preparation takes no simulated time and always admits; 50 ms execution; no RACH or RRC messages simulated. |
| 4 | Short run, few cells, 24 UEs; vary conditions | Answered | 2 towers, 20 satellites, 71 UEs, 60 s. Varied: load (10/40/140%), carrier setup, radio, and train timing. Justify the 500 km/h train and the background rates in text. |
| 5 | Interruption, loss, success rate, recovery | Answered | See Handover numbers. Note that radio link failure is not modelled. |
| 6 | Verify SINR | Answered | Same as Reviewer 1 comment 7. Medians in coverage: towers 67–70 dB, train on towers 36 dB, satellites 14–18 dB. High tower values (up to about 96–100 dB) remain because interference is off in the baseline, so this is really signal-to-noise. |
| 7 | Repeated-run statistics, delay distribution | Answered | Delivery, p5/p50/p95/p99 delay, throughput and Jain fairness per UE group, with intervals. |
| 8 | Propagation model details | Answered | TR 38.811 for satellites (Suburban), TR 38.901 for towers (Urban Macro). 3900 and 2595 MHz, 60 kHz, 51 RBs, TDD. Power 46 and 57 dBm total (28.92 and 39.92 dBm per RB). Antennas 18, 30 and 0 dBi. Noise −115.43 dBm per RB. Hard coverage cut-offs at the 999 dB marker. |
| 9 | Baseline fairness | Answered | The shared-carrier control keeps total spectrum, power per RB, numerology, UEs, routes and traffic the same. One difference remains: mMTC moves from 2595 to 3900 MHz. Each setup is compared with itself, not across setups. |

## Minor comments

| Comment | Status | Response |
|---|---|---|
| Traffic rationale | Partly | Facts: eMBB CBR 1400 B, mMTC Poisson 500 B messages. Train load is set from measured TN2 capacity (100.5 and 82.7 Mbit/s). The background rates (0.741 and 1.593 Mbit/s per UE) are inherited from the earlier layout: say so, and add why these models were chosen. |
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
  baseline (about 50 of 51 blocks), so it is weaker evidence.
- **Satellite "40%" is not light.** It nearly fills them (about 45 of 51
  blocks), which is why the 10% baseline exists (13 and 26 of 51 blocks).
- **Satellite UEs lose about 7% at any load** and are out of coverage about 9%
  of the time. The sizes match, but this is not proven packet by packet.
- **5 of the 16 harsher-radio delivery comparisons are inconclusive** at the ±1
  point margin: say "no harm detected", not "proven equal".
- **Simu5G was modified** (`78fc9d0`) to stop a crash on very small grants on
  poor links. A few-byte mismatch between scheduler and RLC is not fully
  explained. Reruns of 4 runs matched exactly.
- **Validator, all 190 runs:**
  - Check 11 (application continuity) fails wherever eMBB is starved. That is 10/10
    runs at eMBB overload, and also 10/10 with mMTC overloaded on a shared carrier,
    while separate carriers pass 10/10 there.
  - Check 4 fails in all 40 harsher-radio runs and check 5 in 14 of them. In the
    run inspected, interference moves handovers away from the coverage edge, which
    those checks expect.
  - Check 1 fails in 6 runs, because a handover finishes 1–2 m past the 2.5 km edge.
  - Checks 7 and 13 assume separate carriers, so they were not run on shared-carrier
    scenarios.
- **Do not use** `Scalability_*`, `Isolation_*` or `Integrated_64UE` results.
  They are from older setups or were not run on this layout.
