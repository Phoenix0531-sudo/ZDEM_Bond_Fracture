"""
框选分析交互窗口 (论文级渲染修复版)。

核心修复：
1. 主图层使用当前时间步变形后的坐标 (current.particle_xy) 进行绘图！
2. 强制开启物理窗口模式 (pxMode=False)，且基于颗粒直径 (radius*2) 建模显示物理厚度。
3. 全局白底黑字主题，锁定负数轴，对焦 [0, 9000] x [0, 15000] 岩石舱。
"""

from __future__ import annotations

import os
from typing import TYPE_CHECKING, Any, Dict, Optional, Tuple

import numpy as np
import pyqtgraph as pg
from pyqtgraph.Qt import QtCore, QtWidgets

# ── 全局白底论文主题配置 ───────────────────────────────
pg.setConfigOption('background', 'w')  # 白底
pg.setConfigOption('foreground', 'k')  # 黑字

if TYPE_CHECKING:
    from core.parser import BaselineData, ParsedTimestep


class CustomViewBox(pg.ViewBox):
    """支持鼠标拖拽选区的实时物理视图容器。"""
    
    sig_selection: QtCore.Signal = QtCore.Signal(object)

    def __init__(self, parent: Optional[QtWidgets.QGraphicsItem] = None, **kwargs: Any):
        super().__init__(parent=parent, **kwargs)
        # 初始化选区图形矩形
        self._rect = QtWidgets.QGraphicsRectItem(0, 0, 0, 0)
        # 选区外观：亮橙色虚线
        pen = pg.mkPen(color='#E67E22', width=2, style=QtCore.Qt.PenStyle.DashLine)
        self._rect.setPen(pen)
        self._rect.setBrush(pg.mkBrush(color=(230, 126, 34, 30))) # 极浅的淡橙色背景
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
    """区域统计交互主窗口。"""

    def __init__(self, baseline: BaselineData, current: ParsedTimestep, 
                 timestep: int, data_dir: str):
        super().__init__()
        self.setWindowTitle(f'框选分析工具 — [时间步 {timestep} 实时位移变形显示]')
        self.resize(1100, 950)

        # ── 数据核心映射 ── 
        # 本模式核心在于查看特定步的变形
        self._p_ids: np.ndarray = current.particle_ids      # 仅包含主体粒子的 ID
        self._p_xy:  np.ndarray = current.particle_xy       # 关键：加载真实的受压变形位移坐标
        self._p_rad: np.ndarray = current.particle_radii    # 实时的物性半径
        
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
        # 开启辅助网格，符合工程制图
        self._pw.showGrid(x=True, y=True, alpha=0.3)
        
        # 锁死物理视野 [0, 9000] x [0, 15000]
        self._pw.setLimits(xMin=0, xMax=9000, yMin=0, yMax=15000)
        self._pw.setRange(xRange=[0, 9000], yRange=[0, 15000], padding=0.05)
        lay.addWidget(self._pw)

        # 1. 主层：绘制当前时间步变形后的真实物理颗粒
        # pxMode=False 将 size 锁死在物理坐标尺度 (直径) 上
        self._scatter: pg.ScatterPlotItem = pg.ScatterPlotItem(
            x=self._p_xy[:, 0],
            y=self._p_xy[:, 1],
            size=self._p_rad * 2,    # 真实直径
            pxMode=False,            # 关键：开启物理比例模式
            brush=pg.mkBrush(200, 200, 200, 255), # 论文级浅灰色填充
            pen=pg.mkPen(color='k', width=0.5),    # 极细黑边框
            hoverable=False
        )
        self._pw.addItem(self._scatter)

        # 2. 高亮选区颗粒图层 (保持物理尺寸)
        self._high: pg.ScatterPlotItem = pg.ScatterPlotItem(
            pxMode=False,
            brush='#27AE60',         # 选中为嫩绿色
            pen=pg.mkPen(color='k', width=0.5)
        )
        self._pw.addItem(self._high)

        # 下方控制统计栏
        panel = QtWidgets.QFrame()
        panel.setStyleSheet('background: #FAFAFA; border-top: 1px solid #E0E0E0;')
        panel_lay = QtWidgets.QHBoxLayout(panel)
        self._info: QtWidgets.QLabel = QtWidgets.QLabel('视野：0-9000, 0-15000 | 等待框选...')
        self._info.setStyleSheet('font-family: Consolas; font-size: 13px; color: #333;')
        panel_lay.addWidget(self._info)
        panel_lay.addStretch()

        self._btn: QtWidgets.QPushButton = QtWidgets.QPushButton('导出分析报告')
        self._btn.setEnabled(False)
        self._btn.setStyleSheet(
            'QPushButton { background: #2980B9; color: white; border-radius: 4px; padding: 6px 15px; border: none; font-weight: bold; } '
            'QPushButton:hover { background: #3498DB; }'
            'QPushButton:disabled { background: #E0E0E0; color: #9E9E9E; }'
        )
        self._btn.clicked.connect(self._on_export)
        panel_lay.addWidget(self._btn)
        lay.addWidget(panel)

        self._vb.sig_selection.connect(self._on_selection)

    def _on_selection(self, rect: Tuple[float, float, float, float]) -> None:
        """从空间范围 -> 颗粒索引 -> 粘结状态查询的核心闭环。"""
        from core.calculator import filter_particles_in_rect, count_internal_bonds

        mask = filter_particles_in_rect(self._p_xy, rect)
        indices = np.where(mask)[0]
        num_p = len(indices)

        if num_p == 0:
            self._info.setText('选区内无主体物理颗粒。')
            self._high.setData(pos=np.empty((0, 2)))
            self._btn.setEnabled(False)
            return

        # 后台 ID 集合交叉查询
        curr_ids = self._p_ids[indices]
        id_set = set(curr_ids.tolist())

        n_base = count_internal_bonds(self._b_ids, id_set)
        n_curr = count_internal_bonds(self._c_ids, id_set)
        n_broke = n_base - n_curr
        rate = n_broke / n_base if n_base > 0 else 0.0

        # UI 反馈
        self._high.setData(
            x=self._p_xy[indices, 0],
            y=self._p_xy[indices, 1],
            size=self._p_rad[indices] * 2
        )
        msg = f'选中: {num_p} 个 | 基准粘结: {n_base} | 破坏: {n_broke} | 损伤率: {rate:.4%}'
        self._info.setText(msg)
        self._info.setStyleSheet('font-family: Consolas; font-size: 13px; font-weight: bold; color: #E67E22;')
        
        self._selection_cache = {
            'timestep': self._timestep, 'rect': rect, 'n_parts': num_p,
            'ids': curr_ids, 'n_base': n_base, 'n_broken': n_broke, 'damage': rate
        }
        self._btn.setEnabled(True)

    def _on_export(self) -> None:
        """导出详细数据 CSV。"""
        if self._selection_cache is None: return
        c = self._selection_cache
        fn = f"dmg_selection_step_{self._timestep}.csv"
        fp = os.path.join(self._data_dir, fn)
        
        import csv
        try:
            with open(fp, 'w', newline='', encoding='utf-8-sig') as f:
                writer = csv.writer(f)
                writer.writerow(['ZDEM Damage Report - Region Selection'])
                writer.writerow(['Step', c['timestep']])
                writer.writerow(['X_Range', f"{c['rect'][0]:.2f} - {c['rect'][2]:.2f}"])
                writer.writerow(['Y_Range', f"{c['rect'][1]:.2f} - {c['rect'][3]:.2f}"])
                writer.writerow(['Active Particles', c['n_parts']])
                writer.writerow(['Initial Internal Bonds', c['n_base']])
                writer.writerow(['Current Broken Bonds', c['n_broken']])
                writer.writerow(['Local Damage Rate', f"{c['damage']:.6f}"])
                writer.writerow([])
                writer.writerow(['Selected Particle ID List'])
                for pid in c['ids']:
                    writer.writerow([pid])
            QtWidgets.QMessageBox.information(self, '导出成功', f"详细报告已生成：\n{fn}")
        except Exception as e:
            QtWidgets.QMessageBox.warning(self, '解析错误', f"写入失败：\n{str(e)}")
