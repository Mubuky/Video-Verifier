"""Skill-tree loading, compilation, SHA-256 freezing, and structural guardrails."""

from __future__ import annotations

import hashlib
import json
import re
import shutil
from collections.abc import Iterator
from pathlib import Path
from typing import Any

import yaml

from agentveri.types import CheckCard, TreeValidationReport

MAX_FILE_BYTES = 6000
MAX_LEAF_PARTITION_BYTES = 5000
MAX_TOP_LEVEL_DOMAINS = 10
MAX_CATALOG_FRONTMATTER_CHARS = 4500
MAX_DESCRIPTION_CHARS = 240
MAX_CARD_WORDS = 240
MAX_CARD_BYTES = 1900

BANNED_MEDIUM_PATTERNS: tuple[str, ...] = (
    r"\baudio\b",
    r"\bvoiceover\b",
    r"\bspoken\b",
    r"\bnarration\b",
)

INSTANCE_LEAKAGE_PATTERNS: tuple[tuple[str, str], ...] = (
    (r"\bcolor_\d+\b", "hardcoded internal color token"),
    (
        r"\[\s*\d+(?:\.\d+)?\s*,\s*\d+(?:\.\d+)?(?:\s*,\s*\d+(?:\.\d+)?)+\s*\]",
        "hardcoded instance number array",
    ),
    (r"\bk\s*=\s*\d+\.\d+\b", "hardcoded instance physics constant"),
    (
        (
            r"(?<!not require )(?<!not demand )(?<!not enforce )"
            r"\b(?:exact canvas center|strictly straight[- ]line|constant size step|"
            r"constant arithmetic step)\b"
        ),
        "over-constrained synthetic generator assumption",
    ),
)

SHARED_DOMAIN_PREAMBLE = """The current prompt controls the verdict. Each task guide can omit requirements
or describe just one way of meeting them. Use the following advice only where it fits.
1. Derive the answer and allowed changes from input/prompt.txt and input/first_frame.png.
   Solve the instance independently. Identify the objects, targets, labels and constraints.
   For each required action, determine the visible evidence that would distinguish it from
   a shortcut with a similar final image.
2. Check the delivered result, including its location, identity and persistence. Inspect a tight
   crop alongside the original when needed. Use contours, area and color rather than a bounding
   box alone. Distinguish real changes from compression noise.
3. Use python tools/observe.py and view_image, or analyze frames in Python. If the task asks to
   show actions in order, locate each transition in time. A simultaneous reveal proves only
   the result. If only the result is specified, allow any process consistent with the task.
   Compare untouched regions throughout. Revisit ambiguous changes at full resolution.
4. Check every explicit constraint against frame evidence. Accept alternative solutions that
   satisfy the prompt. Cite the frames and the actual discrepancy when rejecting."""


def find_nonvisual_requirement(text: str) -> str | None:
    negation = re.compile(
        r"\b(?:without (?:demanding|requiring)|do not require|never require) "
        r"(?:(?:[\w-]+ ){0,4}[\w-]+, ){0,5}(?:(?:or|and) )?$",
        re.IGNORECASE,
    )
    for pattern in BANNED_MEDIUM_PATTERNS:
        for match in re.finditer(pattern, text, re.IGNORECASE):
            if not negation.search(text[: match.start()]):
                return pattern
    return None


def validate_check_card(card: CheckCard) -> None:
    text = " ".join([card.title, card.scope, *card.checks, card.inspect])
    if len(text.encode("utf-8")) > MAX_CARD_BYTES or len(text.split()) > MAX_CARD_WORDS:
        raise ValueError("Shorten check card below 210 words.")
    if re.search(
        r"input/(?:a|b|c|d|e|probe)/|scratch/|[GO]-\d+\b|example [a-e]\b", text, re.IGNORECASE
    ):
        raise ValueError("Remove references to specific training files or examples.")
    for pattern, reason in INSTANCE_LEAKAGE_PATTERNS:
        if re.search(pattern, text, re.IGNORECASE):
            raise ValueError(f"Rephrase check card without {reason}.")


