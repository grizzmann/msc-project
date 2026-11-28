"""Reading the results of the ItNtnSlicingNetwork simulations.

Rebuilds, from the parameters and vectors a run recorded, the cells, the UEs
(positions over time, assigned carrier, coverage predicate) and their serving
cells, and derives the per-handover records (handover_records()).

Standard library only. The .sca file must contain the parameters, which
OMNeT++ records by default (param-recording).
"""

import ast
import bisect
import math
import re
import sys
import xml.etree.ElementTree as ET
from collections import defaultdict

NET = "ItNtnSlicingNetwork."
# network module prefixes stripped from module paths: the integrated network and the
# single-cell isolation network (SingleCellSlicingNetwork.ned)
NETS = (NET, "SingleCellSlicingNetwork.")


def strip_net(module):
    for net in NETS:
        if module.startswith(net):
            return module[len(net):]
    return module

NODEID_NONE = 0
EARTH_RADIUS = 6371.0e3           # m, Tr38811PathLossModel::EARTH_RADIUS
TIME_STEP = 0.05                  # s, sampling of the eligibility timelines
CROSSING_STEP = 0.001             # s, resolution of the coverage-edge crossings

# vectors read from the .vec file
SERVING_CELL = "servingCell:vector"          # UE RRC: serving cell after each change (handover completion)
HO_REPORT = "handoverReport:vector"          # UE RRC: measurement report sent (value: reported cell)
HO_START = "handoverStart:vector"            # UE RRC: execution start (value: target cell, 0 = detach)
PHY_RX = "rcvdSinrDl:vector"                 # UE nrChannelModel[0]: one sample per DL frame received
APP_RX = {"ueEmbb": "cbrReceivedBytes:vector",   # CbrReceiver: one sample per packet
          "ueMmtc": "endToEndDelay:vector"}       # UdpSink: one sample per packet


# --------------------------------------------------------------------------
# result files

UNITS = {"m": 1.0, "km": 1e3, "s": 1.0, "ms": 1e-3, "us": 1e-6, "deg": 1.0,
         "mps": 1.0, "GHz": 1.0, "MHz": 1e-3, "dBm": 1.0, "dBi": 1.0, "dB": 1.0, "": 1.0}
NUMBER = re.compile(r"^([-+]?(?:\d+\.?\d*|\.\d+)(?:[eE][-+]?\d+)?)([A-Za-z]*)$")


def to_number(text):
    m = NUMBER.match(text.strip())
    if not m or m.group(2) not in UNITS:
        raise ValueError(f"not a number with a known unit: {text!r}")
    return float(m.group(1)) * UNITS[m.group(2)]


def to_string(text):
    # recorded as a quoted NED string literal, e.g. "\"spherical\""
    text = text.strip()
    if len(text) >= 2 and text[0] == text[-1] == '"':
        text = text[1:-1].replace('\\"', '"')
    return text.strip('"')


def parse_sca(path):
    params, config, attrs = {}, {}, {}
    with open(path) as f:
        for line in f:
            if line.startswith("par "):
                _, module, name, value = line.rstrip("\n").split(" ", 3)
                params[(strip_net(module), name)] = value
            elif line.startswith("config "):
                _, key, value = line.rstrip("\n").split(" ", 2)
                # the first entry is the effective one: command-line options (e.g. a
                # shortened --sim-time-limit) are recorded before the ini sections
                config.setdefault(key, value)
            elif line.startswith("attr ") and not attrs.get("_done"):
                parts = line.rstrip("\n").split(" ", 2)
                if len(parts) == 3:
                    attrs.setdefault(parts[1], parts[2])
            elif line.startswith(("scalar ", "statistic ")):
                attrs["_done"] = True
    return params, config, attrs


def parse_vec(path, names):
    declared, data = {}, defaultdict(list)
    with open(path) as f:
        for line in f:
            if line.startswith("vector "):
                parts = line.split()
                if parts[3] in names:
                    module = strip_net(parts[2])
                    declared[parts[1]] = (module, parts[3])
            elif line[:1].isdigit():
                parts = line.split("\t")
                key = declared.get(parts[0])
                if key is not None:
                    data[key].append((float(parts[2]), float(parts[3])))
    return data


