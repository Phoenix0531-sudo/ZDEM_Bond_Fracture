# Contributing

本项目以稳定交付和可复现分析为优先目标。修改前请先确认变更是否直接服务于 ZDEM 数据解析、损伤计算、可视化或交付文档。

## 开发环境

```powershell
python -m venv .venv
.\.venv\Scripts\Activate.ps1
python -m pip install --upgrade pip
pip install -r requirements.txt
```

也可以使用 Docker/noVNC 环境：

```powershell
docker compose up -d --build
```

## 修改原则

- 不重构无关代码。
- 不把本地数据、日志、生成物或交付材料提交到仓库。
- 修改解析逻辑前，先确认 ZDEM 文件格式和列含义。
- 修改损伤计算前，说明公式变化以及对 CSV 字段的影响。
- 修改 UI 时，保持主界面、ROI 分析和回放窗口的现有使用路径可用。

## 提交前检查

```powershell
powershell -ExecutionPolicy Bypass -File scripts/check.ps1
```

至少应通过：

```powershell
python -m compileall -q main.py core visualizer
python -c "from core.parser import scan_directory; from core.calculator import compute_damage_series; print('OK')"
```

如本地有可公开使用的样例数据，再额外验证：

```powershell
python main.py --cli -d "<data_dir>" -m 0 -g ALL
```

## 数据与材料边界

以下内容默认不提交：

- `test data/`
- `outputs/`
- `results/`
- `软件著作权申请资料/`
- `zdem_analysis.log`
- `.codex_review_tmp/`

如果确实需要提交样例数据，请先脱敏并说明数据来源、规模和预期输出。
