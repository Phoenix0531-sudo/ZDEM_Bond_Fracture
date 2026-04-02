"""
框选分析视图 (重构版)。

极致简约逻辑：
1. 只绘制颗粒散点图 (ScatterPlotItem)，不绘制任何线段。
2. 鼠标划框后，获取框内颗粒 ID。
3. 后台基于 ID 集合交叉统计选区内的粘结损耗。
"""

from __future__ import annotations

import os
from typing import TYPE_CHECKING, Any

import numpy as np
import pyqtgraph as pg
from pyqtgraph.Qt import QtCore, QtWidgets

if TYPE_CHECKING:
    from core.parser import BaselineData, ParsedTimestep


class CustomViewBox(pg.ViewBox):
    """支持鼠标左键划框选区的 ViewBox。"""
    
    sig_selection: QtCore.Signal = QtCore.Signal(object)

    def __init__(self, parent: QtWidgets.QGraphicsItem | None = None, **kwargs: Any):
        super().__init__(parent=parent, **kwargs)
        self._rect = QtWidgets.QGraphicsRectItem(0, 0, 0, 0)
        pen = pg.mkPen(color='#F1C40F', width=2, style=QtCore.Qt.PenStyle.DashLine)
        self._rect.setPen(pen)
        self._rect.setBrush(pg.mkBrush(color=(241, 196, 15, 30))) # 极淡的黄色背景
        self._rect.setZValue(1e9)
        self._rect.hide()
        self.addItem(self._rect)
        self._start = None

    def mouseDragEvent(self, ev: Any, axis: Any = None) -> None:
        if ev.button() == QtCore.Qt.MouseButton.LeftButton:
            ev.accept()
            pos = self.mapSceneToView(ev.pos())
            if ev.isStart():
                self._start = pos
                self._rect.setRect(pos.x(), pos.y(), 0, 0)
                self._rect.show()
            elif ev.isFinish():
                if self._start:
                    p1 = self._start
                    p2 = pos
                    x_min, x_max = min(p1.x(), p2.x()), max(p1.x(), p2.x())
                    y_min, y_max = min(p1.y(), p2.y()), max(p1.y(), p2.y())
                    self.sig_selection.emit((x_min, y_min, x_max, y_max))
                self._start = None
                self._rect.hide()
            else:
                if self._start:
                    p1 = self._start
                    p2 = pos
                    x, y = min(p1.x(), p2.x()), min(p1.y(), p2.y())
                    w, h = abs(p1.x() - p2.x()), abs(p1.y() - p2.y())
                    self._rect.setRect(x, y, w, h)
        else:
            super().mouseDragEvent(ev, axis)


