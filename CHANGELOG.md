# Changelog

本文件记录面向交付和维护的主要变更。

## Unreleased

- 规范化项目 README、许可证、贡献说明和质量检查入口。
- 补充 GitHub Actions 基础检查流程。
- 收紧 `.gitignore` 和 `.dockerignore` 中的本地生成物规则。

## 2026-05-14

- 生成软件著作权申请正式资料。
- 修正代码材料范围，正式代码材料仅包含 Python 程序本体，不包含 Docker/Compose 辅助文件。

## 2026-05-13

- 新增 Qt 主界面，默认通过 `python main.py` 启动。
- 保留 `--cli` 批处理入口，支持全局损伤分析、ROI 分析和时序回放。
- 全局损伤 CSV 增加新增断裂、损伤增量、损伤增长率和峰值突变标记。
- 补充 Docker Compose + noVNC 环境，用于在浏览器中运行 Qt 界面。
