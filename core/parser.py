"""
ZDEM 数据解析层。

包含基准数据容器 (BaselineData) 和时序解析函数。
"""

from __future__ import annotations

import os
import re
from dataclasses import dataclass
from typing import TYPE_CHECKING

if TYPE_CHECKING:
    import numpy as np

# ---------------------------------------------------------------------------
#  数据容器
# ---------------------------------------------------------------------------

@dataclass
class BaselineData:
    """初始基准数据，用于计算损伤的基础。"""
    timestep: int
    filename: str
    target_ids: set[int]         # 目标组别颗粒 ID 集合
    bond_pairs: 'np.ndarray'     # 初始粘结 ID 对 (N, 2)
    particle_xy: 'np.ndarray'    # 所有颗粒的坐标 (M, 2)
    particle_ids: 'np.ndarray'   # 所有颗粒的 ID (M,)
    particle_radii: 'np.ndarray' # 所有颗粒的半径 (M,)
    particle_groups: 'np.ndarray' # 所有颗粒的组别 (M,)
    id_to_index: dict[int, int]  # ID 到索引的快速映射

@dataclass
class ParsedTimestep:
    """单个时间步的分析数据。"""
    timestep: int
    filename: str
    bond_pairs: 'np.ndarray'     # 当前存在的粘结 ID 对 (N_curr, 2)
    particle_xy: 'np.ndarray'    # 当前颗粒坐标 (可选，用于可视化移动)

# ---------------------------------------------------------------------------
#  核心解析函数
# ---------------------------------------------------------------------------

def scan_directory(data_dir: str) -> tuple[str | None, list[tuple[int, str]]]:
    """
    扫描目录，识别基准文件 (*_ini.dat) 和演化文件 (*.dat)。
    返回: (base_filename, [(timestep, filename), ...])
    """
    import os
    files: list[str] = os.listdir(data_dir)
    base_fn: str | None = None
    file_list: list[tuple[int, str]] = []

    # 识别基准: all_0_ini.dat
    for f in files:
        if f.lower().endswith('_ini.dat'):
            base_fn = f
            break

    # 识别演化: all_100.dat
    for f in files:
        if f.lower().endswith('.dat') and not f.lower().endswith('_ini.dat'):
            match = re.search(r'_(\d+)\.', f)
            if match:
                file_list.append((int(match.group(1)), f))

    file_list.sort(key=lambda x: x[0])
    return base_fn, file_list


def parse_baseline(file_path: str, target_group: str = 'ALL') -> BaselineData:
    """
    解析基准文件，提取颗粒 ID 映射、目标组别和初始粘结。
    """
    import numpy as np

    p_ids: list[int] = []
    p_x: list[float] = []
    p_y: list[float] = []
    p_radii: list[float] = []
    p_groups: list[str] = []
    b_pairs: list[tuple[int, int]] = []

    with open(file_path, 'r', encoding='utf-8') as f:
        lines: list[str] = f.readlines()

    section: str = ''
    for line in lines:
        line = line.strip()
        if not line: continue
        if line.startswith('*'):  # 处理注释或段落头
            if '* particles' in line.lower():
                section = 'particles'
            elif '* bonds' in line.lower():
                section = 'bonds'
            continue

        parts: list[str] = line.split()
        if section == 'particles' and len(parts) >= 8:
            # 格式: ID, x, y, z, radius, group, ...
            p_ids.append(int(parts[0]))
            p_x.append(float(parts[1]))
            p_y.append(float(parts[2]))
            p_radii.append(float(parts[4]))
            p_groups.append(parts[5])
        elif section == 'bonds' and len(parts) >= 2:
            # 格式: ID1, ID2, ...
            b_pairs.append((int(parts[0]), int(parts[1])))

    # 筛选目标组别
    target_ids: set[int] = set()
    if target_group.upper() == 'ALL':
        target_ids = set(p_ids)
    else:
        for pid, group in zip(p_ids, p_groups):
            if group == target_group:
                target_ids.add(pid)

    # 转化为 numpy 数组
    particle_ids: 'np.ndarray' = np.array(p_ids, dtype=np.int64)
    particle_xy: 'np.ndarray' = np.column_stack((p_x, p_y)).astype(np.float64)
    particle_radii: 'np.ndarray' = np.array(p_radii, dtype=np.float64)
    particle_groups: 'np.ndarray' = np.array(p_groups, dtype=object)
    bond_pairs: 'np.ndarray' = np.array(b_pairs, dtype=np.int64)

    # 建立 ID 到索引的快速映射
    id_to_index: dict[int, int] = {pid: i for i, pid in enumerate(p_ids)}

    # 基准粘结只保留目标组别内的颗粒对
    # (实际上逻辑可以简化：如果两个颗粒都在基准文件中，就视为基准粘结)
    return BaselineData(
        timestep=0,
        filename=os.path.basename(file_path),
        target_ids=target_ids,
        bond_pairs=bond_pairs,
        particle_xy=particle_xy,
        particle_ids=particle_ids,
        particle_radii=particle_radii,
        particle_groups=particle_groups,
        id_to_index=id_to_index
    )


def parse_timestep(file_path: str, target_ids: set[int], timestep: int, filename: str) -> ParsedTimestep:
    """
    仅解析指定时间步的粘结。
    """
    import numpy as np
    b_pairs: list[tuple[int, int]] = []

    with open(file_path, 'r', encoding='utf-8') as f:
        # 只读取粘结段
        section: str = ''
        for line in f:
            line = line.strip()
            if not line: continue
            if line.startswith('*'):
                if '* bonds' in line.lower():
                    section = 'bonds'
                else:
                    section = ''  # 跳过非 bonds 段
                continue
            
            if section == 'bonds':
                parts: list[str] = line.split()
                if len(parts) >= 2:
                    pid1, pid2 = int(parts[0]), int(parts[1])
                    # 只解析包含在基准文件中的颗粒之间的粘结
                    if pid1 in target_ids or pid2 in target_ids:
                        b_pairs.append((pid1, pid2))

    bond_pairs: 'np.ndarray' = np.array(b_pairs, dtype=np.int64)

    return ParsedTimestep(
        timestep=timestep,
        filename=filename,
        bond_pairs=bond_pairs,
        particle_xy=np.zeros((0, 2))  # 如果需要后期追加，这里预留
    )


def parse_all_timesteps(
    data_dir: str,
    target_ids: set[int],
    file_list: list[tuple[int, str]]
) -> list[ParsedTimestep]:
    """批量解析所有时间步。"""
    res: list[ParsedTimestep] = []
    print(f'正在解析 {len(file_list)} 个时间步...')
    for ts, fn in file_list:
        path = os.path.join(data_dir, fn)
        res.append(parse_timestep(path, target_ids, ts, fn))
    return res
