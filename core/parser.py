"""
ZDEM 数据解析层。

包含基准数据容器 (BaselineData) 和时序解析函数。

# 文件格式说明 (真实 .dat 文件结构)
# -----------------------------------
# 文件由若干「区块」组成，区块标题行以 " ... " 结尾，例如：
#   ball data ...
#   contact data ...
#   bond data ...
#   wall data ...
#
# 解析策略：严格状态机 (State Machine)
#   - 只有遇到含 "..." 的区块标题行时，才切换当前状态。
#   - 空行：直接跳过，绝对不重置状态。
#   - 非数字开头的行（如表头、注释）：直接跳过。
#   - 只处理 ball data 和 bond data 两个区块。
#
# ball data 列格式 (以空格分隔，1-indexed):
#   col[0]=index  col[1]=id  col[2]=x  col[3]=y  col[4]=rad  col[5]=color  ...
#
# bond data 列格式:
#   col[0]=id1  col[1]=id2  col[2]=Fn  ...
"""

from __future__ import annotations

import os
import re
from dataclasses import dataclass
from typing import TYPE_CHECKING

import numpy as np

if TYPE_CHECKING:
    pass

# ---------------------------------------------------------------------------
#  数据容器 (Data Containers) — 接口不变，下游 calculator.py 无需改动
# ---------------------------------------------------------------------------

@dataclass
class BaselineData:
    """初始基准数据，用于计算损伤的基础。"""
    timestep: int
    filename: str
    target_ids: set[int]          # 目标组别颗粒 ID 集合
    bond_pairs: np.ndarray        # 初始粘结 ID 对 (N, 2) dtype=int64
    particle_xy: np.ndarray       # 所有颗粒的坐标 (M, 2) dtype=float64
    particle_ids: np.ndarray      # 所有颗粒的 ID (M,) dtype=int64
    particle_radii: np.ndarray    # 所有颗粒的半径 (M,) dtype=float64
    particle_groups: np.ndarray   # 所有颗粒的分组色 (M,) dtype=object (str)
    id_to_index: dict[int, int]   # ID → 行索引快速映射


@dataclass
class ParsedTimestep:
    """单个时间步的分析数据。"""
    timestep: int
    filename: str
    bond_pairs: np.ndarray        # 当前存在的粘结 ID 对 (N_curr, 2)
    particle_xy: np.ndarray       # 当前颗粒坐标 (可选，预留扩展)


# ---------------------------------------------------------------------------
#  内部工具：区块状态机解析器
# ---------------------------------------------------------------------------

# 区块状态枚举常量
_SEC_NONE    = ''
_SEC_BALL    = 'ball'
_SEC_BOND    = 'bond'
_SEC_SKIP    = 'skip'   # wall data / contact data → 主动忽略


def _parse_file(
    file_path: str,
    target_group: str = 'ALL',
    need_particles: bool = True,
) -> tuple[
    list[int],          # p_ids
    list[float],        # p_x
    list[float],        # p_y
    list[float],        # p_radii
    list[str],          # p_colors (作为 group)
    list[tuple[int, int]],  # b_pairs
]:
    """
    通用单文件解析器。
    严格基于区块标题的状态机，只解析 ball data 和 bond data。

    参数：
        file_path     : 文件路径
        target_group  : 目标颜色分组，'ALL' 则全部接收
        need_particles: 是否解析 ball data（时间步只需粘结时可设为 False）
    """
    p_ids:   list[int]              = []
    p_x:     list[float]            = []
    p_y:     list[float]            = []
    p_radii: list[float]            = []
    p_colors: list[str]             = []
    b_pairs: list[tuple[int, int]]  = []

    # 当前区块状态
    section: str = _SEC_NONE

    with open(file_path, 'r', encoding='utf-8', errors='replace') as fh:
        for raw_line in fh:
            line = raw_line.strip()

            # ── 空行：跳过，但绝对不重置状态 ──────────────────────────────
            if not line:
                continue

            # ── 区块标题判定：含有 "..." 的行 ───────────────────────────────
            #   注意：只有这类行才能改变 section 状态
            if '...' in line:
                lower = line.lower()
                if 'ball data' in lower:
                    section = _SEC_BALL if need_particles else _SEC_SKIP
                elif 'bond data' in lower:
                    section = _SEC_BOND
                else:
                    # wall data / contact data 等 → 主动忽略
                    section = _SEC_SKIP
                continue

            # ── 非数据行：跳过（表头、注释、说明文字）──────────────────────
            #   有效数据行的特征：首个字符是数字
            if not line[0].isdigit():
                continue

            # ── 当前状态为跳过区块，无需处理 ────────────────────────────────
            if section == _SEC_SKIP or section == _SEC_NONE:
                continue

            # ── ball data 区块：解析颗粒数据 ────────────────────────────────
            if section == _SEC_BALL:
                parts = line.split()
                # 最少需要 6 列: index id x y rad color
                if len(parts) < 6:
                    continue
                try:
                    p_id    = int(parts[1])
                    # 强力转换并强制处理小写。
                    x       = float(parts[2].lower())
                    y       = float(parts[3].lower())
                    radius  = float(parts[4].lower())
                    color   = str(parts[5])

                    # 异常值清洗：任何坐标 > 1e8 视为物理上的垃圾读入。
                    if abs(x) > 1e8 or abs(y) > 1e8:
                        continue

                except (ValueError, IndexError):
                    continue

                # 过滤分组：target_group=='ALL' 时全部接收
                if target_group.upper() != 'ALL' and color != target_group:
                    continue

                p_ids.append(p_id)
                p_x.append(x)
                p_y.append(y)
                p_radii.append(radius)
                p_colors.append(color)
                continue

            # ── bond data 区块：解析粘结数据 ────────────────────────────────
            if section == _SEC_BOND:
                parts = line.split()
                # 最少需要 2 列: id1 id2
                if len(parts) < 2:
                    continue
                try:
                    id1 = int(parts[0])
                    id2 = int(parts[1])
                except ValueError:
                    continue
                b_pairs.append((id1, id2))

    return p_ids, p_x, p_y, p_radii, p_colors, b_pairs


