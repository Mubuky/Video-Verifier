"""Stage 2: Online agentic video verification (single-video and resumable parallel batch)."""

from __future__ import annotations

import json
import shutil
import tempfile
from concurrent.futures import ThreadPoolExecutor, as_completed
from pathlib import Path

from agentveri.harness.base import Harness
from agentveri.media import contact_sheet, extract_first_frame
from agentveri.parser import parse_verification_result
from agentveri.prompts import build_verify_prompt, verification_schema
from agentveri.tools import observe as observe_tool
from agentveri.tree import CheckTree
from agentveri.types import VerificationChecks, VerificationResult, VideoCase


class VideoVerifier:
    """Agentic visual verifier decoupling what to check (SkillTree) from where to look (Harness)."""

    def __init__(
        self,
        harness: Harness,
        *,
        tree: CheckTree | Path | None = None,
        binary: bool = False,
        retries: int = 0,
        timeout_seconds: float | None = None,
    ) -> None:
        self.harness = harness
        self.tree = tree if isinstance(tree, CheckTree) or tree is None else CheckTree(tree)
        self.binary = binary
        self.retries = retries
        self.timeout_seconds = timeout_seconds

    def _prepare_workspace(self, case: VideoCase, session_dir: Path) -> tuple[Path, str, list[Path]]:
        workspace = session_dir / "workspace"
        inputs = workspace / "input"
        tools = workspace / "tools"
        inputs.mkdir(parents=True, exist_ok=True)
        tools.mkdir(parents=True, exist_ok=True)
        (workspace / "scratch").mkdir(parents=True, exist_ok=True)

        if not case.video_path.is_file():
            raise FileNotFoundError(f"Video not found: {case.video_path}")

        shutil.copyfile(case.video_path, inputs / "candidate.mp4")
        (inputs / "prompt.txt").write_text(case.prompt.strip() + "\n", encoding="utf-8")

        first_frame = inputs / "first_frame.png"
        if case.first_frame_path is not None:
            shutil.copyfile(case.first_frame_path, first_frame)
        else:
            extract_first_frame(inputs / "candidate.mp4", first_frame)

        if case.rules:
            (inputs / "task_rules.json").write_text(
                json.dumps({"rules": case.rules}, indent=2) + "\n", encoding="utf-8"
            )

        shutil.copyfile(observe_tool.__file__, tools / "observe.py")
        overview = inputs / "overview.png"
        meta = contact_sheet(inputs / "candidate.mp4", overview)
        meta["image"] = "input/overview.png"
        (inputs / "video.json").write_text(json.dumps(meta, indent=2) + "\n", encoding="utf-8")

        if self.tree is not None:
            self.tree.copy_into(workspace / ".agents" / "skills")

        prompt = build_verify_prompt(
            has_tree=self.tree is not None,
            has_rules=bool(case.rules),
            binary=self.binary,
        )
        return workspace, prompt, [first_frame, overview]

    def _verify_once(self, case: VideoCase, session_dir: Path) -> VerificationResult:
        try:
            workspace, prompt, images = self._prepare_workspace(case, session_dir)
        except FileNotFoundError as exc:
            return VerificationResult(
                case_id=case.case_id,
                run_status="media_missing",
                judgment=None,
                checks=None,
                issue=str(exc),
            )
        except (OSError, ValueError, RuntimeError) as exc:
            return VerificationResult(
                case_id=case.case_id,
                run_status="execution_error",
                judgment=None,
                checks=None,
                issue=f"Workspace preparation failed: {exc}",
            )

        resp = self.harness.run_session(
            workspace=workspace,
            prompt=prompt,
            images=images,
            output_dir=session_dir,
            output_schema=verification_schema(binary=self.binary),
            timeout_seconds=self.timeout_seconds,
        )
        if resp.error:
            return VerificationResult(
                case_id=case.case_id,
                run_status="execution_error",
                judgment=None,
                checks=None,
                issue=resp.error,
                elapsed_seconds=resp.elapsed_seconds,
                usage=resp.usage,
                audit=resp.audit,
            )

        try:
            run_status, judgment, checks, evidence, issue = parse_verification_result(
                resp.final_message, binary=self.binary
            )
        except ValueError as exc:
            return VerificationResult(
                case_id=case.case_id,
                run_status="execution_error",
                judgment=None,
                checks=None,
                issue=f"Invalid agent response: {exc}",
                elapsed_seconds=resp.elapsed_seconds,
                usage=resp.usage,
                audit=resp.audit,
            )

        return VerificationResult(
            case_id=case.case_id,
            run_status=run_status,
            judgment=judgment,
            checks=checks,
            evidence=evidence,
            issue=issue,
            elapsed_seconds=resp.elapsed_seconds,
            usage=resp.usage,
            audit=resp.audit,
        )

    def verify(
        self,
        target: VideoCase | Path | str,
        prompt: str | None = None,
        *,
        first_frame: Path | str | None = None,
        case_id: str | None = None,
        work_dir: Path | None = None,
    ) -> VerificationResult:
        """Verify one candidate video (accepts a ``VideoCase`` or ``(video_path, prompt)``)."""
        if isinstance(target, VideoCase):
            case = target
        else:
            if not prompt:
                raise ValueError("Provide a task prompt when passing a video path directly.")
            video_path = Path(target)
            case = VideoCase(
                case_id=case_id or video_path.stem,
                prompt=prompt,
                video_path=video_path,
                first_frame_path=Path(first_frame) if first_frame else None,
            )

        if work_dir is None:
            with tempfile.TemporaryDirectory(prefix="agentveri-run-") as tmp:
                return self.verify(case, work_dir=Path(tmp))

        last_result: VerificationResult | None = None
        for attempt in range(1, self.retries + 2):
            session_dir = work_dir if attempt == 1 else work_dir / f"attempt-{attempt}"
            result = self._verify_once(case, session_dir)
            last_result = result
            (session_dir / "result.json").write_text(
                json.dumps(result.to_dict(), indent=2) + "\n", encoding="utf-8"
            )
            if result.run_status != "execution_error":
                return result
        assert last_result is not None
        return last_result

    def verify_batch(
        self,
        cases: list[VideoCase],
        *,
        output_dir: Path,
        workers: int = 4,
        resume: bool = True,
    ) -> list[VerificationResult]:
        output_dir = Path(output_dir)
        output_dir.mkdir(parents=True, exist_ok=True)
        results_by_id: dict[str, VerificationResult] = {}

        pending: list[VideoCase] = []
        for case in cases:
            saved = output_dir / case.case_id / "result.json"
            if resume and saved.is_file():
                data = json.loads(saved.read_text(encoding="utf-8"))
                checks_raw = data.get("checks")
                checks = VerificationChecks(**checks_raw) if isinstance(checks_raw, dict) else None
                results_by_id[case.case_id] = VerificationResult(
                    case_id=data["case_id"],
                    run_status=data["run_status"],
                    judgment=data["judgment"],
                    checks=checks,
                    evidence=data.get("evidence", []),
                    issue=data.get("issue"),
                    elapsed_seconds=data.get("elapsed_seconds", 0.0),
                    usage=data.get("usage", {}),
                    audit=data.get("audit", {}),
                )
            else:
                pending.append(case)

        def _flush() -> None:
            ordered = [
                results_by_id[c.case_id].to_dict() for c in cases if c.case_id in results_by_id
            ]
            tmp = output_dir / "results.json.tmp"
            tmp.write_text(json.dumps(ordered, indent=2) + "\n", encoding="utf-8")
            tmp.replace(output_dir / "results.json")

        if pending:
            with ThreadPoolExecutor(max_workers=max(1, workers)) as pool:
                futures = {
                    pool.submit(self.verify, case, work_dir=output_dir / case.case_id): case
                    for case in pending
                }
                for future in as_completed(futures):
                    case = futures[future]
                    results_by_id[case.case_id] = future.result()
                    _flush()
        else:
            _flush()

        return [results_by_id[c.case_id] for c in cases]


AgentVeri = VideoVerifier
