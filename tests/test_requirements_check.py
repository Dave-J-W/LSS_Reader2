"""#713: a required package missing from the Python that runs the reader is named at start-up, with what stops
working and the install command; the workbook says so too instead of a bare "No module named 'openpyxl'"."""
import sys

import pytest

from lss_core import requirements_check as rc
from lss_core import workbook


def test_requirement_names_drop_versions_extras_markers_and_comments(tmp_path):
    p = tmp_path / 'requirements.txt'
    p.write_text('# the reader\nnumpy\npyqtgraph>=0.14,<0.15\n\n-r other.txt\nfoo[bar]==1.0 ; python_version>"3"\n'
                 'pillow  # images\n', encoding='utf-8')
    assert rc.requirement_names(str(p)) == ['numpy', 'pyqtgraph', 'foo', 'pillow']


def test_no_requirements_file_means_nothing_to_check(tmp_path):
    assert rc.requirement_names(str(tmp_path / 'absent.txt')) == []
    assert rc.missing(str(tmp_path / 'absent.txt')) == []


def test_missing_names_what_is_absent_by_its_import_name(tmp_path):
    p = tmp_path / 'requirements.txt'
    p.write_text('numpy\npillow\nno_such_package_713\n', encoding='utf-8')
    assert rc.import_name('pillow') == 'PIL' and rc.import_name('PyQt5') == 'PyQt5'
    assert rc.missing(str(p)) == ['no_such_package_713']


def test_the_repository_requirements_are_parsed():
    names = rc.requirement_names()
    assert 'openpyxl' in names and 'numpy' in names


def test_the_message_says_what_stops_and_how_to_install():
    assert rc.message([]) is None
    text = rc.message(['openpyxl'])
    assert text.startswith('Missing Python package: openpyxl (no workbook')
    assert rc.INSTALL in text and sys.executable in text
    assert rc.message(['openpyxl', 'orsopy']).startswith('Missing Python packages: ')


@pytest.fixture
def no_openpyxl(monkeypatch):
    for name in list(sys.modules):
        if name == 'openpyxl' or name.startswith('openpyxl.'):
            monkeypatch.delitem(sys.modules, name)
    monkeypatch.setitem(sys.modules, 'openpyxl', None)     # import openpyxl now raises ImportError


def test_without_openpyxl_the_workbook_says_why_and_reading_settings_gives_none(tmp_path, no_openpyxl):
    path = tmp_path / 'sample.xlsx'
    path.write_bytes(b'not read')
    assert workbook.read_settings(str(path)) == {}
    with pytest.raises(ImportError, match='openpyxl.*pip install -r requirements.txt'):
        workbook.Workbook(str(tmp_path / 'new.xlsx'))


def test_start_up_checks_unless_turned_off(tmp_path, monkeypatch):
    p = tmp_path / 'requirements.txt'
    p.write_text('no_such_package_713\n', encoding='utf-8')
    monkeypatch.setenv('LSS_READER_PACKAGE_CHECK', '1')
    assert rc.startup_message(str(p)).startswith('Missing Python package: no_such_package_713.')
    monkeypatch.setenv('LSS_READER_PACKAGE_CHECK', '0')
    assert rc.startup_message(str(p)) is None


def test_create_app_posts_the_message(tmp_path):
    """The start-up wiring, in a process of its own as tests/test_reader_log.py starts the program."""
    import os
    import subprocess
    code = ("import LSS_Reader\n"
            "from lss_core import requirements_check as rc\n"
            "rc.missing = lambda path=None: ['openpyxl']\n"
            "app, w = LSS_Reader.create_app(['test'])\n"
            "print([t for _, title, t in w.messages if title == 'Packages'])\n")
    env = dict(os.environ, LSS_READER_PACKAGE_CHECK='1')
    root = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
    out = subprocess.run([sys.executable, '-W', 'ignore', '-c', code], cwd=root, env=env, capture_output=True,
                         text=True, timeout=120)
    assert out.returncode == 0, out.stderr[-2000:]
    assert 'Missing Python package: openpyxl (no workbook' in out.stdout
