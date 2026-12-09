# ZDEM Bond Fracture

**ZDEM 粘结断裂损伤序列分析与可视化。**

[English](README.md) | [中文](README.zh-CN.md)

[下载 Windows x64 单文件版](https://github.com/Phoenix0531-sudo/ZDEM_Bond_Fracture/releases/latest/download/ZDEM-Bond-Fracture-Windows-x64.exe)

[![CI](https://github.com/Phoenix0531-sudo/ZDEM_Bond_Fracture/actions/workflows/ci.yml/badge.svg)](https://github.com/Phoenix0531-sudo/ZDEM_Bond_Fracture/actions/workflows/ci.yml)
[![License](https://img.shields.io/badge/License-MIT-blue.svg)](LICENSE)

`core/` 分析 + `visualizer/` 可视化，可选 `docker/` 打包。与 Damage Thresholds、ParticleTracker 互补。

![ZDEM Bond Fracture](docs/screenshots/desktop-p40.png)

## 第一次使用

Windows 用户解压分发包后，双击 `ZDEM-Bond-Fracture.exe`，再点「打开示例」。有自己的数据时，点「打开文件夹」。软件会显示损伤曲线和明细，可以框选区域、导出 CSV 或点「回放」自动播放。颜色编号筛选在主窗口右上角，默认分析全部样本颗粒。

### 内置算例：双轴加载 P40

来自 `2.0ms/bond-control-candidate/P40/data` 的 ZDEM 导出。以 10000 步为基准，保留 10800 至 18000 步的全部 10 个过程帧。按软件默认规则统计，最后一步有 1,682 条初始粘结断裂，损伤率为 37.70%。内置压缩包只存储颗粒几何、颜色和粘结端点，保留原始数值。点击「打开示例」时才解压到临时目录。

## 功能

- **模式 0 · 批处理**：扫描数据目录全量演化解算，输出 `results/damage_evolution.csv`（粘结存活/断裂数、损伤速度及峰值标记）。
- **模式 1 · ROI 交互分析**：指定分析步，单步粘结拓扑对比（PyQtGraph 选窗）。
- **模式 2 · 物理回放**：全序列损伤演化动画回放。
- 默认无参数启动 Qt 桌面主界面；`--cli` 走命令行，适合服务器批处理。

## 数据格式

目录内放置 ZDEM 导出的粘结文件：`all_<步长>_ini.dat` 为基准（取步长最大者），`all_<步长>.dat` 为过程步；文件内需含 `... ball data`（列：index id x y radius color）与 `... bond data`（列：id1 id2）区块。留空会处理 `ball data` 中的全部颜色。独立的墙体区块不参与计算。损伤率是当前时间步缺失的初始粘结占比。若初始粘结在后续文件中重新出现，损伤率可以下降。

## 使用

```bash
pip install -r requirements.txt
python main.py                 # Qt 桌面界面
python main.py --cli -d <数据目录> -m 0    # 批处理 → damage_evolution.csv
python main.py --cli -d <数据目录> -m 2    # 回放视图
pytest tests/
```

测试覆盖粘结端点映射、线段打包、目录扫描与端到端批处理管线（合成数据集 → CLI 模式 0 → CSV 数值断言）。

## 构建 Windows 分发包

在 Windows 上运行 `uv sync --frozen --extra dev --python 3.12`、`uv pip install pyinstaller`，然后执行 `pwsh -File scripts/build-windows.ps1`。`dist/` 会生成可直接运行的单文件 EXE，以及解压后运行的 ZIP。

## 计算口径与技术取舍

- 全局报告逐帧读取文件，只保留统计结果。曲线、表格和回放共用这份结果。播放时按需读取颗粒坐标，最多缓存 4 帧。大帧首次读取时仍可能拖慢播放。
- 选区按当前时间步的颗粒位置框选，只有两个端点都在选区内的初始粘结才计入分母。建好邻接索引后，每次拖动只查询选中的颗粒。缺少端点的初始粘结仍计入全局损伤。
- 全局「新增断裂」比较前后两帧消失的初始粘结；「损伤速度」是正向净损伤变化除以时间步差。第一帧速度记为零，没有正增长时不标记峰值。只有快照时，无法恢复两帧之间发生后又消失的变化。
- 批处理的主要成本是文本解析。若真实长序列的性能仍不足，优先用实际导出文件测试读取和渲染，再评估二进制中间格式或后台预读。当前桌面程序和命令行可共用同一套统计，无需引入服务或数据库。

## 许可证

MIT。详见 [LICENSE](LICENSE)。
