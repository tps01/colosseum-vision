"""Local Tesseract recognition. Keep OCR output out of logs and persisted results."""

from __future__ import annotations

import io
import re
import subprocess  # nosec B404
from dataclasses import dataclass
from typing import TYPE_CHECKING

from PIL import ImageOps

from ._images import MAX_PIXELS

if TYPE_CHECKING:
    from PIL import Image


def _run(argv: list[str], data: bytes = b"") -> str:
    try:
        result = subprocess.run(argv, input=data, capture_output=True, timeout=15, check=True)  # nosec B603
    except (OSError, subprocess.SubprocessError) as exc:
        raise RuntimeError("Check the local Tesseract 5 executable, language data and timeout") from exc
    return result.stdout.decode("utf8", errors="replace")


def preflight(executable: str, language: str) -> str:
    if not re.fullmatch(r"[a-zA-Z0-9_]+", language):
        raise ValueError("Expected one Tesseract language code")
    version = _run([executable, "--version"]).partition("\n")[0].strip()
    if not version.startswith("tesseract 5."):
        raise RuntimeError("Install Tesseract 5 for OCR")
    if language not in _run([executable, "--list-langs"]).splitlines():
        raise RuntimeError(f"Install Tesseract trained data for {language}")
    return version


@dataclass(frozen=True)
class Reader:
    executable: str
    language: str
    expression: re.Pattern[str]
    min_confidence: float
    invert: bool
    scale: int
    block: bool

    def recognize(self, image: Image.Image) -> bool | None:
        """None indicates blank or low confidence evidence."""
        crop = image.convert("L")
        if crop.width * crop.height * self.scale**2 > MAX_PIXELS:
            raise ValueError("Scaled OCR image exceeds 8K. Select a smaller region")
        if self.invert:
            crop = ImageOps.invert(crop)
        if self.scale > 1:
            crop = crop.resize((crop.width * self.scale, crop.height * self.scale))
        buffer = io.BytesIO()
        crop.save(buffer, format="PNG")
        result = _run(
            [self.executable, "stdin", "stdout", "-l", self.language, "--psm", "6" if self.block else "7", "tsv"],
            buffer.getvalue(),
        )
        return self._match(result)

    def _match(self, tsv: str) -> bool | None:
        lines: dict[tuple[str, ...], list[str]] = {}
        for line in tsv.splitlines()[1:]:
            parts = line.split("\t", 11)
            if parts[0] != "5":
                continue
            if len(parts) != 12 or not float(parts[10]) >= self.min_confidence:
                return None
            lines.setdefault(tuple(parts[1:5]), []).append(parts[11])
        if not lines:
            return None
        return any(self.expression.search(" ".join(words)) for words in lines.values())