# --------------------------------------------------------------------------
# model rebuilt from the recorded parameters

class Mobility:
    """StationaryMobility, or LinearMobility, reflecting at its constraint area as INET's
    LinearMobility does (handleIfOutside(REFLECT))."""

    def __init__(self, params, module, duration):
        def get(name, default=None):
            value = params.get((module + ".mobility", name))
            return default if value is None else to_number(value)
        self.p0 = (get("initialX"), get("initialY"), get("initialZ"))
        if None in self.p0:
            raise RuntimeError(f"{module}: initial position not recorded (run with **.param-recording=true)")
        self.speed = get("speed", 0.0)
        heading = math.radians(get("initialMovementHeading", 0.0))
        elevation = math.radians(get("initialMovementElevation", 0.0))
        # INET LinearMobility: Quaternion(EulerAngles(heading, -elevation, 0)).rotate(X_AXIS)
        self.v = (self.speed * math.cos(heading) * math.cos(elevation),
                  self.speed * math.sin(heading) * math.cos(elevation),
                  self.speed * math.sin(elevation))
        self.moving = self.speed > 0
        self.bounds = [(get(f"constraintAreaMin{n}"), get(f"constraintAreaMax{n}")) for n in "XYZ"]

    def at(self, t):
        position = []
        for p, v, (lo, hi) in zip(self.p0, self.v, self.bounds):
            x = p + v * t
            if v != 0 and lo is not None and hi is not None and not lo <= x <= hi:
                width = hi - lo
                m = (x - lo) % (2 * width) if width > 0 else 0.0
                x = lo + (m if m <= width else 2 * width - m)
            position.append(x)
        return tuple(position)


class ScriptedMobility:
    """INET TurtleMobility restricted to the commands the study's scripts use: <set x y z>
    (the start position; its first statement), <wait t>, <moveby x y z t> and <moveto x y z t>.
    Attribute values may use + - * / ( ) and ancestorIndex(1) (the UE's index), which
    TurtleMobility evaluates per module. Piecewise linear; stationary after the script."""

    _ALLOWED = (ast.Expression, ast.BinOp, ast.UnaryOp, ast.Constant, ast.Add, ast.Sub,
                ast.Mult, ast.Div, ast.USub, ast.UAdd)

    def __init__(self, params, module):
        raw = params.get((module + ".mobility", "turtleScript"))
        if raw is None:
            raise RuntimeError(f"{module}: turtleScript not recorded (run with **.param-recording=true)")
        m = re.search(r"\[(\d+)\]$", module)
        index = int(m.group(1)) if m else 0
        # recorded as a quoted literal of the expression xml('<movement>...</movement>\n')
        text = raw.strip()
        if text.startswith('"') and text.endswith('"'):
            text = re.sub(r'\\(.)', lambda g: g.group(1), text[1:-1])
        m = re.fullmatch(r"\s*xml\('(.*)'\)\s*", text, re.S)
        if not m:
            raise RuntimeError(f"{module}: turtleScript {raw!r} is not an inline xml('...')")
        root = ET.fromstring(m.group(1).replace("\\n", "\n"))

        def value(stmt, name, default=None):
            s = stmt.get(name)
            if s is None:
                if default is None:
                    raise RuntimeError(f"{module}: <{stmt.tag}> without {name}")
                return default
            tree = ast.parse(s.replace("ancestorIndex(1)", str(index)), mode="eval")
            if not all(isinstance(n, self._ALLOWED) for n in ast.walk(tree)):
                raise RuntimeError(f"{module}: unsupported turtleScript value {s!r}")
            return float(eval(compile(tree, "<turtleScript>", "eval")))

        statements = list(root)
        if not statements or statements[0].tag != "set" or any(k not in "xyz" for k in statements[0].attrib):
            raise RuntimeError(f"{module}: the turtleScript must start with <set x y z> (the start position)")
        position = tuple(value(statements[0], k) for k in "xyz")
        self.p0 = position
        self.segments = []  # (t0, t1, start, end)
        t = 0.0
        for stmt in statements[1:]:
            if stmt.tag == "wait":
                t += value(stmt, "t")
            elif stmt.tag in ("moveby", "moveto"):
                duration = value(stmt, "t")
                if stmt.tag == "moveby":
                    end = tuple(p + value(stmt, k, 0.0) for p, k in zip(position, "xyz"))
                else:
                    end = tuple(value(stmt, k, p) for p, k in zip(position, "xyz"))
                self.segments.append((t, t + duration, position, end))
                t, position = t + duration, end
            else:
                raise RuntimeError(f"{module}: turtleScript command <{stmt.tag}> not supported by the analysis")
        self.speed = max((math.dist(a, b) / (t1 - t0) for t0, t1, a, b in self.segments if t1 > t0), default=0.0)
        self.moving = self.speed > 0

    def at(self, t):
        position = self.p0
        for t0, t1, a, b in self.segments:
            if t < t0:
                break
            if t >= t1:
                position = b
                continue
            f = (t - t0) / (t1 - t0)
            return tuple(p + f * (q - p) for p, q in zip(a, b))
        return position


