"""Read the versioned GUI manifest, preserving capture time on reused frames."""

from __future__ import annotations

import json
import math
from dataclasses import dataclass
from typing import TYPE_CHECKING, Any

from ._images import box, read
from ._progress import progress

if TYPE_CHECKING:
    from collections.abc import Sequence
    from pathlib import Path

    from ._ocr import Reader


@dataclass(frozen=True)
class Recording:
    frames: list[tuple[Path, float]]
    size: tuple[int, int] | None
    duration: float
    marker: float | None
    missing: int
    gap: float
    fps: float


def _number(value: object) -> float:
    if not isinstance(value, (int, float)) or isinstance(value, bool) or not math.isfinite(value) or value < 0:
        raise ValueError("Expected a finite nonnegative recording time or rate")
    return float(value)


def _frames(path: Path, data: dict[str, Any], fps: float) -> list[tuple[Path, float]]:
    frames = []
    previous = -1
    previous_time = -1.0
    for item in data["frames"]:
        slot = item["slot"]
        timestamp = _number(item["actual_ms"])
        if type(slot) is not int or slot <= previous or timestamp <= previous_time:
            raise ValueError("Recording frames are not in order")
        if not math.isclose(_number(item["scheduled_ms"]), slot * 1000 / fps, abs_tol=0.001):
            raise ValueError("Inconsistent capture schedule")
        name = f"{slot:08d}.png"
        frame = path.parent / name
        if item["file"] != name or frame.is_symlink() or not frame.is_file():
            raise ValueError("Unsafe or missing recording frame")
        frames.append((frame, timestamp))
        previous, previous_time = slot, timestamp
    return frames


def load(path: Path, after: str | None) -> Recording:
    if path.suffix.lower() == ".png":
        if after is not None:
            raise ValueError("Markers require a recording")
        return Recording([(path, 0.0)], None, 0.0, None, 0, 0.0, 0.0)
    if path.stat().st_size > 16 * 1024 * 1024:
        raise ValueError("Recording manifest exceeds 16 MiB")
    data = json.loads(path.read_text(encoding="utf8"))
    if data["version"] != 1 or data["complete"] is not True or not data["frames"]:
        raise ValueError("Expected a complete version 1 recording")
    fps = _number(data["fps"])
    duration = _number(data["duration_ms"])
    if not fps or not data["source"]:
        raise ValueError("Invalid recording source or FPS")
    frames = _frames(path, data, fps)
    times = [0.0, *(t for _, t in frames), duration]
    missing = data["frames"][-1]["slot"] + 1 - len(frames)
    if duration < frames[-1][1] or missing != data["skipped"]:
        raise ValueError("Invalid recording duration or skipped count")
    if after is not None and after not in data["markers"]:
        raise ValueError("Unknown recording marker")
    marker = _number(data["markers"][after]) if after is not None else None
    if marker is not None and not frames[0][1] < marker < frames[-1][1]:
        raise ValueError("Marker needs both baseline and subsequent samples")
    gap = max(b - a for a, b in zip(times, times[1:]))
    w, h = data["size"]
    return Recording(frames, (w, h), duration, marker, missing, gap, fps)


@dataclass
class Observations:
    baseline: bool | None = None
    first: float | None = None
    negative: float | None = None
    uncertain: int = 0
    stable: float = 0.0
    since: float | None = None

    def observe(self, t: float, *, hit: bool | None) -> None:
        if t < 0:
            self.baseline = hit
            return
        if hit is None:
            self.uncertain += 1
        if not hit:
            if self.first is None and hit is False:
                self.negative = t
            self.since = None
            return
        if self.first is None:
            self.first = t
        if self.since is None:
            self.since = t
        self.stable = max(self.stable, t - self.since)


def scan(recording: Recording, reader: Reader, region: Sequence[int] | None, *, progress_bar: bool) -> dict[str, Any]:
    seen = Observations()
    previous = None
    hit = None
    calls = 0
    count = len(recording.frames)
    with progress(count, enabled=progress_bar) as advance:
        for index, (path, timestamp) in enumerate(recording.frames, 1):
            image = read(path)
            if recording.size and image.size != recording.size:
                raise ValueError("Recording frame dimensions changed")
            if region is not None:
                image = image.crop(box(region, image.size))
            if image != previous:
                hit = reader.recognize(image)
                previous = image
                calls += 1
            seen.observe(timestamp - (recording.marker or 0), hit=hit)
            advance(index)
    baseline_ok = recording.marker is None or seen.baseline is False
    gap_ok = not recording.fps or recording.gap <= 1.5 * 1000 / recording.fps
    return {
        "frames": count,
        "engine_calls": calls,
        "frames_reused": count - calls,
        "uncertain": seen.uncertain,
        "missing": recording.missing,
        "first_seen_ms": seen.first,
        "last_negative_ms": seen.negative,
        "stable_ms": seen.stable,
        "capture_ms": recording.duration,
        "max_gap_ms": recording.gap,
        "observed_ms": recording.duration - (recording.marker or 0),
        "baseline_ok": baseline_ok,
        "coverage_ok": baseline_ok and not seen.uncertain and not recording.missing and gap_ok,
    }
