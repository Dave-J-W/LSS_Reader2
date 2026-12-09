"""Where the owner's private data are, for the tests marked ``private`` (AGENTS.md rule 16).

They are ``sample_data/bu`` and ``sample_data/private`` beside this checkout (git-ignored; AGENTS.md "Privacy"),
or the folders that ``LSS_BU_DIR`` and ``LSS_PRIVATE_DIR`` name. The PC runner's checkout is a fresh one, so its
workflow (LSS_Reader2-private, ``.github/workflows/real-data.yml``) sets these two variables to the PC's own
folders. It does not link them into the checkout, since a clean of the workspace could follow such a link.
"""
import os

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))


def bu(*parts):
    """A path under the private ``bu`` set."""
    return os.path.join(os.environ.get('LSS_BU_DIR') or os.path.join(ROOT, 'sample_data', 'bu'), *parts)


def private(*parts):
    """A path under ``sample_data/private``."""
    return os.path.join(os.environ.get('LSS_PRIVATE_DIR') or os.path.join(ROOT, 'sample_data', 'private'), *parts)
