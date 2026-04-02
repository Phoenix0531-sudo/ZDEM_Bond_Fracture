"""
框选分析交互窗口 (API 修复与形态锁定版)。

1. 修复异常：修正 pg.setOption 错误，统一使用 pg.setConfigOption。
2. 修复逻辑：ROI 属性通过 resizable/translatable 字段直接控制。
3. 形态固定：锁定 650x1000 专业竖长形态。
"""

from __future__ import annotations

import os
from typing import TYPE_CHECKING, Any, Optional

import numpy as np
import pyqtgraph as pg
from pyqtgraph.Qt import QtCore, QtWidgets

from core.config import AppConfig

# ── 全局白底配置 (必须在 UI 实例化前) ─────────────────────
pg.setConfigOption('background', 'w')
pg.setConfigOption('foreground', 'k')
pg.setConfigOption('antialias', AppConfig.SCATTER_PEN_WIDTH > 0) # 修正：基于配置开启

if TYPE_CHECKING:
    from core.parser import BaselineData, ParsedTimestep


class CustomViewBox(pg.ViewBox):
    """支持手动“拉出”ROI 选区的交互视图容器。"""
    
    sig_roi_create: QtCore.Signal = QtCore.Signal(object, object)
    sig_roi_dragging: QtCore.Signal = QtCore.Signal(object, object)

    def __init__(self, parent: Optional[QtWidgets.QGraphicsItem] = None, **kwargs: Any):
        super().__init__(parent=parent, **kwargs)
        self._is_pined = False

    def set_pined(self, pined: bool) -> None:
        self._is_pined = pined

    def mouseDragEvent(self, ev: Any, axis: Optional[Any] = None) -> None:
        if self._is_pined or ev.button() != QtCore.Qt.MouseButton.LeftButton:
            super().mouseDragEvent(ev, axis)
            return

        ev.accept()
        pos: QtCore.QPointF = self.mapSceneToView(ev.pos())
        start: QtCore.QPointF = self.mapSceneToView(ev.buttonDownPos())

        x0, y0 = start.x(), start.y()
        x1, y1 = pos.x(), pos.y()
        
        xmin, ymin = min(x0, x1), min(y0, y1)
        w, h = abs(x1 - x0), abs(y1 - y0)

        if ev.isStart():
            self.sig_roi_create.emit((xmin, ymin), (w, h))
        elif ev.isFinish():
            pass
        else:
            self.sig_roi_dragging.emit((xmin, ymin), (w, h))


