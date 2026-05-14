"""
ZDEM 损伤演化分析系统 — 全局配置中心 (V14.5)。
集中管理仿真物理参数、解析规则以及 UI 视觉约束。
"""

from __future__ import annotations
from typing import Final


class AppConfig:
    # --- 物理与仿真参数 (物理级拦截依据) ---
    # 墙体颗粒组别颜色，拦截这些 ID 不参与计算
    WALL_COLORS: Final[set[str]] = {'1', '5'}
    
    # 理论上的样本主体颜色 (可选参考)
    SAMPLE_COLORS: Final[set[str]] = {'0', '6'}
    
    # 解析异常值过滤阈值 (超过此值的坐标被视为内存垃圾)
    COORD_OUTLIER_THRESHOLD: Final[float] = 25000.0
    
    # --- UI 与窗口布局参数 ---
    # 按照 9:15 专业试样比例预设的窗口尺寸
    WINDOW_WIDTH: Final[int] = 650
    WINDOW_HEIGHT: Final[int] = 1000
    
    # 物理参考系：实验舱物理尺寸
    CHAMBER_WIDTH: Final[float] = 9000.0
    CHAMBER_HEIGHT: Final[float] = 15000.0
    
    # 视界限位留白 (Limits Padding)
    # 防止边缘颗粒贴边，给予一定的视觉呼吸感
    LIMIT_PADDING: Final[float] = 500.0
    
    # --- 可视化美效参数 ---
    SCATTER_PEN_WIDTH: Final[float] = 0.5   # 颗粒细轮廓粗度
    ROI_PEN_WIDTH: Final[float] = 3.0       # 选区边框粗度
    LOCKED_PEN_COLOR: Final[str] = '#7F8C8D' # 选区锁定时颜色 (深灰)
    ACTIVE_PEN_COLOR: Final[str] = '#E67E22' # 选区活动时颜色 (亮橙)
    HIGHLIGHT_COLOR: Final[tuple[int, int, int, int]] = (39, 174, 96, 255) # 损伤高亮 (翠绿)
