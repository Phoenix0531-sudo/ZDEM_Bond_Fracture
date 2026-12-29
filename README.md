<p align="center"><img src="docs/brand/banner.png" width="100%" alt="ZDEM Bond Fracture: global damage, regional analysis and particle replay"></p>

<p align="center"><a href="README.zh-CN.md">简体中文</a> · <a href="docs/p40.md">Worked example</a> · <a href="https://github.com/Phoenix0531-sudo/ZDEM_Bond_Fracture/releases/latest">Windows download</a></p>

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

ZDEM Bond Fracture turns particle coordinates and bond endpoints from ZDEM exports into global damage curves, location-specific counts, and CSV reports. Follow bond loss through a loading sequence, then inspect the same timestep in the particle view or select a region for a local calculation.

## Analysis workflow

[![Global damage curve and timestep table. Click for full resolution.](docs/screenshots/desktop-p40.png)](docs/screenshots/desktop-p40.png)

**Global analysis.** Use the damage curve to locate periods of rapid bond loss. The timestep table reports surviving, missing, and newly missing baseline bonds at each snapshot.

| Regional analysis | Particle replay |
| :--: | :--: |
| <a href="docs/screenshots/p40-region.png"><img src="docs/screenshots/p40-region.png" width="370" alt="Inspect the selected lower yellow and green layers at full resolution"></a> | <a href="docs/screenshots/p40-replay.gif"><img src="docs/screenshots/p40-replay.gif" width="370" alt="Particle motion through successive snapshots in the original colors"></a> |
| Select particles at a timestep to measure local bond damage. The blue rectangle encloses part of the lower yellow and green layers. | Replay uses ZDEM’s particle colors. Pause or step frame by frame to compare the deformation and bond counts. |

Recompute the global and selected-region damage from the bundled data with `uv run python -m examples.p40_region`. The [worked case study](docs/p40.md) gives the region bounds, counting rules and expected output.

During replay, drag to select and pause. **跟踪颗粒** follows the selected IDs through deformation, retaining the initial denominator even if particles disappear. **固定空间** recalculates membership inside the same rectangle each frame. Exported wall segments are drawn in their current positions. The desktop analysis retains the selected snapshots in memory for replay; longer sequences need more RAM.

## Run an analysis

**Windows desktop.** Download `ZDEM-Bond-Fracture-Windows-x64.exe` from [Releases](https://github.com/Phoenix0531-sudo/ZDEM_Bond_Fracture/releases/latest) and double-click it. Choose **打开示例** (Open example) to explore the bundled dataset or **打开文件夹** (Open folder) to select your own ZDEM export directory.

**Command line.** Create the Python environment and run the batch report.

```bash
uv sync --frozen
uv run python main.py --cli -d /path/to/zdem-exports -m 0
```

The report is written to `results/damage_evolution.csv` within the data folder. Use mode `1` with `-s STEP` for regional analysis, mode `2` for replay, and `-g COLOR` to restrict the analysis to one particle color. Running `uv run python main.py` opens the desktop application.

## Data and interpretation

| Input | Filename and fields |
| --- | --- |
| Baseline | `all_<step>_ini.dat`. The app selects the last initialization before the first process-only snapshot, skipping empty references. Use **时间范围** (Time range) or `--baseline-step STEP` to override it. |
| Process snapshots | `all_<step>.dat` for timesteps after the baseline. Set inclusive bounds with **时间范围** or `--start-step` and `--end-step`. The first displayed frame retains its change from the preceding snapshot. |
| Particle table | `ball data` with `index id x y radius color`. |
| Bond table | `bond data` with endpoint IDs `id1 id2`. |

Bonds are undirected. Global damage is the fraction of baseline bonds absent from the current snapshot. Regional damage uses baseline bonds whose two endpoints are among the particles selected at the current timestep. See the [case study](docs/p40.md) for equations and interpretation.

## Reproduce and cite

The [Windows distribution workflow](.github/workflows/windows-distribution.yml) runs the bundled example through both packaged executables. Manual runs produce verified downloads. A new version tag creates a draft release with those same files and their SHA-256 checksums.

Run `uv sync --frozen --extra dev` followed by `uv run pytest -q`. Tests cover the bundled example counts, color filtering, desktop replay, report persistence, and the CLI export. To build both Windows artifacts, install PyInstaller in the environment and run `pwsh -File scripts/build-windows.ps1`.

For a methods section, cite **ZDEM Bond Fracture, version 0.2.0**, the [versioned release](https://github.com/Phoenix0531-sudo/ZDEM_Bond_Fracture/releases/tag/v0.2.0), your ZDEM export source, baseline timestep, and any color filter or region bounds used. Source code is licensed under [MIT](LICENSE).
