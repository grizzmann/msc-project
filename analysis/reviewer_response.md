# Reviewer response draft

Based on 80 new runs (27–28 November): 8 scenarios, 10 runs of 90 s each. It
replaces the 16 November draft, whose numbers came from an older model.

## Main findings

1. **Separate carriers isolate the two slices in this model.** When only the
   other slice becomes heavy, the mean delivery over 10 runs changes by 0.35
   percentage points or less in every device group (single runs: up to 0.81).
2. **A shared carrier does not.** The same change lowers delivery by up to 42
   points and lengthens delays.
3. **Separation has a cost.** With one slice heavy, the shared carrier delivers
   430–460 Mbit/s of that slice, against 242–244 Mbit/s on separate carriers.
   With both slices heavy, the totals are equal (about 485 Mbit/s).
4. **Separation does not protect a slice from its own overload.**
5. **Service continuity for the moving train is not shown.** Even at light load,
   on separate carriers, it loses 32% (eMBB) and 44% (mMTC) of its packets.

So the paper can claim **isolation between slices**. It should no longer claim
**slice continuity** on the grounds that a device keeps its carrier: that is
fixed by the configuration.

## Terms

| Term | Meaning |
|---|---|
| Separate carriers | eMBB on 3900 MHz, mMTC on 2595 MHz, 51 resource blocks each |
| Shared carrier | Both slices on one 3900 MHz carrier of 102 resource blocks |
| Light / heavy | The slice's offered traffic; heavy is more than a tower can carry |
| Tower devices | Standing devices near tower 1 (TN1) or tower 2 (TN2): 3 eMBB and 14 mMTC at each |
| Satellite-area devices | 3 eMBB and 14 mMTC standing devices in the satellite-served area (almost always on a satellite) |
| Train | 15 eMBB and 15 mMTC devices moving together at about 508 km/h |
| Delivery | Share of the packets sent between 5 s and 89 s that arrived |

Intervals (±) are 95% intervals over the 10 runs.

## 1. What changes against the submitted manuscript

| Item | Submitted | New runs |
|---|---|---|
| Towers | 1 | 2, plus 4 neighbour sites that only interfere |
| Satellites | 9 | 31 |
| Devices | 24 | 81 |
| Run length and repetitions | 20 s, one run | 90 s, 10 runs per scenario |
| Carriers | 4.0 and 2.0 GHz, FDD, 30 and 15 kHz, 51 and 25 blocks | 3900 and 2595 MHz, TDD, 60 kHz, 51 and 51 blocks |
| Satellite transmit power | 57 dBm | 51.65 dBm (3GPP TR 38.821 reference) |
| Line of sight | Always | Drawn from the 3GPP probabilities |
| Cell coverage | Hard limits (5 km tower, 50 km satellite beam) | No hard limit; the satellite antenna pattern weakens the signal gradually |
| eMBB traffic | 1400 bytes every 1 ms (11.2 Mbit/s per device) | Constant rate, 1400-byte packets, rates in the table below |
| mMTC traffic | Bursts (UdpBasicBurst) | Random (Poisson) 500-byte messages |
| Comparison | Baseline 1, Baseline 2, Proposed | Separate carriers against a shared carrier |

Traffic offered, in Mbit/s:

| | eMBB light | eMBB heavy | mMTC light | mMTC heavy |
|---|---|---|---|---|
| Train (all 15 devices) | 2.4 | 147.6 | 2.0 | 123.3 |
| Each standing group | 2.2 | 300 | 8.0 | 300 |
| All devices | 9.1 | 1,048 | 26.0 | 1,023 |

For comparison, with one slice heavy a standing tower group received on average
112–117 Mbit/s of its 300 Mbit/s on a separate carrier and 204–218 Mbit/s on the
shared carrier. Neighbour sites stay light in every
scenario. All traffic measured is downlink.

**Sections to replace:** the abstract, the contributions (Section 1), Sections
3.3–3.9, Table 1, all of Section 4 (Tables 2–6, Figures 4–15) and the
conclusion.

## 2. Results

### 2.1 Delivery (%)

Separate carriers:

