#!/usr/bin/env python3
"""Validation of the integrated TN-NTN topology (two overlapping terrestrial
cells, TN1 and TN2, beside the LEO satellites' path).

Checks, on the parameter values and the serving-cell traces that the
simulation itself recorded:

  1. every terrestrial gNodeB has a 2.5 km maximum coverage radius, and the
     simulated PHY never serves a UE from a terrestrial cell beyond it;
  2. the layout: TN1 and TN2 4 km apart with overlapping coverage, TN2
     24.4 km from the satellites' track, TN1 out of every satellite's reach;
  3. the satellites cover TN2's satellite-side coverage edge and the zone
     beyond it on every slice carrier at every instant of the run, and how far
     TN2's coverage reaches into that always-covered zone;
  4. UEs leaving terrestrial coverage hand over TN -> NTN; UEs leaving TN1
     inside TN2 are on TN2 by then (TN -> TN);
  5. UEs entering terrestrial coverage from satellite-only coverage hand over
     NTN -> TN, and never before they are inside it;
  6. the satellite motion produces NTN -> NTN handovers, each to a satellite
     covering the UE at the decision or, the measurement being the latest
     beacon, within one beacon interval before it;
  7. carrier preservation: every UE has a single NR carrier, its slice's, every
     gNodeB supports both, and every handover keeps it (carrier before = after,
     recorded per handover in <run>.handovers.csv, see analysis/);
  8. every UE has at least one physically eligible serving-cell candidate on
     its carrier at every instant of the run;
  9. every mobile UE crosses a terrestrial coverage edge within the run;
 10. each expected handover category (of TN->TN, TN->NTN, NTN->TN, NTN->NTN)
     is actually observed in the serving-cell traces, and no other;
 11. application continuity, kept separate from carrier preservation: the
     eMBB application receives again after every handover; the reception gaps
     around the handovers are reported for both slices;
 12. traffic mapping: serverOne.app[i] (CbrSender) sends to ueEmbb[i] and
     serverMmtc.app[j] (UdpBasicBurst) to ueMmtc[j], each on the port of the
     UE's receiver, with no duplicated local port at a server, and every UE's
     application receives traffic.
 13. the gNodeBs' per-carrier MAC statistics count every UE on its slice
     carrier only (UEs with a DL connection per carrier, summed over the
     cells, never exceed the slice's UEs) and data is acknowledged on both
     carriers.

Coverage ("eligibility") is evaluated with the same predicate as Simu5G's
NtnChannelModel::isLinkCovered(): a base station above
satelliteAltitudeThreshold covers a UE when the elevation is at least
minElevationAngle and the slant range (ntnGeometry) at most
maxSatelliteSlantDistance; any other base station when the 3D distance is at
most terrestrialMaxDistance. All its inputs are read from the recorded
parameters of the UE's own channel model.

Usage, from anywhere (OMNeT++ environment set up, see the README):

  python3 tests/validate_topology.py --run      # run the simulations first
  python3 tests/validate_topology.py            # reuse existing results

The simulations are the validation configurations of omnetpp.ini, one
repetition each, with the checks that apply to each:

  Validate_Carriers         4 stationary UEs (TN2, satellite-only zone)  1, 6, 7, 8, 12, 13
  Validate_Coverage         Integrated_64UE, 64 UEs        all (repetition 0,
                                                           --repetition N for others)
  Validate_NTN_Handover     4 stationary UEs, satellite-only zone  6-8, 10 (NTN->NTN only), 11-13
  Validate_TN_NTN_Handover  6 UEs on reference trajectories 1, 4-13

(--only CONFIG ... for some of them; --legacy for Integrated_64UE and
Integrated_64UE_HighMobility, all checks; --stress for the Stress_*, Light_*,
Timing_LowLow and Harsh_* scenarios, all checks, and the SharedCarrier_* and
SharedLight_* scenarios, without checks 7 and 13, repetition 0 or --repetition N;
pass --results simulations/results for the finished runs; the train's
TurtleMobility routes are rebuilt from their recorded scripts.) Results go to
simulations/results/validation/.
Exit status 1 if any check fails.
"""

import argparse
import math
import os
import subprocess
import sys
from collections import defaultdict

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "analysis"))
from ntn_results import (CROSSING_STEP, NODEID_NONE, TIME_STEP, Run,  # noqa: E402
                         handover_records, parse_vec, to_number, to_string)
from handover_records import write_csv  # noqa: E402

HERE = os.path.dirname(os.path.abspath(__file__))
SIM_DIR = os.path.normpath(os.path.join(HERE, "..", "simulations"))
DEFAULT_RESULTS = os.path.join(SIM_DIR, "results", "validation")

