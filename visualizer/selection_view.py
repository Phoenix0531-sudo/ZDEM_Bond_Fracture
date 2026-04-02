"""
框选分析交互窗口 (终极抛光锁定版)。

核心抛光：
1. 发文级纯白背景：完全移除网格显示 (showGrid(False))，呈现最清爽的论文插图质感。
2. 物理边界安全锁定：将视图平移与缩放范围死锁在 [-500, 9500] x [-500, 15500] 区域。
3. 交互机制进化：保留自由划框、ROI 锁定 Pin 功能、及实时的物理变形展示。
"""

from __future__ import annotations

import os
from typing import TYPE_CHECKING, Any, Optional

import numpy as np
import pyqtgraph as pg
from pyqtgraph.Qt import QtCore, QtWidgets

# ── 全局发文级白底配置 ───────────────────────────────
pg.setConfigOption('background', 'w')
pg.setConfigOption('foreground', 'k')
pg.setConfigOption('antialias', True)

if TYPE_CHECKING:
    from core.parser import BaselineData, ParsedTimestep


class CustomViewBox(pg.ViewBox):
    """支持手动“拉出”ROI 选区的交互视图容器 (支持 Pin 锁定)。"""
    
    sig_roi_create: QtCore.Signal = QtCore.Signal(object, object)
    sig_roi_dragging: QtCore.Signal = QtCore.Signal(object, object)

    def __init__(self, parent: Optional[QtWidgets.QGraphicsItem] = None, **kwargs: Any):
        super().__init__(parent=parent, **kwargs)
        self._is_pined = False

    def set_pined(self, pined: bool) -> None:
        self._is_pined = pined

    def mouseDragEvent(self, ev: Any, axis: Optional[Any] = None) -> None:
        # 锁定状态下，禁用左键划框，恢复默认平移行操作 (右键)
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
    """区域统计终极交互终端。"""

    # 属性类型标注 (消除警告)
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
        self.setWindowTitle(f'分析终端 — [Step {timestep} 实时局部演化]')
        self.resize(1100, 950)

        # 1. 物理数据对齐 (使用 current 的位移坐标)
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

        # ── 3. 视图核心抛光：去除网格、安全限位 ─────────────────
        self._vb = CustomViewBox()
        self._pw = pg.PlotWidget(viewBox=self._vb)
        self._pw.setAspectLocked(True)
        # 发文级别纯净：强制关闭网格
        self._pw.showGrid(x=False, y=False)
        self._pw.setMouseEnabled(x=True, y=True)
        
        # ── 重点：极限视界锁定 (死锁物理空间，禁止进入无意义负区) ──
        # 给予 500 的余量保护边缘颗粒
        self._pw.setLimits(xMin=-500, xMax=9500, yMin=-500, yMax=15500)
        
        lay.addWidget(self._pw)

        # 绘制物理边界外框
        self._pw.plot([0, 9000, 9000, 0, 0], [0, 0, 15000, 15000, 0], 
                      pen=pg.mkPen('k', width=1.5))

        # 4. 主颗粒层 (物理直径显示)
        self._scatter = pg.ScatterPlotItem(
            x=self._p_xy[:, 0], y=self._p_xy[:, 1], size=self._p_rad * 2,
            pxMode=False, brush=self._default_brush, pen=pg.mkPen('k', width=0.5)
        )
        self._pw.addItem(self._scatter)

        # 5. 控制面板
        panel = QtWidgets.QFrame()
        panel.setStyleSheet('background: #FAFAFA; border-top: 1px solid #E0E0E0;')
        panel_lay = QtWidgets.QHBoxLayout(panel)
        
        self._pin_box = QtWidgets.QCheckBox('📍 锁定选区 (Pin)')
        self._pin_box.setStyleSheet('font-weight: bold; color: #333;')
        self._pin_box.stateChanged.connect(self._on_pin_state_changed)
        panel_lay.addWidget(self._pin_box)
        
        self._info = QtWidgets.QLabel('操作：左键拖拽创建选区 | 窗口已全貌对焦')
        self._info.setStyleSheet('font-family: Arial; font-size: 13px; color: #666; margin-left: 10px;')
        panel_lay.addWidget(self._info)
        panel_lay.addStretch()

        self._btn = QtWidgets.QPushButton('分析导出 CSV')
        self._btn.setEnabled(False)
        self._btn.setStyleSheet(
            'QPushButton { background: #2980B9; color: white; padding: 6px 18px; border-radius: 4px; font-weight: bold; border: none; } '
            'QPushButton:hover { background: #3498DB; }'
            'QPushButton:disabled { background: #DCDCDC; }'
        )
        self._btn.clicked.connect(self._on_export)
        panel_lay.addWidget(self._btn)
        lay.addWidget(panel)

        # 6. 交互响应
        self._vb.sig_roi_create.connect(self._create_or_reset_roi)
        self._vb.sig_roi_dragging.connect(self._update_roi_shape)

        # 初始自动对焦
        self._pw.autoRange()

    def _create_or_reset_roi(self, pos: list[float], size: list[float]) -> None:
        """开始创建。"""
        if self._roi:
            self._pw.removeItem(self._roi)
        self._roi = pg.RectROI(pos, size, pen=pg.mkPen('#E67E22', width=3))
        self._roi.addScaleHandle([1, 1], [0, 0])
        self._roi.addScaleHandle([0, 0], [1, 1])
        self._roi.sigRegionChangeFinished.connect(self._on_roi_update)
        self._pw.addItem(self._roi)
        self._btn.setEnabled(False)

    def _update_roi_shape(self, pos: list[float], size: list[float]) -> None:
        """实时拉伸形态显示。"""
        if self._roi:
            self._roi.setPos(pos)
            self._roi.setSize(size)

    def _on_pin_state_changed(self) -> None:
        """📍 锁定状态切换。"""
        locked = self._pin_box.isChecked()
        self._vb.set_pined(locked)
        if self._roi:
            self._roi.setResizable(not locked)
            self._roi.setTranslatable(not locked)
            # 锁定反馈颜色：变灰
            self._roi.setPen(pg.mkPen('#7F8C8D', width=4) if locked else pg.mkPen('#E67E22', width=3))

    def _on_roi_update(self) -> None:
        """实时染色统计引擎。"""
        if not self._roi: return
        from core.calculator import filter_particles_in_rect, count_internal_bonds

        p_pos = self._roi.pos()
        p_sz = self._roi.size()
        x_min, x_max = min(p_pos[0], p_pos[0] + p_sz[0]), max(p_pos[0], p_pos[0] + p_sz[0])
        y_min, y_max = min(p_pos[1], p_pos[1] + p_sz[1]), max(p_pos[1], p_pos[1] + p_sz[1])
        rect = (x_min, y_min, x_max, y_max)

        # 向量化刷新
        mask = filter_particles_in_rect(self._p_xy, rect)
        indices = np.where(mask)[0]
        n_p = len(indices)

        brushes = np.array([self._default_brush] * len(self._p_xy), dtype=object)
        if n_p > 0:
            brushes[indices] = self._highlight_brush
        self._scatter.setBrush(brushes)

        if n_p == 0:
            self._info.setText('选区内无物理点颗粒。')
            self._btn.setEnabled(False)
            return

        # 统计结算
        ids_set = set(self._p_ids[indices].tolist())
        n_base = count_internal_bonds(self._b_ids, ids_set)
        n_curr = count_internal_bonds(self._c_ids, ids_set)
        broke = n_base - n_curr
        rate = broke / n_base if n_base > 0 else 0.0

        msg = f'选中颗粒: {n_p} | 基准粘结: {n_base} | 破坏: {broke} | 损伤率: {rate:.4%}'
        self._info.setText(msg)
        self._info.setStyleSheet('font-family: Arial; font-weight: bold; color: #E67E22;')
        
        self._selection_cache = {
            'timestep': self._timestep, 'rect': rect, 'ids': self._p_ids[indices],
            'n_parts': n_p, 'n_base': n_base, 'n_broken': broke, 'damage': rate
        }
        self._btn.setEnabled(True)

    def _on_export(self) -> None:
        if self._selection_cache is None: return
        c = self._selection_cache
        fn = f"roi_step_{self._timestep}.csv"
        fp = os.path.join(self._data_dir, fn)
        
        import csv
        with open(fp, 'w', newline='', encoding='utf-8-sig') as f:
            writer = csv.writer(f)
            writer.writerow(['ZDEM Analysis Report (Region)'])
            writer.writerow(['Step', c['timestep']])
            writer.writerow(['Local_Dmg', f"{c['damage']:.6%}"])
            writer.writerow([])
            writer.writerow(['Particle ID List'])
            for pid in c['ids']:
                writer.writerow([pid])
        
        QtWidgets.QMessageBox.information(self, '成功', f"报告已生成：\n{os.path.basename(fp)}")
