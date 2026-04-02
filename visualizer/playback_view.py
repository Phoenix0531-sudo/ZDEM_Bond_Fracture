"""
时序回放分析窗口 (交互解放修复版)。

1. 视图解放：支持滚轮无限缩放与自由平移。
2. 自动量程：加载数据后调用 autoRange()。
3. 论文配色：纯白背景加细微网格。
"""

from __future__ import annotations

from typing import TYPE_CHECKING, Optional, Any

import numpy as np
import pyqtgraph as pg
from pyqtgraph.Qt import QtCore, QtWidgets

# 全局基础配置
pg.setConfigOption('background', 'w')
pg.setConfigOption('foreground', 'k')
pg.setConfigOption('antialias', True)

if TYPE_CHECKING:
    from core.parser import BaselineData, ParsedTimestep


class PlaybackWindow(QtWidgets.QMainWindow):
    """动态变形回放播放器 — 交互解放版。"""

    # 属性显示注解
    _baseline: BaselineData
    _timesteps: list[ParsedTimestep]
    _label: QtWidgets.QLabel
    _pw: pg.PlotWidget
    _scatter: pg.ScatterPlotItem
    _slider: QtWidgets.QSlider

    def __init__(self, baseline: BaselineData, timesteps: list[ParsedTimestep]):
        super().__init__()
        self.setWindowTitle('动态变形回放 — [交互解放版]')
        self.resize(1100, 900)

        # 数据缓存
        self._baseline = baseline
        self._timesteps = timesteps
        
        self._init_ui()

    def _init_ui(self) -> None:
        central = QtWidgets.QWidget()
        self.setCentralWidget(central)
        lay = QtWidgets.QVBoxLayout(central)
        lay.setContentsMargins(15, 15, 15, 15)

        # 1. 顶部控制栏
        top_ctrl = QtWidgets.QHBoxLayout()
        self._label = QtWidgets.QLabel('滑块控制全量位移回放...')
        self._label.setStyleSheet('font-family: Arial; font-weight: bold; font-size: 14px; color: #333;')
        top_ctrl.addWidget(self._label)
        top_ctrl.addStretch()
        lay.addLayout(top_ctrl)

        # 2. 交互式绘图区 (交互解放)
        self._pw = pg.PlotWidget()
        self._pw.setAspectLocked(True)
        self._pw.showGrid(x=True, y=True, alpha=0.2)
        
        # 开启自由鼠标交互
        self._pw.setMouseEnabled(x=True, y=True)
        # 移除 setLimits，允许任意范围平移/滚轮缩放
        lay.addWidget(self._pw)

        # 3. 动态轨迹层 (物理尺寸展示)
        self._scatter = pg.ScatterPlotItem(
            pxMode=False,
            brush=pg.mkBrush(200, 200, 200, 255),
            pen=pg.mkPen(color='k', width=0.5)
        )
        self._pw.addItem(self._scatter)

        # 4. 时间轴滑块
        self._slider = QtWidgets.QSlider(QtCore.Qt.Orientation.Horizontal)
        self._slider.setMinimum(0)
        self._slider.setMaximum(len(self._timesteps) - 1)
        self._slider.setTickPosition(QtWidgets.QSlider.TickPosition.TicksBelow)
        self._slider.setTickInterval(max(1, len(self._timesteps) // 10))
        self._slider.valueChanged.connect(self._on_slider_change)
        self._slider.setMinimumHeight(45)
        lay.addWidget(self._slider)

        # 首次加载与对焦
        self._on_slider_change(0)
        self._pw.autoRange()

    def _on_slider_change(self, idx: int) -> None:
        """回放刷新：同步轨迹与统计。"""
        if idx >= len(self._timesteps): return
        
        ts_data = self._timesteps[idx]
        
        # 损伤率统计
        b_count = len(ts_data.bond_pairs)
        b_base  = len(self._baseline.bond_pairs)
        rate    = (b_base - b_count) / b_base if b_base > 0 else 0.0
        
        msg = f'Step: {ts_data.timestep:<8d} | 存活粘结: {b_count:<6d} | 总体损伤: {rate:.4%}'
        self._label.setText(msg)
        
        # 位移轨迹动态更新 (还原鼓胀变形)
        self._scatter.setData(
            x=ts_data.particle_xy[:, 0],
            y=ts_data.particle_xy[:, 1],
            size=ts_data.particle_radii * 2
        )
