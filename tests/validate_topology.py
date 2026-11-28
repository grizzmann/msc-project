#!/usr/bin/env python3
"""Validation of the integrated TN-NTN topology (two terrestrial cells, TN1 and
TN2, beside the LEO satellites' path).

The layout: no cell has a hard coverage edge. The terrestrial cells have no
coverage limit and the satellites none but the minimum elevation: which cell
serves a UE, and where a UE changes between cells, follows from the signals.
Each satellite's antenna has the TR 38.811 section 6.4.1 pattern of a
4.4127 deg beam (satelliteBeamwidth, TR 38.821 LEO-600 S-band), pointing to
nadir: -3 dB 23.1 km from the satellite's ground point, a first null at
55 km, sidelobes beyond. Checks 3-6 measure the satellites against a nominal
beam, the UEs within 25.04 km of a satellite's ground point (the TR 38.821
50 km beam, the former hard footprint, -3.57 dB on the pattern): a reference
contour of the checks, not a limit of the model.

Checks, on the parameter values and the serving-cell traces that the
simulation itself recorded:

  1. the terrestrial gNodeBs: cell IDs, power and antenna gain, and no
     coverage limit; how far from them the simulated PHY served UEs;
  2. the layout: TN1 and TN2 4 km apart, TN2 24.4 km from the satellites'
     track; the satellites' 4.4127 deg antenna pattern (-3 dB at 23.1 km), no
     slant-range limit, and the pattern toward TN2 (-3.38 dB) and TN1
     (-4.70 dB) from a satellite passing abeam;
  3. where the satellites' nominal beams reach the UEs' row (at every
     instant, at times), and the stationary satellite-area UEs (2 km or more
     beyond TN2) are within a satellite's nominal beam on their carrier at
     every instant of the run; the weakest pattern of their strongest
     satellite, reported;
  4. TN -> NTN handovers go to a satellite that reaches the UE (the minimum
     elevation) at the decision or, the measurement being the latest beacon,
     within one beacon interval before it; the targets against their nominal
     beams and their pattern toward the UE, reported;
  5. a UE on a satellite that no satellite reaches any more moves on (to a
     terrestrial cell) within one beacon interval + handover latency, and is
     not left detached; the NTN -> TN handovers, and the time UEs on a
     satellite were outside every satellite's nominal beam, reported;
  6. the satellite motion produces NTN -> NTN handovers, each to a satellite
     covering the UE at the decision or, the measurement being the latest
     beacon, within one beacon interval before it; the targets against their
     nominal beams, and the service from a satellite outside its own nominal
     beam, reported;
  7. carrier preservation: every UE has a single NR carrier, its slice's, every
     gNodeB supports both, and every handover keeps it (carrier before = after,
     recorded per handover in <run>.handovers.csv, see analysis/);
  8. every UE has at least one physically eligible serving-cell candidate on
     its carrier at every instant of the run;
  9. every mobile UE passes the line its trajectory is laid out to cross: the
     TN1-TN2 equal-distance line or x = 53.1 km (TN2's edge under the former
     2.5 km limit, around which the 64-UE population's mobile UEs start);
 10. each required handover category (of TN->TN, TN->NTN, NTN->TN, NTN->NTN)
     is observed in the serving-cell traces, and none that is not allowed;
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
maxSatelliteSlantDistance (not set: no limit); any other base station when the
3D distance is at most terrestrialMaxDistance (not set: no limit). The
satellite pattern is that of NtnChannelModel::satelliteBeamGain(), from the
nadir angle (ntnGeometry). All their inputs are read from the recorded
parameters of the UE's own channel model.

Usage, from anywhere (OMNeT++ environment set up, see the README):

  python3 tests/validate_topology.py --run      # run the simulations first
  python3 tests/validate_topology.py            # reuse existing results

The simulations are the validation configurations of omnetpp.ini, one
repetition each, with the checks that apply to each:

  Validate_Carriers         4 stationary UEs (TN2, satellite-only zone)  1, 6, 7, 8, 12, 13
  Validate_Coverage         Integrated_64UE (71 UEs)       all (repetition 0,
                                                           --repetition N for others)
  Validate_NTN_Handover     4 stationary UEs, satellite-only zone  6-8, 10 (NTN->NTN; TN2
                                                           fallbacks allowed), 11-13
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
# the validation configurations (omnetpp.ini, one repetition each), the checks
# that apply to each, and the handover categories (check 10) that must occur and
# that may occur (the others must not)
# the 64-UE population has no UE near the TN1-TN2 boundary: no TN->TN there
NO_TN_TN = ("TN->NTN", "NTN->TN", "NTN->NTN")
CATEGORIES = ("TN->TN", "TN->NTN", "NTN->TN", "NTN->NTN")
RUNS = [
    ("omnetpp.ini", "Validate_Carriers", {1, 6, 7, 8, 12, 13}, None, None),
    ("omnetpp.ini", "Validate_Coverage", ALL_CHECKS, NO_TN_TN, NO_TN_TN),
    # at 53.2 km, 2.6 km from TN2 (no range limit), a UE can also fall back to TN2
    ("omnetpp.ini", "Validate_NTN_Handover", {6, 7, 8, 10, 11, 12, 13}, ("NTN->NTN",), NO_TN_TN),
    ("omnetpp.ini", "Validate_TN_NTN_Handover", {1, 4, 5, 6, 7, 8, 9, 10, 11, 12, 13}, CATEGORIES, CATEGORIES),
]
# --legacy: two 64-UE experiments, all checks
LEGACY_RUNS = [
    ("omnetpp.ini", "Integrated_64UE", ALL_CHECKS, NO_TN_TN, NO_TN_TN),
    ("omnetpp.ini", "Integrated_64UE_HighMobility", ALL_CHECKS, NO_TN_TN, NO_TN_TN),
]
# --stress: the stress-test scenarios (omnetpp.ini, 81 UEs: the train and three stationary groups TN1 -> TN2 -> NTN -> TN2), all checks
STRESS_RUNS = [
    ("omnetpp.ini", config, ALL_CHECKS, CATEGORIES, CATEGORIES)
    for config in ("Stress_LowLow", "Stress_mMtcHigh", "Stress_eMbbHigh", "Stress_BothHigh",
                   "Light_LowLow", "Light_mMtcHigh", "Light_eMbbHigh", "Timing_LowLow",
                   "Harsh_LowLow", "Harsh_mMtcHigh", "Harsh_eMbbHigh", "Harsh_BothHigh")
] + [
    # both slices on one carrier: checks 7 and 13 (slice-to-carrier mapping) do not apply
    ("omnetpp.ini", config, ALL_CHECKS - {7, 13}, CATEGORIES, CATEGORIES)
    for config in ("SharedCarrier_LowLow", "SharedCarrier_mMtcHigh", "SharedCarrier_eMbbHigh", "SharedCarrier_BothHigh",
                   "SharedLight_LowLow", "SharedLight_mMtcHigh", "SharedLight_eMbbHigh")
]

EXPECTED_TN_TX_POWER = 28.92      # dBm per resource block (46 dBm total over 51 RBs)
EXPECTED_TN_ANTENNA_GAIN = 18.0   # dBi
EXPECTED_TN_IDS = {"groundBSWest": 22, "groundBSOne": 1}   # TN1, TN2 (west to east)
EXPECTED_TN_SPACING = 4000.0      # m, TN1 to TN2
EXPECTED_TN2_TO_TRACK = 24400.0   # m, TN2 to the satellites' ground track
EXPECTED_BEAMWIDTH = 4.4127       # deg, satelliteBeamwidth: TR 38.821 Table 6.1.1.1-1, LEO-600 S-band
EXPECTED_HALF_POWER_RADIUS = 23118.0   # m, ground radius of the pattern's -3 dB contour (to 10 m)
EXPECTED_TN2_BEAM_GAIN = -3.38    # dB, the pattern toward TN2 from a satellite passing abeam (24.4 km)
EXPECTED_TN1_BEAM_GAIN = -4.70    # dB, toward TN1 (28.4 km)
NOMINAL_BEAM_RADIUS = 25040.0     # m: the TR 38.821 50 km beam (the former hard footprint, 600.57 km slant
                                  # range from 600 km), -3.57 dB on the pattern; a reference contour of
                                  # checks 3-6, not a limit of the model
SATELLITE_AREA_OFFSET = 2000.0    # m: stationary UEs this far or farther beyond TN2 are the satellite-area groups
LAYOUT_LINE_X = 53100.0           # m: the 64-UE population's mobile UEs start around this line (TN2's edge
                                  # under the former 2.5 km terrestrial limit) and pass it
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


def covers(run, ue, cell_id, t):
    """Whether cell cell_id reaches the UE at t on the UE's carrier (NtnChannelModel's predicate)."""
    cell = run.cells[cell_id]
    return run.supports(cell, ue) and ue.coverage.covers(cell.mobility.at(t), ue.mobility.at(t))


def samples(start, end, step):
    """start, start + step, ... up to end (both included)."""
    n = int((end - start) / step)
    return [start + i * step for i in range(n + 1)] + ([end] if start + n * step < end else [])


def check_terrestrial(run):
    """The terrestrial cells: cell IDs, power, antenna gain and no coverage limit (the
    configuration, on the gNodeB and on every UE), and how far from them the simulated
    PHY served UEs."""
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
            limit = to_number(p[(cm, "terrestrialMaxDistance")])
            gain = to_number(p[(cm, "antennGainEnB")])
            if limit >= 0 or gain != EXPECTED_TN_ANTENNA_GAIN:
                ok = False
                lines.append(f"{cm}: terrestrialMaxDistance {limit} m, antennGainEnB {gain} dBi")
        power = to_number(p[(c.name + ".cellularNic.phy", "eNodeBTxPower")])
        if power != EXPECTED_TN_TX_POWER:
            ok = False
            lines.append(f"{c.name}: eNodeBTxPower {power} dBm")
        x, y, z = c.mobility.p0
        lines.append(f"{c.name} (cell {c.id}) at ({x / 1e3:g}, {y / 1e3:g}) km, {z:g} m: no coverage limit, "
                     f"{power:g} dBm per RB, {EXPECTED_TN_ANTENNA_GAIN:g} dBi, carriers {len(c.carriers)}")
    limited = [ue.name for ue in run.ues.values() if ue.coverage.terrestrial_max >= 0]
    if limited:
        ok = False
        lines.append(f"{len(limited)} UEs with a terrestrial coverage limit: {limited[:5]}")
    # the simulated PHY: the farthest service from each terrestrial cell (informational)
    farthest, served = defaultdict(float), 0
    for ue in run.ues.values():
        for start, end, cell in run.intervals(ue.name):
            if cell not in run.tn_ids:
                continue
            served += 1
            bs = run.cells[cell].mobility
            for t in samples(start, end, 0.1):
                farthest[cell] = max(farthest[cell], math.dist(bs.at(t), ue.mobility.at(t)))
    lines.append(f"simulated PHY: {served} terrestrial serving intervals; farthest service "
                 + ", ".join(f"{c.name} {farthest[c.id] / 1e3:.2f} km" for c in tn_cells if c.id in farthest))
    return ok, lines


def satellite_track(run):
    """x of the satellites' common ground track (they fly along y), or None."""
    sats = [run.cells[i].mobility for i in run.ntn_ids]
    xs = {round(m.p0[0], 3) for m in sats}
    if len(xs) != 1 or any(abs(m.v[0]) > 1e-9 for m in sats):
        return None
    return xs.pop()


