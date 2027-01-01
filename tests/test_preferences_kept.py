"""Every preference the program writes or reads is kept at a restart (#465 plan 3, spec C2).

lss_core.preferences.save() writes, and load() reads, only the keys of DEFAULTS and OPTIONAL. A key the window sets
that they lack holds for one session and is gone at the next start: until 2026-12-08, timeline_dose, timeline_env,
burn_estimator_2026_11_28 and export_legacy (gid_background_patch, only read, could not be turned off).

The keys are found in the program's source: every setPreference or setMapPreference call with a literal key, every
<x>.prefs.get / .pop / [...] with one, and prefsdialog's ROWS. A write whose key is in a variable is listed in
VARIABLE with the keys it can be, so a new one fails test_every_write_with_a_variable_key_is_listed.
"""
import ast
import glob
import json
import os

import pytest

import prefsdialog
from lss_core import preferences

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
PACKAGES = ('lss_core', 'views', 'expgui', 'ngui', 'lss_toolbox')
WRITERS = ('setPreference', 'setMapPreference')
VARIABLE = {                              # (file, enclosing function, the key's expression) -> the keys it can be
    ('mainwindow.py', 'apply', 'pref'): ('peak_fit', 'mca_fit'),          # buildCutFitDialog's Apply
    ('mainwindow.py', 'setMapPreference', 'key'): ('map_display', 'map_export'),
    ('mainwindow.py', 'flushSplitterSizes', 'key'): ('mca_split',),       # keepSplitter's key= (setupMcaLayout)
    # the Experiment layout's File › Preferences… (expgui.prefs.LayoutPrefs): its map rows, greyed there
    ('expgui/prefs.py', 'setMapPreference', 'key'): ('map_display', 'map_export'),
    # and every row's write, passed on to the old window's setPreference when the layout is its child (the fix
    # round of 2026-12-24: one source of truth): the dialog's keys
    ('expgui/prefs.py', 'setPreference', 'key'): tuple(sorted(prefsdialog.setting_names())),
    # #961 batch C: the Monitors tab's monitor rule, and Settings › Experiment options (interim)'s ticks and its
    # low-background count, each kept as File › Preferences… keeps it
    ('expgui/window.py', 'monitor_rule_changed', 'MR.PREF'): ('monitor_doubt',),
    ('expgui/interim.py', '_write', 'key'): ('mca_elements', 'mca_fit_data_weights', 'mca_fit_recommended',
                                             'patch_foil_prior', 'ref_keep_saturated', 'ref_low_background'),
}


def _sources():
    files = glob.glob(os.path.join(ROOT, '*.py'))
    for pkg in PACKAGES:
        files += glob.glob(os.path.join(ROOT, pkg, '**', '*.py'), recursive=True)
    return sorted(files)


def _walk(tree):
    """(the innermost enclosing function's name, node) for every node of ``tree``."""
    stack = [('', tree)]
    while stack:
        fn, node = stack.pop()
        yield fn, node
        inner = node.name if isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef)) else fn
        stack.extend((inner, child) for child in ast.iter_child_nodes(node))


def _literal(node):
    return node.value if isinstance(node, ast.Constant) and isinstance(node.value, str) else None


def _is_prefs(node):
    return isinstance(node, ast.Attribute) and node.attr == 'prefs'         # self.prefs, w.prefs, window.prefs


def _scan():
    """(keys written, keys read, {(file, function, expression)} of the writes with a variable key)."""
    written, read, variable = set(), set(), set()
    for path in _sources():
        with open(path, encoding='utf-8') as f:
            tree = ast.parse(f.read(), path)
        rel = os.path.relpath(path, ROOT).replace(os.sep, '/')
        for fn, node in _walk(tree):
            if isinstance(node, ast.Call) and isinstance(node.func, ast.Attribute) and node.args:
                key = _literal(node.args[0])
                if node.func.attr in WRITERS:
                    if key is None:
                        variable.add((rel, fn, ast.unparse(node.args[0])))
                    else:
                        written.add(key)
                elif node.func.attr in ('get', 'pop') and _is_prefs(node.func.value) and key is not None:
                    read.add(key)
            elif isinstance(node, ast.Subscript) and _is_prefs(node.value) and _literal(node.slice) is not None:
                (written if isinstance(node.ctx, ast.Store) else read).add(_literal(node.slice))
    return written, read, variable


