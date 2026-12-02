"""Shared set-up for the bench's tests.

The tests run from the repository root (the tools read their data by repository-relative paths) and draw no
windows. The packages (fitbench, engines, synthetic, reader_core) are found from the root: pyproject.toml's
``pythonpath = ["."]``, or an installed checkout (``pip install -e .``).
"""
import os

os.environ.setdefault('MPLBACKEND', 'Agg')

import pytest  # noqa: E402

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
os.chdir(ROOT)


@pytest.fixture(autouse=True)
def _repo_cwd():
    """Restore the working directory after every test."""
    yield
    os.chdir(ROOT)
