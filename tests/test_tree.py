"""Tests for CheckTree loading, compilation, SHA-256 freezing, and guardrails."""

from __future__ import annotations

from pathlib import Path

import pytest

from agentveri.tree import CheckTree, SkillTree, find_nonvisual_requirement, validate_check_card
from agentveri.types import CheckCard, SkillCard

VBVR_FROZEN_TREE = Path(__file__).resolve().parents[1] / "examples" / "vbvr-pro" / "frozen_tree"


def test_frozen_vbvr_tree_passes_all_guardrails():
    assert CheckTree is SkillTree
    assert CheckCard is SkillCard
    tree = SkillTree(VBVR_FROZEN_TREE)
    report = tree.validate(structured=True)
    assert report.passed, report.violations
    assert report.domain_count == 9
    assert report.leaf_count == 37
    assert report.total_files == 46
    assert len(report.sha256) == 64


def test_nonvisual_requirement_allows_explicit_negation():
    assert find_nonvisual_requirement("Check that the scene stays intact without requiring narration.") is None
    assert find_nonvisual_requirement("Verify the audio matches the motion.") is not None


def test_check_card_rejects_instance_leakage():
    leaking = CheckCard(
        title="Color task",
        scope="Matches color_123 objects",
        checks=["Check step 1.", "Check step 2.", "Check step 3."],
        inspect="Zoom into the final frame.",
    )
    with pytest.raises(ValueError, match="hardcoded internal color token"):
        validate_check_card(leaking)


def test_compile_and_reload_check_tree(tmp_path: Path):
    cards = {
        "fam_a": CheckCard(
            title="Grid shortest path",
            scope="Agent moves orthogonally across grid cells to a target.",
            checks=[
                "Compute the shortest orthogonal path length on the initial grid.",
                "Verify every step crosses a shared edge without entering blocked cells.",
                "Confirm the grid and obstacles remain unchanged throughout the clip.",
            ],
            inspect="Overlay agent centroids across consecutive frames to detect detours.",
        )
    }
    plan = {
        "domains": [
            {
                "name": "grid-navigation",
                "description": "Grid pathfinding tasks where an agent steps cell by cell toward a goal.",
                "tips": ["Track the moving marker cell by cell and diff the background."],
                "leaves": [
                    {
                        "when": "Shortest legal orthogonal path from start cell to target cell",
                        "members": ["fam_a"],
                    }
                ],
            }
        ]
    }
    tree, mapping = CheckTree.compile(plan, cards, tmp_path / "compiled")
    assert mapping == {"fam_a": "grid-navigation/checks/01.md"}
    assert tree.domains == ["grid-navigation"]
    assert tree.leaves == ["grid-navigation/checks/01.md"]
    assert tree.validate().passed
