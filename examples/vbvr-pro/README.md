# VBVR-Pro Example & Frozen Skill Tree

Bundles the frozen hierarchical verification skill tree learned offline from 50 VBVR-Pro training families (**9 domains, 37 leaves**) plus minimal runnable examples.

## Frozen Skill Tree (`frozen_tree/`)

| Domain (`SKILL.md`) | Leaves | Scope |
| :--- | :---: | :--- |
| `assembly-puzzle-solve` | 5 | Piece assembly, blueprint construction, sliding & concentric ring puzzles |
| `grid-agent-path` | 5 | Shortest paths, ordered waypoints, max-cost routes, key-door mazes, directed graphs |
| `mark-target-outline` | 2 | Identifying and outlining target objects, regions, or hollow points |
| `physics-process-simulation` | 10 | Domino chains, refraction/reflection, bouncing/rolling balls, vessels, clocks |
| `rigid-repositioning` | 6 | Multi-object placement, rotation, spin-and-translate, sorting, bookshelf moves |
| `scene-state-edit` | 4 | Light/traffic-light switching, color addition, attribute edits |
| `sequence-choice-circle` | 2 | Circling the correct continuation in size/pattern option sequences |
| `sequence-term-reveal` | 1 | Revealing or extending the next term in a visual sequence |
| `shape-analogy-fill` | 2 | Completing shape/color analogies and outline fills |

## Usage

```bash
# 1. Validate the frozen skill tree
video-verifier validate-tree examples/vbvr-pro/frozen_tree

# 2. Configure any tool-capable VLM backend (OpenAI API, local vLLM, or compatible endpoint)
export VIDEO_VERIFIER_MODEL="<your-model>"
export VIDEO_VERIFIER_BASE_URL="http://127.0.0.1:8000/v1"   # omit for OpenAI default

# 3. Verify one video or a JSONL manifest (see sample_manifest.jsonl)
video-verifier verify --video path/to/video.mp4 --prompt "..." --tree examples/vbvr-pro/frozen_tree
video-verifier batch --manifest examples/vbvr-pro/sample_manifest.jsonl --output-dir runs/eval --tree examples/vbvr-pro/frozen_tree
```

Python example:
- [`quickstart.py`](quickstart.py) — Minimal single-video verification script.