| Group | Both light | mMTC heavy | eMBB heavy | Both heavy |
|---|---|---|---|---|
| eMBB train | 67.8 ±1.8 | 68.0 ±1.7 | 1.6 ±0.3 | 1.6 ±0.3 |
| eMBB TN1 | 100 | 100 | 38.9 ±1.2 | 38.9 ±1.2 |
| eMBB TN2 | 100 | 100 | 37.4 ±2.1 | 37.4 ±2.2 |
| eMBB satellite area | 96.8 ±0.3 | 96.8 ±0.4 | 3.4 ±0.4 | 3.5 ±0.4 |
| mMTC train | 56.2 ±2.2 | 1.1 ±0.2 | 55.8 ±2.2 | 1.1 ±0.2 |
| mMTC TN1 | 100 | 37.7 ±0.4 | 100 | 37.7 ±0.4 |
| mMTC TN2 | 100 | 37.3 ±0.2 | 100 | 37.3 ±0.2 |
| mMTC satellite area | 86.9 ±2.1 | 5.7 ±0.5 | 86.8 ±2.0 | 5.7 ±0.5 |

Shared carrier:

| Group | Both light | mMTC heavy | eMBB heavy | Both heavy |
|---|---|---|---|---|
| eMBB train | 48.9 ±2.2 | 20.8 ±2.0 | 2.1 ±0.7 | 0.7 ±0.2 |
| eMBB TN1 | 100 | 77.0 ±16.8 | 70.8 ±2.5 | 29.1 ±10.7 |
| eMBB TN2 | 100 | 82.7 ±15.6 | 67.9 ±5.3 | 29.6 ±13.0 |
| eMBB satellite area | 88.7 ±2.4 | 50.5 ±4.9 | 3.6 ±0.5 | 1.4 ±0.4 |
| mMTC train | 56.5 ±2.5 | 1.9 ±0.3 | 29.8 ±2.1 | 1.0 ±0.3 |
| mMTC TN1 | 100 | 72.7 ±1.1 | 96.9 ±3.9 | 47.1 ±9.9 |
| mMTC TN2 | 100 | 70.8 ±1.3 | 98.4 ±2.2 | 45.6 ±10.8 |
| mMTC satellite area | 94.7 ±1.1 | 9.0 ±0.8 | 81.3 ±2.4 | 8.3 ±0.7 |

### 2.2 Isolation: effect of the other slice becoming heavy

Change in delivery, in percentage points, when only the **other** slice goes
from light to heavy:

| Group | Own slice light: separate | Own slice light: shared | Own slice heavy: separate | Own slice heavy: shared |
|---|---|---|---|---|
| eMBB train | +0.15 ±0.19 | −28.1 ±2.3 | −0.02 ±0.03 | −1.4 ±0.5 |
| eMBB TN1 | 0.00 | −23.0 ±16.8 | +0.02 ±0.06 | −41.7 ±10.3 |
| eMBB TN2 | 0.00 | −17.3 ±15.6 | −0.03 ±0.15 | −38.3 ±9.9 |
| eMBB satellite area | −0.06 ±0.15 | −38.2 ±4.3 | +0.04 ±0.05 | −2.1 ±0.5 |
| mMTC train | −0.35 ±0.31 ‡ | −26.6 ±2.1 | 0.00 ±0.01 | −0.9 ±0.2 |
| mMTC TN1 | 0.00 | −3.1 ±3.9 † | +0.01 ±0.03 | −25.6 ±9.1 |
| mMTC TN2 | 0.00 | −1.6 ±2.2 † | 0.00 ±0.02 | −25.2 ±11.1 |
| mMTC satellite area | −0.06 ±0.18 | −13.4 ±2.8 | 0.00 ±0.02 | −0.7 ±0.2 ‡ |

- **Method:** for each change, the mean paired difference over the 10 runs with
  its 95% interval. A change is statistically significant (paired t-test,
  5% level) when the interval does not contain zero. The p-values are **not
  adjusted** for the number of comparisons. Separately, a slice counts as
  isolated only if the **whole** interval lies within ±1 point.
- **Separate carriers:** all 16 intervals lie within ±1 point.
- **The ±1 margin** was our choice. It was set before these 80 runs, but after
  preliminary runs of earlier versions of the model had been looked at.
  Smallest margin that gives the same conclusion: 0.67 points over the whole
  run, 0.68 near handovers. Single runs differ by up to 0.81 points over the
  whole run and 1.15 near handovers (2 of 80 values outside ±1).