ALL_CHECKS = set(range(1, 14))
# the validation configurations (omnetpp.ini, one repetition each) and the checks
# that apply to each; categories: the handover categories that must occur (the
# others, and TN->TN always, must not)
# the 64-UE population has no UE in the TN1-TN2 overlap: no TN->TN there
NO_TN_TN = ("TN->NTN", "NTN->TN", "NTN->NTN")
CATEGORIES = ("TN->TN", "TN->NTN", "NTN->TN", "NTN->NTN")
RUNS = [
    ("omnetpp.ini", "Validate_Carriers", {1, 6, 7, 8, 12, 13}, None),
    ("omnetpp.ini", "Validate_Coverage", ALL_CHECKS, NO_TN_TN),
    ("omnetpp.ini", "Validate_NTN_Handover", {6, 7, 8, 10, 11, 12, 13}, ("NTN->NTN",)),
    ("omnetpp.ini", "Validate_TN_NTN_Handover", {1, 4, 5, 6, 7, 8, 9, 10, 11, 12, 13}, CATEGORIES),
]
# --legacy: two 64-UE experiments, all checks
LEGACY_RUNS = [
    ("omnetpp.ini", "Integrated_64UE", ALL_CHECKS, NO_TN_TN),
    ("omnetpp.ini", "Integrated_64UE_HighMobility", ALL_CHECKS, NO_TN_TN),
]
# --stress: the stress-test scenarios (omnetpp.ini, 71 UEs: the train and three stationary groups TN1 -> TN2 -> NTN -> TN2), all checks
STRESS_RUNS = [
    ("omnetpp.ini", config, ALL_CHECKS, CATEGORIES)
    for config in ("Stress_LowLow", "Stress_mMtcHigh", "Stress_eMbbHigh", "Stress_BothHigh",
                   "Light_LowLow", "Light_mMtcHigh", "Light_eMbbHigh", "Timing_LowLow",
                   "Harsh_LowLow", "Harsh_mMtcHigh", "Harsh_eMbbHigh", "Harsh_BothHigh")
] + [
    # both slices on one carrier: checks 7 and 13 (slice-to-carrier mapping) do not apply
    ("omnetpp.ini", config, ALL_CHECKS - {7, 13}, CATEGORIES)
    for config in ("SharedCarrier_LowLow", "SharedCarrier_mMtcHigh", "SharedCarrier_eMbbHigh", "SharedCarrier_BothHigh",
                   "SharedLight_LowLow", "SharedLight_mMtcHigh", "SharedLight_eMbbHigh")
]
EARLY_EXIT_LIMIT = 5.0            # s, how early a TN->NTN handover may precede the coverage exit

EXPECTED_TN_RADIUS = 2500.0       # m
EXPECTED_TN_TX_POWER = 28.92      # dBm per resource block (46 dBm total over 51 RBs)
EXPECTED_TN_ANTENNA_GAIN = 18.0   # dBi
EXPECTED_TN_IDS = {"groundBSWest": 22, "groundBSOne": 1}   # TN1, TN2 (west to east)
EXPECTED_TN_SPACING = 4000.0      # m, TN1 to TN2
EXPECTED_TN2_TO_TRACK = 24400.0   # m, TN2 to the satellites' ground track
SLICE_CARRIER = {"ueEmbb": "carrierAggregation.componentCarrier[0]",
                 "ueMmtc": "carrierAggregation.componentCarrier[1]"}

# --------------------------------------------------------------------------
# checks

class Report:
    def __init__(self):
        self.failed = False
        self.warned = False

    def result(self, number, title, status, lines):
        if status == "FAIL":
            self.failed = True
        print(f"[{status:4s}] {number}. {title}")
        for line in lines:
            print(f"         {line}")


def check_radius(run):
    lines, ok = [], True
    p = run.params
    tn_cells = sorted((c for c in run.cells.values() if c.id in run.tn_ids), key=lambda c: c.mobility.p0[0])
    names = {c.name: c.id for c in tn_cells}
    if names != EXPECTED_TN_IDS:
        ok = False
        lines.append(f"terrestrial cells {names}, expected {EXPECTED_TN_IDS}")
    for c in tn_cells:
        for k in range(len(c.carriers)):
            cm = f"{c.name}.cellularNic.channelModel[{k}]"
            radius = to_number(p[(cm, "terrestrialMaxDistance")])
            gain = to_number(p[(cm, "antennGainEnB")])
            if radius != EXPECTED_TN_RADIUS or gain != EXPECTED_TN_ANTENNA_GAIN:
                ok = False
                lines.append(f"{cm}: terrestrialMaxDistance {radius} m, antennGainEnB {gain} dBi")
        power = to_number(p[(c.name + ".cellularNic.phy", "eNodeBTxPower")])
        if power != EXPECTED_TN_TX_POWER:
            ok = False
            lines.append(f"{c.name}: eNodeBTxPower {power} dBm")
        x, y, z = c.mobility.p0
        lines.append(f"{c.name} (cell {c.id}) at ({x / 1e3:g}, {y / 1e3:g}) km, {z:g} m: radius {EXPECTED_TN_RADIUS / 1e3:g} km, "
                     f"{EXPECTED_TN_TX_POWER:g} dBm, {EXPECTED_TN_ANTENNA_GAIN:g} dBi, carriers {len(c.carriers)}")
    for ue in run.ues.values():
        if ue.coverage.terrestrial_max != EXPECTED_TN_RADIUS:
            ok = False
            lines.append(f"{ue.name}: terrestrialMaxDistance {ue.coverage.terrestrial_max} m")
    # the predicate at the edge (3D distance), as the PHY evaluates it
    for c in tn_cells:
        bs = c.mobility.p0
        ue = next(iter(run.ues.values()))
        dz = bs[2] - ue.mobility.p0[2]
        for d3, expected in ((EXPECTED_TN_RADIUS - 1.0, True), (EXPECTED_TN_RADIUS + 1.0, False)):
            point = (bs[0] + math.sqrt(d3 * d3 - dz * dz), bs[1], ue.mobility.p0[2])
            if ue.coverage.covers(bs, point) != expected:
                ok = False
                lines.append(f"{c.name}: coverage predicate wrong at {d3} m")
    # the simulated PHY: every terrestrial serving interval is inside that cell's coverage,
    # except for the time it takes to notice an exit (one beacon interval + handover latency)
    worst, served = 0.0, 0
    for ue in run.ues.values():
        for start, end, cell in run.intervals(ue.name):
            if cell not in run.tn_ids:
                continue
            served += 1
            bs = run.cells[cell].mobility
            if not ue.coverage.covers(bs.at(start), ue.mobility.at(start)):
                ok = False
                lines.append(f"{ue.name} attached to cell {cell} at {start:.3f} s at "
                             f"{math.dist(bs.at(start), ue.mobility.at(start)) / 1e3:.3f} km, outside its coverage")
                continue
            outside_since = None
            for t in [start + i * CROSSING_STEP * 10 for i in range(int((end - start) / (CROSSING_STEP * 10)) + 1)]:
                if not ue.coverage.covers(bs.at(t), ue.mobility.at(t)):
                    outside_since = t if outside_since is None else outside_since
                    worst = max(worst, t - outside_since)
                else:
                    outside_since = None
    if worst > run.grace:
        ok = False
        lines.append(f"a UE stayed on a terrestrial cell {worst:.3f} s after leaving its coverage (allowed {run.grace:.2f} s)")
    lines.append(f"simulated PHY: {served} terrestrial serving intervals, all started inside coverage; longest "
                 f"service after leaving it {worst:.3f} s (one beacon interval + handover latency: {run.grace:.2f} s)")
    return ok, lines


