"""Bond topology and damage reports shared by all three views."""
import csv
from dataclasses import dataclass, fields, replace
from pathlib import Path
from tempfile import NamedTemporaryFile

import numpy as np
from core.parser import iter_bond_sets, time_slice


def export_series(directory, group, baseline, frames, start=None, end=None):
    rows = analyze_directory(directory, group, baseline, frames, start, end)
    output = Path(directory) / 'results' / 'damage_evolution.csv'
    save_damage_csv(rows, output)
    return rows, output


def build_bond_endpoint_coords(bond_pairs, particle_xy, id_to_index):
    indices = np.array([[id_to_index.get(a, -1), id_to_index.get(b, -1)]
                        for a, b in bond_pairs.tolist()], dtype=np.intp).reshape(-1, 2)
    valid = (indices >= 0).all(axis=1)
    a, b = indices[valid].T
    return particle_xy[a], particle_xy[b], valid


def bonds_to_line_data(xy1, xy2):
    lines = np.stack((xy1, xy2), axis=1).reshape(-1, 2)
    return lines[:, 0], lines[:, 1]


def filter_particles_in_rect(p_xy, rect):
    a, b = np.array(rect).reshape(2, 2)
    return ((p_xy >= np.minimum(a, b)) & (p_xy <= np.maximum(a, b))).all(axis=1)


def filter_bonds_in_rect(xy1, xy2, rect):
    return filter_particles_in_rect(xy1, rect) & filter_particles_in_rect(xy2, rect)


def bond_set(bonds):
    return {(a, b) if a < b else (b, a) for a, b in bonds.tolist() if a != b}


def compute_broken_bonds(baseline_bonds, current_bonds):
    return bond_set(baseline_bonds) - bond_set(current_bonds)


class BondIndex:
    def __init__(self, bonds):
        self.neighbors = {}
        pairs = bonds if isinstance(bonds, set) else bond_set(bonds)
        for a, b in pairs:
            self.neighbors.setdefault(a, set()).add(b)

    def count(self, ids):
        return sum(len(neighbors & ids) for pid in ids if (neighbors := self.neighbors.get(pid)))


def region_counts(baseline, frame, ids):
    pairs = baseline.bond_pairs
    inside = np.isin(pairs, ids).all(axis=1)
    if frame.alive is None:
        current = bond_set(frame.bond_pairs)
        surviving = sum(tuple(pair) in current for pair in pairs[inside].tolist())
    else:
        surviving = np.count_nonzero(frame.alive & inside)
    initial = np.count_nonzero(inside)
    return initial, initial - surviving


def count_internal_bonds(bonds, id_set):
    return BondIndex(bonds).count(id_set)


@dataclass(frozen=True)
class DamageRow:
    timestep: int
    n_base: int
    n_alive: int
    n_broken: int
    newly_broken: int
    damage_rate: float
    damage_delta: float
    damage_velocity: float
    is_peak_velocity: bool = False


def analyze_directory(directory, group, baseline, frames, start=None, end=None, snapshots=None):
    span = time_slice(frames, start, end)
    capture = None
    if snapshots is not None:
        pairs = list(map(tuple, baseline.bond_pairs.tolist()))

        def capture(frame, bonds):
            if frame.timestep >= frames[span.start][0]:
                frame.alive = np.fromiter((pair in bonds for pair in pairs), bool, len(pairs))
                snapshots.append(frame)
    return _damage(bond_set(baseline.bond_pairs), iter_bond_sets(directory, frames[:span.stop], group, capture), span)


def compute_damage_series(baseline, timesteps):
    return _damage(bond_set(baseline.bond_pairs),
                   ((frame.timestep, bond_set(frame.bond_pairs)) for frame in timesteps))


def _damage(initial, frames, span=slice(None)):
    if not initial:
        return []
    rows, previous, step = [], initial, None
    n_base = len(initial)
    for timestep, bonds in frames:
        if step is not None and timestep <= step:
            raise ValueError('时间步必须按先后顺序排列，且不能重复。')
        alive = initial & bonds
        broken = n_base - len(alive)
        newly = len(previous - alive)
        delta = max(0, len(previous) - len(alive)) / n_base
        velocity = delta / (timestep - step) if step is not None else 0.0
        rows.append(DamageRow(timestep, n_base, len(alive), broken, newly,
                              broken / n_base, delta, velocity))
        previous, step = alive, timestep
    rows = rows[span]
    if rows:
        peak = max(range(len(rows)), key=lambda i: rows[i].damage_velocity)
        if rows[peak].damage_velocity > 0:
            rows[peak] = replace(rows[peak], is_peak_velocity=True)
    return rows


def write_csv(out_path, rows, encoding='utf-8'):
    path = Path(out_path)
    path.parent.mkdir(parents=True, exist_ok=True)
    file = NamedTemporaryFile(dir=path.parent, encoding=encoding, newline='', mode='w', delete=False)
    temporary = Path(file.name)
    try:
        with file:
            csv.writer(file).writerows(rows)
        temporary.replace(path)
    finally:
        temporary.unlink(missing_ok=True)


def save_damage_csv(rows, out_path):
    def records():
        yield [field.name for field in fields(DamageRow)]
        for row in rows:
            yield (row.timestep, row.n_base, row.n_alive, row.n_broken, row.newly_broken,
                   f'{row.damage_rate:.8f}', f'{row.damage_delta:.8f}', f'{row.damage_velocity:.12f}',
                   int(row.is_peak_velocity))
    write_csv(out_path, records())