- **‡** Statistically significant, but the whole interval lies within ±1 point.
  On separate carriers this is one change (p = 0.03); one such result among 16
  can also arise by chance.
- **Shared carrier:** 14 of the 16 changes are statistically significant drops.
  In 12 the mean loss exceeds 1 point; two of these (eMBB at TN1 and TN2, own
  slice light, p = 0.013 and 0.034) are weaker evidence. The other two are under
  1 point, where delivery was already below 10%; only one of them (‡) lies
  wholly within ±1 point.
- **†** Inconclusive: the interval contains zero and extends beyond ±1 point
  (mMTC at TN1 and TN2, own slice light).
- **Tower devices on the shared carrier, own slice light,** vary strongly
  between runs, because the scheduler serves the best signal first and can leave
  single devices with almost nothing:
  - mMTC heavy: at least one of the 3 eMBB devices got under 5% in 5 of 10 runs
    at TN1 and 2 of 10 at TN2; all 3 got at least 99% in 4 runs at each tower.
  - eMBB heavy: at least one of the 14 mMTC devices got under 5% in 3 runs at
    TN1 and 1 run at TN2.
- Where the own slice is already heavy, the small changes for the train and the
  satellite area reflect that little was left to lose.
- Handovers are identical across the four loads of one setup, so these
  comparisons hold mobility fixed.

### 2.3 Delay

Median / 95th percentile in milliseconds, own slice light, other slice light →
heavy:

| Group | Separate | Shared |
|---|---|---|
| eMBB train | 19 / 80 → 19 / 81 | 16 / 273 → 527 / 4,280 |
| eMBB TN1 | 1.2 / 1.9 → 1.2 / 1.9 | 1.1 / 1.8 → 2.3 / varies § |
| eMBB TN2 | 1.2 / 2.0 → 1.2 / 2.0 | 1.1 / 2.0 → 2.5 / varies § |
| eMBB satellite area | 9.7 / 47 → 9.7 / 47 | 14 / 674 → 257 / 2,607 |
| mMTC train | 12 / 271 → 12 / 271 | 9.9 / 199 → 197 / 3,887 |
| mMTC TN1 | 1.1 / 1.2 → 1.1 / 1.2 | 1.1 / 1.2 → 1.2 / varies § |
| mMTC TN2 | 1.1 / 1.3 → 1.1 / 1.3 | 1.1 / 1.3 → 1.4 / varies § |
| mMTC satellite area | 14 / 846 → 14 / 836 | 8.8 / 390 → 19 / 1,298 |

- **§** The 95th percentile differs by run. For example, for eMBB at TN1 it is
  under 20 ms in 7 runs and 8–50 s in the other 3. Do not quote a mean.
- Delay is measured on **delivered packets only**. Always show it with delivery.
- The 5th, 50th, 95th and 99th percentiles and a fairness index (Jain) are
  available for every group.

### 2.4 Cost of separation: traffic delivered (Mbit/s)

| Load | Separate: eMBB | mMTC | Total | Shared: eMBB | mMTC | Total |
|---|---|---|---|---|---|---|
| Both light | 8.2 | 24.1 | 32.3 | 7.6 | 24.7 | 32.3 |
| mMTC heavy | 8.2 | 243.5 | 251.7 ±2.3 | 5.2 | 460.1 | 465.2 ±6.0 |
| eMBB heavy | 241.6 | 24.1 | 265.7 ±6.8 | 430.1 | 22.7 | 452.8 ±16.9 |
| Both heavy | 241.7 | 243.5 | 485.2 ±8.7 | 181.4 ±41.3 | 304.3 ±35.7 | 485.8 ±7.6 |

With both slices heavy, the shared carrier splits the traffic unequally and
differently from run to run.

At light load the two setups differ in both directions: eMBB does worse on the
shared carrier (train 48.9 against 67.8%, satellite area 88.7 against 96.8%),
and satellite-area mMTC does better (94.7 against 86.9%). Compare each setup
with itself (see Reviewer 2, comment 9).

### 2.5 Handovers

Both light, per run:

