<div align="center">

# Video-Verifier

**Does Reinforcement Learning Really Incentivize Video Generation Reasoning?**

<a href="https://www.mubuky.com/Video-Verifier/"><img src="https://img.shields.io/badge/Project-Page-1B3A5C.svg" alt="Project Page"></a>
<a href="AGENTS.md"><img src="https://img.shields.io/badge/For%20AI%20Agents-AGENTS.md-0f766e.svg" alt="Agent Guide"></a>
<a href="LICENSE"><img src="https://img.shields.io/badge/License-Apache%202.0-green.svg" alt="License"></a>
<a href="https://www.python.org/"><img src="https://img.shields.io/badge/Python-3.10+-blue.svg" alt="Python 3.10+"></a>

English | [中文](README_zh.md) | [🤖 Agent Guide (`AGENTS.md`)](AGENTS.md)

</div>

> **Using an AI coding agent to set up or reproduce?** Point it directly to **[`AGENTS.md`](AGENTS.md)** for deterministic install commands, model backend configuration, schemas, and troubleshooting.

## Overview

**Video-Verifier** (Python package `agentveri`) is a model-agnostic agentic visual verification framework for **video generation reasoning**. Instead of brittle per-task rules or fixed-frame VLM judges, Video-Verifier decouples **what to check** from **where to look**:

1. **Offline — Learning Reusable Verification Skills:** Inspects training demonstrations (plus a static probe) to distill falsifiable criteria into a frozen hierarchical **skill tree** (domains → leaves).
2. **Online — Deciding Where to Look:** Runs an isolated tool-using VLM that selects matching skills, inspects decisive frames and regions with `observe.py` and Python/OpenCV, and emits an auditable JSON verdict (or binary `0/1` RL reward).

<div align="center">
  <img src="assets/overview.png" width="100%" alt="Video-Verifier overview, 500-video verification accuracy, and closed-loop RL results" />
</div>

## Quickstart

### 1. Install

```bash
pip install -e .
```

Video-Verifier works with **any tool-capable VLM** (OpenAI, local vLLM/SGLang, or any OpenAI-compatible Responses/Chat endpoint) via its reference **[Codex CLI](https://github.com/openai/codex)** harness (`CodexHarness`):

```bash
export VIDEO_VERIFIER_MODEL="<your-model>"                   # e.g., gpt-5, Qwen3.8-27B
export VIDEO_VERIFIER_BASE_URL="http://127.0.0.1:8000/v1"    # omit for OpenAI default
```

### 2. CLI Usage

The frozen 50-family VBVR-Pro skill tree (**9 domains, 37 leaves**) is bundled in [`examples/vbvr-pro/frozen_tree`](examples/vbvr-pro/frozen_tree):

```bash
video-verifier validate-tree examples/vbvr-pro/frozen_tree

video-verifier verify \
  --video path/to/candidate.mp4 \
  --prompt "Move the yellow dot to the red target along the shortest path without touching obstacles." \
  --tree examples/vbvr-pro/frozen_tree
```

*(Both `video-verifier` and `agentveri` CLI commands are installed.)*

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

To plug in a different agent runtime, implement the single-method [`Harness`](src/agentveri/harness/base.py) protocol (`run_session(...) -> HarnessResponse`).

<div align="center">
  <img src="assets/pipeline.png" width="96%" alt="Two-stage Video-Verifier pipeline" />
</div>

## Architecture

```text
src/agentveri/
├── types.py          # Immutable contracts (VideoCase, SkillCard, VerificationResult)
├── media.py          # First-frame extraction, static probes, visual index sheets
├── tools/observe.py  # Standalone workspace CLI for contact sheets & crops
├── tree.py           # SkillTree load, compile, SHA-256 freeze, structural guardrails
├── prompts.py        # Stage-1 & Stage-2 prompts and JSON output schemas
├── parser.py         # Strict JSON verdict & skill-card validation
├── harness/
│   ├── base.py       # Minimal Harness protocol (plug in any agent runtime)
│   └── codex.py      # Model-agnostic Codex CLI harness with sandboxing & trace auditing
├── learner.py        # Stage-1 offline skill-tree learner
├── verifier.py       # Stage-2 single-video & resumable parallel batch verifier
└── cli.py            # CLI (`video-verifier` / `agentveri`: verify, batch, learn, validate-tree, observe)

examples/
└── vbvr-pro/         # Frozen 50-family skill tree (9 domains, 37 leaves), quickstart & sample manifest
```

## Key Results

| Benchmark / Setting | Metric | Baseline | **Video-Verifier** |
| :--- | :--- | :---: | :---: |
| **VBVR-Pro (500 SFT videos)** | Verification Acc. | 86.2% *(Rule)* / 89.0% *(VLM 32f)* | **96.6%** *(98.0% OOD)* |
| **VideoThinkBench (100 Sora-2, zero-shot)** | Full-Video Acc. | 83.0% *(Official final-frame)* | **93.0%** *(+10.0 pp)* |
| **Closed-Loop RL (`G-5`, $N=2 \to 2,3,4$)** | Placement Acc. | 25.0% *(Rule-based RL)* | **66.7%** *(+41.7 pp)* |
| **Compositional RL (`G-25`, 144-video blind review)** | Held-out Composed | 16.7% *(Before RL)* | **33.3%** *(2.0×, 0 forgetting)* |
| **Domino Control (`O-24`, 495-video dual-blind)** | Task Pass Rate | 22.2% *(Rule-based RL)* | **86.7%** *(+64.4 pp)* |

## Citation

```bibtex
@article{li2026videoverifier,
  title   = {Does Reinforcement Learning Really Incentivize Video Generation Reasoning?},
  author  = {Mingzhe Li and Jingqi Tong and Ruoyi Wang and Hongji Chen and Hangcheng Li and Yongzhuo Yang and Yurong Mou and Shaoyang Meng and Hokin Deng and Yining Zheng and Jun Zhao and Xinchi Chen},
  year    = {2026}
}
```

## License

Released under the [Apache License 2.0](LICENSE).
