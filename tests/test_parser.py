"""Tests for strict verification verdict and check-card JSON parsing."""

from __future__ import annotations

import json

import pytest

from agentveri.parser import parse_check_card, parse_verification_result


def test_parse_valid_ternary_and_binary_verdicts():
    payload = {
        "run_status": "ok",
        "judgment": "success",
        "checks": {"outcome": "success", "process": "success", "preservation": "success"},
        "evidence": ["Frames 0-12: object moves directly onto target."],
        "issue": None,
    }
    status, judgment, checks, evidence, issue = parse_verification_result(
        f"```json\n{json.dumps(payload)}\n```", binary=True
    )
    assert status == "ok"
    assert judgment == "success"
    assert checks is not None and checks.outcome == "success"
    assert len(evidence) == 1
    assert issue is None


def test_parse_rejects_inconsistent_judgment():
    bad = {
        "run_status": "ok",
        "judgment": "success",
        "checks": {"outcome": "failure", "process": "success", "preservation": "success"},
        "evidence": ["Frame 10: missed target."],
        "issue": None,
    }
    with pytest.raises(ValueError, match="Inconsistent judgment"):
        parse_verification_result(json.dumps(bad))


def test_parse_rejects_unknown_in_binary_mode():
    unknown = {
        "run_status": "ok",
        "judgment": "unknown",
        "checks": {"outcome": "unknown", "process": "success", "preservation": "success"},
        "evidence": ["Frame 10: occluded."],
        "issue": None,
    }
    with pytest.raises(ValueError, match="Invalid check value"):
        parse_verification_result(json.dumps(unknown), binary=True)


def test_parse_check_card_requires_frame_numbers():
    card_json = json.dumps(
        {
            "title": "Rigid placement",
            "scope": "Shapes translate onto matching stars and hold still.",
            "checks": [
                "Locate each shape and matching star in frame 0.",
                "Verify every shape reaches its matching star center.",
                "Verify shapes remain stationary through the final frames.",
            ],
            "inspect": "Compare frames near the end to detect tail drift.",
            "observations": {"a": "Checked frames 0, 40, and 80."},
            "conflicts": [],
            "notes": "Clean rigid translation.",
        }
    )
    card, _ = parse_check_card(card_json, required_observation_keys=["a"])
    assert card.title == "Rigid placement"
    assert len(card.checks) == 3
