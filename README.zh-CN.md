<p align="center"><img src="docs/brand/banner.png" width="100%" alt="ZDEM 粘结断裂分析：全局损伤、区域分析与颗粒回放"></p>

<p align="center"><a href="README.md">English</a> · <a href="docs/p40.md">P40 复现说明</a> · <a href="https://github.com/Phoenix0531-sudo/ZDEM_Bond_Fracture/releases/latest">下载 Windows 版</a></p>

<p align="center">
  <a href="https://github.com/Phoenix0531-sudo/ZDEM_Bond_Fracture/releases/tag/v0.1.0"><img alt="Release" src="https://img.shields.io/badge/release-v0.1.0-347C79?logo=github"></a>
  <a href="https://github.com/Phoenix0531-sudo/ZDEM_Bond_Fracture/releases/latest"><img alt="Windows x64" src="https://img.shields.io/badge/Windows-x64-47677E"></a>
  <a href="pyproject.toml"><img alt="Python 3.10+" src="https://img.shields.io/badge/Python-3.10%2B-3776AB?logo=python&logoColor=white"></a>
  <a href="visualizer"><img alt="Qt desktop" src="https://img.shields.io/badge/Qt-desktop-477B66?logo=qt&logoColor=white"></a>
  <a href="main.py"><img alt="Batch CLI" src="https://img.shields.io/badge/CLI-batch-456470"></a>
  <a href="tests"><img alt="Test suite" src="https://img.shields.io/badge/tests-pytest-427784?logo=pytest&logoColor=white"></a>
  <a href="CITATION.cff"><img alt="Cite this software" src="https://img.shields.io/badge/cite-CFF-806D53"></a>
  <a href="LICENSE"><img alt="MIT license" src="https://img.shields.io/badge/license-MIT-567662"></a>
</p>

软件读取 ZDEM 导出的颗粒坐标和粘结端点，生成全局损伤曲线、局部断裂统计及 CSV 报告。可以沿加载序列查看粘结损伤，再进入同一时间步回放颗粒运动或框选局部区域。

## P40 双轴加载案例

[![P40 全局损伤曲线、最高损伤率和逐步统计表，点击可看原图](docs/screenshots/desktop-p40.png)](docs/screenshots/desktop-p40.png)

**全局分析。** 第 18,000 步，4,461 条初始粘结中有 1,682 条在当前快照缺失，损伤率为 **37.70%**。明细表给出各步的存活、断裂及新增断裂数。

| 框选局部区域 | 颗粒运动回放 |
| :--: | :--: |
| <a href="docs/screenshots/p40-region.png"><img src="docs/screenshots/p40-region.png" width="370" alt="第 18,000 步试样上部框选区域，点击可看原图"></a> | <a href="docs/screenshots/p40-replay.gif"><img src="docs/screenshots/p40-replay.gif" width="370" alt="从第 10,800 步至第 18,000 步的十帧 P40 原色回放"></a> |
| 同一步框选 **626 个颗粒**；两端均在选区内的 **1,483 条初始粘结**中有 **602 条缺失（40.59%）**。 | 保留 ZDEM 颗粒原色；可暂停或逐帧查看试样变形和粘结计数。 |

在仓库根目录运行 `uv run python -m examples.p40_region`，可从内置快照重算两组损伤率。[案例复现说明](docs/p40.md)列出了选区坐标、计算口径和预期输出。

## 开始分析

**Windows**：从 [Releases](https://github.com/Phoenix0531-sudo/ZDEM_Bond_Fracture/releases/latest) 下载 `ZDEM-Bond-Fracture-Windows-x64.exe`，双击运行。点 **打开示例** 查看 P40，或点 **打开文件夹** 选择自己的 ZDEM 导出目录。

**命令行**：创建 Python 环境并运行批处理。

```bash
uv sync --frozen
uv run python main.py --cli -d /path/to/zdem-exports -m 0
```

报告保存在数据目录的 `results/damage_evolution.csv`。`-m 1 -s STEP` 打开指定时间步的区域分析，`-m 2` 回放，`-g COLOR` 只分析指定颜色。直接运行 `uv run python main.py` 打开桌面界面。

## 数据与统计口径

| 输入 | 文件或字段 |
| --- | --- |
| 基准帧 | `all_<步长>_ini.dat`，取时间步最大的文件。 |
| 过程帧 | `all_<步长>.dat`，使用晚于基准的时间步。 |
| 颗粒区块 | `ball data`，读取 `index id x y radius color`。 |
| 粘结区块 | `bond data`，读取端点 `id1 id2`。 |

粘结按无向端点对比较。全局损伤率为当前快照缺失的初始粘结占比；区域分析只计算两端都属于当前选中颗粒的初始粘结。公式和解读见[案例复现说明](docs/p40.md)。

## 复现与引用

运行 `uv sync --frozen --extra dev` 和 `uv run pytest -q`，可验证 P40 计数、颜色筛选、桌面回放、报告保存和 CLI 导出。构建 Windows 产物时，在环境中安装 PyInstaller，然后运行 `pwsh -File scripts/build-windows.ps1`。

在论文方法部分引用时，请注明 **ZDEM Bond Fracture 0.1.0**、[对应发布版本](https://github.com/Phoenix0531-sudo/ZDEM_Bond_Fracture/releases/tag/v0.1.0)、ZDEM 导出来源、基准时间步，以及所用颜色筛选和选区坐标。源码采用 [MIT 许可](LICENSE)。
