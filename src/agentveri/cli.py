"""Command-line interface for Video-Verifier (`video-verifier` / `agentveri`)."""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

from agentveri.harness.codex import CodexConfig, CodexHarness
from agentveri.learner import SkillTreeLearner
from agentveri.tools.observe import _parse_crop, contact_sheet
from agentveri.tree import SkillTree
from agentveri.types import DemoExample, VideoCase
from agentveri.verifier import VideoVerifier


def _harness_from_args(args: argparse.Namespace) -> CodexHarness:
    defaults = CodexConfig.from_env(model=args.model)
    return CodexHarness(
        CodexConfig(
            model=defaults.model,
            base_url=args.base_url if args.base_url is not None else defaults.base_url,
            wire_api=args.wire_api or defaults.wire_api,
            env_key=args.api_key_env if args.api_key_env is not None else defaults.env_key,
            codex_bin=args.codex_bin or defaults.codex_bin,
            timeout_seconds=args.timeout if args.timeout is not None else defaults.timeout_seconds,
            sandbox="workspace-write" if args.no_sandbox else "isolated",
            reasoning_effort=(
                args.reasoning_effort
                if args.reasoning_effort is not None
                else defaults.reasoning_effort
            ),
        )
    )


def _add_codex_args(parser: argparse.ArgumentParser) -> None:
    parser.add_argument("--model", help="Model name (env: VIDEO_VERIFIER_MODEL)")
    parser.add_argument("--base-url", default=None, help="API base URL (env: VIDEO_VERIFIER_BASE_URL)")
    parser.add_argument("--wire-api", choices=["responses", "chat"], default=None)
    parser.add_argument(
        "--reasoning-effort",
        default=None,
        help="Optional reasoning effort passed to Codex CLI (env: VIDEO_VERIFIER_REASONING_EFFORT)",
    )
    parser.add_argument("--codex-bin", help="Codex CLI binary (env: CODEX_BIN)")
    parser.add_argument("--api-key-env", default=None, help="Env var holding API key")
    parser.add_argument("--timeout", type=float, default=None, help="Per-session timeout (s)")
    parser.add_argument("--no-sandbox", action="store_true", help="Use workspace-write sandbox")


def _cmd_verify(args: argparse.Namespace) -> int:
    prompt = args.prompt_file.read_text(encoding="utf-8").strip() if args.prompt_file else args.prompt
    if not prompt:
        raise SystemExit("Provide --prompt or --prompt-file.")
    verifier = VideoVerifier(
        _harness_from_args(args),
        tree=args.tree,
        binary=args.binary,
        retries=args.retries,
    )
    result = verifier.verify(
        args.video,
        prompt,
        first_frame=args.first_frame,
        case_id=args.case_id,
        work_dir=args.work_dir,
    )
    print(json.dumps(result.to_dict(), indent=2, ensure_ascii=False))
    return 0 if result.run_status == "ok" else 2


def _cmd_batch(args: argparse.Namespace) -> int:
    manifest = args.manifest.resolve()
    cases = [
        VideoCase.from_dict(json.loads(line), base_dir=manifest.parent)
        for line in manifest.read_text(encoding="utf-8").splitlines()
        if line.strip()
    ]
    verifier = VideoVerifier(
        _harness_from_args(args),
        tree=args.tree,
        binary=args.binary,
        retries=args.retries,
    )
    results = verifier.verify_batch(
        cases,
        output_dir=args.output_dir,
        workers=args.workers,
        resume=not args.no_resume,
    )
    passed = sum(r.passed for r in results)
    errors = sum(r.run_status != "ok" for r in results)
    print(json.dumps({"total": len(results), "passed": passed, "errors": errors}, indent=2))
    return 0


