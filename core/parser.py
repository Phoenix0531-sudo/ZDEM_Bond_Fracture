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


@dataclass
class BaselineData:
    particle_ids: np.ndarray
    particle_xy: np.ndarray
    particle_radii: np.ndarray
    particle_colors: list[str]
    bond_pairs: np.ndarray
    id_to_index: dict[int, int]


def scan_directory(data_dir):
    baselines, frames = [], []
    for path in Path(data_dir).iterdir():
        match = re.fullmatch(r'all_(\d+)(_ini)?\.dat', path.name)
        if match and path.is_file():
            group = baselines if match[2] else frames
            group.append((int(match[1]), path.name))
    if not baselines:
        return '', []
    start, name = max(baselines)
    frames = sorted(frame for frame in frames if frame[0] > start)
    if len({step for step, _ in frames}) != len(frames) or sum(s == start for s, _ in baselines) > 1:
        raise ValueError('同一时间步有多份文件，请只保留一份。')
    return name, frames


def _read(file_path, target_group):
    particles, bonds, sections = {}, [], set()
    section = None
    group = target_group.strip() or 'ALL'
    all_groups = group.upper() == 'ALL'
    min_id, max_id = -(2**63), 2**63 - 1
    with open(file_path, encoding='utf-8-sig', errors='replace') as source:
        for line_no, line in enumerate(source, 1):
            if '...' in line:
                header = line.lower()
                section = next((key for key in ('ball data', 'bond data') if key in header and 'wall' not in header), None)
                sections.add(section)
                continue
            if not section:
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
    return particles, {(a, b) for a, b in bonds if a in particles and b in particles}


def _arrays(particles, pairs):
    coords = np.array([row[:3] for row in particles.values()], dtype=float).reshape(-1, 3)
    return (np.fromiter(particles, np.int64), coords[:, :2], coords[:, 2],
            np.array(sorted(pairs), dtype=np.int64).reshape(-1, 2))


def parse_baseline(file_path, target_group='ALL'):
    particles, pairs = _read(file_path, target_group)
    ids, xy, radii, bonds = _arrays(particles, pairs)
    return BaselineData(ids, xy, radii, [row[3] for row in particles.values()], bonds,
                        {pid: i for i, pid in enumerate(particles)})


def parse_timestep(file_path, timestep, target_group='ALL'):
    particles, pairs = _read(file_path, target_group)
    ids, xy, radii, bonds = _arrays(particles, pairs)
    return ParsedTimestep(timestep, bonds, xy, radii, ids, [row[3] for row in particles.values()])


def iter_bond_sets(data_dir, file_list, target_group):
    for step, name in file_list:
        _, bonds = _read(Path(data_dir) / name, target_group)
        yield step, bonds


def load_directory(directory, group):
    name, frames = scan_directory(directory)
    if not name or not frames:
        raise ValueError('请选择同时包含初始状态 all_*_ini.dat 和后续时间步 all_*.dat 的文件夹。')
    baseline = parse_baseline(Path(directory) / name, group)
    if not len(baseline.bond_pairs):
        raise ValueError('初始状态没有可分析的粘结，请检查文件或改选全部颗粒。')
    return baseline, frames


def iter_timesteps(data_dir, file_list, target_group='ALL'):
    for step, name in file_list:
        yield parse_timestep(Path(data_dir) / name, step, target_group)


def parse_all_timesteps(data_dir, file_list, target_group='ALL'):
    return list(iter_timesteps(data_dir, file_list, target_group))
