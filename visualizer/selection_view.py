"""
框选分析交互窗口 (双图层极速渲染优化版 - V15.0)。

核心特性：
1. 双图层分离 (Layer Splitting)：背景层载入全量静态数据，前景层仅渲染选中切片。
2. 零延迟渲染 (Zero-Lag)：弃用全量颜色刷新，采用 Numpy 高效切片并调用 setData 更新前景。
3. 高级交互：支持左键动态划框、Pin 锁定、CLI 指定参数加载等全套功能。
"""

from __future__ import annotations

import os
import logging
from typing import TYPE_CHECKING, Any, Optional

import numpy as np
import pyqtgraph as pg
from pyqtgraph.Qt import QtCore, QtWidgets

from core.config import AppConfig

# ── 全局白底配置 (必须在 UI 实例化前) ─────────────────────
pg.setConfigOption('background', 'w')
pg.setConfigOption('foreground', 'k')
pg.setConfigOption('antialias', AppConfig.SCATTER_PEN_WIDTH > 0)

if TYPE_CHECKING:
    from core.parser import BaselineData, ParsedTimestep


class CustomViewBox(pg.ViewBox):
    """支持手动“左键拉出”ROI 选区的交互视图容器。"""
    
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
    """基于双图层架构的区域分析竖向窗口。"""

    # 显式属性注解
    _p_ids: np.ndarray
    _p_xy:  np.ndarray
    _p_rad: np.ndarray
    _b_ids: np.ndarray
    _c_ids: np.ndarray
    _data_dir: str
    _timestep: int
    _selection_cache: Optional[dict[str, Any]]
    
    _vb: CustomViewBox
    _pw: pg.PlotWidget
    _scatter_bg: pg.ScatterPlotItem
    _scatter_fg: pg.ScatterPlotItem
    _roi: Optional[pg.RectROI] = None
    _info: QtWidgets.QLabel
    _btn: QtWidgets.QPushButton
    _pin_box: QtWidgets.QCheckBox

    def __init__(self, baseline: BaselineData, current: ParsedTimestep, 
                  timestep: int, data_dir: str):
        super().__init__()
        self.setWindowTitle(f'ZDEM 区域损伤分析器 [{timestep}]')
        
        # 尺寸严格锁定 (来自 AppConfig)
        self.setFixedSize(AppConfig.WINDOW_WIDTH, AppConfig.WINDOW_HEIGHT)

        self._p_ids = current.particle_ids
        self._p_xy  = current.particle_xy
        self._p_rad = current.particle_radii
        self._b_ids = baseline.bond_pairs
        self._c_ids = current.bond_pairs
        
        self._data_dir = data_dir
        self._timestep = timestep
        self._selection_cache = None

        self._init_ui()

    def _init_ui(self) -> None:
        central = QtWidgets.QWidget()
        self.setCentralWidget(central)
        lay = QtWidgets.QVBoxLayout(central)
        lay.setContentsMargins(5, 5, 5, 5)

        # 1. 构建交互视图容器
        self._vb = CustomViewBox()
        self._pw = pg.PlotWidget(viewBox=self._vb)
        self._pw.setAspectLocked(True)
        self._pw.showGrid(x=False, y=False)
        self._pw.setMouseEnabled(x=True, y=True)
        
        # 物理限制设置
        p = AppConfig.LIMIT_PADDING
        self._pw.setLimits(
            xMin=-p, xMax=AppConfig.CHAMBER_WIDTH + p, 
            yMin=-p, yMax=AppConfig.CHAMBER_HEIGHT + p
        )
        lay.addWidget(self._pw)

        # 2. 绘制静态物理边界参考图层
        w, h = AppConfig.CHAMBER_WIDTH, AppConfig.CHAMBER_HEIGHT
        self._pw.plot([0, w, w, 0, 0], [0, 0, h, h, 0], pen=pg.mkPen('k', width=1.8))

        # 3. ── 核心架构：双图层分离渲染 ────────────────────────
        # 背景层：全量显示，静态灰色，交互不刷新
        self._scatter_bg = pg.ScatterPlotItem(
            x=self._p_xy[:, 0], y=self._p_xy[:, 1], size=self._p_rad * 2,
            pxMode=False, brush=pg.mkBrush(220, 220, 220, 255), 
            pen=pg.mkPen('k', width=AppConfig.SCATTER_PEN_WIDTH)
        )
        # 前景层：仅显示选中的高亮粒子，动态 setData
        self._scatter_fg = pg.ScatterPlotItem(
            pxMode=False, brush=pg.mkBrush(*AppConfig.HIGHLIGHT_COLOR), 
            pen=pg.mkPen('k', width=AppConfig.SCATTER_PEN_WIDTH)
        )
        self._pw.addItem(self._scatter_bg)
        self._pw.addItem(self._scatter_fg) # 前景层覆盖于背景层之上

        # 4. 控制面板 UI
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

        self._info = QtWidgets.QLabel('鼠标左键拖拽选择区域。')
        self._info.setWordWrap(True)
        self._info.setStyleSheet('font-family: Arial; font-size: 12px; color: #7F8C8D;')
        p_lay.addWidget(self._info)

        self._btn = QtWidgets.QPushButton('导出选区结果 (CSV)')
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
        """用户拉出新选区：初始化并绑定信号。"""
        if self._roi:
            self._pw.removeItem(self._roi)
        self._roi = pg.RectROI(pos, size, pen=pg.mkPen(AppConfig.ACTIVE_PEN_COLOR, width=AppConfig.ROI_PEN_WIDTH))
        self._roi.addScaleHandle([1, 1], [0, 0])
        self._roi.addScaleHandle([0, 0], [1, 1])
        self._roi.sigRegionChanged.connect(self._on_roi_update) # 拖拽时实时反馈
        self._roi.sigRegionChangeFinished.connect(self._on_roi_update) # 释放后刷新
        self._pw.addItem(self._roi)
        self._btn.setEnabled(False)

    def _update_roi_shape(self, pos: list[float], size: list[float]) -> None:
        """正在拖拽划框：同步更新 ROI 形态。"""
        if self._roi:
            self._roi.setPos(pos)
            self._roi.setSize(size)

    def _on_pin_state_changed(self) -> None:
        """处理图钉锁定逻辑。"""
        locked = self._pin_box.isChecked()
        self._vb.set_pined(locked)
        if self._roi:
            self._roi.resizable = not locked
            self._roi.translatable = not locked
            c = AppConfig.LOCKED_PEN_COLOR if locked else AppConfig.ACTIVE_PEN_COLOR
            self._roi.setPen(pg.mkPen(c, width=AppConfig.ROI_PEN_WIDTH + 1 if locked else AppConfig.ROI_PEN_WIDTH))

    def _on_roi_update(self) -> None:
        """核心重构逻辑：零延迟图层 setData 更新算法。"""
        if not self._roi: return
        from core.calculator import filter_particles_in_rect, count_internal_bonds

        p_pos = self._roi.pos()
        p_sz = self._roi.size()
        x_min, x_max = min(p_pos[0], p_pos[0] + p_sz[0]), max(p_pos[0], p_pos[0] + p_sz[0])
        y_min, y_max = min(p_pos[1], p_pos[1] + p_sz[1]), max(p_pos[1], p_pos[1] + p_sz[1])
        rect = (x_min, y_min, x_max, y_max)

        # 1. Numpy 空间过滤
        mask = filter_particles_in_rect(self._p_xy, rect)
        indices = np.where(mask)[0]
        n_p = len(indices)

        # 2. ── 极速渲染：仅更新高亮图层 ──────────────────────
        if n_p > 0:
            selected_x = self._p_xy[indices, 0]
            selected_y = self._p_xy[indices, 1]
            selected_size = self._p_rad[indices] * 2
            self._scatter_fg.setData(x=selected_x, y=selected_y, size=selected_size)
        else:
            self._scatter_fg.setData(x=[], y=[], size=[])

        if n_p == 0:
            self._info.setText('区域内无物理节点。')
            self._btn.setEnabled(False)
            return

        # 3. 损伤解算逻辑 (由于仅需处理子集 ID，性能极高)
        ids_set = set(self._p_ids[indices].tolist())
        n_base = count_internal_bonds(self._b_ids, ids_set)
        n_curr = count_internal_bonds(self._c_ids, ids_set)
        broke = n_base - n_curr
        rate = broke / n_base if n_base > 0 else 0.0

        self._info.setText(f'选中单元: {n_p} | 基准粘结: {n_base} | 破坏: {broke} | 局部损伤: {rate:.4%}')
        self._info.setStyleSheet('font-family: Arial; font-size: 13px; font-weight: bold; color: #E67E22;')
        
        self._selection_cache = {
            'timestep': self._timestep, 'rect': rect, 'ids': self._p_ids[indices],
            'n_parts': n_p, 'n_base': n_base, 'n_broken': broke, 'damage': rate
        }
        self._btn.setEnabled(True)

    def _on_export(self) -> None:
        """导出选区分析结果。"""
        if self._selection_cache is None: return
        c = self._selection_cache
        fp = os.path.join(self._data_dir, f"roi_report_step_{self._timestep}.csv")
        
        import csv
        try:
            with open(fp, 'w', newline='', encoding='utf-8-sig') as f:
                writer = csv.writer(f)
                writer.writerow(['# ZDEM ROI Analysis Result'])
                writer.writerow(['Analysis_Step', c['timestep']])
                writer.writerow(['Area_Rect', f"{c['rect']}"])
                writer.writerow(['Particle_Count', c['n_parts']])
                writer.writerow(['Initial_Bonds', c['n_base']])
                writer.writerow(['Broken_Bonds', c['n_broken']])
                writer.writerow(['Damage_Rate', f"{c['damage']:.6%}"])
                writer.writerow(['# Captured Particle IDs'])
                for pid in c['ids']:
                    writer.writerow([pid])
            
            logging.info("选区结果导出成功: %s", fp)
            QtWidgets.QMessageBox.information(self, '完成', f"选区结果已导出至数据目录。\n文件名：{os.path.basename(fp)}")
        except Exception as e:
            logging.error("报告导出失败: %s", str(e))
            QtWidgets.QMessageBox.critical(self, '错误', '无法写入报告文件，请检查目录权限。')
