"""Reference Codex CLI harness supporting any model via OpenAI or compatible endpoints."""

from __future__ import annotations

import hashlib
import json
import os
import re
import signal
import subprocess
import tempfile
import time
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any, Literal

from agentveri.harness.base import HarnessResponse

SandboxMode = Literal["isolated", "workspace-write"]
WireAPI = Literal["responses", "chat"]


@dataclass(frozen=True)
class CodexConfig:
    """Model-agnostic configuration for running isolated ``codex exec`` sessions."""

    model: str
    base_url: str | None = None
    wire_api: WireAPI = "responses"
    env_key: str | None = None
    codex_bin: str = "codex"
    timeout_seconds: float = 600.0
    sandbox: SandboxMode = "isolated"
    reasoning_effort: str | None = None
    extra_config: dict[str, Any] = field(default_factory=dict)

    @classmethod
    def from_env(cls, *, model: str | None = None) -> CodexConfig:
        def _env(suffix: str, default: str = "") -> str:
            for prefix in ("VIDEO_VERIFIER_", "AGENTVERI_"):
                val = os.environ.get(f"{prefix}{suffix}", "").strip()
                if val:
                    return val
            return default

        resolved_model = model or _env("MODEL")
        if not resolved_model:
            raise ValueError(
                "Specify a model via CodexConfig(model=...), VIDEO_VERIFIER_MODEL, or AGENTVERI_MODEL."
            )
        base_url = _env("BASE_URL") or None
        wire_api_raw = _env("WIRE_API", "responses").lower()
        if wire_api_raw not in ("responses", "chat"):
            raise ValueError(
                f"VIDEO_VERIFIER_WIRE_API must be 'responses' or 'chat', got {wire_api_raw!r}"
            )
        reasoning_effort = _env("REASONING_EFFORT") or None
        env_key = "OPENAI_API_KEY" if os.environ.get("OPENAI_API_KEY") else None
        timeout_raw = _env("TIMEOUT", str(cls.timeout_seconds))
        return cls(
            model=resolved_model,
            base_url=base_url,
            wire_api=wire_api_raw,  # type: ignore[arg-type]
            env_key=env_key,
            codex_bin=os.environ.get("CODEX_BIN", cls.codex_bin),
            timeout_seconds=float(timeout_raw),
            reasoning_effort=reasoning_effort,
        )


def _snapshot_tree(workspace: Path, names: tuple[str, ...]) -> dict[str, str]:
    hashes: dict[str, str] = {}
    for name in names:
        root = workspace / name
        if not root.is_dir():
            continue
        for path in sorted(p for p in root.rglob("*") if p.is_file()):
            rel = path.relative_to(workspace).as_posix()
            hashes[rel] = hashlib.sha256(path.read_bytes()).hexdigest()
    return hashes


def _read_jsonl(path: Path) -> list[dict[str, Any]]:
    if not path.is_file():
        return []
    events: list[dict[str, Any]] = []
    for line in path.read_text(encoding="utf-8").splitlines():
        if line.strip():
            try:
                events.append(json.loads(line))
            except json.JSONDecodeError:
                continue
    return events


def _audit_codex_session(workspace: Path, thread_id: str | None) -> dict[str, Any]:
    if not thread_id:
        return {"trace_found": False}
    codex_home = Path(os.environ.get("CODEX_HOME", str(Path.home() / ".codex")))
    traces = list((codex_home / "sessions").rglob(f"*{thread_id}.jsonl"))
    if len(traces) != 1:
        return {"trace_found": False}

    view_calls: set[str] = set()
    delivered_views: set[str] = set()
    initial_images = 0
    read_skills: set[str] = set()
    read_leaves: set[str] = set()
    calls_by_id: dict[str, str] = {}

    skills_dir = workspace / ".agents" / "skills"
    skill_paths = (
        {p.parent.name: p.resolve() for p in sorted(skills_dir.glob("*/SKILL.md"))}
        if skills_dir.is_dir()
        else {}
    )

    for event in _read_jsonl(traces[0]):
        if event.get("type") != "response_item":
            continue
        item = event.get("payload", {})
        kind = item.get("type")
        if kind == "message" and item.get("role") == "user":
            initial_images += sum(p.get("type") == "input_image" for p in item.get("content", []))
        elif kind in {"function_call", "custom_tool_call"}:
            cid = item.get("call_id", "")
            calls_by_id[cid] = json.dumps(item, ensure_ascii=False)
            if item.get("name") == "view_image":
                view_calls.add(cid)
        elif kind in {"function_call_output", "custom_tool_call_output"}:
            cid = item.get("call_id", "")
            if cid in view_calls:
                parts = item.get("output", [])
                if isinstance(parts, list) and any(
                    isinstance(p, dict) and p.get("type") == "input_image" for p in parts
                ):
                    delivered_views.add(cid)
            cmd = calls_by_id.get(cid, "")
            for domain, path in skill_paths.items():
                if str(path) in cmd or f".agents/skills/{domain}/SKILL.md" in cmd:
                    read_skills.add(domain)
                for m in re.findall(rf"{re.escape(domain)}/checks/\d+\.md", cmd):
                    read_leaves.add(m)

    return {
        "trace_found": True,
        "initial_images": initial_images,
        "view_calls": len(view_calls),
        "delivered_views": len(delivered_views),
        "domains_read": sorted(read_skills),
        "leaves_read": sorted(read_leaves),
    }


