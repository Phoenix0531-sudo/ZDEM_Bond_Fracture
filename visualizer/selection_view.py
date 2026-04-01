"""
局部框选分析视图 (Bond Selection View)。

允许用户通过鼠标矩形框选，实时计算该区域内的局部损伤率。
"""

from __future__ import annotations

import os
from typing import TYPE_CHECKING, Any

if TYPE_CHECKING:
    import numpy as np
    from pyqtgraph.Qt import QtCore, QtGui, QtWidgets
    from core.parser import BaselineData, ParsedTimestep

try:
    import pyqtgraph as pg
    from pyqtgraph.Qt import QtCore, QtGui, QtWidgets
except ImportError:
    pass

from core.calculator import (
    build_bond_endpoint_coords, bonds_to_line_data, 
    filter_bonds_in_rect, compute_broken_bonds
)


class CustomViewBox(pg.ViewBox):
    """自定义子类，支持鼠标两点框选。"""
    
    # 信号: (min_x, min_y, max_x, max_y)
    sig_selection: 'QtCore.pyqtSignal' = QtCore.pyqtSignal(object)

    _rect: 'QtWidgets.QGraphicsRectItem'
    _start: 'QtCore.QPointF | None'

    def __init__(self, *args: Any, **kwargs: Any):
        super().__init__(*args, **kwargs)
        self._rect = QtWidgets.QGraphicsRectItem()
        pen = pg.mkPen(color='#F9C74F', width=2, style=QtCore.Qt.DashLine)
        self._rect.setPen(pen)
        self._rect.setBrush(pg.mkBrush(color=(249, 199, 79, 40))) # 半透明黄
        self._rect.setZValue(1e9)
        self._rect.hide()
        self.addItem(self._rect)
        self._start = None

    def mouseDragEvent(self, ev: 'QtGui.QMouseEvent', axis: Any = None) -> None:
        if ev.button() == QtCore.Qt.LeftButton:
            ev.accept()
            pos = self.mapSceneToView(ev.scenePos())
            if ev.isStart():
                self._start = pos
                self._rect.show()
            
            if self._start:
                x0, y0 = self._start.x(), self._start.y()
                x1, y1 = pos.x(), pos.y()
                r = QtCore.QRectF(min(x0, x1), min(y0, y1), abs(x1 - x0), abs(y1 - y0))
                self._rect.setRect(r)
            
            if ev.isFinish() and self._start:
                self.sig_selection.emit((min(x0, x1), min(y0, y1), max(x0, x1), max(y0, y1)))
                self._rect.hide()
        else:
            super().mouseDragEvent(ev, axis)


