"""End-to-end tests of AgentVeri & CheckTreeLearner using a decoupled mock Harness."""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any

import cv2
import numpy as np

from agentveri import (
    AgentVeri,
    CheckTree,
    CheckTreeLearner,
    DemoExample,
    HarnessResponse,
    SkillTree,
    SkillTreeLearner,
    VideoCase,
    VideoVerifier,
)

VBVR_FROZEN_TREE = Path(__file__).resolve().parents[1] / "examples" / "vbvr-pro" / "frozen_tree"


def _make_clip(path: Path, frames: int = 12) -> Path:
    writer = cv2.VideoWriter(str(path), cv2.VideoWriter_fourcc(*"mp4v"), 6.0, (48, 48))
    try:
        for i in range(frames):
            frame = np.full((48, 48, 3), 250, dtype=np.uint8)
            cv2.rectangle(frame, (4 + i * 2, 16), (14 + i * 2, 26), (20, 120, 220), -1)
            writer.write(frame)
    finally:
        writer.release()
    return path


class MockHarness:
    """In-memory Harness proving AgentVeri is cleanly decoupled from Codex."""

    def __init__(self, handler) -> None:
        self.handler = handler
        self.calls: list[dict[str, Any]] = []

    def run_session(
        self,
        *,
        workspace: Path,
        prompt: str,
        images: list[Path],
        output_dir: Path,
        output_schema: dict[str, Any] | None = None,
        timeout_seconds: float | None = None,
    ) -> HarnessResponse:
        self.calls.append(
            {
                "workspace": workspace,
                "prompt": prompt,
                "images": images,
                "has_tree": (workspace / ".agents" / "skills").is_dir(),
                "has_observe": (workspace / "tools" / "observe.py").is_file(),
            }
        )
        msg = self.handler(workspace, prompt, images)
        return HarnessResponse(final_message=msg, exit_code=0, elapsed_seconds=0.05)


def test_agentveri_single_and_batch_with_frozen_tree(tmp_path: Path):
    clip = _make_clip(tmp_path / "sample.mp4")

    def respond(ws: Path, prompt: str, images: list[Path]) -> str:
        assert (ws / "input" / "candidate.mp4").is_file()
        assert (ws / "input" / "prompt.txt").is_file()
        assert (ws / "tools" / "observe.py").is_file()
        assert (ws / ".agents" / "skills" / "grid-agent-path" / "SKILL.md").is_file()
        assert len(images) == 2
        return json.dumps(
            {
                "run_status": "ok",
                "judgment": "success",
                "checks": {"outcome": "success", "process": "success", "preservation": "success"},
                "evidence": ["Frames 0-11: rectangle translates cleanly across canvas."],
                "issue": None,
            }
        )

    assert AgentVeri is VideoVerifier
    assert CheckTree is SkillTree
    assert CheckTreeLearner is SkillTreeLearner
    harness = MockHarness(respond)
    verifier = VideoVerifier(harness, tree=VBVR_FROZEN_TREE, binary=True)

    direct = verifier.verify(clip, "Move the orange square right.")
    assert direct.passed and direct.reward == 1.0

    cases = [
        VideoCase(case_id="c1", prompt="Move the orange square right.", video_path=clip),
        VideoCase(case_id="c2", prompt="Move the orange square right.", video_path=clip),
    ]
    results = verifier.verify_batch(cases, output_dir=tmp_path / "out", workers=2)
    assert [r.passed for r in results] == [True, True]
    assert [r.reward for r in results] == [1.0, 1.0]
    assert (tmp_path / "out" / "results.json").is_file()

    # Re-running with resume=True skips already completed cases.
    prev_calls = len(harness.calls)
    resumed = verifier.verify_batch(cases, output_dir=tmp_path / "out", workers=2, resume=True)
    assert len(harness.calls) == prev_calls
    assert [r.passed for r in resumed] == [True, True]


def test_check_tree_learner_end_to_end(tmp_path: Path):
    clip = _make_clip(tmp_path / "demo.mp4")
    demos = [DemoExample(prompt="Move the box to the right.", video_path=clip) for _ in range(5)]

    def respond(ws: Path, prompt: str, images: list[Path]) -> str:
        if "Organize the reviewed verification cards" in prompt:
            return json.dumps(
                {
                    "domains": [
                        {
                            "name": "box-translation",
                            "description": "Tasks where colored shapes translate across the canvas.",
                            "tips": ["Track shape centroids across frames and verify background stability."],
                            "leaves": [
                                {
                                    "when": "Translate a colored box horizontally to its target",
                                    "members": ["move_box"],
                                }
                            ],
                        }
                    ]
                }
            )
        keys = ["d", "e", "probe"] if "Stress-test the draft" in prompt else ["a", "b", "c"]
        return json.dumps(
            {
                "title": "Horizontal box move",
                "scope": "A colored box slides horizontally without altering background.",
                "checks": [
                    "Identify the moving box in frame 0.",
                    "Confirm the box shifts cleanly to the right by the final frame.",
                    "Confirm no extra objects appear and background remains unchanged.",
                ],
                "inspect": "Compare frames 0, 6, and 11 side by side.",
                "observations": {k: "Checked frames 0 and 11." for k in keys},
                "conflicts": [],
                "notes": "Verified.",
            }
        )

    learner = CheckTreeLearner(MockHarness(respond), require_visual_inspection=False)
    tree = learner.learn(
        {"move_box": demos},
        work_dir=tmp_path / "learn_work",
        output_tree_dir=tmp_path / "frozen_out",
        workers=1,
    )
    assert isinstance(tree, CheckTree)
    assert tree.domains == ["box-translation"]
    assert tree.validate().passed
