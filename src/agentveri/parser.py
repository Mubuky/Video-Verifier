"""Strict JSON parsers for verification verdicts, learned check cards, and domain plans."""

from __future__ import annotations

import json
import re
from typing import Any

from agentveri.types import CheckCard, Judgment, RunStatus, VerificationChecks

VALID_RUN_STATUSES: frozenset[str] = frozenset(
    {"ok", "unsupported", "media_missing", "execution_error"}
)
VALID_JUDGMENTS: frozenset[str] = frozenset({"success", "failure", "unknown"})
CHECK_AXES: tuple[str, ...] = ("outcome", "process", "preservation")

VERDICT_LABEL_RE = re.compile(
    r"^\s*(?:#{1,6}\s*)?(?:\*\*)?"
    r"(?:(?:final|overall|task)\s+)?(?:judgment|judgement|verdict)"
    r"(?:\*\*)?\s*:[ \t*`]*(success|failure|unknown)\b",
    re.IGNORECASE | re.MULTILINE,
)


def extract_json_objects(text: str) -> list[dict[str, Any]]:
    """Decode all top-level JSON objects embedded in plain text or markdown fences."""
    objects: list[dict[str, Any]] = []
    decoder = json.JSONDecoder()
    pos = 0
    while (pos := text.find("{", pos)) != -1:
        try:
            obj, end = decoder.raw_decode(text, pos)
        except json.JSONDecodeError:
            pos += 1
            continue
        if isinstance(obj, dict):
            objects.append(obj)
        pos = end
    return objects


def extract_single_json(text: str, required_key: str) -> dict[str, Any]:
    """Require exactly one top-level JSON object containing ``required_key``."""
    matches = [obj for obj in extract_json_objects(text) if required_key in obj]
    if len(matches) != 1:
        raise ValueError(
            f"Expected exactly one JSON object with key {required_key!r}, found {len(matches)}"
        )
    return matches[0]


def validate_verification_payload(
    payload: dict[str, Any], *, binary: bool = False
) -> tuple[RunStatus, Judgment | None, VerificationChecks | None, list[str], str | None]:
    """Validate and normalize a structured verification JSON payload."""
    expected_keys = {"run_status", "judgment", "checks", "evidence", "issue"}
    if set(payload) != expected_keys:
        raise ValueError(f"Expected keys {sorted(expected_keys)}, got {sorted(payload)}")

    run_status = payload["run_status"]
    if run_status not in VALID_RUN_STATUSES:
        raise ValueError(f"Invalid run_status: {run_status!r}")

    evidence = payload["evidence"]
    if not isinstance(evidence, list) or not all(isinstance(s, str) and s.strip() for s in evidence):
        raise ValueError("evidence must be a list of non-empty strings")

    issue = payload["issue"]
    if issue is not None and (not isinstance(issue, str) or not issue.strip()):
        raise ValueError("issue must be null or a non-empty string")

    if run_status != "ok":
        if payload["judgment"] is not None or payload["checks"] is not None or not issue:
            raise ValueError("Non-ok run_status must set judgment=null, checks=null, and non-empty issue")
        return run_status, None, None, evidence, issue

    checks_raw = payload["checks"]
    if not isinstance(checks_raw, dict) or set(checks_raw) != set(CHECK_AXES):
        raise ValueError(f"checks must contain exact keys {CHECK_AXES}")

    values = [checks_raw[k] for k in CHECK_AXES]
    allowed = {"success", "failure"} if binary else VALID_JUDGMENTS
    if any(not isinstance(v, str) or v not in allowed for v in values):
        raise ValueError(f"Invalid check value(s): {checks_raw}")

    expected_judgment: Judgment = (
        "failure" if "failure" in values else "unknown" if "unknown" in values else "success"
    )
    if payload["judgment"] != expected_judgment:
        raise ValueError(
            f"Inconsistent judgment {payload['judgment']!r}; checks imply {expected_judgment!r}"
        )
    if not evidence:
        raise ValueError("Completed verification must include at least one evidence observation")

    checks = VerificationChecks(
        outcome=checks_raw["outcome"],
        process=checks_raw["process"],
        preservation=checks_raw["preservation"],
    )
    return run_status, expected_judgment, checks, evidence, issue


def parse_verification_result(
    text: str, *, binary: bool = False
) -> tuple[RunStatus, Judgment | None, VerificationChecks | None, list[str], str | None]:
    """Parse an agent's final response into a validated verification tuple."""
    stripped = text.strip()
    fence = re.fullmatch(r"```(?:json)?\s*\n(.*?)\n```", stripped, re.DOTALL)
    candidate_text = fence.group(1) if fence else stripped
    try:
        payload = json.loads(candidate_text)
        if not isinstance(payload, dict):
            raise TypeError("Expected a JSON object")
    except (json.JSONDecodeError, TypeError):
        payload = extract_single_json(text, "run_status")

    result = validate_verification_payload(payload, binary=binary)

    # Guard against conflicting prose verdict labels alongside JSON.
    if result[0] == "ok":
        labels = {m.group(1).lower() for m in VERDICT_LABEL_RE.finditer(text)}
        if labels and labels != {result[1]}:
            raise ValueError(f"Conflicting verdict labels {sorted(labels)} vs JSON {result[1]!r}")
    return result


def parse_check_card(
    text: str, *, required_observation_keys: list[str] | None = None
) -> tuple[CheckCard, dict[str, Any]]:
    """Parse and validate a Stage-1 learned check card JSON object."""
    data = extract_single_json(text, "checks")
    for field_name in ("title", "scope", "inspect"):
        val = data.get(field_name)
        if not isinstance(val, str) or not val.strip():
            raise ValueError(f"Check card field {field_name!r} must be a non-empty string")
    checks = data.get("checks")
    if (
        not isinstance(checks, list)
        or not 3 <= len(checks) <= 6
        or not all(isinstance(s, str) and s.strip() for s in checks)
    ):
        raise ValueError("Check card 'checks' must be a list of 3 to 6 non-empty strings")

    if required_observation_keys:
        obs = data.get("observations")
        if not isinstance(obs, dict) or any(
            not isinstance(obs.get(k), str) or not re.search(r"\d", obs[k])
            for k in required_observation_keys
        ):
            raise ValueError(
                f"Check card must include frame-grounded observations for {required_observation_keys}"
            )
    if "conflicts" in data and not isinstance(data["conflicts"], list):
        raise ValueError("Check card 'conflicts' must be a list")

    card = CheckCard(
        title=data["title"].strip(),
        scope=data["scope"].strip(),
        checks=[s.strip() for s in checks],
        inspect=data["inspect"].strip(),
    )
    return card, data


def parse_domain_plan(text: str) -> dict[str, Any]:
    """Parse the Stage-1 organizer's domain-tree plan JSON."""
    return extract_single_json(text, "domains")
