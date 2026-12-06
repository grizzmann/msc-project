#!/usr/bin/env python3
"""Verify manuscript table values against simulation data."""

import csv
import json
import math
import os
import statistics
import sys

BASE = "/Users/grishanpradhan/Projects/omnetpp-6.4.0/samples/ntnCaSlicing/simulations/results/revision-satcap-20261127"
ANALYSIS = os.path.join(BASE, "analysis")
AGG = os.path.join(ANALYSIS, "aggregate")

T_975_9 = 2.262  # t(0.975, df=9)

# Scenario mapping: (carrier_type, load_label) -> directory name in group_stats JSON
SEP = {
    "both_light": "Light_LowLow",
    "mmtc_heavy": "Light_mMtcHigh",
    "embb_heavy": "Light_eMbbHigh",
    "both_heavy": "Light_BothHigh",  # = Stress_BothHigh
}
SHR = {
    "both_light": "SharedLight_LowLow",
    "mmtc_heavy": "SharedLight_mMtcHigh",
    "embb_heavy": "SharedLight_eMbbHigh",
    "both_heavy": "SharedLight_BothHigh",  # = SharedCarrier_BothHigh
}

# UE group mapping: manuscript label -> JSON key
GROUPS = [
    ("eMBB train", "eMBB|train"),
    ("eMBB TN1", "eMBB|TN1"),
    ("eMBB TN2", "eMBB|TN2"),
    ("eMBB satellite area", "eMBB|SAT"),
    ("mMTC train", "mMTC|train"),
    ("mMTC TN1", "mMTC|TN1"),
    ("mMTC TN2", "mMTC|TN2"),
    ("mMTC satellite area", "mMTC|SAT"),
]

LOAD_COLS = ["both_light", "mmtc_heavy", "embb_heavy", "both_heavy"]


def mean_ci(values):
    n = len(values)
    m = statistics.fmean(values)
    if n < 2:
        return m, 0.0
    sd = statistics.stdev(values)
    half = T_975_9 * sd / math.sqrt(n)
    return m, half


def load_group_stats():
    with open(os.path.join(ANALYSIS, "light_group_stats.json")) as f:
        sep = json.load(f)
    with open(os.path.join(ANALYSIS, "sharedlight_group_stats.json")) as f:
        shr = json.load(f)
    return sep, shr


def get_runs(data, config, group, field):
    vals = []
    for run_id in sorted(data[config].keys(), key=int):
        vals.append(data[config][run_id][group][field])
    return vals


checks = []
mismatches = []


def check(table, label, manuscript_mean, manuscript_ci, computed_mean, computed_ci, tol_mean, tol_ci=None):
    if tol_ci is None:
        tol_ci = tol_mean
    ok_m = abs(manuscript_mean - computed_mean) <= tol_mean
    ok_c = True
    if manuscript_ci is not None and computed_ci is not None:
        ok_c = abs(manuscript_ci - computed_ci) <= tol_ci
    ok = ok_m and ok_c
    status = "OK" if ok else "MISMATCH"
    ci_str = ""
    if manuscript_ci is not None:
        ci_str = f" ±{manuscript_ci} (computed ±{computed_ci:.2f})"
    line = f"  [{status}] {label}: manuscript {manuscript_mean}{ci_str} | computed {computed_mean:.2f}"
    if not ok:
        line += f"  ** diff mean={manuscript_mean - computed_mean:.3f}, ci={manuscript_ci - computed_ci:.3f}" if manuscript_ci else f"  ** diff={manuscript_mean - computed_mean:.3f}"
        mismatches.append((table, label, manuscript_mean, computed_mean))
    checks.append(ok)
    print(line)
    return ok


