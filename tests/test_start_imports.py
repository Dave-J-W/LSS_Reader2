"""The program's start (#412): the window module imports neither sympy nor lmfit at the top. Each is imported where
it is used, sympy in the GID form factor's overlay (``pilGIDPlot``) and lmfit in the legacy peak fit
(``fitPeak``), which takes about 0.4 s off the start. Those two paths are run by
``test_dialog_workflows.py::test_form_factor_dialog`` (slow) and ``test_gui_peak_fit.py``. PyInstaller still
bundles both: it follows imports inside functions too."""
import os
import subprocess
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))


def test_the_window_module_imports_neither_sympy_nor_lmfit():
    code = "import sys, mainwindow; print(sorted(m for m in ('sympy', 'lmfit') if m in sys.modules))"
    r = subprocess.run([sys.executable, '-c', code], cwd=ROOT, capture_output=True, text=True, timeout=300,
                       env=dict(os.environ, QT_QPA_PLATFORM='offscreen'))
    assert r.returncode == 0, r.stderr
    assert r.stdout.strip().splitlines()[-1] == '[]', r.stdout
