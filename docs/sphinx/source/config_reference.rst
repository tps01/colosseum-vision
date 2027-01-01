Config reference
================

.. literalinclude:: ../../../examples/configs/config.vision.sim.toml
   :language: toml

Use one ``[vision.indicator]`` table for a single lamp. Give every row a unique
``indicator_id`` and ``name``. The ``color`` is red, green or blue. Supply ``size`` as
image width and height. Use ``region`` and ``landmark`` rectangles in saved pixels,
ordered left, top, width, height. The region must leave a surrounding ``ring``
(default 1 pixel). Keep the region under 262144 pixels. The landmark's mean
must be within ``tolerance`` (default 15 per channel) of ``reference_rgb``.
Change ``revision`` (default 1) whenever recalibrating.

Per-pixel minimum ``brightness`` (0.12) and ``dominance`` (0.08) are measured after
linearizing sRGB and subtracting the median background per channel.
``on_area`` (0.30) and ``off_area`` (0.05) are qualifying fractions. Off also
requires the 90th percentile of the strongest channel delta to be at most
``dark`` (0.04). These starting values require calibration on your own bench.

An optional ``[vision.ocr]`` row supplies integer ``ocr_id`` and ``exact_line``.
Set ``language`` to one installed code (default eng) and ``executable`` to a
trusted local Tesseract 5 binary if it is outside PATH. Keep sensitive profiles
outside source control.