# ---------------------------------------------------------------------------
#  公共 API
# ---------------------------------------------------------------------------

def scan_directory(data_dir: str) -> tuple[str | None, list[tuple[int, str]]]:
    """
    扫描目录，识别基准文件 (*_ini.dat) 和演化文件 (*.dat)。

    选取策略：
      - 目录中可能存在多个 _ini.dat（如 0步 和 10000步），
        选取文件名中时间步数字**最大**的那个作为唯一基准。
        （岩石力学中，加载前的最终平衡态才是真正的 Baseline）
      - 所有时间步 <= 基准时间步的演化文件将被自动剔除。

    返回: (base_filename | None, [(timestep, filename), ...])
    """
    files: list[str] = os.listdir(data_dir)

    # ── 第一步：收集所有 _ini.dat，提取其时间步，选最大者 ────────────────
    ini_candidates: list[tuple[int, str]] = []  # (ts, filename)
    for f in files:
        if f.lower().endswith('_ini.dat'):
            m = re.search(r'_(\d+)_ini\.dat$', f, re.IGNORECASE)
            if m:
                ini_candidates.append((int(m.group(1)), f))
            else:
                # 无数字编号的 _ini.dat 视为 ts=0
                ini_candidates.append((0, f))

    if not ini_candidates:
        print('[扫描] 未找到任何 _ini.dat 基准文件。')
        return None, []

    # 时间步最大的 ini 文件 = 真正的加载前基准
    ini_candidates.sort(key=lambda item: item[0])
    base_ts, base_fn = ini_candidates[-1]   # 取最大

    if len(ini_candidates) > 1:
        ignored = [fn for _, fn in ini_candidates[:-1]]
        print(f'[扫描] 发现 {len(ini_candidates)} 个 _ini.dat 文件，已按时间步选择最晚的基准：')
        print(f'       ✓ 采用: {base_fn}  (step={base_ts})')
        print(f'       ✗ 忽略: {ignored}')
    else:
        print(f'[扫描] 已自动识别加载基准文件: {base_fn}  (step={base_ts})')

    # ── 第二步：收集所有普通演化 .dat，过滤掉 ts <= base_ts 的文件 ────────
    file_list: list[tuple[int, str]] = []
    skipped:   list[tuple[int, str]] = []

    for f in files:
        if not f.lower().endswith('.dat'):
            continue
        if f.lower().endswith('_ini.dat'):
            continue
        m = re.search(r'_(\d+)\.dat$', f, re.IGNORECASE)
        if not m:
            continue
        ts = int(m.group(1))
        if ts <= base_ts:
            # 时间步早于或等于基准，属于前期过渡文件，跳过
            skipped.append((ts, f))
        else:
            file_list.append((ts, f))

    file_list.sort(key=lambda item: item[0])

    if skipped:
        skipped_steps = [ts for ts, _ in sorted(skipped)]
        print(
            f'[扫描] 已剔除 {len(skipped)} 个时间步 ≤ {base_ts} 的过渡文件: ' +
            f'{skipped_steps}'
        )

    print(
        f'[扫描] 扫描完成: 基准步={base_ts} | ' +
        f'有效演化文件={len(file_list)} 个'
    )
    return base_fn, file_list