def make_mobility(params, module, duration):
    typename = params.get((module + ".mobility", "typename"), "")
    if "TurtleMobility" in typename:
        return ScriptedMobility(params, module)
    return Mobility(params, module, duration)


def bessel_j1(x):
    """J1 from Bessel's integral, (1 / 2 pi) int_0^2pi cos(tau - x sin tau) dtau, by the
    trapezoidal rule, which converges exponentially for this periodic integrand: with
    64 + 2|x| points the result is exact to rounding."""
    n = 64 + 2 * int(abs(x))
    return sum(math.cos(2 * math.pi * k / n - x * math.sin(2 * math.pi * k / n)) for k in range(n)) / n


def satellite_pattern(off_boresight, ka):
    """Tr38811PathLossModel::satelliteAntennaPattern(): the normalized gain (linear) of the
    TR 38.811 section 6.4.1 reflector antenna, 4 |J1(ka sin theta) / (ka sin theta)|^2."""
    x = ka * math.sin(math.radians(abs(off_boresight)))
    if x < 1e-8:
        return 1.0
    a = 2 * bessel_j1(x) / x
    return a * a


def ka_of_beamwidth(beamwidth):
    """Tr38811PathLossModel::kaOfBeamwidth(): the ka whose 3 dB beamwidth (deg) this is."""
    lo, hi = 1.0, 2.0
    for _ in range(60):
        mid = (lo + hi) / 2
        a = 2 * bessel_j1(mid) / mid
        lo, hi = (mid, hi) if a * a > 0.5 else (lo, mid)
    return (lo + hi) / 2 / math.sin(math.radians(beamwidth / 2))