def _cmd_learn(args: argparse.Namespace) -> int:
    manifest = args.manifest.resolve()
    raw = json.loads(manifest.read_text(encoding="utf-8"))
    demos_by_family: dict[str, list[DemoExample]] = {}
    for family, items in raw.items():
        demos_by_family[family] = [
            DemoExample(
                prompt=item["prompt"],
                video_path=(
                    Path(item["video_path"])
                    if Path(item["video_path"]).is_absolute()
                    else manifest.parent / item["video_path"]
                ),
                first_frame_path=(
                    None
                    if not item.get("first_frame_path")
                    else (
                        Path(item["first_frame_path"])
                        if Path(item["first_frame_path"]).is_absolute()
                        else manifest.parent / item["first_frame_path"]
                    )
                ),
                rules=list(item.get("rules") or []),
            )
            for item in items
        ]
    tree = SkillTreeLearner(_harness_from_args(args)).learn(
        demos_by_family,
        work_dir=args.work_dir,
        output_tree_dir=args.output_tree,
        workers=args.workers,
    )
    print(json.dumps(tree.validate().to_dict(), indent=2))
    return 0


def _cmd_validate_tree(args: argparse.Namespace) -> int:
    report = SkillTree(args.tree, validate=False).validate(structured=not args.flat)
    print(json.dumps(report.to_dict(), indent=2))
    return 0 if report.passed else 1


def _cmd_observe(args: argparse.Namespace) -> int:
    indices = [int(x) for x in args.frames.split(",")] if args.frames else None
    meta = contact_sheet(args.video, args.output, indices, crop=_parse_crop(args.crop))
    print(json.dumps(meta, indent=2))
    return 0


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(
        prog="video-verifier",
        description="Video-Verifier: agentic visual verification for video generation reasoning.",
    )
    sub = parser.add_subparsers(dest="command", required=True)

    p_verify = sub.add_parser("verify", help="Verify a single candidate video.")
    p_verify.add_argument("--video", type=Path, required=True)
    p_verify.add_argument("--prompt", default="")
    p_verify.add_argument("--prompt-file", type=Path, default=None)
    p_verify.add_argument("--first-frame", type=Path, default=None)
    p_verify.add_argument("--case-id", default=None)
    p_verify.add_argument("--tree", type=Path, default=None)
    p_verify.add_argument("--work-dir", type=Path, default=None)
    p_verify.add_argument("--binary", action="store_true")
    p_verify.add_argument("--retries", type=int, default=0)
    _add_codex_args(p_verify)
    p_verify.set_defaults(func=_cmd_verify)

    p_batch = sub.add_parser("batch", help="Verify a JSONL manifest of videos in parallel.")
    p_batch.add_argument("--manifest", type=Path, required=True)
    p_batch.add_argument("--output-dir", type=Path, required=True)
    p_batch.add_argument("--tree", type=Path, default=None)
    p_batch.add_argument("--workers", type=int, default=4)
    p_batch.add_argument("--binary", action="store_true")
    p_batch.add_argument("--retries", type=int, default=1)
    p_batch.add_argument("--no-resume", action="store_true")
    _add_codex_args(p_batch)
    p_batch.set_defaults(func=_cmd_batch)

    p_learn = sub.add_parser("learn", help="Learn and freeze a skill tree from demonstrations.")
    p_learn.add_argument("--manifest", type=Path, required=True)
    p_learn.add_argument("--work-dir", type=Path, required=True)
    p_learn.add_argument("--output-tree", type=Path, required=True)
    p_learn.add_argument("--workers", type=int, default=4)
    _add_codex_args(p_learn)
    p_learn.set_defaults(func=_cmd_learn)

    p_val = sub.add_parser("validate-tree", help="Audit a skill tree against guardrails.")
    p_val.add_argument("tree", type=Path)
    p_val.add_argument("--flat", action="store_true")
    p_val.set_defaults(func=_cmd_validate_tree)

    p_obs = sub.add_parser("observe", help="Generate a timestamped frame contact sheet.")
    p_obs.add_argument("--video", type=Path, required=True)
    p_obs.add_argument("--output", type=Path, required=True)
    p_obs.add_argument("--frames", help="Comma-separated zero-based frame indices")
    p_obs.add_argument("--crop", help="Optional crop box 'x,y,w,h'")
    p_obs.set_defaults(func=_cmd_observe)

    args = parser.parse_args(argv)
    return int(args.func(args))


if __name__ == "__main__":
    sys.exit(main())
