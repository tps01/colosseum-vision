"""Load bounded RGB crops from the active run or an explicit fixture."""

from __future__ import annotations

from pathlib import Path
from typing import TYPE_CHECKING

from colosseum.context import get_context
from PIL import Image

if TYPE_CHECKING:
    from collections.abc import Sequence

MAX_PIXELS = 33_177_600  # 8K UHD


def resolve(path: str) -> Path:
    base = get_context().output_dir or Path.cwd()
    return (base / path).resolve()


def box(region: Sequence[int], size: tuple[int, int]) -> tuple[int, int, int, int]:
    x, y, w, h = region
    if not all(type(i) is int for i in region) or min(x, y) < 0 or min(w, h) < 1 or x + w > size[0] or y + h > size[1]:
        raise ValueError("Region must fit within the image in pixels")
    return x, y, x + w, y + h


def read(path: Path) -> Image.Image:
    with Image.open(path, formats=["PNG"]) as image:
        if image.width * image.height > MAX_PIXELS or getattr(image, "is_animated", False):
            raise ValueError("Expected a single PNG up to 8K")
        alpha = "A" in image.getbands() or "transparency" in image.info
        if alpha and image.convert("RGBA").getchannel("A").getextrema()[0] != 255:
            raise ValueError("Transparent pixels are ambiguous")
        rgb: Image.Image = image.convert("RGB")
        return rgb