def satellite_track(run):
    """x of the satellites' common ground track (they fly along y), or None."""
    sats = [run.cells[i].mobility for i in run.ntn_ids]
    xs = {round(m.p0[0], 3) for m in sats}
    if len(xs) != 1 or any(abs(m.v[0]) > 1e-9 for m in sats):
        return None
    return xs.pop()


def check_layout(run):
    """TN1 and TN2 4 km apart, overlapping; TN2 24.4 km from the satellites' track; TN1
    out of every satellite's reach (tested where a satellite comes closest: abeam)."""
    lines, ok = [], True
    ue = next(iter(run.ues.values()))
    z = ue.mobility.p0[2]
    tn = [run.cells[i] for i in sorted(run.tn_ids, key=lambda i: run.cells[i].mobility.p0[0])]
    if len(tn) != 2:
        return False, [f"{len(tn)} terrestrial cells, expected 2"]
    (x1, y1, h1), (x2, y2, h2) = tn[0].mobility.p0, tn[1].mobility.p0
    r1 = math.sqrt(EXPECTED_TN_RADIUS ** 2 - (h1 - z) ** 2)
    r2 = math.sqrt(EXPECTED_TN_RADIUS ** 2 - (h2 - z) ** 2)
    separation = math.hypot(x2 - x1, y2 - y1)
    overlap = r1 + r2 - separation
    if abs(separation - EXPECTED_TN_SPACING) > 1.0 or abs(y2 - y1) > 1.0 or overlap <= 0:
        ok = False
    lines.append(f"{tn[0].name} (TN1) at x = {x1 / 1e3:g} km, {tn[1].name} (TN2) at x = {x2 / 1e3:g} km: "
                 f"{separation / 1e3:.3f} km apart, ground radii {r1 / 1e3:.4f} km, coverage overlap "
                 f"{overlap / 1e3:.3f} km wide along y = {y1 / 1e3:g} km (x = {(x2 - r2) / 1e3:.3f}-{(x1 + r1) / 1e3:.3f} km)")
    track = satellite_track(run)
    if track is None:
        return False, lines + ["the satellites do not share one ground track along y"]
    sats = [run.cells[i] for i in run.ntn_ids]
    altitude = sats[0].mobility.p0[2]
    ys = sorted(c.mobility.p0[1] for c in sats)
    spacings = {round(b - a) for a, b in zip(ys, ys[1:])}
    d2 = abs(track - x2)
    if abs(d2 - EXPECTED_TN2_TO_TRACK) > 1.0 or not abs(track - x1) > d2:
        ok = False
    lines.append(f"{len(sats)} satellites on the track x = {track / 1e3:g} km at {altitude / 1e3:g} km, spaced "
                 f"{sorted(s / 1e3 for s in spacings)} km; TN2 {d2 / 1e3:.3f} km and TN1 {abs(track - x1) / 1e3:.3f} km from it")
    side = 1.0 if track > x1 else -1.0
    near = (x1 + side * r1, y1, z)   # TN1's coverage point nearest the track
    if ue.coverage.covers((track, y1, altitude), near):
        ok = False
        lines.append("TN1's satellite-side edge is within a satellite's reach")
    else:
        lines.append("TN1: no satellite reaches even its satellite-side edge (tested abeam, the closest pass)")
    tower2 = (x2, y2, z)
    lines.append(f"TN2's tower is {'within' if ue.coverage.covers((track, y2, altitude), tower2) else 'out of'} "
                 f"reach of a satellite passing abeam")
    # every UE at every instant: how many terrestrial cells cover it
    in_both = 0.0
    for u in run.ues.values():
        in_both += sum(TIME_STEP for t in run.times() if len(run.eligible(u, t, run.tn_ids)) > 1)
    lines.append(f"UE time inside the TN1-TN2 overlap: {in_both:.1f} UE-seconds")
    return ok, lines


def sat_intervals(run, sat, point, coverage):
    """[t_in, t_out] during which satellite sat (straight-line motion) covers the point,
    clipped to the run, or None: the closest approach, then bisection to 1 us."""
    m = sat.mobility
    speed2 = sum(v * v for v in m.v)
    t_star = -sum((p - q) * v for p, q, v in zip(m.p0, point, m.v)) / speed2 if speed2 else 0.0
    if not coverage.covers(m.at(t_star), point):
        return None

    def edge(inside, outside):
        while abs(outside - inside) > 1e-6:
            mid = (inside + outside) / 2
            if coverage.covers(m.at(mid), point):
                inside = mid
            else:
                outside = mid
        return inside
    t_in, t_out = edge(t_star, t_star - 60.0), edge(t_star, t_star + 60.0)
    if t_out < 0 or t_in > run.duration:
        return None
    return max(t_in, 0.0), min(t_out, run.duration)


