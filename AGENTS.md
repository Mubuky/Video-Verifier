# AGENTS.md

Machine-ready guide for AI coding agents installing, configuring, extending, or running **Video-Verifier** (Python package `agentveri`).

## 1. Layout & Contracts

- `src/agentveri/`: pure Python (`>=3.10`) framework; decoupled from any single model or RL trainer.
- `agentveri.VideoVerifier` (alias `AgentVeri`): Stage-2 online verifier; `agentveri.SkillTree` (alias `CheckTree`) and `agentveri.SkillTreeLearner` (alias `CheckTreeLearner`): Stage-1 offline skill-tree compiler and learner.
- `agentveri.harness.base.Harness`: single-method protocol `run_session(workspace, prompt, images, output_dir, *, output_schema=None, timeout_seconds=None) -> HarnessResponse`.
- `agentveri.harness.codex.CodexHarness`: model-agnostic Codex CLI reference harness (`--wire-api responses|chat`, optional `--reasoning-effort`).
- `examples/vbvr-pro/frozen_tree/`: immutable frozen 50-family VBVR-Pro skill tree (**9 domains, 37 leaves**). Never edit frozen trees during evaluation.

## 2. Offline Install & Verification (No API / GPU Required)

```bash
pip install -e ".[dev]"
pytest
video-verifier validate-tree examples/vbvr-pro/frozen_tree
```

Pass criteria: `pytest` 100% green; `validate-tree` exits `0` with `"passed": true`, `"domain_count": 9`, and `"leaf_count": 37`.

## 3. Model Backend Setup (Model-Agnostic)

Requires `codex` CLI on `PATH` (or `CODEX_BIN=/path/to/codex`). Pick any tool-capable VLM (`AGENTVERI_*` env aliases are also supported):

- **OpenAI API:**
  ```bash
  export OPENAI_API_KEY="<your-api-key>"
  export VIDEO_VERIFIER_MODEL="<model-id>"
  ```
- **Local vLLM / SGLang (any open-weight VLM):**
  ```bash
  vllm serve <hf-model-id> --served-model-name <model-id> --port 8000 --enable-auto-tool-choice
  export VIDEO_VERIFIER_MODEL="<model-id>"
  export VIDEO_VERIFIER_BASE_URL="http://127.0.0.1:8000/v1"
  ```
- **Chat-Completions-only endpoints:** also set `export VIDEO_VERIFIER_WIRE_API=chat`.

Preflight check: `curl -fsS "${VIDEO_VERIFIER_BASE_URL:-https://api.openai.com/v1}/models" | head -c 200`.

## 4. Core Commands

```bash
# Single video (omit --tree for tools-only ablation; add --binary for 0/1 RL rewards)
video-verifier verify --video clip.mp4 --prompt "..." --tree examples/vbvr-pro/frozen_tree

# Parallel resumable batch (JSONL rows: case_id, prompt, video_path[, first_frame_path, rules])
video-verifier batch --manifest manifest.jsonl --output-dir runs/eval --tree examples/vbvr-pro/frozen_tree --workers 4

# Learn & freeze a new skill tree (>=5 training demos per family in JSON manifest)
video-verifier learn --manifest train_demos.json --work-dir runs/learn --output-tree runs/frozen_tree --workers 4
video-verifier validate-tree runs/frozen_tree
```

When logging verdicts, record `run_status`, `judgment`, and `issue` separately from binary `reward` so execution errors never masquerade as task failures.

## 5. Workspace & Output Invariants

Each isolated session creates `<session>/workspace/{input/, tools/observe.py, .agents/skills/, scratch/}`. Only `scratch/` is writable; SHA-256 checks reject any mutation to `input/`, `tools/`, or `.agents/`.

Output `result.json` contract:
```json
{
  "case_id": "id",
  "run_status": "ok",
  "judgment": "success",
  "checks": {"outcome": "success", "process": "success", "preservation": "success"},
  "evidence": ["Frame-grounded observation"],
  "issue": null,
  "reward": 1.0
}
```
If `run_status == "ok"`, `judgment` MUST follow `checks` (`failure` > `unknown` > `success`). If `run_status != "ok"`, `judgment` and `checks` MUST be `null` and `issue` non-empty.

## 6. Troubleshooting

- **Sandbox error inside unprivileged container:** pass `--no-sandbox` (or `CodexConfig(..., sandbox="workspace-write")`).
- **`python: command not found` inside agent shell:** symlink `python3` to `python` on `PATH`.
- **High timeout rate under batching:** lower `--workers` and raise `--timeout`.
- **`validate-tree` fails:** keep leaf files `<= 6000B`, avoid non-visual requirements (audio/narration unless negated), and fix broken relative links.