class NominalBeam:
    """A cell's nominal beam: the model's coverage predicate (coverage.covers()) and, for a
    satellite, a UE within NOMINAL_BEAM_RADIUS of the satellite's ground point. A reference
    contour of these checks, not a limit of the model."""

    def __init__(self, coverage):
        self.coverage = coverage

    def covers(self, bs, ue):
        if not self.coverage.covers(bs, ue):
            return False
        return not self.coverage.is_ntn(bs) or math.hypot(ue[0] - bs[0], ue[1] - bs[1]) <= NOMINAL_BEAM_RADIUS


def in_beam(run, ue, cell_id, t):
    """Whether the UE is within cell cell_id's nominal beam at t, on the UE's carrier."""
    cell = run.cells[cell_id]
    return run.supports(cell, ue) and NominalBeam(ue.coverage).covers(cell.mobility.at(t), ue.mobility.at(t))


def beam_gain(run, ue, cell_id, t):
    """The satellite antenna pattern of cell cell_id toward the UE at t, dB relative to the bore sight."""
    return ue.coverage.beam_gain(run.cells[cell_id].mobility.at(t), ue.mobility.at(t))


def gain_range(gains):
    return f"{min(gains):.1f} to {max(gains):.1f} dB" if gains else "-"


def beam_radius(run, inside):
    """The ground distance from a satellite's ground point up to which inside(gain in dB)
    holds for a UE at the UEs' height, to 1 cm (the pattern falls from the bore sight to
    its first null: search there)."""
    ue = next(iter(run.ues.values()))
    sat = run.cells[min(run.ntn_ids)].mobility.p0
    z = ue.mobility.p0[2]

    def holds(d):
        return inside(ue.coverage.beam_gain(sat, (sat[0] + d, sat[1], z)))
    lo, hi = 0.0, first_null_radius(run)
    if not holds(lo):
        return 0.0
    while hi - lo > 0.01:
        mid = (lo + hi) / 2
        lo, hi = (mid, hi) if holds(mid) else (lo, mid)
    return lo


