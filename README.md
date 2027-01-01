# Colosseum Vision

[![CI](https://github.com/tps01/colosseum-vision/actions/workflows/ci.yml/badge.svg?branch=develop&event=pull_request)](https://github.com/tps01/colosseum-vision/actions/workflows/ci.yml?query=branch%3Adevelop)

First-party plugin for checking calibrated indicators and recognizing text in
saved PNGs or timestamped GUI recordings through `col.vision.*`.

[Getting started](https://tps01.github.io/colosseum-vision/guides/getting_started.html) ·
[Configuration](https://tps01.github.io/colosseum-vision/config_reference.html) ·
[Visual workflows](https://tps01.github.io/colosseum-vision/guides/visual_workflows.html) ·
[Framework hub](https://tps01.github.io/colosseum-core/)

## Install

Install a compatible Core wheel (0.19.0 or later) in the same Python 3.9+
environment, then install the Vision wheel from GitHub Releases.

```bash
python -m pip install "./colosseum_vision-<version>-py3-none-any.whl"
```

For OCR, provision Tesseract 5 and the selected language data on the test host.
Check `tesseract --version` and `tesseract --list-langs`. Record the exact engine
and trained data revisions with the bench setup. The offline wheelhouse supplies
Python dependencies. Stage the engine and language data separately for offline
OCR. Indicator checks need only the Python packages. Vision downloads nothing.

## Try an indicator check

From a source checkout run the deterministic example without a display or camera.

```bash
colosseum run examples/portable_checks.py -g examples/configs/config.vision.sim.toml
```

For real input, use an absolute PNG path or a path inside the active run.
A profile's dimensions, landmark and thresholds must match the fixture.
For OCR use `measure_text` and `verify_text`. Treat images, search terms and
debug logs as sensitive. Use a local OCR profile for sensitive terms.

## Combined example

With Messaging 0.12+, Shared 0.11+, English Tesseract and DejaVu Sans
(Arial on Windows), run `python examples/job_check.py`. It starts an
isolated loopback service, waits for readiness, checks the job response
and a correlated completion event, and verifies two rendered PNGs.
Set `VISION_JOB_FAULT` to `json`, `stale` or `lamp` for a single deliberate
failure. Unset it for the passing run. The fixture uses synthetic pixels.
See Visual workflows for recording an actual desktop with GUI 0.5+.

## Develop

```bash
python -m pip install -e ../colosseum-core -r requirements.txt
python -m pytest -q
black --check colosseum_vision
ruff check .
mypy
bandit -r colosseum_vision -c pyproject.toml
vulture colosseum_vision --min-confidence 100
python scripts/build_pages.py
```

The docs build uses Pandoc and Sphinx. Real OCR tests use the English language
model and DejaVu Sans. CI also tests minimum dependency versions and builds
the package, Pages site and tagged offline release bundles.
