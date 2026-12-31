#!/usr/bin/env python3
"""Task-independent video frame inspection tool.

Designed to run standalone inside an isolated agent workspace:
    python tools/observe.py --video input/candidate.mp4 --frames 0,12,24 --output scratch/detail.png
    python tools/observe.py --video input/candidate.mp4 --frames 30,45 --crop 120,80,240,240 --output scratch/crop.png
"""

from __future__ import annotations

import argparse
import json
from pathlib import Path

import cv2
from PIL import Image, ImageDraw


def _parse_crop(crop: str | None) -> tuple[int, int, int, int] | None:
    if not crop:
        return None
    parts = [int(v.strip()) for v in crop.split(",")]
    if len(parts) != 4 or parts[2] <= 0 or parts[3] <= 0:
        raise ValueError("Crop must be 'x,y,w,h' with positive width and height")
    return parts[0], parts[1], parts[2], parts[3]


def contact_sheet(
    video: Path,
    output: Path,
    indices: list[int] | None = None,
    *,
    crop: tuple[int, int, int, int] | None = None,
    tile_size: int = 256,
) -> dict:
    """Render a timestamped contact sheet of selected zero-based video frames."""
    capture = cv2.VideoCapture(str(video))
    try:
        count = int(capture.get(cv2.CAP_PROP_FRAME_COUNT))
        fps = float(capture.get(cv2.CAP_PROP_FPS))
        if not capture.isOpened() or count < 1 or fps <= 0:
            raise ValueError(f"Video has no decodable timed frames: {video}")
        if indices is None:
            indices = sorted({round(i * (count - 1) / 11) for i in range(12)})
        if not indices or len(indices) > 24 or any(i < 0 or i >= count for i in indices):
            raise ValueError(f"Select 1-24 zero-based frames between 0 and {count - 1}")

        label_h = 24
        columns = min(4, len(indices))
        rows = (len(indices) + columns - 1) // columns
        sheet = Image.new("RGB", (columns * tile_size, rows * (tile_size + label_h)), "white")
        draw = ImageDraw.Draw(sheet)

        for n, index in enumerate(indices):
            capture.set(cv2.CAP_PROP_POS_FRAMES, index)
            ok, frame = capture.read()
            if not ok:
                raise ValueError(f"Could not decode frame {index}")
            rgb = cv2.cvtColor(frame, cv2.COLOR_BGR2RGB)
            picture = Image.fromarray(rgb)
            if crop is not None:
                x0, y0, cw, ch = crop
                x1 = max(0, min(picture.width - 1, x0))
                y1 = max(0, min(picture.height - 1, y0))
                x2 = max(x1 + 1, min(picture.width, x0 + cw))
                y2 = max(y1 + 1, min(picture.height, y0 + ch))
                picture = picture.crop((x1, y1, x2, y2))
            picture.thumbnail((tile_size, tile_size))
            x = (n % columns) * tile_size
            y = (n // columns) * (tile_size + label_h)
            sheet.paste(picture, (x, y + label_h))
            draw.text((x + 4, y + 4), f"frame {index} | {index / fps:.3f}s", fill="black")

        output.parent.mkdir(parents=True, exist_ok=True)
        sheet.save(output)
        return {"frames": count, "fps": fps, "indices": indices, "image": str(output)}
    finally:
        capture.release()


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--video", type=Path, default=Path("input/candidate.mp4"))
    parser.add_argument("--output", type=Path, default=Path("scratch/detail.png"))
    parser.add_argument("--frames", help="Comma-separated zero-based frame indices (1-24)")
    parser.add_argument("--crop", help="Optional crop box 'x,y,w,h' applied to each frame")
    parser.add_argument("--tile-size", type=int, default=256)
    args = parser.parse_args()
    indices = [int(x) for x in args.frames.split(",")] if args.frames else None
    result = contact_sheet(
        args.video,
        args.output,
        indices,
        crop=_parse_crop(args.crop),
        tile_size=args.tile_size,
    )
    print(json.dumps(result))


if __name__ == "__main__":
    main()
