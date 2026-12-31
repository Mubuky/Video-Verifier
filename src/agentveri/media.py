"""Video preparation helpers for offline skill learning and online verification."""

from __future__ import annotations

from pathlib import Path

import cv2
from PIL import Image, ImageDraw, ImageOps

from agentveri.tools.observe import contact_sheet

__all__ = [
    "contact_sheet",
    "extract_first_frame",
    "make_static_probe",
    "make_visual_index",
    "probe_video",
]


def probe_video(video: Path) -> dict[str, float | int]:
    """Return frame count, fps, width, and height of a video."""
    cap = cv2.VideoCapture(str(video))
    try:
        frames = int(cap.get(cv2.CAP_PROP_FRAME_COUNT))
        fps = float(cap.get(cv2.CAP_PROP_FPS))
        width = int(cap.get(cv2.CAP_PROP_FRAME_WIDTH))
        height = int(cap.get(cv2.CAP_PROP_FRAME_HEIGHT))
        if not cap.isOpened() or frames < 1 or fps <= 0:
            raise ValueError(f"Unreadable video: {video}")
        return {"frames": frames, "fps": fps, "width": width, "height": height}
    finally:
        cap.release()


def extract_first_frame(video: Path, output: Path) -> Path:
    """Decode frame 0 of a video and save it as PNG."""
    cap = cv2.VideoCapture(str(video))
    try:
        ok, frame = cap.read()
        if not ok:
            raise ValueError(f"Could not read frame 0 from {video}")
        output.parent.mkdir(parents=True, exist_ok=True)
        Image.fromarray(cv2.cvtColor(frame, cv2.COLOR_BGR2RGB)).save(output)
        return output
    finally:
        cap.release()


def make_static_probe(reference_video: Path, output_video: Path) -> Path:
    """Create a static probe clip repeating frame 0 with identical geometry and timing."""
    cap = cv2.VideoCapture(str(reference_video))
    try:
        frames = int(cap.get(cv2.CAP_PROP_FRAME_COUNT))
        fps = float(cap.get(cv2.CAP_PROP_FPS))
        ok, first = cap.read()
        if not ok or frames < 1 or fps <= 0:
            raise ValueError(f"Could not build static probe from {reference_video}")
        h, w = first.shape[:2]
        output_video.parent.mkdir(parents=True, exist_ok=True)
        writer = cv2.VideoWriter(
            str(output_video),
            cv2.VideoWriter_fourcc(*"mp4v"),
            fps,
            (w, h),
        )
        try:
            for _ in range(frames):
                writer.write(first)
        finally:
            writer.release()
        return output_video
    finally:
        cap.release()


def make_visual_index(input_dir: Path, family_keys: list[str], *, per_page: int = 4) -> list[Path]:
    """Build compact multi-family visual index sheets pairing first frame and 12-frame overview."""
    pages: list[Path] = []
    for start in range(0, len(family_keys), per_page):
        chunk = family_keys[start : start + per_page]
        page = Image.new("RGB", (920, 418 * len(chunk)), "white")
        draw = ImageDraw.Draw(page)
        for idx, key in enumerate(chunk):
            top = idx * 418
            draw.rectangle((0, top, 919, top + 24), fill="#e4eef6")
            draw.text((12, top + 4), f"{key} / a", fill="black")
            for name, x, width in (("first.png", 2, 388), ("overview.png", 412, 500)):
                with Image.open(input_dir / key / "a" / name) as img:
                    tile = ImageOps.pad(img.convert("RGB"), (width, 388), color="white")
                    page.paste(tile, (x, top + 27))
        out = input_dir / f"index-{len(pages) + 1:02d}.png"
        page.save(out)
        pages.append(out)
    return pages
