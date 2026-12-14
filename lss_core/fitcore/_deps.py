"""What fitcore takes from the reader's general modules, in one place (#447).

The reader's own file, never synced (``lss_core/fitcore/PINNED.md``). xrf-fitbench's ``fitcore/_deps.py`` imports
the same names from its pinned copy of these three modules (its ``reader_core/``). Here they are the reader's own,
so the reader runs one copy of each. A name that fitcore starts to need is added to both files.
"""
from ..absorbers import Foils, attenuation        # noqa: F401
from ..errors import as_model                     # noqa: F401
from ..progress import Cancelled, ensure, parallel_map            # noqa: F401
