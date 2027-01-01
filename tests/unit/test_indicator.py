import colosseum as col
import pytest
from PIL import Image


@pytest.mark.parametrize(
    ("color", "width", "valid", "state"),
    [
        ((40, 190, 40), 10, True, "on"),
        ((40, 40, 40), 10, True, "off"),
        ((40, 190, 40), 2, True, "unknown"),
        ((220, 220, 220), 10, True, "unknown"),
        ((210, 40, 40), 10, True, "unknown"),
        ((40, 40, 40), 10, False, "unknown"),
    ],
)
def test_indicator(ctx, tmp_path, color, width, valid, state):
    path = tmp_path / "panel.png"
    image = Image.new("RGB", (60, 40), (40, 40, 40))
    if valid:
        image.paste((200, 200, 200), (2, 2, 6, 6))
    image.paste(color, (10, 10, 10 + width, 20))
    image.save(path)
    ctx.active_execution_mode = "procedure"
    result = col.vision.measure_indicator(key="green", path=str(path), profile="power_green")
    assert result["state"] == state
    assert col.vision.verify_indicator(key="green", expected="on") is None
    path.unlink()
    ctx.active_execution_mode = "verify_only"
    assert col.vision.measure_indicator(key="green", path=str(path), profile="power_green") is None
    outcome = col.vision.verify_indicator(key="green", expected="on")
    assert outcome.status == {"on": "PASS", "off": "FAIL", "unknown": "ERROR"}[state]


def test_no_capture_during_dry_run(ctx):
    ctx.run_options.dry_run = True
    col.vision.measure_text(key="dry", path="missing.png", exact_line="READY")
    col.vision.measure_indicator(key="green", path="missing.png", profile="power_green")
    assert not ctx.db.fetch_all_measurements()
