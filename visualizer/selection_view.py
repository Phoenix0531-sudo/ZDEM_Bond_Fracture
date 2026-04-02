"""
框选分析模块 — 论文出版级渲染重构。

1. 全局白底主题。
2. 开启物理尺寸渲染 (pxMode=False)，展现真实颗粒半径与鼓胀位移。
3. 锁死坐标系限制，杜绝负值空间。
"""

from __future__ import annotations

import os
from typing import TYPE_CHECKING, Any, Dict, Optional, Tuple

import numpy as np
import pyqtgraph as pg
from pyqtgraph.Qt import QtCore, QtWidgets

# ── 论文出版级全局主题配置 ───────────────────────────────
pg.setConfigOption('background', 'w')  # 白底
pg.setConfigOption('foreground', 'k')  # 黑字

if TYPE_CHECKING:
    from core.parser import BaselineData, ParsedTimestep


class CustomViewBox(pg.ViewBox):
    """支持鼠标左键拖拽选区的实时视图。"""
    
    sig_selection: QtCore.Signal = QtCore.Signal(object)

    def __init__(self, parent: Optional[QtWidgets.QGraphicsItem] = None, **kwargs: Any):
        super().__init__(parent=parent, **kwargs)
        # 初始化选区图形矩形
        self._rect = QtWidgets.QGraphicsRectItem(0, 0, 0, 0)
        
        # 选区外观：亮橙色虚线 (在白底下更显眼)
        pen = pg.mkPen(color='#E67E22', width=2, style=QtCore.Qt.PenStyle.DashLine)
        self._rect.setPen(pen)
        self._rect.setBrush(pg.mkBrush(color=(230, 126, 34, 40))) # 极淡的橙色
        self._rect.setZValue(1e9)
        self._rect.hide()
        self.addItem(self._rect)
        self._start: Optional[QtCore.QPointF] = None

    def mouseDragEvent(self, ev: Any, axis: Optional[Any] = None) -> None:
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
        self.setWindowTitle(f'分析选区 - 时间步 {timestep} (物理变形展示)')
        self.resize(1100, 950)

        # 数据持久化 - 注意：绘图必须使用 current (当前步) 的坐标和半径
        self._p_ids: np.ndarray = baseline.particle_ids
        self._p_xy:  np.ndarray = current.particle_xy      # 真实变形位移
        self._p_rad: np.ndarray = current.particle_radii   # 真实物理半径
        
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
        # 开启工程网格
        self._pw.showGrid(x=True, y=True, alpha=0.3)
        
        # ── 重点：锁死物理坐标系边界 ───────────────────────────
        # 限制范围 [0, 9000] x [0, 15000]，剔除负数空间
        self._pw.setLimits(xMin=0, xMax=9000, yMin=0, yMax=15000)
        self._pw.setRange(xRange=[0, 9000], yRange=[0, 15000], padding=0.05)
        
        lay.addWidget(self._pw)

        # 1. 主层：绘制物理尺寸颗粒 (反映鼓胀位移)
        # pxMode=False 确保 size 代表物理坐标直径
        self._scatter: pg.ScatterPlotItem = pg.ScatterPlotItem(
            x=self._p_xy[:, 0],
            y=self._p_xy[:, 1],
            size=self._p_rad * 2,    # 半径 -> 直径
            pxMode=False,            # 关键：开启物理尺度模式
            brush=pg.mkBrush(180, 180, 180, 255), # 经典论文灰
            pen=pg.mkPen(color='k', width=0.5),    # 极细黑边提升质感
            hoverable=False
        )
        self._pw.addItem(self._scatter)

        # 2. 高亮层：选中区域也遵循物理尺寸
        self._high: pg.ScatterPlotItem = pg.ScatterPlotItem(
            pxMode=False,
            brush='#27AE60',         # 嫩绿色高亮
            pen=pg.mkPen(color='k', width=0.5)
        )
        self._pw.addItem(self._high)

        # 底部状态栏
        panel = QtWidgets.QFrame()
        panel.setStyleSheet('background: #F2F2F2; border-top: 1px solid #DCDCDC;')
        panel_lay = QtWidgets.QHBoxLayout(panel)
        self._info: QtWidgets.QLabel = QtWidgets.QLabel('模式：框选分析 | 对焦范围：0-9000, 0-15000')
        self._info.setStyleSheet('font-family: Consolas; font-size: 13px; color: #333;')
        panel_lay.addWidget(self._info)
        panel_lay.addStretch()

        self._btn: QtWidgets.QPushButton = QtWidgets.QPushButton('导出分析 CSV')
        self._btn.setEnabled(False)
        self._btn.setStyleSheet(
            'QPushButton { background: #2980B9; color: white; padding: 6px 15px; border-radius: 4px; border: none; } '
            'QPushButton:hover { background: #3498DB; }'
            'QPushButton:disabled { background: #BDC3C7; }'
        )
        self._btn.clicked.connect(self._on_export)
        panel_lay.addWidget(self._btn)
        lay.addWidget(panel)

        self._vb.sig_selection.connect(self._on_selection)

    def _on_selection(self, rect: Tuple[float, float, float, float]) -> None:
        """核心选区分析算法。"""
        from core.calculator import filter_particles_in_rect, count_internal_bonds

        mask = filter_particles_in_rect(self._p_xy, rect)
        idxs = np.where(mask)[0]
        num_p = len(idxs)

        if num_p == 0:
            self._info.setText('区域内无物理颗粒。')
            self._high.setData(pos=np.empty((0, 2)))
            self._btn.setEnabled(False)
            return

        # 获取 ID 集合查粘结
        sel_ids = self._p_ids[idxs]
        id_set = set(sel_ids.tolist())

        n_base = count_internal_bonds(self._b_ids, id_set)
        n_curr = count_internal_bonds(self._c_ids, id_set)
        broke = n_base - n_curr
        rate = broke / n_base if n_base > 0 else 0.0

        # UI 高亮 (保持物理尺寸)
        self._high.setData(
            x=self._p_xy[idxs, 0],
            y=self._p_xy[idxs, 1],
            size=self._p_rad[idxs] * 2
        )
        msg = f'选中: {num_p} | 基准粘结: {n_base} | 断裂: {broke} | 局部损伤: {rate:.4%}'
        self._info.setText(msg)
        self._info.setStyleSheet('font-family: Consolas; font-size: 13px; font-weight: bold; color: #E67E22;')
        
        self._selection_cache = {
            'timestep': self._timestep, 'rect': rect, 'n_parts': num_p,
            'ids': sel_ids, 'n_base': n_base, 'n_broken': broke, 'damage': rate
        }
        self._btn.setEnabled(True)

    def _on_export(self) -> None:
        if self._selection_cache is None: return
        c = self._selection_cache
        fp = os.path.join(self._data_dir, f'dmg_analysis_step_{self._timestep}.csv')
        
        import csv
        with open(fp, 'w', newline='', encoding='utf-8-sig') as f:
            writer = csv.writer(f)
            writer.writerow(['ZDEM Region Analysis Report'])
            writer.writerow(['Step', c['timestep']])
            writer.writerow(['X_Range', f"{c['rect'][0]:.2f} - {c['rect'][2]:.2f}"])
            writer.writerow(['Y_Range', f"{c['rect'][1]:.2f} - {c['rect'][3]:.2f}"])
            writer.writerow(['Particles', c['n_parts']])
            writer.writerow(['BaseBonds', c['n_base']])
            writer.writerow(['BrokenBonds', c['n_broken']])
            writer.writerow(['DamageRate', f"{c['damage']:.6f}"])
            writer.writerow([])
            writer.writerow(['Particle IDs List'])
            for pid in c['ids']:
                writer.writerow([pid])
        
        QtWidgets.QMessageBox.information(self, '导出成功', f'分析报告已保存：\n{os.path.basename(fp)}')
