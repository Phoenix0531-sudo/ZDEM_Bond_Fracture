# ZDEM 离散元损伤演化量化分析系统
### Quantitative Analysis System for ZDEM Bond Fracture Damage

[![Python 3.9+](https://img.shields.io/badge/Python-3.9+-blue.svg)](https://www.python.org/)
[![Numpy Vectorized](https://img.shields.io/badge/Engine-Numpy--Vectorized-orange.svg)](https://numpy.org/)
[![UI Professional](https://img.shields.io/badge/UI-PyQtGraph--Accelerated-green.svg)](https://github.com/pyqtgraph/pyqtgraph)

## 1. 项目定位 (Overview)
本项目是专为 **ZDEM (离散元法)** 研制的高性能损伤分析与工程可视化框架。系统旨在解决大规模离散元模拟输出文件 (`.dat`) 的高效解析与后处理问题，实现了对岩石试件受压过程中“微观粘结破裂”与“宏观变形演化”的同步追踪、定量解算与高通量可视化，为地质工程与岩石力学研究提供可靠的数据溯源工具。

## 2. 理论基础 (Theoretical Framework)
本系统基于连续损伤力学在离散系统中的等效映射原理。局部感兴趣区域 (Region of Interest, ROI) 的标量损伤变量 $\omega$ 定义为：

$$\omega = 1 - \frac{N_{current}}{N_{base}}$$

其中，$N_{base}$ 为该区域在初始基准步（加载前）的有效粘结总数；$N_{current}$ 为目标时间步该空间域内依然存活的有效粘结总数。系统通过对基准拓扑与当前拓扑求差集，精准界定局部损伤劣化程度。

## 3. 核心技术架构 (Core Architecture)

### 3.1 双图层低延迟渲染引擎 (Dual-Layer Rendering Engine)
针对海量颗粒（数万至十万级）的局部交互式分析，系统重构了底层渲染渲染管线。提出并实现了 **Layer Splitting (图层分离)** 架构：底层承载全量颗粒的静态空间分布，前景切片动态渲染用户框选的高亮子集。该架构将 UI 事件的更新复杂度从 $O(N)$ 严格降维至 $O(n)$，彻底规避了内存抖动，保证了大尺度模型交互分析的毫秒级响应。

### 3.2 学术级数据溯源机制 (Academic Traceability)
系统内建标准 `logging` 日志中枢，支持控制台与本地 `.log` 文件的双路同步持久化。针对空间局部损伤的提取，导出的 CSV 数据报告强制封装分析元数据（Metadata），包含但不限于：“空间物理边界系坐标 (Bounding Box)”、“时间步长”、“命中颗粒 ID 向量”。该机制确保了后续论文图表与分析结果的绝对可复现性。

### 3.3 无人值守批处理接口 (Headless Batch Processing)
为适配高性能计算集群 (HPC) 的数据处理需求，系统深度集成了标准化命令行接口 (CLI)。支持“交互式引导”与“CLI 静默执行”双向分发逻辑。研究人员可轻易将其集成于 Shell 自动化脚本中，实现大规模参数敏感性分析序列的通宵批量挂载处理。

### 3.4 物理约束与参数解耦 (Configuration Decoupling)
通过引入全局配置管理模块 (`core/config.py`)，系统实现了物理约束条件与核心算法的彻底解耦。无论是改变标准试样的空间尺度（如 $9000 \times 15000$ 标距），还是调整刚性加载板及围压边界的 `Color ID` 拦截规则，均可通过修改统一的配置参数实现全局重载，无需侵入核心业务代码。

## 4. 快速部署 (Quick Start)

### 4.1 环境依赖
推荐使用 Python 3.9 及以上版本。在项目根目录下执行以下命令配置运行环境：
```bash
pip install -r requirements.txt
```

### 4.2 本地运行 (Local Run)

默认启动 Qt 主界面，适合桌面端交互分析：
```bash
python main.py
```

主界面提供数据目录选择、数据扫描、全局损伤曲线与 CSV 导出、ROI 区域分析、时序回放和结果目录查看。数据目录需包含 ZDEM 输出的 `all_*_ini.dat` 基准文件和 `all_*.dat` 演化文件。

### 4.3 Docker / noVNC 运行

项目已提供 Docker Compose 环境，可在容器内运行 Qt 程序，并通过浏览器访问 noVNC 桌面：

```bash
docker compose up -d
```

启动后访问：

```text
http://localhost:18080/vnc.html
```

容器工作目录为 `/workspace`，当前项目目录会挂载到容器内。适合没有本地 Qt 桌面环境、需要隔离依赖，或需要在浏览器中查看 Qt 界面的场景。

该镜像同时打包了软著和专利交底书辅助环境：

- 软著材料工具挂载路径：`/skills/software-copyright-materials-src`
- 专利交底书工具挂载路径：`/skills/patent-disclosure-skill-src`
- 专利工具依赖包含 `python-docx`、`mammoth`、`python-pptx`、Playwright Chromium、Node.js、`mmdc` 和 Chromium，可在容器内生成交底书 Markdown、Word 及 mermaid 图示。

### 4.4 命令行批处理模式 (CLI Mode)

高级批处理入口需要显式添加 `--cli`。适合服务器端大规模数据自动化处理。
```bash
# 模式 0 (全局损伤时序演化批处理，静默导出全时序 CSV)
python main.py --cli -d "/path/to/data_dir" -m 0 -g ALL

# 模式 1 (直达特定时间步，进行空间局部 ROI 截取分析)
python main.py --cli -d "/path/to/data_dir" -m 1 -s 18000

# 模式 2 (打开时序回放窗口)
python main.py --cli -d "/path/to/data_dir" -m 2 -g ALL
```

常用参数：
- `--cli`：启用命令行模式；不加该参数时默认进入 Qt 主界面。
- `-d, --data_dir`：ZDEM 数据目录。
- `-m, --mode`：分析模式，`0` 为全局损伤批处理，`1` 为指定步长 ROI 分析，`2` 为时序回放。
- `-g, --group`：颗粒颜色组别，默认 `ALL`。
- `-s, --step`：模式 1 使用的目标时间步。

## 5. 输出结果 (Outputs)

全局损伤分析结果默认写入数据目录下的 `results/damage_evolution.csv`。CSV 字段包括：

- `timestep`：时间步。
- `n_base`：基准粘结数。
- `n_current`：当前存活粘结数。
- `n_broken`：累计断裂粘结数。
- `newly_broken`：相邻时间步新增断裂粘结数。
- `damage_rate`：累计损伤率。
- `damage_delta`：相邻时间步损伤增量。
- `damage_velocity`：按时间步归一化后的损伤增长率。
- `is_peak_velocity`：是否为损伤增长率峰值时间步。

## 6. 配置指南 (Configuration Guide)
执行分析前，请核对 `core/config.py` 中的关键物理参数以适配当前计算模型：
- **`CHAMBER_WIDTH` / `CHAMBER_HEIGHT`**：界定可视化的有效物理空间边界。
- **`WALL_COLORS`**：定义非样本实体（如加载墙体）的标识集合，系统解析时将自动屏蔽该集合内的颗粒节点以消除边界噪音。
- **`COORD_OUTLIER_THRESHOLD`**：设置坐标异常漂移的截断阈值，保障底层张量构建的内存安全。
