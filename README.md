# NTN carrier-aggregation slicing simulation

This is a NED/INI-only OMNeT++ project. It depends on OMNeT++ 6.4, INET
4.7, and the adjacent Simu5G checkout, including its `NtnChannelModel`
(with its hard coverage cutoffs) and multi-carrier beacon implementation. The
model uses APIs from that checkout; other Simu5G versions may not provide the
same parameters or behavior.

The [simulation revision work plan](analysis/revision_work_plan.md) tracks the
remaining reviewer experiments against the current parameter family. Its first
step provides an optional C++ SINR observer, built separately from this NED/INI
study, to diagnose coverage markers and retain raw measurements alongside
valid-link statistics. The main experiment configurations are unchanged.

`simulations/ItNtnSlicingNetwork.ned` defines two terrestrial gNodeBs, 31
satellite gNodeBs, two parameterized UE populations, a data network and 5G
core. The terrestrial cells lie 4 km apart along y = 1 km, each with a 2.5 km
coverage radius, so their coverage overlaps by 1 km. The satellites fly along
x = 75 km at 600 km altitude, 24 km apart (the leading one starts abeam the
gNodeBs at y = 1 km, 15 km ahead of the next), 24.4 km from TN2; each covers a
25.04 km-radius footprint, so a point up to 21.98 km from their track
(x ≥ 53.02 km) always has a satellite overhead, and a point up to 25.04 km
(x ≥ 49.96 km) only at times:

| Cell | Module | Cell ID | Position | Coverage along y = 1 km |
|---|---|---|---|---|
| TN1 | `groundBSWest` | 22 | (46.6, 1) km | x = 44.1–49.1 km; no satellite reaches it |
| TN2 | `groundBSOne` | 1 | (50.6, 1) km | x = 48.1–53.1 km; the last 79 m always have a satellite |
| — | satellites only | 2–21 | | x > 53.1 km |

Handovers are TN→TN (TN1→TN2 in the 1 km overlap), TN2→NTN and NTN→TN2 at
TN2's satellite-side edge, and NTN→NTN as the satellites pass. X2 links join
the cells whose coverage can overlap: TN1–TN2, TN2 and every satellite, and
each satellite and the satellites up to two positions away (with 24 km
spacing and 25 km footprints, only those can overlap); TN1 has no X2 link to
the satellites (58 X2 links in all).

The UEs are `ueEmbb[0..numEmbbUes-1]` (CBR traffic from `serverOne`) and
`ueMmtc[0..numMmtcUes-1]` (bursty UDP traffic from `serverMmtc`), 16 and 48 by
default:

| Slice | Stationary | Mobile |
|---|---|---|
| eMBB (16) | 4 (`ueEmbb[0..3]`) | 12 vehicles, 10 m/s (`ueEmbb[4..15]`) |
| mMTC (48) | 36 (`ueMmtc[0..35]`) | 12 pedestrians, 1.5 m/s (`ueMmtc[36..47]`) |

The stationary UEs lie in three equal clusters along y = 1 km (±150 m in x,
10–100 m to either side in y, never within 10 m of a gNodeB): at TN1, at TN2, and in the satellite-only zone at x = 56 km,
2.9 km beyond TN2's edge. In 60 s a pedestrian moves only 90 m and a vehicle
600 m, so every mobile UE starts just before TN2's satellite-side edge
(x = 53.1 km), half heading out (TN2→NTN), half heading in (NTN→TN2):
vehicles 50–150 m before the edge, pedestrians 15–45 m. Positions differ in
each repetition. Each UE scans the cells at startup and attaches to the
strongest one that supports its carrier and covers it
(`dynamicCellAssociation`), so the satellite cluster starts on a satellite.
These are carrier-based groups, not a complete 5G network slicing
implementation.