| Measure | Separate: train | Separate: satellite area | Shared: train | Shared: satellite area |
|---|---|---|---|---|
| Handovers | 2,225 | 340 | 2,212 | 339 |
| Per device in 90 s | 74 | 20 | 74 | 20 |
| Ping-pong (back within 1 s) | 39.7% | 0% | 39.5% | 0% |
| Interruption, median / 95th (ms) | 35 / 329 | 23 / 196 | 37 / 375 | 42 / 139 |
| Gap in received packets, median / 95th (ms) | 332 / 1,071 | 58 / 346 | 463 / 1,702 | 59 / 289 |
| Delivery from 0.5 s before a handover starts to 0.5 s after it completes (each packet once) | 47% | 74% | 40% | 85% |
| Delivery of the same group, whole run | 62% | 88% | 57% | 94% |
| Throughput back to 90% before the next handover | 23% | 97% | 18% | 98% |
| … not back | 9% | 2% | 9% | 1% |
| … cannot be measured (too few packets) | 68% | 1% | 73% | 1% |

- Tower devices never hand over.
- On the train about 95% of the one-second windows around handovers overlap
  another one, so these figures describe the time around handovers, not single
  events.
- **Recovery by traffic type** (train, all handovers): not measurable for eMBB
  79% (separate) and 89% (shared), for mMTC 57% (both); back before the next
  handover for eMBB 17% and 7%, for mMTC 29% (both). Satellite area: back in at
  least 96% for both types.
- An interruption is measured only if the old cell had been sending to the
  device at least every 10 ms (median) in the second before (over 98% of
  handovers at light load). It is a gap between received frames, not the
  duration of the handover procedure (fixed at 50 ms execution).
- **Interruption** is the time from the last downlink frame of the old cell to
  the first of the new one. It can be shorter than the 50 ms handover execution
  because the old cell keeps sending during it: with both slices light, the
  device received at least one frame during the execution in 68% of handovers.
  No random access or connection signalling is simulated either.
- **Recovery** is the time until a 100 ms window reaches 90% of the earlier
  rate. Where it recovers, the median is 0 ms; the 95th percentile is 0.77 s
  for the satellite area and 0.49 s for the train (separate carriers).
- **Success rate:** all 25,651 handovers in each separate-carrier scenario (10
  runs) and all 25,512 in each shared-carrier scenario completed, and no device
  lost its connection. This is **by
  construction** (no coverage limit, no refusal, no signalling that can fail).
  Do not present it as a result.
- **Types, each separate-carrier scenario (10 runs):** tower → tower 146 (21% ping-pong),
  tower → satellite 4,408 (47%), satellite → tower 4,392 (31%), satellite →
  satellite 16,705 (32%). The tower → tower sample is too small to interpret.
- **Under heavy load** delivery near a handover falls to 1–16%. Interruption
  figures there are only indicative: for roughly a quarter to a half of the
  train handovers of an overloaded slice no interruption can be measured.
- **Why so many handovers on the train:** a device switches as soon as another
  cell is 1 dB stronger, with no time-to-trigger and no smoothing. Also, each
  50 m square of ground draws its own blocking and shadowing, and the train
  enters a new square about every 0.35 s. The second point is a likely cause;
  we did not test it.

### 2.6 Packet loss at light load

Separate carriers lose 7.9% of all offered data (29 MB per run). Data queued in
a cell and deleted when the device leaves it amounts to 15 MB per run, about
half as much. This comparison is approximate (the two are counted at different
protocol layers). Under heavy load, for an overloaded slice, about half of the
loss is recorded as data refused at a full queue and 15–19% as other discards,
almost all of it this deletion. Another 28–37% is in no recorded statistic.

### 2.7 Signal quality (SINR)

Both light, median (5th to 95th percentile) in dB, as measured by the devices
for their channel-quality reports:

| Group | Separate eMBB | Separate mMTC | Shared eMBB | Shared mMTC |
|---|---|---|---|---|
| Standing, on a tower | 47.5 (26 to 75) | 44.6 (25 to 69) | 43.4 (23 to 71) | 44.6 (26 to 69) |
| Train, on a tower | 14.9 (−5 to 47) | 11.9 (−11 to 45) | 11.6 (−9 to 44) | 11.7 (−9 to 44) |
| Standing, on a satellite | 5.8 (−3 to 12) | 2.3 (−4 to 14) | 2.4 (−4 to 11) | 2.5 (−4 to 11) |
| Train, on a satellite | 3.9 (−7 to 12) | −0.8 (−12 to 10) | −0.5 (−11 to 9) | −0.5 (−11 to 9) |