def satellite_timeline(run, point, coverage, carrier):
    """(longest time without any satellite covering the point, shortest overlap between
    consecutive satellites) over the run, for the satellites supporting carrier."""
    spans = sorted(iv for c in run.cells.values() if c.id in run.ntn_ids and run.cell_supports(c, carrier)
                   for iv in [sat_intervals(run, c, point, coverage)] if iv)
    if not spans:
        return run.duration, None
    gap, overlap, reach = spans[0][0], None, spans[0][1]
    for a, b in spans[1:]:
        if a > reach:
            gap = max(gap, a - reach)
        else:
            overlap = min(overlap, reach - a) if overlap is not None else reach - a
        reach = max(reach, b)
    return max(gap, run.duration - reach), overlap


def check_satellite_edge(run):
    """The satellites cover TN2's satellite-side edge and the zone beyond it, every instant."""
    lines, ok = [], True
    ue = next(iter(run.ues.values()))
    coverage, z = ue.coverage, ue.mobility.p0[2]
    track = satellite_track(run)
    if track is None:
        return False, ["the satellites do not share one ground track along y"]
    tn2 = min((run.cells[i] for i in run.tn_ids), key=lambda c: abs(c.mobility.p0[0] - track))
    x2, y0, h2 = tn2.mobility.p0
    r2 = math.sqrt(EXPECTED_TN_RADIUS ** 2 - (h2 - z) ** 2)
    side = 1.0 if track > x2 else -1.0
    carriers = sorted({u.carrier for u in run.ues.values()}, key=run.cc_name)
    worst_gap, worst_overlap = 0.0, None
    for dy in (-150.0, 0.0, 150.0):
        edge = x2 + side * math.sqrt(r2 * r2 - dy * dy)
        for d in (1.0, 50.0, 100.0, 300.0, 1000.0, 3000.0):
            for cc in carriers:
                gap, overlap = satellite_timeline(run, (edge + side * d, y0 + dy, z), coverage, cc)
                worst_gap = max(worst_gap, gap)
                if overlap is not None:
                    worst_overlap = overlap if worst_overlap is None else min(worst_overlap, overlap)
    if worst_gap > 0:
        ok = False
    lines.append(f"beyond TN2's satellite-side edge (1 m to 3 km, y = {y0 / 1e3:g} km +-150 m), every slice carrier: "
                 f"longest time without a satellite {worst_gap:.6f} s; consecutive satellites overlap there at least "
                 f"{worst_overlap if worst_overlap is not None else 0:.3f} s")
    # how far TN2's coverage reaches into the always-covered zone (along y0)
    edge = x2 + side * r2
    inside = 0.0
    while inside < r2 and satellite_timeline(run, (edge - side * (inside + 1.0), y0, z), coverage, carriers[0])[0] == 0:
        inside += 1.0
    lines.append(f"TN2's coverage reaches {inside:.0f} m into the zone where a satellite is always present "
                 f"(TN2 edge at x = {edge / 1e3:.4f} km)")
    for d in (100.0, 300.0, 1000.0):
        gap, _ = satellite_timeline(run, (edge - side * d, y0, z), coverage, carriers[0])
        lines.append(f"  {d:g} m inside TN2's edge: no satellite for {gap:.2f} s of the run at most at a stretch")
    return ok, lines


def check_tn_to_ntn(run, entering):
    lines, ok, exercised = [], True, 0
    for ue in run.ues.values():
        all_crossings = run.tn_crossings(ue)
        crossings = [c for c in all_crossings if c[1] == ("entry" if entering else "exit")]
        handovers = run.handovers(ue.name)
        for t_edge, _, tn in crossings:
            exercised += 1
            # a crossing inside another terrestrial cell's coverage (the TN1-TN2 overlap)
            # is not a TN-NTN edge: the UE stays under terrestrial coverage
            other = run.tn_covering(ue, t_edge - CROSSING_STEP if entering else t_edge) - {tn}
            if other and entering:
                lines.append(f"{ue.name}: entered cell {tn} at {t_edge:.3f} s inside cell(s) {sorted(other)} "
                             f"(TN-TN overlap: the signals decide when it changes cell)")
                continue
            if other:
                # leaving a terrestrial cell inside another: it must be on that one by then
                t_check = t_edge + run.grace
                cell = run.serving_at(ue.name, t_check)
                moved = [h for h in handovers if h[1] == tn and h[2] in other and h[0] <= t_check]
                if cell not in other:
                    ok = False
                    lines.append(f"{ue.name}: left cell {tn} at {t_edge:.3f} s inside cell(s) {sorted(other)}, but "
                                 f"is on cell {cell} at {t_check:.3f} s")
                elif moved:
                    t_ho = moved[-1][0]
                    d = math.dist(ue.mobility.at(t_ho), run.cells[tn].mobility.at(t_ho)) / 1e3
                    lines.append(f"{ue.name}: left cell {tn} at {t_edge:.3f} s inside cell {cell}; TN->TN handover "
                                 f"{tn}->{moved[-1][2]} completed at {t_ho:.3f} s ({t_ho - t_edge:+.3f} s, {d:.3f} km "
                                 f"from cell {tn})")
                else:
                    lines.append(f"{ue.name}: left cell {tn} at {t_edge:.3f} s inside cell {cell}, already served by it")
                continue
            if entering:
                # the first NTN->TN handover into this cell while the UE is inside it
                t_leave = min([t for t, kind, cell in all_crossings if kind == "exit" and cell == tn and t > t_edge],
                              default=run.duration)
                matches = [h for h in handovers if h[2] == tn and run.kind(h[1]) == "NTN" and t_edge - 1e-9 <= h[0] <= t_leave + run.grace]
            else:
                # the TN->NTN handover from this cell nearest to the exit; it may precede the
                # exit if a satellite became the better cell first
                matches = sorted((h for h in handovers if h[1] == tn and run.kind(h[2]) == "NTN"
                                  and t_edge - EARLY_EXIT_LIMIT <= h[0] <= t_edge + run.grace),
                                 key=lambda h: abs(h[0] - t_edge))[:1]
            if not matches:
                ok = False
                lines.append(f"{ue.name}: {'entered' if entering else 'left'} cell {tn} coverage at {t_edge:.3f} s, "
                             f"but no {'NTN->TN' if entering else 'TN->NTN'} handover followed")
                continue
            t_ho, src, dst, detached = matches[0]
            lag = t_ho - t_edge
            pos = ue.mobility.at(t_ho)
            d = math.dist(pos, run.cells[tn].mobility.at(t_ho)) / 1e3
            lines.append(f"{ue.name}: {'entered' if entering else 'left'} cell {tn} at {t_edge:.3f} s; handover "
                         f"{src}->{dst} completed at {t_ho:.3f} s ({lag:+.3f} s, {d:.3f} km from cell {tn}"
                         + (f", detached {detached * 1e3:.0f} ms" if detached else "") + ")")
    if not exercised:
        return None, ["no UE crosses a terrestrial coverage edge in this configuration"]
    return ok, lines


