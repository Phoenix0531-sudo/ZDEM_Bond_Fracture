# ZDEM Bond Fracture

**Bond damage series analysis and visualization for ZDEM bonded packs.**

[English](README.md) | [中文](README.zh-CN.md)

[Download Windows x64 · standalone EXE](https://github.com/Phoenix0531-sudo/ZDEM_Bond_Fracture/releases/latest/download/ZDEM-Bond-Fracture-Windows-x64.exe)

[![CI](https://github.com/Phoenix0531-sudo/ZDEM_Bond_Fracture/actions/workflows/ci.yml/badge.svg)](https://github.com/Phoenix0531-sudo/ZDEM_Bond_Fracture/actions/workflows/ci.yml)
[![License](https://img.shields.io/badge/License-MIT-blue.svg)](LICENSE)

Post-process **broken-bond / damage evolution** from ZDEM-style outputs. Split into analysis `core/` and interactive or batch `visualizer/`, with optional `docker/` packaging for soft-copyright style distribution.

## Preview

![ZDEM Bond Fracture](docs/screenshots/desktop-p40.png)

## Features

- **Mode 0 · Batch**: full-series solve over a data directory, emitting `results/damage_evolution.csv` (alive/broken bond counts, damage velocity with peak flags).
- **Mode 1 · ROI interaction**: single-step bond-topology comparison for a chosen timestep (PyQtGraph selection window).
- **Mode 2 · Playback**: animated replay of the full damage evolution.
- Bare `python main.py` launches the Qt desktop app; `--cli` serves server-side batch runs.

## Data format

Drop ZDEM bond exports into a directory: `all_<step>_ini.dat` is the baseline (largest step wins) and `all_<step>.dat` are process steps. Each file must contain `... ball data` (columns: index id x y radius color) and `... bond data` (columns: id1 id2) sections. With no color filter, all colors in the particle table are included. Separate wall tables are skipped.

## Install / run

```bash
pip install -r requirements.txt
python main.py                       # Qt desktop app
python main.py --cli -d <data_dir> -m 0    # batch -> damage_evolution.csv
python main.py --cli -d <data_dir> -m 2    # playback view
pytest tests/
```

On Windows, extract the distribution ZIP, double-click `ZDEM-Bond-Fracture.exe`, then choose 「打开示例」 to open the built-in example. Choose 「打开文件夹」 to analyze your own data. To build the ZIP locally, run `uv sync --frozen --extra dev --python 3.12`, `uv pip install pyinstaller`, and `pwsh -File scripts/build-windows.ps1`.

Tests cover bond-endpoint mapping, line packing, directory scanning, and an end-to-end batch pipeline (synthetic dataset -> CLI mode 0 -> CSV value assertions).

Complements [ZDEM Damage Thresholds](https://github.com/Phoenix0531-sudo/ZDEM_Damage_Thresholds) (threshold/energy curves) and ParticleTracker (geometry picking).

## License

MIT. See [LICENSE](LICENSE).
