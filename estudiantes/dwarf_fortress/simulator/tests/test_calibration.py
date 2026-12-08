import tempfile
from pathlib import Path
import unittest
from dwarf_sim.calibration import summarize_csv

class TestCalibration(unittest.TestCase):
    def test_measured_rate_and_time(self):
        with tempfile.TemporaryDirectory() as td:
            p=Path(td)/"real.csv"
            p.write_text("process,duration_ticks,input_units,output_units,dwarf_days,consumed_units,worker_skill,notes\n"
                         "brew,2400,5,25,,,3,first\n"
                         "brew,3600,4,20,,,1,second\n"
                         "food_consumption,,,,70,6,,\n"
                         "food_consumption,,,,30,3,,\n")
            d=summarize_csv(p)
            self.assertEqual(d["processes"]["brew"]["duration_days_mean"],2.5)
            self.assertEqual(d["processes"]["brew"]["output_per_input"],5)
            self.assertAlmostEqual(d["processes"]["food_consumption"]["units_per_dwarf_day"],.09)

    def test_no_auto_claims_without_data(self):
        with tempfile.TemporaryDirectory() as td:
            p=Path(td)/"empty.csv"
            p.write_text("process,duration_ticks,input_units,output_units,dwarf_days,consumed_units,worker_skill,notes\n")
            d=summarize_csv(p)
            self.assertEqual(d["record_count"],0)
            self.assertEqual(d["processes"],{})

if __name__=="__main__":unittest.main()
