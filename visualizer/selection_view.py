"""
框选分析交互窗口 (重构视野版)。

修正逻辑：
1. 主图层绘制灰色颗粒背景 (ScatterPlotItem)，杜绝只画线不画点的问题。
2. 强制调用 PlotWidget.getViewBox().setRange()，硬编码视野适配 9:15 的岩石舱室。
3. 空间划框结束后，后台交叉查询颗粒 ID 集合计算损伤。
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
    """支持鼠标左键拖拽选框的自定义视图容器。"""
    
    sig_selection: QtCore.Signal = QtCore.Signal(object)

    def __init__(self, parent: QtWidgets.QGraphicsItem | None = None, **kwargs: Any):
        super().__init__(parent=parent, **kwargs)
        # 初始化选区矩形框
        self._rect = QtWidgets.QGraphicsRectItem(0, 0, 0, 0)
        pen = pg.mkPen(color='#F1C40F', width=2, style=QtCore.Qt.PenStyle.DashLine) # 亮黄色虚线
        self._rect.setPen(pen)
        self._rect.setBrush(pg.mkBrush(color=(241, 196, 15, 30))) # 淡绿色半透明
        self._rect.setZValue(1e9)
        self._rect.hide()
        self.addItem(self._rect)
        self._start: QtCore.QPointF | None = None

    def mouseDragEvent(self, ev: Any, axis: Any = None) -> None:
        """覆写拖拽事件实现划框操作。"""
        if ev.button() == QtCore.Qt.MouseButton.LeftButton:
            ev.accept()
            pos: QtCore.QPointF = self.mapSceneToView(ev.pos())
            if ev.isStart():
                self._start = pos
                self._rect.setRect(pos.x(), pos.y(), 0, 0)
                self._rect.show()
            elif ev.isFinish():
                if self._start:
                    p1, p2 = self._start, pos
                    x_min, x_max = min(p1.x(), p2.x()), max(p1.x(), p2.x())
                    y_min, y_max = min(p1.y(), p2.y()), max(p1.y(), p2.y())
                    self.sig_selection.emit((x_min, y_min, x_max, y_max))
                self._start = None
                self._rect.hide()
            else:
                if self._start:
                    p1, p2 = self._start, pos
                    x, y = min(p1.x(), p2.x()), min(p1.y(), p2.y())
                    w, h = abs(p1.x() - p2.x()), abs(p1.y() - p2.y())
                    self._rect.setRect(x, y, w, h)
        else:
            super().mouseDragEvent(ev, axis)


class SelectionWindow(QtWidgets.QMainWindow):
    """区域细节框选分析窗口。"""

    def __init__(self, baseline: BaselineData, current: ParsedTimestep, 
                 timestep: int, data_dir: str):
        super().__init__()
        self.setWindowTitle(f'框选损伤分析 - [时间步 {timestep}]')
        self.resize(1000, 900)

        # 数据持久化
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

        # 核心图形控件
        self._vb = CustomViewBox()
        self._pw = pg.PlotWidget(viewBox=self._vb)
        self._pw.setAspectLocked(True)
        self._pw.setBackground('#0D1117') # 深空黑底座
        lay.addWidget(self._pw)

        # ── 重点：绘制颗粒本体 (灰色背景散点) ─────────────
        # 这是为了展现试样物理轮廓，不再是之前的盲视划框
        self._scatter = pg.ScatterPlotItem(
            pos=self._p_xy,
            size=3,              # 调整颗粒表现
            brush='#30363D',     # 颗粒背景颜色 (灰色)
            pen=None,
            hoverable=False
        )
        self._pw.addItem(self._scatter)

        # 高亮图层
        self._high = pg.ScatterPlotItem(
            size=5, 
            brush='#238636',     # 被选中的颗粒变为绿色
            pen=pg.mkPen(color='#3FB950', width=1)
        )
        self._pw.addItem(self._high)

        # 操作提示与按钮
        ctrl_bar = QtWidgets.QHBoxLayout()
        self._info = QtWidgets.QLabel('模式：框选分析 | 操作：点击左键拖拽框选物理颗粒')
        self._info.setStyleSheet('font-family: Arial; font-size: 13px; color: #C9D1D9;')
        ctrl_bar.addWidget(self._info)
        
        ctrl_bar.addStretch()

        self._btn = QtWidgets.QPushButton('导出分析报告 (CSV)')
        self._btn.setEnabled(False)
        self._btn.setStyleSheet(
            'QPushButton { background: #238636; color: white; padding: 6px 15px; border-radius: 4px; font-weight: bold; font-size: 13px; } '
            'QPushButton:disabled { background: #21262D; color: #484F58; }'
        )
        self._btn.clicked.connect(self._on_export)
        ctrl_bar.addWidget(self._btn)
        lay.addLayout(ctrl_bar)

        # 连接交互信号
        self._vb.sig_selection.connect(self._on_selection)
        
        # ── 终极修复：硬编码物理视野 ───────────────────────
        # 强行对齐 ZDEM 加载舱尺寸 (适配真实实验尺度)
        # 即使之前的坐标点飞到天文单位范围，当前视界依然会死锁在 [0, 9000] x [0, 15000]
        self._pw.getViewBox().setRange(
            xRange=(0, 9000), 
            yRange=(0, 15000), 
            padding=0
        )

    def _on_selection(self, rect: tuple[float, float, float, float]) -> None:
        """核心选区统计逻辑。"""
        from core.calculator import filter_particles_in_rect, count_internal_bonds

        # 1. 空间检测落入区域的颗粒索引
        mask = filter_particles_in_rect(self._p_xy, rect)
        indices = np.where(mask)[0]
        n_parts = len(indices)

        if n_parts == 0:
            self._info.setText('选区内无有效物理颗粒。')
            self._high.setData(pos=np.empty((0, 2)))
            self._btn.setEnabled(False)
            return

        # 2. 映射 ID 集合并查询粘结状态
        selected_ids_array = self._p_ids[indices]
        selected_ids_set = set(selected_ids_array.tolist())

        n_base = count_internal_bonds(self._b_ids, selected_ids_set)
        n_curr = count_internal_bonds(self._c_ids, selected_ids_set)
        n_broke = n_base - n_curr
        dmg = n_broke / n_base if n_base > 0 else 0.0

        # 3. 更新图形高亮状态
        self._high.setData(pos=self._p_xy[indices])
        
        # 4. 更新下方面板文字
        summary = (
            f"结果：[颗粒 {n_parts}] | "
            f"[区域粘结: {n_base}] | [破坏: {n_broke}] | "
            f"[损伤率: {dmg:.4%}]"
        )
        self._info.setText(summary)
        self._info.setStyleSheet('font-family: Arial; font-size: 13px; font-weight: bold; color: #58A6FF;')
        
        # 5. 缓存导出信息
        self._selection_cache = {
            'timestep': self._timestep,
            'rect': rect,
            'n_parts': n_parts,
            'ids': selected_ids_array,
            'n_base': n_base,
            'n_broken': n_broke,
            'damage': dmg
        }
        self._btn.setEnabled(True)

    def _on_export(self) -> None:
        """保存当前区域细节报告。"""
        if not self._selection_cache: return
        
        cache = self._selection_cache
        fn = f"selection_detail_step_{self._timestep}.csv"
        fp = os.path.join(self._data_dir, fn)
        
        import csv
        with open(fp, 'w', newline='', encoding='utf-8-sig') as f:
            writer = csv.writer(f)
            writer.writerow(['Analysis Detail Log'])
            writer.writerow(['Step', cache['timestep']])
            writer.writerow(['Range X', f"{cache['rect'][0]} ~ {cache['rect'][2]}"])
            writer.writerow(['Range Y', f"{cache['rect'][1]} ~ {cache['rect'][3]}"])
            writer.writerow(['Physical Particles', cache['n_parts']])
            writer.writerow(['Initial Bonds', cache['n_base']])
            writer.writerow(['Broken Bonds', cache['n_broken']])
            writer.writerow(['Local Damage Rate', f"{cache['damage']:.6f}"])
            writer.writerow([])
            writer.writerow(['Contained Particle IDs List'])
            for pid in cache['ids']:
                writer.writerow([pid])
        
        QtWidgets.QMessageBox.information(self, '导出成功', f"数据报告已生成在同目录下：\n{fn}")
