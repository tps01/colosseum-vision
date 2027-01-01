"""Search for colored emitters, including clipped neutral cores."""

from __future__ import annotations

import math
from colorsys import rgb_to_hsv
from statistics import median
from typing import TYPE_CHECKING, Any, cast

from PIL import ImageChops

from ._images import box
from ._indicator import _LINEAR

if TYPE_CHECKING:
    from collections.abc import Sequence

    from PIL import Image

BANDS = {"red": (340, 18), "amber": (20, 44), "yellow": (46, 70), "green": (80, 165), "blue": (195, 255)}
Rect = tuple[int, int, int, int]


def _inside(h: float, band: tuple[int, int], margin: int = 0) -> bool:
    lo, hi = band
    return (h - lo + margin) % 360 <= (hi - lo) % 360 + 2 * margin + 1e-6


def _union(
    previous: list[tuple[int, int, int]],
    k: int,
    end: int,
    label: int,
    groups: dict[int, Rect],
    parent: dict[int, int],
) -> None:
    while k < len(previous) and previous[k][0] <= end:
        old = previous[k][2]
        while old in parent:
            old = parent[old]
        if old != label:
            a, b, c, _ = groups.pop(old)
            left, top, right, last = groups[label]
            groups[label] = (min(left, a), min(top, b), max(right, c), last)
            parent[old] = label
        k += 1


def _components(mask: Image.Image) -> list[Rect]:
    """Union adjacent runs, retaining bounding boxes only."""
    import re

    raw = mask.tobytes()
    width = mask.width
    previous: list[tuple[int, int, int]] = []
    groups: dict[int, Rect] = {}
    parent: dict[int, int] = {}

    def root(i: int) -> int:
        while i in parent:
            i = parent[i]
        return i

    for y in range(mask.height):
        current = []
        j = 0
        for match in re.finditer(b"[^\\x00]+", raw[y * width : (y + 1) * width]):
            x, end = match.span()
            while j < len(previous) and previous[j][1] < x:
                j += 1
            k = j
            label = y * width + x
            groups[label] = (x, y, end, y + 1)
            _union(previous, k, end, label, groups, parent)
            current.append((x, end, label))
            if len(groups) + len(parent) > 100000:
                raise ValueError("Too many candidate runs, narrow the search region")
        previous = [(a, b, root(i)) for a, b, i in current]
        parent.clear()
    return list(groups.values())


def _masks(im: Image.Image, band: tuple[int, int]) -> tuple[Image.Image, Image.Image]:
    hue, sat, val = im.convert("HSV").split()
    bright = val.point([255 if i >= 95 else 0 for i in range(256)])
    color = hue.point([255 if _inside(i * 360 / 255, band, 4) else 0 for i in range(256)])
    neutral = sat.point([255 if i <= 42 else 0 for i in range(256)])
    white = ImageChops.multiply(neutral, val.point([255 if i >= 210 else 0 for i in range(256)]))
    return ImageChops.multiply(ImageChops.subtract(color, neutral), bright), white


