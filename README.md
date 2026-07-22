# ZDEM Bond Fracture

**Bond damage series analysis and visualization for ZDEM bonded packs.**

[English](README.md) | [中文](README.zh-CN.md)

[![CI](https://github.com/Phoenix0531-sudo/ZDEM_Bond_Fracture/actions/workflows/ci.yml/badge.svg)](https://github.com/Phoenix0531-sudo/ZDEM_Bond_Fracture/actions/workflows/ci.yml)
[![License](https://img.shields.io/badge/License-MIT-blue.svg)](LICENSE)

Post-process **broken-bond / damage evolution** from ZDEM-style outputs. Split into analysis `core/` and interactive or batch `visualizer/`, with optional `docker/` packaging for soft-copyright style distribution.

## Preview

![ZDEM Bond Fracture](docs/screenshots/preview.png)

## Layout

```
core/          # damage series analytics
visualizer/    # plotting / UI helpers
docker/        # packaging
scripts/ tests/
```

## Install / run

```bash
git clone https://github.com/Phoenix0531-sudo/ZDEM_Bond_Fracture.git
cd ZDEM_Bond_Fracture
pip install -r requirements.txt
# see core/ and visualizer/ entry modules
pytest tests/
```

Complements [ZDEM Damage Thresholds](https://github.com/Phoenix0531-sudo/ZDEM_Damage_Thresholds) (threshold/energy curves) and ParticleTracker (geometry picking).

## License

MIT. See [LICENSE](LICENSE).