Interference between the slices, median when only the other slice becomes heavy:

| Group | Separate | Shared |
|---|---|---|
| eMBB standing, on a tower | 47.5 → 47.5 | 43.4 → 39.9 |
| eMBB standing, on a satellite | 5.8 → 5.8 | 2.4 → −0.5 |
| mMTC standing, on a tower | 44.6 → 44.6 | 44.6 → 41.4 |
| mMTC standing, on a satellite | 2.3 → 2.3 | 2.5 → 0.4 |

- SINR is grouped here by the type of cell serving the device at that moment.
- One sample is the arithmetic mean, in dB, of the SINR of all blocks of the
  device's carrier. No sample is excluded (about 12 million per scenario, all
  from connected devices).
- **Check against the link calculation** (both slices light, both setups): the
  highest value of each of the 34 standing tower devices in each run, taken as
  its value without interference, minus the calculated signal (340 device-runs
  per setup, 35–172 m). Distance loss, line of sight and shadowing are
  recomputed exactly as the simulator derives them, so only fast fading should
  remain. Its random draws are not stored, so the remainder is compared with the
  fading expected from the model:

  | | Separate | Shared |
  |---|---|---|
  | Remainder: mean / spread (dB) | −2.37 / 0.71 | −2.33 / 0.54 |
  | Expected fading: mean / spread (dB) | −2.33 / 0.77 | −2.33 / 0.54 |
  | Inside the expected 95% range | 328 of 340 | 320 of 340 |

  The mean is below zero because the signal is averaged in dB over blocks with
  different fading. Line of sight: 123 of 340 in each setup, 130 expected. One
  device-run (separate carriers) shows almost no fading loss. This is a rare but
  possible draw of the fading (about 1 in 2,300 per device-run), and fading is
  switched on for that device. The check shows that the reported values follow
  from the stated models. It does not validate the models against measurements,
  and covers neither satellite links nor moving devices.
- High values come from short distances, 28.9 dBm per block, an 18 dBi tower
  antenna in all directions (no sectors or downtilt) and no hardware
  imperfections.
- Range over all eight scenarios: feedback samples −46 to 88 dB, received-data
  samples −15 to 92 dB.
- 58–68% of the samples of standing devices on a tower are above 40 dB when both
  slices are light. The
  model has no hardware imperfections, which limit real receivers. In the model
  the error rate is already zero above about 40 dB, so these values do not
  change any throughput.
- The received-data record only includes frames above the decoding limit (about
  −15 dB). Report the feedback SINR above.

## 3. Reviewer 1

Status: **Answered** (evidence ready), **Partly**, **Text** (needs your
writing), **Out of scope** (explain, do not simulate).

