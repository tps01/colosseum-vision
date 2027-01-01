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
