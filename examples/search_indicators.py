"""Run with python examples/search_indicators.py from the Vision checkout."""

from pathlib import Path
from tempfile import TemporaryDirectory

import colosseum as col
from PIL import Image, ImageDraw


def main():
    col.config.load_config(Path(__file__).resolve().parent / "configs/config.vision.sim.toml")
    with TemporaryDirectory() as folder:
        path = Path(folder) / "halo.png"
        image = Image.new("RGB", (180, 120))
        draw = ImageDraw.Draw(image)
        draw.ellipse((50, 30, 110, 90), fill="lime")
        draw.ellipse((60, 40, 100, 80), fill="white")
        image.save(path)
        col.vision.measure_indicators(key="light", path=str(path), color="green")
        col.vision.verify_indicators(key="light", minimum=1, maximum=1)


if __name__ == "__main__":
    main()
    col.endex()
