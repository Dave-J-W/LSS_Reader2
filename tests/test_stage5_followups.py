"""Three of the stage-5 follow-ups (#947, found while fixing the stale caches of #937): the Reflectivity page's run
median keyed on the PILATUS3 reading, its count chart labelled with what the rows divide by, and the MCA reader's cache
kept for the default beamline alone."""
import pytest

from expgui import divide as D


def test_the_run_median_s_key_holds_the_reading_a_default_flat_field_stands_for(monkeypatch):
    """At the default flat field (None) the reading follows the old GUI's preference (images.FLAT_FIELD_EXACT): a run
    median made one way is not shown for the other (before #947 the page kept it)."""
    from expgui import refl as R
    from lss_core import images
    m = R.ReflModel()
    m.exp, m.spec = object(), 'sample_data/NX_school/2026sep/20260923'
    st = dict(R.DEFAULTS)
    monkeypatch.setattr(images, 'FLAT_FIELD_EXACT', True)
    exact = m.run_res_key(st)
    monkeypatch.setattr(images, 'FLAT_FIELD_EXACT', False)
    stored = m.run_res_key(st)
    assert exact is not None and stored is not None and exact != stored
    st['divide'] = dict(D.DEFAULT, flat_field='exact')             # a reading named: the preference does not matter
    assert m.run_res_key(st)[-1] is True


@pytest.mark.parametrize('by, label', [('Monc', 'counts / Monc'), ('photons', 'counts / Monc'),
                                       ('Monp', 'counts / Monp'), ('time', 'counts / s'), ('none', 'counts')])
@pytest.mark.parametrize('absorbers', [True, False])
def test_the_count_chart_names_what_its_rows_divide_by(by, label, absorbers):
    """#961: the chart's label is ``refl.rows_label`` (``divide.frame_label``), which names the absorbers too (the
    rows are over T(n) with them out: count_label, which this tested before, left that out), from the settings the
    result was made with."""
    from expgui import refl as R
    m = R.ReflModel()
    m.settings['divide'] = dict(D.DEFAULT, by=by, absorbers=absorbers)
    want = '%s, absorbers %s' % (label, 'out' if absorbers else 'in')
    assert R.rows_label(m) == want
    m.result, m.made_settings = object(), dict(m.settings)          # a result made so, then the badges changed
    m.settings['divide'] = dict(D.DEFAULT, by='time' if by != 'time' else 'none', absorbers=not absorbers)
    assert R.rows_label(m) == want


def test_the_mca_cache_keeps_the_default_beamline_s_reading_alone(monkeypatch, tmp_path):
    """The cache is keyed on the file alone; a reading for another beamline is made each time rather than taken from
    the default's (before #947 the second beamline was given the first one's spectra)."""
    import mca_routines
    from lss_core import mcafiles
    path = tmp_path / 'one_mca'
    path.write_text('x')
    calls = []

    class Read:
        def __init__(self, beamline):
            self.Data, self.Par = {'beamline': beamline}, {}
    monkeypatch.setattr(mca_routines, 'mcaread', lambda p, beamline: (calls.append(beamline), Read(beamline))[1])
    mcafiles.CACHE.clear()
    assert mcafiles.read_mca(str(path))[0]['beamline'] == 'APS-15IDC'
    assert mcafiles.read_mca(str(path), beamline='other')[0]['beamline'] == 'other'
    assert mcafiles.read_mca(str(path))[0]['beamline'] == 'APS-15IDC'
    assert calls == ['APS-15IDC', 'other']                      # the default's kept, the other's read