class Coverage:
    """NtnChannelModel::isLinkCovered(), with the parameters of a UE's channel model, and
    the satellite antenna pattern of NtnChannelModel::satelliteBeamGain()."""

    def __init__(self, params, module):
        def get(name):
            value = params.get((module, name))
            if value is None:
                raise RuntimeError(f"{module}.{name} not recorded")
            return value
        self.altitude_threshold = to_number(get("satelliteAltitudeThreshold"))
        self.min_elevation = to_number(get("minElevationAngle"))
        self.max_slant = to_number(get("maxSatelliteSlantDistance"))
        self.terrestrial_max = to_number(get("terrestrialMaxDistance"))
        self.geometry = to_string(get("ntnGeometry"))
        if self.geometry not in ("spherical", "flat", "flatElevationSphericalRange"):
            raise RuntimeError(f"unknown ntnGeometry {self.geometry}")
        # satelliteBeamwidth: not recorded by runs from before the antenna pattern (no pattern)
        beamwidth = params.get((module, "satelliteBeamwidth"))
        self.beamwidth = to_number(beamwidth) if beamwidth is not None else -1.0
        self.beam_ka = ka_of_beamwidth(self.beamwidth) if self.beamwidth > 0 else None

    @staticmethod
    def _slant_range(elevation, h0):
        s = math.sin(math.radians(elevation))
        return math.sqrt(EARTH_RADIUS ** 2 * s * s + h0 * h0 + 2 * h0 * EARTH_RADIUS) - EARTH_RADIUS * s

    def link_geometry(self, horizontal, h0):
        """Tr38811PathLossModel::computeGeometry(): (elevation in deg, slant range in m)."""
        if self.geometry == "spherical":
            gamma = horizontal / EARTH_RADIUS
            s = math.sin(gamma / 2)
            vertical = h0 * math.cos(gamma) - 2 * EARTH_RADIUS * s * s
            elevation = math.degrees(math.atan2(vertical, (EARTH_RADIUS + h0) * math.sin(gamma)))
            return elevation, self._slant_range(elevation, h0)
        if self.geometry == "flat":
            return math.degrees(math.atan2(h0, horizontal)), math.hypot(horizontal, h0)
        elevation = max(0.0, min(90.0, math.degrees(math.atan2(h0, horizontal))))
        return elevation, self._slant_range(elevation, h0)

    def nadir_angle(self, horizontal, h0):
        """Tr38811PathLossModel::nadirAngle(): the angle at the platform between the nadir
        and the terminal, deg."""
        elevation, _ = self.link_geometry(horizontal, h0)
        if self.geometry == "spherical":
            return math.degrees(math.asin(EARTH_RADIUS * math.cos(math.radians(elevation)) / (EARTH_RADIUS + h0)))
        return 90.0 - elevation

    def beam_gain(self, bs, ue):
        """NtnChannelModel::satelliteBeamGain(): the satellite antenna pattern toward the UE,
        dB relative to the bore sight (0 without a pattern)."""
        if self.beam_ka is None:
            return 0.0
        eta = self.nadir_angle(math.hypot(ue[0] - bs[0], ue[1] - bs[1]), bs[2] - ue[2])
        return 10 * math.log10(max(satellite_pattern(eta, self.beam_ka), sys.float_info.min))

    def is_ntn(self, bs):
        return bs[2] > self.altitude_threshold

    def covers(self, bs, ue):
        if self.is_ntn(bs):
            elevation, slant = self.link_geometry(math.hypot(ue[0] - bs[0], ue[1] - bs[1]), bs[2] - ue[2])
            return not (elevation < self.min_elevation) and not (self.max_slant >= 0 and slant > self.max_slant)
        return self.terrestrial_max < 0 or not (math.dist(ue, bs) > self.terrestrial_max)


class Cell:
    def __init__(self, name, node_id, mobility, carriers):
        self.name, self.id, self.mobility, self.carriers = name, node_id, mobility, carriers


class Ue:
    def __init__(self, name, mobility, carriers, coverage):
        # carriers: the componentCarrierModule of each of the UE's NR channel models
        self.name, self.mobility, self.carriers, self.coverage = name, mobility, carriers, coverage
        self.carrier = carriers[0]
        self.slice = name.split("[")[0]


