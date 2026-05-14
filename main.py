"""
ZDEM 粘结损伤分析工具

核心特性：
1. 学术级日志系统：集成 logging 模块，同步记录至控制台与本地日志文件。
2. 默认启动 Qt 主界面，面向桌面软件操作。
3. 保留 --cli 高级入口，满足服务器批处理需求。
"""

from __future__ import annotations

import os
import sys
import logging
import argparse
from typing import TYPE_CHECKING, cast

if TYPE_CHECKING:
    from pyqtgraph.Qt import QtWidgets

# 项目根目录路径自正交化
_ROOT_DIR = os.path.dirname(os.path.abspath(__file__))
if _ROOT_DIR not in sys.path:
    sys.path.insert(0, _ROOT_DIR)

from core.parser import (
    scan_directory, parse_baseline, parse_timestep, parse_all_timesteps,
)
from core.calculator import compute_damage_series, save_damage_csv


# ── 学术级日志配置 ──────────────────────────────────────
def _setup_logging():
    """配置全局日志引擎。"""
    log_format = '[%(asctime)s] [%(levelname)s] %(message)s'
    date_format = '%Y-%m-%d %H:%M:%S'
    
    # 清理旧 Handler
    for handler in logging.root.handlers[:]:
        logging.root.removeHandler(handler)

    logging.basicConfig(
        level=logging.INFO,
        format=log_format,
        datefmt=date_format,
        handlers=[
            logging.StreamHandler(),
            logging.FileHandler('zdem_analysis.log', encoding='utf-8')
        ]
    )


def _run_mode0(data_dir: str, target_group: str,
               base_fn: str, file_list: list[tuple[int, str]]) -> None:
    """模式 0：学术批处理 — 自动生成全量损伤报告。"""
    logging.info("批处理任务启动: 模式 [0] 全局演化解算 ...")
    
    # 1. 状态初始化
    baseline = parse_baseline(os.path.join(data_dir, base_fn), target_group)
    if len(baseline.bond_pairs) == 0:
        logging.warning("拓扑校验失败: 初始粘结基数为 0，终止损伤解算。")
        return

    # 2. 时空演化快照提取
    ts_list = parse_all_timesteps(data_dir, file_list, target_group)
    
    # 3. 结构特征统计
    rows = compute_damage_series(baseline, ts_list)

    # 4. CSV 数据持久化
    results_dir = os.path.join(data_dir, 'results')
    os.makedirs(results_dir, exist_ok=True)
    out_path = os.path.join(results_dir, 'damage_evolution.csv')
    save_damage_csv(rows, out_path)
    logging.info("分析周期结束: 数据已成功持久化至 %s", out_path)


def _run_mode1(data_dir: str, target_group: str,
               base_fn: str, file_list: list[tuple[int, str]], 
               target_step: int = -1) -> None:
    """模式 1：ROI 交互分析。"""
    ts_map = {ts: fn for ts, fn in file_list}
    
    if target_step == -1:
        # 交互模式
        logging.info("检测到过程切片共 %d 组。", len(ts_map))
        s_in = input('请输入目标分析步长 ID (如 18000): ').strip()
        if not s_in.isdigit():
            logging.error("输入无效: 必须提供整数形式的步长 ID。")
            return
        timestep = int(s_in)
    else:
        # CLI 模式
        timestep = target_step

    if timestep not in ts_map:
        logging.error("寻址异常: 数据集中不存在步长为 %d 的索引文件。", timestep)
        return

    logging.info("环境实例化: 正在加载节点数据并构建可视化容器 ...")
    baseline = parse_baseline(os.path.join(data_dir, base_fn), target_group)
    current  = parse_timestep(os.path.join(data_dir, ts_map[timestep]), timestep, target_group)

    try:
        from pyqtgraph.Qt import QtWidgets
        from visualizer.selection_view import SelectionWindow
        
        _inst = QtWidgets.QApplication.instance()
        qt_app = cast('QtWidgets.QApplication', _inst) if _inst else QtWidgets.QApplication(sys.argv)
        _apply_qt_font(qt_app)
        win = SelectionWindow(baseline, current, timestep, data_dir)
        win.show()
        qt_app.exec_()
    except Exception as e:
        logging.critical("GUI 系统崩溃: %s", str(e))


