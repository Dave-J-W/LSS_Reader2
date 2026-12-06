"""The timeline tab on a growing SPEC file (#477): what a live tick does at thousands of scans. Public data only:
NX school's 15 scans repeated (tests/test_point_times_once.long_nx, as #476 measured), files under tmp_path."""
import os

import pytest

from lss_core import timeline as timelinemod
from test_point_times_once import long_nx

pytestmark = pytest.mark.gui

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
NX = os.path.join(ROOT, 'sample_data', 'NX_school', '2026sep', '20260923')
needs_nx = pytest.mark.skipif(not os.path.exists(NX), reason='NX_school data not present')


class _CountedPeaks:
    """lss_core.timeline's ``peaks`` with its super-Gaussian fits counted (and done as before)."""

    def __init__(self, real):
        self.real, self.fitted = real, []

    def __getattr__(self, name):
        return getattr(self.real, name)

    def fit_super_gaussian(self, *a, **k):
        self.fitted.append(1)
        return self.real.fit_super_gaussian(*a, **k)


def _open(w, qapp, spec, tmp_path):
    w.resize(1600, 1000)
    w.show()
    w.openSpecFile(fname=spec)
    w.directory = str(tmp_path)
    qapp.processEvents()
    return w


@needs_nx
def test_a_live_tick_fits_only_the_new_height_scans(window, qapp, recorder, tmp_path, monkeypatch):
    """#476's fit_cache, wired (#477): one dict per open SPEC file, passed on every build; a file that grew is
    rebuilt with only its new height scans fitted; another file opened starts a new dict."""
    counted = _CountedPeaks(timelinemod.peaks)
    monkeypatch.setattr(timelinemod, 'peaks', counted)
    spec = long_nx(tmp_path / 'live', 2)                            # 30 scans, 8 of them height scans
    _open(window, qapp, spec, tmp_path)
    window.ui.PlotWidget.setCurrentWidget(window.timelineTab)
    qapp.processEvents()
    v = window.timelineTab.view
    assert len(counted.fitted) == 8 and sorted(v.items['heights']) == [4, 5, 10, 13, 19, 20, 25, 28]
    cache = window.timelineFitCache(spec)
    assert len(cache) == 8 and window.timelineFitCache(spec) is cache
    long_nx(tmp_path / 'live', 3)                                    # 15 scans more, as a live run adds them
    window.updateTimeline()
    assert len(counted.fitted) == 8 + 4                              # only the new copy's 4 height scans fitted
    assert sorted(v.items['heights'])[-4:] == [34, 35, 40, 43] and len(v.items['scans']) == 45
    assert window.timelineFitCache(spec) is cache and len(cache) == 12
    _open(window, qapp, NX, tmp_path)                                # another file: a new dict, so NX's 4 height
    window.updateTimeline()                                          # scans (the same columns as the first copy's)
    assert len(counted.fitted) == 12 + 4                             # are fitted again, not taken from the other's
    assert window.timelineFitCache(NX) is not cache and len(window.timelineFitCache(NX)) == 4
    assert recorder.exceptions == []