def check_ntn_to_ntn(run):
    lines, ok, count, ues = [], True, 0, set()
    late, stale = [], []
    for ue in run.ues.values():
        for t_ho, src, dst, _ in run.handovers(ue.name):
            if run.kind(src) == "NTN" and run.kind(dst) == "NTN":
                count += 1
                ues.add(ue.name)
                # servingCell records the completion; the target was chosen one handover
                # latency earlier, on the latest beacon measurement of each cell, which
                # can be up to one beacon interval old
                t_decision = t_ho - run.handover_latency
                if dst in run.eligible(ue, t_decision):
                    if dst not in run.eligible(ue, t_ho):
                        late.append((ue.name, dst, t_decision, t_ho))
                    continue
                steps = int(run.beacon_interval / CROSSING_STEP)
                last_covered = next((t_decision - k * CROSSING_STEP for k in range(1, steps + 1)
                                     if dst in run.eligible(ue, t_decision - k * CROSSING_STEP)), None)
                if last_covered is None:
                    ok = False
                    lines.append(f"{ue.name}: chose satellite cell {dst} at {t_decision:.3f} s, which had not covered it "
                                 f"within the last beacon interval ({run.beacon_interval:g} s)")
                else:
                    stale.append((ue.name, dst, t_decision, last_covered))
    if count == 0:
        ok = False
    lines.append(f"{count} NTN->NTN handovers by {len(ues)} UEs, each to a satellite covering the UE at the decision "
                 f"or within the beacon interval before it")
    for name, dst, t_decision, last_covered in stale:
        lines.append(f"{name}: satellite cell {dst} chosen at {t_decision:.3f} s on a beacon measurement from before it "
                     f"left the UE's coverage at {last_covered:.3f} s (stale measurement)")
    # the satellite counterpart of check 1: service from a satellite that has left the
    # UE's coverage must end by the next beacon of that satellite
    worst, worst_case, total = 0.0, None, 0.0
    for ue in run.ues.values():
        for start, end, cell in run.intervals(ue.name):
            if cell not in run.ntn_ids:
                continue
            sat = run.cells[cell].mobility
            outside_since = None
            steps = int((end - start) / (CROSSING_STEP * 10))
            for i in range(steps + 1):
                t = start + i * CROSSING_STEP * 10
                if not ue.coverage.covers(sat.at(t), ue.mobility.at(t)):
                    if outside_since is None:
                        outside_since = t
                    if t - outside_since > worst:
                        worst, worst_case = t - outside_since, (ue.name, cell, outside_since)
                elif outside_since is not None:
                    total += t - outside_since
                    outside_since = None
            if outside_since is not None:
                total += end - outside_since
    if worst > run.grace:
        ok = False
    for name, dst, t_decision, t_ho in late:
        lines.append(f"{name}: satellite cell {dst} chosen at {t_decision:.3f} s left the UE's coverage before the "
                     f"handover completed at {t_ho:.3f} s (a {run.handover_latency * 1e3:.0f} ms handover)")
    lines.append(f"service from a satellite outside the UE's coverage: {total:.2f} s in all, longest "
                 f"{worst:.3f} s" + (f" ({worst_case[0]} on cell {worst_case[1]} from {worst_case[2]:.3f} s)" if worst_case else "")
                 + f" (allowed: one beacon interval + handover latency, {run.grace:.2f} s)")
    return ok, lines


def check_carriers(run, records):
    """Carrier preservation only; application continuity is check 11."""
    lines, ok = [], True
    p = run.params
    # static slice-to-carrier mapping: one NR carrier per UE, the slice's
    for ue in run.ues.values():
        n = int(to_number(p[(ue.name + ".cellularNic", "numNrCarriers")]))
        if n != 1 or ue.carrier != SLICE_CARRIER[ue.slice]:
            ok = False
            lines.append(f"{ue.name}: {n} NR carriers, carrier {ue.carrier}")
    for slice_name, cc in SLICE_CARRIER.items():
        count = sum(u.slice == slice_name for u in run.ues.values())
        lines.append(f"{count} {slice_name} UEs, each with a single NR carrier: {run.cc_name(cc)} "
                     f"({run.cc_frequency[cc] * 1e3:g} MHz)")
    # every gNodeB supports both carriers
    for cell in run.cells.values():
        if sorted(run.cc_frequency[c] for c in cell.carriers) != sorted(run.cc_frequency.values()):
            ok = False
            lines.append(f"{cell.name}: carriers {cell.carriers}")
    lines.append(f"all {len(run.cells)} gNodeBs support {', '.join(sorted(run.cc_name(c) for c in run.cc_frequency))}")
    # every serving interval is on a cell supporting the UE's carrier
    unsupported = sum(1 for ue in run.ues.values() for _, _, cell in run.intervals(ue.name)
                      if cell != NODEID_NONE and not run.supports(run.cells[cell], ue))
    if unsupported:
        ok = False
        lines.append(f"{unsupported} serving intervals on a cell without the UE's carrier")
    # per handover: the carrier before and after
    changed = [r for r in records if r["carrier_before"] != r["carrier_after"] or not r["carrier_preserved"]]
    if changed:
        ok = False
        for r in changed[:5]:
            lines.append(f"{r['ue']} at {r['t_complete_s']} s: {r['carrier_before']} -> {r['carrier_after']}, "
                         f"target supports it: {r['target_supports_carrier']}")
    evidence = sum(r["carrier_after_evidence"] == "dl_frame" for r in records)
    lines.append(f"{len(records) - len(changed)}/{len(records)} handovers kept the UE's carrier (CC before = CC after, "
                 f"supported by source and target); {evidence} with a DL frame received on it from the target")
    return ok, lines