def parse_skill_frontmatter(markdown: str) -> tuple[str, str, str]:
    match = re.match(r"\A---\n(.*?)\n---\n(.+)", markdown, re.DOTALL)
    if not match:
        raise ValueError("SKILL.md must begin with YAML frontmatter followed by a body")
    raw_fm, body = match.group(1), match.group(2).strip()
    if not body:
        raise ValueError("SKILL.md body must be non-empty")
    try:
        meta = yaml.safe_load(raw_fm)
    except yaml.YAMLError as exc:
        raise ValueError("Invalid YAML frontmatter in SKILL.md") from exc
    if not isinstance(meta, dict):
        raise TypeError("SKILL.md frontmatter must be a mapping")
    name = meta.get("name")
    desc = meta.get("description")
    if (
        not isinstance(name, str)
        or not re.fullmatch(r"[a-z0-9]+(?:-[a-z0-9]+)*", name)
        or len(name) > 64
    ):
        raise ValueError(f"Invalid skill name: {name!r}")
    if not isinstance(desc, str) or not desc.strip():
        raise ValueError("SKILL.md frontmatter requires a non-empty description")
    if re.search(r"\[TODO\s*:", markdown, re.IGNORECASE):
        raise ValueError("SKILL.md contains an unfinished TODO placeholder")
    return raw_fm.strip(), name, desc.strip()


def directory_sha256(root: Path) -> str:
    digest = hashlib.sha256()
    for path in sorted(p for p in root.rglob("*") if p.is_file()):
        digest.update(path.relative_to(root).as_posix().encode("utf-8"))
        digest.update(b"\0")
        digest.update(path.read_bytes())
        digest.update(b"\0")
    return digest.hexdigest()


def _partition_cards(members: list[str], cards: dict[str, CheckCard]) -> Iterator[list[str]]:
    current: list[str] = []
    size = 0
    for key in members:
        add = len(cards[key].to_markdown().encode("utf-8")) + 2
        if current and size + add > MAX_LEAF_PARTITION_BYTES:
            yield current
            current, size = [], 0
        current.append(key)
        size += add
    if current:
        yield current


def validate_domain_plan(plan: dict[str, Any], family_keys: set[str]) -> None:
    domains = plan.get("domains")
    if not isinstance(domains, list) or not 1 <= len(domains) <= MAX_TOP_LEVEL_DOMAINS:
        raise ValueError(f"Expected 1 to {MAX_TOP_LEVEL_DOMAINS} top-level domains.")

    covered: list[str] = []
    seen_names: set[str] = set()
    for domain in domains:
        name = domain.get("name", "")
        if name in seen_names or not re.fullmatch(r"[a-z][a-z0-9-]{1,46}", name):
            raise ValueError(f"Invalid or duplicate domain slug: {name!r}")
        seen_names.add(name)

        desc = str(domain.get("description", "")).strip()
        if not 6 <= len(desc) <= MAX_DESCRIPTION_CHARS:
            raise ValueError(f"Domain {name!r} description must be 6-{MAX_DESCRIPTION_CHARS} chars.")

        tips = domain.get("tips")
        if (
            not isinstance(tips, list)
            or not tips
            or not all(isinstance(t, str) and t.strip() for t in tips)
        ):
            raise ValueError(f"Domain {name!r} must include non-empty operational tips.")

        leaves = domain.get("leaves")
        if not isinstance(leaves, list) or not leaves:
            raise ValueError(f"Domain {name!r} must include at least one leaf.")

        public = " ".join([name, desc, *tips, *(str(leaf.get("when", "")) for leaf in leaves)])
        if re.search(r"\bf\d{2}\b|\b[GO]-\d+\b|input/f\d+|scratch/", public, re.IGNORECASE):
            raise ValueError(f"Remove training identifiers or paths in domain {name!r}.")
        for pattern, reason in INSTANCE_LEAKAGE_PATTERNS:
            if re.search(pattern, public, re.IGNORECASE):
                raise ValueError(f"Remove {reason} in domain {name!r}.")

        for leaf in leaves:
            when = str(leaf.get("when", "")).strip()
            members = leaf.get("members")
            if not when or not isinstance(members, list) or not members:
                raise ValueError(f"Each leaf in {name!r} requires 'when' and non-empty 'members'.")
            covered.extend(members)

    if set(covered) != family_keys or len(covered) != len(family_keys):
        missing = sorted(family_keys - set(covered))
        extra = sorted(set(covered) - family_keys)
        dups = sorted({k for k in covered if covered.count(k) > 1})
        raise ValueError(
            f"Domain plan partition mismatch: missing={missing}, extra={extra}, dups={dups}"
        )


