"""Prompt builders and JSON output schemas for Stage 1 (learning) and Stage 2 (verification)."""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any

from agentveri.types import CheckCard

AUTHOR_PRINCIPLE = """You design concise, operational visual checks for an independent video verifier.
The task prompt is binding. A reference video shows one valid rendering and can be imperfect.
Never copy a concession just to accept a flawed demonstration, and never turn one example's
palette, coordinates, timing, or count into a universal requirement. Separate what is mandatory
from how one demonstration happens to achieve it."""

VISUAL_TOOL_GUIDE = """Each attached pair contains the full first frame followed by a timestamped
12-frame overview. The full read-only MP4, prompt.txt, rules.json, video.json, first.png, and
overview.png are in input/<letter>/. Inspect key moments with tools before writing your checks:
run `python tools/observe.py --video input/a/video.mp4 --frames 0,1,2 --output scratch/detail.png`
(optionally with `--crop x,y,w,h`), then open the image with view_image. Python, PIL, NumPy,
and OpenCV are available. Work offline inside scratch/ and inspect at least one frame outside
the initial overview for each example."""

DRAFT_INSTRUCTION = """Learn reusable checks for this task family from demonstrations a, b, and c.
Compare their differences. Identify the exact action and answer format required. Explain how to
solve a new instance from its prompt and initial frame, what visible events or relations to
verify, how to catch plausible shortcuts, and what unrelated content must stay unchanged. Favor
falsifiable checks over generic advice. Allow alternate valid solutions where the prompt leaves
them open."""

REVIEW_INSTRUCTION = """Stress-test the draft checks on held-out demonstrations d, e, and a static
probe (which repeats d's first frame throughout). Check whether doing nothing could be valid
before treating a static clip as a failure. Inspect concrete frames from d, e, and probe to catch
both false acceptances and false rejections. Keep every explicit prompt constraint intact and
revise only what visual evidence supports. Earlier examples remain available under input/a, b, c."""

CARD_FORMAT = """The online verifier sees ONLY a new prompt, its first frame, and the candidate
video (no reference video). Write title, scope, checks, and inspect as concise English with no
example paths, sample letters, dataset IDs, or solved values. Return only ONE JSON object:
{"title":"short specific name","scope":"when these checks apply and the answer format",
"checks":["3 to 6 short actionable checks, one sentence each"],
"inspect":"one concrete visual inspection strategy for hard cases",
"observations":{"letter":"what you inspected, with frame numbers"},
"conflicts":["any prompt vs demonstration conflicts, or empty list"],"notes":"brief rationale"}
Keep title, scope, checks, and inspect together under 210 words."""

ORGANIZE_INSTRUCTION = """Organize the reviewed verification cards into a two-level check tree
(at most 10 top-level domains, each containing focused leaf files). Group by the evidence and
action required (including answer format), not surface appearance alone. Re-examine training
clips in input/<id>/<letter>/ with `python tools/observe.py` and view_image when distinguishing
nearby families. Domain-level advice must generalize to unseen tasks; do not add new mandatory
constraints or leak training IDs. Partition every input ID exactly once. Return only ONE JSON
object:
{"domains":[{"name":"domain-slug","description":"When to apply (<=210 chars)",
"tips":["Concise shared visual verification strategy."],
"leaves":[{"when":"Short action and answer format selecting this leaf","members":["f01"]}]}]}"""


def verification_schema(*, binary: bool = False) -> dict[str, Any]:
    """JSON Schema passed to structured-output harnesses during online verification."""
    choices = ["success", "failure"] if binary else ["success", "failure", "unknown"]
    axis = {"type": "string", "enum": choices}
    return {
        "type": "object",
        "properties": {
            "run_status": {
                "type": "string",
                "enum": ["ok", "unsupported", "media_missing", "execution_error"],
            },
            "judgment": {"type": ["string", "null"], "enum": [*choices, None]},
            "checks": {
                "type": ["object", "null"],
                "properties": {k: axis for k in ("outcome", "process", "preservation")},
                "required": ["outcome", "process", "preservation"],
                "additionalProperties": False,
            },
            "evidence": {"type": "array", "items": {"type": "string"}},
            "issue": {"type": ["string", "null"]},
        },
        "required": ["run_status", "judgment", "checks", "evidence", "issue"],
        "additionalProperties": False,
    }


