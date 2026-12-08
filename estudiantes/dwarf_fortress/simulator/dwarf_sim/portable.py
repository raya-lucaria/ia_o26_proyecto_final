"""Small observation/action boundary shared by simulator and read-only DFHack."""
from __future__ import annotations

from abc import ABC, abstractmethod
from collections import defaultdict
from pathlib import Path

from .engine import SurvivalSimulator
from .measurement import load_snapshot
from .real_probe import probe_game

ACTION_TYPES = ('WAIT', 'BREW', 'MAKE_BARREL')


def validate_action(action, supported):
    actions = action if isinstance(action, list) else [action]
    if not actions or len(actions) > 6:
        raise ValueError('Expected 1..6 actions')
    for a in actions:
        if not isinstance(a, dict) or a.get('type') not in ACTION_TYPES:
            raise ValueError('Unknown portable action')
        if set(a) - {'type', 'quantity'}:
            raise ValueError('Unknown action field')
        n = a.get('quantity', 1)
        if type(n) is not int or not 1 <= n <= 30:
            raise ValueError('quantity must be an integer in 1..30')
        if a['type'] == 'WAIT' and n != 1:
            raise ValueError('WAIT quantity must be 1')
        if not supported[a['type']]:
            raise NotImplementedError(a['type'] + ' is not supported by this adapter')
    return action


def _base(source, year, tick, paused, ids, inventory, barrels, empty_barrels, drinks, orders,
          supported, unavailable):
    return {
        'schema_version': 1, 'source': source,
        'time': {'year': year, 'year_tick': tick, 'absolute_ticks': None},
        'population': {'current_citizen_ids': sorted(ids), 'original_ids': None,
                       'original_alive': None},
        'inventory': {'by_type': inventory, 'accessible_units': None},
        'storage': {'barrels_total': barrels, 'empty_unflagged_barrels': empty_barrels,
                    'drink_units_total': drinks, 'drink_units_accessible': None},
        'production': {'queued_orders': orders, 'ongoing_jobs': None,
                       'completed_jobs': None},
        'infrastructure': {'workshops': None},
        'status': {'paused': paused},
        'supported_actions': supported,
        'unavailable': sorted(unavailable),
    }


def from_real_snapshot(snapshot):
    if snapshot.get('source') != 'real_dfhack_read_only':
        raise ValueError('Expected a real DFHack snapshot')
    if not all(snapshot.get(k) for k in ('world', 'map', 'fort')):
        raise ValueError('Loaded Fortress Mode snapshot required')
    inventory = defaultdict(lambda: {'total_units': 0, 'unflagged_units': 0})
    for item in snapshot['items']:
        row = inventory[item['type']]
        row['total_units'] += item['units']
        if not (item['forbidden'] or item['in_job'] or item['rotten']):
            row['unflagged_units'] += item['units']
    if snapshot.get('items_partial'):
        inventory = None
    else:
        inventory = dict(inventory)
    barrels = sum(i['type'] == 'BARREL' for i in snapshot['items']) if inventory is not None else None
    empty = sum(i['type'] == 'BARREL' and i['contained_stacks'] == 0 and
                not (i['forbidden'] or i['in_job'] or i['rotten'])
                for i in snapshot['items']) if inventory is not None else None
    drinks = sum(i['units'] for i in snapshot['items'] if i['type'] == 'DRINK') if inventory is not None else None
    return _base('real_dfhack_read_only', snapshot['year'], snapshot['year_tick'],
                 snapshot['paused'], [u['id'] for u in snapshot['citizens']],
                 inventory, barrels, empty, drinks, snapshot.get('orders'),
                 {'WAIT': True, 'BREW': False, 'MAKE_BARREL': False},
                 ['absolute_ticks', 'original_citizens', 'accessible_units',
                  'drink_units_accessible',
                  'ongoing_jobs', 'completed_jobs', 'workshops',
                  'real_action_execution'] + (['inventory_totals'] if inventory is None else []))


def from_simulator(sim):
    full = sim.observe()
    inventory = defaultdict(lambda: {'total_units': 0, 'unflagged_units': 0})
    for item in sim.items:
        row = inventory[item.type]
        row['total_units'] += item.quantity
        if not (item.forbidden or item.rotten or item.reserved):
            row['unflagged_units'] += item.quantity
    result = _base('simulator_projection', full['time']['year'],
                   full['time']['year_tick'], full['status']['paused'],
                   [u['id'] for u in full['population']['all'] if u['alive']],
                   dict(inventory), len(sim.containers),
                   sum(not (x.amount or x.forbidden or x.reserved_job)
                       for x in sim.containers),
                   full['storage']['drink_units_total'],
                   None, {'WAIT': True, 'BREW': True, 'MAKE_BARREL': True},
                   ['absolute_ticks', 'original_citizens', 'accessible_units',
                    'drink_units_accessible',
                    'ongoing_jobs', 'completed_jobs', 'workshops'])
    return result


class PortableEnvironment(ABC):
    @abstractmethod
    def reset(self, *, seed=None): ...

    @abstractmethod
    def observe(self): ...

    @abstractmethod
    def step(self, action): ...


class PortableSimulator(PortableEnvironment):
    def __init__(self, config):
        self.sim = SurvivalSimulator(config)

    def reset(self, *, seed=None):
        _, info = self.sim.reset(seed=seed)
        return self.observe(), info

    def observe(self):
        return from_simulator(self.sim)

    def step(self, action):
        validate_action(action, self.observe()['supported_actions'])
        _, reward, terminated, truncated, info = self.sim.step(action)
        return self.observe(), reward, terminated, truncated, info


class ReadOnlyDFHack(PortableEnvironment):
    def __init__(self, df_root=None, snapshot_path=None):
        if (df_root is None) == (snapshot_path is None):
            raise ValueError('Provide exactly one of df_root or snapshot_path')
        self.df_root = df_root
        self.snapshot_path = Path(snapshot_path) if snapshot_path else None

    def observe(self):
        snap = (load_snapshot(self.snapshot_path) if self.snapshot_path
                else probe_game(self.df_root))
        if 'source' not in snap:
            snap['source'] = 'real_dfhack_read_only'
        return from_real_snapshot(snap)

    def reset(self, *, seed=None):
        raise NotImplementedError('Real save reset is not implemented')

    def step(self, action):
        validate_action(action, self.observe()['supported_actions'])
        raise NotImplementedError('Real time advancement and order execution are not implemented')


class PortableThresholdPolicy:
    """Conservative threshold example over the shared portable observation."""
    def reset(self, observation, config):
        pass

    def act(self, observation):
        supported = observation['supported_actions']
        stock = observation['inventory']['by_type']
        if stock is None:
            return {'type': 'WAIT'}
        units = lambda kind: stock.get(kind, {}).get('unflagged_units', 0)
        drinks = observation['storage']['drink_units_total']
        barrels = observation['storage']['barrels_total']
        if (supported['BREW'] and drinks is not None and drinks < 45
                and units('PLANT') > 0 and barrels is not None and barrels > 0):
            return {'type': 'BREW', 'quantity': 1}
        if (supported['MAKE_BARREL'] and barrels is not None and barrels < 2
                and units('WOOD') > 0):
            return {'type': 'MAKE_BARREL', 'quantity': 1}
        return {'type': 'WAIT'}
