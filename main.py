"""
DEM 粘结损伤分析工具 — 终端入口。

启动后在终端选择运行模式：
  [0] 批处理 — 全局损伤演化 → CSV（无 GUI）
  [1] 框选分析 — 指定时间步弹窗，鼠标框选局部区域
  [2] 时序播放 — 滑块回放所有时间步的损伤演化
"""

from __future__ import annotations

import os
import sys
from typing import TYPE_CHECKING, cast

if TYPE_CHECKING:
    from pyqtgraph.Qt import QtWidgets
    from core.parser import BaselineData, ParsedTimestep

# 将项目根目录加入 sys.path，支持直接 python main.py 运行
_ROOT_DIR = os.path.dirname(os.path.abspath(__file__))
if _ROOT_DIR not in sys.path:
    sys.path.insert(0, _ROOT_DIR)

from core.parser import (
    scan_directory, parse_baseline, parse_timestep, parse_all_timesteps,
)
from core.calculator import compute_damage_series, save_damage_csv


# ---------------------------------------------------------------------------
#  模式路由
# ---------------------------------------------------------------------------

def _run_mode0(data_dir: str, target_group: str,
               base_fn: str, file_list: list[tuple[int, str]]) -> None:
    """模式 0：纯终端批处理，计算全局损伤演化 → CSV。"""
    print('\n[Mode 0] 批处理 — 全局损伤演化')
    print('-' * 60)

    baseline: BaselineData = parse_baseline(
        os.path.join(data_dir, base_fn), target_group)
    print(f'基准时间步: {baseline.timestep}')
    print(f'目标颗粒: {len(baseline.target_ids)} 个')
    print(f'初始粘结: {len(baseline.bond_pairs)} 条')

    if len(baseline.bond_pairs) == 0:
        print('⚠ 初始粘结数为 0，退出。')
        return

    print('-' * 60)
    ts_list: list[ParsedTimestep] = parse_all_timesteps(
        data_dir, baseline.target_ids, file_list)
    rows = compute_damage_series(baseline, ts_list)

    # 终端打印摘要
    print('-' * 60)
    for r in rows:
        summary = (
            f'时间步: {r[0]:<8d} | 剩余: {r[2]:<6d} | '
            f'破坏: {r[3]:<6d} | 损伤率: {r[4]:.4f}'
        )
        print(summary)

    # 保存 CSV
    out_path: str = os.path.join(data_dir, 'damage_evolution.csv')
    save_damage_csv(rows, out_path)
    print('-' * 60)
    print(f'✅ 数据已保存: {out_path}')


def _run_mode1(data_dir: str, target_group: str,
               base_fn: str, file_list: list[tuple[int, str]]) -> None:
    """模式 1：特定时间步的交互框选弹窗。"""
    ts_map: dict[int, str] = {ts: fn for ts, fn in file_list}
    available_ts = list(ts_map.keys())
    ts_preview = available_ts[:15]
    suffix = "..." if len(ts_map) > 15 else ""
    print(f'\n可用时间步 ({len(ts_map)} 个): {ts_preview}{suffix}')

    ts_input = input('请输入要查看的时间步 ID: ').strip()
    try:
        timestep = int(ts_input)
    except ValueError:
        print('⚠ 无效 ID。')
        return

    if timestep not in ts_map:
        print(f'⚠ 时间步 {timestep} 不在清单中。')
        return

    print('\n[Mode 1] 框选分析初始化...')
    
    # 核心解析逻辑
    baseline = parse_baseline(os.path.join(data_dir, base_fn), target_group)
    current = parse_timestep(os.path.join(data_dir, ts_map[timestep]), 
                             baseline.target_ids, timestep, ts_map[timestep])

    # GUI 加载
    try:
        from pyqtgraph.Qt import QtWidgets
        from visualizer.selection_view import SelectionWindow
    except ImportError:
        print('⚠ 未安装依赖 pyqtgraph / PyQt5，无法运行 GUI 模式。')
        return

    _inst = QtWidgets.QApplication.instance()
    app = cast('QtWidgets.QApplication', _inst) if _inst else QtWidgets.QApplication(sys.argv)
    win = SelectionWindow(baseline, current, timestep, data_dir)
    win.show()
    _ = app.exec_()


def _run_mode2(data_dir: str, target_group: str,
               base_fn: str, file_list: list[tuple[int, str]]) -> None:
    """模式 2：时序追踪播放器。"""
    print('\n[Mode 2] 时序回放分析初始化...')

    baseline = parse_baseline(os.path.join(data_dir, base_fn), target_group)
    ts_all = parse_all_timesteps(data_dir, baseline.target_ids, file_list)

    # GUI 加载
    try:
        from pyqtgraph.Qt import QtWidgets
        from visualizer.playback_view import PlaybackWindow
    except ImportError:
        print('⚠ 未安装依赖 pyqtgraph / PyQt5，无法运行 GUI 模式。')
        return

    _inst = QtWidgets.QApplication.instance()
    app = cast('QtWidgets.QApplication', _inst) if _inst else QtWidgets.QApplication(sys.argv)
    win = PlaybackWindow(baseline, ts_all)
    win.show()
    _ = app.exec_()


def main() -> None:
    print('=' * 60)
    print('  ZDEM 粘结损伤分析引擎 v3.0')
    print('=' * 60)

    # 路径解析
    data_dir = input('请输入数据目录 (绝对或相对路径): ').strip().strip('"').strip("'")
    if not os.path.exists(data_dir):
        print(f'⚠ 路径不存在: {data_dir}')
        return

    # 组别筛选
    target_group = input('请输入分析组别 (ALL/Upper/Lower ...): ').strip() or 'ALL'

    # 扫描
    base_fn, file_list = scan_directory(data_dir)
    if not base_fn:
        print('⚠ 缺失基准数据 (*_ini.dat)。')
        return
    if not file_list:
        print('⚠ 缺失演化文件 (*.dat)。')
        return

    print(f'扫描完成: 找到 {len(file_list)} 个演化轨迹。')

    # 路由
    print('\n可用功能:')
    print('  [0] 全时序全局损伤计算 -> CSV')
    print('  [1] 特定时间步局部矩形框选分析 (GUI)')
    print('  [2] 全时序损伤演化视觉回放 (GUI)')
    
    choice = input('\n请选择 (0/1/2): ').strip()
    if choice == '0':
        _run_mode0(data_dir, target_group, base_fn, file_list)
    elif choice == '1':
        _run_mode1(data_dir, target_group, base_fn, file_list)
    elif choice == '2':
        _run_mode2(data_dir, target_group, base_fn, file_list)
    else:
        print('⚠ 无效选择。')


if __name__ == '__main__':
    main()
