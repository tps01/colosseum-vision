Getting started
===============

Install Core and Vision together and run this procedure from the repository root.

.. code-block:: console

   colosseum run examples/portable_checks.py -g examples/configs/config.vision.sim.toml

The two independent checks should pass. The example creates a known input,
then deletes it. Verification uses the recorded measurements.

.. literalinclude:: ../../../../examples/portable_checks.py
   :language: python

See :doc:`../config_reference` for the two profiles. A camera or screen recorder
is only needed to collect live pictures.
