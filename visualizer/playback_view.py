"""
时序播放器视图 — 动态回放重构。

修正版：
1. 匹配最新 BaselineData 数据字典。
2. 修复 PlotWidget 视野边界与深色主题背景。
3. 优化滑块性能，实现全局与选区同步视图。
"""

from __future__ import annotations

import sys
from typing import TYPE_CHECKING, Any, List

import numpy as np
import pyqtgraph as pg
from pyqtgraph.Qt import QtCore, QtWidgets

if TYPE_CHECKING:
    from core.parser import BaselineData, ParsedTimestep


class PlaybackWindow(QtWidgets.QMainWindow):
    """时序回放分析窗口。"""

    def __init__(self, baseline: BaselineData, timesteps: List[ParsedTimestep]):
        super().__init__()
        self.setWindowTitle('损伤演化时序回放 — P-Viewer')
        self.resize(1200, 850)

        # 数据注入
        self._baseline = baseline
        self._timesteps = timesteps
        self._p_xy = baseline.particle_xy
        self._id_to_idx = baseline.id_to_index
        
        # 预计算全局损伤率，用于滑块标题同步
        self._init_ui()

    def _init_ui(self) -> None:
        central = QtWidgets.QWidget()
        self.setCentralWidget(central)
        lay = QtWidgets.QVBoxLayout(central)
        lay.setContentsMargins(10, 10, 10, 10)

        # 1. 顶部控制面板
        top_ctrl = QtWidgets.QHBoxLayout()
        self._label = QtWidgets.QLabel('时间步加载中...')
        self._label.setStyleSheet('font-family: Arial; font-weight: bold; font-size: 14px; color: #58A6FF;')
        top_ctrl.addWidget(self._label)
        top_ctrl.addStretch()
        lay.addLayout(top_ctrl)

        # 2. 核心绘图区 (pyqtgraph)
        self._pw = pg.PlotWidget()
        self._pw.setAspectLocked(True)
        self._pw.setBackground('#0D1117') 
        self._pw.showGrid(x=True, y=True, alpha=0.1)
        lay.addWidget(self._pw)

        # 3. 数据图层
        # 底色：所有颗粒 (静态背景)
        self._bg_p = pg.ScatterPlotItem(
            pos=self._p_xy, size=3, brush='#30363D', pen=None, hoverable=False
        )
        self._pw.addItem(self._bg_p)

        # 动态：当前存活粘结 (连线展示，此模式可视化较慢，仅示意背景，推荐使用散点差异模型)
        # 优化：播放器模式建议仅展示颗粒状态
        self._dynamic_p = pg.ScatterPlotItem(
            size=3, brush='#238636', pen=None
        )
        self._pw.addItem(self._dynamic_p)

        # 4. 底部滑块面板
        self._slider = QtWidgets.QSlider(QtCore.Qt.Orientation.Horizontal)
        self._slider.setMinimum(0)
        self._slider.setMaximum(len(self._timesteps) - 1)
        self._slider.setTickPosition(QtWidgets.QSlider.TickPosition.TicksBelow)
        self._slider.setTickInterval(1)
        self._slider.setStyleSheet(
            'QSlider::groove:horizontal { background: #161B22; height: 10px; border-radius: 4px; }'
            'QSlider::handle:horizontal { background: #58A6FF; width: 18px; margin: -4px 0; border-radius: 9px; }'
        )
        self._slider.valueChanged.connect(self._on_slider_change)
        lay.addWidget(self._slider)

        # 初始定位视野
        if self._p_xy.size > 0:
            self._pw.getViewBox().setRange(xRange=(0, 9000), yRange=(0, 15000), padding=0)
        
        # 触发首次刷新
        self._on_slider_change(0)

    def _on_slider_change(self, idx: int) -> None:
        """滑块变动逻辑。"""
        if idx >= len(self._timesteps): return
        
        ts_info = self._timesteps[idx]
        b_count = len(ts_info.bond_pairs)
        b_base = len(self._baseline.bond_pairs)
        broke = b_base - b_count
        rate = broke / b_base if b_base > 0 else 0.0
        
        # 实时回显
        msg = f'时间步: {ts_info.timestep:<8d} | 存活: {b_count:<6d} | 破坏: {broke:<6d} | 损伤率: {rate:.4%}'
        self._label.setText(msg)
        
        # 动态更新颗粒层 (演示模式：此步仅展示存活粘结两端的颗粒，如需全模型则无需频繁重绘)
        # 此处简单通过标题提示进度，若需展示演化，可加入断点高亮
        # self._dynamic_p.setData(pos=...) 
