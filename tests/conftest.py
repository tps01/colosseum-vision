from pathlib import Path

import colosseum as col
import pytest
from colosseum.context import get_context
from colosseum.runner.paths import ensure_runtime_ready


@pytest.fixture
def ctx(tmp_path, monkeypatch):
    monkeypatch.chdir(tmp_path)
    config = Path(__file__).resolve().parents[1] / "examples/configs/config.vision.sim.toml"
    col.config.load_config(config, force=True)
    current = get_context()
    ensure_runtime_ready(current)
    yield current
    current.auto_finalize = False
    current.db.close()
    import colosseum.context

    colosseum.context._ACTIVE_CONTEXT = None
