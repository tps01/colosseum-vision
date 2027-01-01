"""Calibrated indicator photometry in linear sRGB."""

from __future__ import annotations

from math import ceil
from statistics import median
from typing import TYPE_CHECKING, Any

from colosseum.context import get_context
from PIL import ImageStat

from ._images import box

if TYPE_CHECKING:
    from PIL import Image


def _linear(c: float) -> float:
    return c / 12.92 if c <= 0.04045 else ((c + 0.055) / 1.055) ** 2.4


_LINEAR = tuple(_linear(i / 255) for i in range(256))
_MAX_PATCH = 512 * 512  # Keep per-pixel analysis bounded.


def calibration(profile: str) -> dict[str, Any]:
    config = get_context().config
    if config is None:
        raise ValueError("Load [vision.indicator] first")
    rows = [row for row in config.list_items("vision.indicator") if row.get("name") == profile]
    if len(rows) != 1:
        raise ValueError("Expected one matching indicator profile")
    return config.require_item("vision.indicator", rows[0]["indicator_id"])


def _background(image: Image.Image, region: list[int], ring: int) -> list[float]:
    x, y, w, h = region
    if type(ring) is not int or not 1 <= ring <= min(w, h):
        raise ValueError("Ring must be a positive pixel width up to the shortest side")
    outer = box((x - ring, y - ring, w + 2 * ring, h + 2 * ring), image.size)
    crop = image.crop(outer)
    channels: list[list[float]] = [[], [], []]
    raw = crop.tobytes()
    for row in range(crop.height):
        for col in range(crop.width):
            if ring <= row < h + ring and ring <= col < w + ring:
                continue
            for i, values in enumerate(channels):
                values.append(_LINEAR[raw[3 * (row * crop.width + col) + i]])
    return [median(values) for values in channels]


def _landmark(image: Image.Image, p: dict[str, Any]) -> bool:
    measured = ImageStat.Stat(image.crop(box(p["landmark"], image.size))).mean
    expected = p["reference_rgb"]
    tolerance = float(p.get("tolerance", 15))
    if len(expected) != 3 or not all(0 <= c <= 255 for c in expected) or not 0 <= tolerance < 255:
        raise ValueError("Invalid landmark RGB or tolerance")
    return all(abs(m - e) <= tolerance for m, e in zip(measured, expected))


def _metrics(image: Image.Image, p: dict[str, Any]) -> tuple[float, float, float]:
    region = p["region"]
    patch = image.crop(box(region, image.size))
    count = patch.width * patch.height
    if count > _MAX_PATCH:
        raise ValueError("Indicator region exceeds 512 squared pixels")
    bg = _background(image, region, p.get("ring", 1))
    target = ("red", "green", "blue").index(p["color"])
    brightness, dominance = float(p.get("brightness", 0.12)), float(p.get("dominance", 0.08))
    if not (0 < brightness <= 1 and 0 < dominance <= 1):
        raise ValueError("Invalid indicator brightness or dominance")
    hits = 0
    total = 0.0
    peaks = []
    raw = patch.tobytes()
    for offset in range(0, len(raw), 3):
        delta = [_LINEAR[raw[offset + i]] - b for i, b in enumerate(bg)]
        total += 0.2126 * delta[0] + 0.7152 * delta[1] + 0.0722 * delta[2]
        peaks.append(max(delta))
        value = delta.pop(target)
        if value >= brightness and value - max(delta) >= dominance:
            hits += 1
    return hits / count, sorted(peaks)[ceil(count * 0.9) - 1], total / count


def classify(image: Image.Image, p: dict[str, Any]) -> dict[str, object]:
    if tuple(p["size"]) != image.size:
        raise ValueError("Image dimensions differ from calibration")
    on, off, dark = float(p.get("on_area", 0.3)), float(p.get("off_area", 0.05)), float(p.get("dark", 0.04))
    if not (0 <= off < on <= 1 and 0 <= dark < float(p.get("brightness", 0.12))):
        raise ValueError("Invalid indicator thresholds")
    area, peak, mean = _metrics(image, p)
    state, reason = "unknown", "ambiguous brightness or color"
    if not _landmark(image, p):
        reason = "landmark mismatch"
    elif area >= on:
        state, reason = "on", ""
    elif area <= off and peak <= dark:
        state, reason = "off", ""
    return {
        "state": state,
        "reason": reason,
        "area": area,
        "peak90": peak,
        "mean_delta_y": mean,
        "profile": p["name"],
        "color": p["color"],
        "revision": p.get("revision", 1),
    }
