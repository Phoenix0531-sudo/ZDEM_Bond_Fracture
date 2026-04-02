"""
ZDEM 粘结损伤分析工具 — 终端入口。

修复版：修正 IDE 警告，优化输入流，对齐最新 SelectionWindow 动态中心逻辑。
"""

from __future__ import annotations

import os
import sys
from typing import TYPE_CHECKING, cast

if TYPE_CHECKING:
    from pyqtgraph.Qt import QtWidgets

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
    """模式 0：批处理 — 全局损伤演化报告。"""
    print('\n[Mode 0] 批处理模式启动')
    print('-' * 60)

    # 1. 解析基准
    baseline = parse_baseline(os.path.join(data_dir, base_fn), target_group)
    print(f'基准状态: {len(baseline.particle_ids)} 颗粒 | {len(baseline.bond_pairs)} 初始粘结')

    if len(baseline.bond_pairs) == 0:
        print('警告：初始粘结数为 0，无法分析损伤。')
        return

    # 2. 批量解析 (同步位移)
    ts_list = parse_all_timesteps(data_dir, file_list, target_group)
    
    # 3. 统计
    rows = compute_damage_series(baseline, ts_list)

    # 4. 导出 CSV
    out_path = os.path.join(data_dir, 'damage_evolution.csv')
    save_damage_csv(rows, out_path)
    print('-' * 60)
    print(f'分析报告已就绪: {out_path}')


def _run_mode1(data_dir: str, target_group: str,
               base_fn: str, file_list: list[tuple[int, str]]) -> None:
    """模式 1：ROI 交互分析。"""
    ts_map = {ts: fn for ts, fn in file_list}
    
    print(f'\n检测到过程切片共 {len(ts_map)} 个。')
    s_in = input('请输入目标分析步长 ID (如 18000): ').strip()
    
    # 修正警告：通过赋值 _ 明确标识转换结果
    _ = int(s_in) if s_in.isdigit() else 0
    if not s_in.isdigit():
        print('输入无效。')
        return
        
    timestep = int(s_in)
    if timestep not in ts_map:
        print(f'索引 {timestep} 缺失。')
        return

    # 1. 初始化
    baseline = parse_baseline(os.path.join(data_dir, base_fn), target_group)
    current  = parse_timestep(os.path.join(data_dir, ts_map[timestep]), timestep, target_group)

    # 2. GUI
    try:
        from pyqtgraph.Qt import QtWidgets
        from visualizer.selection_view import SelectionWindow
        
        _inst = QtWidgets.QApplication.instance()
        qt_app = cast('QtWidgets.QApplication', _inst) if _inst else QtWidgets.QApplication(sys.argv)
        win = SelectionWindow(baseline, current, timestep, data_dir)
        win.show()
        qt_app.exec_()
    except Exception as e:
        print(f'GUI 启动故障: {str(e)}')


def _run_mode2(data_dir: str, target_group: str,
               base_fn: str, file_list: list[tuple[int, str]]) -> None:
    """模式 2：动态回放。"""
    baseline = parse_baseline(os.path.join(data_dir, base_fn), target_group)
    ts_all = parse_all_timesteps(data_dir, file_list, target_group)

    try:
        from pyqtgraph.Qt import QtWidgets
        from visualizer.playback_view import PlaybackWindow
        
        _inst = QtWidgets.QApplication.instance()
        qt_app = cast('QtWidgets.QApplication', _inst) if _inst else QtWidgets.QApplication(sys.argv)
        win = PlaybackWindow(baseline, ts_all)
        win.show()
        qt_app.exec_()
    except Exception as e:
        print(f'播放器启动失败: {str(e)}')


def main() -> None:
    print('=' * 60)
    print('  ZDEM 损伤演化分析系统 (V10.0)')
    print('=' * 60)

    # 路径处理
    p_in = input('请输入工作目录路径: ').strip().strip('"').strip("'")
    if not os.path.exists(p_in):
        print('路径不可用。')
        return

    # 组别处理
    target_group = input('分析 color 组别 (默认 All): ').strip() or 'All'

    # 扫描
    base_fn, evolution_list = scan_directory(p_in)
    if not base_fn:
        print('缺失基准文件。')
        return

    print(f'\n主功能菜单:')
    print('  [0] 全局损伤报告导出')
    print('  [1] 局部 ROI 交互分析')
    print('  [2] 全时序动态回放展示')
    
    choice = input('\n请选择 (0-2): ').strip()
    
    # 修正警告
    _ = int(choice) if choice.isdigit() else -1
    
    if choice == '0':
        _run_mode0(p_in, target_group, base_fn, evolution_list)
    elif choice == '1':
        _run_mode1(p_in, target_group, base_fn, evolution_list)
    elif choice == '2':
        _run_mode2(p_in, target_group, base_fn, evolution_list)
    else:
        print('程序已安全退出。')


if __name__ == '__main__':
    main()
