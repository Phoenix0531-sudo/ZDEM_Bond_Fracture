<p align="center"><img src="docs/brand/banner.png" width="100%" alt="ZDEM 粘结断裂分析：全局损伤、区域分析与颗粒回放"></p>

<p align="center"><a href="README.md">English</a> · <a href="docs/p40.md">示例与复现</a> · <a href="https://github.com/Phoenix0531-sudo/ZDEM_Bond_Fracture/releases/latest">下载 Windows 版</a></p>

<p align="center">
  <a href="https://github.com/Phoenix0531-sudo/ZDEM_Bond_Fracture/releases/tag/v0.2.0"><img alt="Release" src="https://img.shields.io/badge/release-v0.2.0-347C79?logo=github"></a>
  <a href="https://github.com/Phoenix0531-sudo/ZDEM_Bond_Fracture/releases/latest"><img alt="Windows x64" src="https://img.shields.io/badge/Windows-x64-47677E"></a>
  <a href="pyproject.toml"><img alt="Python 3.10+" src="https://img.shields.io/badge/Python-3.10%2B-3776AB?logo=python&logoColor=white"></a>
  <a href="visualizer"><img alt="Qt desktop" src="https://img.shields.io/badge/Qt-desktop-477B66?logo=qt&logoColor=white"></a>
  <a href="main.py"><img alt="Batch CLI" src="https://img.shields.io/badge/CLI-batch-456470"></a>
  <a href="tests"><img alt="Test suite" src="https://img.shields.io/badge/tests-pytest-427784?logo=pytest&logoColor=white"></a>
  <a href="CITATION.cff"><img alt="Cite this software" src="https://img.shields.io/badge/cite-CFF-806D53"></a>
  <a href="LICENSE"><img alt="MIT license" src="https://img.shields.io/badge/license-MIT-567662"></a>
</p>

软件读取 ZDEM 导出的颗粒坐标和粘结端点，生成全局损伤曲线、局部断裂统计及 CSV 报告。可以沿加载序列查看粘结损伤，再进入同一时间步回放颗粒运动或框选局部区域。

## 分析工作流

[![全局损伤曲线、最高损伤率和逐步统计表，点击可看原图](docs/screenshots/desktop-p40.png)](docs/screenshots/desktop-p40.png)

**全局分析。** 用损伤率曲线定位断裂集中的时间段，再从明细表查看对应时间步的存活、断裂及新增断裂数。

| 框选局部区域 | 颗粒运动回放 |
| :--: | :--: |
| <a href="docs/screenshots/p40-region.png"><img src="docs/screenshots/p40-region.png" width="370" alt="试样下部黄绿颗粒层的框选区域，点击可看原图"></a> | <a href="docs/screenshots/p40-replay.gif"><img src="docs/screenshots/p40-replay.gif" width="370" alt="按原始颜色回放颗粒运动"></a> |
| 在指定时间步框选感兴趣的颗粒，计算选区内的粘结损伤。图中蓝框位于试样下部的黄绿颗粒层。 | 保留 ZDEM 颗粒原色；可暂停或逐帧查看试样变形和粘结计数。 |

在仓库根目录运行 `uv run python -m examples.p40_region`，可从内置快照复算图示选区和全试样的损伤率。[案例复现说明](docs/p40.md)列出了选区坐标、计算口径和预期输出。

回放时拖框会暂停。**跟踪颗粒**保留选中时的颗粒编号和初始粘结分母，即使后续有颗粒消失；**固定空间**则每帧重选同一矩形内的颗粒。墙体按当前帧的导出坐标显示。桌面分析会将所选范围的快照保存在内存中，较长的序列需要更多内存。

## 开始分析

**Windows**：从 [Releases](https://github.com/Phoenix0531-sudo/ZDEM_Bond_Fracture/releases/latest) 下载 `ZDEM-Bond-Fracture-Windows-x64.exe`，双击运行。点 **打开示例** 体验完整流程，或点 **打开文件夹** 选择自己的 ZDEM 导出目录。

**命令行**：创建 Python 环境并运行批处理。

```bash
uv sync --frozen
uv run python main.py --cli -d /path/to/zdem-exports -m 0
```

报告保存在数据目录的 `results/damage_evolution.csv`。`-m 1 -s STEP` 打开指定时间步的区域分析，`-m 2` 回放，`-g COLOR` 只分析指定颜色。直接运行 `uv run python main.py` 打开桌面界面。

## 数据与统计口径

| 输入 | 文件或字段 |
| --- | --- |
| 基准帧 | `all_<步长>_ini.dat`，默认选首个没有同名 `_ini` 的过程步之前最近的初始化帧，跳过无粘结基准。可用「时间范围」或 `--baseline-step 步数` 修改。 |
| 过程帧 | `all_<步长>.dat`，使用晚于基准的时间步。用「时间范围」或 `--start-step`、`--end-step` 指定首尾步，含两端。首行增量仍与上一帧比较。 |
| 颗粒区块 | `ball data`，读取 `index id x y radius color`。 |
| 粘结区块 | `bond data`，读取端点 `id1 id2`。 |

粘结按无向端点对比较。全局损伤率为当前快照缺失的初始粘结占比；区域分析只计算两端都属于当前选中颗粒的初始粘结。公式和解读见[案例复现说明](docs/p40.md)。

## 复现与引用

[Windows 打包验证](.github/workflows/windows-distribution.yml)会分别用单文件 EXE 和 ZIP 中的程序运行内置算例，核对导出的 CSV。手动运行可下载验证过的产物；推送新版本标签会用同一批文件及其 SHA-256 校验值创建发布草稿。

运行 `uv sync --frozen --extra dev` 和 `uv run pytest -q`，可验证内置示例的计数、颜色筛选、桌面回放、报告保存和 CLI 导出。构建 Windows 产物时，在环境中安装 PyInstaller，然后运行 `pwsh -File scripts/build-windows.ps1`。

在论文方法部分引用时，请注明 **ZDEM Bond Fracture 0.2.0**、[对应发布版本](https://github.com/Phoenix0531-sudo/ZDEM_Bond_Fracture/releases/tag/v0.2.0)、ZDEM 导出来源、基准时间步，以及所用颜色筛选和选区坐标。源码采用 [MIT 许可](LICENSE)。
