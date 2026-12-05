import json
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch
import subprocess

from dwarf_sim.measurement import compare, compare_files, load_snapshot
from dwarf_sim.real_probe import BEGIN, END, parse_probe, capture_named, probe_game


def item(id, kind, units, container=None, **flags):
    return dict(id=id, type=kind, subtype=-1, material='TEST:MATERIAL',
                units=units, container_id=container, contained_stacks=0,
                forbidden=flags.get('forbidden', False),
                in_job=flags.get('in_job', False), rotten=flags.get('rotten', False))


def snap(year, tick, items, time='2026-01-01T00:00:00+00:00'):
    return dict(schema_version=1, source='synthetic_fixture', captured_at=time,
                world=True, map=True, fort=True, paused=True,
                year=year, year_tick=tick, global_year_tick=tick,
                df_version='synthetic', citizens=[{'id': 1, 'alive': True}],
                items=items, orders=[], buildings=[])


class MeasurementTests(unittest.TestCase):
    def test_rollover_reconciliation_and_confounders(self):
        a = snap(5, 403100, [item(1, 'DRINK', 10, 3), item(3, 'BARREL', 1),
                              item(4, 'PLANT', 4, forbidden=True)])
        b = snap(6, 100, [item(1, 'DRINK', 7, 3), item(2, 'DRINK', 5),
                           item(3, 'BARREL', 1), item(4, 'PLANT', 4, rotten=True)],
                 '2026-01-02T00:00:00+00:00')
        r = compare(a, b)
        self.assertEqual(r['elapsed_ticks'], 200)
        self.assertEqual(r['stock_by_type_material']['DRINK|TEST:MATERIAL']['delta_units'], 2)
        self.assertEqual(r['item_changes']['added_ids'], [2])
        self.assertEqual(r['consumption']['status'], 'NOT IDENTIFIABLE')
        self.assertEqual(r['validated_measurement_rows'], [])
        self.assertIn('new_item_ids', ' '.join(r['confounders']))
        self.assertEqual(r['container_occupancy_changes'], [])
        self.assertEqual(r['stock_by_type_material']['PLANT|TEST:MATERIAL']['after']['flag_usable_units'], 0)
        reserved = compare(snap(1, 0, [item(8, 'WOOD', 2, in_job=True)]),
                           snap(1, 1, [item(8, 'WOOD', 2, in_job=True)],
                                '2026-01-02T00:00:00+00:00'))
        self.assertEqual(reserved['stock_by_type_material']['WOOD|TEST:MATERIAL']['before']['flag_usable_units'], 0)
        self.assertIn('items_reserved_for_jobs', reserved['confounders'])

    def test_containment_change_and_disappearing_citizen(self):
        a = snap(1, 0, [item(1, 'BARREL', 1), item(2, 'DRINK', 4)])
        b = snap(1, 1200, [item(1, 'BARREL', 1), item(2, 'DRINK', 4, 1)],
                 '2026-01-02T00:00:00+00:00')
        b['citizens'] = []
        r = compare(a, b)
        self.assertEqual(len(r['container_occupancy_changes']), 1)
        self.assertEqual(r['citizens']['missing_ids_status_unknown'], [1])
        self.assertIn('hauling_or_containment_changed', r['confounders'])

    def test_invalid_and_mixed_provenance(self):
        a = snap(1, 0, [])
        b = snap(0, 0, [], '2026-01-02T00:00:00+00:00')
        with self.assertRaises(ValueError):
            compare(a, b)
        b['source'] = 'real_dfhack_read_only'
        with self.assertRaises(ValueError):
            compare(a, b)
        with tempfile.TemporaryDirectory() as td:
            p = Path(td) / 'bad.json'
            p.write_text(json.dumps({**a, 'captured_at': '2026-01-01'}))
            with self.assertRaises(ValueError):
                load_snapshot(p)
            p.write_text(json.dumps({**a, 'source': 'invented'}))
            with self.assertRaises(ValueError):
                load_snapshot(p)

    def test_parser_unloaded_multiline_and_traceback(self):
        unloaded = dict(world=False, map=False, fort=False, paused=True)
        self.assertEqual(parse_probe('noise\n' + BEGIN + '\n' +
                                     json.dumps(unloaded, indent=2) + '\n' + END), unloaded)
        with self.assertRaises(RuntimeError):
            parse_probe(BEGIN + '{}'+END, '(lua command): fail', 0)
        with self.assertRaises(ValueError):
            parse_probe(BEGIN + '{} {}'+END)
        with self.assertRaises(ValueError):
            parse_probe(BEGIN + json.dumps(snap(1, 403200, [])) + END)

    def test_file_report_and_name_validation(self):
        with tempfile.TemporaryDirectory() as td:
            a, b, out = (Path(td) / n for n in ('a.json', 'b.json', 'report.json'))
            a.write_text(json.dumps(snap(1, 0, [])))
            b.write_text(json.dumps(snap(1, 1200, [], '2026-01-02T00:00:00+00:00')))
            r = compare_files(a, b, out)
            self.assertEqual(r['elapsed_days'], 1)
            with self.assertRaises(FileExistsError):
                compare_files(a, b, out)
            with self.assertRaises(ValueError):
                capture_named(td, '../unsafe')

    def test_timeout_is_bounded_and_reported(self):
        with tempfile.TemporaryDirectory() as td:
            hack = Path(td) / 'hack'
            hack.mkdir()
            (hack / 'dfhack-run.exe').touch()
            with self.assertRaises(ValueError):
                probe_game(td, timeout=0)
            with patch('dwarf_sim.real_probe.subprocess.run',
                       side_effect=subprocess.TimeoutExpired('dfhack-run', 1)):
                with self.assertRaises(TimeoutError):
                    probe_game(td, timeout=1)


if __name__ == '__main__':
    unittest.main()