def first_null_radius(run):
    """The ground distance from a satellite's ground point to the first null of its
    pattern, to 1 cm: outward in 100 m steps while the gain falls, then bisection."""
    ue = next(iter(run.ues.values()))
    sat = run.cells[min(run.ntn_ids)].mobility.p0
    z = ue.mobility.p0[2]

    def falling(d):
        return ue.coverage.beam_gain(sat, (sat[0] + d + 0.005, sat[1], z)) < ue.coverage.beam_gain(sat, (sat[0] + d, sat[1], z))
    d = 0.0
    while falling(d) and d < 5000e3:
        d += 100.0
    lo, hi = max(d - 100.0, 0.0), d
    while hi - lo > 0.01:
        mid = (lo + hi) / 2
        lo, hi = (mid, hi) if falling(mid) else (lo, mid)
    return lo


def check_layout(run):
    """TN1 and TN2 4 km apart on one line; TN2 24.4 km from the satellites' track; each
    satellite with the TR 38.811 antenna pattern of a 4.4127 deg beam and no hard limit but
    the minimum elevation; the pattern toward TN2 and TN1 from a satellite passing abeam
    (its closest pass)."""
    lines, ok = [], True
    ue = next(iter(run.ues.values()))
    z = ue.mobility.p0[2]
    tn = [run.cells[i] for i in sorted(run.tn_ids, key=lambda i: run.cells[i].mobility.p0[0])]
    if len(tn) != 2:
        return False, [f"{len(tn)} terrestrial cells, expected 2"]
    (x1, y1, _), (x2, y2, _) = tn[0].mobility.p0, tn[1].mobility.p0
    separation = math.hypot(x2 - x1, y2 - y1)
    if abs(separation - EXPECTED_TN_SPACING) > 1.0 or abs(y2 - y1) > 1.0:
        ok = False
    lines.append(f"{tn[0].name} (TN1) at x = {x1 / 1e3:g} km, {tn[1].name} (TN2) at x = {x2 / 1e3:g} km: "
                 f"{separation / 1e3:.3f} km apart along y = {y1 / 1e3:g} km, equal distance at x = "
                 f"{(x1 + x2) / 2e3:.3f} km; no coverage limit, the signals decide which serves")
    track = satellite_track(run)
    if track is None:
        return False, lines + ["the satellites do not share one ground track along y"]
    sats = [run.cells[i] for i in run.ntn_ids]
    altitude = sats[0].mobility.p0[2]
    ys = sorted(c.mobility.p0[1] for c in sats)
    spacings = {round(b - a) for a, b in zip(ys, ys[1:])}
    d1, d2 = abs(track - x1), abs(track - x2)
    if abs(d2 - EXPECTED_TN2_TO_TRACK) > 1.0 or not d1 > d2:
        ok = False
    lines.append(f"{len(sats)} satellites on the track x = {track / 1e3:g} km at {altitude / 1e3:g} km, spaced "
                 f"{sorted(s / 1e3 for s in spacings)} km; TN2 {d2 / 1e3:.3f} km and TN1 {d1 / 1e3:.3f} km from it")
    cov = ue.coverage
    if cov.beam_ka is None or abs(cov.beamwidth - EXPECTED_BEAMWIDTH) > 1e-6:
        return False, lines + [f"satelliteBeamwidth {cov.beamwidth:g} deg, expected {EXPECTED_BEAMWIDTH:g} deg "
                               f"(the TR 38.811 antenna pattern)"]
    if cov.max_slant >= 0:
        ok = False
        lines.append(f"maxSatelliteSlantDistance {cov.max_slant / 1e3:g} km: a hard satellite edge, expected none")
    half_power = beam_radius(run, lambda g: g > 10 * math.log10(0.5))
    null = first_null_radius(run)
    if abs(half_power - EXPECTED_HALF_POWER_RADIUS) > 10.0:
        ok = False
    lines.append(f"satellite antenna pattern of a {cov.beamwidth:g} deg beam (ka {cov.beam_ka:.2f}), nadir-pointing: "
                 f"-3 dB at {half_power / 1e3:.3f} km from the ground point (expected "
                 f"{EXPECTED_HALF_POWER_RADIUS / 1e3:g} km), first null at {null / 1e3:.2f} km, sidelobes beyond; "
                 f"no hard limit but the minimum elevation of {cov.min_elevation:g} deg (maxSatelliteSlantDistance "
                 f"not set)")
    edge = cov.beam_gain((track, 0.0, altitude), (track + NOMINAL_BEAM_RADIUS, 0.0, z))
    lines.append(f"nominal beam of these checks (the TR 38.821 50 km beam): {NOMINAL_BEAM_RADIUS / 1e3:g} km from the "
                 f"ground point, {edge:.2f} dB - a reference contour, not a limit of the model")
    for name, x, y, expected in (("TN2", x2, y2, EXPECTED_TN2_BEAM_GAIN), ("TN1", x1, y1, EXPECTED_TN1_BEAM_GAIN)):
        gain = cov.beam_gain((track, y, altitude), (x, y, z))
        if abs(gain - expected) > 0.01:
            ok = False
        inside = NominalBeam(cov).covers((track, y, altitude), (x, y, z))
        lines.append(f"{name}: {gain:.2f} dB from a satellite passing abeam (expected {expected:g} dB), "
                     f"{'within' if inside else 'outside'} its nominal beam")
    return ok, lines