class SelectionWindow(QtWidgets.QMainWindow):
    """局部区域分析弹窗。"""

    _baseline: 'BaselineData'
    _ts: 'ParsedTimestep'
    _p_xy: 'np.ndarray'
    _b_id_map: dict[int, int]
    _b_xy1: 'np.ndarray'
    _b_xy2: 'np.ndarray'
    _c_xy1: 'np.ndarray'
    _c_xy2: 'np.ndarray'
    _k_xy1: 'np.ndarray'
    _k_xy2: 'np.ndarray'
    
    _pw: 'pg.PlotWidget'
    _vb: 'CustomViewBox'
    _info: 'QtWidgets.QLabel'
    _high: 'pg.PlotCurveItem | None'
    _btn: 'QtWidgets.QPushButton'

    def __init__(self, baseline: 'BaselineData', current_ts: 'ParsedTimestep', 
                 timestep: int, data_dir: str):
        super().__init__()
        self.setWindowTitle(f'局部损伤深度分析 - 时间步 {timestep}')
        self.resize(1000, 800)

        self._baseline = baseline
        self._ts = current_ts
        self._p_xy = baseline.particle_xy
        self._b_id_map = baseline.id_to_index
        self._high = None

        # 映射坐标数据
        self._b_xy1, self._b_xy2, _ = build_bond_endpoint_coords(
            baseline.bond_pairs, self._p_xy, self._b_id_map
        )
        self._c_xy1, self._c_xy2, _ = build_bond_endpoint_coords(
            current_ts.bond_pairs, self._p_xy, self._b_id_map
        )
        
        # 时序断裂粘结
        broken_ids = compute_broken_bonds(baseline.bond_pairs, current_ts.bond_pairs)
        
        import numpy as np
        broken_arr: 'np.ndarray' = np.array(list(broken_ids), dtype=np.int64)
        self._k_xy1, self._k_xy2, _ = build_bond_endpoint_coords(
            broken_arr, self._p_xy, self._b_id_map
        )

        self._init_ui()

    def _init_ui(self) -> None:
        central = QtWidgets.QWidget()
        self.setCentralWidget(central)
        lay = QtWidgets.QVBoxLayout(central)
        
        self._vb = CustomViewBox()
        self._pw = pg.PlotWidget(viewBox=self._vb)
        self._pw.setAspectLocked(True)
        self._pw.setBackground('#1a1a2e')
        lay.addWidget(self._pw)

        # 背景层: 全局存活粘结
        cx, cy = bonds_to_line_data(self._c_xy1, self._c_xy2)
        alive_pen = pg.mkPen(color='#7FB3D5', width=0.8) # 浅蓝
        self._pw.addItem(pg.PlotCurveItem(cx, cy, pen=alive_pen, connect='pairs'))

        # 背景层: 断裂粘结
        kx, ky = bonds_to_line_data(self._k_xy1, self._k_xy2)
        k_pen = pg.mkPen(color='#E17055', width=1.0) # 深红
        self._pw.addItem(pg.PlotCurveItem(kx, ky, pen=k_pen, connect='pairs'))

        # 底部栏
        bar = QtWidgets.QHBoxLayout()
        self._info = QtWidgets.QLabel('请在图中点击左键并拖拽，框选目标分析区域。')
        self._info.setStyleSheet('font-size: 14px; font-weight: bold; color: #E9ECEF;')
        bar.addWidget(self._info)

        self._btn = QtWidgets.QPushButton('📤 导出选区原始 ID')
        self._btn.setEnabled(False)
        self._btn.setStyleSheet(
            'QPushButton { background: #27AE60; color: #FFFFFF; font-weight: bold; padding: 6px 12px; border-radius: 4px; } '
            'QPushButton:disabled { background: #454545; color: #888888; }'
        )
        bar.addWidget(self._btn)
        lay.addLayout(bar)

        self._vb.sig_selection.connect(self._on_selection)

    def _on_selection(self, rect: tuple[float, float, float, float]) -> None:
        """执行选区逻辑。"""
        if self._high:
            self._pw.removeItem(self._high)

        # 1. 过滤出基准状态下在框内的粘结
        mask_b = filter_bonds_in_rect(self._b_xy1, self._b_xy2, rect)
        n_base = int(mask_b.sum())
        
        # 2. 过滤出当前状态下在框内的存活/断裂
        mask_k = filter_bonds_in_rect(self._k_xy1, self._k_xy2, rect)
        n_broken = int(mask_k.sum())
        
        rate = n_broken / n_base if n_base > 0 else 0.0

        # 高亮当前选区内的断裂（鲜艳的红色）
        sel1 = self._k_xy1[mask_k]
        sel2 = self._k_xy2[mask_k]
        hx, hy = bonds_to_line_data(sel1, sel2)
        self._high = pg.PlotCurveItem(hx, hy, pen=pg.mkPen(color='#FF0000', width=2.5), connect='pairs')
        self._pw.addItem(self._high)

        self._info.setText(
            f'【框选统计】 基准粘结: {n_base:<6d} | '
            f'区域断裂: {n_broken:<6d} | 局部损伤率: {rate:.4%}'
        )
        self._btn.setEnabled(n_base > 0)
