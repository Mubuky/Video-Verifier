"""Stage 1: Offline visual skill-tree learning (draft -> review + static probe -> organize)."""

from __future__ import annotations

import json
import shutil
from concurrent.futures import ThreadPoolExecutor, as_completed
from pathlib import Path

from agentveri.harness.base import Harness
from agentveri.media import contact_sheet, extract_first_frame, make_static_probe, make_visual_index
from agentveri.parser import parse_check_card, parse_domain_plan
from agentveri.prompts import build_author_prompt, build_organize_prompt
from agentveri.tools import observe as observe_tool
from agentveri.tree import CheckTree, validate_check_card, validate_domain_plan
from agentveri.types import CheckCard, DemoExample


def _prepare_demo_bundle(demo: DemoExample, dest: Path) -> None:
    dest.mkdir(parents=True, exist_ok=True)
    shutil.copyfile(demo.video_path, dest / "video.mp4")
    if demo.first_frame_path is not None:
        shutil.copyfile(demo.first_frame_path, dest / "first.png")
    else:
        extract_first_frame(dest / "video.mp4", dest / "first.png")
    meta = contact_sheet(dest / "video.mp4", dest / "overview.png")
    meta["image"] = "overview.png"
    (dest / "video.json").write_text(json.dumps(meta, indent=2) + "\n", encoding="utf-8")
    (dest / "prompt.txt").write_text(demo.prompt.strip() + "\n", encoding="utf-8")
    (dest / "rules.json").write_text(json.dumps(demo.rules, indent=2) + "\n", encoding="utf-8")


def _init_workspace(session_dir: Path) -> Path:
    workspace = session_dir / "workspace"
    for child in ("input", "tools", "scratch"):
        (workspace / child).mkdir(parents=True, exist_ok=True)
    shutil.copyfile(observe_tool.__file__, workspace / "tools" / "observe.py")
    return workspace