def sat_intervals(run, sat, point, coverage):
    """[t_in, t_out] during which satellite sat (straight-line motion) covers the point
    (coverage.covers()), clipped to the run, or None: the closest approach, then
    bisection to 1 us."""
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


def best_beam_gain(run, ue):
    """The weakest, over the run (every TIME_STEP), of the strongest satellite pattern
    toward the stationary UE, on its carrier: (gain in dB, time)."""
    sats = [run.cells[s] for s in run.ntn_ids if run.supports(run.cells[s], ue)]
    pos = ue.mobility.p0
    worst, worst_t = None, None
    for t in run.times():
        nearest = min(sats, key=lambda c: math.hypot(c.mobility.at(t)[0] - pos[0], c.mobility.at(t)[1] - pos[1]))
        gain = ue.coverage.beam_gain(nearest.mobility.at(t), pos)
        if worst is None or gain < worst:
            worst, worst_t = gain, t
    return worst, worst_t


def check_satellite_zone(run):
    """Where the satellites' nominal beams reach the UEs' row, at every instant and at
    times, and the stationary satellite-area UEs (SATELLITE_AREA_OFFSET or more beyond TN2)
    are within a satellite's nominal beam on their carrier at every instant of the run;
    the weakest pattern of their strongest satellite."""
    lines, ok = [], True
    ue = next(iter(run.ues.values()))
    beam, z = NominalBeam(ue.coverage), ue.mobility.p0[2]
    track = satellite_track(run)
    if track is None:
        return False, ["the satellites do not share one ground track along y"]
    tn2 = min((run.cells[i] for i in run.tn_ids), key=lambda c: abs(c.mobility.p0[0] - track))
    x2, y0, _ = tn2.mobility.p0
    side = 1.0 if track > x2 else -1.0
    carriers = sorted({u.carrier for u in run.ues.values()}, key=run.cc_name)

    def gap(point, carrier_list=carriers):
        return max(satellite_timeline(run, point, beam, cc)[0] for cc in carrier_list)

    # the zone always within a nominal beam begins between TN2 and the track (to 1 m)
    near, far = x2, track
    if gap((near, y0, z)) == 0:
        always = near
    else:
        while abs(far - near) > 1.0:
            mid = (near + far) / 2
            if gap((mid, y0, z)) == 0:
                far = mid
            else:
                near = mid
        always = far
    reach = track - side * NOMINAL_BEAM_RADIUS
    lines.append(f"along y = {y0 / 1e3:g} km, every slice carrier: a satellite's nominal beam reaches every point from "
                 f"x = {always / 1e3:.3f} km at every instant of the run ({abs(track - always) / 1e3:.2f} km from the "
                 f"track, {abs(always - x2) / 1e3:.2f} km beyond TN2), and from x = {reach / 1e3:.3f} km at times")
    area = [u for u in run.ues.values() if not u.mobility.moving
            and side * (u.mobility.p0[0] - x2) >= SATELLITE_AREA_OFFSET]
    if not area:
        lines.append(f"no stationary UE {SATELLITE_AREA_OFFSET / 1e3:g} km or more beyond TN2")
        return ok, lines
    worst_gap, worst_ue, worst_overlap = 0.0, None, None
    for u in area:
        g, overlap = satellite_timeline(run, u.mobility.p0, NominalBeam(u.coverage), u.carrier)
        if g > worst_gap or worst_ue is None:
            worst_gap, worst_ue = g, u.name
        if overlap is not None:
            worst_overlap = overlap if worst_overlap is None else min(worst_overlap, overlap)
    if worst_gap > 0:
        ok = False
    xs = [u.mobility.p0[0] for u in area]
    lines.append(f"{len(area)} stationary satellite-area UEs (x = {min(xs) / 1e3:.3f}-{max(xs) / 1e3:.3f} km), each on "
                 f"its carrier: longest time outside every satellite's nominal beam {worst_gap:.6f} s ({worst_ue}); "
                 f"consecutive nominal beams overlap there at least "
                 f"{worst_overlap if worst_overlap is not None else 0:.3f} s")
    weakest = min((best_beam_gain(run, u) + (u.name,) for u in area), key=lambda r: r[0])
    lines.append(f"strongest satellite pattern toward them: {weakest[0]:.2f} dB at the weakest instant "
                 f"({weakest[2]}, {weakest[1]:.2f} s), the satellites' beams 0 dB at the bore sight")
    return ok, lines


