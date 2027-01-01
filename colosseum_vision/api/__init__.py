"""File-based evidence for `col.vision`."""

from __future__ import annotations

import math
import re
import time
from typing import TYPE_CHECKING, Any

from colosseum.context import get_context
from colosseum.decorators import VerificationResult, measurement, missing_measurement_result, verification

from colosseum_vision import _indicator, _ocr, _recording
from colosseum_vision._images import read, resolve

if TYPE_CHECKING:
    from collections.abc import Sequence

__all__ = ["measure_indicator", "verify_indicator", "measure_text", "verify_text"]


def _stored(command: str, key: str) -> dict[str, Any] | None:
    row = get_context().db.get_measurement("vision", command, key, row_index=0)
    return row.value if row and isinstance(row.value, dict) else None


@measurement
def measure_indicator(*, key: str, path: str, profile: str) -> dict[str, object]:
    """Measure one calibrated lamp in a PNG. Unknown indicates unreliable evidence.

    :param key: Unique measurement key.
    :param path: Absolute fixture or PNG relative to the active output directory.
    :param profile: Unique name in ``vision.indicator``.
    :returns: State, quality reason, profile revision, channel area and relative brightness.
    """
    _ = key
    return _indicator.classify(read(resolve(path)), _indicator.calibration(profile))


@verification
def verify_indicator(*, key: str, expected: str, optional: bool = False) -> VerificationResult:
    """Check recorded state. Ambiguous evidence produces ERROR.

    :param key: Indicator measurement key.
    :param expected: ``on`` or ``off``.
    :param optional: Exclude this check from the run verdict.
    :returns: Stored comparison outcome.
    """
    data = _stored("measure_indicator", key)
    if data is None:
        return missing_measurement_result(key=key, optional=optional)
    if expected not in ("on", "off"):
        raise ValueError("Expected on or off")
    state = data["state"]
    if state == "unknown":
        return VerificationResult(status="ERROR", message=data["reason"], optional=optional)
    return VerificationResult(
        status="PASS" if state == expected else "FAIL",
        actual=state,
        message=f"Expected {expected}, observed {state}",
        optional=optional,
    )


def _expression(
    exact_line: str | None,
    contains: str | None,
    pattern: str | None,
    *,
    ignore_case: bool,
) -> re.Pattern[str]:
    if sum(v is not None for v in (exact_line, contains, pattern)) != 1:
        raise ValueError("Choose exactly one line, literal substring or regex")
    if exact_line is not None:
        pattern = r"\A" + re.escape(exact_line) + r"\Z" if exact_line.strip() else None
    elif contains is not None:
        pattern = re.escape(contains) if contains.strip() else None
    if not pattern:
        raise ValueError("Empty search expression")
    return re.compile(pattern, re.IGNORECASE if ignore_case else 0)


def _reader(
    ocr_id: int | None,
    exact_line: str | None,
    language: str,
    min_confidence: float,
    scale: int,
    *,
    contains: str | None,
    pattern: str | None,
    ignore_case: bool,
    invert: bool,
    block: bool,
) -> _ocr.Reader:
    executable = "tesseract"
    if ocr_id is not None:
        config = get_context().config
        if config is None or exact_line is not None:
            raise ValueError("Use a configured ocr_id or exact_line")
        profile = config.require_item("vision.ocr", ocr_id)
        exact_line = profile["exact_line"]
        language = profile.get("language", language)
        executable = profile.get("executable", executable)
    if not 0 <= min_confidence <= 100 or type(scale) is not int or scale not in (1, 2, 3):
        raise ValueError("Expected confidence in [0,100] and scale 1, 2 or 3")
    expression = _expression(exact_line, contains, pattern, ignore_case=ignore_case)
    return _ocr.Reader(executable, language, expression, min_confidence, invert, scale, block)


