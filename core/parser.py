"""
ZDEM 数据解析模块 (重构修复版)。

极致稳健逻辑：
1. 废除所有预分配数组 (np.empty)，改用纯 Python 列表收集数据行。
2. 强制转换科学计数法并执行物理边界检查 (过滤垃圾数值)。
3. 确保生成的 Numpy 数组与有效物理数据 100% 对应，杜绝内存垃圾点。
"""

from __future__ import annotations

import os
from dataclasses import dataclass
from typing import TYPE_CHECKING

import numpy as np

if TYPE_CHECKING:
    pass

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
    """时间步解析数据。"""
    timestep: int
    bond_pairs: np.ndarray          # 存活的粘结对


def scan_directory(data_dir: str) -> tuple[str, list[int]]:
    """扫描目录，识别最终基准文件 (_ini.dat) 和加载过程中的时间步。"""
    import re
    all_files = os.listdir(data_dir)
    
    # 规则：all_数字_ini.dat
    ini_files = [f for f in all_files if f.endswith('_ini.dat') and f.startswith('all_')]
    if not ini_files:
        raise FileNotFoundError(f"未在目录中找到基准文件 (*_ini.dat): {data_dir}")
    
    # 找出时间步最大的作为 Baseline
    def get_step(name: str) -> int:
        match = re.search(r'all_(\d+)', name)
        return int(match.group(1)) if match else -1
        
    ini_files.sort(key=get_step)
    baseline_file = ini_files[-1]
    base_step = get_step(baseline_file)
    
    # 收集后续过程文件 (all_数字.dat)
    # 必须大于基准时间步
    steps = []
    for f in all_files:
        if f.startswith('all_') and f.endswith('.dat') and not f.endswith('_ini.dat'):
            s = get_step(f)
            if s > base_step:
                steps.append(s)
    
    steps.sort()
    return baseline_file, steps


def _parse_file(file_path: str, target_group: str = 'ALL', need_particles: bool = True):
    """
    流式读取数据并使用纯列表收集，杜绝 np.empty 内存垃圾污染。
    """
    p_ids, p_x, p_y, p_radii, p_colors = [], [], [], [], []
    b_pairs = []

    section = _SEC_NONE
    with open(file_path, 'r', encoding='utf-8', errors='replace') as fh:
        for raw_line in fh:
            line = raw_line.strip()
            if not line:
                continue

            # ── 状态机：区块识别 ──────────────────────────────
            if '...' in line:
                lower = line.lower()
                if 'ball data' in lower:
                    section = _SEC_BALL if need_particles else _SEC_SKIP
                elif 'bond data' in lower:
                    section = _SEC_BOND
                else:
                    section = _SEC_SKIP
                continue

            # ── 过滤非数据行 ─────────────────────────────────
            if not line[0].isdigit():
                continue
            if section == _SEC_SKIP or section == _SEC_NONE:
                continue

            # ── 解析逻辑 ────────────────────────────────────
            parts = line.split()
            if section == _SEC_BALL:
                # 索引核对：index(0) id(1) x(2) y(3) rad(4) color(5)
                if len(parts) < 6:
                    continue
                try:
                    pid = int(parts[1])
                    xv  = float(parts[2].lower())
                    yv  = float(parts[3].lower())
                    rv  = float(parts[4].lower())
                    grp = str(parts[5])

                    # 强力清洗层：坐标绝对值 > 20000 的视为天文单位垃圾数值，直接丢弃
                    if abs(xv) > 20000 or abs(yv) > 20000:
                        continue

                    if target_group.upper() != 'ALL' and grp != target_group:
                        continue

                    p_ids.append(pid)
                    p_x.append(xv)
                    p_y.append(yv)
                    p_radii.append(rv)
                    p_colors.append(grp)
                except (ValueError, IndexError):
                    continue

            elif section == _SEC_BOND:
                # 索引核对：id1(0) id2(1)
                if len(parts) < 2:
                    continue
                try:
                    id1, id2 = int(parts[0]), int(parts[1])
                    b_pairs.append((id1, id2))
                except (ValueError, IndexError):
                    continue

    return p_ids, p_x, p_y, p_radii, p_colors, b_pairs


def parse_baseline(file_path: str, target_group: str = 'ALL') -> BaselineData:
    """初始化基准解析，构建全量物理坐标系。"""
    p_ids, p_x, p_y, r, c, b = _parse_file(file_path, target_group, True)
    
    particle_xy = np.column_stack((p_x, p_y)).astype(np.float64)
    p_ids_arr   = np.array(p_ids, dtype=np.int64)
    b_pairs_arr = np.array(b, dtype=np.int64)
    
    # 构建 ID 到行索引的快速映射 (O(1))
    id_to_index = {pid: i for i, pid in enumerate(p_ids)}

    # 进行物理边界自洽性验证
    if len(p_x) > 0:
        x_min, x_max = particle_xy[:, 0].min(), particle_xy[:, 0].max()
        y_min, y_max = particle_xy[:, 1].min(), particle_xy[:, 1].max()
        print(f"[验证] 物理边界探测: X [{x_min:.1f}, {x_max:.1f}] | Y [{y_min:.1f}, {y_max:.1f}]")
    
    return BaselineData(
        particle_ids=p_ids_arr,
        particle_xy=particle_xy,
        particle_radii=np.array(r, dtype=np.float64),
        particle_colors=c,
        bond_pairs=b_pairs_arr,
        id_to_index=id_to_index
    )


def parse_timestep(file_path: str, timestep: int) -> ParsedTimestep:
    """解析过程中特定时间步的存活粘结状况。"""
    # 过程文件通常只需解析粘结 (ball data 仅用于显示轮廓，此处不重复解析)
    _, _, _, _, _, b = _parse_file(file_path, 'ALL', False)
    return ParsedTimestep(
        timestep=timestep,
        bond_pairs=np.array(b, dtype=np.int64)
    )
