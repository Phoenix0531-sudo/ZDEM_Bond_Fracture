"""
框选分析交互窗口 (极致交互解放版)。

1. 移除限制：不再使用 setLimits 锁死视野，支持无限缩放与平移。
2. 自动量程：加载数据后调用 autoRange()，自动居中并适配白底留白。
3. 动态 ROI：启动时自动在试样质心处生成 2000x2000 框，杜绝座标写死。
4. 开启交互：显式开启 setMouseEnabled 权限。
"""

from __future__ import annotations

import os
from typing import TYPE_CHECKING, Any, Optional

import numpy as np
import pyqtgraph as pg
from pyqtgraph.Qt import QtWidgets

# ── 全局白底论文主题配置 ───────────────────────────────
pg.setConfigOption('background', 'w')
pg.setConfigOption('foreground', 'k')
pg.setConfigOption('antialias', True)

if TYPE_CHECKING:
    from core.parser import BaselineData, ParsedTimestep


class SelectionWindow(QtWidgets.QMainWindow):
    """区域分析窗口 — 极致交互版。"""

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
    
    _pw: pg.PlotWidget
    _scatter: pg.ScatterPlotItem
    _roi: pg.RectROI
    _info: QtWidgets.QLabel
    _btn: QtWidgets.QPushButton

    def __init__(self, baseline: BaselineData, current: ParsedTimestep, 
                 timestep: int, data_dir: str):
        super().__init__()
        self.setWindowTitle(f'框选分析控制台 — [时间步 {timestep} 物理形态]')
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

        # 2. 样式常量
        self._default_brush = pg.mkBrush(200, 200, 200, 255)
        self._highlight_brush = pg.mkBrush(39, 174, 96, 255)

        self._init_ui()

    def _init_ui(self) -> None:
        central = QtWidgets.QWidget()
        self.setCentralWidget(central)
        lay = QtWidgets.QVBoxLayout(central)
        lay.setContentsMargins(10, 10, 10, 10)

        # ── 3. 视图交互解放 ───────────────────────────────
        self._pw = pg.PlotWidget()
        self._pw.setAspectLocked(True) # 保持物理比例，防止拉伸变形
        self._pw.showGrid(x=True, y=True, alpha=0.2)
        
        # 显式允许所有轴由鼠标控制缩放与平移
        self._pw.setMouseEnabled(x=True, y=True)
        lay.addWidget(self._pw)

        # 4. 物理颗粒层
        self._scatter = pg.ScatterPlotItem(
            x=self._p_xy[:, 0],
            y=self._p_xy[:, 1],
            size=self._p_rad * 2,
            pxMode=False,
            brush=self._default_brush,
            pen=pg.mkPen(color='k', width=0.5),
            hoverable=False
        )
        self._pw.addItem(self._scatter)

        # ── 5. 动态计算试样质心以生成 ROI ───────────────────
        if len(self._p_xy) > 0:
            # 获取包络框中心
            x_min, x_max = self._p_xy[:, 0].min(), self._p_xy[:, 0].max()
            y_min, y_max = self._p_xy[:, 1].min(), self._p_xy[:, 1].max()
            cx, cy = (x_min + x_max) / 2, (y_min + y_max) / 2
            
            roi_w, roi_h = 2000, 2000
            self._roi = pg.RectROI([cx - roi_w/2, cy - roi_h/2], [roi_w, roi_h], 
                                    pen=pg.mkPen('#E67E22', width=3))
        else:
            self._roi = pg.RectROI([0, 0], [2000, 2000], pen=pg.mkPen('#E67E22', width=3))
            
        self._roi.addScaleHandle([1, 1], [0, 0])
        self._roi.addScaleHandle([0, 0], [1, 1])
        self._pw.addItem(self._roi)

        # 6. 交互信号联动
        self._roi.sigRegionChangeFinished.connect(self._on_roi_update)

        # 7. 辅助功能栏
        panel = QtWidgets.QFrame()
        panel.setStyleSheet('background: #FFFFFF; border-top: 1px solid #EEEEEE;')
        panel_lay = QtWidgets.QHBoxLayout(panel)
        self._info = QtWidgets.QLabel('视野：全域已激活 | 留白：自适应 | 交互：滚轮缩放/右键拖拽')
        self._info.setStyleSheet('font-family: Arial; font-size: 13px; color: #555;')
        panel_lay.addWidget(self._info)
        panel_lay.addStretch()

        self._btn = QtWidgets.QPushButton('生成分析报告')
        self._btn.setEnabled(False)
        self._btn.setStyleSheet(
            'QPushButton { background: #2980B9; color: white; padding: 6px 18px; border-radius: 4px; font-weight: bold; border: none; }'
            'QPushButton:hover { background: #3498DB; }'
            'QPushButton:disabled { background: #E0E0E0; color: #9E9E9E; }'
        )
        self._btn.clicked.connect(self._on_export)
        panel_lay.addWidget(self._btn)
        lay.addWidget(panel)

        # ── 8. 核心执行：自适应居中对焦 ────────────────────
        # 移除任何 setLimits/setRange 后，由 autoRange 自动捕捉试样全貌
        self._pw.autoRange()

    def _on_roi_update(self) -> None:
        """ROI 空间查询染色引擎。"""
        from core.calculator import filter_particles_in_rect, count_internal_bonds

        p_pos = self._roi.pos()
        p_size = self._roi.size()
        rect = (float(p_pos[0]), float(p_pos[1]), 
                float(p_pos[0] + p_size[0]), float(p_pos[1] + p_size[1]))

        # 高性能 Numpy 过滤
        mask = filter_particles_in_rect(self._p_xy, rect)
        indices = np.where(mask)[0]
        n_p = len(indices)

        # 染色切换 (动态画刷数组)
        brushes = np.array([self._default_brush] * len(self._p_xy), dtype=object)
        if n_p > 0:
            brushes[indices] = self._highlight_brush
        self._scatter.setBrush(brushes)

        if n_p == 0:
            self._info.setText('视野内无匹配物理点颗粒。')
            self._btn.setEnabled(False)
            return

        # 损伤统计结算
        sel_ids = self._p_ids[indices]
        id_set = set(sel_ids.tolist())

        n_base = count_internal_bonds(self._b_ids, id_set)
        n_curr = count_internal_bonds(self._c_ids, id_set)
        broke = n_base - n_curr
        rate = broke / n_base if n_base > 0 else 0.0

        msg = f'选中: {n_p} | 区域基准粘结: {n_base} | 破坏: {broke} | 损伤率: {rate:.4%}'
        self._info.setText(msg)
        self._info.setStyleSheet('font-family: Arial; font-weight: bold; color: #E67E22;')
        
        self._selection_cache = {
            'timestep': self._timestep, 'rect': rect, 'n_parts': n_p,
            'ids': sel_ids, 'n_base': n_base, 'n_broken': broke, 'damage': rate
        }
        self._btn.setEnabled(True)

    def _on_export(self) -> None:
        if self._selection_cache is None: return
        c = self._selection_cache
        fn = f"report_step_{self._timestep}.csv"
        fp = os.path.join(self._data_dir, fn)
        
        import csv
        with open(fp, 'w', newline='', encoding='utf-8-sig') as f:
            writer = csv.writer(f)
            writer.writerow(['ZDEM Analysis Report'])
            writer.writerow(['Step', c['timestep']])
            writer.writerow(['Local_Damage', f"{c['damage']:.6%}"])
            writer.writerow([])
            writer.writerow(['Active IDs'])
            for pid in c['ids']:
                writer.writerow([pid])
        
        QtWidgets.QMessageBox.information(self, '成功', f"报告已生成至当日工程目录：\n{fn}")