# ============================================================
# TABLE 1: Packet Delivery (%)
# ============================================================
def verify_delivery():
    print("\n=== TABLE: Packet Delivery (%) ===")
    sep, shr = load_group_stats()

    # Manuscript values: (group_label, [both_light_mean, both_light_ci, mmtc_heavy_mean, mmtc_heavy_ci, embb_heavy_mean, embb_heavy_ci, both_heavy_mean, both_heavy_ci])
    # Separate carriers
    sep_ms = {
        "eMBB|train":  [(67.8, 1.8), (68.0, 1.7), (1.6, 0.3), (1.6, 0.3)],
        "eMBB|TN1":    [(100, None), (100, None), (38.9, 1.2), (38.9, 1.2)],
        "eMBB|TN2":    [(100, None), (100, None), (37.4, 2.1), (37.4, 2.2)],
        "eMBB|SAT":    [(96.8, 0.3), (96.8, 0.4), (3.4, 0.4), (3.5, 0.4)],
        "mMTC|train":  [(56.2, 2.2), (1.1, 0.2), (55.8, 2.2), (1.1, 0.2)],
        "mMTC|TN1":    [(100, None), (37.7, 0.4), (100, None), (37.7, 0.4)],
        "mMTC|TN2":    [(100, None), (37.3, 0.2), (100, None), (37.3, 0.2)],
        "mMTC|SAT":    [(86.9, 2.1), (5.7, 0.5), (86.8, 2.0), (5.7, 0.5)],
    }
    shr_ms = {
        "eMBB|train":  [(48.9, 2.2), (20.8, 2.0), (2.1, 0.7), (0.7, 0.2)],
        "eMBB|TN1":    [(100, None), (77.0, 16.8), (70.8, 2.5), (29.1, 10.7)],
        "eMBB|TN2":    [(100, None), (82.7, 15.6), (67.9, 5.3), (29.6, 13.0)],
        "eMBB|SAT":    [(88.7, 2.4), (50.5, 4.9), (3.6, 0.5), (1.4, 0.4)],
        "mMTC|train":  [(56.5, 2.5), (1.9, 0.3), (29.8, 2.1), (1.0, 0.3)],
        "mMTC|TN1":    [(100, None), (72.7, 1.1), (96.9, 3.9), (47.1, 9.9)],
        "mMTC|TN2":    [(None, None), (70.8, 1.3), (98.4, 2.2), (45.6, 10.8)],  # >99.9
        "mMTC|SAT":    [(94.7, 1.1), (9.0, 0.8), (81.3, 2.4), (8.3, 0.7)],
    }

    for carrier, scenarios, ms_vals in [("Separate", SEP, sep_ms), ("Shared", SHR, shr_ms)]:
        data = sep if carrier == "Separate" else shr
        print(f"\n  ({carrier} carriers)")
        for grp, json_key in GROUPS:
            if json_key not in ms_vals:
                continue
            for i, load in enumerate(LOAD_COLS):
                ms_mean, ms_ci = ms_vals[json_key][i]
                if ms_mean is None:
                    continue
                cfg = scenarios[load]
                runs_pdr = [v * 100 for v in get_runs(data, cfg, json_key, "pdr")]
                c_mean, c_ci = mean_ci(runs_pdr)

                if ms_mean == 100:
                    all_100 = all(abs(v - 100) < 1e-9 for v in runs_pdr)
                    status = "OK" if all_100 else "MISMATCH"
                    if not all_100:
                        mismatches.append(("delivery", f"{grp} {load}", 100, c_mean))
                    checks.append(all_100)
                    print(f"  [{status}] {grp} {load}: manuscript 100 | computed {c_mean:.4f} (all 100: {all_100})")
                else:
                    check("delivery", f"{grp} {load}", ms_mean, ms_ci, c_mean, c_ci, 0.15, 0.15)

    # Shared mMTC TN2 both_light: ">99.9"
    runs_pdr = [v * 100 for v in get_runs(shr, SHR["both_light"], "mMTC|TN2", "pdr")]
    c_mean, _ = mean_ci(runs_pdr)
    ok = c_mean > 99.9
    checks.append(ok)
    status = "OK" if ok else "MISMATCH"
    print(f"  [{status}] mMTC TN2 both_light (shared): manuscript >99.9 | computed {c_mean:.4f}")
    if not ok:
        mismatches.append(("delivery", "mMTC TN2 both_light shared >99.9", 99.9, c_mean))


