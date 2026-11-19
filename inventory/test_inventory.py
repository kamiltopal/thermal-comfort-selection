"""Minimal, fully offline sanity tests for the data inventory.
Run: python -m unittest test_inventory.py -v
"""
import unittest
import tempfile
import subprocess
import sys
import json
from pathlib import Path
import pandas as pd
from inventory import normalize_pref, normalize_tsv


class InventoryTests(unittest.TestCase):
    def test_labels(self):
        x = normalize_tsv(pd.Series([-3, 0, 3, 2.5, 4, None, "-2"]))
        self.assertEqual([None if pd.isna(v) else int(v) for v in x], [-3, 0, 3, None, None, None, -2])
        y = normalize_pref(pd.Series([" Cooler ", "No Change", "WARMER", "different", None]))
        self.assertEqual([None if pd.isna(v) else str(v) for v in y], ["cooler", "no change", "warmer", None, None])

    def test_counts_and_study_handling(self):
        with tempfile.TemporaryDirectory() as td:
            td = Path(td)
            x = pd.DataFrame([
                {"building_id": 1, "thermal_sensation": -2, "thermal_preference": "warmer", "ta": 21, "tr": 22, "rh": 40, "vel": 0.1, "met": 1.2, "clo": 0.6, "season": "winter"},
                {"building_id": 1, "thermal_sensation": 0, "thermal_preference": "no change", "ta": 22, "tr": 23, "rh": 42, "vel": 0.1, "met": 1.2, "clo": 0.6, "season": "winter"},
                {"building_id": 2, "thermal_sensation": 2, "thermal_preference": None, "ta": 28, "rh": 60, "season": "summer"},
                {"building_id": 3, "thermal_sensation": None, "thermal_preference": "cooler", "ta": 24, "rh": 60, "season": "summer"},
                {"building_id": 3, "thermal_sensation": 4, "thermal_preference": "cooler", "ta": 24, "rh": 60, "season": "summer"},
            ])
            m = pd.DataFrame([
                {"building_id": 1, "publication": "Paper A", "climate": "tropical", "building_type": "office", "country": "x", "cooling_type": "air conditioned"},
                {"building_id": 2, "publication": "Paper B", "climate": "dry", "building_type": "office", "country": "y", "cooling_type": "naturally ventilated"},
                {"building_id": 3, "publication": None, "climate": "dry", "building_type": "home", "country": "y", "cooling_type": "mixed mode"},
            ])
            x.to_csv(td / "measurements.csv", index=False)
            m.to_csv(td / "metadata.csv", index=False)
            result = subprocess.run([sys.executable, str(Path(__file__).parent / "inventory.py"),
                                     "--measurements", str(td / "measurements.csv"),
                                     "--metadata", str(td / "metadata.csv"),
                                     "--out", str(td / "out")], capture_output=True, text=True, check=True)
            j = json.loads((td / "out" / "provenance.json").read_text(encoding="utf-8"))
            d = j["counts"]
            self.assertEqual(d["all_records"], 5)
            self.assertEqual(d["valid_tsv"], 3)
            self.assertEqual(d["valid_preference"], 4)
            self.assertEqual(d["paired_tsv_preference"], 2)
            self.assertEqual(d["paired_full_six"], 2)
            self.assertEqual(d["distinct_known_publications_paired"], 1)
            self.assertEqual(d["invalid_nonmissing_tsv"], 1)
            ctab = pd.read_csv(td / "out" / "tsv_preference_counts.csv")
            self.assertEqual(int(ctab.warmer.sum()), 1)
            self.assertEqual(int(ctab["no change"].sum()), 1)

if __name__ == "__main__":
    unittest.main()
