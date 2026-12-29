"""Read ZDEM particle and undirected bond snapshots."""
from dataclasses import dataclass, field
from math import isfinite
from pathlib import Path
import re

import numpy as np


@dataclass
class ParsedTimestep:
    timestep: int
    bond_pairs: np.ndarray
    particle_xy: np.ndarray
    particle_radii: np.ndarray
    particle_ids: np.ndarray
    particle_colors: list[str] = field(default_factory=list)
    walls: tuple = ()
    alive: np.ndarray | None = None


@dataclass
class BaselineData:
    particle_ids: np.ndarray
    particle_xy: np.ndarray
    particle_radii: np.ndarray
    particle_colors: list[str]
    bond_pairs: np.ndarray
    id_to_index: dict[int, int]
    timestep: int | None = None
    walls: tuple = ()


def discover_snapshots(data_dir):
    baselines, frames = [], []
    for path in Path(data_dir).iterdir():
        match = re.fullmatch(r'all_(\d+)(_ini)?\.dat', path.name)
        if match and path.is_file():
            group = baselines if match[2] else frames
            group.append((int(match[1]), path.name))
    return sorted(baselines), sorted(frames)


def reference_steps(data_dir):
    baselines, frames = discover_snapshots(data_dir)
    return [s for s, _ in baselines if frames and s < frames[-1][0]]


def automatic_reference(baselines, frames):
    # A process snapshot sharing an initialization step can describe preparation.
    # Use the last initialization before the first process-only snapshot.
    steps = {s for s, _ in baselines}
    first = next((s for s, _ in frames if s not in steps and s > baselines[0][0]), None)
    if first is None:
        return baselines[0][0]
    return max(s for s in steps if s < first)


def time_slice(frames, start=None, end=None):
    if start is not None and end is not None and start > end:
        raise ValueError('起始步不能大于结束步。')
    indices = [i for i, (s, _) in enumerate(frames) if (start is None or start <= s) and (end is None or s <= end)]
    if not indices:
        raise ValueError('所选范围内没有过程帧，请调整起始步或结束步。')
    return slice(indices[0], indices[-1] + 1)


def scan_directory(data_dir, baseline_step=None):
    baselines, frames = discover_snapshots(data_dir)
    if not baselines:
        return '', []
    start = automatic_reference(baselines, frames) if baseline_step is None else baseline_step
    matches = [name for s, name in baselines if s == start]
    if not matches:
        raise ValueError(f'找不到第 {start} 步的基准文件。')
    name = matches[0]
    frames = [frame for frame in frames if frame[0] > start]
    if len({step for step, _ in frames}) != len(frames) or sum(s == start for s, _ in baselines) > 1:
        raise ValueError('同一时间步有多份文件，请只保留一份。')
    return name, frames


