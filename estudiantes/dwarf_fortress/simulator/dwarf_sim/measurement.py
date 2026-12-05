"""Compare read-only observations without treating stock loss as consumption."""
from __future__ import annotations

from collections import defaultdict
from datetime import datetime
import json
from pathlib import Path

from .real_probe import TICKS_PER_YEAR, parse_probe, BEGIN, END
from .constants import TICKS_PER_DAY


def load_snapshot(path):
    p = Path(path)
    obj = json.loads(p.read_text(encoding='utf-8'))
    if not isinstance(obj, dict) or obj.get('schema_version') != 1:
        raise ValueError(f'Unsupported snapshot schema: {p}')
    if obj.get('source') not in ('real_dfhack_read_only', 'synthetic_fixture'):
        raise ValueError(f'Unknown snapshot provenance: {p}')
    try:
        dt = datetime.fromisoformat(obj['captured_at'])
    except (KeyError, TypeError, ValueError) as ex:
        raise ValueError(f'Invalid capture timestamp: {p}') from ex
    if dt.tzinfo is None:
        raise ValueError(f'Capture timestamp lacks timezone: {p}')
    # Reuse transport schema validation, including clock and item checks.
    parse_probe(BEGIN + '\n' + json.dumps(obj) + '\n' + END)
    return obj


def _stock(items):
    by_kind = defaultdict(lambda: {'units': 0, 'flag_usable_units': 0, 'stacks': 0})
    for item in items:
        key = item['type'] + '|' + item['material']
        row = by_kind[key]
        row['units'] += item['units']
        row['stacks'] += 1
        if not (item['forbidden'] or item['in_job'] or item['rotten']):
            row['flag_usable_units'] += item['units']
    return by_kind


def _occupancy(items):
    contents = defaultdict(list)
    for item in items:
        if item.get('container_id') is not None:
            contents[item['container_id']].append(item['id'])
    return {str(item['id']): {'type': item['type'],
                              'contained_item_ids': sorted(contents[item['id']]),
                              'occupied': bool(contents[item['id']])}
            for item in items if item.get('contained_stacks', 0) or item['id'] in contents
            or item['type'] in ('BARREL', 'BIN', 'POT', 'TOOL')}


def compare(before, after, before_path=None, after_path=None):
    if before['source'] != after['source']:
        raise ValueError('Cannot mix real and synthetic snapshots')
    if not all(s.get(k) for s in (before, after) for k in ('world', 'map', 'fort')):
        raise ValueError('Both snapshots require a loaded fortress')
    if before.get('df_version') != after.get('df_version'):
        raise ValueError('Game versions differ')
    if before.get('world_folder') != after.get('world_folder'):
        raise ValueError('World folders differ')
    elapsed = ((after['year'] - before['year']) * TICKS_PER_YEAR
               + after['year_tick'] - before['year_tick'])
    if elapsed < 0:
        raise ValueError('After game clock precedes before')
    if datetime.fromisoformat(after['captured_at']) < datetime.fromisoformat(before['captured_at']):
        raise ValueError('After capture timestamp precedes before')
    bitems = {i['id']: i for i in before['items']}
    aitems = {i['id']: i for i in after['items']}
    added = sorted(aitems.keys() - bitems.keys())
    removed = sorted(bitems.keys() - aitems.keys())
    common = bitems.keys() & aitems.keys()
    changed = [{'id': id, 'before_units': bitems[id]['units'],
                'after_units': aitems[id]['units'],
                'before_container_id': bitems[id].get('container_id'),
                'after_container_id': aitems[id].get('container_id')}
               for id in sorted(common) if
               bitems[id]['units'] != aitems[id]['units'] or
               bitems[id].get('container_id') != aitems[id].get('container_id')]
    bs, aa = _stock(before['items']), _stock(after['items'])
    stock = {key: {'before': dict(bs[key]), 'after': dict(aa[key]),
                   'delta_units': aa[key]['units'] - bs[key]['units']}
             for key in sorted(bs.keys() | aa.keys())}
    bc, ac = _occupancy(before['items']), _occupancy(after['items'])
    occupancy = [{'container_id': key, 'before': bc.get(key), 'after': ac.get(key)}
                 for key in sorted(bc.keys() | ac.keys())
                 if bc.get(key) != ac.get(key)]
    bpeople = {u['id'] for u in before['citizens']}
    apeople = {u['id'] for u in after['citizens']}
    known_after = {u['id']: u['alive'] for u in after.get('unit_status', [])}
    confirmed_dead = sorted(id for id in bpeople - apeople if known_after.get(id) is False)
    missing_unknown = sorted(id for id in bpeople - apeople if id not in confirmed_dead)
    confounders = []
    if added: confounders.append('new_item_ids: production, brewing, harvesting, trade or stack splitting possible')
    if removed: confounders.append('missing_item_ids: consumption, spoilage, trade or stack merging possible')
    if occupancy: confounders.append('hauling_or_containment_changed')
    if any(i['rotten'] for i in after['items']): confounders.append('rotten_items_present')
    if any(i['in_job'] for i in before['items'] + after['items']):
        confounders.append('items_reserved_for_jobs')
    if before.get('orders') != after.get('orders'):
        confounders.append('manager_orders_changed')
    if bpeople != apeople:
        confounders.append('citizen_roster_changed: birth, death, migration or absence possible')
    if elapsed == 0: confounders.append('no_simulation_time_elapsed')
    confounders.extend(['unobserved_food_and_drink_events', 'trade_and_job_history_unavailable',
                        'path_accessibility_unverified'])
    return {
        'schema_version': 1, 'source': before['source'],
        'before_file': str(before_path) if before_path else None,
        'after_file': str(after_path) if after_path else None,
        'elapsed_ticks': elapsed, 'elapsed_days': elapsed / TICKS_PER_DAY,
        'clock_basis': 'year_and_year_relative_tick',
        'stock_by_type_material': stock,
        'item_changes': {'added_ids': added, 'removed_ids': removed,
                         'changed_common_ids': changed},
        'container_occupancy_changes': occupancy,
        'citizens': {'baseline_ids': sorted(bpeople), 'new_ids': sorted(apeople - bpeople),
                     'confirmed_dead_ids': confirmed_dead,
                     'missing_ids_status_unknown': missing_unknown},
        'confounders': confounders,
        'consumption': {'status': 'NOT IDENTIFIABLE', 'food_units': None,
                        'drink_units': None, 'dwarf_days': None},
        'production': {'status': 'NOT IDENTIFIABLE', 'job_input_output_time': None},
        'validated_measurement_rows': [],
        'unsupported': ['path_accessibility', 'ongoing_jobs', 'workshop_subtypes',
                        'completed_job_history',
                        'job_start_finish_times', 'cause_of_missing_citizen',
                        'food_classification', 'direct_consumption_events'],
    }


def compare_files(before_path, after_path, out):
    report = compare(load_snapshot(before_path), load_snapshot(after_path),
                     before_path, after_path)
    p = Path(out)
    p.parent.mkdir(parents=True, exist_ok=True)
    if p.exists():
        raise FileExistsError(f'Report already exists: {p}')
    p.write_text(json.dumps(report, indent=2, ensure_ascii=False) + '\n',
                 encoding='utf-8')
    return report