class SkillTreeLearner:
    """Learns and freezes a hierarchical SkillTree from training demonstrations."""

    def __init__(
        self,
        harness: Harness,
        *,
        max_attempts: int = 4,
        require_visual_inspection: bool = True,
    ) -> None:
        self.harness = harness
        self.max_attempts = max_attempts
        self.require_visual_inspection = require_visual_inspection

    def prepare_family_examples(
        self, family_key: str, demos: list[DemoExample], work_dir: Path
    ) -> Path:
        if len(demos) < 5:
            raise ValueError(
                f"Family {family_key!r} requires at least 5 demonstrations (got {len(demos)})"
            )
        family_dir = work_dir / "examples" / family_key
        for letter, demo in zip(("a", "b", "c", "d", "e"), demos[:5]):
            _prepare_demo_bundle(demo, family_dir / letter)

        probe_dir = family_dir / "probe"
        probe_dir.mkdir(parents=True, exist_ok=True)
        probe_video = make_static_probe(family_dir / "d" / "video.mp4", probe_dir / "video.mp4")
        for name in ("first.png", "prompt.txt", "rules.json"):
            shutil.copyfile(family_dir / "d" / name, probe_dir / name)
        meta = contact_sheet(probe_video, probe_dir / "overview.png")
        meta["image"] = "overview.png"
        (probe_dir / "video.json").write_text(json.dumps(meta, indent=2) + "\n", encoding="utf-8")
        return family_dir

    def _run_card_stage(
        self,
        family_dir: Path,
        stage_dir: Path,
        *,
        review: bool,
        draft: CheckCard | None = None,
    ) -> CheckCard:
        letters = ["d", "e", "probe"] if review else ["a", "b", "c"]
        base_prompt = build_author_prompt(family_dir, review=review, draft=draft)
        feedback = ""

        for attempt in range(1, self.max_attempts + 1):
            attempt_dir = stage_dir / f"attempt-{attempt}"
            ws = _init_workspace(attempt_dir)
            for letter in (["a", "b", "c", *letters] if review else letters):
                shutil.copytree(family_dir / letter, ws / "input" / letter)
            images = [
                ws / "input" / letter / img
                for letter in letters
                for img in ("first.png", "overview.png")
            ]
            prompt = base_prompt + (
                f"\n\nFix this error from the previous attempt: {feedback}" if feedback else ""
            )
            resp = self.harness.run_session(
                workspace=ws,
                prompt=prompt,
                images=images,
                output_dir=attempt_dir,
            )
            try:
                if resp.error:
                    raise ValueError(resp.error)
                if (
                    self.require_visual_inspection
                    and resp.audit.get("trace_found")
                    and not resp.audit.get("delivered_views")
                ):
                    raise ValueError("Inspect extra frames with observe.py and view_image.")
                card, _ = parse_check_card(resp.final_message, required_observation_keys=letters)
                validate_check_card(card)
            except ValueError as exc:
                feedback = str(exc)
                (attempt_dir / "error.txt").write_text(feedback, encoding="utf-8")
                continue

            (stage_dir / "card.json").write_text(
                json.dumps(card.to_dict(), indent=2) + "\n", encoding="utf-8"
            )
            return card

        raise RuntimeError(f"Failed check-card learning in {stage_dir}: {feedback}")

    def learn_family(self, family_key: str, demos: list[DemoExample], work_dir: Path) -> CheckCard:
        family_dir = self.prepare_family_examples(family_key, demos, work_dir)
        base = work_dir / "authors" / family_key
        draft = self._run_card_stage(family_dir, base / "draft", review=False)
        return self._run_card_stage(family_dir, base / "review", review=True, draft=draft)

    def organize(
        self,
        cards: dict[str, CheckCard],
        work_dir: Path,
        output_tree_dir: Path,
    ) -> CheckTree:
        examples_root = work_dir / "examples"
        base_prompt = build_organize_prompt(examples_root, cards)
        org_dir = work_dir / "organizer"
        feedback = ""

        for attempt in range(1, self.max_attempts + 1):
            attempt_dir = org_dir / f"attempt-{attempt}"
            ws = _init_workspace(attempt_dir)
            (ws / "input" / "cards.json").write_text(
                json.dumps({k: v.to_dict() for k, v in cards.items()}, indent=2) + "\n",
                encoding="utf-8",
            )
            for key in sorted(cards):
                for letter in ("a", "b", "c", "d", "e"):
                    shutil.copytree(examples_root / key / letter, ws / "input" / key / letter)
            pages = make_visual_index(ws / "input", sorted(cards))
            prompt = base_prompt + (
                f"\n\nFix this structural error: {feedback}" if feedback else ""
            )
            resp = self.harness.run_session(
                workspace=ws,
                prompt=prompt,
                images=pages,
                output_dir=attempt_dir,
            )
            try:
                if resp.error:
                    raise ValueError(resp.error)
                plan = parse_domain_plan(resp.final_message)
                validate_domain_plan(plan, set(cards))
                if output_tree_dir.exists():
                    shutil.rmtree(output_tree_dir)
                tree, mapping = CheckTree.compile(plan, cards, output_tree_dir)
            except ValueError as exc:
                feedback = str(exc)
                (attempt_dir / "error.txt").write_text(feedback, encoding="utf-8")
                continue

            (org_dir / "plan.json").write_text(json.dumps(plan, indent=2) + "\n", encoding="utf-8")
            (org_dir / "mapping.json").write_text(
                json.dumps(mapping, indent=2) + "\n", encoding="utf-8"
            )
            return tree

        raise RuntimeError(f"Failed check-tree organization: {feedback}")

    def learn(
        self,
        demos_by_family: dict[str, list[DemoExample]],
        *,
        work_dir: Path,
        output_tree_dir: Path,
        workers: int = 4,
    ) -> CheckTree:
        work_dir = Path(work_dir)
        work_dir.mkdir(parents=True, exist_ok=True)
        cards: dict[str, CheckCard] = {}

        if workers <= 1:
            for key, demos in sorted(demos_by_family.items()):
                cards[key] = self.learn_family(key, demos, work_dir)
        else:
            with ThreadPoolExecutor(max_workers=workers) as pool:
                futures = {
                    pool.submit(self.learn_family, key, demos, work_dir): key
                    for key, demos in sorted(demos_by_family.items())
                }
                for future in as_completed(futures):
                    cards[futures[future]] = future.result()

        return self.organize(cards, work_dir, Path(output_tree_dir))


CheckTreeLearner = SkillTreeLearner
