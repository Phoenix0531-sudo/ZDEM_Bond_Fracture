"""Desktop and command-line entry points."""
import argparse
import logging
from pathlib import Path
import sys

from core.calculator import analyze_directory, export_series
from core.parser import load_directory, parse_timestep


def show_window(factory):
    from pyqtgraph.Qt import QtWidgets
    from visualizer.theme import apply_theme
    app = QtWidgets.QApplication(sys.argv)
    apply_theme(app)
    window = factory()
    window.show()
    return app.exec_()


def main():
    parser = argparse.ArgumentParser(description='ZDEM 粘结损伤分析')
    parser.add_argument('--cli', action='store_true', help='使用命令行')
    parser.add_argument('-d', '--data_dir', help='数据文件夹')
    parser.add_argument('-m', '--mode', type=int, choices=(0, 1, 2), help='0 批处理，1 选区，2 回放')
    parser.add_argument('-g', '--group', default='ALL', help='颗粒颜色编号')
    parser.add_argument('-s', '--step', type=int, default=-1, help='选区分析的时间步')
    args = parser.parse_args()
    if not args.cli:
        from visualizer.main_window import MainWindow
        return show_window(MainWindow)
    try:
        directory, group, mode = args.data_dir, args.group, args.mode
        if not directory:
            directory = input('数据文件夹：').strip().strip('"')
            group = input('颗粒颜色编号（回车选全部）：').strip() or 'ALL'
            choice = input('0 导出报告 / 1 分析选区 / 2 播放 / Q 退出：').strip()
            if choice.lower() == 'q':
                return 0
            mode = int(choice)
        if mode not in (0, 1, 2):
            parser.error('请用 -m 指定分析方式。')
        baseline, frames = load_directory(directory, group)
        if mode == 0:
            _, output = export_series(directory, group, baseline, frames)
            print(output)
            return 0
        if mode == 1:
            from visualizer.selection_view import SelectionWindow
            step = args.step if args.step != -1 else int(input('时间步：'))
            if step not in dict(frames):
                raise ValueError(f'找不到时间步 {step}。')
            current = parse_timestep(Path(directory) / dict(frames)[step], step, group)
            return show_window(lambda: SelectionWindow(baseline, current, step, directory))
        from visualizer.playback_view import PlaybackWindow
        rows = analyze_directory(directory, group, baseline, frames)
        return show_window(lambda: PlaybackWindow(frames, Path(directory), group, rows))
    except (OSError, ValueError, OverflowError, EOFError) as exc:
        logging.error('%s', exc)
        return 1


if __name__ == '__main__':
    sys.exit(main())