class Run:
    def __init__(self, sca, vec):
        self.params, ini, attrs = parse_sca(sca)
        self.config = attrs.get("configname", "?")
        self.repetition = attrs.get("repetition", "?")
        p = self.params
        self.duration = to_number(ini.get("sim-time-limit", "60s"))
        self.cc_frequency = {mod: to_number(v) for (mod, name), v in p.items()
                             if name == "carrierFrequency" and mod.startswith("carrierAggregation.componentCarrier[")}
        self.cells = {}
        for (mod, name), value in p.items():
            if name == "macNodeId" and "." not in mod and (mod.startswith("groundBS") or mod.startswith("satellite")):
                n = int(to_number(p[(mod + ".cellularNic", "numCarriers")]))
                carriers = [to_string(p[(f"{mod}.cellularNic.channelModel[{k}]", "componentCarrierModule")]) for k in range(n)]
                self.cells[int(to_number(value))] = Cell(mod, int(to_number(value)), Mobility(p, mod, self.duration), carriers)
        self.ues = {}
        for (mod, name), value in p.items():
            if name == "numNrCarriers" and re.fullmatch(r"ue[A-Za-z]+\[\d+\]\.cellularNic", mod):
                ue = mod[:-len(".cellularNic")]
                n = int(to_number(value))
                carriers = [to_string(p[(f"{mod}.nrChannelModel[{k}]", "componentCarrierModule")]) for k in range(n)]
                self.ues[ue] = Ue(ue, make_mobility(p, ue, self.duration), carriers, Coverage(p, f"{mod}.nrChannelModel[0]"))
        altitude = next(iter(self.ues.values())).coverage.altitude_threshold
        self.tn_ids = {c.id for c in self.cells.values() if c.mobility.p0[2] <= altitude}
        self.ntn_ids = set(self.cells) - self.tn_ids
        self.beacon_interval = max(to_number(v) for (m, n), v in p.items() if n == "beaconInterval")
        self.handover_latency = max(to_number(v) for (m, n), v in p.items() if n == "handoverLatency")
        # A UE notices that it left a cell's coverage at the next beacon of that cell,
        # then hands over after the handover latency.
        self.grace = self.beacon_interval + self.handover_latency + 0.1
        self.vec = vec
        vectors = parse_vec(vec, {SERVING_CELL, HO_REPORT, HO_START, PHY_RX, *APP_RX.values()})
        self.serving, self.rx, self.app_rx = {}, {}, {}
        # handover procedure events (absent from results recorded before they existed)
        self.ho_report, self.ho_start = defaultdict(list), defaultdict(list)
        # recorded when the handoverStart statistic exists (its count is a scalar of every UE)
        with open(sca) as f:
            self.has_procedure_events = any(" handoverStart:count " in line for line in f)
        for (mod, name), samples in vectors.items():
            ue = mod.split(".")[0]
            if name == SERVING_CELL:
                self.serving[ue] = samples
            elif name == HO_REPORT:
                self.ho_report[ue] = [(t, int(v)) for t, v in samples]
            elif name == HO_START:
                self.ho_start[ue] = [(t, int(v)) for t, v in samples]
            elif name == PHY_RX and mod.endswith(".nrChannelModel[0]"):
                self.rx[ue] = [t for t, _ in samples]
            elif ue in self.ues and name == APP_RX.get(self.ues[ue].slice):
                self.app_rx[ue] = [t for t, _ in samples]
        for ue in self.ues:
            if ue not in self.serving:
                raise RuntimeError(f"{self.config}: no servingCell vector for {ue}")

    # -- helpers
    def observed_start(self, ue, t_complete, target):
        """(t_report, t_start) of the execution that completed at t_complete onto target:
        the last handoverStart to that target before the completion, and the last
        measurement report to it at or before that start (t_report None for an
        attachment, which has no report). None without recorded procedure events."""
        if not self.has_procedure_events:
            return None
        starts = [t for t, v in self.ho_start.get(ue, []) if v == target and t <= t_complete]
        if not starts:
            return None
        t_start = starts[-1]
        reports = [t for t, v in self.ho_report.get(ue, []) if v == target and t <= t_start]
        return (reports[-1] if reports else None, t_start)

    def kind(self, cell_id):
        return "NONE" if cell_id == NODEID_NONE else ("TN" if cell_id in self.tn_ids else "NTN")

    def cc_name(self, cc_module):
        return "CC" + re.search(r"\[(\d+)\]", cc_module).group(1)

    def cell_supports(self, cell, cc_module):
        return any(self.cc_frequency[cc] == self.cc_frequency[cc_module] for cc in cell.carriers)

    def supports(self, cell, ue):
        return self.cell_supports(cell, ue.carrier)

    def eligible(self, ue, t, cell_ids=None):
        pos = ue.mobility.at(t)
        return [c.id for c in self.cells.values()
                if (cell_ids is None or c.id in cell_ids) and self.supports(c, ue) and ue.coverage.covers(c.mobility.at(t), pos)]

    def handovers(self, ue):
        """Serving-cell changes between attached cells: (time, source, target, detached time in between)."""
        result, last, detached_since = [], None, None
        for t, value in self.serving[ue]:
            cell = int(value)
            if cell == NODEID_NONE:
                if detached_since is None:
                    detached_since = t
                continue
            if last is not None and cell != last:
                result.append((t, last, cell, 0.0 if detached_since is None else t - detached_since))
            last, detached_since = cell, None
        return result

    def intervals(self, ue):
        """(start, end, cell) serving intervals, cell NODEID_NONE when detached."""
        samples = self.serving[ue]
        return [(t, samples[i + 1][0] if i + 1 < len(samples) else self.duration, int(v))
                for i, (t, v) in enumerate(samples)]

    def times(self, step=TIME_STEP):
        n = int(round(self.duration / step))
        return [i * step for i in range(n + 1)]

    def tn_crossings(self, ue):
        """Exits from and entries into each terrestrial cell's coverage: (time, 'exit'|'entry', tn id).
        Per cell, so that crossings inside an overlap of two terrestrial cells count too."""
        if not ue.mobility.moving:
            return []
        events, previous = [], set()
        n = int(round(self.duration / CROSSING_STEP))
        for i in range(n + 1):
            t = i * CROSSING_STEP
            current = set(self.eligible(ue, t, self.tn_ids))
            if i > 0 and current != previous:
                events += [(t, "exit", c) for c in sorted(previous - current)]
                events += [(t, "entry", c) for c in sorted(current - previous)]
            previous = current
        return events

    def tn_covering(self, ue, t):
        """The terrestrial cells covering the UE at t."""
        return set(self.eligible(ue, t, self.tn_ids))

    def serving_at(self, ue, t):
        """The UE's serving cell at t (NODEID_NONE when detached)."""
        cell = NODEID_NONE
        for start, _, c in self.intervals(ue):
            if start <= t:
                cell = c
        return cell