@measurement
def measure_text(
    *,
    key: str,
    path: str,
    exact_line: str | None = None,
    contains: str | None = None,
    pattern: str | None = None,
    ignore_case: bool = False,
    ocr_id: int | None = None,
    after: str | None = None,
    region: Sequence[int] | None = None,
    language: str = "eng",
    min_confidence: float = 60,
    scale: int = 1,
    invert: bool = False,
    block: bool = False,
    progress_bar: bool = False,
) -> dict[str, Any]:
    """Scan a PNG or completed GUI recording locally. Store match facts without transcripts.

    :param key: Unique measurement key.
    :param path: Absolute or run-relative PNG or manifest.
    :param exact_line: Case-sensitive line with single spaces between recognized words.
    :param contains: Alternative literal substring within a single line.
    :param pattern: Alternative regular expression searched per line.
    :param ignore_case: Use case-insensitive matching.
    :param ocr_id: Use a local ``vision.ocr`` profile instead of a logged literal.
    :param after: Recording marker requiring a readable negative baseline.
    :param region: Optional x, y, width, height in saved pixels.
    :param language: Installed Tesseract language code.
    :param min_confidence: Minimum word confidence from 0 to 100.
    :param scale: Integer enlargement from 1 through 3.
    :param invert: Invert dark backgrounds before recognition.
    :param block: Read a uniform text block instead of a single line.
    :param progress_bar: Display completed frames on stdout.
    :returns: Capture timing, coverage, match times, processing cost and engine identity.
    """
    _ = key
    start = time.perf_counter()
    reader = _reader(
        ocr_id,
        exact_line,
        language,
        min_confidence,
        scale,
        invert=invert,
        block=block,
        contains=contains,
        pattern=pattern,
        ignore_case=ignore_case,
    )
    recording = _recording.load(resolve(path), after)
    version = _ocr.preflight(reader.executable, reader.language)
    data = _recording.scan(recording, reader, region, progress_bar=progress_bar)
    data.update(
        engine=version,
        language=reader.language,
        ocr_id=ocr_id,
        ignore_case=ignore_case,
        scale=scale,
        invert=invert,
        block=block,
        min_confidence=min_confidence,
        processing_ms=1000 * (time.perf_counter() - start),
    )
    return data


def _verdict(data: dict[str, Any], within: float | None, stable: float, *, present: bool) -> tuple[bool | None, str]:
    first = data["first_seen_ms"]
    if not data["coverage_ok"]:
        return None, "Missing, uncertain or stale observations"
    if within is not None and (first is None or first > within):
        negative = data["last_negative_ms"]
        if negative is None or negative < within:
            return None, "Sampling does not resolve the deadline"
        return not present, "No match by deadline"
    if not present:
        return first is None, "Checking absence in sampled frames"
    return first is not None and data["stable_ms"] >= stable, "Checking presence and duration"


@verification
def verify_text(
    *,
    key: str,
    present: bool = True,
    within_s: float | None = None,
    stable_s: float = 0.0,
    optional: bool = False,
) -> VerificationResult:
    """Verify recorded OCR evidence without reopening images or starting an engine.

    :param key: Text measurement key.
    :param present: Require a match, or require absence when false.
    :param within_s: Deadline in seconds relative to the marker or recording start.
    :param stable_s: Required consecutive matching span in seconds for presence.
    :param optional: Exclude this check from the run verdict.
    :returns: ERROR for insufficient coverage or an unresolved deadline.
    """
    data = _stored("measure_text", key)
    if data is None:
        return missing_measurement_result(key=key, optional=optional)
    for limit in (within_s, stable_s):
        if limit is not None and (not math.isfinite(limit) or limit < 0):
            raise ValueError("Time limits must be finite and nonnegative")
    if stable_s and (not present or within_s is not None):
        raise ValueError("Use a separate presence check for stable_s")
    ok, reason = _verdict(data, None if within_s is None else within_s * 1000, stable_s * 1000, present=present)
    return VerificationResult(
        status="ERROR" if ok is None else "PASS" if ok else "FAIL",
        actual=data["first_seen_ms"],
        message=reason,
        optional=optional,
    )