class SelectionWindow(QtWidgets.QMainWindow):
    """区域分析竖向锁定窗口。"""

    # 属性类型显式注解 (解决 IDE 类型未知警告)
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
        self.setWindowTitle(f'ZDEM 区域损伤分析器 [{timestep}]')
        
        # 尺寸严格锁定 (使用配置)
        self.setFixedSize(AppConfig.WINDOW_WIDTH, AppConfig.WINDOW_HEIGHT)

        self._p_ids = current.particle_ids
        self._p_xy  = current.particle_xy
        self._p_rad = current.particle_radii
        self._b_ids = baseline.bond_pairs
        self._c_ids = current.bond_pairs
        
        self._data_dir = data_dir
        self._timestep = timestep
        self._selection_cache = None

        self._default_brush = pg.mkBrush(200, 200, 200, 255)
        self._highlight_brush = pg.mkBrush(*AppConfig.HIGHLIGHT_COLOR)

        self._init_ui()

    def _init_ui(self) -> None:
        central = QtWidgets.QWidget()
        self.setCentralWidget(central)
        lay = QtWidgets.QVBoxLayout(central)
        lay.setContentsMargins(5, 5, 5, 5)

        # 视图容器
        self._vb = CustomViewBox()
        self._pw = pg.PlotWidget(viewBox=self._vb)
        self._pw.setAspectLocked(True)
        self._pw.showGrid(x=False, y=False) # 发文级纯白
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
                      pen=pg.mkPen('k', width=1.8))

        # 颗粒渲染层
        self._scatter = pg.ScatterPlotItem(
            x=self._p_xy[:, 0], y=self._p_xy[:, 1], size=self._p_rad * 2,
            pxMode=False, brush=self._default_brush, 
            pen=pg.mkPen('k', width=AppConfig.SCATTER_PEN_WIDTH)
        )
        self._pw.addItem(self._scatter)

        # 控制面板
        panel = QtWidgets.QFrame()
        panel.setFixedHeight(120)
        panel.setStyleSheet('background: #FFFFFF; border-top: 1px solid #DDDDDD;')
        p_lay = QtWidgets.QVBoxLayout(panel)
        
        row1 = QtWidgets.QHBoxLayout()
        self._pin_box = QtWidgets.QCheckBox('📍 锁定分析选区')
        self._pin_box.setStyleSheet('font-weight: bold; color: #2C3E50; font-size: 14px;')
        self._pin_box.stateChanged.connect(self._on_pin_state_changed)
        row1.addWidget(self._pin_box)
        row1.addStretch()
        p_lay.addLayout(row1)

        self._info = QtWidgets.QLabel('模式：形态分析 | 交互：左键划框。')
        self._info.setWordWrap(True)
        self._info.setStyleSheet('font-family: Arial; font-size: 12px; color: #7F8C8D;')
        p_lay.addWidget(self._info)

        self._btn = QtWidgets.QPushButton('导出 CSV 报告')
        self._btn.setEnabled(False)
        self._btn.setFixedHeight(35)
        self._btn.setStyleSheet(
            'QPushButton { background: #2980B9; color: white; border-radius: 4px; font-weight: bold; border: none; } '
            'QPushButton:hover { background: #3498DB; }'
            'QPushButton:disabled { background: #ECF0F1; color: #95A5A6; }'
        )
        self._btn.clicked.connect(self._on_export)
        p_lay.addWidget(self._btn)
        
        lay.addWidget(panel)

        # 信号桥接
        self._vb.sig_roi_create.connect(self._create_or_reset_roi)
        self._vb.sig_roi_dragging.connect(self._update_roi_shape)

        self._pw.autoRange()

    def _create_or_reset_roi(self, pos: list[float], size: list[float]) -> None:
        if self._roi:
            self._pw.removeItem(self._roi)
        self._roi = pg.RectROI(pos, size, pen=pg.mkPen(AppConfig.ACTIVE_PEN_COLOR, width=AppConfig.ROI_PEN_WIDTH))
        self._roi.addScaleHandle([1, 1], [0, 0])
        self._roi.addScaleHandle([0, 0], [1, 1])
        self._roi.sigRegionChangeFinished.connect(self._on_roi_update)
        self._pw.addItem(self._roi)
        self._btn.setEnabled(False)

    def _update_roi_shape(self, pos: list[float], size: list[float]) -> None:
        if self._roi:
            self._roi.setPos(pos)
            self._roi.setSize(size)

    def _on_pin_state_changed(self) -> None:
        """核心修复：通过直接设置 resizable/translatable 属性字段锁定。"""
        locked = self._pin_box.isChecked()
        self._vb.set_pined(locked)
        if self._roi:
            # ROI 类没有 setResizable 方法，直接赋值属性
            self._roi.resizable = not locked
            self._roi.translatable = not locked
            # 颜色反馈使用配置
            c = AppConfig.LOCKED_PEN_COLOR if locked else AppConfig.ACTIVE_PEN_COLOR
            self._roi.setPen(pg.mkPen(c, width=AppConfig.ROI_PEN_WIDTH + 1 if locked else AppConfig.ROI_PEN_WIDTH))

    def _on_roi_update(self) -> None:
        if not self._roi: return
        from core.calculator import filter_particles_in_rect, count_internal_bonds

        p_pos = self._roi.pos()
        p_sz = self._roi.size()
        x_min, x_max = min(p_pos[0], p_pos[0] + p_sz[0]), max(p_pos[0], p_pos[0] + p_sz[0])
        y_min, y_max = min(p_pos[1], p_pos[1] + p_sz[1]), max(p_pos[1], p_pos[1] + p_sz[1])
        rect = (x_min, y_min, x_max, y_max)

        mask = filter_particles_in_rect(self._p_xy, rect)
        indices = np.where(mask)[0]
        n_p = len(indices)

        brushes = np.array([self._default_brush] * len(self._p_xy), dtype=object)
        if n_p > 0:
            brushes[indices] = self._highlight_brush
        self._scatter.setBrush(brushes)

        if n_p == 0:
            self._info.setText('区域内无物理颗粒。')
            self._btn.setEnabled(False)
            return

        ids_set = set(self._p_ids[indices].tolist())
        n_base = count_internal_bonds(self._b_ids, ids_set)
        n_curr = count_internal_bonds(self._c_ids, ids_set)
        broke = n_base - n_curr
        rate = broke / n_base if n_base > 0 else 0.0

        self._info.setText(f'选中: {n_p} | 基准: {n_base} | 破坏: {broke} | 损伤: {rate:.4%}')
        self._info.setStyleSheet('font-family: Arial; font-size: 13px; font-weight: bold; color: #E67E22;')
        
        self._selection_cache = {
            'timestep': self._timestep, 'rect': rect, 'ids': self._p_ids[indices],
            'n_parts': n_p, 'n_base': n_base, 'n_broken': broke, 'damage': rate
        }
        self._btn.setEnabled(True)

    def _on_export(self) -> None:
        if self._selection_cache is None: return
        c = self._selection_cache
        fp = os.path.join(self._data_dir, f"roi_report_{self._timestep}.csv")
        
        import csv
        with open(fp, 'w', newline='', encoding='utf-8-sig') as f:
            writer = csv.writer(f)
            writer.writerow(['ZDEM Analysis Report'])
            writer.writerow(['Step', c['timestep']])
            writer.writerow(['Dmg_Rate', f"{c['damage']:.6%}"])
            writer.writerow(['Particle IDs'])
            for pid in c['ids']:
                writer.writerow([pid])
        
        QtWidgets.QMessageBox.information(self, '成功', f"报告已生成。")
