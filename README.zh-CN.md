# ZDEM Bond Fracture

**ZDEM 粘结损伤时间序列 + 桌面 / CLI**

[English](README.md) | [中文](README.zh-CN.md)

![CI](https://github.com/Phoenix0531-sudo/ZDEM_Bond_Fracture/actions/workflows/ci.yml/badge.svg)
![License: MIT](https://img.shields.io/badge/License-MIT-blue.svg)

从 ZDEM 结果分析**粘结破裂 / 损伤**演化：扫描目录、解析基准与时步、计算损伤序列、导出 CSV，并在 Qt 界面查看（服务器批处理保留 CLI）。

## 为什么做这个

粘结级损伤很难从原始 dump 肉眼判断。本工具把帧目录变成损伤曲线与可选可视化。

## 功能

- 目录扫描与时步解析（`core/parser.py`）  
- 损伤序列与 CSV（`core/calculator.py`）  
- 默认 **Qt GUI**；`--cli` 无界面批处理  
- 控制台 + 文件日志  

## 安装

```bash
git clone https://github.com/Phoenix0531-sudo/ZDEM_Bond_Fracture.git
cd ZDEM_Bond_Fracture
pip install -r requirements.txt
```

## 使用

```bash
python main.py              # GUI
python main.py --cli ...    # 批处理，见 --help
```

## 目录结构

```
main.py
core/
visualizer/
tests/
```

## 相关 ZDEM 工具

| 仓库 | 作用 |
|------|------|
| [ZDEM_ParticleTracker](https://github.com/Phoenix0531-sudo/ZDEM_ParticleTracker) | 交互式颗粒追踪 + VisPy 真实半径渲染 |
| [ZDEM_Salt_Kinematics](https://github.com/Phoenix0531-sudo/ZDEM_Salt_Kinematics) | 盐体几何/运动学提取与出图 |
| [ZDEM_Area_Conservation](https://github.com/Phoenix0531-sudo/ZDEM_Area_Conservation) | 面积守恒 / 三角网格分析 |
| [ZDEM_Bond_Fracture](https://github.com/Phoenix0531-sudo/ZDEM_Bond_Fracture) | 粘结损伤序列 + 桌面/CLI |
| [ZDEM_Damage_Thresholds](https://github.com/Phoenix0531-sudo/ZDEM_Damage_Thresholds) | 损伤阈值与应变–能量图 |
| [ZDEM_DFN](https://github.com/Phoenix0531-sudo/ZDEM_DFN) | ZDEM 离散裂隙网络生成 |
| [ZDEM_Model_Editor](https://github.com/Phoenix0531-sudo/ZDEM_Model_Editor) | 模型文件可视化编辑 |
| [ZDEM_Archiver](https://github.com/Phoenix0531-sudo/ZDEM_Archiver) | 大体量模拟结果归档清理 |
| [ZDEM3D_WEB](https://github.com/Phoenix0531-sudo/ZDEM3D_WEB) | CAE 云端界面（Django + React + VTK.js） |
## 许可证

MIT。可在署名前提下商用。见 [LICENSE](LICENSE)。
