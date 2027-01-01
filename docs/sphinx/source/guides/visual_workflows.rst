Visual workflows
================

Camera and GUI inputs
---------------------

Use a lossless PNG from ``col.host.camera.take_picture`` or
``col.gui.desktop.capture_screenshot``. Pass the saved path to Vision. These
acquisition plugins are independently installed. Two lamps must use the same
frame if the requirement concerns simultaneous states.

Calibrate on independent on and off sessions at each light level. Lock camera
exposure, white balance and focus. Choose a stable landmark away from the lamp.
Check for movement and obstructions. A reflection can reproduce an illuminated
color. Test a commanded transition and use an independent electrical reference
when that distinction matters. A still cannot establish blink rate or freshness.

Recorded text
-------------

Check the engine before a long capture. On Ubuntu provision tesseract-ocr
and tesseract-ocr-eng. On Windows select a local installation and its tessdata
directory. Only trusted binaries and bench profiles should be used.

.. code-block:: python

   import colosseum as col

   col.gui.desktop.start_recording(desktop_id=1, path="boot",
                                   region=(100, 80, 640, 120), fps=5)
   try:
       col.gui.desktop.mark_recording(desktop_id=1, name="reset")
       col.gui.desktop.press_key(desktop_id=1, key="enter")
       col.shared.wait(duration="3s")
   finally:
       col.gui.desktop.stop_recording(desktop_id=1)
   col.vision.measure_text(key="boot", path="boot/manifest.json",
                           after="reset", ocr_id=1, progress_bar=True)
   col.vision.verify_text(key="boot", within_s=2.0)

Use a configured desktop and OCR profile. For still images omit ``after``
and use the PNG directly. For dark themes try ``invert=True`` and
``scale=2``. Use ``block=True`` for multiple lines. TSV words in each line
are joined by one space. Matching is case-sensitive unless ``ignore_case=True``.
Choose exactly one of ``ocr_id``, ``exact_line``, ``contains`` or a trusted
regular expression in ``pattern``. A substring such as READY also matches
NOT READY. Prefer exact lines for exclusive states. No recognized words or
any word below the confidence floor makes a frame uncertain. Confidence is
engine-specific. Verify a readable reference and include negative examples.

A marker requires a negative last sample before it. The first subsequent
match and last preceding negative bound the transition. A deadline between
them is unresolved. Consecutive matches can be checked separately with
``stable_s``. An observed gap over 1.5 frame periods, a missed slot or an
uncertain frame invalidates coverage. A 5 Hz recording can miss a 100 ms flash.
Only sampled observations can support an absence check.

The GUI writer publishes a version 1 manifest last. Relative numbered files,
actual times, scheduled slots and image geometry are checked during reading.
Only the previous decoded crop is cached. Processing time includes the engine
probe and is separate from observation time. Progress counts completed frames,
including reused ones. Output is opt-in and uses sparse lines outside a TTY.
GUI deletes its own temporary frames on normal run teardown unless retained.
Clean up interrupted runs before sharing any output folder.

Forbidden text
--------------

Use ``measure_text(key="status", path="status/manifest.json", contains="error",
ignore_case=True, progress_bar=True)`` followed by
``verify_text(key="status", present=False)``. A confident match inside the
window with a valid baseline fails even if other samples were missed.
Incomplete coverage without a hit produces ERROR. Choose a readable status
region. A substring matches both "ErrorCount" and "no errors".

Search the frame for illuminated indicators
-------------------------------------------

Use Vision 0.2+ with a saved PNG. The default search covers the whole image.

.. code-block:: python

   col.vision.measure_indicators(key="lamps", path="panel.png", color="green")
   col.vision.verify_indicators(key="lamps", minimum=1)

Use minimum=0 and maximum=0 for absence. Equal bounds verify an exact count.
Ambiguous candidates give ERROR when their inclusion can affect the outcome.
Check confirmed and ambiguous totals and the first 100 candidates. Centers
and boxes use original image coordinates even with region=(x, y, width, height).
Set diameter_px=(6, 160) to the apparent width range including glow.
Very crowded images can require a smaller region.

White cores use the surrounding halo for color. Six of eight sectors must
support the color against the local background. Hue bands in degrees are
red 340 through 18 wrapping at zero, amber 20 through 44, yellow 46 through 70,
green 80 through 165 and blue 195 through 255. Boundary colors can be uncertain.
Measure known states at fixed white balance and exposure. Compare recorded
hues and counts before using these bands for acceptance. A bright reflection
or graphic can resemble a lamp. Restrict the search to the panel if needed.