| # | Comment (short) | Status | Draft reply |
|---|---|---|---|
| Intro | Novelty limited to a Simu5G workaround | Text | We have refocused the paper. Its contribution is a controlled measurement of how well giving each slice its own carrier isolates the slices during terrestrial–satellite mobility, against a shared carrier of the same bandwidth, and what that isolation costs. We claim no new slicing or handover mechanism. Sending handover beacons on every carrier is described as a method detail. |
| 1 | Literature review descriptive | Text | Position the work against mobility studies (for example refs. 7 and 8, which improve handover robustness) and slicing studies: we keep standard handover and ask what carrier separation does to isolation. |
| 2 | No justification that keeping the carrier shows slice continuity | Answered | We agree. Keeping the carrier is fixed by the configuration and is not evidence. We removed that argument. The paper now defines isolation and its test, and separates resource continuity (by configuration), performance isolation (measured) and service continuity (measured, not guaranteed) (Section 3.8). With the other slice overloaded, the mean change is within ±1 point on separate carriers and up to 42 points on a shared carrier (2.2). |
| 3 | 20 s too short | Partly | Runs are now 90 s, repeated 10 times. A run covers the train's whole movement; 30–31 satellites serve devices in each run, with about 25,600 handovers per scenario. The serving satellite is always at least 80° above the horizon, so complete passes and low angles are not evaluated; we state this and list it as future work (Section 5). |
| 4 | No statistics | Answered | 10 runs per scenario, paired by random seed. We report 95% intervals, paired t-tests with unadjusted p-values and, as a separate criterion for practical equivalence, whether the whole interval lies within ±1 point. The paper states when the ±1 margin was chosen and the smallest margin that gives the same conclusion (0.67 points over the whole run; 0.68 near handovers). |
| 5 | No comparison with conditional handover, dual or multi-connectivity | Out of scope | These change how a handover is performed or add a second link. Our question is how the two carrier setups differ, so both use the same single-link handover rule. We state this, cite published results (ref. 8) and list the comparison as future work (Section 5). |
| 6 | Missing handover indicators | Partly | Added interruption (with its measurement rule), ping-pong rate, delivery around handovers and throughput recovery by traffic type (2.5). The success rate is 100% by construction, and radio link failure is not modelled. About 40% of train handovers are ping-pong; the effects of the 1 dB rule without time-to-trigger and of the step-wise shadowing were not separated. Both are stated, with hysteresis, time-to-trigger, filtering and smooth shadowing as future work (Section 5). |
| 7 | Unrealistic SINR values | Answered | We agree these were not physical, and we withdraw them. Values of that size cannot come from a radio link and point to a placeholder loss of about 1000 dB that the simulator's channel models use for a link treated as out of range; we have not confirmed this on the submitted traces. The model has no coverage limits now and all results are new. Feedback samples lie between −46 and 88 dB, no sample is excluded, and for standing tower devices the highest values agree with the link calculation once the expected fading is allowed for (2.7). |
| 8 | Line of sight assumed | Answered | Line of sight is now drawn from the 3GPP probabilities (TR 38.901 for towers, TR 38.811 for satellites). In this layout the serving satellite is always at least 80° above the horizon, where the probability is 96.8% or 99.2%. Low satellite angles are not evaluated for serving links (Section 5). |
| 9 | Static mapping ignores dynamic management | Out of scope | We study a static mapping deliberately. Admission control, orchestration, dynamic allocation and QoS-aware scheduling are not covered and are listed as future work (Section 5). The shared carrier has no slice protection of any kind. |
| 10 | mMTC gains small | Text | We withdrew the claim of mMTC gains and the comparison with unmodified Simu5G. On signalling: with beacons on every carrier the network sends 132 beacons per second with separate carriers against 66 with one carrier. The model gives beacons no air time, so we do not quantify the radio cost and state this (Section 5). |

### Why separate carriers should isolate

In this model one slice could affect the other in four ways. Separate carriers
leave each of them closed:

1. **Radio resources:** each carrier has its own blocks, scheduler and transmit
   power, and each device connection its own queue.
2. **Interference:** by assumption there is no leakage between carriers. In line with this,
   the median SINR of eMBB standing devices on a tower stays at 47.5 dB when
   mMTC becomes heavy (it falls from 43.4 to 39.9 dB on the shared carrier).
3. **Wired network:** links carry 10 Gbit/s, against at most about 2.1 Gbit/s
   offered in total.
4. **Handover decisions:** beacons carry no interference, so the handovers are
   the same at all four loads (25,651 each).

The measured changes within ±1 point agree with this argument. On the shared
carrier the first two are open.

## 4. Reviewer 2

