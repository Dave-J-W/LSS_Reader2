"""What fitcore takes from the reader's general modules, in one place (#447).

The only file of fitcore that names the reader's other modules (``tests/test_fitcore.py`` holds the package closed
to them), so that fitcore can be read, and installed, with these three and nothing more of the reader. A name that
fitcore starts to need is added here.
"""
from ..absorbers import Foils, attenuation        # noqa: F401
from ..errors import as_model                     # noqa: F401
from ..progress import Cancelled, ensure, parallel_map            # noqa: F401