def parse_baseline(file_path: str, target_group: str = 'ALL') -> BaselineData:
    """
    解析基准文件（_ini.dat）。

    解析 ball data 区块获取颗粒信息，解析 bond data 区块获取初始粘结。
    颗粒分组依据 color 列（第 6 列，0-indexed col[5]）。
    """
    p_ids, p_x, p_y, p_radii, p_colors, b_pairs = _parse_file(
        file_path,
        target_group=target_group,
        need_particles=True,
    )

    if not p_ids:
        raise ValueError(
            f'基准文件解析失败：未读取到任何颗粒数据。\n' +
            f'文件路径: {file_path}\n' +
            f'请确认文件包含有效的 "ball data ..." 区块。'
        )

    # 目标 ID 集合（经过 target_group 过滤后的全部颗粒）
    target_ids: set[int] = set(p_ids)

    # Numpy 数组转换
    particle_ids:    np.ndarray = np.array(p_ids,    dtype=np.int64)
    particle_xy:     np.ndarray = np.column_stack((p_x, p_y)).astype(np.float64)
    particle_radii:  np.ndarray = np.array(p_radii,  dtype=np.float64)
    particle_groups: np.ndarray = np.array(p_colors, dtype=object)

    # 粘结数组：空时返回 (0,2) 形状以避免下游 shape 错误
    if b_pairs:
        bond_pairs: np.ndarray = np.array(b_pairs, dtype=np.int64)
    else:
        bond_pairs = np.empty((0, 2), dtype=np.int64)

    # 建立 ID → 行索引映射（用于 O(1) 坐标查询）
    id_to_index: dict[int, int] = {pid: i for i, pid in enumerate(p_ids)}

    # 终端极值验证
    x_min, x_max = particle_xy[:, 0].min(), particle_xy[:, 0].max()
    y_min, y_max = particle_xy[:, 1].min(), particle_xy[:, 1].max()
    print(
        f'[验证] 坐标扫描极值：\n' +
        f'       X: [{x_min:.3e}, {x_max:.3e}]\n' +
        f'       Y: [{y_min:.3e}, {y_max:.3e}]'
    )

    print(
        f'[解析] 基准文件: {os.path.basename(file_path)}\n' +
        f'       颗粒数量: {len(p_ids)}  |  初始粘结: {len(b_pairs)}'
    )

    # 从文件名中提取基准时间步编号（如 all_0000010000_ini.dat → 10000）
    _ts_match = re.search(r'_(\d+)_ini\.dat$', os.path.basename(file_path), re.IGNORECASE)
    base_timestep: int = int(_ts_match.group(1)) if _ts_match else 0

    return BaselineData(
        timestep=base_timestep,
        filename=os.path.basename(file_path),
        target_ids=target_ids,
        bond_pairs=bond_pairs,
        particle_xy=particle_xy,
        particle_ids=particle_ids,
        particle_radii=particle_radii,
        particle_groups=particle_groups,
        id_to_index=id_to_index,
    )


def parse_timestep(
    file_path: str,
    target_ids: set[int],
    timestep: int,
    filename: str,
) -> ParsedTimestep:
    """
    仅解析单个时间步文件的粘结数据（高效模式：跳过 ball data 区块）。

    只保留两端颗粒 ID 均在 target_ids 内的粘结，以排除
    无关区域（如边墙）对损伤计算的干扰。
    """
    # 时间步文件只需粘结，跳过颗粒解析以加速
    _, _, _, _, _, b_pairs_raw = _parse_file(
        file_path,
        target_group='ALL',
        need_particles=False,
    )

    # 过滤：两端都须在 target_ids 集合内
    filtered: list[tuple[int, int]] = [
        (id1, id2) for id1, id2 in b_pairs_raw
        if id1 in target_ids or id2 in target_ids
    ]

    if filtered:
        bond_pairs: np.ndarray = np.array(filtered, dtype=np.int64)
    else:
        bond_pairs = np.empty((0, 2), dtype=np.int64)

    return ParsedTimestep(
        timestep=timestep,
        filename=filename,
        bond_pairs=bond_pairs,
        particle_xy=np.zeros((0, 2), dtype=np.float64),  # 预留扩展
    )


def parse_all_timesteps(
    data_dir: str,
    target_ids: set[int],
    file_list: list[tuple[int, str]],
) -> list[ParsedTimestep]:
    """批量解析所有时间步，带进度输出。"""
    res: list[ParsedTimestep] = []
    total = len(file_list)
    print(f'正在解析 {total} 个时间步文件...')

    for i, (ts, fn) in enumerate(file_list, start=1):
        path = os.path.join(data_dir, fn)
        parsed = parse_timestep(path, target_ids, ts, fn)
        res.append(parsed)
        # 每 10 个或最后一个打印一次进度
        if i % 10 == 0 or i == total:
            print(f'  [{i:>4d}/{total}] 已完成 — 时间步 {ts} | 粘结数: {len(parsed.bond_pairs)}')

    print('解析完成。')
    return res