| # | Comment (short) | Status | Draft reply |
|---|---|---|---|
| 1 | Novelty not established | Text | As in Reviewer 1, introduction. The paper states how this differs from scheduler-based slicing (one carrier, shared blocks), carrier aggregation for throughput and mobility work, and that some isolation is expected by design: the study measures its size under terrestrial–satellite mobility and its capacity cost. |
| 2 | Isolation, QoS, interference | Partly | Isolation and its test are now defined (Section 3.8) and measured, with the interference between slices (2.2, 2.3, 2.7). Isolation has a cost (2.4), and a slice has no protection from its own overload. No QoS target is defined and QoS differentiation is future work: both setups use the same best-signal-first scheduler. Perfect separation between carriers (no adjacent-channel leakage) is an assumption, now stated. |
| 3 | Explain handover | Answered | See "Handover procedure" below. The paper has a signalling diagram, states that the four handover types (tower/satellite in each direction) use one rule and sequence, and lists the changes made to Simu5G (Section 3.1). |
| 4 | Experiments too narrow | Partly | Now 2 towers, 31 satellites, 4 neighbour sites, 81 devices, 90 s. Varied: each slice's load (4 combinations), the carrier setup (2) and 10 repetitions with new device positions and blocking and the satellites shifted 2.4 km. The standing groups sit where the train is served from; the train's cell also serves at least 9 of the 17 devices of one group about 63% of the time. Of the four neighbour sites, one reaches no device and another only the train. Towers, orbit, device numbers and speed are not varied (Section 5). |
| 5 | Handover performance indicators | Partly | See 2.5 and 2.6, including recovery by traffic type and the overlap of handover windows. Recovery cannot be measured in most train handovers (too few packets), success is 100% by construction and radio link failure is not modelled (Section 5). The results do not support service continuity for the train, and we removed that claim. |
| 6 | Verify SINR | Answered | As Reviewer 1, comment 7. Method: at each channel-quality report the device takes the arithmetic mean, in dB, of the SINR of all blocks of its carrier, including interference from all cells and the neighbour sites. No sample is excluded. The paper adds the hand-calculation check. |
| 7 | Statistics, delay distribution, trade-offs | Answered | See 2.1–2.4: repeated runs, intervals, delivery, delay percentiles, throughput and the trade-off. |
| 8 | Propagation model | Answered | See "Radio model" below. The paper now gives units for equations (3) and (4), the reason for the 50 m squares (the TR 38.901 correlation distance), the share of tower links beyond 5 km (0.07% of tower-served time) and the simplified satellite fading. |
| 9 | Baseline fairness | Answered | The two old baselines are removed. The shared carrier has the same number of blocks, total power, power per block, subcarrier spacing, devices, routes, neighbour sites and traffic. One difference remains: mMTC moves from 2595 to 3900 MHz (up to 3.5 dB more path loss, and different fast fading). Each setup is therefore compared with itself, and a same-band control is future work (Section 5). |

### Handover procedure

1. Every cell sends a beacon on each carrier every 0.5 s. A device listens only
   on its own carrier.
2. 10 ms after a beacon round (so that satellite beacons have arrived), the
   device compares beacon signal-to-noise ratios (interference is not included).
3. If another cell is more than 1 dB stronger than the serving cell, the device
   hands over to it. There is no time-to-trigger and no smoothing. If the
   serving cell falls below −14 dB, the device moves at once to the best cell
   above that level, or disconnects until one qualifies.
4. The same rule applies to tower and satellite cells.
5. Preparation takes no simulated time and is never refused. The old cell
   forwards newly arriving downlink packets to the new cell, which holds them.
6. Execution takes 50 ms. The old cell keeps sending already queued data during
   this time and then deletes what is left.
7. The number of retransmission processes changes with the cell type (16 for
   towers, 32 for satellites).

Every device takes its own decisions, including the 30 on the train.

### Radio model

- **Towers:** 3GPP TR 38.901 Urban Macro, line of sight drawn by distance;
  formulas extended beyond their 5 km range.
- **Satellites:** 3GPP TR 38.811 Urban, line of sight drawn by elevation angle;
  free-space loss, shadowing, and 25.5–27.7 dB clutter loss without line of
  sight.
  Gas and scintillation losses are set to zero (negligible at these frequencies
  away from the magnetic equator), and there is no building-entry loss (all
  devices are outdoors). Update equation (1) and its text accordingly.
- **Satellite antenna:** TR 38.811 section 6.4.1 pattern, beamwidth 4.41°
  (3 dB weaker at 23 km from the point below the satellite, 21.7 dB at 50 km).
- **Blocking and shadowing:** one fixed random value per cell for each 50 m
  square of ground, without smoothing between squares.
- **Fast fading:** Jakes model, 6 paths, 363 ns delay spread, driven by the
  device's own speed. The satellites' frequency shift is assumed to be corrected.
- **Power:** towers 28.92 dBm per block (46 dBm per 51 blocks); satellites
  34.57 dBm per block (51.65 dBm); devices 23 dBm.
- **Antennas and noise:** 18 dBi towers, 30 dBi satellites, 0 dBi devices; 2 dB
  cable loss; noise −115.43 dBm per block; noise figures 7 dB (device) and 5 dB
  (cell).