def check_app_continuity(run, records):
    """Application-level reception around the handovers, separate from carrier preservation.

    eMBB (CBR every 1 ms): the application must receive packets again after every
    handover whose target serves the UE for at least 1 s. mMTC traffic is sporadic, so
    its gaps reflect the bursts as much as the handovers: reported, not checked."""
    lines, ok = [], True
    for slice_name in sorted({r["slice"] for r in records}):
        recs = [r for r in records if r["slice"] == slice_name]
        gaps = sorted(r["app_gap_s"] for r in recs if r["app_gap_s"] != "")
        if slice_name == "ueEmbb":
            # the CBR traffic starts at 1 s
            served = [r for r in recs if r["t_complete_s"] >= 1.0 and r["target_interval_s"] >= 1.0]
            silent = [r for r in served if r["app_packets_in_target"] == 0]
            if silent:
                ok = False
                lines.append(f"eMBB application received nothing after {len(silent)} handovers: "
                             f"{[(r['ue'], r['category'], r['t_complete_s']) for r in silent[:5]]}")
            # stalls: the application receives nothing for 1 s or more while DL frames keep
            # arriving on the UE's carrier (the radio link and carrier are fine)
            stalls = [r for r in served if r["app_max_gap_in_target_s"] >= 1.0 and r["phy_frames_in_target"] > 0]
            for r in stalls:
                lines.append(f"stall: {r['ue']} after {r['category']} at {r['t_complete_s']:.2f} s to cell {r['target_cell']}: "
                             f"{r['app_max_gap_in_target_s']:.2f} s without application packets while "
                             f"{r['phy_frames_in_target']} DL frames arrived on {r['carrier_after']} "
                             f"({r['app_packets_in_target']} packets in {r['target_interval_s']:.2f} s)")
            if stalls and ok:
                ok = "WARN"
            lines.append(f"eMBB: {len(served)} handovers followed by at least 1 s of service: {len(served) - len(silent)} "
                         f"resumed application reception, {len(stalls)} with a stall of 1 s or more")
        if gaps:
            by_cat = defaultdict(list)
            for r in recs:
                if r["app_gap_s"] != "":
                    by_cat[r["category"]].append(r["app_gap_s"])
            detail = "; ".join(f"{c} max {max(v) * 1e3:.0f} ms" for c, v in sorted(by_cat.items()))
            lines.append(f"{slice_name}: reception gap around {len(gaps)}/{len(recs)} handovers: median "
                         f"{gaps[len(gaps) // 2] * 1e3:.1f} ms, max {gaps[-1] * 1e3:.1f} ms ({detail})"
                         + ("" if slice_name == "ueEmbb" else " - sporadic traffic, gaps include the idle time between bursts"))
    return ok, lines


def check_candidates(run):
    lines, ok = [], True
    least, least_ue, detached = None, None, {}
    for ue in run.ues.values():
        for t in run.times():
            n = len(run.eligible(ue, t))
            if least is None or n < least:
                least, least_ue = n, (ue.name, t)
        off = sum(end - start for start, end, cell in run.intervals(ue.name) if cell == NODEID_NONE)
        if off > 0:
            detached[ue.name] = off
    if not least:
        ok = False
    lines.append(f"every UE, every {TIME_STEP * 1e3:g} ms of the {run.duration:g} s run: at least {least} eligible cell(s) on its carrier"
                 f" (minimum at {least_ue[0]}, {least_ue[1]:.2f} s)")
    # servingCell records completed cell changes; the handover execution itself
    # (handoverLatency) is not a separate state in it
    if detached:
        worst = max(detached, key=detached.get)
        lines.append(f"servingCell recorded a detached state for {len(detached)} UEs, longest total "
                     f"{detached[worst] * 1e3:.0f} ms ({worst})")
    else:
        lines.append("servingCell never recorded a detached state (radio link loss) for any UE")
    return ok, lines


def check_mobile_crossings(run):
    lines, ok = [], True
    mobile = [u for u in run.ues.values() if u.mobility.moving]
    if not mobile:
        return None, ["no mobile UE in this configuration"]
    by_class = defaultdict(list)
    for ue in mobile:
        crossings = run.tn_crossings(ue)
        by_class[(ue.slice, ue.mobility.speed)].append(len(crossings))
        if not crossings:
            ok = False
            lines.append(f"{ue.name} ({ue.mobility.speed:g} m/s) never crosses a terrestrial coverage edge in "
                         f"{run.duration:g} s (starts {ue.mobility.p0[0] / 1e3:.3f} km)")
    for (slice_name, speed), counts in sorted(by_class.items()):
        lines.append(f"{len(counts)} mobile {slice_name} UEs at {speed:g} m/s: {sum(c > 0 for c in counts)} cross an edge "
                     f"({sum(counts)} crossings, {sum(c > 1 for c in counts)} UEs crossing more than once)")
    return ok, lines


