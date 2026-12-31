"""Tests for CodexHarness command assembly, model switching, and immutability checks."""

from __future__ import annotations

from pathlib import Path

import pytest

from agentveri.harness.codex import CodexConfig, CodexHarness, _snapshot_tree


def test_codex_command_custom_endpoint(tmp_path: Path):
    ws = tmp_path / "ws"
    ws.mkdir()
    out = tmp_path / "out"
    out.mkdir()
    img1 = tmp_path / "first.png"
    img2 = tmp_path / "overview.png"
    img1.write_bytes(b"png1")
    img2.write_bytes(b"png2")
    schema = out / "result-schema.json"
    schema.write_text("{}", encoding="utf-8")

    harness = CodexHarness(
        CodexConfig(
            model="custom-vlm",
            base_url="http://127.0.0.1:8000/v1",
            wire_api="chat",
            codex_bin="/usr/bin/codex",
            env_key="OPENAI_API_KEY",
        )
    )
    cmd = harness.build_command(
        workspace=ws,
        output_dir=out,
        images=[img1, img2],
        schema_path=schema,
    )
    assert cmd[:2] == ["/usr/bin/codex", "exec"]
    assert "--ignore-user-config" in cmd
    assert "--output-schema" in cmd
    assert cmd.count("--image") == 2
    assert cmd[-1] == "-"
    assert any('model="custom-vlm"' in arg for arg in cmd)
    assert any('wire_api="chat"' in arg for arg in cmd)
    assert any("env_key=" in arg for arg in cmd)


def test_codex_command_default_openai_omits_custom_provider(tmp_path: Path):
    ws = tmp_path / "ws"
    ws.mkdir()
    out = tmp_path / "out"
    out.mkdir()
    harness = CodexHarness(CodexConfig(model="gpt-5", sandbox="workspace-write"))
    cmd = harness.build_command(workspace=ws, output_dir=out, images=[])
    assert "--sandbox" in cmd
    assert any('model="gpt-5"' in arg for arg in cmd)
    assert not any("model_provider=" in arg for arg in cmd)


def test_codex_config_from_env_requires_model(monkeypatch: pytest.MonkeyPatch):
    monkeypatch.delenv("VIDEO_VERIFIER_MODEL", raising=False)
    monkeypatch.delenv("AGENTVERI_MODEL", raising=False)
    with pytest.raises(ValueError, match="VIDEO_VERIFIER_MODEL"):
        CodexConfig.from_env()


def test_codex_config_env_precedence_and_reasoning_effort(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path
):
    monkeypatch.setenv("AGENTVERI_MODEL", "fallback-model")
    monkeypatch.setenv("VIDEO_VERIFIER_MODEL", "primary-model")
    monkeypatch.setenv("VIDEO_VERIFIER_REASONING_EFFORT", "low")
    cfg = CodexConfig.from_env()
    assert cfg.model == "primary-model"
    assert cfg.reasoning_effort == "low"
    cmd = CodexHarness(cfg).build_command(workspace=tmp_path, output_dir=tmp_path, images=[])
    assert any('model_reasoning_effort="low"' in arg for arg in cmd)


def test_snapshot_detects_input_mutation(tmp_path: Path):
    (tmp_path / "input").mkdir()
    prompt_file = tmp_path / "input" / "prompt.txt"
    prompt_file.write_text("original", encoding="utf-8")
    before = _snapshot_tree(tmp_path, ("input",))
    prompt_file.write_text("tampered", encoding="utf-8")
    after = _snapshot_tree(tmp_path, ("input",))
    assert before != after