The stress test (`Stress_*`) uses its own population: a train of 10 eMBB and 10
mMTC UEs (`ueEmbb[9..18]`, `ueMmtc[42..51]`) that carry the stress load and
ride from TN1 (all 20 UEs at the same point, x = 47.0 km, y = 1.1 km, waiting
there 5 s) through TN2 to 1.9 km beyond its edge (x = 55.0 km, a hard limit
the train cannot pass) on the satellites, and back 4 km into TN2
(x = 51.0 km), at 508.2 km/h, in a 90 s run:
TN1→TN2, TN2→NTN, NTN→NTN and NTN→TN2 in every run, and a
stationary background of three groups of 3 eMBB and 14 mMTC UEs (at TN1, at
TN2, and in the satellite-only zone at x = 53.2 km); 71 UEs in all. The
background keeps the fixed 40% load.
`simulations/omnetpp.ini` configures mobility, traffic, carrier assignment,
handover, channel models and recording. `simulations/demo.xml` supplies IP
addressing.

All configurations are composed by inheritance from reusable abstract
sections, so the carrier configuration is written once (`SliceCarriers`):
`[General]` holds everything common (cells, satellites, radio, handover, X2,
traffic, measurements, 60 s, 20 repetitions with `seed-set = ${repetition}`);
`IntegratedNetwork` and `SingleCellNetwork` pick the network,
`Population_32UE`/`64UE`/`128UE`/`256UE` the UEs (mMTC:eMBB = 3:1), and
`ControlledLoad` with `IntegratedLoad`/`SingleCellLoad` the controlled
offered load. `SliceCarriers` statically maps eMBB UEs to 3900 MHz n77 (CC0)
and mMTC UEs to 2595 MHz n38 (CC1); each UE uses only its slice carrier for
the whole run. Each carrier uses 60 kHz subcarrier spacing, 51 RBs (40 MHz
nominal channel bandwidth) and TDD. Simu5G uses a fixed per-slot split of 7
downlink and 7 uplink symbols here; this is a simplified TDD model, not a
complete NR frame or guard-period configuration.

| Configuration | Network | UEs | Duration | Runs | |
|---|---|---|---|---|---|
| `Validate_Carriers` | integrated | 4 | 60 s | 1 | carrier mapping, TN and NTN |
| `Validate_Coverage` | integrated | 64 | 60 s | 1 (more: `--repeat=N`) | coverage, topology |
| `Validate_NTN_Handover` | integrated | 4 | 60 s | 1 | NTN→NTN only (UEs beyond TN2) |
| `Validate_TN_NTN_Handover` | integrated | 6 | 60 s | 1 | deterministic TN→TN and TN↔NTN trajectories |
| `Capacity_Calibration` | integrated | 64 | 60 s | 10 (pilot) | each carrier alone, 5 rates |
| `Integrated_64UE` | integrated | 71 (19 eMBB + 52 mMTC; the name is historical) | 60 s | 20 | **principal**, reference workload; not yet run on the current layout |
| `Isolation_SingleCell` | single cell | 64 | 60 s | 20 | both slices 40% (baseline) |
| `Isolation_SingleCell_mMTC_High` / `_eMBB_High` / `_Both_High` | single cell | 64 | 60 s | 20 each | 40/140, 140/40, 140/140% |
| `Isolation_mMTC_High` / `_eMBB_High` / `_Both_High` | integrated | 64 | 60 s | 20 each | 40/140, 140/40, 140/140% (baseline `Load_L1_LowLow`) |
| `Scalability_32UE` / `_128UE` / `_256UE` | integrated | 32/128/256 | 60 s | 20 each | reference workload |
| `Mobility_Sensitivity` | integrated | 64 | 60 s | 20 | eMBB vehicles at 20 m/s |
| `StressTN2_Capacity` | integrated | 71 | 10 s | 1 | TN2's capacity for the train stopped at C |
| `Stress_LowLow` / `_mMtcHigh` / `_eMbbHigh` / `_BothHigh` | integrated | 71 | 90 s | 10 each | train at 40/40, 40/140, 140/40, 140/140% of that capacity |
| `SharedCarrier_Capacity` | integrated | 71 | 10 s | 1 | the shared carrier's capacity for the train stopped at C |
| `SharedCarrier_LowLow` / `_mMtcHigh` / `_eMbbHigh` / `_BothHigh` | integrated | 71 | 90 s | 10 each | the four stress scenarios with both slices on one carrier (102 RBs at 3900 MHz, same total spectrum and power per RB) |
| `Harsh_LowLow` / `_mMtcHigh` / `_eMbbHigh` / `_BothHigh` | integrated | 71 | 90 s | 10 each | the four stress scenarios with DL interference and line of sight drawn from the 3GPP probabilities |
| `StressSat_Capacity` | integrated | 71 | 10 s | 1 | the satellites' capacity for the train at its stop |
| `Light_LowLow` / `_mMtcHigh` / `_eMbbHigh`, `SharedLight_LowLow` / `_mMtcHigh` / `_eMbbHigh` | integrated | 71 | 90 s | 10 each | separated and shared carrier: train at 10/10, 10/140, 140/10% of TN2's capacity, a baseline light for the satellites too |
| `Timing_LowLow` | integrated | 71 | 90 s | 20 | stress baseline, the train leaving 1.8 s + 0.16 s x repetition after the start: one whole satellite spacing over the 20 repetitions |