def target_coverage(run, ue, target, t_complete, reach=covers):
    """How the target satellite of a handover completed at t_complete reached the UE
    (reach(run, ue, cell, t): covers(), the model's predicate, or in_beam(), the nominal
    beam): 'covered' at the decision (one handover latency earlier) and the completion,
    'late' at the decision only, 'stale' only within the beacon interval before the
    decision (the measurement being the latest beacon), None not even then."""
    t_decision = t_complete - run.handover_latency
    if reach(run, ue, target, t_decision):
        return "covered" if reach(run, ue, target, t_complete) else "late"
    steps = int(run.beacon_interval / CROSSING_STEP)
    if any(reach(run, ue, target, t_decision - k * CROSSING_STEP) for k in range(1, steps + 1)):
        return "stale"
    return None


def beam_summary(run, records):
    """The targets of (ue, target, t_complete) handovers against their nominal beams,
    and their patterns toward the UEs at the decision."""
    found = defaultdict(int)
    for ue, dst, t_ho in records:
        found[target_coverage(run, ue, dst, t_ho, in_beam)] += 1
    gains = [beam_gain(run, ue, dst, t_ho - run.handover_latency) for ue, dst, t_ho in records]
    return (f"against the nominal beams: {found['covered']} within it at the decision and the completion, "
            f"{found['late']} at the decision only, {found['stale']} within the beacon interval before the decision, "
            f"{found[None]} outside it; the target's pattern toward the UE at the decision {gain_range(gains)}")