def check_categories(run, expected=CATEGORIES):
    lines, ok = [], True
    counts, ues = defaultdict(int), defaultdict(set)
    for ue in run.ues.values():
        for _, src, dst, _ in run.handovers(ue.name):
            category = f"{run.kind(src)}->{run.kind(dst)}"
            counts[category] += 1
            ues[category].add(ue.name)
    for category in CATEGORIES:
        wanted = category in expected
        if (counts[category] == 0) == wanted:
            ok = False
        lines.append(f"{category:9s} observed {counts[category]:4d} times, by {len(ues[category])} UEs"
                     + ("" if wanted else " (must not occur in this configuration)"))
    for category in sorted(set(counts) - set(CATEGORIES)):
        ok = False
        lines.append(f"{category:9s} observed {counts[category]:4d} times (unexpected)")
    # serving-cell sequences of the UEs that are served by more than one terrestrial cell
    tn_label = {cell_id: f"TN{n}" for n, cell_id in
                enumerate(sorted(run.tn_ids, key=lambda i: run.cells[i].mobility.p0[0]), start=1)}
    for ue in run.ues.values():
        attached = [int(v) for _, v in run.serving[ue.name] if int(v) != NODEID_NONE]
        if len({c for c in attached if c in run.tn_ids}) > 1:
            labels = []
            for cell in attached:
                label = tn_label.get(cell, "NTN")
                if not labels or labels[-1] != label:
                    labels.append(label)
            lines.append(f"{ue.name}: {' -> '.join(labels)}  (serving cells {attached})")
    return ok, lines


# --------------------------------------------------------------------------

def run_simulations(runs, results):
    os.makedirs(results, exist_ok=True)
    processes = []
    for ini, config, repetition in runs:
        log = os.path.join(results, f"{config}.log")
        command = ["./run", "-u", "Cmdenv", "-f", ini, "-c", config, "-r", str(repetition),
                   f"--result-dir={results}", "--cmdenv-express-mode=true", "--cmdenv-performance-display=false",
                   "--**.param-recording=true"]
        print(f"running {config} (repetition {repetition}) ...", flush=True)
        f = open(log, "w")
        processes.append((config, log, f, subprocess.Popen(command, cwd=SIM_DIR, stdout=f, stderr=subprocess.STDOUT)))
    for config, log, f, process in processes:
        status = process.wait()
        f.close()
        if status != 0:
            sys.exit(f"{config} failed (exit {status}), see {log}")


TRAFFIC = {
    # UE vector: (server, sender type, destination parameter, receiver type)
    "ueEmbb": ("serverOne", "CbrSender", "destAddress", "CbrReceiver"),
    "ueMmtc": ("serverMmtc", "UdpBasicBurst", "destAddresses", "UdpSink"),
}


def check_traffic_mapping(run):
    """One sender per UE, addressed to it, on the port its receiver listens on; unique
    local ports at each server; and every UE's application receives traffic."""
    p = run.params

    def get(module, name):
        value = p.get((module, name))
        if value is None:
            return None
        value = to_string(value)
        # recorded types are fully qualified (simu5g.apps.cbr.CbrSender)
        return value.split(".")[-1] if name == "typename" else value

    lines, ok = [], True
    for prefix, (server, sender_type, dest_par, receiver_type) in TRAFFIC.items():
        ues = sorted((u for u in run.ues if u.startswith(prefix + "[")), key=lambda u: int(u[u.index("[") + 1:-1]))
        num_apps = int(to_number(get(server, "numApps") or "0"))
        errors, ports = [], defaultdict(list)
        if num_apps != len(ues):
            errors.append(f"{server}.numApps = {num_apps}, {len(ues)} {prefix} UEs")
        for i, ue in enumerate(ues[:num_apps]):
            app = f"{server}.app[{i}]"
            if get(app, "typename") not in (None, sender_type):
                errors.append(f"{app} is {get(app, 'typename')}, not {sender_type}")
            if get(app, dest_par) != ue:
                errors.append(f"{app}.{dest_par} = {get(app, dest_par)!r}, not {ue!r}")
            if get(ue, "numApps") != "1" or get(ue + ".app[0]", "typename") not in (None, receiver_type):
                errors.append(f"{ue}: numApps {get(ue, 'numApps')}, app[0] {get(ue + '.app[0]', 'typename')}")
            if get(app, "destPort") != get(ue + ".app[0]", "localPort"):
                errors.append(f"{app}.destPort {get(app, 'destPort')} != {ue}.app[0].localPort "
                              f"{get(ue + '.app[0]', 'localPort')}")
            local = get(app, "localPort")
            if local not in (None, "-1"):
                ports[local].append(app)
        duplicates = {port: apps for port, apps in ports.items() if len(apps) > 1}
        if duplicates:
            errors.append(f"duplicate local ports at {server}: {dict(list(duplicates.items())[:3])}")
        silent = [ue for ue in ues if not run.app_rx.get(ue)]
        if silent:
            errors.append(f"{len(silent)} UEs received no application packet: {silent[:5]}")
        if errors:
            ok = False
            lines += [f"{prefix}: {e}" for e in errors[:8]]
        else:
            port_note = (f"unique local ports {min(ports, key=int)}-{max(ports, key=int)}" if ports
                         else "ephemeral local ports")
            lines.append(f"{prefix}: {len(ues)} UEs, {server}.app[i] ({sender_type}) -> {prefix}[i].app[0] "
                         f"({receiver_type}) on port {get(server + '.app[0]', 'destPort')}, {port_note}; "
                         f"every UE received traffic")
    return ok, lines


