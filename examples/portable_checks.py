"""Run a green-on and red-off test on one deterministic panel."""

from pathlib import Path
from tempfile import TemporaryDirectory

import colosseum as col
from PIL import Image


def main() -> None:
    col.config.load_config(Path(__file__).parent / "configs/config.vision.sim.toml")
    with TemporaryDirectory() as directory:
        path = Path(directory) / "panel.png"
        image = Image.new("RGB", (60, 40), (40, 40, 40))
        image.paste((200, 200, 200), (2, 2, 6, 6))
        image.paste((40, 190, 40), (10, 10, 20, 20))
        image.save(path)
        for lamp, state in (("power_green", "on"), ("fault_red", "off")):
            col.vision.measure_indicator(key=lamp, path=str(path), profile=lamp)
            col.vision.verify_indicator(key=lamp, expected=state)


if __name__ == "__main__":
    main()
    col.endex()
