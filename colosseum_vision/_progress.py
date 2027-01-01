"""Frame-count progress using the same console conventions as Shared wait."""

from __future__ import annotations

import logging
import sys
import time
from contextlib import contextmanager
from typing import TYPE_CHECKING

if TYPE_CHECKING:
    from collections.abc import Callable, Iterator

_WIDTH = 40


@contextmanager
def progress(total: int, *, enabled: bool) -> Iterator[Callable[[int], None]]:
    stream = sys.stdout
    if not enabled or stream is None:
        yield lambda _: None
        return
    interactive = stream.isatty()
    line = ""
    previous = -1
    last = 0.0

    def advance(done: int) -> None:
        nonlocal line, last, previous
        now = time.monotonic()
        milestone = done * 4 // total
        if done != total and (now - last < 0.1 if interactive else previous == milestone):
            return
        previous, last = milestone, now
        filled = _WIDTH * done // total
        line = f"[{'#'*filled}{'-'*(_WIDTH-filled)}] {done}/{total} frames"
        print(("\r" if interactive else "") + line, end="" if interactive else "\n", file=stream, flush=True)

    with _logs(lambda: line, interactive=interactive):
        try:
            yield advance
        except BaseException:
            print(" OCR incomplete", file=stream, flush=True)
            raise
        else:
            if interactive:
                print(file=stream, flush=True)


@contextmanager
def _logs(current: Callable[[], str], *, interactive: bool) -> Iterator[None]:
    stream = sys.stdout

    def wrap(emit: Callable[[logging.LogRecord], None]) -> Callable[[logging.LogRecord], None]:
        def above(record: logging.LogRecord) -> None:
            line = current()
            if line:
                stream.write("\r" + " " * len(line) + "\r")
            try:
                emit(record)
            finally:
                if line:
                    stream.write("\r" + line)
                    stream.flush()

        return above

    handlers = [
        h
        for h in logging.getLogger("colosseum").handlers
        if interactive and isinstance(h, logging.StreamHandler) and not isinstance(h, logging.FileHandler)
    ]
    originals = {h: vars(h).get("emit") for h in handlers}
    try:
        for handler in handlers:
            handler.emit = wrap(handler.emit)  # type: ignore[method-assign,assignment]
        yield
    finally:
        for handler, original in originals.items():
            if original is None:
                vars(handler).pop("emit", None)
            else:
                vars(handler)["emit"] = original
