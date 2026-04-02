"""
框选分析模块 — 视野与 ROI 交互逻辑深度修复版。

核心修复：
1. 视图全貌：使用 QRectF 强制使 9000x15000 区域适应窗口，解决垂直截断问题。
2. 初始清零：确保启动时全场颗粒为默认灰色，杜绝残留高亮。
3. ROI 高亮：采用 pg.RectROI 交互框，通过向量化计算实时更新颗粒的 Brush 数组实现染色。
"""

from __future__ import annotations

import os
from typing import TYPE_CHECKING, Any, Dict, Optional, Tuple

import numpy as np
import pyqtgraph as pg
from pyqtgraph.Qt import QtCore, QtWidgets

# 全局论文级主题配置
pg.setConfigOption('background', 'w')
pg.setConfigOption('foreground', 'k')

if TYPE_CHECKING:
    from core.parser import BaselineData, ParsedTimestep


class SelectionWindow(QtWidgets.QMainWindow):
    """具有交互式 ROI 的区域统计分析窗口。"""

    def __init__(self, baseline: BaselineData, current: ParsedTimestep, 
                 timestep: int, data_dir: str):
        super().__init__()
        self.setWindowTitle(f'框选分析控制台 — [时间步 {timestep}]')
        self.resize(1100, 950)

        # ── 数据持久化核心 ──
        self._p_ids: np.ndarray = current.particle_ids      # ID 序列 (N,)
        self._p_xy:  np.ndarray = current.particle_xy       # 实时坐标 (N, 2)
        self._p_rad: np.ndarray = current.particle_radii    # 实时直径 (N,)

        self._b_ids: np.ndarray = baseline.bond_pairs       # 基准粘结 (M_base, 2)
        self._c_ids: np.ndarray = current.bond_pairs        # 当前步粘结 (M_curr, 2)
        
        self._data_dir: str = data_dir
        self._timestep: int = timestep
        self._selection_cache: Optional[Dict[str, Any]] = None

        # ── 样式常量 ──
        self._default_brush = pg.mkBrush(180, 180, 180, 255) # 默认中灰色
        self._highlight_brush = pg.mkBrush(39, 174, 96, 255) # 高亮鲜绿色

        self._init_ui()

    def _init_ui(self) -> None:
        central = QtWidgets.QWidget()
        self.setCentralWidget(central)
        lay = QtWidgets.QVBoxLayout(central)
        lay.setContentsMargins(10, 10, 10, 10)

        # 核心图形容器
        self._pw = pg.PlotWidget()
        self._pw.setAspectLocked(True)
        self._pw.showGrid(x=True, y=True, alpha=0.3)
        self._pw.setLimits(xMin=-1000, xMax=10000, yMin=-1000, yMax=16000)
        
        # ── 重点修复：强制 Y 轴全貌可见 (适配又高又瘦的试样) ──
        # 哪怕 X 轴留白，也必须完整显示 0-15000 区域
        full_rect = QtCore.QRectF(0, 0, 9000, 15000)
        self._pw.setRange(rect=full_rect, padding=0.05)
        
        lay.addWidget(self._pw)

        # 1. 唯一的散点图层 (初始全灰)
        # pxMode=False 开启物理半径展示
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

        # 2. 交互式 RectROI
        # 初始放置在画面中央，用户去拖拽调整
        self._roi = pg.RectROI([3500, 6500], [2000, 2000], pen=pg.mkPen('#E67E22', width=3))
        self._roi.addScaleHandle([1, 1], [0, 0])      # 添加缩放手柄
        self._roi.addScaleHandle([0, 0], [1, 1])
        self._pw.addItem(self._roi)

        # 连接 ROI 变动结束后的处理信号
        self._roi.sigRegionChangeFinished.connect(self._on_roi_update)

        # 下方统计栏
        panel = QtWidgets.QFrame()
        panel.setStyleSheet('background: #FAFAFA; border-top: 1px solid #DCDCDC;')
        panel_lay = QtWidgets.QHBoxLayout(panel)
        self._info = QtWidgets.QLabel('模式：ROI 选区分析 | 操作：拖拽或缩放中央橙色选框')
        self._info.setStyleSheet('font-family: Consolas; font-size: 13px; color: #333;')
        panel_lay.addWidget(self._info)
        panel_lay.addStretch()

        self._btn = QtWidgets.QPushButton('导出选区报告')
        self._btn.setEnabled(False)
        self._btn.setStyleSheet(
            'QPushButton { background: #2980B9; color: white; padding: 6px 15px; border-radius: 4px; border: none; font-weight: bold; } '
            'QPushButton:hover { background: #3498DB; }'
            'QPushButton:disabled { background: #E0E0E0; }'
        )
        self._btn.clicked.connect(self._on_export)
        panel_lay.addWidget(self._btn)
        lay.addWidget(panel)

    def _on_roi_update(self) -> None:
        """核心交互：当用户移动或缩放 ROI 框时，颗粒高亮并更新统计。"""
        from core.calculator import filter_particles_in_rect, count_internal_bonds

        # 1. 获取 ROI 的准确几何边界
        pos = self._roi.pos()
        size = self._roi.size()
        x_min, y_min = pos[0], pos[1]
        x_max, y_max = x_min + size[0], y_min + size[1]
        rect = (x_min, y_min, x_max, y_max)

        # 2. Numpy 向量化判断选区内颗粒
        mask = filter_particles_in_rect(self._p_xy, rect)
        indices = np.where(mask)[0]
        n_parts = len(indices)

        # 3. ── 核心高亮：动态生成画刷数组 ──
        # 先创建一个全灰的数组，再对索引部分染色
        brushes = np.array([self._default_brush] * len(self._p_xy))
        if n_parts > 0:
            brushes[indices] = self._highlight_brush
        
        # 将新画刷应用到视图
        self._scatter.setBrush(brushes)

        if n_parts == 0:
            self._info.setText('选框内当前无有效物理颗粒。')
            self._btn.setEnabled(False)
            return

        # 4. 后台 ID 交叉统计粘结状态
        selected_ids = self._p_ids[indices]
        id_set = set(selected_ids.tolist())

        n_base = count_internal_bonds(self._b_ids, id_set)
        n_curr = count_internal_bonds(self._c_ids, id_set)
        n_broke = n_base - n_curr
        rate = n_broke / n_base if n_base > 0 else 0.0

        # UI 反馈
        msg = f'选框内颗粒: {n_parts} | 区域基准粘结: {n_base} | 破坏数: {n_broke} | 损伤率: {rate:.4%}'
        self._info.setText(msg)
        self._info.setStyleSheet('font-family: Consolas; font-size: 13px; font-weight: bold; color: #E67E22;')
        
        self._selection_cache = {
            'timestep': self._timestep, 'rect': rect, 'n_parts': n_parts,
            'ids': selected_ids, 'n_base': n_base, 'n_broken': n_broke, 'damage': rate
        }
        self._btn.setEnabled(True)

    def _on_export(self) -> None:
        if self._selection_cache is None: return
        c = self._selection_cache
        fn = f"roi_analysis_step_{self._timestep}.csv"
        fp = os.path.join(self._data_dir, fn)
        
        import csv
        with open(fp, 'w', newline='', encoding='utf-8-sig') as f:
            writer = csv.writer(f)
            writer.writerow(['ZDEM Region Analysis (ROI) Report'])
            writer.writerow(['Step', c['timestep']])
            writer.writerow(['ROI_X_Range', f"{c['rect'][0]:.1f} - {c['rect'][2]:.1f}"])
            writer.writerow(['ROI_Y_Range', f"{c['rect'][1]:.1f} - {c['rect'][3]:.1f}"])
            writer.writerow(['Physical_Particles', c['n_parts']])
            writer.writerow(['Initial_Region_Bonds', c['n_base']])
            writer.writerow(['Current_Broken_Bonds', c['n_broken']])
            writer.writerow(['Local_Damage_Rate', f"{c['damage']:.6f}"])
            writer.writerow([])
            writer.writerow(['Particle ID List in ROI'])
            for pid in c['ids']:
                writer.writerow([pid])
        
        QtWidgets.QMessageBox.information(self, '导出成功', f"数据已保存：\n{fn}")
