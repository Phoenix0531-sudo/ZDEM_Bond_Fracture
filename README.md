# ZDEM Bond Fracture

**Bond damage time series + desktop / CLI for ZDEM**

[English](README.md) | [中文](README.zh-CN.md)

![CI](https://github.com/Phoenix0531-sudo/ZDEM_Bond_Fracture/actions/workflows/ci.yml/badge.svg)
![License: MIT](https://img.shields.io/badge/License-MIT-blue.svg)

Analyze **bond fracture / damage** evolution from ZDEM outputs: scan directories, parse baseline and timesteps, compute damage series, export CSV, and inspect in a Qt desktop UI (CLI retained for batch servers).

## Why this exists

Bond-level damage is hard to eyeball from raw dumps. This tool turns directories of frames into damage curves and optional visualization.

## Features

- Directory scan + timestep parse (`core/parser.py`)
- Damage series computation + CSV export (`core/calculator.py`)
- Default **Qt GUI**; `--cli` for headless batch
- Logging to console and file

## Install

```bash
git clone https://github.com/Phoenix0531-sudo/ZDEM_Bond_Fracture.git
cd ZDEM_Bond_Fracture
pip install -r requirements.txt
```

## Usage

```bash
python main.py              # GUI
python main.py --cli ...    # batch flags per --help
```

## Project layout

```
main.py
core/                 # parser, calculator
visualizer/
tests/
```

## Related ZDEM tools

| Repo | Role |
|------|------|
| [ZDEM_ParticleTracker](https://github.com/Phoenix0531-sudo/ZDEM_ParticleTracker) | Interactive particle tracking + VisPy true-radius render |
| [ZDEM_Salt_Kinematics](https://github.com/Phoenix0531-sudo/ZDEM_Salt_Kinematics) | Salt geometry / kinematics extraction & plots |
| [ZDEM_Area_Conservation](https://github.com/Phoenix0531-sudo/ZDEM_Area_Conservation) | Area-conservation / triangulation analysis |
| [ZDEM_Bond_Fracture](https://github.com/Phoenix0531-sudo/ZDEM_Bond_Fracture) | Bond damage series + desktop / CLI |
| [ZDEM_Damage_Thresholds](https://github.com/Phoenix0531-sudo/ZDEM_Damage_Thresholds) | Damage thresholds & strain–energy plots |
| [ZDEM_DFN](https://github.com/Phoenix0531-sudo/ZDEM_DFN) | Discrete fracture network generator for ZDEM |
| [ZDEM_Model_Editor](https://github.com/Phoenix0531-sudo/ZDEM_Model_Editor) | Model file visual editor |
| [ZDEM_Archiver](https://github.com/Phoenix0531-sudo/ZDEM_Archiver) | Purge / archive bulky simulation dumps |
| [ZDEM3D_WEB](https://github.com/Phoenix0531-sudo/ZDEM3D_WEB) | CAE cloud UI (Django + React + VTK.js) |
## License

MIT. Free for commercial use with attribution. See [LICENSE](LICENSE).
