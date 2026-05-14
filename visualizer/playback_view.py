"""
时序回放分析窗口 (形态锁定版)。

1. 竖向比例锁定：固定窗口为 650x1000 竖长形态。
2. 平滑回放：同步位移、半径与损伤。
3. 极致纯净：无网格、白底。
"""

from __future__ import annotations

from typing import TYPE_CHECKING, Optional, Any

import numpy as np
import pyqtgraph as pg
from pyqtgraph.Qt import QtCore, QtWidgets
from core.config import AppConfig

# 全局基础配置
pg.setConfigOption('background', 'w')
pg.setConfigOption('foreground', 'k')
pg.setConfigOption('antialias', True)

if TYPE_CHECKING:
    from core.parser import BaselineData, ParsedTimestep


class PlaybackWindow(QtWidgets.QMainWindow):
    """时序回放播放器 — 形态锁定版。"""

    # 属性类型显式注解
    _baseline: BaselineData
    _timesteps: list[ParsedTimestep]
    _label: QtWidgets.QLabel
    _pw: pg.PlotWidget
    _scatter: pg.ScatterPlotItem
    _slider: QtWidgets.QSlider
    _timer: QtCore.QTimer
    _play_btn: QtWidgets.QPushButton
    _speed_box: QtWidgets.QSpinBox

    def __init__(self, baseline: BaselineData, timesteps: list[ParsedTimestep]):
        super().__init__()
        self.setWindowTitle('动态变形回放 (Playback)')
        
        # 尺寸严格锁定 (使用配置)
        self.setFixedSize(AppConfig.WINDOW_WIDTH, AppConfig.WINDOW_HEIGHT)

        # 数据缓存
        self._baseline = baseline
        self._timesteps = timesteps
        self._timer = QtCore.QTimer(self)
        self._timer.timeout.connect(self._advance_frame)
        
        self._init_ui()

    def _init_ui(self) -> None:
        central = QtWidgets.QWidget()
        self.setCentralWidget(central)
        lay = QtWidgets.QVBoxLayout(central)
        lay.setContentsMargins(10, 10, 10, 10)

        # 1. 顶部状态
        self._label = QtWidgets.QLabel('准备...')
        self._label.setFixedHeight(30)
        self._label.setStyleSheet('font-family: Arial; font-weight: bold; color: #2C3E50;')
        lay.addWidget(self._label)

        # 2. 交互式绘图区 (形态锁定)
        self._pw = pg.PlotWidget()
        self._pw.setAspectLocked(True)
        self._pw.showGrid(x=False, y=False) # 纯净白底
        self._pw.setMouseEnabled(x=True, y=True)
        # 物理空间限位 (动态计算)
        p = AppConfig.LIMIT_PADDING
        self._pw.setLimits(
            xMin=-p, xMax=AppConfig.CHAMBER_WIDTH + p, 
            yMin=-p, yMax=AppConfig.CHAMBER_HEIGHT + p
        )
        lay.addWidget(self._pw)

        # 绘制实验舱物理边界
        w, h = AppConfig.CHAMBER_WIDTH, AppConfig.CHAMBER_HEIGHT
        self._pw.plot([0, w, w, 0, 0], [0, 0, h, h, 0], 
                      pen=pg.mkPen('k', width=1.5))

        # 动态轨迹层
        self._scatter = pg.ScatterPlotItem(
            pxMode=False,
            brush=pg.mkBrush(200, 200, 200, 255),
            pen=pg.mkPen(color='k', width=AppConfig.SCATTER_PEN_WIDTH)
        )
        self._pw.addItem(self._scatter)

        # 4. 底部播放控制
        panel = QtWidgets.QFrame()
        panel.setFixedHeight(96)
        p_lay = QtWidgets.QVBoxLayout(panel)
        
        self._slider = QtWidgets.QSlider(QtCore.Qt.Orientation.Horizontal)
        self._slider.setMinimum(0)
        self._slider.setMaximum(len(self._timesteps) - 1)
        self._slider.setTickPosition(QtWidgets.QSlider.TickPosition.TicksBelow)
        self._slider.setTickInterval(max(1, len(self._timesteps) // 10))
        self._slider.valueChanged.connect(self._on_slider_change)
        p_lay.addWidget(self._slider)

        controls = QtWidgets.QHBoxLayout()
        prev_btn = QtWidgets.QPushButton("上一步")
        self._play_btn = QtWidgets.QPushButton("播放")
        next_btn = QtWidgets.QPushButton("下一步")
        self._speed_box = QtWidgets.QSpinBox()
        self._speed_box.setRange(50, 2000)
        self._speed_box.setSingleStep(50)
        self._speed_box.setValue(250)
        self._speed_box.setSuffix(" ms")

        prev_btn.clicked.connect(self._step_prev)
        self._play_btn.clicked.connect(self._toggle_play)
        next_btn.clicked.connect(self._step_next)
        self._speed_box.valueChanged.connect(self._on_speed_changed)

        controls.addWidget(prev_btn)
        controls.addWidget(self._play_btn)
        controls.addWidget(next_btn)
        controls.addStretch()
        controls.addWidget(QtWidgets.QLabel("间隔"))
        controls.addWidget(self._speed_box)
        p_lay.addLayout(controls)
        
        lay.addWidget(panel)

        # 首次加载与对焦
        self._on_slider_change(0)
        self._pw.autoRange()

    def _on_slider_change(self, idx: int) -> None:
        """回放刷新。"""
        if idx >= len(self._timesteps): return
        
        ts_data = self._timesteps[idx]
        b_count = len(ts_data.bond_pairs)
        b_base  = len(self._baseline.bond_pairs)
        rate    = (b_base - b_count) / b_base if b_base > 0 else 0.0
        
        msg = f'Step: {ts_data.timestep:<8d} | 存活: {b_count:<6d} | 损伤: {rate:.4%}'
        self._label.setText(msg)
        
        self._scatter.setData(
            x=ts_data.particle_xy[:, 0],
            y=ts_data.particle_xy[:, 1],
            size=ts_data.particle_radii * 2
        )

    def _toggle_play(self) -> None:
        """播放或暂停时间序列。"""
        if self._timer.isActive():
            self._timer.stop()
            self._play_btn.setText("播放")
        else:
            self._timer.start(self._speed_box.value())
            self._play_btn.setText("暂停")

    def _on_speed_changed(self, value: int) -> None:
        """播放中调整速度时立即生效。"""
        if self._timer.isActive():
            self._timer.start(value)

    def _advance_frame(self) -> None:
        """自动推进一帧，到末尾后循环。"""
        if len(self._timesteps) == 0:
            return
        next_idx = self._slider.value() + 1
        if next_idx > self._slider.maximum():
            next_idx = 0
        self._slider.setValue(next_idx)

    def _step_prev(self) -> None:
        """手动回退一帧。"""
        self._slider.setValue(max(self._slider.minimum(), self._slider.value() - 1))

    def _step_next(self) -> None:
        """手动前进一帧。"""
        self._slider.setValue(min(self._slider.maximum(), self._slider.value() + 1))
