"""Tests for video frame extraction, contact sheets, and static probe generation."""

from __future__ import annotations

from pathlib import Path

import cv2
import numpy as np

from agentveri.media import contact_sheet, extract_first_frame, make_static_probe, probe_video


def _write_synthetic_video(path: Path, *, frames: int = 16, size: int = 64) -> Path:
    writer = cv2.VideoWriter(str(path), cv2.VideoWriter_fourcc(*"mp4v"), 8.0, (size, size))
    try:
        for i in range(frames):
            img = np.full((size, size, 3), 240, dtype=np.uint8)
            cv2.circle(img, (10 + i * 3, size // 2), 6, (0, 0, 220), -1)
            writer.write(img)
    finally:
        writer.release()
    return path


def test_video_helpers_roundtrip(tmp_path: Path):
    video = _write_synthetic_video(tmp_path / "clip.mp4")
    info = probe_video(video)
    assert info["frames"] == 16
    assert info["width"] == 64

    first = extract_first_frame(video, tmp_path / "first.png")
    assert first.is_file()

    sheet_meta = contact_sheet(video, tmp_path / "overview.png")
    assert sheet_meta["frames"] == 16
    assert (tmp_path / "overview.png").is_file()

    crop_meta = contact_sheet(video, tmp_path / "crop.png", [0, 8, 15], crop=(0, 0, 32, 32))
    assert crop_meta["indices"] == [0, 8, 15]
    assert (tmp_path / "crop.png").is_file()

    probe = make_static_probe(video, tmp_path / "probe.mp4")
    probe_info = probe_video(probe)
    assert probe_info["frames"] == 16
