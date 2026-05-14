"""
ZDEM 数据解析模块 (终极加固版)。

1. 强制墙体剔除：系统级拦截 color 为 1 和 5 的非样本颗粒 (加载板/墙体)。
2. 变形位移同步：过程步全量解析，确保位移坐标真实。
3. 精准过滤：基于第 6 列 color 属性，只保留 0 和 6 等样本核心组。
"""

from __future__ import annotations

import os
import re
import logging
from dataclasses import dataclass
from typing import TYPE_CHECKING

import numpy as np

if TYPE_CHECKING:
    pass

from core.config import AppConfig

# 区块判定常量
_SEC_NONE = 'NONE'
_SEC_BALL = 'BALL'
_SEC_BOND = 'BOND'
_SEC_SKIP = 'SKIP'


@dataclass
class BaselineData:
    """初始化基准状态数据容器。"""
    particle_ids: np.ndarray        # (N,) int64
    particle_xy: np.ndarray         # (N, 2) float64
    particle_radii: np.ndarray      # (N,) float64
    particle_colors: list[str]      # 颗粒分组 (颜色)
    bond_pairs: np.ndarray          # (M, 2) int64 (ID 对)
    id_to_index: dict[int, int]     # ID -> 行索引映射


@dataclass
class ParsedTimestep:
    """时间步解析数据，包含变形后的颗粒位置。"""
    timestep: int
    bond_pairs: np.ndarray          # 存活的粘结对 (M, 2)
    particle_xy: np.ndarray         # 当前步变形后的坐标 (N, 2)
    particle_radii: np.ndarray      # 对应步的半径 (N,)
    particle_ids: np.ndarray        # 当前步的颗粒 ID 序列 (N,)


def scan_directory(data_dir: str) -> tuple[str, list[tuple[int, str]]]:
    """扫描目录，获取基准步与过程步列表。"""
    all_files = os.listdir(data_dir)
    ini_files = [f for f in all_files if f.endswith('_ini.dat') and f.startswith('all_')]
    if not ini_files: return "", []
    
    def get_step(name: str) -> int:
        match = re.search(r'all_(\d+)', name)
        return int(match.group(1)) if match else -1
        
    ini_files.sort(key=get_step)
    baseline_file = ini_files[-1]
    base_step = get_step(baseline_file)
    
    steps_info = []
    for f in all_files:
        if f.startswith('all_') and f.endswith('.dat') and not f.endswith('_ini.dat'):
            s = get_step(f)
            if s > base_step: steps_info.append((s, f))
    
    steps_info.sort(key=lambda x: x[0])
    return baseline_file, steps_info


def _parse_file(file_path: str, target_group: str = 'ALL', need_particles: bool = True):
    """底层解析引擎：执行强力数据过滤与状态机。"""
    p_ids: list[int] = []
    p_x: list[float] = []
    p_y: list[float] = []
    p_radii: list[float] = []
    p_colors: list[str] = []
    b_pairs: list[tuple[int, int]] = []

    t_group = target_group.upper()
    section = _SEC_NONE
    
    if not os.path.exists(file_path):
        return p_ids, p_x, p_y, p_radii, p_colors, b_pairs

    with open(file_path, 'r', encoding='utf-8', errors='replace') as fh:
        for raw_line in fh:
            line = raw_line.strip()
            if not line: continue

            # ── 状态机切换：显式拦截 Wall 相关的区块 ──
            if '...' in line:
                lower = line.lower()
                if 'ball data' in lower:
                    section = _SEC_BALL if need_particles else _SEC_SKIP
                elif 'bond data' in lower:
                    section = _SEC_BOND
                elif 'wall' in lower: # 拦截 wall data 和 wall contact data
                    section = _SEC_SKIP
                else:
                    section = _SEC_SKIP
                continue

            if not line[0].isdigit(): continue
            if section == _SEC_SKIP or section == _SEC_NONE: continue

            # ── 数据行解析 ──
            parts = line.split()
            if section == _SEC_BALL:
                # 对应数据列：index(0) id(1) x(2) y(3) rad(4) color(5)
                if len(parts) < 6: continue
                try:
                    clr = str(parts[5])
                    # 1. 强制墙体剔除：黑名单拦截 (AppConfig 配置)
                    if clr in AppConfig.WALL_COLORS:
                        continue
                    
                    # 2. 目标组别过滤 (如果用户指定了 color)
                    if t_group != 'ALL' and clr != target_group:
                        continue

                    xv, yv = float(parts[2].lower()), float(parts[3].lower())
                    rv = float(parts[4].lower())
                    pid = int(parts[1])

                    # 3. 物理噪音清洗 (使用配置的阈值)
                    if abs(xv) > AppConfig.COORD_OUTLIER_THRESHOLD or \
                       abs(yv) > AppConfig.COORD_OUTLIER_THRESHOLD:
                        continue

                    p_ids.append(pid); p_x.append(xv); p_y.append(yv); p_radii.append(rv); p_colors.append(clr)
                except (ValueError, IndexError): continue

            elif section == _SEC_BOND:
                # 对应数据列：id1(0) id2(1)
                if len(parts) < 2: continue
                try:
                    b_pairs.append((int(parts[0]), int(parts[1])))
                except (ValueError, IndexError): continue

    return p_ids, p_x, p_y, p_radii, p_colors, b_pairs


def parse_baseline(file_path: str, target_group: str = 'ALL') -> BaselineData:
    """初始化分析基准。"""
    p_ids, p_x, p_y, r, c, b = _parse_file(file_path, target_group, True)
    
    particle_xy = np.column_stack((p_x, p_y)).astype(np.float64)
    p_ids_arr   = np.array(p_ids, dtype=np.int64)
    b_pairs_arr = np.array(b, dtype=np.int64)
    id_to_index = {pid: i for i, pid in enumerate(p_ids)}

    if len(p_ids) > 0:
        logging.info("颗粒场解析成功: 已成功拦截墙体约束，并导入 %d 组样本本体单元。", len(p_ids))
    
    return BaselineData(
        particle_ids=p_ids_arr, particle_xy=particle_xy,
        particle_radii=np.array(r, dtype=np.float64),
        particle_colors=c, bond_pairs=b_pairs_arr, id_to_index=id_to_index
    )


def parse_timestep(file_path: str, timestep: int, target_group: str = 'ALL') -> ParsedTimestep:
    """单步变形位移状态解析。"""
    ids, px, py, r, _, b = _parse_file(file_path, target_group, True)
    return ParsedTimestep(
        timestep=timestep,
        bond_pairs=np.array(b, dtype=np.int64),
        particle_xy=np.column_stack((px, py)).astype(np.float64),
        particle_radii=np.array(r, dtype=np.float64),
        particle_ids=np.array(ids, dtype=np.int64)
    )


def parse_all_timesteps(data_dir: str, file_list: list[tuple[int, str]], target_group: str = 'ALL') -> list[ParsedTimestep]:
    """批量同步所有位移轨迹。"""
    results = []
    logging.info("序列扫描启动: 正在提取 %d 组时空演化快照库...", len(file_list))
    for ts, fn in file_list:
        fpath = os.path.join(data_dir, fn)
        results.append(parse_timestep(fpath, ts, target_group))
    return results