def _read(file_path, target_group):
    particles, bonds, sections = {}, [], set()
    walls = []
    section = None
    group = target_group.strip() or 'ALL'
    all_groups = group.upper() == 'ALL'
    min_id, max_id = -(2**63), 2**63 - 1
    with open(file_path, encoding='utf-8-sig', errors='replace') as source:
        for line_no, line in enumerate(source, 1):
            if '...' in line:
                header = line.lower()
                section = next((key for key in ('ball data', 'bond data') if key in header and 'wall' not in header), None)
                if header.strip().strip('. ').strip() == 'wall data':
                    section = 'walls'
                sections.add(section)
                continue
            if not section:
                continue
            if section == 'walls':
                fields = line.split()
                if fields[:2] == ['index', 'id'] and fields[2:6] != ['P1[0]', 'P1[1]', 'P2[0]', 'P2[1]']:
                    section = None
                elif len(fields) >= 6 and fields[0].isdigit():
                    try:
                        segment = tuple(map(float, fields[2:6]))
                        if all(map(isfinite, segment)):
                            walls.append(segment)
                    except ValueError as exc:
                        raise ValueError(f'{Path(file_path).name} 第 {line_no} 行墙体坐标有误。') from exc
                continue
            fields = line.split(None, 6 if section == 'ball data' else 2)
            if section == 'ball data' and fields[:2] == ['index', 'id'] and fields[2:4] != ['x', 'y']:
                section = None  # Material properties and velocities follow the geometry table.
                continue
            if not fields or fields[0][0] not in '0123456789+-':
                continue
            try:
                if section == 'bond data':
                    a, b = map(int, fields[:2])
                    if a != b:
                        bonds.append((a, b) if a < b else (b, a))
                    continue
                color = fields[5]
                if not all_groups and color != group:
                    continue
                pid = int(fields[1])
                x, y, radius = float(fields[2]), float(fields[3]), float(fields[4])
                if not (isfinite(x) and isfinite(y) and isfinite(radius)) or radius < 0 or pid in particles or not min_id <= pid <= max_id:
                    raise ValueError
                particles[pid] = (x, y, radius, color)
            except (IndexError, ValueError) as exc:
                raise ValueError(f'{Path(file_path).name} 第 {line_no} 行数据有误，请检查颗粒或粘结记录。') from exc
    if not {'ball data', 'bond data'} <= sections:
        raise ValueError(f'{Path(file_path).name} 缺少颗粒或粘结区块，请重新导出。')
    return particles, {(a, b) for a, b in bonds if a in particles and b in particles}, tuple(walls)


def _arrays(particles, pairs):
    coords = np.array([row[:3] for row in particles.values()], dtype=float).reshape(-1, 3)
    return (np.fromiter(particles, np.int64), coords[:, :2], coords[:, 2],
            np.array(sorted(pairs), dtype=np.int64).reshape(-1, 2))


def parse_baseline(file_path, target_group='ALL'):
    particles, pairs, walls = _read(file_path, target_group)
    ids, xy, radii, bonds = _arrays(particles, pairs)
    return BaselineData(ids, xy, radii, [row[3] for row in particles.values()], bonds,
                        {pid: i for i, pid in enumerate(particles)}, walls=walls)


def parse_timestep(file_path, timestep, target_group='ALL'):
    particles, pairs, walls = _read(file_path, target_group)
    ids, xy, radii, bonds = _arrays(particles, pairs)
    return ParsedTimestep(timestep, bonds, xy, radii, ids, [row[3] for row in particles.values()], walls)


def iter_bond_sets(data_dir, file_list, target_group, capture=None):
    for step, name in file_list:
        particles, bonds, walls = _read(Path(data_dir) / name, target_group)
        if capture is not None:
            ids, xy, radii, empty = _arrays(particles, ())
            colors = np.asarray([row[3] for row in particles.values()])
            capture(ParsedTimestep(step, empty, xy, radii, ids, colors, walls), bonds)
        yield step, bonds


def load_directory(directory, group, baseline_step=None):
    name, frames = scan_directory(directory, baseline_step)
    if not name or not frames:
        raise ValueError('请选择同时包含初始状态 all_*_ini.dat 和后续时间步 all_*.dat 的文件夹。')
    baseline = parse_baseline(Path(directory) / name, group)
    baseline.timestep = int(name.split('_')[1])
    if baseline_step is None and not len(baseline.bond_pairs):
        for candidate in reference_steps(directory):
            if candidate > baseline.timestep:
                name, frames = scan_directory(directory, candidate)
                baseline = parse_baseline(Path(directory) / name, group)
                baseline.timestep = candidate
                if len(baseline.bond_pairs):
                    break
    if not len(baseline.bond_pairs):
        raise ValueError('初始状态没有可分析的粘结，请检查文件或改选全部颗粒。')
    return baseline, frames


def iter_timesteps(data_dir, file_list, target_group='ALL'):
    for step, name in file_list:
        yield parse_timestep(Path(data_dir) / name, step, target_group)


def parse_all_timesteps(data_dir, file_list, target_group='ALL'):
    return list(iter_timesteps(data_dir, file_list, target_group))
