"""
框选分析交互窗口 (终极打磨版)。

核心更新：
1. 实验舱参考线：在画布上绘制 9000x15000 黑色物理边界框。
2. 自由创建 ROI：支持鼠标左键在背景处随意拖拽以实时生成新的 RectROI。
3. 📍 选区锁定：新增功能复选框，勾选后禁止移动与缩放 ROI。
4. 论文级反馈：自动 Range 全貌、自适应白底留白。
"""

from __future__ import annotations

import os
from typing import TYPE_CHECKING, Any, Optional

import numpy as np
import pyqtgraph as pg
from pyqtgraph.Qt import QtCore, QtWidgets

# ── 全局白底配置 ───────────────────────────────────────
pg.setConfigOption('background', 'w')
pg.setConfigOption('foreground', 'k')
pg.setConfigOption('antialias', True)

if TYPE_CHECKING:
    from core.parser import BaselineData, ParsedTimestep


class CustomViewBox(pg.ViewBox):
    """支持手动“拉出”ROI 选区的交互视图容器。"""
    
    # 定义开始创建 ROI 的信号 (pos, size)
    sig_roi_create: QtCore.Signal = QtCore.Signal(object, object)
    # 定义正在拉动 ROI 的信号 (pos, size)
    sig_roi_dragging: QtCore.Signal = QtCore.Signal(object, object)

    def __init__(self, parent: Optional[QtWidgets.QGraphicsItem] = None, **kwargs: Any):
        super().__init__(parent=parent, **kwargs)
        self._is_pined = False

    def set_pined(self, pined: bool) -> None:
        self._is_pined = pined

    def mouseDragEvent(self, ev: Any, axis: Optional[Any] = None) -> None:
        # 如果已锁定选区或不是左键，则执行默认平移操作
        if self._is_pined or ev.button() != QtCore.Qt.MouseButton.LeftButton:
            super().mouseDragEvent(ev, axis)
            return

        ev.accept()
        # 坐标转换：屏幕座标 -> 内部图层座标
        pos: QtCore.QPointF = self.mapSceneToView(ev.pos())
        start: QtCore.QPointF = self.mapSceneToView(ev.buttonDownPos())

        # 计算生成的矩形几何信息
        x0, y0 = start.x(), start.y()
        x1, y1 = pos.x(), pos.y()
        
        # 确保宽高为正 (处理反向拖拽)
        xmin, ymin = min(x0, x1), min(y0, y1)
        w, h = abs(x1 - x0), abs(y1 - y0)

        if ev.isStart():
            self.sig_roi_create.emit((xmin, ymin), (w, h))
        elif ev.isFinish():
            pass # 拖拽完成
        else:
            self.sig_roi_dragging.emit((xmin, ymin), (w, h))