- **Interference:** downlink, from all cells on the carrier and 4 neighbour
  sites (with a simpler TR 36.814 path loss, never line of sight, ignored beyond
  5 km).
- **Layout:** towers at 46.6 and 50.6 km; 31 satellites at 600 km altitude on a
  track at 75 km, 24 km apart (the
  leading two 15 km). The train waits 5 s at 47.0 km, drives 8 km
  towards the satellites and 4 km back.

## 5. Minor comments

| Comment | Status | Draft reply |
|---|---|---|
| Traffic rationale | Partly | eMBB: constant-rate stream (broadband). mMTC: small messages at random times. Light train load is one tenth of what one satellite delivered to the stopped train. Light standing-group load: eMBB 0.74 Mbit/s per device (kept from the earlier layout), mMTC 0.57 (40% of that satellite mMTC rate per group). The paper now calls the heavy load a synthetic saturation stress test and says that the mMTC traffic does not represent the intermittent, low-rate traffic of individual IoT devices (future work). No literature source for the rates is cited. |
| Limitations | Text | Use section 6. |
| Conclusion too strong | Answered | Revised: "In this simulation, separate carriers kept the overload of one slice from affecting the other (mean change at most 0.35 points), at the price of unused capacity: with one slice overloaded, a shared carrier delivered 430–460 Mbit/s of it against 242–244 Mbit/s. Separation did not protect a slice from its own overload, and did not ensure continuous service for fast-moving devices." |

## 6. Limitations the paper must state

**Isolation and comparison**
- Isolation is partly built into the model: each carrier has its own scheduler
  and power, with no leakage between carriers.
- The shared carrier has no slice protection. The comparison is not against
  slicing inside one carrier.
- The shared carrier also moves mMTC to a higher frequency.

**Load and service**
- "Light" is not light for the satellites. On separate carriers, the satellite
  serving the most train devices uses on average 27 (eMBB) and 46 (mMTC) of 51
  blocks; on the shared carrier 90 of 102.
- The train loses much data even at light load.
- The best-signal-first scheduler can starve single devices under overload.
- Each device connection has a 2 MB transmit queue (added to the simulator,
  which otherwise let it grow without limit). It bounds how much data can wait,
  and so affects delay under overload.

**Radio and mobility model**
- Blocking and shadowing jump between 50 m squares instead of changing smoothly.
- Satellite links have no steady direct-path component in the fast fading, so
  they probably fade more than real ones.
- The satellite speed setting (7.5 km/s) acts as the speed of the point below
  the satellite, about 8.5% faster than a real 600 km orbit. Satellite handovers
  are therefore somewhat more frequent.
- Standing devices have nearly constant fast fading.
- Interference between subcarriers at train speed is not modelled.
- Handover beacons use no radio resources; their cost is not modelled.
- How much the step-wise shadowing and the 1 dB rule each add to ping-pong
  handovers was not measured.
- Delay does not include the feeder link (modelled as a negligible wired
  delay).
- No random access, connection signalling, handover refusal or radio link
  failure.

**Coverage of the study**
- One layout, one orbit, one train speed, 90 s, downlink only.
- Simple traffic models; no intermittent low-rate sensor traffic.

## Before submitting

- **Code version.** The simulator is a modified Simu5G (based on 1.8.0), local
  commit `ea03799` on branch `nr-um-tx-queue-limit`; the settings are in project
  commit `d6fd0c7` on branch `interference`. Push them if the paper is to cite
  them.
- **New figures** are needed for Section 4.
- **Old SINR values (R1.7, R2.6).** The cause given above is the most likely
  one, not a confirmed one: the submitted traces were not re-examined. If you
  still have them, check it; otherwise keep the wording hedged.

## Where the numbers come from

- Runs: `simulations/results/revision-satcap-20261127/`
- Tables: its `analysis/` folder (`light_cross_slice.txt`,
  `sharedlight_cross_slice.txt`, `separated_vs_shared.txt`, `*_extras.txt`,
  `*_sinr.txt`, `aggregate/`, `response_extra.txt`). In these files the
  both-heavy scenarios are labelled `Light_BothHigh` and `SharedLight_BothHigh`.
- Scripts: `analysis/stress/` and the `scripts/` folder of the runs.
