"""Immutable data contracts for Video-Verifier (`agentveri`)."""

from __future__ import annotations

from dataclasses import asdict, dataclass, field
from pathlib import Path
from typing import Any, Literal

RunStatus = Literal["ok", "unsupported", "media_missing", "execution_error"]
Judgment = Literal["success", "failure", "unknown"]


@dataclass(frozen=True)
class VideoCase:
    """A single candidate video verification request."""

    case_id: str
    prompt: str
    video_path: Path
    first_frame_path: Path | None = None
    rules: list[str] = field(default_factory=list)
    metadata: dict[str, Any] = field(default_factory=dict)

    @classmethod
    def from_dict(cls, data: dict[str, Any], *, base_dir: Path | None = None) -> VideoCase:
        root = base_dir or Path(".")
        video = Path(data["video_path"])
        if not video.is_absolute():
            video = root / video
        first = data.get("first_frame_path")
        first_path = (Path(first) if Path(first).is_absolute() else root / first) if first else None
        rules = data.get("rules") or []
        if isinstance(rules, str):
            rules = [rules]
        return cls(
            case_id=str(data["case_id"]),
            prompt=str(data["prompt"]),
            video_path=video,
            first_frame_path=first_path,
            rules=[str(r) for r in rules],
            metadata=dict(data.get("metadata") or {}),
        )


@dataclass(frozen=True)
class DemoExample:
    """A training demonstration used during offline skill-tree learning."""

    prompt: str
    video_path: Path
    first_frame_path: Path | None = None
    rules: list[str] = field(default_factory=list)


@dataclass(frozen=True)
class SkillCard:
    """Reusable task verification skill learned offline from demonstrations."""

    title: str
    scope: str
    checks: list[str]
    inspect: str

    def to_markdown(self) -> str:
        return "\n".join(
            [
                f"## {self.title}",
                f"Applies when: {self.scope}",
                *(f"- {item}" for item in self.checks),
                f"Inspection: {self.inspect}",
            ]
        )

    def to_dict(self) -> dict[str, Any]:
        return asdict(self)


CheckCard = SkillCard


@dataclass(frozen=True)
class VerificationChecks:
    """Orthogonal verification axes for a complete video solution."""

    outcome: Judgment
    process: Judgment
    preservation: Judgment

    def to_dict(self) -> dict[str, str]:
        return {
            "outcome": self.outcome,
            "process": self.process,
            "preservation": self.preservation,
        }


@dataclass(frozen=True)
class VerificationResult:
    """Structured output returned by Video-Verifier for one candidate video."""

    case_id: str
    run_status: RunStatus
    judgment: Judgment | None
    checks: VerificationChecks | None
    evidence: list[str] = field(default_factory=list)
    issue: str | None = None
    elapsed_seconds: float = 0.0
    usage: dict[str, Any] = field(default_factory=dict)
    audit: dict[str, Any] = field(default_factory=dict)

    @property
    def passed(self) -> bool:
        return self.run_status == "ok" and self.judgment == "success"

    @property
    def reward(self) -> float:
        return 1.0 if self.passed else 0.0

    def to_dict(self) -> dict[str, Any]:
        return {
            "case_id": self.case_id,
            "run_status": self.run_status,
            "judgment": self.judgment,
            "checks": self.checks.to_dict() if self.checks else None,
            "evidence": list(self.evidence),
            "issue": self.issue,
            "reward": self.reward,
            "elapsed_seconds": self.elapsed_seconds,
            "usage": dict(self.usage),
            "audit": dict(self.audit),
        }


@dataclass(frozen=True)
class TreeValidationReport:
    """Guardrail audit summary for a compiled skill tree."""

    root: str
    domain_count: int
    leaf_count: int
    total_files: int
    max_file_bytes: int
    frontmatter_chars: int
    sha256: str
    violations: list[str] = field(default_factory=list)

    @property
    def passed(self) -> bool:
        return not self.violations

    def to_dict(self) -> dict[str, Any]:
        return {**asdict(self), "passed": self.passed}