# --------------------------------------------------------------------------
# per-handover records

HANDOVER_FIELDS = [
    "config", "repetition", "ue", "slice", "category",
    # t_report_s: measurement report sent; t_start_s: execution start (handover
    # command); t_complete_s: serving-cell change. start_evidence "event" when the
    # report/start events were recorded, "derived" (t_complete - handoverLatency) for
    # results recorded without them
    "t_report_s", "t_start_s", "t_complete_s", "start_evidence",
    "source_cell", "source_name", "source_type", "target_cell", "target_name", "target_type",
    # carrier preservation
    "carrier_before", "carrier_before_mhz", "carrier_before_evidence",
    "carrier_after", "carrier_after_mhz", "carrier_after_evidence",
    "source_supports_carrier", "target_supports_carrier", "carrier_preserved",
    # coverage of the target
    "target_covers_at_start", "target_covers_at_completion",
    # application continuity (separate from carrier preservation)
    "app_last_rx_before_s", "app_first_rx_after_s", "app_gap_s",
    # the target's serving interval: DL frames on the carrier, application packets,
    # and the longest time without an application packet while the PHY was receiving
    "target_interval_s", "phy_frames_in_target", "app_packets_in_target", "app_max_gap_in_target_s",
]


def _max_gap(times, start, end):
    """Longest interval within [start, end] without an element of the sorted list times."""
    i, j = bisect.bisect_left(times, start), bisect.bisect_right(times, end)
    points = [start] + times[i:j] + [end]
    return max(b - a for a, b in zip(points, points[1:]))


def _last_before(times, t, start):
    """Last element of the sorted list times in [start, t]."""
    i = bisect.bisect_right(times, t)
    return times[i - 1] if i > 0 and times[i - 1] >= start else None


def _first_after(times, t, end):
    """First element of the sorted list times in [t, end]."""
    i = bisect.bisect_left(times, t)
    return times[i] if i < len(times) and times[i] <= end else None


