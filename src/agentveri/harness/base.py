"""Minimal protocol defining how Video-Verifier talks to any tool-using agent harness."""

from __future__ import annotations

from dataclasses import dataclass, field
from pathlib import Path
from typing import Any, Protocol


@dataclass(frozen=True)
class HarnessResponse:
    """Normalized execution receipt returned by a harness after one isolated session."""

    final_message: str
    exit_code: int
    elapsed_seconds: float
    thread_id: str | None = None
    timed_out: bool = False
    usage: dict[str, Any] = field(default_factory=dict)
    audit: dict[str, Any] = field(default_factory=dict)
    error: str | None = None


class Harness(Protocol):
    """Pluggable agent execution backend (Codex CLI, Claude Code, custom VLM tool loop, etc.)."""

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
        """Execute one isolated, multi-turn visual inspection session inside ``workspace``."""
        ...
