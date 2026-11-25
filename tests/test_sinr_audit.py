"""Focused checks of evidence accounting; these do not calibrate a channel."""
import csv
import sys
import tempfile
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "analysis"))
from sinr_audit import audit


class AuditTest(unittest.TestCase):
    def run_audit(self, rows, **window):
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "samples.csv"
            with path.open("w", newline="") as stream:
                writer = csv.DictWriter(stream, fieldnames=list(rows[0]))
                writer.writeheader()
                writer.writerows(rows)
            return audit(path, **window)

    @staticmethod
    def sample(**changes):
        row = dict(time_s=1, ue="ueEmbb[0]", domain="TN", cell="1", serving_cell="1", covered=1,
                   finite=1, valid=1, sentinel=0, attenuation_db=120,
                   rsrp_band_mean_dbm=-100, denominator_band_mean_dbm=-90,
                   sinr_band_mean_db=-10, noise_dbm=-97.5)
        row.update(changes)
        return row

    def test_weak_covered_link_is_retained_and_coverage_loss_is_counted(self):
        result = self.run_audit([
            self.sample(),
            self.sample(sinr_band_mean_db=-250, denominator_band_mean_dbm=150),
            self.sample(covered=0, valid=0, sentinel=1, attenuation_db=999,
                        rsrp_band_mean_dbm=-940, sinr_band_mean_db=-850),
        ])
        self.assertTrue(result["invariants_pass"])
        g = result["groups"]["all"]
        self.assertEqual(g["valid_link_feedback"]["n"], 2)
        self.assertEqual(g["valid_link_feedback"]["min_db"], -250)
        self.assertEqual(g["below_minus_200_and_valid"], 1)
        self.assertEqual(g["below_minus_200_and_uncovered_sentinel"], 1)
        self.assertEqual(g["invalid_feedback_sample_fraction"], 1 / 3)

    def test_covered_sentinel_and_impossible_denominator_fail_visibly(self):
        result = self.run_audit([
            self.sample(sentinel=1, attenuation_db=999),
            self.sample(denominator_band_mean_dbm=-110),
        ])
        self.assertFalse(result["invariants_pass"])
        self.assertEqual(result["groups"]["all"]["covered_with_sentinel"], 1)
        self.assertEqual(result["groups"]["all"]["denominator_below_noise"], 1)

    def test_measurement_window_has_explicit_endpoints(self):
        result = self.run_audit([self.sample(time_s=t) for t in (1, 5, 59, 60)], start=5, end=60)
        self.assertEqual(result["groups"]["all"]["samples"], 2)
        self.assertEqual(result["measurement_window_s"], {"start_inclusive": 5, "end_exclusive": 60})


if __name__ == "__main__":
    unittest.main()