Further configurations from the earlier plan are kept on the same sections:
`Load_L1_LowLow` … `Load_L7_mMtcOnly` (L2–L4 are the same runs as
`Isolation_mMTC_High`, `_eMBB_High`, `_Both_High`),
`Integrated_64UE_HighMobility` (= `Mobility_Sensitivity`), the fine capacity
sweeps `Capacity_CC0`/`CC1` (`capacity.ini`) and `Isolation_Capacity_CC0`/
`CC1` (`isolation.ini`), the single-cell sweeps `Isolation_mMtcSweep`/
`Isolation_eMbbSweep` (`isolation.ini`). `Validation_Handover`
(`validation.ini`) belongs to the earlier three-tower layout and no longer
runs.

Run the validation first (one repetition each); start the 20-repetition
experiments only once it passes.

These n38 and n77 terrestrial bands are also applied to the satellite cells as
research assumptions, not as standardized NTN band allocations. Simu5G uses
its TR 38.811 S-band tables for both frequencies, an approximation that should
be considered when interpreting the satellite results.

The Simu5G checkout broadcasts handover beacons on every configured carrier,
so UEs discover and hand over to cells on their own slice carrier.

Run from `simulations` after making the OMNeT++ binaries available on `PATH`:

```sh
python3 ../tests/validate_topology.py --run          # the four Validate_* runs and their checks
./run -u Cmdenv -c Integrated_64UE -r 0              # one repetition
opp_runall -j4 ./run -u Cmdenv -c Integrated_64UE    # all 20, after the validation passed
```

The launcher defaults to sibling directories `Simu5G` and `inet-4.7.0`;
set `SIMU5G_ROOT` and `INET_ROOT` to use other installations. Results are
written to `simulations/results/<config>/<repetition>.sca|.vec`. The
`antennGainEnB` spelling in the INI is the parameter name declared by this
Simu5G checkout.

For eMBB, `cbrReceivedThroughput` is emitted once at the end of a run. Use the
`cbrReceivedBytes` vector to calculate throughput over shorter time windows.

### Recorded measurements and the measurement interval

Only the vectors that are analyzed or specified are recorded
(`omnetpp.ini`, section "Measurements"; every other vector is switched off by
`**.vector-recording = false` after them, and the lines in front of it take
precedence). Per-packet vectors are needed for the exact loss and delay around
each handover and for the per-service delay percentiles; aggregate numbers use
scalars and the 100 ms per-carrier statistics. `avgServedBlocksDl`, the per-slot
average of a cell's allocated blocks, is no longer recorded as a vector: it made
up 40% of a run's vector file (121 of 298 MB for 64 UEs) and no analysis reads
it. Its run mean is still a scalar and the allocation over time is in the
per-carrier `servedBlocksDl_<MHz>MHz` series. With that change one 60 s run of
`Validate_Carriers` has a 28 MB instead of a 145 MB vector file, with every other
vector (498) and all scalars identical. The SINR, CQI and distance vectors are
kept (they are listed measurements; about 17% of the file).

