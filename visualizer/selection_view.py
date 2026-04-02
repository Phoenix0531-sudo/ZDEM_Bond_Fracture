"""
框选分析模块 — 可视化选区重构。

修正版：
1. 修复 QPointF | None 类型的布尔条件判定。
2. 增加必要的类型提示，消除 IDE 警告。
"""

from __future__ import annotations

import os
from typing import TYPE_CHECKING, Any, Dict, Optional, Tuple

import numpy as np
import pyqtgraph as pg
from pyqtgraph.Qt import QtCore, QtWidgets

if TYPE_CHECKING:
    from core.parser import BaselineData, ParsedTimestep


class CustomViewBox(pg.ViewBox):
    """支持鼠标左键拖拽选区的实时视图。"""
    
    sig_selection: QtCore.Signal = QtCore.Signal(object)

    def __init__(self, parent: Optional[QtWidgets.QGraphicsItem] = None, **kwargs: Any):
        super().__init__(parent=parent, **kwargs)
        # 初始化选区图形矩形
        self._rect = QtWidgets.QGraphicsRectItem(0, 0, 0, 0)
        
        # 选区外观配置
        pen = pg.mkPen(color='#F1C40F', width=2, style=QtCore.Qt.PenStyle.DashLine)
        self._rect.setPen(pen)
        self._rect.setBrush(pg.mkBrush(color=(241, 196, 15, 30)))
        self._rect.setZValue(1e9)
        self._rect.hide()
        self.addItem(self._rect)
        self._start: Optional[QtCore.QPointF] = None

    def mouseDragEvent(self, ev: Any, axis: Optional[Any] = None) -> None:
        """覆写拖拽事件。"""
        if ev.button() == QtCore.Qt.MouseButton.LeftButton:
            ev.accept()
            pos: QtCore.QPointF = self.mapSceneToView(ev.pos())
            if ev.isStart():
                self._start = pos
                self._rect.setRect(pos.x(), pos.y(), 0, 0)
                self._rect.show()
            elif ev.isFinish():
                if self._start is not None:
                    p1, p2 = self._start, pos
                    xmin, xmax = min(p1.x(), p2.x()), max(p1.x(), p2.x())
                    ymin, ymax = min(p1.y(), p2.y()), max(p1.y(), p2.y())
                    self.sig_selection.emit((xmin, ymin, xmax, ymax))
                self._start = None
                self._rect.hide()
            else:
                if self._start is not None:
                    p1, p2 = self._start, pos
                    rx, ry = min(p1.x(), p2.x()), min(p1.y(), p2.y())
                    rw, rh = abs(p1.x() - p2.x()), abs(p1.y() - p2.y())
                    self._rect.setRect(rx, ry, rw, rh)
        else:
            super().mouseDragEvent(ev, axis)


