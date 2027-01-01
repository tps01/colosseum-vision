"""Local fixture for job_check.py. The server writes only synthetic data."""

from __future__ import annotations

import json
import sys
from http.server import BaseHTTPRequestHandler, HTTPServer
from pathlib import Path

from PIL import Image, ImageDraw, ImageFont


def render(folder: Path, state: str, *, lit: bool) -> None:
    panel = Image.new("RGB", (60, 40), (40, 40, 40))
    panel.paste((200, 200, 200), (2, 2, 6, 6))
    if lit:
        panel.paste((40, 190, 40), (10, 10, 20, 20))
    panel.save(folder / "panel.png")
    image = Image.new("RGB", (360, 80), "white")
    font = ImageFont.truetype("arial.ttf" if sys.platform == "win32" else "DejaVuSans.ttf", 36)
    ImageDraw.Draw(image).text((12, 12), state, fill="black", font=font)
    image.save(folder / "status.png")


def serve(folder: Path, fault: str, run_id: str, port: int) -> None:
    class Handler(BaseHTTPRequestHandler):
        def do_GET(self) -> None:
            if self.path == "/health":
                self.send_response(200)
                self.end_headers()
                return
            if self.path != "/jobs/42":
                self.send_error(404)
                return
            render(folder, "WAIT" if fault == "stale" else "READY", lit=fault != "lamp")
            event = {"run_id": run_id, "operation_id": "42", "sequence": 1, "event": "complete"}
            with (folder / "events.jsonl").open("a", encoding="utf8") as stream:
                print(json.dumps(event), file=stream)
            self.send_response(200)
            self.end_headers()
            self.wfile.write(json.dumps({"job": {"id": 99 if fault == "json" else 42}}).encode())

    with HTTPServer(("127.0.0.1", port), Handler) as server:
        render(folder, "WAIT", lit=False)
        server.serve_forever()


if __name__ == "__main__":
    serve(Path(sys.argv[1]), sys.argv[2], sys.argv[3], int(sys.argv[4]))
