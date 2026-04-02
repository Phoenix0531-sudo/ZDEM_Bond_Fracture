"""
ZDEM 粘结损伤分析工具 — 终端入口。

修复版：匹配最新版 BaselineData 字段并修正批量解析调用。
"""

from __future__ import annotations

import os
import sys
from typing import TYPE_CHECKING, cast

if TYPE_CHECKING:
    from pyqtgraph.Qt import QtWidgets
    from core.parser import BaselineData, ParsedTimestep

# 项目根目录路径设置
_ROOT_DIR = os.path.dirname(os.path.abspath(__file__))
if _ROOT_DIR not in sys.path:
    sys.path.insert(0, _ROOT_DIR)

from core.parser import (
    scan_directory, parse_baseline, parse_timestep, parse_all_timesteps,
)
from core.calculator import compute_damage_series, save_damage_csv


def _run_mode0(data_dir: str, target_group: str,
               base_fn: str, file_list: list[tuple[int, str]]) -> None:
    """模式 0：批处理 — 全局损伤演化 → CSV。"""
    print('\n[Mode 0] 批处理 — 全局损伤演化')
    print('-' * 60)

    # 1. 解析基准
    baseline = parse_baseline(os.path.join(data_dir, base_fn), target_group)
    print(f'目标颗粒: {len(baseline.particle_ids)} 个')
    print(f'初始粘结: {len(baseline.bond_pairs)} 条')

    if len(baseline.bond_pairs) == 0:
        print('初始粘结数为 0，退出。')
        return

    # 2. 批量解析时间步
    ts_list = parse_all_timesteps(data_dir, file_list)
    
    # 3. 计算损伤曲线
    rows = compute_damage_series(baseline, ts_list)

    # 4. 打印摘要并保存
    print('-' * 60)
    for r in rows:
        print(f'时间步: {r[0]:<8d} | 破坏: {r[3]:<6d} | 损伤率: {r[4]:.4%}')

    out_path = os.path.join(data_dir, 'damage_evolution.csv')
    save_damage_csv(rows, out_path)
    print('-' * 60)
    print(f'成功生成数据报告: {out_path}')


def _run_mode1(data_dir: str, target_group: str,
               base_fn: str, file_list: list[tuple[int, str]]) -> None:
    """模式 1：特定时间步分析 (GUI)。"""
    ts_map = {ts: fn for ts, fn in file_list}
    available_ts = list(ts_map.keys())
    
    print(f'\n可用时间步总数: {len(ts_map)}')
    step_str = input('请输入要分析的时间步 ID: ').strip()
    try:
        timestep = int(step_str)
    except ValueError:
        print('输入非法数值。')
        return

    if timestep not in ts_map:
        print(f'时间步 {timestep} 未找到。')
        return

    # 初始化 Baseline (用于粘结拓扑对照)
    baseline = parse_baseline(os.path.join(data_dir, base_fn), target_group)
    # 初始化当前时间步数据 (包含真实的位移变形坐标与半径)
    current = parse_timestep(os.path.join(data_dir, ts_map[timestep]), timestep, target_group)

    # 加载 GUI
    try:
        from pyqtgraph.Qt import QtWidgets
        from visualizer.selection_view import SelectionWindow
        
        _inst = QtWidgets.QApplication.instance()
        app = cast('QtWidgets.QApplication', _inst) if _inst else QtWidgets.QApplication(sys.argv)
        win = SelectionWindow(baseline, current, timestep, data_dir)
        win.show()
        app.exec_()
    except Exception as e:
        print(f'GUI 启动失败: {str(e)}')


def _run_mode2(data_dir: str, target_group: str,
               base_fn: str, file_list: list[tuple[int, str]]) -> None:
    """模式 2：时序追踪播放器。"""
    print('\n[Mode 2] 时序回放分析初始化...')

    baseline = parse_baseline(os.path.join(data_dir, base_fn), target_group)
    ts_all = parse_all_timesteps(data_dir, file_list)

    # 加载 GUI
    try:
        from pyqtgraph.Qt import QtWidgets
        from visualizer.playback_view import PlaybackWindow
        
        _inst = QtWidgets.QApplication.instance()
        app = cast('QtWidgets.QApplication', _inst) if _inst else QtWidgets.QApplication(sys.argv)
        win = PlaybackWindow(baseline, ts_all)
        win.show()
        app.exec_()
    except Exception as e:
        print(f'GUI 启动失败: {str(e)}')


def main() -> None:
    print('=' * 60)
    print('  ZDEM 粘结损伤分析工具')
    print('=' * 60)

    # 输入目录路径
    data_dir = input('请输入数据路径 (例如 D:/ZDEM/Data): ').strip().strip('"').strip("'")
    if not os.path.exists(data_dir):
        print(f'错误：路径不存在 -> {data_dir}')
        return

    # 配置分组
    target_group = input('请输入分析组别 (回车默认为 All): ').strip() or 'All'

    # 文件扫描
    base_fn, evolution_list = scan_directory(data_dir)
    if not base_fn:
        print('错误：缺少基准文件 (_ini.dat)。')
        return
    if not evolution_list:
        print('错误：在基准步之后未扫描到演化文件 (*.dat)。')
        return

    print(f'扫描成功！检测到 {len(evolution_list)} 个演化环节。')

    # 路由选择
    print('\n功能菜单:')
    print('  [0] 计算损伤总览曲线 (CSV)')
    print('  [1] 打开区域框选工具 (单个时间步交互)')
    print('  [2] 打开动态回放播放器 (时序演化可视化)')
    
    choice = input('\n请选择 (0-2): ').strip()
    if choice == '0':
        _run_mode0(data_dir, target_group, base_fn, evolution_list)
    elif choice == '1':
        _run_mode1(data_dir, target_group, base_fn, evolution_list)
    elif choice == '2':
        _run_mode2(data_dir, target_group, base_fn, evolution_list)
    else:
        print('已退出。')


if __name__ == '__main__':
    main()