# ============================================================
# TABLE 2: Isolation (percentage points)
# ============================================================
def verify_isolation():
    print("\n=== TABLE: Isolation (percentage points) ===")
    sep, shr = load_group_stats()

    # Isolation = change when only the OTHER slice goes from light to heavy
    # "Observed slice light" for eMBB: (eMBB pdr with mMTC heavy) - (eMBB pdr with both light)
    # "Observed slice heavy" for eMBB: (eMBB pdr with both heavy) - (eMBB pdr with eMBB heavy)
    # For mMTC: "Observed slice light": (mMTC pdr with eMBB heavy) - (mMTC pdr with both light)
    #           "Observed slice heavy": (mMTC pdr with both heavy) - (mMTC pdr with mMTC heavy)

    # Manuscript values: group -> (obs_light_sep_mean, obs_light_sep_ci, obs_light_shr_mean, obs_light_shr_ci,
    #                              obs_heavy_sep_mean, obs_heavy_sep_ci, obs_heavy_shr_mean, obs_heavy_shr_ci)
    ms = {
        "eMBB|train":  [(+0.15, 0.19), (-28.1, 2.3), (-0.02, 0.03), (-1.4, 0.5)],
        "eMBB|TN1":    [(0.00, None),  (-23.0, 16.8), (+0.02, 0.06), (-41.7, 10.3)],
        "eMBB|TN2":    [(0.00, None),  (-17.3, 15.6), (-0.03, 0.15), (-38.3, 9.9)],
        "eMBB|SAT":    [(-0.06, 0.15), (-38.2, 4.3), (+0.04, 0.05), (-2.1, 0.5)],
        "mMTC|train":  [(-0.35, 0.31), (-26.6, 2.1), (0.00, 0.01), (-0.9, 0.2)],
        "mMTC|TN1":    [(0.00, None),  (-3.1, 3.9),  (+0.01, 0.03), (-25.6, 9.1)],
        "mMTC|TN2":    [(0.00, None),  (-1.6, 2.2),  (0.00, 0.02),  (-25.2, 11.1)],
        "mMTC|SAT":    [(-0.06, 0.18), (-13.4, 2.8), (0.00, 0.02),  (-0.7, 0.2)],
    }

    def compute_isolation(data, scenarios, json_key):
        is_embb = json_key.startswith("eMBB")
        # Observed slice light
        if is_embb:
            baseline_light = scenarios["both_light"]
            other_heavy_light = scenarios["mmtc_heavy"]
        else:
            baseline_light = scenarios["both_light"]
            other_heavy_light = scenarios["embb_heavy"]
        # Observed slice heavy
        if is_embb:
            baseline_heavy = scenarios["embb_heavy"]
            other_heavy_heavy = scenarios["both_heavy"]
        else:
            baseline_heavy = scenarios["mmtc_heavy"]
            other_heavy_heavy = scenarios["both_heavy"]

        base_l = get_runs(data, baseline_light, json_key, "pdr")
        changed_l = get_runs(data, other_heavy_light, json_key, "pdr")
        diffs_light = [(c - b) * 100 for b, c in zip(base_l, changed_l)]

        base_h = get_runs(data, baseline_heavy, json_key, "pdr")
        changed_h = get_runs(data, other_heavy_heavy, json_key, "pdr")
        diffs_heavy = [(c - b) * 100 for b, c in zip(base_h, changed_h)]

        return diffs_light, diffs_heavy

    for grp_label, json_key in GROUPS:
        vals = ms[json_key]
        for ci, (carrier, scenarios, data) in enumerate([("Separate", SEP, sep), ("Shared", SHR, shr)]):
            diffs_light, diffs_heavy = compute_isolation(data, scenarios, json_key)

            # Observed slice light
            ms_mean, ms_ci = vals[ci]  # index 0=sep_light, 1=shr_light
            c_mean, c_ci = mean_ci(diffs_light)
            if ms_mean == 0.00 and ms_ci is None:
                # "0.00" with no CI means all runs had exactly 0 change
                ok = abs(c_mean) < 0.005
                checks.append(ok)
                status = "OK" if ok else "MISMATCH"
                print(f"  [{status}] {grp_label} obs_light {carrier}: manuscript 0.00 | computed {c_mean:.4f}")
                if not ok:
                    mismatches.append(("isolation", f"{grp_label} obs_light {carrier}", 0.00, c_mean))
            else:
                check("isolation", f"{grp_label} obs_light {carrier}", ms_mean, ms_ci, c_mean, c_ci, 0.15, 0.15)

            # Observed slice heavy
            ms_mean_h, ms_ci_h = vals[ci + 2]  # index 2=sep_heavy, 3=shr_heavy
            c_mean_h, c_ci_h = mean_ci(diffs_heavy)
            if ms_mean_h == 0.00 and ms_ci_h is not None:
                check("isolation", f"{grp_label} obs_heavy {carrier}", ms_mean_h, ms_ci_h, c_mean_h, c_ci_h, 0.015, 0.015)
            else:
                check("isolation", f"{grp_label} obs_heavy {carrier}", ms_mean_h, ms_ci_h, c_mean_h, c_ci_h, 0.15, 0.15)


