from typing import TYPE_CHECKING

import numpy as np
import pyqtgraph as pg
from pyqtgraph.Qt import QtCore, QtWidgets

if TYPE_CHECKING:
    from core.parser import BaselineData, ParsedTimestep

from core.calculator import (
    build_bond_endpoint_coords, bonds_to_line_data, compute_broken_bonds,
)


class PlaybackWindow(QtWidgets.QMainWindow):
    """回放时序演化。"""

    _baseline: 'BaselineData'
    _timesteps: list['ParsedTimestep']
    _p_xy: np.ndarray
    _b_xy1: np.ndarray
    _b_xy2: np.ndarray
    _b_id_map: dict[int, int]
    _pw: pg.PlotWidget
    _dyn: pg.PlotCurveItem
    _label: QtWidgets.QLabel
    _slider: QtWidgets.QSlider

    # 用于加速回放的缓存: {timestep_idx -> (x, y)}
    _cache: dict[int, tuple[np.ndarray | list[float], np.ndarray | list[float]]]

    def __init__(self, baseline: 'BaselineData', timesteps: list['ParsedTimestep']):
        super().__init__()
        self.setWindowTitle('DEM 损伤演化时序播放器')
        self.resize(1200, 900)

        self._baseline = baseline
        self._timesteps = timesteps
        self._cache = {}

        # 整理基准文件数据
        self._p_xy = baseline.particle_xy
        self._b_id_map = baseline.id_to_index
        
        # 预存基准粘结坐标 (用于绘制背景)
        b_xy1, b_xy2, _ = build_bond_endpoint_coords(
            baseline.bond_pairs, self._p_xy, self._b_id_map
        )
        self._b_xy1, self._b_xy2 = b_xy1, b_xy2

        self._init_ui()
        self._render_background()
        
        # 初始化第一帧
        if self._timesteps:
            self._on_slider(0)

        # ── 自动视角对焦 ──────────────────────
        if self._p_xy.size > 0:
            x_min, x_max = self._p_xy[:, 0].min(), self._p_xy[:, 0].max()
            y_min, y_max = self._p_xy[:, 1].min(), self._p_xy[:, 1].max()
            self._pw.setRange(xRange=[x_min, x_max], yRange=[y_min, y_max], padding=0.1)
        else:
            self._pw.autoRange()

    def _init_ui(self) -> None:
        """布局初始化。"""
        central = QtWidgets.QWidget()
        self.setCentralWidget(central)
        lay = QtWidgets.QVBoxLayout(central)
        lay.setContentsMargins(10, 10, 10, 10)

        # PlotWidget
        self._pw = pg.PlotWidget()
        self._pw.setAspectLocked(True)
        self._pw.setBackground('#121212')
        lay.addWidget(self._pw)

        # 动态线 (用于回放当前时间步的断裂)
        self._dyn = pg.PlotCurveItem()
        pen = pg.mkPen(color='#F28482', width=1.5)  # 橘红色断裂粘结
        self._dyn.setPen(pen)
        self._pw.addItem(self._dyn)

        # 底部控制栏
        bar = QtWidgets.QHBoxLayout()
        bar.setContentsMargins(10, 5, 10, 5)

        self._label = QtWidgets.QLabel('时间步: 0 / 0 | 断裂: 0')
        self._label.setStyleSheet('font-weight: bold; font-size: 14px; color: #E9ECEF;')
        bar.addWidget(self._label)

        self._slider = QtWidgets.QSlider(QtCore.Qt.Orientation.Horizontal)
        self._slider.setMinimum(0)
        self._slider.setMaximum(max(0, len(self._timesteps) - 1))
        self._slider.setTickPosition(QtWidgets.QSlider.TickPosition.TicksBelow)
        self._slider.valueChanged.connect(self._on_slider)
        self._slider.setStyleSheet(
            'QSlider::groove:horizontal { border: 1px solid #999; height: 6px; background: #333; margin: 2px 0; } '
            'QSlider::handle:horizontal { background: #F28482; border: 1px solid #5c5c5c; width: 18px; margin: -6px 0; border-radius: 9px; }'
        )
        bar.addWidget(self._slider, 1)

        lay.addLayout(bar)

    def _render_background(self) -> None:
        """绘制所有基准粘结 (半透明灰色作为底图)。"""
        # ── 绘制颗粒本体背景点 ──────────────────────
        p_item = pg.ScatterPlotItem(
            pos=self._p_xy, 
            size=3, 
            brush='#212529', 
            pen=None, 
            hoverable=False
        )
        self._pw.addItem(p_item)

        bx, by = bonds_to_line_data(self._b_xy1, self._b_xy2)
        bg_pen = pg.mkPen(color='#343A40', width=0.8) # 深灰
        bg_item = pg.PlotCurveItem(bx, by, pen=bg_pen, connect='pairs')
        self._pw.addItem(bg_item)

    def _on_slider(self, idx: int) -> None:
        """响应进度条拖拽。"""
        if idx >= len(self._timesteps):
            return

        ts: 'ParsedTimestep' = self._timesteps[idx]
        
        # 检查缓存
        if idx in self._cache:
            x, y = self._cache[idx]
        else:
            # 计算这一步的断裂粘结 (基准 set - 当前时间步 set)
            broken_ids = compute_broken_bonds(
                self._baseline.bond_pairs, ts.bond_pairs
            )
            
            broken_arr: np.ndarray = np.array(list(broken_ids), dtype=np.int64)
            kxy1, kxy2, _ = build_bond_endpoint_coords(
                broken_arr, self._p_xy, self._b_id_map
            )
            x, y = bonds_to_line_data(kxy1, kxy2)
            self._cache[idx] = (x, y)

        # 更新绘图数据
        if len(x) > 0:
            self._dyn.setData(x, y, connect='pairs')
        else:
            self._dyn.setData([], [])

        # 更新标签
        n_broken = len(x) // 2
        self._label.setText(
            f'【时间步: {ts.timestep:<8d}】 '
            f'已断裂粘结数: {n_broken}'
        )