Traffic starts at 1 s. Service and carrier metrics (`carrier_cell_metrics.py`,
`aggregate_runs.py`) use the interval **5 s to 60 s**: the first 4 s after the
traffic starts cover the initial cell scan and attachment, the first on-demand DL
connections and the scheduler and queue warm-up. Application metrics count the
packets sent between 5 s and 59 s, so each has at least 1 s to arrive. Handover
metrics use the whole run, since a handover is an event, not a rate.

The scripts behind the stress-test, shared-carrier, harsher-radio and
train-timing results are in `analysis/stress/` (see its README).

### Aggregating the repetitions

```sh
python3 analysis/aggregate_runs.py simulations/results/Integrated_64UE   # one directory per configuration
```

One repetition (run) is one independent sample. For every configuration it
reports, over the runs: mean, standard deviation, 95% confidence interval (t
distribution), minimum and maximum, per service (eMBB/mMTC: offered and
delivered throughput, delivery ratio, delay median/mean/p95, lost packets), per
carrier (CC0/CC1, per cell and summed over the network: offered, acknowledged,
allocated resource blocks, utilization, UEs, backlog, drops) and for the
handovers (attempts, successes, failures by reason, pending, ping-pongs, per
category TN->TN, TN->NTN, NTN->TN, NTN->NTN and per slice), and a per-run table.
The handover events of one run are not treated as independent samples: counts
are per-run counts (runs without events count as zero), continuous handover
metrics are first averaged within the run, and the pooled success ratio has a
bootstrap interval that resamples whole runs. A handover group with fewer than 30
attempts or fewer than 10 runs with an attempt is marked `INSUFFICIENT`; its
observed event count is shown and its numbers must not be interpreted.

Files, in `simulations/results/aggregate/`: `<config>.per_run.csv` (every
run-level value), `.summary.csv`, `.summary.txt` and `.seeds.csv`. The seeds are
`seed-set = ${repetition}` for every configuration, so repetition r is the same
random draw in all of them (paired comparisons). `.seeds.csv` stores the seed set
of each run and the command that reruns it (`./run -u Cmdenv -c <config> -r <n>`);
on the next aggregation a changed seed set or a missing repetition is reported,
`--reset-seeds` adopts the new one.

## Traffic

Every UE has its own sender: `serverOne.app[i]` (`CbrSender`, local port
3000+i) sends to `ueEmbb[i].app[0]` (`CbrReceiver`, port 3000), and
`serverMmtc.app[j]` (`UdpBasicBurst`, ephemeral local port) to
`ueMmtc[j].app[0]` (`UdpSink`, port 4000); the numbers of server
applications follow `numEmbbUes` and `numMmtcUes`. The reference workload of
`Integrated_64UE` is unchanged: eMBB CBR 1400 B every 1 ms (11.2 Mbit/s per
UE) and sporadic mMTC bursts of 500 B messages.

## Carrier capacity and load experiments

Each gNodeB records the DL resource blocks it allocates on each carrier,
averaged over 100 ms (`servedBlocksDl_3900MHz` for CC0/eMBB,
`servedBlocksDl_2595MHz` for CC1/mMTC, 51 blocks each). This statistic, and
the fix that keeps DL HARQ retransmissions on their own carrier, are in the
adjacent Simu5G checkout (see below).

`simulations/capacity.ini` measures the sustainable DL capacity of each
carrier: `Integrated_64UE` with one slice's traffic only, swept over a
constant per-UE rate. `analysis/capacity.py` takes as capacity the offered
load at which the delivery ratio in 5–60 s falls to 95% of its low-load value
(handovers lose some traffic at any load, most of all on the satellites).
Repetition 0 gives:

| Carrier | Sustainable capacity | Per UE | Set by |
|---|---|---|---|
| CC0, eMBB (16 UEs) | 29.65 Mbit/s | 1.853 Mbit/s | satellite-served UEs |
| CC1, mMTC (48 UEs) | 191.17 Mbit/s | 3.983 Mbit/s | satellite-served UEs |

The terrestrial cells deliver all their traffic up to 8 Mbit/s per UE on both
carriers (on CC1 they deliver 86% at 12 Mbit/s, the highest swept rate), so
loads above 100% congest the satellite cells. The full 22-run calibration takes
14 minutes for the 21 runs up to 8 Mbit/s per UE (8 in parallel) and 58 minutes
for the 12 Mbit/s run.

The `Load_*` configurations offer each slice a fraction of its carrier's
capacity, from 1 s to the end of the run at a constant rate. The mMTC load is
a synthetic high-traffic workload (`UdpBasicBurst` sending continuously), a
controlled load rather than a model of real mMTC traffic:

| Case | eMBB | mMTC | |
|---|---|---|---|
| `Load_L1_LowLow` | 40% | 40% | low load |
| `Load_L2_mMtcHigh` | 40% | 140% | mMTC overloaded |
| `Load_L3_eMbbHigh` | 140% | 40% | eMBB overloaded |
| `Load_L4_HighHigh` | 140% | 140% | high load, both overloaded |
| `Load_L5_MediumMedium` | 80% | 80% | medium load |
| `Load_L6_eMbbOnly` | 40% | 0% | mMTC idle (reference for L1, L2) |
| `Load_L7_mMtcOnly` | 0% | 40% | eMBB idle (reference for L1, L3) |

```sh
opp_runall -j8 ./run -u Cmdenv -f capacity.ini -c Capacity_CC0   # calibration
opp_runall -j8 ./run -u Cmdenv -f capacity.ini -c Capacity_CC1
python3 ../analysis/capacity.py results/Capacity_CC0 results/Capacity_CC1
opp_runall -j8 ./run -u Cmdenv -c Load_L1_LowLow                  # likewise L2..L7
python3 ../analysis/load_results.py results
python3 ../analysis/carrier_cell_metrics.py results/Load_L6_eMbbOnly results/Load_L1_LowLow results/Load_L2_mMtcHigh \
    results/Load_L7_mMtcOnly results/Load_L3_eMbbHigh
```

`load_results.py` reports, per case, each slice's delivery ratio (overall,
TN-served and satellite-served), delay and own-carrier resource blocks, and
the cross-slice effect: the change in one slice when only the other slice's
load rises (L6→L1, L6→L2, L1→L2 and L3→L4 for eMBB; L7→L1, L7→L3, L1→L3 and
L2→L4 for mMTC), paired by repetition.

### Per-carrier, per-cell metrics and the cross-slice question

Besides the resource blocks, every gNodeB records per carrier, in 100 ms
intervals (Simu5G `LteMacEnb.ned`, suffix `_<carrier MHz>MHz`):

| Statistic | Meaning |
|---|---|
| `dlConnectedUes`, `dlActiveUes` | UEs with a DL connection in the cell / of those, with DL backlog (mean over slots). The DL bearers are created on demand: a UE has a DL connection in a cell from its first DL packet there until the cell releases it, so a sporadic mMTC UE may have none for a while after a handover |
| `dlBacklogBytes` | DL backlog, MAC virtual buffers mirroring RLC (mean and max) |
| `dlOfferedBytes` | bytes entering the cell's DL buffers (including X2-forwarded data) |
| `dlAckedBytes` | MAC PDU bytes acknowledged by H-ARQ (successfully transmitted, with headers) |
| `dlHarqDropBytes` | MAC PDUs discarded after the last H-ARQ retransmission |
| `dlBufferDropBytes` | bytes dropped at a full MAC queue |
| `dlReleaseDropBytes`, `dlReleaseHarqBytes` | backlog and unacknowledged H-ARQ PDUs discarded when the cell releases a UE (handover, detach) |