# ============================================================
# TABLE 3: Delay (ms) — observed slice lightly loaded
# ============================================================
def verify_delay():
    print("\n=== TABLE: Delay (ms) ===")
    sep, shr = load_group_stats()

    # d50 = median delay, d95 = 95th percentile delay, both in seconds in JSON
    # Manuscript: (a) Median delay (ms), (b) 95th-percentile delay (ms)
    # Columns: Sep other_light, Sep other_heavy, Shr other_light, Shr other_heavy

    # For eMBB groups: "other light" = both_light, "other heavy" = mmtc_heavy
    # For mMTC groups: "other light" = both_light, "other heavy" = embb_heavy

    ms_median = {
        "eMBB|train":  [(19, 1), (19, 1), (16, 1), (527, 133)],
        "eMBB|TN1":    [(1.20, 0.005), (1.20, 0.005), (1.14, 0.005), (2.3, 1.1)],
        "eMBB|TN2":    [(1.21, 0.01), (1.21, 0.01), (1.15, 0.01), (2.5, 1.5)],
        "eMBB|SAT":    [(9.7, 0.5), (9.7, 0.5), (14, 2), (257, 102)],
        "mMTC|train":  [(12, 2), (12, 2), (9.9, 1.3), (197, 69)],
        "mMTC|TN1":    [(1.13, 0.005), (1.13, 0.005), (1.13, 0.005), (1.22, 0.05)],
        "mMTC|TN2":    [(1.13, 0.005), (1.13, 0.005), (1.13, 0.005), (1.4, 0.4)],
        "mMTC|SAT":    [(14, 4), (14, 3), (8.8, 1.1), (19, 4)],
    }
    ms_p95 = {
        "eMBB|train":  [(80, 3), (81, 4), (273, 61), (4280, 1227)],
        "eMBB|TN1":    [(1.9, 0.4), (1.9, 0.4), (1.8, 0.4), None],  # "varies"
        "eMBB|TN2":    [(2.0, 0.4), (2.0, 0.4), (2.0, 0.5), None],  # "varies"
        "eMBB|SAT":    [(47, 9), (47, 11), (674, 204), (2607, 206)],
        "mMTC|train":  [(271, 60), (271, 53), (199, 39), (3887, 1115)],
        "mMTC|TN1":    [(1.24, 0.005), (1.25, 0.005), (1.24, 0.005), None],  # "varies"
        "mMTC|TN2":    [(1.3, 0.1), (1.3, 0.1), (1.28, 0.03), None],  # "varies"
        "mMTC|SAT":    [(846, 135), (836, 128), (390, 111), (1298, 145)],
    }

    def delay_tol(val):
        if val < 100:
            return 1.0, 1.0
        return val * 0.05, val * 0.05

    for pctl_label, pctl_field, ms_data in [("Median", "d50", ms_median), ("P95", "d95", ms_p95)]:
        print(f"\n  ({pctl_label} delay)")
        for grp_label, json_key in GROUPS:
            if json_key not in ms_data:
                continue
            is_embb = json_key.startswith("eMBB")
            for ci, (carrier, scenarios, data) in enumerate([("Separate", SEP, sep), ("Shared", SHR, shr)]):
                # other light = both_light; other heavy depends on slice
                for hi, (load_label, load_key) in enumerate([
                    ("other_light", "both_light"),
                    ("other_heavy", "mmtc_heavy" if is_embb else "embb_heavy"),
                ]):
                    idx = ci * 2 + hi  # 0=sep_other_light, 1=sep_other_heavy, 2=shr_other_light, 3=shr_other_heavy
                    ms_val = ms_data[json_key][idx]
                    if ms_val is None:
                        print(f"  [SKIP] {grp_label} {pctl_label} {carrier} {load_label}: 'varies' in manuscript")
                        continue
                    ms_mean, ms_ci = ms_val
                    cfg = scenarios[load_key]
                    runs_delay = [v * 1000 for v in get_runs(data, cfg, json_key, pctl_field)]
                    c_mean, c_ci = mean_ci(runs_delay)
                    tol_m, tol_c = delay_tol(ms_mean)
                    check("delay", f"{grp_label} {pctl_label} {carrier} {load_label}", ms_mean, ms_ci, c_mean, c_ci, tol_m, tol_c)


# ============================================================
# TABLE 4: Delivered traffic (Mbit/s)
# ============================================================
def verify_delivered():
    print("\n=== TABLE: Delivered Traffic (Mbit/s) ===")
    sep, shr = load_group_stats()

    # Sum mbps across 4 UE groups for each slice
    ms = {
        # (eMBB_mean, eMBB_ci, mMTC_mean, mMTC_ci, Total_mean, Total_ci)
        "both_light":  [(8.23, 0.05), (24.1, 0.2), (32.3, 0.2), (7.6, 0.1), (24.7, 0.1), (32.3, 0.2)],
        "mmtc_heavy":  [(8.23, 0.05), (243.5, 2.3), (251.7, 2.3), (5.2, 0.4), (460.1, 5.7), (465.2, 6.0)],
        "embb_heavy":  [(241.6, 6.7), (24.1, 0.2), (265.7, 6.8), (430.1, 16.8), (22.7, 0.3), (452.8, 16.9)],
        "both_heavy":  [(241.7, 7.0), (243.5, 2.2), (485.2, 8.7), (181.4, 41.3), (304.3, 35.7), (485.8, 7.6)],
    }

    embb_groups = ["eMBB|train", "eMBB|TN1", "eMBB|TN2", "eMBB|SAT"]
    mmtc_groups = ["mMTC|train", "mMTC|TN1", "mMTC|TN2", "mMTC|SAT"]

    for load in LOAD_COLS:
        for ci, (carrier, scenarios, data) in enumerate([("Separate", SEP, sep), ("Shared", SHR, shr)]):
            cfg = scenarios[load]
            # Compute per-run totals
            embb_runs = []
            mmtc_runs = []
            for run_id in sorted(data[cfg].keys(), key=int):
                e_total = sum(data[cfg][run_id][g]["mbps"] for g in embb_groups)
                m_total = sum(data[cfg][run_id][g]["mbps"] for g in mmtc_groups)
                embb_runs.append(e_total)
                mmtc_runs.append(m_total)
            total_runs = [e + m for e, m in zip(embb_runs, mmtc_runs)]

            vals = ms[load]
            offset = 0 if ci == 0 else 3
            for label, runs, (ms_mean, ms_ci) in [
                ("eMBB", embb_runs, vals[offset]),
                ("mMTC", mmtc_runs, vals[offset + 1]),
                ("Total", total_runs, vals[offset + 2]),
            ]:
                c_mean, c_ci = mean_ci(runs)
                check("delivered", f"{carrier} {load} {label}", ms_mean, ms_ci, c_mean, c_ci, 0.15, 0.15)


