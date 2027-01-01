"""Exercise Messaging, Shared and Vision together on a disposable local fixture."""

from __future__ import annotations

import os
import socket
import sys
from pathlib import Path
from tempfile import TemporaryDirectory
from uuid import uuid4

import colosseum as col


def main() -> None:
    here = Path(__file__).resolve().parent
    with TemporaryDirectory() as folder:
        root = Path(folder)
        with socket.socket() as probe:
            probe.bind(("127.0.0.1", 0))
            port = probe.getsockname()[1]
        config = root / "job.toml"
        config.write_text(
            (here / "configs/config.vision.sim.toml").read_text(encoding="utf8")
            + f'\n[messaging.http]\nhttp_id=1\ndriver="http"\nbase_url="http://127.0.0.1:{port}"\n',
            encoding="utf8",
        )
        col.config.load_config(config, force=True)
        run_id = uuid4().hex
        fault = os.getenv("VISION_JOB_FAULT", "none")
        command = [sys.executable, str(here / "job_app.py"), folder, fault, run_id, str(port)]
        col.shared.mark_log(alias="job", path=str(root / "events.jsonl"))
        col.shared.start_process(alias="app", argv=command)
        try:
            col.messaging.http.measure_readiness(http_id=1, path="/health", key="ready")
            col.messaging.http.verify_ready(key="ready")
            col.messaging.http.get(http_id=1, path="/jobs/42", key="job")
            col.messaging.http.verify_status(key="job", expected=200)
            col.shared.verify.verify_json(key="job", field="body", pointer="/job/id", expected_val=42)
            col.shared.measure_event(key="done", alias="job", run_id=run_id, operation_id="42", event="complete")
            col.shared.verify.verify_field(key="done", field="found", expected_val=True)
            col.vision.measure_indicator(key="lamp", path=str(root / "panel.png"), profile="power_green")
            col.vision.verify_indicator(key="lamp", expected="on")
            col.vision.measure_text(key="status", path=str(root / "status.png"), ocr_id=1, progress_bar=True)
            col.vision.verify_text(key="status")
        finally:
            col.shared.stop_process(alias="app")


if __name__ == "__main__":
    main()
    col.endex()