def check_tn_to_ntn(run):
    """TN->NTN handovers go to a satellite that reaches the UE (the model's predicate:
    the minimum elevation). The towers have no coverage limit and the satellites none but
    the minimum elevation: where a UE changes from a tower to a satellite follows from the
    signals; where that is against the satellites' nominal beams, reported."""
    lines, ok = [], True
    found, ues, beam = defaultdict(list), set(), []
    for ue in run.ues.values():
        for t_ho, src, dst, _ in run.handovers(ue.name):
            if run.kind(src) == "TN" and run.kind(dst) == "NTN":
                found[target_coverage(run, ue, dst, t_ho)].append((ue.name, src, dst, t_ho, ue.mobility.at(t_ho)[0]))
                ues.add(ue.name)
                beam.append((ue, dst, t_ho))
    total = sum(len(v) for v in found.values())
    if not total:
        return None, ["no TN->NTN handover in this configuration"]
    if found[None]:
        ok = False
        for name, src, dst, t_ho, _ in found[None][:5]:
            lines.append(f"{name}: TN {src} -> satellite {dst} completed at {t_ho:.3f} s, which had not reached the UE "
                         f"within the beacon interval before the decision")
    xs = [r[4] for v in found.values() for r in v]
    lines.append(f"{total} TN->NTN handovers by {len(ues)} UEs at x = {min(xs) / 1e3:.3f}-{max(xs) / 1e3:.3f} km: "
                 f"{len(found['covered'])} to a satellite reaching the UE at the decision and the completion, "
                 f"{len(found['late'])} at the decision only, {len(found['stale'])} on a beacon from within the "
                 f"beacon interval before the decision, {len(found[None])} to a satellite out of reach")
    for name, src, dst, t_ho, _ in found["late"][:5]:
        lines.append(f"{name}: satellite {dst} chosen at {t_ho - run.handover_latency:.3f} s left the UE's reach before "
                     f"the handover completed at {t_ho:.3f} s (a {run.handover_latency * 1e3:.0f} ms handover)")
    lines.append(beam_summary(run, beam))
    return ok, lines


def satellite_service(run, reach):
    """Service from a satellite outside reach(run, ue, cell, t), every 10 CROSSING_STEP:
    (total s, longest s, (ue, cell, since) of the longest, weakest pattern in dB)."""
    worst, worst_case, total, weakest = 0.0, None, 0.0, None
    step = CROSSING_STEP * 10
    for ue in run.ues.values():
        for start, end, cell in run.intervals(ue.name):
            if cell not in run.ntn_ids:
                continue
            outside_since = None
            for i in range(int((end - start) / step) + 1):
                t = start + i * step
                if not reach(run, ue, cell, t):
                    if outside_since is None:
                        outside_since = t
                    if t - outside_since > worst:
                        worst, worst_case = t - outside_since, (ue.name, cell, outside_since)
                    gain = beam_gain(run, ue, cell, t)
                    weakest = gain if weakest is None else min(weakest, gain)
                elif outside_since is not None:
                    total += t - outside_since
                    outside_since = None
            if outside_since is not None:
                total += end - outside_since
    return total, worst, worst_case, weakest