# ============================================================
# TABLE 5: Handover Performance (both slices light)
# ============================================================
def verify_handover():
    print("\n=== TABLE: Handover Performance ===")

    # Read per-run handover CSVs and split by train vs satellite area
    for carrier, cfg_name, agg_name in [
        ("Separate", "Light_LowLow", "Light_LowLow"),
        ("Shared", "SharedLight_LowLow", "SharedLight_LowLow"),
    ]:
        cfg_dir = os.path.join(BASE, cfg_name.replace("SharedLight_", "SharedLight_").replace("Light_", "Light_"))
        # Determine actual directory
        if not os.path.isdir(cfg_dir):
            print(f"  [SKIP] {carrier}: directory {cfg_dir} not found")
            continue

        train_ho_per_run = []
        sat_ho_per_run = []
        train_pp_per_run = []
        sat_pp_per_run = []

        for rep in range(10):
            ho_file = os.path.join(cfg_dir, f"{rep}.handovers.csv")
            if not os.path.exists(ho_file):
                print(f"  [SKIP] {ho_file} not found")
                continue
            with open(ho_file, newline="") as f:
                reader = csv.DictReader(f)
                train_count = 0
                sat_count = 0
                train_pp = 0
                sat_pp = 0
                for row in reader:
                    ue = row["ue"]
                    outcome = row.get("outcome", "")
                    if outcome == "pending":
                        continue
                    # Train UEs: ueEmbb[9..23] and ueMmtc[42..56] (the mobile ones)
                    # numEmbbStatic=9, numMmtcStatic=42 (from sca iterationvars)
                    # Satellite area stationary: ueEmbb[6..8], ueMmtc[28..41]
                    is_train = False
                    is_sat = False
                    if ue.startswith("ueEmbb["):
                        idx = int(ue.split("[")[1].rstrip("]"))
                        is_train = idx >= 9
                        is_sat = 6 <= idx <= 8
                    elif ue.startswith("ueMmtc["):
                        idx = int(ue.split("[")[1].rstrip("]"))
                        is_train = idx >= 42
                        is_sat = 28 <= idx <= 41

                    if is_train:
                        train_count += 1
                        if row.get("ping_pong") == "True":
                            train_pp += 1
                    elif is_sat:
                        sat_count += 1
                        if row.get("ping_pong") == "True":
                            sat_pp += 1

                train_ho_per_run.append(train_count)
                sat_ho_per_run.append(sat_count)
                train_pp_per_run.append(train_pp)
                sat_pp_per_run.append(sat_pp)

        if not train_ho_per_run:
            continue

        n_train_ues = 30  # 15 eMBB[9..23] + 15 mMTC[42..56]
        n_sat_ues = 17   # 3 eMBB[6..8] + 14 mMTC[28..41]

        print(f"\n  {carrier} carriers:")

        # Manuscript values for handover table
        if carrier == "Separate":
            ms_ho_per_run_train = (2225, (2013, 2486))
            ms_ho_per_run_sat = (340, (311, 374))
            ms_ho_per_ue_train = (74.2, (67.1, 82.9))
            ms_ho_per_ue_sat = (20.0, (18.3, 22.0))
            ms_pp_train = (39.7, (30.8, 44.6))
            ms_pp_sat = (0.0, (0.0, 0.0))
        else:
            ms_ho_per_run_train = (2212, (2040, 2498))
            ms_ho_per_run_sat = (339, (297, 369))
            ms_ho_per_ue_train = (73.7, (68.0, 83.3))
            ms_ho_per_ue_sat = (19.9, (17.5, 21.7))
            ms_pp_train = (39.5, (29.5, 45.0))
            ms_pp_sat = (0.0, (0.0, 0.0))

        # Handovers per run (mean [min-max])
        c_mean_train = statistics.fmean(train_ho_per_run)
        c_min_train = min(train_ho_per_run)
        c_max_train = max(train_ho_per_run)
        c_mean_sat = statistics.fmean(sat_ho_per_run)
        c_min_sat = min(sat_ho_per_run)
        c_max_sat = max(sat_ho_per_run)

        ok = abs(ms_ho_per_run_train[0] - c_mean_train) <= 1
        checks.append(ok)
        status = "OK" if ok else "MISMATCH"
        print(f"  [{status}] HO/run train: ms {ms_ho_per_run_train[0]} [{ms_ho_per_run_train[1][0]}-{ms_ho_per_run_train[1][1]}] | computed {c_mean_train:.0f} [{c_min_train}-{c_max_train}]")
        if not ok:
            mismatches.append(("handover", f"HO/run train {carrier}", ms_ho_per_run_train[0], c_mean_train))

        ok = abs(ms_ho_per_run_sat[0] - c_mean_sat) <= 1
        checks.append(ok)
        status = "OK" if ok else "MISMATCH"
        print(f"  [{status}] HO/run SAT: ms {ms_ho_per_run_sat[0]} [{ms_ho_per_run_sat[1][0]}-{ms_ho_per_run_sat[1][1]}] | computed {c_mean_sat:.0f} [{c_min_sat}-{c_max_sat}]")
        if not ok:
            mismatches.append(("handover", f"HO/run SAT {carrier}", ms_ho_per_run_sat[0], c_mean_sat))

        # Ping-pong %
        pp_pct_train = [pp / ho * 100 if ho > 0 else 0 for pp, ho in zip(train_pp_per_run, train_ho_per_run)]
        pp_pct_sat = [pp / ho * 100 if ho > 0 else 0 for pp, ho in zip(sat_pp_per_run, sat_ho_per_run)]
        c_pp_train = statistics.fmean(pp_pct_train)
        c_pp_sat = statistics.fmean(pp_pct_sat)

        ok = abs(ms_pp_train[0] - c_pp_train) <= 0.5
        checks.append(ok)
        status = "OK" if ok else "MISMATCH"
        print(f"  [{status}] Ping-pong train: ms {ms_pp_train[0]}% [{ms_pp_train[1][0]}-{ms_pp_train[1][1]}] | computed {c_pp_train:.1f}% [{min(pp_pct_train):.1f}-{max(pp_pct_train):.1f}]")
        if not ok:
            mismatches.append(("handover", f"PP train {carrier}", ms_pp_train[0], c_pp_train))

        ok = abs(ms_pp_sat[0] - c_pp_sat) <= 0.1
        checks.append(ok)
        status = "OK" if ok else "MISMATCH"
        print(f"  [{status}] Ping-pong SAT: ms {ms_pp_sat[0]}% | computed {c_pp_sat:.1f}%")
        if not ok:
            mismatches.append(("handover", f"PP SAT {carrier}", ms_pp_sat[0], c_pp_sat))


