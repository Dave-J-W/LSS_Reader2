"""The GID, GIXOS and GISAXS Raw pages follow the PILATUS3 reading (#947, item 2 of the stage-5 follow-ups): at the
default flat field (None) a frame is read as the old GUI's preference says (images.FLAT_FIELD_EXACT), which may change
while the Experiment layout is open. Their keys now hold that reading, and the preference's handler
(prefsdialog._pilatus_reading) asks each of them to sync, as it asks the Reflectivity Raw page to read again; before,
only the Reflectivity page heard of it."""
import types

import pytest

from lss_core import images


def _model(**settings):
    return types.SimpleNamespace(exp=object(), scans=[1], settings=dict(settings))


@pytest.mark.parametrize('name', ['gid', 'gixos'])
def test_the_raw_page_s_key_holds_the_reading(monkeypatch, name):
    import importlib
    mod = importlib.import_module('expgui.%s' % name)
    page = types.SimpleNamespace(model=_model())
    monkeypatch.setattr(images, 'FLAT_FIELD_EXACT', True)
    exact = mod.RawPage._key(page)
    monkeypatch.setattr(images, 'FLAT_FIELD_EXACT', False)
    assert mod.RawPage._key(page) != exact


def test_the_gisaxs_frame_key_holds_the_reading(monkeypatch):
    from expgui import gisaxs as S
    m = types.SimpleNamespace(settings=dict(S.DEFAULTS))
    monkeypatch.setattr(images, 'FLAT_FIELD_EXACT', True)
    exact = S.GISAXSModel.frame_key(m)
    monkeypatch.setattr(images, 'FLAT_FIELD_EXACT', False)
    assert S.GISAXSModel.frame_key(m) != exact


def test_the_preference_tells_every_pilatus_raw_page(monkeypatch):
    import prefsdialog
    calls = []

    class Page:
        def __init__(self, name):
            self.name = name

        def reading_changed(self):
            calls.append((self.name, 'read'))

        def sync(self):
            calls.append((self.name, 'sync'))
    pages = {(e, 'raw'): Page(e) for e in ('reflectivity', 'gid', 'gixos', 'gisaxs', 'fluorescence')}
    window = types.SimpleNamespace(experimentLayoutsWindow=types.SimpleNamespace(pages=pages))
    monkeypatch.setattr(images, 'FLAT_FIELD_EXACT', True)
    prefsdialog._pilatus_reading(window, True)                 # "as camserver stored": the reading is not exact
    assert images.FLAT_FIELD_EXACT is False
    assert calls == [('reflectivity', 'read'), ('gid', 'sync'), ('gixos', 'sync'), ('gisaxs', 'sync')]
    prefsdialog._pilatus_reading(types.SimpleNamespace(), False)   # no layout window: nothing to tell
    assert images.FLAT_FIELD_EXACT is True
