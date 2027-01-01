API conventions and failures
============================

Use ``import colosseum as col``. Give every measurement a distinct ``key``.
Verifications read the corresponding Vision command and key in the run database.
A definite mismatch is FAIL. Ambiguous evidence is ERROR. A missing measurement
uses the Core missing-evidence policy. Use ``optional=True`` to exclude a check
from the run verdict. Commands and measurements with optional errors return None.

Dry runs log intent. Procedure mode skips verifications. Verify-only reads
saved facts without reopening files. New crops, recognition settings or
calibration require a new measurement against retained input.

See the `Core output guide <https://tps01.github.io/colosseum-core/guides/output_artifacts.html>`__.