# ============================================================
# TABLE 6: Isolation near handovers
# ============================================================
def verify_ho_isolation():
    print("\n=== TABLE: Isolation Near Handovers ===")
    # Parse from handover_isolation.txt
    ho_iso_file = os.path.join(ANALYSIS, "handover_isolation.txt")
    if not os.path.exists(ho_iso_file):
        print("  [SKIP] handover_isolation.txt not found")
        return

    # Manuscript values:
    # Format: (obs_light_sep, obs_light_shr, obs_heavy_sep, obs_heavy_shr) each (mean, ci)
    ms = {
        ("train", "ueEmbb"):  [(+0.21, 0.27), (-23.6, 2.4), (-0.03, 0.04), (-0.9, 0.2)],
        ("SAT", "ueEmbb"):    [(-0.20, 0.43), (-30.9, 3.2), (-0.05, 0.08), (-3.2, 0.5)],
        ("train", "ueMmtc"):  [(-0.28, 0.39), (-24.1, 2.3), (0.00, 0.02), (-0.63, 0.38)],
        ("SAT", "ueMmtc"):    [(-0.20, 0.27), (-17.4, 1.7), (0.00, 0.05), (-0.6, 0.2)],
    }

    with open(ho_iso_file) as f:
        lines = [l.strip() for l in f if l.strip() and not l.startswith("Light_") and not l.startswith("Shared")]

    # Parse: "own light SAT   ueEmbb separate window delivery %  93.1± 0.8 ->  92.9± 0.9  change   -0.20±0.43"
    parsed = {}
    for line in lines:
        parts = line.split()
        if len(parts) < 3 or parts[0] != "own":
            continue
        own_load = parts[1]  # "light" or "heavy"
        area = parts[2]      # "SAT" or "train"
        slice_name = parts[3]  # "ueEmbb" or "ueMmtc"
        carrier = parts[4]   # "separate" or "shared"

        # Extract change value
        change_idx = line.find("change")
        if change_idx < 0:
            continue
        change_str = line[change_idx:].split()[1]
        # Format: -0.20±0.43 or +0.21±0.27
        change_parts = change_str.replace("±", " ").split()
        if len(change_parts) >= 2:
            c_mean = float(change_parts[0])
            c_ci = float(change_parts[1])
            parsed[(own_load, area, slice_name, carrier)] = (c_mean, c_ci)

    for (area, slice_name), ms_vals in ms.items():
        for i, (own_load, carrier) in enumerate([
            ("light", "separate"), ("light", "shared"),
            ("heavy", "separate"), ("heavy", "shared"),
        ]):
            key = (own_load, area, slice_name, carrier)
            if key not in parsed:
                print(f"  [SKIP] {area} {slice_name} own_{own_load} {carrier}: not found in handover_isolation.txt")
                continue
            ms_mean, ms_ci = ms_vals[i]
            c_mean, c_ci = parsed[key]
            check("ho_isolation", f"{area} {slice_name} own_{own_load} {carrier}", ms_mean, ms_ci, c_mean, c_ci, 0.15, 0.15)