The NR RLC buffer is unbounded, so overload shows as growing backlog and
delay, not as buffer drops. `analysis/carrier_cell_metrics.py` turns these
into a table per cell and carrier (active UEs, MAC offered load, RBs,
utilization = RBs / 51, acknowledged throughput, drops, backlog) and adds,
per service and serving cell, the application offered and delivered
throughput, delivery ratio, lost packets and delay (mean, median, p95) from
the per-packet records, each packet attributed to the cell serving the UE
when it was sent. It writes `<run>.carriers.csv` and `<run>.services.csv`.

It then answers the cross-slice question separately for CC0 and CC1: runs
with the same network and the same load of the observed slice are compared
across the other slice's load, against the lowest (idle where available),
per repetition, as mean and 95% CI (`cross_slice.csv`). An interval
excluding 0 is a measured effect. Different carriers alone are not taken as
proof of isolation: the slices still share each gNodeB's scheduling process,
H-ARQ feedback and uplink control, the backhaul, UPF and data network and, in
the integrated network, the handovers. In a 10 s check of `Load_L1`
(repetition 0) the DL data the cells discarded when releasing UEs at
handovers (`dlReleaseDropBytes` + `dlReleaseHarqBytes`: 226 kB on CC0, 479 kB
on CC1) accounted, within header overhead, for the application loss of both
slices (126 eMBB packets = 176 kB, 905 mMTC packets = 453 kB).

The single-cell isolation experiment (`simulations/isolation.ini`,
`SingleCellSlicingNetwork.ned`) removes mobility, handovers and satellites:
TN2 alone, every UE stationary within 180 m of it, the same carriers,
traffic and measurements. It has its own capacity calibration
(`Isolation_Capacity_CC0`/`CC1`) and two sweeps, each holding the observed
slice at 40% and varying the other: `Isolation_mMtcSweep` (mMTC 0–140%) and
`Isolation_eMbbSweep` (eMBB 0–140%). The calibration (repetition 0) gives
CC0 124.5 Mbit/s (7.781 per eMBB UE) and CC1 123.2 Mbit/s (2.566 per mMTC
UE); with only one slice loaded the other carrier used no RBs at any rate.

```sh
opp_runall -j8 ./run -u Cmdenv -f isolation.ini -c Isolation_Capacity_CC0
opp_runall -j8 ./run -u Cmdenv -f isolation.ini -c Isolation_Capacity_CC1
python3 ../analysis/capacity.py results/Isolation_Capacity_CC0 results/Isolation_Capacity_CC1 \
    -o results/isolation_capacity.json
opp_runall -j8 ./run -u Cmdenv -f isolation.ini -c Isolation_mMtcSweep
opp_runall -j8 ./run -u Cmdenv -f isolation.ini -c Isolation_eMbbSweep
python3 ../analysis/carrier_cell_metrics.py results/Isolation_mMtcSweep results/Isolation_eMbbSweep
```

### Simu5G changes

The adjacent Simu5G checkout carries these changes (the first four in its
commit `8aec425`, the handover signals in `93ae80e`, the per-carrier
statistics and the speed-up in `f20f409`, the handling of very small grants
in `78fc9d0`):

- `LteMacEnb.servedBlocksDlPerCarrierInterval` (default 0, off) enables the
  per-carrier DL resource-block statistic.
- `LteSchedulerEnbDl::rtxschedule`/`schedulePerAcidRtx`: DL HARQ
  retransmissions now keep to their carrier's bands. Previously they were
  booked on the cell's lowest band numbers, i.e. on CC1, so eMBB
  retransmissions took mMTC-carrier resources (about 4 of 17 RBs per slot at
  the terrestrial cells under the reference workload).
