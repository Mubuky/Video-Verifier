<div align="center">

# Video-Verifier

**强化学习真的能激励视频生成推理吗？**

<a href="https://www.mubuky.com/Video-Verifier/"><img src="https://img.shields.io/badge/Project-Page-1B3A5C.svg" alt="Project Page"></a>
<a href="AGENTS.md"><img src="https://img.shields.io/badge/For%20AI%20Agents-AGENTS.md-0f766e.svg" alt="Agent Guide"></a>
<a href="LICENSE"><img src="https://img.shields.io/badge/License-Apache%202.0-green.svg" alt="License"></a>
<a href="https://www.python.org/"><img src="https://img.shields.io/badge/Python-3.10+-blue.svg" alt="Python 3.10+"></a>

[English](README.md) | 中文 | [🤖 面向 Agent 的配置指南 (`AGENTS.md`)](AGENTS.md)

</div>

> **使用 AI 编程助手自动配置或复现？** 直接让 Agent 阅读 **[`AGENTS.md`](AGENTS.md)**，内含确定性安装命令、模型切换规范、JSON Schema 与排错清单。

## 简介

**Video-Verifier**（Python 包名 `agentveri`）是模型无关的视频生成推理智能体验证框架。它不依赖脆弱的逐任务规则代码，也不局限于固定抽帧的单轮 VLM 裁判，而是将**“检查什么（what to check）”**与**“去哪里看（where to look）”**解耦：

1. **离线学习可复用验证技能（Learning Reusable Skills）：** 观察训练演示与静止探针视频，提炼可证伪的视觉判据，组织为冻结的层次**技能树（Skill Tree）**（任务域 → 叶节点）。
2. **在线自主抽帧检查（Deciding Where to Look）：** 在隔离沙箱中由工具型 VLM 选取匹配技能，通过 `observe.py` 与 Python/OpenCV 调帧放大并输出可审计的结构化判定（或二值 `0/1` RL 奖励）。

<div align="center">
  <img src="assets/overview.png" width="100%" alt="Video-Verifier 总览与核心结果" />
</div>

## 快速开始

### 1. 安装

```bash
pip install -e .
```

内置参考 **[Codex CLI](https://github.com/openai/codex)** 执行器 `CodexHarness`，支持**任意具备工具调用能力的 VLM**（OpenAI、本地 vLLM/SGLang 或兼容 Responses/Chat API 的任意模型服务）：

```bash
export VIDEO_VERIFIER_MODEL="<your-model>"                   # 如 gpt-5, Qwen3.8-27B
export VIDEO_VERIFIER_BASE_URL="http://127.0.0.1:8000/v1"    # 使用 OpenAI 官方接口时可留空
```

### 2. 命令行验证

仓库内置 VBVR-Pro 50 族冻结验证技能树（**9 任务域、37 叶节点**）：[`examples/vbvr-pro/frozen_tree`](examples/vbvr-pro/frozen_tree)。

```bash
video-verifier validate-tree examples/vbvr-pro/frozen_tree

video-verifier verify \
  --video path/to/candidate.mp4 \
  --prompt "Move the yellow dot to the red target along the shortest path without touching obstacles." \
  --tree examples/vbvr-pro/frozen_tree
```

*（同时提供 `video-verifier` 与 `agentveri` 两个命令行入口。）*

### 3. Python API

```python
from pathlib import Path
from agentveri import CodexConfig, CodexHarness, VideoVerifier

harness = CodexHarness(CodexConfig(model="<your-model>", base_url="http://127.0.0.1:8000/v1"))
verifier = VideoVerifier(harness, tree=Path("examples/vbvr-pro/frozen_tree"), binary=True)

result = verifier.verify(
    Path("path/to/candidate.mp4"),
    "Move every colored shape straight onto its matching star and hold still.",
)
print(result.judgment, result.reward, result.evidence)
```

如需接入其他智能体运行时，只需实现单方法协议 [`Harness`](src/agentveri/harness/base.py)。

<div align="center">
  <img src="assets/pipeline.png" width="96%" alt="Video-Verifier 两阶段验证流程" />
</div>

## 核心实验结果

| 评测基准 / 实验设置 | 指标 | 基线 | **Video-Verifier** |
| :--- | :--- | :---: | :---: |
| **VBVR-Pro（500 条 SFT 视频）** | 验证准确率 | 86.2% *(规则)* / 89.0% *(VLM 32帧)* | **96.6%** *(OOD 98.0%)* |
| **VideoThinkBench（100 条 Sora-2，零样本）** | 完整视频准确率 | 83.0% *(官方末帧评测)* | **93.0%** *(+10.0 pp)* |
| **闭环 RL 外推（`G-5`，仅 $N=2$ 训练）** | 放置准确率（$N=2,3,4$） | 25.0% *(Rule-based RL)* | **66.7%** *(+41.7 pp)* |
| **零样本组合 RL（`G-25`，144 视频盲评）** | 未见组合通过率 | 16.7% *(RL 前)* | **33.3%** *(2.0×，0 遗忘)* |
| **多米诺物理控制（`O-24`，495 视频双盲）** | 任务通过率 | 22.2% *(Rule-based RL)* | **86.7%** *(+64.4 pp)* |

## 示例与文档

- **[`examples/vbvr-pro/`](examples/vbvr-pro/README.md)** — VBVR-Pro 50 族冻结技能树、`quickstart.py` 与批量评测示例清单。
- **[`AGENTS.md`](AGENTS.md)** — 面向 AI Agent 的自动配置、建树与排错说明。

## 开源协议

基于 [Apache License 2.0](LICENSE) 开源。