def _run_mode2(data_dir: str, target_group: str,
               base_fn: str, file_list: list[tuple[int, str]]) -> None:
    """模式 2：物理回放视图。"""
    logging.info("回放系统启动: 正在预加载全量演化序列 ...")
    baseline = parse_baseline(os.path.join(data_dir, base_fn), target_group)
    ts_all = parse_all_timesteps(data_dir, file_list, target_group)

    try:
        from pyqtgraph.Qt import QtWidgets
        from visualizer.playback_view import PlaybackWindow
        
        _inst = QtWidgets.QApplication.instance()
        qt_app = cast('QtWidgets.QApplication', _inst) if _inst else QtWidgets.QApplication(sys.argv)
        _apply_qt_font(qt_app)
        win = PlaybackWindow(baseline, ts_all)
        win.show()
        qt_app.exec_()
    except Exception as e:
        logging.critical("播放组件加载失败: %s", str(e))


def _apply_qt_font(qt_app: 'QtWidgets.QApplication') -> None:
    """为容器/noVNC 环境指定中文字体，避免 Qt 默认字体乱码。"""
    from pyqtgraph.Qt import QtGui

    font_db = QtGui.QFontDatabase()
    families = font_db.families()
    for family in ("Noto Sans CJK SC", "Noto Sans CJK JP", "Microsoft YaHei", "SimHei", "Arial Unicode MS"):
        if family in families:
            qt_app.setFont(QtGui.QFont(family, 10))
            return


def main() -> None:
    _setup_logging()
    
    parser = argparse.ArgumentParser(description='ZDEM 粘结损伤分析工具')
    parser.add_argument('--cli', action='store_true', help='使用命令行模式运行；默认启动 Qt 主界面')
    parser.add_argument('-d', '--data_dir', type=str, help='目标数据目录路径')
    parser.add_argument('-m', '--mode', type=int, choices=[0, 1, 2], help='分析模式 (0:批处理, 1:交互ROI, 2:回放)')
    parser.add_argument('-g', '--group', type=str, default='ALL', help='分析颜色组别 (默认 ALL)')
    parser.add_argument('-s', '--step', type=int, default=-1, help='模式 1 指定的分析步长')
    
    args = parser.parse_args()

    if not args.cli:
        try:
            from pyqtgraph.Qt import QtWidgets
            from visualizer.main_window import MainWindow

            _inst = QtWidgets.QApplication.instance()
            qt_app = cast('QtWidgets.QApplication', _inst) if _inst else QtWidgets.QApplication(sys.argv)
            _apply_qt_font(qt_app)
            win = MainWindow()
            win.show()
            qt_app.exec_()
        except Exception as e:
            logging.critical("主界面启动失败: %s", str(e))
        return

    # 1. 路径判定 (双轨逻辑)
    if args.data_dir:
        # CLI 模式
        data_dir = args.data_dir.strip().strip('"').strip("'")
        mode = args.mode
        target_group = args.group
        is_interactive = False
    else:
        # 交互式菜单模式
        print('=' * 60)
        print('  ZDEM 损伤演化分析系统 (V15.0 - Professional)')
        print('=' * 60)
        p_in = input('请输入工作目录路径: ').strip().strip('"').strip("'")
        data_dir = p_in
        target_group = input('分析颜色组别 (默认 ALL): ').strip() or 'ALL'
        is_interactive = True
    
    if not os.path.exists(data_dir):
        logging.error("IO 错误: 路径 [%s] 无法访问或不存在。", data_dir)
        return

    # 2. 数据结构扫描
    base_fn, evolution_list = scan_directory(data_dir)
    if not base_fn:
        logging.error("数据校验失败: 目录下缺失包含 '_ini.dat' 的基准定义文件。")
        return

    # 3. 模式分发
    if is_interactive:
        print(f'\n主功能菜单:')
        print('  [0] 全局损伤报告导出 (CSV)')
        print('  [1] 局部 ROI 交互染色分析')
        print('  [2] 全时序变形动态回放展示')
        choice = input('\n请执行指令 (0-2/Q:退出): ').strip()
        if choice == '0': _run_mode0(data_dir, target_group, base_fn, evolution_list)
        elif choice == '1': _run_mode1(data_dir, target_group, base_fn, evolution_list)
        elif choice == '2': _run_mode2(data_dir, target_group, base_fn, evolution_list)
        else: logging.info("程序指令结束。")
    else:
        # 命令行直接驱动
        if mode == 0: _run_mode0(data_dir, target_group, base_fn, evolution_list)
        elif mode == 1: _run_mode1(data_dir, target_group, base_fn, evolution_list, args.step)
        elif mode == 2: _run_mode2(data_dir, target_group, base_fn, evolution_list)
        else: logging.warning("缺省指令: 请使用 -m 指定运行模式。")


if __name__ == '__main__':
    main()
