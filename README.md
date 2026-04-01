# DEM 粘结断裂损伤量化分析系统 (DBFD-QA)
### DEM Bond Fracture Damage Quantitative Analysis System

[![Python Version](https://img.shields.io/badge/python-3.8%2B-blue.svg)](https://www.python.org/)
[![Numpy](https://img.shields.io/badge/dependency-numpy-orange.svg)](https://numpy.org/)
[![PyQt5](https://img.shields.io/badge/UI-PyQt5-green.svg)](https://www.qt.io/)

---

## 1. 系统概述 (System Overview)

**DBFD-QA** 是一套专为离散元 (Discrete Element Method, DEM) 模拟数据设计的工程化量化分析工具。本系统旨在解决大规模颗粒模拟输出文件中，粘结 (Bond) 损伤演化的时空非齐次性量化难题。通过对 ZDEM 格式 `.dat` 文件的精密解析，系统实现了从全局演化趋势追踪到局部损伤场重构的全流程覆盖。

## 2. 核心分析协议 (Core Protocols)

系统提供了三种互补的分析协议，以满足不同维度的科研与工程需求：

- **协议 [0]：全局损伤时序量化 (Temporal Evolution Tracking)**  
  自动扫描时间步序列，提取初始基准 (Baseline) 拓扑结构，执行差分集合运算，输出符合学术出版标准的损伤率演化曲线数据 (CSV 格式)。
  
- **协议 [1]：交互式局部区域表征 (Interactive Spatial Characterization)**  
  基于 **向量化空间过滤算法**，支持用户通过交互式 GUI 在特定时间步对感兴趣区域 (ROI) 进行矩形框选，实时解算局部损伤因子的标量等效值。

- **协议 [2]：时空演化动态回放 (Spatio-temporal Dynamics Replay)**  
  集成基于 `pyqtgraph` 的高性能渲染引擎，支持对数万量级粘结断裂过程的实时视觉回放，辅助科研人员识别损伤局部化剪切带 (Shear Banding) 的萌生与演化。

## 3. 技术架构 (Technical Architecture)

系统遵循 **关注点分离 (Separation of Concerns)** 模式进行设计，以确保代码的数值稳定性与可维护性：

- **数据解析层 (`core/parser.py`)**: 采用高效的正规表达式匹配算法，支持对 TB 级模拟序列的元数据索引，确保 ID 映照的唯一性与拓扑一致性。
- **数学计算层 (`core/calculator.py`)**: 核心逻辑完全采用 Numpy 向量化操作。空间检索通过 AABB (Axis-Aligned Bounding Box) 算法优化，确保局部损伤解算在高维数据下仍具备实时响应效能。
- **视觉展示层 (`visualizer/`)**: 采用解耦的视图控制器，通过受保护的 `TYPE_CHECKING` 机制确保 GUI 组件在 Headless 环境（无可视化界面环境）下的鲁棒性。

## 4. 数学原理解析 (Mathematical Principles)

本系统采用经典连续损伤力学在离散采样中的数值定义：

$$ \omega(t, \Omega) = 1 - \frac{N_{alive}(t, \Omega)}{N_{initial}(\Omega)} $$

其中：
- $\omega(t, \Omega)$ 为分析区域 $\Omega$ 在时刻 $t$ 的标量损伤因子。
- $N_{alive}(t, \Omega)$ 为该区域内当前存活的粘结总数。
- $N_{initial}(\Omega)$ 为基准状态下该区域内置信的初始粘结总数。

## 5. 环境配置协议 (Installation Protocols)

### 依赖项要求
系统要求 Python 3.8 或更高版本。运行以下指令以配置生产环境：

```bash
pip install numpy pyqtgraph PyQt5
```

## 6. 使用流程规范 (Usage Procedures)

1. **数据准备**: 将 ZDEM 导出的 `.dat` 文件放置于统一目录下（必须包含 `*_ini.dat` 作为损伤基准文件）。
2. **初始化系统**: 执行 `python main.py`。
3. **输入参数**: 按照控制台提示输入目标分析目录路径及颗粒组别标签 (如 `ALL` 或具体组别名)。
4. **功能选择**: 根据科研需求选择对应的分析功能码 (0/1/2)。

---
## 7. 模块规格说明 (Module Specifications)

| 核心组件 | 职责描述 |
| :--- | :--- |
| `main.py` | 系统引导程序、路由分发逻辑及环境校验 |
| `core/parser.py` | ZDEM 文件底层解析内核与 IO 驱动 |
| `core/calculator.py` | 数值解算矩阵内核与向量化空间过滤引擎 |
| `visualizer/selection_view.py` | 局部区域交互式矩形框选分析组件 |
| `visualizer/playback_view.py` | 高性能时空演化时序播放与渲染器 |

---
**DBFD-QA System @ 2026**