class SelectionWindow(QtWidgets.QMainWindow):
    """区域统计与交互主窗口。"""

    def __init__(self, baseline: BaselineData, current: ParsedTimestep, 
                 timestep: int, data_dir: str):
        super().__init__()
        self.setWindowTitle(f'分析选区 - 时间步 {timestep}')
        self.resize(1100, 850)

        # 数据持久化
        self._p_ids: np.ndarray = baseline.particle_ids
        self._p_xy:  np.ndarray = baseline.particle_xy
        self._b_ids: np.ndarray = baseline.bond_pairs
        self._c_ids: np.ndarray = current.bond_pairs
        
        self._data_dir: str = data_dir
        self._timestep: int = timestep
        self._selection_cache: Optional[Dict[str, Any]] = None

        self._init_ui()

    def _init_ui(self) -> None:
        central = QtWidgets.QWidget()
        self.setCentralWidget(central)
        lay = QtWidgets.QVBoxLayout(central)
        lay.setContentsMargins(10, 10, 10, 10)

        # 核心图形容器
        self._vb: CustomViewBox = CustomViewBox()
        self._pw: pg.PlotWidget = pg.PlotWidget(viewBox=self._vb)
        self._pw.setAspectLocked(True)
        self._pw.setBackground('#0D1117') 
        self._pw.showGrid(x=True, y=True, alpha=0.1)
        lay.addWidget(self._pw)

        # 1. 主层：绘制灰色颗粒本体背景
        self._scatter: pg.ScatterPlotItem = pg.ScatterPlotItem(
            pos=self._p_xy, size=3, brush='#30363D', pen=None, hoverable=False
        )
        self._pw.addItem(self._scatter)

        # 2. 高亮层：映射选中区域
        self._high: pg.ScatterPlotItem = pg.ScatterPlotItem(
            size=5, brush='#238636', pen=pg.mkPen(color='#3FB950', width=1)
        )
        self._pw.addItem(self._high)

        # 状态统计栏
        panel = QtWidgets.QFrame()
        panel_lay = QtWidgets.QHBoxLayout(panel)
        self._info: QtWidgets.QLabel = QtWidgets.QLabel('等待划定区域...')
        self._info.setStyleSheet('font-family: Arial; font-size: 13px; color: #C9D1D9;')
        panel_lay.addWidget(self._info)
        panel_lay.addStretch()

        self._btn: QtWidgets.QPushButton = QtWidgets.QPushButton('导出分析结果')
        self._btn.setEnabled(False)
        self._btn.setStyleSheet(
            'QPushButton { background: #238636; color: white; padding: 6px 12px; border-radius: 4px; font-weight: bold; } '
            'QPushButton:disabled { background: #21262D; color: #484F58; }'
        )
        self._btn.clicked.connect(self._on_export)
        panel_lay.addWidget(self._btn)
        lay.addWidget(panel)

        self._vb.sig_selection.connect(self._on_selection)
        
        # 强制视野对焦 (适配 9000x15000 区域)
        self._pw.getViewBox().setRange(xRange=(0, 9000), yRange=(0, 15000), padding=0)

    def _on_selection(self, rect: Tuple[float, float, float, float]) -> None:
        """核心选区分析算法。"""
        from core.calculator import filter_particles_in_rect, count_internal_bonds

        mask = filter_particles_in_rect(self._p_xy, rect)
        idxs = np.where(mask)[0]
        num_p = len(idxs)

        if num_p == 0:
            self._info.setText('选区内无有效数据点。')
            self._high.setData(pos=np.empty((0, 2)))
            self._btn.setEnabled(False)
            return

        # 映射 ID 集合进行后台交叉查询
        sel_ids = self._p_ids[idxs]
        id_set = set(sel_ids.tolist())

        n_base = count_internal_bonds(self._b_ids, id_set)
        n_curr = count_internal_bonds(self._c_ids, id_set)
        n_broke = n_base - n_curr
        rate = n_broke / n_base if n_base > 0 else 0.0

        # UI 更新回显
        self._high.setData(pos=self._p_xy[idxs])
        self._info.setText(f'已选颗粒: {num_p} | 区域粘结峰值: {n_base} | 破坏: {n_broke} | 损伤率: {rate:.4%}')
        
        self._selection_cache = {
            'timestep': self._timestep, 'rect': rect, 'n_parts': num_p,
            'ids': sel_ids, 'n_base': n_base, 'n_broken': n_broke, 'damage': rate
        }
        self._btn.setEnabled(True)

    def _on_export(self) -> None:
        """结果导出为 CSV。"""
        if self._selection_cache is None: return
        c = self._selection_cache
        fp = os.path.join(self._data_dir, f'selection_step_{self._timestep}.csv')
        
        import csv
        with open(fp, 'w', newline='', encoding='utf-8-sig') as f:
            writer = csv.writer(f)
            writer.writerow(['ZDEM Analysis Selection Report'])
            writer.writerow(['Step', c['timestep']])
            writer.writerow(['BaseP', c['n_parts']])
            writer.writerow(['BaseB', c['n_base']])
            writer.writerow(['BrokenB', c['n_broken']])
            writer.writerow(['DmgR', f"{c['damage']:.6f}"])
            writer.writerow([])
            writer.writerow(['Particle IDs'])
            for pid in c['ids']:
                writer.writerow([pid])
        
        QtWidgets.QMessageBox.information(self, '导出成功', f'报告已生成：\n{fp}')