class CodexHarness:
    """Executes Video-Verifier sessions via isolated ``codex exec`` invocations."""

    FROZEN_DIRS: tuple[str, ...] = ("input", "tools", ".agents")

    def __init__(self, config: CodexConfig | None = None) -> None:
        self.config = config or CodexConfig.from_env()

    def build_command(
        self,
        *,
        workspace: Path,
        output_dir: Path,
        images: list[Path],
        schema_path: Path | None = None,
    ) -> list[str]:
        cfg = self.config
        cmd = [cfg.codex_bin, "exec"]

        if cfg.sandbox == "isolated":
            exe_dir = json.dumps(str(Path(cfg.codex_bin).resolve().parent))
            cmd.extend(
                [
                    "--ignore-user-config",
                    "--disable",
                    "multi_agent",
                    "-c",
                    'default_permissions="agentveri_case"',
                    "-c",
                    'permissions.agentveri_case.extends=":workspace"',
                    "-c",
                    "permissions.agentveri_case.network.enabled=false",
                    "-c",
                    (
                        "permissions.agentveri_case.filesystem={"
                        '":root"="deny", ":minimal"="read", ":slash_tmp"="deny", '
                        '"~/.codex/tmp"="read", '
                        f'{exe_dir}="read", '
                        '":tmpdir"="write", ":workspace_roots"={input="read", tools="read"}}'
                    ),
                ]
            )
        else:
            cmd.extend(["--sandbox", "workspace-write"])

        cmd.extend(
            [
                "--json",
                "--cd",
                str(workspace.resolve()),
                "--output-last-message",
                str((output_dir / "response.txt").resolve()),
            ]
        )

        overrides: dict[str, Any] = {"model": cfg.model}
        if cfg.reasoning_effort:
            overrides["model_reasoning_effort"] = cfg.reasoning_effort
        if cfg.base_url:
            overrides["model_provider"] = "agentveri"
            overrides["model_providers.agentveri.name"] = "Video-Verifier Provider"
            overrides["model_providers.agentveri.base_url"] = cfg.base_url
            overrides["model_providers.agentveri.wire_api"] = cfg.wire_api
            if cfg.env_key:
                overrides["model_providers.agentveri.env_key"] = cfg.env_key
        overrides.update(cfg.extra_config)

        for key, value in overrides.items():
            cmd.extend(["-c", f"{key}={json.dumps(value)}"])

        if schema_path is not None:
            cmd.extend(["--output-schema", str(schema_path.resolve())])

        for image in images:
            cmd.extend(["--image", str(image.resolve())])

        cmd.append("-")
        return cmd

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
        output_dir.mkdir(parents=True, exist_ok=True)
        (workspace / "scratch").mkdir(parents=True, exist_ok=True)
        if not (workspace / ".git").exists():
            subprocess.run(["git", "init", "--quiet", str(workspace)], check=True)

        schema_path: Path | None = None
        if output_schema is not None:
            schema_path = output_dir / "result-schema.json"
            schema_path.write_text(json.dumps(output_schema, indent=2) + "\n", encoding="utf-8")

        before = _snapshot_tree(workspace, self.FROZEN_DIRS)
        cmd = self.build_command(
            workspace=workspace,
            output_dir=output_dir,
            images=images,
            schema_path=schema_path,
        )
        (output_dir / "command.json").write_text(json.dumps(cmd, indent=2) + "\n", encoding="utf-8")
        (output_dir / "prompt.txt").write_text(prompt, encoding="utf-8")

        budget = timeout_seconds if timeout_seconds is not None else self.config.timeout_seconds
        started = time.monotonic()
        timed_out = False
        exit_code = -1

        with (
            tempfile.TemporaryDirectory(prefix="agentveri-codex-") as tmpdir,
            (output_dir / "events.jsonl").open("w", encoding="utf-8") as events_file,
            (output_dir / "stderr.log").open("w", encoding="utf-8") as stderr_file,
        ):
            env = {**os.environ, "TMPDIR": tmpdir}
            with subprocess.Popen(
                cmd,
                stdin=subprocess.PIPE,
                stdout=events_file,
                stderr=stderr_file,
                text=True,
                start_new_session=True,
                env=env,
            ) as proc:
                try:
                    proc.communicate(prompt, timeout=budget)
                except subprocess.TimeoutExpired:
                    os.killpg(proc.pid, signal.SIGKILL)
                    proc.wait()
                    timed_out = True
                exit_code = proc.returncode if proc.returncode is not None else -1

        elapsed = round(time.monotonic() - started, 3)
        events = _read_jsonl(output_dir / "events.jsonl")
        threads = [e["thread_id"] for e in events if e.get("type") == "thread.started"]
        completed = [e for e in events if e.get("type") == "turn.completed"]
        thread_id = threads[0] if len(threads) == 1 else None
        usage = completed[-1].get("usage", {}) if completed else {}
        inputs_unchanged = before == _snapshot_tree(workspace, self.FROZEN_DIRS)

        audit = {
            "inputs_unchanged": inputs_unchanged,
            "completed_turn": bool(completed),
            **_audit_codex_session(workspace, thread_id),
        }

        response_path = output_dir / "response.txt"
        final_message = response_path.read_text(encoding="utf-8") if response_path.is_file() else ""

        error: str | None = None
        if timed_out:
            error = f"Codex session exceeded {budget:g}s wall-clock timeout"
        elif exit_code != 0 or not completed or thread_id is None:
            error = f"Codex session exited with code {exit_code} without completing a turn"
        elif not inputs_unchanged:
            error = "Agent modified read-only workspace inputs or skill tree"

        return HarnessResponse(
            final_message=final_message,
            exit_code=exit_code,
            elapsed_seconds=elapsed,
            thread_id=thread_id,
            timed_out=timed_out,
            usage=usage,
            audit=audit,
            error=error,
        )
