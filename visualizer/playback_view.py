"""
时序播放器视图 — 动态变形回放重构。

1. 同步论文级白底主题。
2. 支持物理尺度 (pxMode=False) 渲染，随滑块实时展现颗粒位移与鼓胀。
3. 锁定坐标视野，提供丝滑的回放体验。
"""

from __future__ import annotations

import sys
from typing import TYPE_CHECKING, List, Any

import numpy as np
import pyqtgraph as pg
from pyqtgraph.Qt import QtCore, QtWidgets

# 全局白底配置
pg.setConfigOption('background', 'w')
pg.setConfigOption('foreground', 'k')

if TYPE_CHECKING:
    from core.parser import BaselineData, ParsedTimestep


class PlaybackWindow(QtWidgets.QMainWindow):
    """时序回放分析窗口 (支持变形展示)。"""

    def __init__(self, baseline: BaselineData, timesteps: List[ParsedTimestep]):
        super().__init__()
        self.setWindowTitle('损伤演化与变形回放 — Dynamic P-Viewer')
        self.resize(1100, 900)

        # 数据注入
        self._baseline = baseline
        self._timesteps = timesteps
        
        self._init_ui()

    def _init_ui(self) -> None:
        central = QtWidgets.QWidget()
        self.setCentralWidget(central)
        lay = QtWidgets.QVBoxLayout(central)
        lay.setContentsMargins(15, 15, 15, 15)

        # 1. 顶部状态栏
        top_ctrl = QtWidgets.QHBoxLayout()
        self._label = QtWidgets.QLabel('准备就绪，拖动滑块开始回放...')
        self._label.setStyleSheet('font-family: Consolas; font-weight: bold; font-size: 14px; color: #333;')
        top_ctrl.addWidget(self._label)
        top_ctrl.addStretch()
        lay.addLayout(top_ctrl)

        # 2. 绘图区
        self._pw = pg.PlotWidget()
        self._pw.setAspectLocked(True)
        self._pw.showGrid(x=True, y=True, alpha=0.3)
        
        # 锁定物理视野 [0, 9000] x [0, 15000]
        self._pw.setLimits(xMin=0, xMax=9000, yMin=0, yMax=15000)
        self._pw.setRange(xRange=[0, 9000], yRange=[0, 15000], padding=0.05)
        
        lay.addWidget(self._pw)

        # 3. 动态数据图层
        # 使用 pxMode=False 展现真实颗粒直径
        self._scatter = pg.ScatterPlotItem(
            pxMode=False,
            brush=pg.mkBrush(180, 180, 180, 255),
            pen=pg.mkPen(color='k', width=0.5)
        )
        self._pw.addItem(self._scatter)

        # 4. 底部控制滑块
        self._slider = QtWidgets.QSlider(QtCore.Qt.Orientation.Horizontal)
        self._slider.setMinimum(0)
        self._slider.setMaximum(len(self._timesteps) - 1)
        self._slider.setTickPosition(QtWidgets.QSlider.TickPosition.TicksBelow)
        self._slider.setTickInterval(max(1, len(self._timesteps) // 20))
        self._slider.valueChanged.connect(self._on_slider_change)
        
        # 美化滑块
        self._slider.setMinimumHeight(40)
        lay.addWidget(self._slider)

        # 初始刷新
        self._on_slider_change(0)

    def _on_slider_change(self, idx: int) -> None:
        """核心回放刷新逻辑：同步更新位置与损伤统计。"""
        if idx >= len(self._timesteps): return
        
        ts_data = self._timesteps[idx]
        
        # 计算全局损伤百分比
        b_count = len(ts_data.bond_pairs)
        b_base  = len(self._baseline.bond_pairs)
        broke   = b_base - b_count
        rate    = broke / b_base if b_base > 0 else 0.0
        
        # 更新文字
        msg = f'Step: {ts_data.timestep:<8d} | Bonds: {b_count:<6d} | Broken: {broke:<6d} | Dmg: {rate:.4%}'
        self._label.setText(msg)
        
        # ── 关键：更新真实的物理位移位置 ─────────────────────
        # 随着滑块拖动，颗粒会呈现出真实的鼓胀变形效果
        self._scatter.setData(
            x=ts_data.particle_xy[:, 0],
            y=ts_data.particle_xy[:, 1],
            size=ts_data.particle_radii * 2  # 实时半径数据
        )