def handover_records(run):
    """One record per serving-cell change between attached cells, every UE.

    The carrier before (after) the change is the component carrier of the UE's NR
    channel model on which it operated with the source (target) cell: a UE has a
    single NR channel model, bound to its slice carrier, and its PHY drops frames
    on any other carrier. The evidence is "dl_frame" when that channel model
    received a DL frame within the serving interval of the source (target) cell,
    "configured" when it received none there (e.g. no traffic in that interval).

    Application continuity is recorded separately: the last application packet
    received before the change and the first after it (within the target's serving
    interval), and the gap between them. A preserved carrier does not imply that
    the application was not interrupted.
    """
    records = []
    for ue in run.ues.values():
        intervals = [iv for iv in run.intervals(ue.name) if iv[2] != NODEID_NONE]
        phy, app = run.rx.get(ue.name, []), run.app_rx.get(ue.name, [])
        for i in range(1, len(intervals)):
            src_start, _, src = intervals[i - 1]
            t_ho, tgt_end, tgt = intervals[i]
            if src == tgt:
                continue
            start = run.observed_start(ue.name, t_ho, tgt)
            if start is not None:
                t_report, t_decision, evidence = start[0], start[1], "event"
            else:
                t_report, t_decision, evidence = "", t_ho - run.handover_latency, "derived"
            cc = ue.carrier   # the UE's only NR carrier, before and after
            before_rx = _last_before(phy, t_ho, src_start)
            after_rx = _first_after(phy, t_ho, tgt_end)
            app_before = _last_before(app, t_ho, 0.0)
            app_after = _first_after(app, t_ho, tgt_end)
            src_cell, tgt_cell = run.cells[src], run.cells[tgt]
            src_ok, tgt_ok = run.cell_supports(src_cell, cc), run.cell_supports(tgt_cell, cc)
            pos_d, pos_c = ue.mobility.at(t_decision), ue.mobility.at(t_ho)
            records.append({
                "config": run.config, "repetition": run.repetition, "ue": ue.name, "slice": ue.slice,
                "category": f"{run.kind(src)}->{run.kind(tgt)}",
                "t_report_s": "" if t_report in ("", None) else round(t_report, 6),
                "t_start_s": round(t_decision, 6), "t_complete_s": round(t_ho, 6), "start_evidence": evidence,
                "source_cell": src, "source_name": src_cell.name, "source_type": run.kind(src),
                "target_cell": tgt, "target_name": tgt_cell.name, "target_type": run.kind(tgt),
                "carrier_before": run.cc_name(cc), "carrier_before_mhz": round(run.cc_frequency[cc] * 1e3, 3),
                "carrier_before_evidence": "dl_frame" if before_rx is not None else "configured",
                "carrier_after": run.cc_name(cc), "carrier_after_mhz": round(run.cc_frequency[cc] * 1e3, 3),
                "carrier_after_evidence": "dl_frame" if after_rx is not None else "configured",
                "source_supports_carrier": src_ok, "target_supports_carrier": tgt_ok,
                "carrier_preserved": src_ok and tgt_ok and len(ue.carriers) == 1,
                "target_covers_at_start": ue.coverage.covers(tgt_cell.mobility.at(t_decision), pos_d),
                "target_covers_at_completion": ue.coverage.covers(tgt_cell.mobility.at(t_ho), pos_c),
                "app_last_rx_before_s": "" if app_before is None else round(app_before, 6),
                "app_first_rx_after_s": "" if app_after is None else round(app_after, 6),
                "app_gap_s": "" if app_before is None or app_after is None else round(app_after - app_before, 6),
                "target_interval_s": round(tgt_end - t_ho, 6),
                "phy_frames_in_target": bisect.bisect_right(phy, tgt_end) - bisect.bisect_left(phy, t_ho),
                "app_packets_in_target": bisect.bisect_right(app, tgt_end) - bisect.bisect_left(app, t_ho),
                "app_max_gap_in_target_s": round(_max_gap(app, t_ho, tgt_end), 6),
            })
    records.sort(key=lambda r: (r["t_complete_s"], r["ue"]))
    return records