def check_ntn_to_tn(run):
    """A UE on a satellite that no satellite reaches any more (the model's predicate) moves
    on within one beacon interval + handover latency, to a terrestrial cell (or a satellite
    that came into reach), and is not left detached; the NTN->TN handovers, and the
    service from a satellite outside every satellite's nominal beam, reported."""
    lines, ok = [], True
    step = CROSSING_STEP * 10
    count, xs, gains = 0, [], []
    stretches, worst, worst_case, nexts, detached = 0, 0.0, None, defaultdict(int), []
    beam_stretches, beam_total, beam_nexts = 0, 0.0, defaultdict(int)
    for ue in run.ues.values():
        for t_ho, src, dst, _ in run.handovers(ue.name):
            if run.kind(src) == "NTN" and run.kind(dst) == "TN":
                count += 1
                xs.append(ue.mobility.at(t_ho)[0])
                gains.append(beam_gain(run, ue, src, t_ho - run.handover_latency))
        sats = [s for s in run.ntn_ids if run.supports(run.cells[s], ue)]
        intervals = run.intervals(ue.name)
        for i, (start, end, cell) in enumerate(intervals):
            if cell not in run.ntn_ids:
                continue
            since, beam_since = None, None
            for t in samples(start, end, step):
                if not (in_beam(run, ue, cell, t) or any(in_beam(run, ue, s, t) for s in sats)):
                    if beam_since is None:
                        beam_since, beam_stretches = t, beam_stretches + 1
                elif beam_since is not None:
                    beam_total += t - beam_since
                    beam_since = None
                if covers(run, ue, cell, t) or any(covers(run, ue, s, t) for s in sats):
                    since = None
                    continue
                if since is None:
                    since, stretches = t, stretches + 1
                if t - since > worst:
                    worst, worst_case = t - since, (ue.name, cell, since)
            if beam_since is not None:
                beam_total += end - beam_since
                if i + 1 < len(intervals):
                    beam_nexts[run.kind(intervals[i + 1][2])] += 1
            if since is not None and i + 1 < len(intervals):
                nxt = intervals[i + 1][2]
                nexts[run.kind(nxt)] += 1
                if nxt == NODEID_NONE:
                    detached.append((ue.name, cell, end))
    if not count and not stretches and not beam_stretches:
        return None, ["no NTN->TN handover, and no UE on a satellite left out of every satellite's reach or nominal beam"]
    if worst > run.grace or detached:
        ok = False
    for name, cell, t in detached[:5]:
        lines.append(f"{name}: left satellite {cell} at {t:.3f} s, out of every satellite's reach, detached")
    if count:
        lines.append(f"{count} NTN->TN handovers at x = {min(xs) / 1e3:.3f}-{max(xs) / 1e3:.3f} km; the source "
                     f"satellite's pattern toward the UE at the decision {gain_range(gains)}")
    else:
        lines.append("no NTN->TN handover")
    lines.append(f"a UE on a satellite was out of every satellite's reach {stretches} times; it moved on within "
                 f"{worst:.3f} s at most (allowed: one beacon interval + handover latency, {run.grace:.2f} s)"
                 + (f", longest {worst_case[0]} on cell {worst_case[1]} from {worst_case[2]:.3f} s" if worst_case else "")
                 + ("; next cell: " + ", ".join(f"{k} {v}" for k, v in sorted(nexts.items())) if nexts else ""))
    lines.append(f"a UE on a satellite was outside every satellite's nominal beam {beam_stretches} times, "
                 f"{beam_total:.2f} s in all (no limit: the signals decide when it moves on)"
                 + ("; next cell after such a stretch: " + ", ".join(f"{k} {v}" for k, v in sorted(beam_nexts.items()))
                    if beam_nexts else ""))
    return ok, lines