- `LteSchedulerEnb::scheduleGrant`: an NR DL grant now covers the exact
  per-PDU RLC headers (`soDlQueueDemand`). It allowed a fixed 4 bytes of
  headers for the whole queue, while a continuation segment needs 6 and every
  further queued SDU one more; the last bytes of an SDU stayed in the RLC and
  the connection was deactivated until the next SDU arrived. Every UE whose
  SDUs were segmented (all but those close to a terrestrial gNodeB) or queued
  thus received each packet one inter-arrival time late: 46–59 ms instead of
  1–9 ms at 0.25 Mbit/s eMBB.
- `LteSchedulerEnbDl::checkEligibility`: a UE whose DL H-ARQ processes are
  all in use (NR has five) is no longer granted new data. It was: the RLC
  carved a segment for the grant and `LteMacEnb::macPduMake` then deleted the
  MAC PDU for want of a process, without any statistic, wasting the SDU's
  other segments as well. This hit overloaded satellite-served UEs (long
  H-ARQ round trips, many retransmissions and segments): 40–60% of their
  eMBB packets were lost this way at 140% load, while delivered packets showed
  no queueing delay. The UL check already returned false in this case.
- `ConnectionControlUe`: two observation-only signals, `handoverReport`
  (measurement report sent) and `handoverStart` (handover execution
  started), recorded next to `servingCell` (completion). They change no
  behavior.
- `LteSchedulerEnb`/`LteMacEnb`: the further per-carrier DL statistics of
  the table above, on the same `servedBlocksDlPerCarrierInterval`
  (observation only; module test `MacCarrierStatistics.test`).
- Speed only, identical results: `NrAmc::computeBitsOnNRbs` reads the UE's
  transmission parameters in place instead of copying them (the scheduler
  asks for every backlogged UE on every band each slot), and
  `LteSchedulerEnb::soDlQueueDemand` computes the grant demand in constant
  time instead of walking the whole queue. An overloaded single-cell run
  (48 mMTC UEs at 3 Mbit/s, 15 s) went from 168 s to 42 s with every scalar
  and vector sample unchanged; 60 s overload runs had taken 1–2.5 h.
- `LteMacEnb`: leftover RLC PDUs of very small NR DL grants (a few bytes, on a
  leftover RB of a poor link). No RLC request is made when the scheduler planned
  no SDU, as the RLC could still carve a segment that nothing took; and when the
  RLC cannot fill a planned PDU, the MAC PDU is built from those that arrived. A
  segment left in the MAC queue offset the count of the next grant, ending the
  run with "Abnormal queue length". This ended all 20 `Harsh_*` runs and did not
  occur in the others: full reruns of repetition 0 of `Harsh_LowLow`,
  `Harsh_BothHigh`, `Stress_BothHigh` and `SharedCarrier_BothHigh` match
  sample for sample. Why the
  scheduler and the RLC can disagree on a segment's state by a few bytes on such
  links is not traced further.

## Per-handover records

The carrier mapping is static: eMBB UEs use CC0 (3900 MHz) and mMTC UEs CC1
(2595 MHz) only, every gNodeB supports both, and there is no UE carrier
aggregation, carrier reassignment, dual connectivity or custom handover
algorithm. `analysis/handover_records.py` derives, for every handover attempt
of every UE, the procedure, carrier and continuity metrics below (definitions
in `analysis/handover_metrics.py`):

```sh
python3 analysis/handover_records.py simulations/results/Integrated_64UE
```

It writes next to each run's `.sca`: `<run>.handovers.csv` (one row per
attempt), `<run>.connections.csv` (attachments, detachments),
`<run>.continuity.csv` (per UE), `<run>.ho_aligned.csv` (event-aligned
goodput) and `<run>.goodput_1s.csv` (per-UE goodput in 1 s bins), and prints a
summary per run.

