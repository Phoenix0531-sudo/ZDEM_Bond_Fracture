"""
DEM 粘结损伤计算逻辑。

包含粘结端点坐标映射、全局/局部损伤率计算等核心数学逻辑。
"""

from __future__ import annotations

from typing import TYPE_CHECKING, cast
import numpy as np

if TYPE_CHECKING:
    from core.parser import BaselineData, ParsedTimestep

# ---------------------------------------------------------------------------
#  核心映射逻辑
# ---------------------------------------------------------------------------

def build_bond_endpoint_coords(
    bond_pairs: 'np.ndarray',
    particle_xy: 'np.ndarray',
    id_to_index: dict[int, int]
) -> 'tuple[np.ndarray, np.ndarray, np.ndarray]':
    """
    根据粘结 ID 对映射到坐标。
    返回: (xy1, xy2, valid_mask)
    """
    n: int = len(bond_pairs)
    if n == 0:
        return (np.empty((0, 2), dtype=np.float64),
                np.empty((0, 2), dtype=np.float64),
                np.zeros(0, dtype=bool))

    valid: 'np.ndarray' = np.ones(n, dtype=bool)
    idx1: 'np.ndarray' = np.empty(n, dtype=np.int64)
    idx2: 'np.ndarray' = np.empty(n, dtype=np.int64)

    # 预先转换为 list 以消除循环内 Numpy 索引导致的 Any 警告
    bp_list = cast(list[list[int]], bond_pairs.tolist())

    for i, row in enumerate(bp_list):
        a: int = row[0]
        b: int = row[1]
        try:
            v_a = id_to_index[a]
            v_b = id_to_index[b]
            idx1[i] = v_a
            idx2[i] = v_b
        except KeyError:
            valid[i] = False
            # 填入 0 只是为了占位，最终会通过 valid 过滤掉
            idx1[i] = 0
            idx2[i] = 0

    if not np.any(valid):
        return (np.empty((0, 2), dtype=np.float64), 
                np.empty((0, 2), dtype=np.float64), 
                valid)

    # 关键修复：只对 valid 为 True 的部分进行坐标映射，彻底杜绝 np.empty 内存垃圾
    return particle_xy[idx1[valid]], particle_xy[idx2[valid]], valid


def bonds_to_line_data(xy1: 'np.ndarray', xy2: 'np.ndarray') -> 'tuple[np.ndarray, np.ndarray]':
    """
    将两端坐标转换为 pyqtgraph PlotCurveItem (connect='pairs') 所需的 x, y 数组。
    """
    n: int = len(xy1)
    if n == 0:
        return np.array([], dtype=np.float64), np.array([], dtype=np.float64)

    res_xy: 'np.ndarray' = np.empty((n * 2, 2), dtype=np.float64)
    res_xy[0::2] = xy1
    res_xy[1::2] = xy2
    return res_xy[:, 0], res_xy[:, 1]


# ---------------------------------------------------------------------------
#  损伤计算
# ---------------------------------------------------------------------------

def filter_bonds_in_rect(
    xy1: 'np.ndarray',
    xy2: 'np.ndarray',
    rect: tuple[float, float, float, float]
) -> 'np.ndarray':
    """
    高效过滤出两端都在矩形内的粘结。
    rect = (x_min, y_min, x_max, y_max)
    """
    if len(xy1) == 0:
        return np.zeros(0, dtype=bool)

    x_lo, x_hi = min(rect[0], rect[2]), max(rect[0], rect[2])
    y_lo, y_hi = min(rect[1], rect[3]), max(rect[1], rect[3])

    mask1: 'np.ndarray' = (xy1[:, 0] >= x_lo) & (xy1[:, 0] <= x_hi) & \
                          (xy1[:, 1] >= y_lo) & (xy1[:, 1] <= y_hi)
    mask2: 'np.ndarray' = (xy2[:, 0] >= x_lo) & (xy2[:, 0] <= x_hi) & \
                          (xy2[:, 1] >= y_lo) & (xy2[:, 1] <= y_hi)
    return mask1 & mask2


def compute_broken_bonds(
    baseline_bonds: 'np.ndarray',
    current_bonds: 'np.ndarray'
) -> set[tuple[int, ...]]:
    """
    计算从基准到当前时间步消失的粘结（断裂粘结）。
    返回 ID 集合。
    """
    def _to_set(bonds: 'np.ndarray') -> set[tuple[int, ...]]:
        if len(bonds) == 0:
            return set()
        # 排序 ID 以确保 (1,2) == (2,1)
        s: 'np.ndarray' = np.sort(bonds, axis=1)
        # 明确转换 tolist() 结果类型以消除 Any 警告
        raw_list = cast(list[list[int]], s.tolist())
        return {tuple(row) for row in raw_list}

    b_set = _to_set(baseline_bonds)
    c_set = _to_set(current_bonds)
    return b_set - c_set


def compute_damage_series(
    baseline: 'BaselineData',
    timesteps: list['ParsedTimestep']
) -> list[tuple[int, int, int, int, float]]:
    """
    计算全时序的损伤演化数据。
    返回: list of (timestep, n_base, n_alive, n_broken, damage_rate)
    """
    n_base: int = len(baseline.bond_pairs)
    if n_base == 0:
        return []

    res: list[tuple[int, int, int, int, float]] = []
    b_set: 'np.ndarray' = np.sort(baseline.bond_pairs, axis=1)
    b_tuples: set[tuple[int, ...]] = {tuple(row) for row in cast(list[list[int]], b_set.tolist())}

    for ts in timesteps:
        c_set: 'np.ndarray' = np.sort(ts.bond_pairs, axis=1)
        c_tuples: set[tuple[int, ...]] = {tuple(row) for row in cast(list[list[int]], c_set.tolist())}

        n_alive: int = len(c_tuples & b_tuples)
        n_broken: int = len(b_tuples - c_tuples)
        rate: float = n_broken / n_base
        res.append((ts.timestep, n_base, n_alive, n_broken, rate))

    return res


def save_damage_csv(rows: list[tuple[int, int, int, int, float]], out_path: str) -> None:
    """保存损伤演化数据。"""
    import csv
    with open(out_path, 'w', encoding='utf-8', newline='') as f:
        writer = csv.writer(f)
        writer.writerow(['timestep', 'n_base', 'n_alive', 'n_broken', 'damage_rate'])
        writer.writerows(rows)


# ---------------------------------------------------------------------------
#  区域分析逻辑 (Mode 1 核心)
# ---------------------------------------------------------------------------

def filter_particles_in_rect(p_xy: np.ndarray, rect: tuple[float, float, float, float]) -> np.ndarray:
    """找出落入矩形选区的颗粒索引。rect: (x_min, y_min, x_max, y_max)"""
    x1, y1, x2, y2 = rect
    mask = (p_xy[:, 0] >= x1) & (p_xy[:, 0] <= x2) & \
           (p_xy[:, 1] >= y1) & (p_xy[:, 1] <= y2)
    return mask


def count_internal_bonds(bonds: np.ndarray, id_set: set[int]) -> int:
    """
    统计完全落在 ID 集合内的粘结数量（即两端颗粒 ID 都在选区内）。
    """
    if bonds.size == 0:
        return 0
    # 逻辑：id1 in set AND id2 in set
    count = 0
    # 为加速，由于 bonds 是 numpy 数组，直接遍历提取
    for row in bonds:
        if row[0] in id_set and row[1] in id_set:
            count += 1
    return count