def check_ntn_to_ntn(run):
    lines, ok, count, ues = [], True, 0, set()
    late, stale, beam = [], [], []
    for ue in run.ues.values():
        for t_ho, src, dst, _ in run.handovers(ue.name):
            if run.kind(src) == "NTN" and run.kind(dst) == "NTN":
                count += 1
                ues.add(ue.name)
                beam.append((ue, dst, t_ho))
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
    if count:
        lines.append(beam_summary(run, beam))
    # the satellite counterpart of check 1: service from a satellite that has left the
    # UE's coverage must end by the next beacon of that satellite
    total, worst, worst_case, _ = satellite_service(
        run, lambda r, u, c, t: u.coverage.covers(r.cells[c].mobility.at(t), u.mobility.at(t)))
    if worst > run.grace:
        ok = False
    for name, dst, t_decision, t_ho in late:
        lines.append(f"{name}: satellite cell {dst} chosen at {t_decision:.3f} s left the UE's coverage before the "
                     f"handover completed at {t_ho:.3f} s (a {run.handover_latency * 1e3:.0f} ms handover)")
    lines.append(f"service from a satellite outside the UE's coverage: {total:.2f} s in all, longest "
                 f"{worst:.3f} s" + (f" ({worst_case[0]} on cell {worst_case[1]} from {worst_case[2]:.3f} s)" if worst_case else "")
                 + f" (allowed: one beacon interval + handover latency, {run.grace:.2f} s)")
    # the same against the satellite's own nominal beam: reported, the signals decide
    total, worst, worst_case, weakest = satellite_service(
        run, lambda r, u, c, t: NominalBeam(u.coverage).covers(r.cells[c].mobility.at(t), u.mobility.at(t)))
    lines.append(f"service from a satellite outside its own nominal beam: {total:.2f} s in all, longest {worst:.3f} s"
                 + (f" ({worst_case[0]} on cell {worst_case[1]} from {worst_case[2]:.3f} s)" if worst_case else "")
                 + (f", the serving pattern down to {weakest:.1f} dB" if weakest is not None else "")
                 + " (no limit: the signals decide when the UE moves on)")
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
    """Every mobile UE passes a line of the layout: the TN1-TN2 equal-distance line, or
    x = 53.1 km, around which the 64-UE population's mobile UEs start (TN2's edge under
    the former 2.5 km limit). A check of the trajectories, not of the radio."""
    lines, ok = [], True
    mobile = [u for u in run.ues.values() if u.mobility.moving]
    if not mobile:
        return None, ["no mobile UE in this configuration"]
    x1, x2 = sorted(run.cells[i].mobility.p0[0] for i in run.tn_ids)
    layout_lines = {"TN1-TN2 equal distance": (x1 + x2) / 2, "x = 53.1 km": LAYOUT_LINE_X}
    by_class = defaultdict(lambda: defaultdict(int))
    for ue in mobile:
        xs = [ue.mobility.at(t)[0] for t in run.times()]
        crossed = [name for name, x in layout_lines.items() if min(xs) < x < max(xs)]
        counts = by_class[(ue.slice, round(ue.mobility.speed, 2))]
        counts["UEs"] += 1
        for name in crossed:
            counts[name] += 1
        if not crossed:
            ok = False
            lines.append(f"{ue.name} ({ue.mobility.speed:g} m/s) passes no layout line in {run.duration:g} s "
                         f"(x = {min(xs) / 1e3:.3f}-{max(xs) / 1e3:.3f} km)")
    for (slice_name, speed), counts in sorted(by_class.items()):
        lines.append(f"{counts['UEs']} mobile {slice_name} UEs at {speed:g} m/s: "
                     + ", ".join(f"{counts[name]} pass the {name} line (x = {x / 1e3:.3f} km)"
                                 for name, x in layout_lines.items()))
    return ok, lines


def check_categories(run, required=CATEGORIES, allowed=None):
    lines, ok = [], True
    allowed = set(allowed or required) | set(required)
    counts, ues = defaultdict(int), defaultdict(set)
    for ue in run.ues.values():
        for _, src, dst, _ in run.handovers(ue.name):
            category = f"{run.kind(src)}->{run.kind(dst)}"
            counts[category] += 1
            ues[category].add(ue.name)
    for category in CATEGORIES:
        wanted, permitted = category in required, category in allowed
        if (wanted and counts[category] == 0) or (not permitted and counts[category] > 0):
            ok = False
        lines.append(f"{category:9s} observed {counts[category]:4d} times, by {len(ues[category])} UEs"
                     + ("" if wanted else " (may occur in this configuration)" if permitted
                        else " (must not occur in this configuration)"))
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
    runs = [(ini, config, 0 if config in deterministic else args.repetition) for ini, config, *_ in chosen]
    if args.run:
        run_simulations(runs, args.results)
    for (ini, config, repetition), (_, _, enabled, required, allowed) in zip(runs, chosen):
        base = os.path.join(args.results, config, str(repetition))
        if not os.path.exists(base + ".sca"):
            sys.exit(f"{base}.sca not found: run with --run")
        run = Run(base + ".sca", base + ".vec")
        records = handover_records(run)
        write_csv(records, base + ".handovers.csv")
        print(f"\n=== {config}, repetition {repetition}: {len(run.ues)} UEs, {len(run.tn_ids)} terrestrial and "
              f"{len(run.ntn_ids)} satellite cells, {run.duration:g} s; per-handover records: {base}.handovers.csv ===")
        checks = [
            (1, "terrestrial cells: IDs, power, antenna gain, no coverage limit (configuration and simulated PHY)",
             check_terrestrial),
            (2, "layout: TN1 and TN2 4 km apart, TN2 24.4 km from the satellites' track, the satellites' "
                "4.4127 deg antenna pattern, no hard edge", check_layout),
            (3, "the satellite-area UEs are within a satellite's nominal beam at every instant", check_satellite_zone),
            (4, "TN->NTN handovers go to a satellite that reaches the UE", check_tn_to_ntn),
            (5, "a UE out of every satellite's reach leaves its satellite for a terrestrial cell (NTN->TN)",
             check_ntn_to_tn),
            (6, "NTN->NTN handovers driven by the satellite motion", check_ntn_to_ntn),
            (7, "carrier preservation: every UE keeps its slice carrier through every handover",
             lambda r: check_carriers(r, records)),
            (8, "every UE always has an eligible serving-cell candidate", check_candidates),
            (9, "every mobile UE passes the layout line its trajectory is laid out to cross", check_mobile_crossings),
            (10, "each required handover category is observed, and none that is not allowed",
             lambda r: check_categories(r, required or CATEGORIES, allowed)),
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