def check_carrier_statistics(run):
    """The gNodeBs' per-carrier MAC statistics count every UE on its slice carrier only:
    in every 100 ms interval after the first second, the UEs with a DL connection summed
    over all cells, per carrier, are at most the slice's UEs (plus a margin for a UE
    briefly held by two cells around a handover); and data is acknowledged on each
    carrier. No lower bound: the DL bearers are created on demand, so a UE has a DL
    connection in a cell only from its first DL packet there until the cell releases
    it, and a sporadic mMTC UE often has none in its new cell after a handover."""
    lines, ok = [], True
    slices = {"ueEmbb": 3900, "ueMmtc": 2595}
    names = {f"{s}_{mhz}MHz:vector" for mhz in slices.values() for s in ("dlConnectedUes", "dlAckedBytes")}
    vectors = parse_vec(run.vec, names)
    if not vectors:
        return False, ["no per-carrier MAC statistics recorded (dlConnectedUes_<MHz>MHz)"]
    for slice_name, mhz in slices.items():
        n = sum(u.slice == slice_name for u in run.ues.values())
        per_interval, acked = defaultdict(float), 0.0
        for (mod, name), samples in vectors.items():
            if name == f"dlConnectedUes_{mhz}MHz:vector":
                for t, v in samples:
                    if t > 1.0:
                        per_interval[round(t, 3)] += v
            elif name == f"dlAckedBytes_{mhz}MHz:vector":
                acked += sum(v for _, v in samples)
        if not per_interval:
            ok = False
            lines.append(f"{mhz} MHz: no samples")
            continue
        top, mean = max(per_interval.values()), sum(per_interval.values()) / len(per_interval)
        margin = max(1.0, 0.1 * n)
        if top > n + margin or acked <= 0:
            ok = False
        lines.append(f"{mhz} MHz ({slice_name}, {n} UEs): connected UEs summed over the cells per 100 ms "
                     f"interval: mean {mean:.2f}, max {top:.2f}; {acked / 1e6:.2f} MB acknowledged")
    return ok, lines


def main():
    parser = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    parser.add_argument("--run", action="store_true", help="run the simulations before checking")
    parser.add_argument("--results", default=DEFAULT_RESULTS, help="result directory (default: %(default)s)")
    parser.add_argument("--repetition", type=int, default=0,
                        help="repetition (seed) of Validate_Coverage / the 64-UE experiments to check")
    parser.add_argument("--only", nargs="+", metavar="CONFIG", help="check only these configurations")
    parser.add_argument("--legacy", action="store_true",
                        help="Integrated_64UE and Integrated_64UE_HighMobility, all checks")
    parser.add_argument("--stress", action="store_true",
                        help="the stress-test scenarios (Stress_*, Light_*, Timing_LowLow, Harsh_*, SharedCarrier_*, SharedLight_*)")
    args = parser.parse_args()

    report = Report()
    chosen = [r for r in (LEGACY_RUNS if args.legacy else STRESS_RUNS if args.stress else RUNS)
              if not args.only or r[1] in args.only]
    deterministic = {"Validate_Carriers", "Validate_NTN_Handover", "Validate_TN_NTN_Handover"}
    runs = [(ini, config, 0 if config in deterministic else args.repetition) for ini, config, _, _ in chosen]
    if args.run:
        run_simulations(runs, args.results)
    for (ini, config, repetition), (_, _, enabled, categories) in zip(runs, chosen):
        base = os.path.join(args.results, config, str(repetition))
        if not os.path.exists(base + ".sca"):
            sys.exit(f"{base}.sca not found: run with --run")
        run = Run(base + ".sca", base + ".vec")
        records = handover_records(run)
        write_csv(records, base + ".handovers.csv")
        print(f"\n=== {config}, repetition {repetition}: {len(run.ues)} UEs, {len(run.tn_ids)} terrestrial and "
              f"{len(run.ntn_ids)} satellite cells, {run.duration:g} s; per-handover records: {base}.handovers.csv ===")
        checks = [
            (1, "terrestrial coverage radius 2.5 km (configuration and simulated PHY)", check_radius),
            (2, "layout: TN1 and TN2 overlap, TN2 24.4 km from the satellites' track, TN1 out of their reach",
             check_layout),
            (3, "satellites always cover TN2's satellite-side edge and the zone beyond it", check_satellite_edge),
            (4, "TN->NTN handover when leaving terrestrial coverage (TN->TN when leaving TN1 inside TN2)",
             lambda r: check_tn_to_ntn(r, entering=False)),
            (5, "NTN->TN handover when entering terrestrial coverage from satellite-only coverage",
             lambda r: check_tn_to_ntn(r, entering=True)),
            (6, "NTN->NTN handovers driven by the satellite motion", check_ntn_to_ntn),
            (7, "carrier preservation: every UE keeps its slice carrier through every handover",
             lambda r: check_carriers(r, records)),
            (8, "every UE always has an eligible serving-cell candidate", check_candidates),
            (9, "every mobile UE crosses a terrestrial coverage edge within the run", check_mobile_crossings),
            (10, "each expected handover category is observed, and no other",
             lambda r: check_categories(r, categories or CATEGORIES)),
            (11, "application continuity around the handovers (separate from carrier preservation)",
             lambda r: check_app_continuity(r, records)),
            (12, "every UE has its own correctly addressed sender and receiver", check_traffic_mapping),
            (13, "per-carrier MAC statistics count every UE on its slice carrier only", check_carrier_statistics),
        ]
        for number, title, check in checks:
            if number not in enabled:
                continue
            ok, lines = check(run)
            # WARN: a measured defect that the check reports without failing (see check 11)
            status = "N/A" if ok is None else ("WARN" if ok == "WARN" else ("PASS" if ok else "FAIL"))
            report.result(number, title, status, lines)
            report.warned = report.warned or status == "WARN"
    print("\nRESULT:", "FAIL" if report.failed else ("PASS with warnings" if report.warned else "PASS"))
    return 1 if report.failed else 0


if __name__ == "__main__":
    sys.exit(main())
