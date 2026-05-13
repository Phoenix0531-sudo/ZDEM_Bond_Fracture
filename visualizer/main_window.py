"""
主控窗口。

负责数据目录选择、数据扫描、全局损伤分析和子功能窗口调度。
"""

from __future__ import annotations

import logging
import os
from typing import Optional

import pyqtgraph as pg
from pyqtgraph.Qt import QtCore, QtWidgets

from core.calculator import DamageRow, compute_damage_series, save_damage_csv
from core.parser import (
    BaselineData,
    ParsedTimestep,
    parse_all_timesteps,
    parse_baseline,
    parse_timestep,
    scan_directory,
)
from visualizer.playback_view import PlaybackWindow
from visualizer.selection_view import SelectionWindow


class QtLogHandler(logging.Handler):
    """把 logging 输出桥接到 QTextEdit。"""

    def __init__(self, widget: QtWidgets.QTextEdit):
        super().__init__()
        self._widget = widget

    def emit(self, record: logging.LogRecord) -> None:
        msg = self.format(record)
        self._widget.append(msg)


class MainWindow(QtWidgets.QMainWindow):
    """ZDEM 损伤分析桌面主界面。"""

    def __init__(self) -> None:
        super().__init__()
        self.setWindowTitle("ZDEM 粘结损伤分析系统")
        self.resize(1180, 780)

        self._data_dir = ""
        self._base_fn = ""
        self._evolution_list: list[tuple[int, str]] = []
        self._baseline: Optional[BaselineData] = None
        self._timesteps: Optional[list[ParsedTimestep]] = None
        self._damage_rows: list[DamageRow] = []
        self._child_windows: list[QtWidgets.QMainWindow] = []

        self._init_ui()
        self._install_log_handler()
        self._apply_style()

    def _init_ui(self) -> None:
        root = QtWidgets.QWidget()
        root.setObjectName("Root")
        self.setCentralWidget(root)
        main_lay = QtWidgets.QVBoxLayout(root)
        main_lay.setContentsMargins(18, 18, 18, 18)
        main_lay.setSpacing(14)

        header = QtWidgets.QHBoxLayout()
        title_box = QtWidgets.QVBoxLayout()
        title = QtWidgets.QLabel("ZDEM 粘结损伤分析")
        title.setObjectName("Title")
        subtitle = QtWidgets.QLabel("数据扫描、损伤曲线、ROI 分析和时序回放")
        subtitle.setObjectName("Subtitle")
        title_box.addWidget(title)
        title_box.addWidget(subtitle)
        header.addLayout(title_box)
        header.addStretch()
        main_lay.addLayout(header)

        top = QtWidgets.QHBoxLayout()
        self._path_edit = QtWidgets.QLineEdit()
        self._path_edit.setPlaceholderText("选择包含 all_*_ini.dat 和 all_*.dat 的 ZDEM 数据目录")
        self._browse_btn = QtWidgets.QPushButton("选择目录")
        self._scan_btn = QtWidgets.QPushButton("扫描数据")
        self._group_edit = QtWidgets.QLineEdit("ALL")
        self._group_edit.setMaximumWidth(100)
        self._group_edit.setToolTip("颗粒颜色组别，默认 ALL")

        top.addWidget(QtWidgets.QLabel("数据目录"))
        top.addWidget(self._path_edit, 1)
        top.addWidget(QtWidgets.QLabel("组别"))
        top.addWidget(self._group_edit)
        top.addWidget(self._browse_btn)
        top.addWidget(self._scan_btn)
        main_lay.addLayout(top)

        body = QtWidgets.QSplitter(QtCore.Qt.Orientation.Horizontal)
        main_lay.addWidget(body, 1)

        left = QtWidgets.QWidget()
        left_lay = QtWidgets.QVBoxLayout(left)
        left_lay.setContentsMargins(0, 0, 10, 0)
        left_lay.setSpacing(12)
        body.addWidget(left)

        self._summary = QtWidgets.QTextEdit()
        self._summary.setReadOnly(True)
        self._summary.setMinimumHeight(170)
        self._summary.setText("请先选择数据目录并扫描。")
        left_lay.addWidget(self._summary)

        actions = QtWidgets.QGroupBox("操作")
        actions_lay = QtWidgets.QVBoxLayout(actions)
        self._global_btn = QtWidgets.QPushButton("生成损伤曲线与 CSV")
        self._roi_btn = QtWidgets.QPushButton("打开 ROI 分析")
        self._playback_btn = QtWidgets.QPushButton("打开时序回放")
        self._open_results_btn = QtWidgets.QPushButton("查看结果目录")
        for btn in (self._global_btn, self._roi_btn, self._playback_btn, self._open_results_btn):
            btn.setMinimumHeight(40)
            btn.setEnabled(False)
            actions_lay.addWidget(btn)
        left_lay.addWidget(actions)

        step_row = QtWidgets.QHBoxLayout()
        self._step_combo = QtWidgets.QComboBox()
        self._step_combo.setEnabled(False)
        step_row.addWidget(QtWidgets.QLabel("ROI 步长"))
        step_row.addWidget(self._step_combo, 1)
        left_lay.addLayout(step_row)

        self._log = QtWidgets.QTextEdit()
        self._log.setReadOnly(True)
        self._log.setMinimumHeight(210)
        left_lay.addWidget(QtWidgets.QLabel("运行日志"))
        left_lay.addWidget(self._log)

        right = QtWidgets.QWidget()
        right_lay = QtWidgets.QVBoxLayout(right)
        right_lay.setContentsMargins(10, 0, 0, 0)
        right_lay.setSpacing(12)
        body.addWidget(right)

        self._plot = pg.PlotWidget()
        self._plot.setBackground("w")
        self._plot.setLabel("left", "损伤率")
        self._plot.setLabel("bottom", "时间步")
        self._plot.showGrid(x=True, y=True, alpha=0.25)
        right_lay.addWidget(self._plot, 2)

        self._table = QtWidgets.QTableWidget(0, 6)
        self._table.setHorizontalHeaderLabels(["步长", "存活粘结", "累计断裂", "新增断裂", "损伤率", "突变"])
        self._table.horizontalHeader().setStretchLastSection(True)
        self._table.setEditTriggers(QtWidgets.QAbstractItemView.EditTrigger.NoEditTriggers)
        self._table.setSelectionBehavior(QtWidgets.QAbstractItemView.SelectionBehavior.SelectRows)
        right_lay.addWidget(self._table, 1)

        body.setSizes([390, 730])

        self._browse_btn.clicked.connect(self._choose_dir)
        self._scan_btn.clicked.connect(self._scan_data)
        self._global_btn.clicked.connect(self._run_global_analysis)
        self._roi_btn.clicked.connect(self._open_roi)
        self._playback_btn.clicked.connect(self._open_playback)
        self._open_results_btn.clicked.connect(self._open_results_dir)

    def _apply_style(self) -> None:
        self.setStyleSheet("""
            QWidget#Root {
                background: #F5F7FA;
                color: #1F2937;
                font-family: "Noto Sans CJK SC", "Microsoft YaHei", Arial;
                font-size: 13px;
            }
            QLabel#Title {
                font-size: 24px;
                font-weight: 700;
                color: #111827;
            }
            QLabel#Subtitle {
                font-size: 13px;
                color: #6B7280;
            }
            QLineEdit, QComboBox, QTextEdit, QTableWidget {
                background: #FFFFFF;
                border: 1px solid #D8DEE9;
                border-radius: 6px;
                padding: 7px;
                selection-background-color: #2563EB;
            }
            QTextEdit {
                line-height: 1.35;
            }
            QPushButton {
                background: #FFFFFF;
                border: 1px solid #CBD5E1;
                border-radius: 6px;
                padding: 8px 12px;
                color: #111827;
                font-weight: 600;
            }
            QPushButton:hover {
                background: #F8FAFC;
                border-color: #94A3B8;
            }
            QPushButton:pressed {
                background: #E5E7EB;
            }
            QPushButton:disabled {
                color: #9CA3AF;
                background: #F3F4F6;
                border-color: #E5E7EB;
            }
            QGroupBox {
                background: #FFFFFF;
                border: 1px solid #D8DEE9;
                border-radius: 8px;
                margin-top: 12px;
                padding: 12px 10px 10px 10px;
                font-weight: 700;
            }
            QGroupBox::title {
                subcontrol-origin: margin;
                left: 12px;
                padding: 0 4px;
                color: #374151;
            }
            QHeaderView::section {
                background: #F8FAFC;
                color: #374151;
                border: none;
                border-bottom: 1px solid #D8DEE9;
                padding: 7px;
                font-weight: 700;
            }
            QTableWidget {
                gridline-color: #E5E7EB;
            }
        """)

    def _install_log_handler(self) -> None:
        handler = QtLogHandler(self._log)
        handler.setFormatter(logging.Formatter("[%(levelname)s] %(message)s"))
        logging.getLogger().addHandler(handler)

    def _choose_dir(self) -> None:
        directory = QtWidgets.QFileDialog.getExistingDirectory(self, "选择 ZDEM 数据目录", self._path_edit.text())
        if directory:
            self._path_edit.setText(directory)
            self._scan_data()

    def _target_group(self) -> str:
        return self._group_edit.text().strip() or "ALL"

    def _scan_data(self) -> None:
        data_dir = self._path_edit.text().strip().strip('"').strip("'")
        if not data_dir:
            self._warn("请先选择数据目录。")
            return
        if not os.path.isdir(data_dir):
            self._warn(f"目录不存在或不可访问：{data_dir}")
            return

        self._data_dir = data_dir
        self._base_fn, self._evolution_list = scan_directory(data_dir)
        self._timesteps = None
        self._damage_rows = []
        self._plot.clear()
        self._table.setRowCount(0)

        if not self._base_fn:
            self._set_ready(False)
            self._summary.setText("扫描失败：目录下缺失 all_*_ini.dat 基准文件。")
            return
        if not self._evolution_list:
            self._set_ready(False)
            self._summary.setText("扫描失败：目录下没有可用的 all_*.dat 演化文件。")
            return

        try:
            self._baseline = parse_baseline(os.path.join(data_dir, self._base_fn), self._target_group())
        except Exception as exc:
            self._set_ready(False)
            self._summary.setText(f"基准文件解析失败：{exc}")
            logging.exception("基准文件解析失败")
            return

        steps = [ts for ts, _ in self._evolution_list]
        self._step_combo.clear()
        for ts in steps:
            self._step_combo.addItem(str(ts), ts)
        self._step_combo.setEnabled(True)

        self._summary.setText(
            "\n".join([
                "数据扫描完成",
                f"目录：{data_dir}",
                f"基准文件：{self._base_fn}",
                f"演化文件数：{len(self._evolution_list)}",
                f"步长范围：{min(steps)} - {max(steps)}",
                f"颗粒数量：{len(self._baseline.particle_ids)}",
                f"基准粘结数量：{len(self._baseline.bond_pairs)}",
                f"分析组别：{self._target_group()}",
            ])
        )
        self._set_ready(True)
        logging.info("数据扫描完成：%s", data_dir)

    def _set_ready(self, ready: bool) -> None:
        self._global_btn.setEnabled(ready)
        self._roi_btn.setEnabled(ready)
        self._playback_btn.setEnabled(ready)
        self._open_results_btn.setEnabled(bool(self._data_dir))
        self._step_combo.setEnabled(ready)

    def _load_timesteps(self) -> list[ParsedTimestep]:
        if self._timesteps is None:
            logging.info("正在解析全时序数据...")
            self._timesteps = parse_all_timesteps(self._data_dir, self._evolution_list, self._target_group())
        return self._timesteps

    def _run_global_analysis(self) -> None:
        if self._baseline is None:
            self._warn("请先扫描数据。")
            return
        try:
            rows = compute_damage_series(self._baseline, self._load_timesteps())
            if not rows:
                self._warn("基准粘结数量为 0，无法计算损伤。")
                return
            results_dir = os.path.join(self._data_dir, "results")
            os.makedirs(results_dir, exist_ok=True)
            out_path = os.path.join(results_dir, "damage_evolution.csv")
            save_damage_csv(rows, out_path)
            self._damage_rows = rows
            self._render_damage(rows)
            logging.info("全局损伤分析完成：%s", out_path)
            QtWidgets.QMessageBox.information(self, "完成", f"损伤分析已完成。\n{out_path}")
        except Exception as exc:
            logging.exception("全局损伤分析失败")
            self._warn(f"全局损伤分析失败：{exc}")

    def _render_damage(self, rows: list[DamageRow]) -> None:
        self._plot.clear()
        x = [r.timestep for r in rows]
        y = [r.damage_rate for r in rows]
        self._plot.plot(x, y, pen=pg.mkPen("#1f77b4", width=2), symbol="o", symbolSize=5)

        peak = next((r for r in rows if r.is_peak_velocity), None)
        if peak is not None:
            self._plot.plot([peak.timestep], [peak.damage_rate], pen=None, symbol="x", symbolSize=14, symbolBrush="#d62728")

        self._table.setRowCount(len(rows))
        for row_idx, row in enumerate(rows):
            values = [
                str(row.timestep),
                str(row.n_alive),
                str(row.n_broken),
                str(row.newly_broken),
                f"{row.damage_rate:.4%}",
                "峰值" if row.is_peak_velocity else "",
            ]
            for col, value in enumerate(values):
                item = QtWidgets.QTableWidgetItem(value)
                self._table.setItem(row_idx, col, item)
        self._table.resizeColumnsToContents()

    def _open_roi(self) -> None:
        if self._baseline is None:
            self._warn("请先扫描数据。")
            return
        timestep = int(self._step_combo.currentData())
        ts_map = dict(self._evolution_list)
        try:
            current = parse_timestep(os.path.join(self._data_dir, ts_map[timestep]), timestep, self._target_group())
            win = SelectionWindow(self._baseline, current, timestep, self._data_dir)
            self._child_windows.append(win)
            win.show()
        except Exception as exc:
            logging.exception("ROI 窗口打开失败")
            self._warn(f"ROI 窗口打开失败：{exc}")

    def _open_playback(self) -> None:
        if self._baseline is None:
            self._warn("请先扫描数据。")
            return
        try:
            win = PlaybackWindow(self._baseline, self._load_timesteps())
            self._child_windows.append(win)
            win.show()
        except Exception as exc:
            logging.exception("回放窗口打开失败")
            self._warn(f"回放窗口打开失败：{exc}")

    def _open_results_dir(self) -> None:
        if not self._data_dir:
            return
        results_dir = os.path.join(self._data_dir, "results")
        os.makedirs(results_dir, exist_ok=True)
        self._log.append(f"结果目录：{results_dir}")
        QtWidgets.QMessageBox.information(self, "结果目录", results_dir)

    def _warn(self, message: str) -> None:
        logging.warning(message)
        QtWidgets.QMessageBox.warning(self, "提示", message)
