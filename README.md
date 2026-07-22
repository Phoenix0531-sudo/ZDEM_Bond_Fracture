# ZDEM Bond Fracture Damage Analysis

**Bond fracture damage analysis and visualization for ZDEM**

[English](README.md) | [中文](README.zh-CN.md)

![CI](https://github.com/Phoenix0531-sudo/ZDEM_Bond_Fracture/actions/workflows/ci.yml/badge.svg)
![License: MIT](https://img.shields.io/badge/License-MIT-blue.svg)

面向 ZDEM 离散元模拟输出数据的粘结破裂损伤分析工具。

本项目读取 ZDEM 导出的 `all_*_ini.dat` 基准文件和 `all_*.dat` 演化文件，解析颗粒与粘结关系，计算全局或局部区域的粘结损伤指标，并提供 Qt 桌面界面、命令行批处理和 Docker/noVNC 浏览器运行环境。

## 功能概览

- 数据扫描：识别基准步 `all_*_ini.dat` 和后续演化步 `all_*.dat`。
- 数据解析：读取颗粒坐标、半径、颜色组别和粘结端点关系，并按配置过滤墙体颗粒。
- 全局损伤：输出累计断裂、新增断裂、损伤率、损伤增量和损伤增长率。
- ROI 分析：在 Qt 窗口中框选区域，计算局部颗粒与内部粘结损伤。
- 时序回放：按时间步展示颗粒变形过程。
- 运行方式：支持本地 Qt GUI、CLI 批处理、Docker Compose + noVNC 浏览器桌面。

## 数据约定

数据目录需要包含以下文件：

- `all_*_ini.dat`：基准文件。程序会按文件名中的数字步长排序，并选取最后一个基准文件。
- `all_*.dat`：演化文件。程序只处理步长大于基准步的文件。

解析器依赖 ZDEM 文件中的 `ball data` 和 `bond data` 区块：

- `ball data` 行默认读取 `id`、`x`、`y`、`radius`、`color`。
- `bond data` 行默认读取两个颗粒 ID 作为粘结端点。
- `wall` 相关区块会被跳过。
- 默认墙体颜色组别为 `1` 和 `5`，见 `core/config.py`。

## 项目结构

```text
.
├── main.py                         # GUI/CLI 入口
├── core/
│   ├── config.py                   # 物理参数、解析规则和 UI 参数
│   ├── parser.py                   # ZDEM 数据扫描与解析
│   └── calculator.py               # 粘结损伤计算与 CSV 输出
├── visualizer/
│   ├── main_window.py              # 主控 Qt 界面
│   ├── selection_view.py           # ROI 框选分析窗口
│   └── playback_view.py            # 时序回放窗口
├── docker/softcopyright/           # Docker/noVNC 与文档生成辅助环境
├── .devcontainer/                  # VS Code Dev Container 配置
├── scripts/check.ps1               # 轻量质量检查入口
├── requirements.txt                # Python 运行依赖
└── compose.yaml                    # Docker Compose 运行入口
```

`软件著作权申请资料/`、`outputs/`、`test data/`、`results/` 和日志文件属于生成物、交付材料或本地数据，默认不纳入版本控制。

## 本地安装

推荐 Python 3.9 及以上版本。

```powershell
python -m venv .venv
.\.venv\Scripts\Activate.ps1
python -m pip install --upgrade pip
pip install -r requirements.txt
```

Linux/macOS 环境中可按等价方式创建虚拟环境并安装依赖。

## 运行方式

### 1. Qt 主界面

```powershell
python main.py
```

主界面支持：

- 选择 ZDEM 数据目录；
- 扫描基准文件和演化文件；
- 生成全局损伤曲线和 CSV；
- 打开 ROI 分析窗口；
- 打开时序回放窗口；
- 查看结果目录。

### 2. CLI 批处理

CLI 模式需要显式添加 `--cli`。

```powershell
# 全局损伤时序分析，输出 damage_evolution.csv
python main.py --cli -d "D:\path\to\data" -m 0 -g ALL

# 打开指定步长的 ROI 分析窗口
python main.py --cli -d "D:\path\to\data" -m 1 -s 18000 -g ALL

# 打开时序回放窗口
python main.py --cli -d "D:\path\to\data" -m 2 -g ALL
```

常用参数：

- `--cli`：启用命令行模式；不加时默认进入 Qt 主界面。
- `-d, --data_dir`：ZDEM 数据目录。
- `-m, --mode`：运行模式，`0` 为全局损伤批处理，`1` 为 ROI 分析，`2` 为时序回放。
- `-g, --group`：颗粒颜色组别，默认 `ALL`。
- `-s, --step`：模式 `1` 使用的目标时间步。

### 3. Docker/noVNC

项目提供 Docker Compose 环境，可在容器中运行 Qt 程序，并通过浏览器访问 noVNC 桌面。

```powershell
docker compose up -d --build
```

启动后访问：

```text
http://localhost:18080/vnc.html
```

容器工作目录为 `/workspace`，当前项目目录会挂载到容器内。该环境适合没有本地 Qt 桌面依赖、希望隔离 Python/Qt 依赖，或需要通过浏览器操作桌面界面的场景。

当前 `compose.yaml` 还会挂载 `${USERPROFILE}/.codex/skills/...` 下的本机辅助工具目录。这是 Codex/Windows 交付环境假设，用于软著与专利材料生成；它不是核心损伤分析流程的必需条件。若本机没有这些目录，可先移除或调整对应 `volumes` 条目，再启动核心分析环境。

## 输出结果

全局损伤分析默认输出到数据目录：

```text
results/damage_evolution.csv
```

字段说明：

- `timestep`：时间步。
- `n_base`：基准粘结数。
- `n_alive`：当前仍存活的基准粘结数。
- `n_broken`：累计断裂粘结数。
- `newly_broken`：相邻时间步新增断裂粘结数。
- `damage_rate`：累计损伤率。
- `damage_delta`：相邻时间步损伤增量。
- `damage_velocity`：按时间步间隔归一化的损伤增长率。
- `is_peak_velocity`：是否为损伤增长率峰值时间步。

ROI 分析会在数据目录下输出：

```text
roi_report_step_<timestep>.csv
```

程序运行日志默认写入项目根目录：

```text
zdem_analysis.log
```

## 配置

主要配置集中在 `core/config.py`：

- `WALL_COLORS`：墙体或非样本颗粒颜色组别，默认 `{"1", "5"}`。
- `SAMPLE_COLORS`：样本主体颜色参考集合。
- `COORD_OUTLIER_THRESHOLD`：坐标异常值过滤阈值。
- `CHAMBER_WIDTH` / `CHAMBER_HEIGHT`：可视化物理空间边界。
- `WINDOW_WIDTH` / `WINDOW_HEIGHT`：ROI 和回放窗口尺寸。

如需适配新的 ZDEM 数据格式，优先检查 `core/parser.py` 中的列读取逻辑，而不是直接修改损伤计算模块。

## 质量检查

快速检查当前代码是否可导入、可编译：

```powershell
powershell -ExecutionPolicy Bypass -File scripts/check.ps1
```

等价的最小命令：

```powershell
python -m compileall -q main.py core visualizer
python -c "import numpy, pyqtgraph; from PyQt5 import QtCore; from core.parser import scan_directory; from core.calculator import compute_damage_series; print('OK')"
```

GitHub Actions 会在推送和 Pull Request 中运行基础编译与核心模块导入检查。

## 常见问题

**启动 GUI 报 Qt 平台插件错误**

本地系统缺少 Qt 图形依赖时，优先使用 Docker/noVNC 方式运行。

**扫描不到数据**

确认数据目录中存在 `all_*_ini.dat`，并且演化文件命名为 `all_*.dat`。演化文件的数字步长需要大于基准文件步长。

**损伤率始终为 0**

确认 `bond data` 区块被正确解析，并检查 `WALL_COLORS`、`target_group` 是否过滤掉了需要分析的颗粒或粘结。

**结果文件没有出现在项目根目录**

全局结果默认写入所选数据目录的 `results/` 子目录，不写入项目根目录。

## ZDEM Tool Family

Related open-source tools in the same ZDEM / DEM workflow (same author):

| Repo | Role |
|------|------|
| [ZDEM_ParticleTracker](https://github.com/Phoenix0531-sudo/ZDEM_ParticleTracker) | VisPy particle tracking desktop app (true-radius discs, permanent IDs) |
| [ZDEM_Archiver](https://github.com/Phoenix0531-sudo/ZDEM_Archiver) | Safe purge of timestep dumps while keeping reproducible sources |
| [ZDEM_Area_Conservation](https://github.com/Phoenix0531-sudo/ZDEM_Area_Conservation) | Delaunay coverage area vs load step |
| [ZDEM_Bond_Fracture](https://github.com/Phoenix0531-sudo/ZDEM_Bond_Fracture) | Bond damage / fracture time series + ROI |
| [ZDEM_Damage_Thresholds](https://github.com/Phoenix0531-sudo/ZDEM_Damage_Thresholds) | Damage evolution and crack thresholds |
| [ZDEM_DFN](https://github.com/Phoenix0531-sudo/ZDEM_DFN) | Discrete fracture network generation |
| [ZDEM_Model_Editor](https://github.com/Phoenix0531-sudo/ZDEM_Model_Editor) | tkinter + matplotlib model file editor |
| [ZDEM_Salt_Kinematics](https://github.com/Phoenix0531-sudo/ZDEM_Salt_Kinematics) | Salt kinematics automation for ZDEM outputs |
| [ZDEM3D_WEB](https://github.com/Phoenix0531-sudo/ZDEM3D_WEB) | 3D web CAE front (VTK + Django/React) |

Typical pipeline: **Model_Editor / DFN → ZDEM run → Archiver (disk) → ParticleTracker / Bond / Area / Salt / Damage (analysis)**.

## 许可证

本仓库采用专有软件许可。未获得授权前，不授予复制、分发、再许可或公开发布权限。详见 `LICENSE`。

## License

[MIT](LICENSE) — free for commercial use with attribution.