def build_verify_prompt(
    *,
    has_tree: bool,
    has_rules: bool = False,
    binary: bool = False,
) -> str:
    """Build the Stage-2 online verification prompt."""
    discovery = (
        "Read the task requirements and select an applicable check domain (and at most one "
        "matching leaf) from the available skills when one fits. Read selected check files "
        "completely before judging. "
        if has_tree
        else "Derive the verification criteria directly from the supplied task requirements. "
    )
    rules_note = "Read input/task_rules.json for the task rules. " if has_rules else ""
    body = (
        "Evaluate input/candidate.mp4 against input/prompt.txt and input/first_frame.png. "
        f"{rules_note}{discovery}"
        "The second attached image is a timestamped 12-frame overview of the candidate video. "
        "Read input/video.json for frame count and fps. For closer inspection, run "
        "`python tools/observe.py --frames 0,1,2 --output scratch/detail.png` (optionally with "
        "`--crop x,y,w,h`) using up to 24 zero-based frame indices, then open it with view_image. "
        "Python, OpenCV, NumPy, and Pillow are available in scratch/. Supplied inputs and skills "
        "are read-only. Judge outcome, process requirements, and scene preservation. "
    )
    if binary:
        return body + (
            "Resolve ambiguous moments by inspecting decisive frames and choosing the "
            "better-supported of success or failure. Return one JSON object with run_status, "
            "judgment, checks (outcome, process, preservation — each success or failure), "
            "evidence (concise observations citing frame indices), and issue (null when ok). "
            "Set judgment to success only if all three checks succeed, otherwise failure. "
            "Use run_status execution_error with null judgment/checks only for genuine media or "
            "tool failures."
        )
    return body + (
        "Return one JSON object matching this schema: "
        '{"run_status":"ok","judgment":"unknown","checks":{"outcome":"unknown",'
        '"process":"unknown","preservation":"unknown"},'
        '"evidence":["Observation with frame index"],"issue":null}. '
        "Each check is success, failure, or unknown. Any failed necessary check gives failure; "
        "otherwise any unknown gives unknown; otherwise success. For genuine media or tool "
        "failures, set run_status to execution_error, judgment/checks to null, and explain issue."
    )


def build_author_prompt(
    examples_dir: Path,
    *,
    review: bool,
    draft: CheckCard | None = None,
) -> str:
    """Build the Stage-1 offline drafting or review prompt for one task family."""
    letters = ["d", "e", "probe"] if review else ["a", "b", "c"]
    blocks = [AUTHOR_PRINCIPLE, REVIEW_INSTRUCTION if review else DRAFT_INSTRUCTION, VISUAL_TOOL_GUIDE]
    for letter in letters:
        folder = examples_dir / letter
        info = json.loads((folder / "video.json").read_text(encoding="utf-8"))
        prompt_text = (folder / "prompt.txt").read_text(encoding="utf-8").strip()
        rules_text = (folder / "rules.json").read_text(encoding="utf-8").strip()
        blocks.append(
            f"{letter}. {prompt_text}\n"
            f"Rules: {rules_text}\n"
            f"{info['frames']} frames at {info['fps']} fps. Overview indices: {info['indices']}"
        )
    if review:
        earlier = [
            (examples_dir / letter / "prompt.txt").read_text(encoding="utf-8").strip()
            for letter in ("a", "b", "c")
        ]
        blocks.append("Earlier task prompts:\n" + json.dumps(earlier, ensure_ascii=False))
        if draft is not None:
            blocks.append("Draft card to review:\n" + json.dumps(draft.to_dict(), ensure_ascii=False))
    blocks.append(CARD_FORMAT)
    return "\n\n".join(blocks)


def build_organize_prompt(examples_root: Path, cards: dict[str, CheckCard]) -> str:
    """Build the Stage-1 domain-tree organization prompt across learned family cards."""
    index = {
        key: {
            "sample_prompt": (examples_root / key / "a" / "prompt.txt").read_text(encoding="utf-8").strip(),
            "rules": json.loads((examples_root / key / "a" / "rules.json").read_text(encoding="utf-8")),
            "card": card.to_dict(),
        }
        for key, card in sorted(cards.items())
    }
    return "\n\n".join(
        [
            AUTHOR_PRINCIPLE,
            ORGANIZE_INSTRUCTION,
            json.dumps(index, ensure_ascii=False),
        ]
    )
