import colosseum as col
import pytest
from colosseum_vision._search import search
from PIL import Image, ImageDraw


@pytest.mark.parametrize(
    ("name", "rgb"),
    [("red", "red"), ("green", "lime"), ("blue", "blue"), ("amber", "#ff9900"), ("yellow", "yellow")],
)
@pytest.mark.parametrize("core", [True, False])
def test_colors(name, rgb, core):
    im = Image.new("RGB", (300, 180))
    draw = ImageDraw.Draw(im)
    for x in [80, 210]:
        draw.ellipse((x - 20, 60, x + 20, 100), fill=rgb)
        if core:
            draw.ellipse((x - 12, 68, x + 12, 92), fill="white")
    result = search(im, name, None, (6, 160))
    assert result["confirmed"] == 2
    assert result["ambiguous"] == 0
    assert search(im, name, [150, 10, 150, 160], (6, 160))["candidates"][0]["center"] == [210, 80]
    other = "amber" if name == "yellow" else "yellow"
    assert not search(im, other, None, (6, 160))["confirmed"]


def test_absence(ctx, tmp_path):
    path = tmp_path / "lamp.png"
    im = Image.new("RGB", (160, 160))
    draw = ImageDraw.Draw(im)
    draw.ellipse((44, 44, 90, 90), fill="white")
    im.save(path)
    col.vision.measure_indicators(key="glare", path=str(path), color="green")
    draw.rectangle((100, 40, 130, 94), fill="lime")
    im.save(path)
    col.vision.measure_indicators(key="adjacent", path=str(path), color="green")
    draw.ellipse((-9, 55, 29, 93), fill="lime")
    im.save(path)
    data = col.vision.measure_indicators(key="edge", path=str(path), color="green")
    assert data["ambiguous"] and data["confirmed"] == 1
    path.unlink()
    ctx.active_execution_mode = "verify_only"
    assert col.vision.verify_indicators(key="glare", minimum=0, maximum=0).status == "PASS"
    assert col.vision.verify_indicators(key="edge", minimum=0, maximum=0).status == "FAIL"
    assert col.vision.verify_indicators(key="adjacent", minimum=1, maximum=1).status == "PASS"


def test_boundary():
    im = Image.new("RGB", (160, 160))
    ImageDraw.Draw(im).ellipse((60, 60, 100, 100), fill=(255, 191, 0))
    for color in ("yellow", "amber"):
        result = search(im, color, None, (6, 160))
        assert result["confirmed"] == 0 and result["ambiguous"] == 1


def test_uncertain_absence(ctx, tmp_path):
    path = tmp_path / "clipped.png"
    im = Image.new("RGB", (120, 120))
    ImageDraw.Draw(im).ellipse((-8, 30, 32, 70), fill="lime")
    im.save(path)
    col.vision.measure_indicators(key="edge", path=str(path), color="green")
    assert col.vision.verify_indicators(key="edge", minimum=0, maximum=0).status == "ERROR"


def test_many_lamps():
    image = Image.new("RGB", (440, 400))
    draw = ImageDraw.Draw(image)
    for y in range(20, 400, 40):
        for x in range(20, 440, 40):
            draw.ellipse((x - 6, y - 6, x + 6, y + 6), fill="lime")
    data = search(image, "green", None, (6, 160))
    assert data["confirmed"] == 110
    assert data["truncated"] and len(data["candidates"]) == 100


def test_oblong_cluster():
    image = Image.new("RGB", (200, 200))
    ImageDraw.Draw(image).rectangle((54, 89, 145, 110), fill="red")
    data = search(image, "red", None, (6, 160))
    assert data["ambiguous"] and data["unresolved"]