def _sample(im: Image.Image, cx: float, cy: float, r: float) -> list[tuple[int, tuple[float, ...]]]:
    points = []
    for i in range(32):
        angle = i * math.pi / 16
        x, y = int(cx + r * math.cos(angle)), int(cy + r * math.sin(angle))
        if 0 <= x < im.width and 0 <= y < im.height:
            points.append((i // 4, tuple(_LINEAR[c] for c in cast("tuple[int, int, int]", im.getpixel((x, y))))))
    return points


def _score(im: Image.Image, cx: float, cy: float, r: float, band: tuple[int, int]) -> tuple[int, int, float, float]:
    bg = _sample(im, cx, cy, 1.55 * r + 2)
    if not bg:
        return 0, 0, 0.0, 0.0
    ref = [median(ch) for ch in zip(*(p for _, p in bg))]
    good = set()
    weak = set()
    hues = []
    peaks = []
    for factor in (0.45, 0.65, 0.85, 1.0):
        for sector, pixel in _sample(im, cx, cy, r * factor):
            observed = [v ** (1 / 2.4) for v in pixel]
            raw_hue, saturation, _ = rgb_to_hsv(*observed)
            if saturation < 0.14 or not _inside(raw_hue * 360, band, 4):
                continue
            delta = [max(0.0, a - b) for a, b in zip(pixel, ref)]
            rgb = [1.055 * v ** (1 / 2.4) - 0.055 if v > 0.0031308 else 12.92 * v for v in delta]
            hue = 360 * rgb_to_hsv(*rgb)[0]
            strength = max(delta)
            spread = strength - min(delta)
            if strength >= 0.05 and spread >= 0.04 and _inside(hue, band, 4):
                weak.add(sector)
                hues.append(hue if hue < 300 else hue - 360)
                peaks.append(strength)
                if strength >= 0.12 and spread >= 0.08 and _inside(hue, band) and _inside(raw_hue * 360, band):
                    good.add(sector)
    return len(good), len(weak), median(hues) % 360 if hues else 0.0, max(peaks, default=0.0)


def _candidate(
    im: Image.Image,
    rect: Rect,
    band: tuple[int, int],
    limits: Sequence[int],
    *,
    white: bool,
) -> dict[str, Any] | None:
    x, y, end, bottom = rect
    cx, cy = (x + end) / 2, (y + bottom) / 2
    size = max(end - x, bottom - y)
    if size > limits[1] or size < 2:
        return None
    radius = max(size / 2, limits[0] / 2)
    radii = [radius]
    if white:
        while radii[-1] * 1.3 <= limits[1] / 2:
            radii.append(radii[-1] * 1.3)
    hits, weak, hue, contrast, r = max((*_score(im, cx, cy, a, band), a) for a in radii)
    if white and weak and not _score(im, cx, cy, size * 0.65, band)[1]:
        return None
    if weak < 2 or (not white and size < limits[0]):
        return None
    if not white and not any(max(pixel) >= 0.5 for _, pixel in _sample(im, cx, cy, r * 0.25)):
        return None
    reason = ""
    if min(cx, cy, im.width - cx, im.height - cy) < r or min(x, y, im.width - end, im.height - bottom) == 0:
        reason = "clipped"
    elif max(end - x, bottom - y) > 3 * min(end - x, bottom - y):
        reason = "unresolved cluster"
    elif hits < 6:
        reason = "partial or uncertain color"
    return {
        "center": [int(cx), int(cy)],
        "radius": r,
        "method": "halo" if white else "colored",
        "hue": hue,
        "contrast": contrast,
        "coverage": hits / 8,
        "reason": reason,
    }


def _overlap(a: dict[str, Any], b: dict[str, Any]) -> bool:
    return math.dist(a["center"], b["center"]) <= float(max(a["radius"], b["radius"]))


def search(im: Image.Image, color: str, region: Sequence[int] | None, diameter: Sequence[int]) -> dict[str, Any]:
    if (
        color not in BANDS
        or len(diameter) != 2
        or not all(type(v) is int for v in diameter)
        or not 2 <= diameter[0] <= diameter[1] <= 512
    ):
        raise ValueError("Expected a supported color and integer diameter range within 2..512")
    roi = list(region) if region is not None else [0, 0, *im.size]
    crop = im.crop(box(roi, im.size))
    colored, white = _masks(crop, BANDS[color])
    matches: list[dict[str, Any]] = []
    for mask, core in [(white, True), (colored, False)]:
        for rect in _components(mask):
            item = _candidate(crop, rect, BANDS[color], diameter, white=core)
            if item:
                _merge(matches, item)
    matches.sort(key=lambda m: m["center"][::-1])
    confirmed = sum(not m["reason"] for m in matches)
    for m in matches[:100]:
        x, y = m["center"]
        m["center"] = [x + roi[0], y + roi[1]]
        r = math.ceil(m.pop("radius"))
        m["box"] = [
            max(x - r, 0) + roi[0],
            max(y - r, 0) + roi[1],
            min(x + r, crop.width) - max(x - r, 0),
            min(y + r, crop.height) - max(y - r, 0),
        ]
    return {
        "confirmed": confirmed,
        "ambiguous": len(matches) - confirmed,
        "candidates": matches[:100],
        "unresolved": any(m["reason"] == "unresolved cluster" for m in matches),
        "truncated": len(matches) > 100,
        "color": color,
        "size": list(im.size),
        "region": roi,
        "diameter_px": list(diameter),
        "revision": 1,
        "band": list(BANDS[color]),
        "brightness": 0.12,
        "dominance": 0.08,
        "sectors": 6,
    }


def _merge(matches: list[dict[str, Any]], item: dict[str, Any]) -> None:
    if len(matches) >= 4096:
        raise ValueError("Too many emitters, narrow the region")
    for i, other in enumerate(matches):
        if item["method"] != other["method"] and _overlap(item, other):
            if other["reason"] and not item["reason"]:
                matches[i] = item
            return
    matches.append(item)
