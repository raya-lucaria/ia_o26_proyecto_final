import importlib.util
from pathlib import Path
import tempfile
import unittest


path = Path(__file__).resolve().parents[1] / "training" / "evaluation" / "plot_evolution.py"
spec = importlib.util.spec_from_file_location("plot_evolution", path)
plot_evolution = importlib.util.module_from_spec(spec)
spec.loader.exec_module(plot_evolution)

CSV = """generation,phase,best,mean,std,win_chase,win_edge,win_random,win_passive,timeout_rate,diversity,seconds
0,1,0.5,0.1,0.2,0.5,0.5,1,1,0.2,1.3,20
1,1,0.7,0.2,0.2,0.6,0.5,1,1,0.1,1.2,19
2,2,0.9,0.4,0.3,0.8,0.7,1,1,0.05,1.1,18
"""


class PlotEvolutionTest(unittest.TestCase):
    def test_reads_rows_and_finds_phase_switch(self):
        rows = plot_evolution.read_rows(CSV.splitlines())
        self.assertEqual([row["generation"] for row in rows], [0, 1, 2])
        self.assertEqual(plot_evolution.phase_switch(rows), 2)

    def test_writes_both_figures(self):
        with tempfile.TemporaryDirectory() as folder:
            run = Path(folder)
            (run / "generations.csv").write_text(CSV, encoding="utf-8")
            written = plot_evolution.plot(run)
            self.assertEqual(sorted(p.name for p in written), ["fitness.png", "winrates.png"])
            for figure in written:
                self.assertGreater(figure.stat().st_size, 1000)

    def test_multi_fighter_columns_only_when_present(self):
        old = plot_evolution.read_rows(CSV.splitlines())
        self.assertEqual([name for name, _ in plot_evolution.opponent_columns(old)],
                         ["chase", "edge", "random", "passive"])
        new_csv = CSV.splitlines()
        new_csv[0] += ",win_ffa3,win_ffa4"
        new_csv[1:] = [line + ",0.5,0.25" for line in new_csv[1:]]
        new = plot_evolution.read_rows(new_csv)
        columns = [column for _, column in plot_evolution.opponent_columns(new)]
        self.assertEqual(columns[-2:], ["win_ffa3", "win_ffa4"])

    def test_moving_average_uses_available_window_at_start(self):
        self.assertEqual(plot_evolution.moving_average([0, 1, 0, 1], 2), [0, .5, .5, .5])
        self.assertEqual(plot_evolution.moving_average([1, 0, 0], 5), [1, .5, 1 / 3])

    def test_splits_duels_from_groups_with_short_names(self):
        header = ("generation,phase,best,mean,std,timeout_rate,diversity,seconds,win_model:NN_V4_10M,win_brawler:2,"
                  "win_model:NN_V4_10M+brawler:2,win_model:NN_V4_10M+brawler:2+brawler:3")
        rows = plot_evolution.read_rows([header, "0,2,0,0,0,0,0,1,1,0,0.5,0"])
        duels, groups = plot_evolution.split_columns(plot_evolution.opponent_columns(rows))
        self.assertEqual([name for name, _ in duels], ["NN_V4_10M", "brawler:2"])
        self.assertEqual([name for name, _ in groups], ["NN_V4_10M + brawler:2", "NN_V4_10M + brawler:2 + brawler:3"])
        old = plot_evolution.read_rows(CSV.splitlines()[0:1] + [CSV.splitlines()[1]])
        old_duels, old_groups = plot_evolution.split_columns(plot_evolution.opponent_columns(old))
        self.assertEqual(len(old_duels), 4)
        self.assertEqual(old_groups, [])

    def test_no_phase_switch(self):
        rows = plot_evolution.read_rows(CSV.splitlines()[:3])
        self.assertIsNone(plot_evolution.phase_switch(rows))


if __name__ == "__main__":
    unittest.main()
