# ZDEM Bond Fracture

**ZDEM 粘结断裂损伤序列分析与可视化。**

[English](README.md) | [中文](README.zh-CN.md)

[![CI](https://github.com/Phoenix0531-sudo/ZDEM_Bond_Fracture/actions/workflows/ci.yml/badge.svg)](https://github.com/Phoenix0531-sudo/ZDEM_Bond_Fracture/actions/workflows/ci.yml)
[![License](https://img.shields.io/badge/License-MIT-blue.svg)](LICENSE)

`core/` 分析 + `visualizer/` 可视化，可选 `docker/` 打包。与 Damage Thresholds、ParticleTracker 互补。

![ZDEM Bond Fracture](docs/screenshots/preview.png)

## 功能

- **模式 0 · 批处理**：扫描数据目录全量演化解算，输出 `results/damage_evolution.csv`（粘结存活/断裂数、损伤速度及峰值标记）。
- **模式 1 · ROI 交互分析**：指定分析步，单步粘结拓扑对比（PyQtGraph 选窗）。
- **模式 2 · 物理回放**：全序列损伤演化动画回放。
- 默认无参数启动 Qt 桌面主界面；`--cli` 走命令行，适合服务器批处理。

## 数据格式

目录内放置 ZDEM 导出的粘结文件：`all_<步长>_ini.dat` 为基准（取步长最大者），`all_<步长>.dat` 为过程步；文件内需含 `... ball data`（列：index id x y radius color）与 `... bond data`（列：id1 id2）区块，颜色 `1`/`5` 视为墙体自动剔除。

## 使用

```bash
pip install -r requirements.txt
python main.py                 # Qt 桌面界面
python main.py --cli -d <数据目录> -m 0    # 批处理 → damage_evolution.csv
python main.py --cli -d <数据目录> -m 2    # 回放视图
pytest tests/
```

测试覆盖粘结端点映射、线段打包、目录扫描与端到端批处理管线（合成数据集 → CLI 模式 0 → CSV 数值断言）。

## 许可证

MIT。详见 [LICENSE](LICENSE)。