**Observed and abstracted.** Three procedure events are recorded, each a
simulator event with its own timestamp: the measurement report
(`handoverReport`), the execution start on the handover command
(`handoverStart`) and the completion (`servingCell`). Two phases are
abstracted by Simu5G and are not measurements:

- preparation (handover request, admission, acknowledgement, command) is a
  chain of direct calls at the instant of the report: it takes no simulated
  time and always admits the UE;
- the execution lasts exactly `handoverDetachmentTime +
  handoverAttachmentTime` (50 ms here): no RACH or RRC message is simulated.
  During it, the source still serves the UE from its buffers, while new DL
  data is forwarded to the target and held there.

Because a started handover always completes, a handover can only fail by a
connection loss (detach) shortly after it, or by reaching a target that no
longer covers the UE at completion. A zero failure count therefore reflects the
model, not robustness. Radio link failure is not modelled.

**Per attempt:**
- category (TN→TN, TN→NTN, NTN→TN, NTN→NTN);
- report, start and completion times;
- source and target cell and network type;
- carrier before and after, with its evidence and preservation;
- target coverage at start and completion;
- outcome: success, failure (not completed, connection lost within 1 s, or the
  target no longer covering the UE at completion) or pending at the end of the
  run;
- ping-pong (back to the source within 1 s of completion).

**Interruption, from data:**
- the DL radio interruption, from the last DL frame of the source to the
  first of the target, using the UE's per-frame reception trace. It counts as
  resolved only when frames were dense before the handover (median spacing at
  most 1/5 of the execution time), so sparse mMTC traffic does not set it;
- the application interruption (the gap between application packets).

**Continuity, from exact per-packet records** (eMBB frame ids, mMTC UDP
sequence numbers, sent and received):
- handover-related loss: packets sent from 0.5 s before the start to 0.5 s
  after completion and never received, and the excess over the UE's loss
  outside its handovers;
- goodput 1 s before and after;
- delivery ratio, mean and 95th-percentile delay before and after;
- throughput recovery: the time from completion until a 100 ms window reaches
  90% of the goodput before. It is "n/a" with sparse traffic before.

Packets sent in the last second and not received are counted as unresolved,
not lost.
Results recorded before these events existed get only the earlier records,
with the start time derived (`start_evidence = derived`).

## Validation

`tests/validate_topology.py` checks the topology on what the simulation
records: the 2.5 km terrestrial radius (and that the simulated PHY never
serves a UE from a terrestrial cell beyond it), the layout (TN1 and TN2 4 km
apart and overlapping, TN2 24.4 km from the satellites' track, TN1 out of
every satellite's reach), that a satellite covers TN2's satellite-side edge
and the zone beyond it at every instant, TN→NTN and NTN→TN handovers at
every TN2 edge a UE crosses (and that a UE leaving TN1 inside TN2 is on
TN2 by then), NTN→NTN handovers, carrier preservation, an eligible candidate
cell for every UE throughout the run, that every mobile UE crosses an edge,
that each expected handover category is observed and no other, application
continuity around the handovers, and the per-UE traffic mapping, and that
the gNodeBs' per-carrier statistics count every UE on its slice carrier
only. It runs the four `Validate_*` configurations, one repetition each, and
applies to each the checks that make sense for it (e.g. only NTN→NTN
handovers may occur in `Validate_NTN_Handover`). `--legacy` checks
`Integrated_64UE` and `Integrated_64UE_HighMobility` instead, `--stress` the
stress-test scenarios (`Stress_*`, `Light_*`, `Timing_LowLow`, `Harsh_*`, and
`SharedCarrier_*` and `SharedLight_*` without checks 7 and 13, which assume
separate carriers). It overwrites the runs' `<run>.handovers.csv` with a shorter
version: rerun `analysis/handover_records.py` afterwards. The 64-UE population has no UE in the TN1–TN2
overlap, so TN→TN occurs only in `Validate_TN_NTN_Handover` and the stress
test.

```sh
python3 tests/validate_topology.py --run    # or without --run to reuse results
```