class SelectionWindow(QtWidgets.QMainWindow):
    """区域统计终极交互窗口。"""

    # 属性显示注解
    _p_ids: np.ndarray
    _p_xy:  np.ndarray
    _p_rad: np.ndarray
    _b_ids: np.ndarray
    _c_ids: np.ndarray
    _data_dir: str
    _timestep: int
    _selection_cache: Optional[dict[str, Any]]
    _default_brush: Any
    _highlight_brush: Any
    
    _vb: CustomViewBox
    _pw: pg.PlotWidget
    _scatter: pg.ScatterPlotItem
    _roi: Optional[pg.RectROI] = None
    _info: QtWidgets.QLabel
    _btn: QtWidgets.QPushButton
    _pin_box: QtWidgets.QCheckBox

    def __init__(self, baseline: BaselineData, current: ParsedTimestep, 
                 timestep: int, data_dir: str):
        super().__init__()
        self.setWindowTitle(f'分析终端 — [时间步 {timestep} 实时受压位移]')
        self.resize(1100, 950)

        # 1. 数据对齐
        self._p_ids = current.particle_ids
        self._p_xy  = current.particle_xy
        self._p_rad = current.particle_radii
        self._b_ids = baseline.bond_pairs
        self._c_ids = current.bond_pairs
        
        self._data_dir = data_dir
        self._timestep = timestep
        self._selection_cache = None

        # 2. 画刷配置
        self._default_brush = pg.mkBrush(200, 200, 200, 255)
        self._highlight_brush = pg.mkBrush(39, 174, 96, 255)

        self._init_ui()

    def _init_ui(self) -> None:
        central = QtWidgets.QWidget()
        self.setCentralWidget(central)
        lay = QtWidgets.QVBoxLayout(central)
        lay.setContentsMargins(10, 10, 10, 10)

        # ── 3. 核心绘图区：支持手动拉框 ────────────────────
        self._vb = CustomViewBox()
        self._pw = pg.PlotWidget(viewBox=self._vb)
        self._pw.setAspectLocked(True)
        self._pw.showGrid(x=True, y=True, alpha=0.15)
        self._pw.setMouseEnabled(x=True, y=True)
        lay.addWidget(self._pw)

        # 绘制实验舱物理边界参考线 (0,0) -> (9000, 15000)
        # 用 pg.PlotDataItem 画空心框线
        boundary_x = [0, 9000, 9000, 0, 0]
        boundary_y = [0, 0, 15000, 15000, 0]
        self._pw.plot(boundary_x, boundary_y, pen=pg.mkPen('k', width=1.5))

        # 4. 主颗粒图层
        self._scatter = pg.ScatterPlotItem(
            x=self._p_xy[:, 0], y=self._p_xy[:, 1], size=self._p_rad * 2,
            pxMode=False, brush=self._default_brush, pen=pg.mkPen('k', width=0.5)
        )
        self._pw.addItem(self._scatter)

        # 5. 交互控制面板 (带锁定功能)
        panel = QtWidgets.QFrame()
        panel.setStyleSheet('background: #FAFAFA; border-top: 1px solid #E0E0E0;')
        panel_lay = QtWidgets.QHBoxLayout(panel)
        
        self._pin_box = QtWidgets.QCheckBox('📍 锁定选区')
        self._pin_box.setStyleSheet('font-weight: bold; color: #333;')
        self._pin_box.stateChanged.connect(self._on_pin_state_changed)
        panel_lay.addWidget(self._pin_box)
        
        self._info = QtWidgets.QLabel('模式：自由选区 | 操作：左键拖拽创建选区，右键平移。')
        self._info.setStyleSheet('font-family: Arial; font-size: 13px; color: #666; margin-left: 10px;')
        panel_lay.addWidget(self._info)
        panel_lay.addStretch()

        self._btn = QtWidgets.QPushButton('生成局部报告')
        self._btn.setEnabled(False)
        self._btn.setStyleSheet(
            'QPushButton { background: #2980B9; color: white; padding: 6px 16px; border-radius: 4px; border: none; font-weight: bold; } '
            'QPushButton:hover { background: #3498DB; }'
            'QPushButton:disabled { background: #DCDCDC; }'
        )
        self._btn.clicked.connect(self._on_export)
        panel_lay.addWidget(self._btn)
        lay.addWidget(panel)

        # ── 6. 交互信号桥接 ──────────────────────────
        self._vb.sig_roi_create.connect(self._create_or_reset_roi)
        self._vb.sig_roi_dragging.connect(self._update_roi_shape)

        # 初始自动对焦 (让 9000x15000 完整入镜)
        self._pw.autoRange()

    def _create_or_reset_roi(self, pos: list[float], size: list[float]) -> None:
        """用户开始拖动时，重置或新建 ROI。"""
        if self._roi:
            self._pw.removeItem(self._roi)
            self._roi = None
        
        self._roi = pg.RectROI(pos, size, pen=pg.mkPen('#E67E22', width=3))
        self._roi.addScaleHandle([1, 1], [0, 0])
        self._roi.addScaleHandle([0, 0], [1, 1])
        self._roi.sigRegionChangeFinished.connect(self._on_roi_update)
        self._pw.addItem(self._roi)
        self._btn.setEnabled(False)

    def _update_roi_shape(self, pos: list[float], size: list[float]) -> None:
        """实时同步用户拖出的形状。"""
        if self._roi:
            self._roi.setPos(pos)
            self._roi.setSize(size)

    def _on_pin_state_changed(self) -> None:
        """📍 选区锁定逻辑。"""
        locked = self._pin_box.isChecked()
        self._vb.set_pined(locked)
        
        if self._roi:
            # 锁定后不可移动、不可缩放
            self._roi.setResizable(not locked)
            self._roi.setTranslatable(not locked)
            
            # 美化反馈：锁定后边框加深，取消后恢复亮橙
            if locked:
                self._roi.setPen(pg.mkPen('#7F8C8D', width=4)) # 固态灰色
            else:
                self._roi.setPen(pg.mkPen('#E67E22', width=3))

    def _on_roi_update(self) -> None:
        """终极高亮染色逻辑：响应 ROI 位形变化。"""
        if not self._roi: return
        from core.calculator import filter_particles_in_rect, count_internal_bonds

        p_pos = self._roi.pos()
        p_sz = self._roi.size()
        # 兼容处理可能有负宽度的异常情况
        x_min, x_max = min(p_pos[0], p_pos[0] + p_sz[0]), max(p_pos[0], p_pos[0] + p_sz[0])
        y_min, y_max = min(p_pos[1], p_pos[1] + p_sz[1]), max(p_pos[1], p_pos[1] + p_sz[1])
        rect = (x_min, y_min, x_max, y_max)

        mask = filter_particles_in_rect(self._p_xy, rect)
        indices = np.where(mask)[0]
        n_p = len(indices)

        # 染色引擎
        brushes = np.array([self._default_brush] * len(self._p_xy), dtype=object)
        if n_p > 0:
            brushes[indices] = self._highlight_brush
        self._scatter.setBrush(brushes)

        if n_p == 0:
            self._info.setText('区域内无物理颗粒。')
            self._btn.setEnabled(False)
            return

        # 损伤比计算
        ids_set = set(self._p_ids[indices].tolist())
        n_base = count_internal_bonds(self._b_ids, ids_set)
        n_curr = count_internal_bonds(self._c_ids, ids_set)
        broke = n_base - n_curr
        rate = broke / n_base if n_base > 0 else 0.0

        self._info.setText(f'选区颗粒: {n_p} | 区域基准粘结: {n_base} | 破坏: {broke} | 损伤率: {rate:.4%}')
        self._info.setStyleSheet('font-family: Arial; font-weight: bold; color: #E67E22;')
        
        self._selection_cache = {
            'timestep': self._timestep, 'rect': rect, 'ids': self._p_ids[indices],
            'n_parts': n_p, 'n_base': n_base, 'n_broken': broke, 'damage': rate
        }
        self._btn.setEnabled(True)

    def _on_export(self) -> None:
        if self._selection_cache is None: return
        c = self._selection_cache
        fp = os.path.join(self._data_dir, f"dmg_selection_{self._timestep}.csv")
        
        import csv
        with open(fp, 'w', newline='', encoding='utf-8-sig') as f:
            writer = csv.writer(f)
            writer.writerow(['ZDEM Region Analysis Report'])
            writer.writerow(['Step', c['timestep']])
            writer.writerow(['Damage_Rate', f"{c['damage']:.6%}"])
            writer.writerow([])
            writer.writerow(['Member IDs'])
            for pid in c['ids']:
                writer.writerow([pid])
        
        QtWidgets.QMessageBox.information(self, '成功', f"报告已就绪：\n{os.path.basename(fp)}")
