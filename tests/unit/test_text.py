import io
import json
import logging
import shutil
import sys
import time

import colosseum as col
import pytest
from colosseum_vision import _ocr
from colosseum_vision._progress import progress
from PIL import Image, ImageDraw, ImageFont


def recording(folder):
    frames = []
    for n in range(4):
        name = f"{n:08d}.png"
        Image.new("RGB", (20, 10), "white" if n >= 2 else "black").save(folder / name)
        frames.append({"slot": n, "file": name, "actual_ms": n * 100 + 1, "scheduled_ms": n * 100})
    data = {
        "version": 1,
        "source": "fixture",
        "size": [20, 10],
        "fps": 10,
        "frames": frames,
        "duration_ms": 350,
        "skipped": 0,
        "markers": {"reset": 51},
        "complete": True,
    }
    path = folder / "manifest.json"
    path.write_text(json.dumps(data))
    return path


def test_slow_ocr_replay_and_uncertainty(ctx, tmp_path, monkeypatch, capsys):
    def recognize(reader, image):
        time.sleep(0.02)
        return bool(image.getpixel((0, 0))[0])

    monkeypatch.setattr(_ocr.Reader, "recognize", recognize)
    monkeypatch.setattr(_ocr, "preflight", lambda *args: "tesseract 5")
    path = recording(tmp_path)
    data = col.vision.measure_text(key="boot", path=str(path), ocr_id=1, after="reset", progress_bar=True)
    assert data["first_seen_ms"] == 150 and data["last_negative_ms"] == 50
    assert data["processing_ms"] >= 35 and data["engine_calls"] == data["frames_reused"] == 2
    output = capsys.readouterr().out
    assert "#" * 40 + "] 4/4 frames" in output and "\r" not in output
    path.unlink()
    ctx.active_execution_mode = "verify_only"
    assert col.vision.verify_text(key="boot", within_s=0.2).status == "PASS"
    assert col.vision.verify_text(key="boot", within_s=0.1).status == "ERROR"
    assert col.vision.verify_text(key="boot", within_s=0.04).status == "FAIL"
    assert col.vision.verify_text(key="boot", stable_s=0.1).status == "PASS"


@pytest.mark.parametrize("case", ["stale", "gap", "blank", "path", "unfinished", "geometry", "missing", "reordered"])
def test_invalid_evidence_never_proves_absence(ctx, tmp_path, monkeypatch, case):
    path = recording(tmp_path)
    data = json.loads(path.read_text())
    if case == "gap":
        data["frames"].pop(1)
        data["skipped"] = 1
    if case == "path":
        data["frames"][1]["file"] = "../foreign.png"
    if case == "unfinished":
        data["complete"] = False
    if case == "geometry":
        data["size"] = [99, 99]
    if case == "missing":
        (tmp_path / "00000001.png").unlink()
    if case == "reordered":
        data["frames"].reverse()
    path.write_text(json.dumps(data))
    monkeypatch.setattr(_ocr.Reader, "recognize", lambda *_: None if case == "blank" else case == "stale")
    monkeypatch.setattr(_ocr, "preflight", lambda *args: "tesseract 5")
    col.vision.measure_text(key="bad", path=str(path), ocr_id=1, after="reset", optional=True)
    assert col.vision.verify_text(key="bad", present=False).status in ("ERROR", "BLOCKED")


def test_bar_restores_logging_on_interrupt(monkeypatch):
    stream = io.StringIO()
    monkeypatch.setattr(stream, "isatty", lambda: True)
    monkeypatch.setattr("sys.stdout", stream)
    handler = logging.StreamHandler(stream)
    logger = logging.getLogger("colosseum")
    logger.addHandler(handler)
    original = handler.emit
    try:
        with pytest.raises(KeyboardInterrupt), progress(2, enabled=True) as advance:
            advance(1)
            logger.warning("during OCR")
            raise KeyboardInterrupt
        assert handler.emit == original
        assert "during OCR\n\r[" in stream.getvalue() and stream.getvalue().endswith("incomplete\n")
    finally:
        logger.removeHandler(handler)


def test_no_engine(monkeypatch):
    monkeypatch.setenv("PATH", "")
    with pytest.raises(RuntimeError, match="Tesseract"):
        _ocr.preflight("unavailable-tesseract", "eng")


def test_language_and_matching(ctx, tmp_path, monkeypatch):
    responses = iter(["tesseract 5.3.4", "eng\n"])
    monkeypatch.setattr(_ocr, "_run", lambda *_: next(responses))
    with pytest.raises(RuntimeError, match="trained data"):
        _ocr.preflight("tesseract", "fra")
    path = tmp_path / "text.png"
    Image.new("RGB", (30, 20), "white").save(path)
    monkeypatch.setattr(_ocr, "preflight", lambda *_: "tesseract 5")
    tsv = "header\n5\t1\t1\t1\t1\t1\t0\t0\t10\t10\t90\tNot\n5\t1\t1\t1\t1\t2\t0\t0\t10\t10\t90\tReady"
    monkeypatch.setattr(_ocr, "_run", lambda *_: tsv)
    for name, options, expected in [
        ("line", {"exact_line": "Ready"}, False),
        ("contains", {"contains": "READY", "ignore_case": True}, True),
        ("pattern", {"pattern": "^Not R.ady$"}, True),
    ]:
        data = col.vision.measure_text(key=name, path=str(path), **options)
        assert (data["first_seen_ms"] is not None) == expected
        assert "Not Ready" not in str(data)
    low = col.vision.measure_text(key="low", path=str(path), exact_line="Ready", min_confidence=95)
    assert low["uncertain"] == 1
    assert col.vision.verify_text(key="low", present=False).status == "ERROR"


@pytest.mark.skipif(not shutil.which("tesseract"), reason="requires Tesseract 5 with English")
@pytest.mark.parametrize(("text", "expected"), [("READY", "PASS"), ("NOT READY", "FAIL"), ("READV", "FAIL")])
@pytest.mark.parametrize(("size", "dark"), [(36, False), (24, True)])
def test_local_engine(ctx, tmp_path, text, expected, size, dark):
    image = Image.new("RGB", (360, 80), "white")
    font = ImageFont.truetype("arial.ttf" if sys.platform == "win32" else "DejaVuSans.ttf", size)
    ImageDraw.Draw(image).text((12, 12), text, fill="black", font=font)
    if dark:
        from PIL import ImageOps

        image = ImageOps.invert(image)
    image.save(tmp_path / "word.png")
    col.vision.measure_text(
        key="word",
        path=str(tmp_path / "word.png"),
        exact_line="READY",
        min_confidence=0,
        invert=dark,
    )
    assert col.vision.verify_text(key="word").status == expected


def test_forbidden_match_with_gaps():
    from colosseum_vision.api import _verdict

    data = {"first_seen_ms": 150, "coverage_ok": False, "baseline_ok": True}
    assert _verdict(data, None, 0, present=False)[0] is False
    assert _verdict(data, 150, 0, present=False)[0] is False
    assert _verdict(data, 149, 0, present=False)[0] is None
    assert _verdict(data, None, 0, present=True)[0] is None
    data["baseline_ok"] = False
    assert _verdict(data, None, 0, present=False)[0] is None
    data.update(first_seen_ms=None, baseline_ok=True)
    assert _verdict(data, None, 0, present=False)[0] is None