class SkillTree:
    """Frozen hierarchical verification skill tree (domains -> leaves)."""

    def __init__(self, root: Path, *, validate: bool = True, structured: bool = True) -> None:
        self.root = Path(root).resolve()
        if not self.root.is_dir():
            raise FileNotFoundError(f"Skill tree directory not found: {self.root}")
        if validate:
            report = self.validate(structured=structured)
            if not report.passed:
                raise ValueError(f"Invalid skill tree at {self.root}: {report.violations}")

    @property
    def domains(self) -> list[str]:
        return sorted(p.parent.name for p in self.root.glob("*/SKILL.md"))

    @property
    def leaves(self) -> list[str]:
        return sorted(p.relative_to(self.root).as_posix() for p in self.root.glob("*/checks/*.md"))

    @property
    def sha256(self) -> str:
        return directory_sha256(self.root)

    def copy_into(self, destination: Path) -> Path:
        destination.mkdir(parents=True, exist_ok=True)
        for src in sorted(self.root.rglob("*")):
            if src.is_symlink():
                raise ValueError(f"Check tree must not contain symlinks: {src}")
            if src.is_file():
                dst = destination / src.relative_to(self.root)
                dst.parent.mkdir(parents=True, exist_ok=True)
                shutil.copyfile(src, dst)
        return destination

    def validate(self, *, structured: bool = True) -> TreeValidationReport:
        violations: list[str] = []
        skill_files = sorted(self.root.glob("*/SKILL.md"))
        all_md = sorted(p for p in self.root.rglob("*.md") if p.is_file())
        leaf_files = sorted(self.root.glob("*/checks/*.md"))

        if not skill_files:
            violations.append(f"No top-level */SKILL.md found in {self.root}")

        max_bytes = 0
        for md in all_md:
            if md.is_symlink():
                violations.append(f"Symlink disallowed: {md}")
                continue
            size = md.stat().st_size
            rel = md.relative_to(self.root).as_posix()
            max_bytes = max(max_bytes, size)
            if size > MAX_FILE_BYTES:
                violations.append(f"File exceeds {MAX_FILE_BYTES}B cap: {rel} ({size}B)")
            text = md.read_text(encoding="utf-8")
            if pat := find_nonvisual_requirement(text):
                violations.append(f"Banned non-visual requirement {pat} in {rel}")
            for target in re.findall(r"\[[^\]]+\]\(([^)#]+)\)", text):
                if target.startswith(("http://", "https://", "file://")):
                    continue
                resolved = (md.parent / target).resolve()
                if not resolved.is_relative_to(self.root) or not resolved.is_file():
                    violations.append(f"Broken relative link {target!r} in {rel}")

        seen_names: set[str] = set()
        frontmatter_chars = 0
        for sf in skill_files:
            rel = sf.relative_to(self.root).as_posix()
            try:
                raw_fm, name, desc = parse_skill_frontmatter(sf.read_text(encoding="utf-8"))
            except (ValueError, TypeError) as exc:
                violations.append(f"Frontmatter error in {rel}: {exc}")
                continue
            frontmatter_chars += len(raw_fm)
            if name in seen_names:
                violations.append(f"Duplicate domain name {name!r} in {rel}")
            seen_names.add(name)
            if len(desc) > MAX_DESCRIPTION_CHARS:
                violations.append(
                    f"Description exceeds {MAX_DESCRIPTION_CHARS} chars in {rel} ({len(desc)})"
                )

        if structured:
            if len(skill_files) > MAX_TOP_LEVEL_DOMAINS:
                violations.append(
                    f"Top-level domains ({len(skill_files)}) exceed cap ({MAX_TOP_LEVEL_DOMAINS})"
                )
            if frontmatter_chars > MAX_CATALOG_FRONTMATTER_CHARS:
                violations.append(
                    f"Catalog frontmatter ({frontmatter_chars} chars) exceeds "
                    f"{MAX_CATALOG_FRONTMATTER_CHARS} char budget"
                )

        return TreeValidationReport(
            root=str(self.root),
            domain_count=len(skill_files),
            leaf_count=len(leaf_files),
            total_files=len(all_md),
            max_file_bytes=max_bytes,
            frontmatter_chars=frontmatter_chars,
            sha256=directory_sha256(self.root),
            violations=violations,
        )

    @classmethod
    def compile(
        cls,
        plan: dict[str, Any],
        cards: dict[str, CheckCard],
        target_dir: Path,
        *,
        structured: bool = True,
    ) -> tuple[CheckTree, dict[str, str]]:
        for card in cards.values():
            validate_check_card(card)
        validate_domain_plan(plan, set(cards))

        target_dir = Path(target_dir)
        target_dir.mkdir(parents=True, exist_ok=True)
        mapping: dict[str, str] = {}

        for domain in plan["domains"]:
            name = domain["name"]
            folder = target_dir / name
            (folder / "checks").mkdir(parents=True, exist_ok=False)
            lines = [
                "---",
                f"name: {name}",
                f"description: {json.dumps(domain['description'].strip(), ensure_ascii=False)}",
                "---",
                "",
                SHARED_DOMAIN_PREAMBLE,
                "",
                "## Evidence to check",
                *(f"- {tip.strip()}" for tip in domain["tips"]),
                "",
                "## Choose a matching task",
                (
                    "Read at most one matching file below in full. Match both the rules and how the "
                    "answer is delivered. If no leaf fits, use the prompt and shared checks above."
                ),
                "",
            ]
            leaf_idx = 0
            for leaf in domain["leaves"]:
                for group in _partition_cards(leaf["members"], cards):
                    leaf_idx += 1
                    rel_leaf = f"checks/{leaf_idx:02d}.md"
                    heading = (
                        leaf["when"].strip()
                        if len(group) == len(leaf["members"])
                        else ", ".join(cards[k].title for k in group)
                    )
                    lines.append(f"- [{heading}]({rel_leaf})")
                    parts = [
                        (
                            "Apply each line only if it agrees with the current task. Keep the exact "
                            "target, extent, order and endpoint required by the prompt even when the "
                            "guide omits a condition or suggests a different one. Allow other drawing "
                            "styles and timings where the task leaves them open."
                        )
                    ]
                    if len(group) > 1:
                        parts.append(
                            "These are alternatives. Select the matching variant, never "
                            "require all of them together."
                        )
                    for key in group:
                        parts.append(cards[key].to_markdown())
                        mapping[key] = f"{name}/{rel_leaf}"
                    (folder / rel_leaf).write_text("\n\n".join(parts) + "\n", encoding="utf-8")
            (folder / "SKILL.md").write_text("\n".join(lines) + "\n", encoding="utf-8")

        return cls(target_dir, validate=True, structured=structured), mapping


CheckTree = SkillTree