# ============================================================
# TABLE 7: SINR (dB) — from pre-computed text
# ============================================================
def verify_sinr():
    print("\n=== TABLE: SINR (dB) ===")

    # Manuscript Table "sinr" part (a): Both slices light: median (5th to 95th percentile)
    # Categories: "fb" = feedback SINR for CQI reporting
    # Keys: slice|celltype|uegroup|fb
    # Manuscript groups:
    #   "Stationary, terrestrial cell" = fb {eMBB,mMTC} TN bg
    #   "Train, terrestrial cell" = fb {eMBB,mMTC} TN train
    #   "Stationary, satellite" = fb {eMBB,mMTC} NTN bg
    #   "Train, satellite" = fb {eMBB,mMTC} NTN train

    ms_a = {
        # (eMBB_median, mMTC_median) for each group at both_light
        ("TN", "bg"):    (47.6, 44.6, 43.4, 44.6),   # sep_embb, sep_mmtc, shr_embb, shr_mmtc
        ("TN", "train"): (15.0, 12.0, 11.7, 11.7),
        ("NTN", "bg"):   (5.8, 2.4, 2.4, 2.6),
        ("NTN", "train"): (3.9, -0.7, -0.4, -0.4),
    }

    # Parse light_sinr.txt and sharedlight_sinr.txt
    for sinr_file, carrier, configs in [
        (os.path.join(ANALYSIS, "light_sinr.txt"), "Separate",
         {"both_light": "Light_LowLow", "mmtc_heavy": "Light_mMtcHigh", "embb_heavy": "Light_eMbbHigh"}),
        (os.path.join(ANALYSIS, "sharedlight_sinr.txt"), "Shared",
         {"both_light": "SharedLight_LowLow", "mmtc_heavy": "SharedLight_mMtcHigh", "embb_heavy": "SharedLight_eMbbHigh"}),
    ]:
        if not os.path.exists(sinr_file):
            print(f"  [SKIP] {sinr_file} not found")
            continue

        with open(sinr_file) as f:
            content = f.read()

        # Parse each config section
        for load_key, cfg_name in configs.items():
            section_start = content.find(f"===== {cfg_name}")
            if section_start < 0:
                continue
            next_section = content.find("=====", section_start + 5)
            section = content[section_start:next_section] if next_section > 0 else content[section_start:]

            for line in section.split("\n"):
                line = line.strip()
                if not line.startswith("fb "):
                    continue
                # "fb eMBB TN  bg   : n   909843  p5   26.3  median   47.6  p95   75.0  ..."
                parts = line.split()
                slice_name = parts[1]  # eMBB or mMTC
                cell_type = parts[2]   # TN or NTN
                ue_group = parts[3]    # bg or train

                # Find median
                try:
                    med_idx = parts.index("median")
                    median_val = float(parts[med_idx + 1])
                except (ValueError, IndexError):
                    continue
                try:
                    p5_idx = parts.index("p5")
                    p5_val = float(parts[p5_idx + 1])
                except (ValueError, IndexError):
                    p5_val = None
                try:
                    p95_idx = parts.index("p95")
                    p95_val = float(parts[p95_idx + 1])
                except (ValueError, IndexError):
                    p95_val = None

                # Only check both_light for part (a)
                if load_key == "both_light" and (cell_type, ue_group) in ms_a:
                    ms_vals = ms_a[(cell_type, ue_group)]
                    is_sep = carrier == "Separate"
                    if slice_name == "eMBB":
                        ms_med = ms_vals[0] if is_sep else ms_vals[2]
                    else:
                        ms_med = ms_vals[1] if is_sep else ms_vals[3]

                    ok = abs(ms_med - median_val) <= 0.15
                    checks.append(ok)
                    status = "OK" if ok else "MISMATCH"
                    print(f"  [{status}] {carrier} {slice_name} {cell_type} {ue_group} median: ms {ms_med} | computed {median_val}")
                    if not ok:
                        mismatches.append(("sinr", f"{carrier} {slice_name} {cell_type} {ue_group} median", ms_med, median_val))

    # Part (b): median change when other slice goes heavy
    # Manuscript: "47.6 → 47.6" means no change, "11.7 → 5.7" etc.
    ms_b = {
        # (cell_type, ue_group): (sep_embb_before, sep_embb_after, sep_mmtc_before, sep_mmtc_after,
        #                         shr_embb_before, shr_embb_after, shr_mmtc_before, shr_mmtc_after)
        ("TN", "bg"):    (47.6, 47.6, 44.6, 44.6, 43.4, 39.9, 44.6, 41.5),
        ("TN", "train"): (15.0, 15.0, 12.0, 11.8, 11.7, 5.7, 11.7, 6.6),
        ("NTN", "bg"):   (5.8, 5.8, 2.4, 2.4, 2.4, -0.5, 2.6, 0.4),
        ("NTN", "train"): (3.9, 3.9, -0.7, -0.7, -0.4, -3.3, -0.4, -2.7),
    }

    # For the "after" values, we need:
    # eMBB "other heavy" = mmtc_heavy config
    # mMTC "other heavy" = embb_heavy config
    for sinr_file, carrier, configs in [
        (os.path.join(ANALYSIS, "light_sinr.txt"), "Separate",
         {"mmtc_heavy": "Light_mMtcHigh", "embb_heavy": "Light_eMbbHigh"}),
        (os.path.join(ANALYSIS, "sharedlight_sinr.txt"), "Shared",
         {"mmtc_heavy": "SharedLight_mMtcHigh", "embb_heavy": "SharedLight_eMbbHigh"}),
    ]:
        if not os.path.exists(sinr_file):
            continue
        with open(sinr_file) as f:
            content = f.read()

        for load_key, cfg_name in configs.items():
            section_start = content.find(f"===== {cfg_name}")
            if section_start < 0:
                continue
            next_section = content.find("=====", section_start + 5)
            section = content[section_start:next_section] if next_section > 0 else content[section_start:]

            for line in section.split("\n"):
                line = line.strip()
                if not line.startswith("fb "):
                    continue
                parts = line.split()
                slice_name = parts[1]
                cell_type = parts[2]
                ue_group = parts[3]

                # Only interested in the "after" value where the OTHER slice is heavy
                # eMBB medians only change when mmtc is heavy
                # mMTC medians only change when embb is heavy
                if slice_name == "eMBB" and load_key != "mmtc_heavy":
                    continue
                if slice_name == "mMTC" and load_key != "embb_heavy":
                    continue

                try:
                    med_idx = parts.index("median")
                    median_val = float(parts[med_idx + 1])
                except (ValueError, IndexError):
                    continue

                if (cell_type, ue_group) in ms_b:
                    vals = ms_b[(cell_type, ue_group)]
                    is_sep = carrier == "Separate"
                    if slice_name == "eMBB":
                        ms_after = vals[1] if is_sep else vals[5]
                    else:
                        ms_after = vals[3] if is_sep else vals[7]

                    ok = abs(ms_after - median_val) <= 0.15
                    checks.append(ok)
                    status = "OK" if ok else "MISMATCH"
                    print(f"  [{status}] {carrier} {slice_name} {cell_type} {ue_group} after-median: ms {ms_after} | computed {median_val}")
                    if not ok:
                        mismatches.append(("sinr_b", f"{carrier} {slice_name} {cell_type} {ue_group} after", ms_after, median_val))


# ============================================================
# MAIN
# ============================================================
if __name__ == "__main__":
    verify_delivery()
    verify_isolation()
    verify_delay()
    verify_delivered()
    verify_handover()
    verify_ho_isolation()
    verify_sinr()

    print("\n" + "=" * 60)
    print(f"SUMMARY: {sum(checks)} checked, {sum(checks) - len(mismatches)} OK, {len(mismatches)} MISMATCHES")
    if mismatches:
        print("\nMISMATCHES:")
        for table, label, ms_val, comp_val in mismatches:
            print(f"  [{table}] {label}: manuscript={ms_val}, computed={comp_val:.4f}")
    else:
        print("\nAll values match within tolerance.")
