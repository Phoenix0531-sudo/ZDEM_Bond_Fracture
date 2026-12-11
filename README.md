<p align="center"><img src="docs/brand/bond-fracture.svg" width="92" height="92" alt="ZDEM Bond Fracture logo"></p>
<h1 align="center">ZDEM Bond Fracture</h1>
<p align="center">Measure bond damage across discrete-element simulation snapshots.</p>

[![P40 at step 18,000. Global bond damage 37.70%; selected upper layers 40.59%. Open the worked example.](docs/screenshots/p40-hero.png)](docs/p40.md)

<p align="center"><a href="README.zh-CN.md">简体中文</a> · <a href="docs/p40.md">P40 case study</a> · <a href="https://github.com/Phoenix0531-sudo/ZDEM_Bond_Fracture/releases/latest">Windows download</a></p>

[![Windows x64](https://img.shields.io/badge/Windows-x64-315677)](https://github.com/Phoenix0531-sudo/ZDEM_Bond_Fracture/releases/latest)
[![Python 3.10+](https://img.shields.io/badge/Python-3.10%2B-3776AB?logo=python&logoColor=white)](pyproject.toml)
[![License: MIT](https://img.shields.io/badge/license-MIT-397764)](LICENSE)

ZDEM Bond Fracture turns particle coordinates and bond endpoints from ZDEM exports into global damage curves, location-specific counts, and CSV reports. Follow bond loss through a loading sequence, then inspect the same timestep in the particle view or select a region for a local calculation.

## P40 biaxial loading

[![P40 desktop damage curve and timestep table. Click for full resolution.](docs/screenshots/desktop-p40.png)](docs/screenshots/desktop-p40.png)

**Global analysis.** At timestep 18,000, 1,682 of 4,461 baseline bonds are absent (**37.70%**). The desktop view shows the damage series and the number of newly missing baseline bonds at each sampled step.

| Regional analysis | Particle replay |
| :--: | :--: |
| <a href="docs/screenshots/p40-region.png"><img src="docs/screenshots/p40-region.png" width="370" alt="Inspect the selected upper layers at full resolution"></a> | <a href="docs/screenshots/p40-replay.gif"><img src="docs/screenshots/p40-replay.gif" width="370" alt="Ten exported P40 frames from step 10,800 through 18,000"></a> |
| The rectangle contains **626 particles**. Of **1,483 baseline bonds** with both endpoints in the selection, **602 are absent (40.59%)**. | Replay uses ZDEM’s particle colors. Pause or step frame by frame to compare the deformation and bond counts. |

Recompute both percentages from the bundled data with `uv run python -m examples.p40_region`. The [worked case study](docs/p40.md) gives the region bounds, counting rules and expected output.

## Run an analysis

**Windows desktop.** Download `ZDEM-Bond-Fracture-Windows-x64.exe` from [Releases](https://github.com/Phoenix0531-sudo/ZDEM_Bond_Fracture/releases/latest) and double-click it. Choose **打开示例** (Open example) to load P40 or **打开文件夹** (Open folder) to select your own ZDEM export directory.

**Command line.** Create the Python environment and run the batch report.

```bash
uv sync --frozen
uv run python main.py --cli -d /path/to/zdem-exports -m 0
```

The report is written to `results/damage_evolution.csv` within the data folder. Use mode `1` with `-s STEP` for regional analysis, mode `2` for replay, and `-g COLOR` to restrict the analysis to one particle color. Running `uv run python main.py` opens the desktop application.

## Data and interpretation

| Input | Filename and fields |
| --- | --- |
| Baseline | `all_<step>_ini.dat`. The largest baseline timestep is used. |
| Process snapshots | `all_<step>.dat` for timesteps after the baseline. |
| Particle table | `ball data` with `index id x y radius color`. |
| Bond table | `bond data` with endpoint IDs `id1 id2`. |

Bonds are undirected. Global damage is the fraction of baseline bonds absent from the current snapshot. Regional damage uses baseline bonds whose two endpoints are among the particles selected at the current timestep. See the [case study](docs/p40.md) for equations and interpretation.

## Reproduce and cite

Run `uv sync --frozen --extra dev` followed by `uv run pytest -q`. Tests cover the bundled P40 counts, color filtering, desktop replay, report persistence, and the CLI export. To build both Windows artifacts, install PyInstaller in the environment and run `pwsh -File scripts/build-windows.ps1`.

For a methods section, cite **ZDEM Bond Fracture, version 0.1.0**, the [versioned release](https://github.com/Phoenix0531-sudo/ZDEM_Bond_Fracture/releases/tag/v0.1.0), your ZDEM export source, baseline timestep, and any color filter or region bounds used. Source code is licensed under [MIT](LICENSE).