class SelectionWindow(QtWidgets.QMainWindow):
    """框选分析交互窗口。"""

    _p_ids: np.ndarray    # 所有颗粒 ID
    _p_xy:  np.ndarray    # 所有颗粒 XY
    _b_ids: np.ndarray    # 基准粘结 ID 对
    _c_ids: np.ndarray    # 当前粘结 ID 对

    def __init__(self, baseline: BaselineData, current: ParsedTimestep, 
                 timestep: int, data_dir: str):
        super().__init__()
        self.setWindowTitle(f'框选分析 - Region Damage Analysis [Step {timestep}]')
        self.resize(1100, 850)

        # 核心数据映射
        self._p_ids = baseline.particle_ids
        self._p_xy  = baseline.particle_xy
        self._b_ids = baseline.bond_pairs
        self._c_ids = current.bond_pairs
        
        self._data_dir = data_dir
        self._timestep = timestep
        self._selection_cache: dict | None = None

        self._init_ui()

    def _init_ui(self) -> None:
        central = QtWidgets.QWidget()
        self.setCentralWidget(central)
        lay = QtWidgets.QVBoxLayout(central)
        lay.setContentsMargins(10, 10, 10, 10)

        # 绘图区域
        self._vb = CustomViewBox()
        self._pw = pg.PlotWidget(viewBox=self._vb)
        self._pw.setAspectLocked(True)
        self._pw.setBackground('#0D1117') # 接近 Github 的深色背景
        self._pw.showGrid(x=True, y=True, alpha=0.1)
        lay.addWidget(self._pw)

        # 1. 主散点层：所有颗粒
        self._scatter = pg.ScatterPlotItem(
            pos=self._p_xy,
            size=3,
            brush='#30363D', # 哑光深灰
            pen=None,
            hoverable=False
        )
        self._pw.addItem(self._scatter)

        # 2. 高亮层：选中的颗粒
        self._high = pg.ScatterPlotItem(
            size=5,
            brush=pg.mkBrush(color='#238636'), # Github 绿
            pen=pg.mkPen(color='#3FB950', width=1)
        )
        self._pw.addItem(self._high)

        # 状态统计栏
        panel = QtWidgets.QFrame()
        panel.setStyleSheet('background: #161B22; border-radius: 6px;')
        panel_lay = QtWidgets.QHBoxLayout(panel)
        
        self._info = QtWidgets.QLabel('模式：框选分析 | 等待划定区域...')
        self._info.setStyleSheet('font-family: Consolas, monospace; font-size: 13px; color: #C9D1D9;')
        panel_lay.addWidget(self._info)

        panel_lay.addStretch()

        self._btn = QtWidgets.QPushButton('导出分析报告(CSV)')
        self._btn.setEnabled(False)
        self._btn.setStyleSheet(
            'QPushButton { background: #238636; color: white; border: none; padding: 6px 15px; border-radius: 4px; font-weight: bold; } '
            'QPushButton:hover { background: #2EA043; }'
            'QPushButton:disabled { background: #21262D; color: #484F58; }'
        )
        self._btn.clicked.connect(self._on_export)
        panel_lay.addWidget(self._btn)

        lay.addWidget(panel)

        # 连接信号
        self._vb.sig_selection.connect(self._on_selection)
        
        # ── 重点：硬编码实验区域尺寸 (适配 ZDEM 岩石实验舱) ─────────────
        # 强制设置初始视野为 X:[0, 9000], Y:[0, 15000]，适配真实物理舱体
        self._pw.getViewBox().setRange(
            xRange=(0, 9000), 
            yRange=(0, 15000), 
            padding=0
        )

    def _on_selection(self, rect: tuple[float, float, float, float]) -> None:
        """核心逻辑：从空间范围 -> ID 集合 -> 粘结状态查询。"""
        from core.calculator import filter_particles_in_rect, count_internal_bonds

        # 1. 空间查询：哪些颗粒在框内
        mask = filter_particles_in_rect(self._p_xy, rect)
        indices = np.where(mask)[0]
        n_parts = len(indices)

        if n_parts == 0:
            self._info.setText('选区内无颗粒。')
            self._high.setData(pos=np.empty((0, 2)))
            self._btn.setEnabled(False)
            return

        # 2. 提取这些颗粒的 ID
        sel_ids_array = self._p_ids[indices]
        sel_ids_set = set(sel_ids_array.tolist())

        # 3. 后台交叉查询两端都在 ID 集合内的粘结
        n_base = count_internal_bonds(self._b_ids, sel_ids_set)
        n_curr = count_internal_bonds(self._c_ids, sel_ids_set)
        n_broke = n_base - n_curr
        dmg = n_broke / n_base if n_base > 0 else 0.0

        # 4. 更新视图与面板
        self._high.setData(pos=self._p_xy[indices])
        
        msg = f'已选中: {n_parts} 颗粒 | 选区粘结: {n_base} | 断裂: {n_broke} | 损伤率: {dmg:.4%}'
        self._info.setText(msg)
        self._info.setStyleSheet('font-family: Consolas, monospace; font-size: 13px; color: #58A6FF; font-weight: bold;')
        
        # 缓存记录以便导出
        self._selection_cache = {
            'timestep': self._timestep,
            'rect': rect,
            'n_parts': n_parts,
            'ids': sel_ids_array,
            'n_base': n_base,
            'n_broken': n_broke,
            'damage': dmg
        }
        self._btn.setEnabled(True)

    def _on_export(self) -> None:
        """导出 CSV。"""
        if not self._selection_cache:
            return
        
        c = self._selection_cache
        fname = f'selection_step_{self._timestep}.csv'
        fpath = os.path.join(self._data_dir, fname)
        
        import csv
        try:
            with open(fpath, 'w', newline='', encoding='utf-8-sig') as f:
                writer = csv.writer(f)
                writer.writerow(['Property', 'Value'])
                writer.writerow(['Analysis Type', 'Region Selection Detail'])
                writer.writerow(['Timestep', c['timestep']])
                writer.writerow(['X_Range', f"{c['rect'][0]} ~ {c['rect'][2]}"])
                writer.writerow(['Y_Range', f"{c['rect'][1]} ~ {c['rect'][3]}"])
                writer.writerow(['Selected Particles', c['n_parts']])
                writer.writerow(['Region Base Bonds', c['n_base']])
                writer.writerow(['Region Broken Bonds', c['n_broken']])
                writer.writerow(['Region Damage Rate', f"{c['damage']:.6f}"])
                writer.writerow([])
                writer.writerow(['Particle IDs in Selection'])
                for pid in c['ids']:
                    writer.writerow([pid])
            
            QtWidgets.QMessageBox.information(self, '导出成功', f'数据已保存在同目录下：\n{fname}')
        except Exception as e:
            QtWidgets.QMessageBox.warning(self, '解析错误', f'保存文件失败：\n{str(e)}')