def test_every_write_with_a_variable_key_is_listed():
    assert _scan()[2] == set(VARIABLE)


def test_every_key_the_program_writes_or_reads_is_kept():
    import prefsdialog
    written, read, _ = _scan()
    keys = (written | read | {r.key for r in prefsdialog.ROWS if r.key}
            | {k for ks in VARIABLE.values() for k in ks})
    kept = set(preferences.DEFAULTS) | set(getattr(preferences, 'OPTIONAL', {}))
    assert sorted(keys - kept) == []


def _another(value):
    """A value of the type of ``value`` and unlike it."""
    if isinstance(value, bool):
        return not value
    if isinstance(value, float):
        return value + 1.5
    if isinstance(value, str):
        return value + 'x'
    if isinstance(value, list):
        return value + [1]
    if isinstance(value, dict):
        return dict(value, kept=1)
    raise AssertionError('no other value for %r' % (value,))


@pytest.mark.parametrize('key', sorted(preferences.DEFAULTS))
def test_a_changed_value_is_read_back(key, tmp_path, monkeypatch):
    monkeypatch.setenv(preferences.ENV, str(tmp_path / 'p.json'))
    p = preferences.load()
    p[key] = _another(preferences.DEFAULTS[key])
    assert preferences.save(p) is None
    assert preferences.load()[key] == p[key]


def test_an_optional_key_is_absent_until_chosen(tmp_path, monkeypatch):
    """timeline_env (#477): absent, the file's first environment column is drawn; '' is "Environment: none",
    chosen, and is kept as such."""
    monkeypatch.setenv(preferences.ENV, str(tmp_path / 'p.json'))
    assert preferences.OPTIONAL == {'timeline_env': str, 'private_studies_dir': str,    # the second: Studies window
                                      'mca_preset': dict,                       # the MCA fit presets (#636)
                                      'mca_presets': dict,                      # the user's own presets (#636)
                                      'exp_monitor_model': dict,                # the layout's monitor (e2)
                                      'exp_normalisation': dict,                # what every experiment divides by (#921)
                                      'burn_scatter_quantity': str,             # the burn's Scatter of (#716)
                                      'monitor_doubt_mca': int,                 # the MCA's monitor rule (#738)
                                      'mca_check_panels': int}                  # the Fit check's 1/2/4 (#738 7b)
    assert set(preferences.OPTIONAL).isdisjoint(preferences.DEFAULTS)     # else load()'s DEFAULTS branch wins
    p = preferences.load()
    assert 'timeline_env' not in p
    assert preferences.save(p) is None and 'timeline_env' not in preferences.load()
    for chosen in ('', 'SurfPress'):
        p['timeline_env'] = chosen
        assert preferences.save(p) is None
        assert preferences.load()['timeline_env'] == chosen
    with open(preferences.path(), 'w') as f:
        json.dump({'timeline_env': 3}, f)                 # the wrong type: dropped, as for any key
    assert 'timeline_env' not in preferences.load()


@pytest.mark.gui
def test_the_window_keeps_them_across_a_restart(window, qapp, recorder, tmp_path):
    from mainwindow import MainWindow
    window.setPreference('timeline_dose', True)
    window.setPreference('burn_estimator_2026_11_28', True)
    window.setPreference('timeline_env', 'SurfPress')
    window.refLegacyCheckBox.setChecked(True)            # Export's "+ legacy" (#372)
    w = MainWindow()                                     # the next start reads the file
    w.directory = str(tmp_path)
    try:
        assert w.prefs['timeline_dose'] is True and w.prefs['burn_estimator_2026_11_28'] is True
        assert w.prefs['timeline_env'] == 'SurfPress'
        assert w.prefs['export_legacy'] is True and w.refLegacyCheckBox.isChecked()
        assert w.prefs['gid_background_patch'] is True   # GID patches in the background unless turned off
    finally:
        w.close()
        w.deleteLater()
        qapp.processEvents()
    assert recorder.exceptions == []
