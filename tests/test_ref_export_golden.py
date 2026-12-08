"""Byte-level fixtures of today's reflectivity export (_ref.txt, _rrf.txt).

Purpose: acceptance test 1 of docs/handoff/19-lss-reader-covariance-contract.md
("legacy byte identity"). The files in tests/reference/legacy_export/ were
written by the unmodified reduction code. Since 2026-12-03 (owner) the check is to 1 ppm, on the numbers
each file is written from, not byte for byte: ``tests/legacy_golden.py``. After the covariance work, the
program must still be able to write these bytes, as ``_ref_legacy.txt`` /
``_rrf_legacy.txt``. Since 2026-12-07 (#372) the window does so when "+ legacy" is ticked, with any patch method:
``test_legacy_box_writes_the_fixtures_beside_the_default_patch`` holds those files to the same fixtures.
The only change the hand-off permits is the Qz-squared aliasing fix (trap
T8), which affects the ``qz2`` case alone; it was made on 2026-11-17 and the
``qz2`` fixture was regenerated then (it is now identical to ``plain``).

Regenerate (only for a deliberate, recorded change):

    LSS_UPDATE_GOLDEN=1 pytest tests/test_ref_export_golden.py -m "slow or not slow"

``LSS_UPDATE_GOLDEN=full`` writes only the full-precision ``full/`` files, where the bytes still match.
"""
import os

import numpy as np
import pytest

import legacy_golden
import sweep

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
GOLDEN = os.path.join(ROOT, 'tests', 'reference', 'legacy_export')
NX = os.path.join(ROOT, 'sample_data', 'NX_school', '2026sep', '20260923')
LEGACY_SUFFIX = ''          # becomes '_legacy' once the two-chain export exists

pytestmark = pytest.mark.gui


@pytest.fixture(autouse=True)
def _restore_flat_field_mode(monkeypatch):
    """reduce_and_save's ff='legacy' switches lss_core.images.FLAT_FIELD_EXACT off; put it back afterwards."""
    from lss_core import images
    monkeypatch.setattr(images, 'FLAT_FIELD_EXACT', images.FLAT_FIELD_EXACT)


def reduce_and_save(w, qapp, recorder, out, scan_rows, drops=(), rrf=True,
                    qz2=False, norm=None, qoff=None, method='legacy', errors='legacy', ff='legacy'):
    """Patch the given scans, apply display options, press Export.

    ``drops`` holds one text per join (as typed into the patch dialog's drop
    box, e.g. '0,-1'), '' for none. ``method``: the patch fit preference;
    'legacy' (the fixtures were written with it), or None for the default.
    ``errors``: 'legacy' (the fixtures' error model; the default is budget x
    1.12 since 2026-11-28), or None to keep the window's.
    ``ff``: 'legacy' (PILATUS3 frames as camserver stored them, as the fixtures were written; the default
    applies the flat field exactly since 2026-12-03, #390), or None to keep the window's.
    Returns the two file paths.
    """
    if method is not None:
        w.setPreference('ref_patch_method', method)
    if method == 'legacy' and qoff is None:
        w.setPreference('ref_qoff_mode', 'manual')   # the fixtures have Qoff 0; it is proposed by itself since #429
    if ff == 'legacy':
        w.setPreference('pilatus_ff_legacy', True)
    if errors == 'legacy':
        w.errorModeComboBox.setCurrentIndex(0)  # the legacy files; the default is budget x 1.12 since 2026-11-28
        recorder.messages.clear()               # its 'Error model: legacy' note
    sweep._select_scans(w, qapp, scan_rows)
    sweep._select_images(w, qapp)
    w.ui.pilRefPatchPushButton.click()
    qapp.processEvents()
    joins = len(scan_rows) - 1
    for j in range(joins):
        text = drops[j] if j < len(drops) else ''
        if text:
            w.uirefpatch.dropLineEdit.setText(text)
            w.uirefpatch.dropPushButton.click()
            qapp.processEvents()
        w.uirefpatch.nextPushButton.click()
        qapp.processEvents()
    assert w.ui.PlotWidget.currentWidget() is w.ui.refTab, 'patch did not finish'
    if qoff is not None:
        w.ui.refQoffLineEdit.setText(str(qoff))
        w.ui.refQoffLineEdit.returnPressed.emit()
    if norm is not None:
        w.ui.refNormLineEdit.setText(str(norm))
        w.ui.refNormFacCheckBox.setChecked(True)
    if rrf:
        w.ui.refRRFCheckBox.setChecked(True)
    if qz2:
        w.ui.refQzSqrCheckBox.setChecked(True)
    qapp.processEvents()
    recorder.save_name = out
    w.ui.refExportPushButton.click()
    qapp.processEvents()
    assert recorder.exceptions == []
    return out + '_ref.txt', out + '_rrf.txt'


SYNTHETIC_CASES = {
    'plain': {},
    'drops': {'drops': ['-1']},
    'norm_factor': {'norm': 2.5},
    'qoff': {'qoff': 0.0005},
    'qz2': {'qz2': True},
    'no_rrf': {'rrf': False},
}

# The fixture a case's file must equal when it has none of its own. Owner, 2026-11-26: "Always export
# both raw and normalized reflectivity": Export writes _rrf.txt whether or not R/RF is ticked, so the
# unticked case, the plain settings otherwise, writes plain's R/R_F, byte for byte (before: no file).
# No fixture file changed (rule 3).
SAME_AS = {('no_rrf', 'rrf'): 'plain'}


def _compare(case, kind, path, seen):
    """Rule 3 to 1 ppm (owner, 2026-12-03; ``tests/legacy_golden.py``)."""
    fixture = '%s_%s%s' % (SAME_AS.get((case, kind), case), kind, LEGACY_SUFFIX)
    legacy_golden.compare('%s_%s%s' % (case, kind, LEGACY_SUFFIX), path, seen, fixture)


@pytest.mark.parametrize('case', list(SYNTHETIC_CASES))
def test_synthetic_export_matches_its_fixture(case, loaded, qapp, recorder,
                                             tmp_path, monkeypatch):
    seen = legacy_golden.capture(monkeypatch)
    ref, rrf = reduce_and_save(loaded, qapp, recorder, str(tmp_path / 'out'),
                               [0, 1], **SYNTHETIC_CASES[case])
    _compare(case, 'ref', ref, seen)
    _compare(case, 'rrf', rrf, seen)


@pytest.mark.slow
@pytest.mark.skipif(not os.path.exists(NX), reason='NX_school data not present')
@pytest.mark.parametrize('case,kw', [
    ('nx_scans_6-9', {}),
    ('nx_scans_6-9_drops', {'drops': ['0', '-1', '0,-1']}),
])
def test_real_export_matches_its_fixture(case, kw, window, qapp, recorder,
                                        tmp_path, monkeypatch):
    seen = legacy_golden.capture(monkeypatch)
    window.openSpecFile(fname=NX)
    window.directory = str(tmp_path)
    qapp.processEvents()
    ref, rrf = reduce_and_save(window, qapp, recorder, str(tmp_path / 'out'),
                               [5, 6, 7, 8], **kw)
    _compare(case, 'ref', ref, seen)
    _compare(case, 'rrf', rrf, seen)


# ---- what the files contain today (format part of the xmodfit interface) --

def test_export_format(loaded, qapp, recorder, tmp_path):
    ref, rrf = reduce_and_save(loaded, qapp, recorder, str(tmp_path / 'out'),
                               [0, 1])
    for path in (ref, rrf):
        with open(path) as f:
            lines = f.read().splitlines()
        assert len(lines) == 14
        for line in lines:
            fields = line.split('\t')
            assert len(fields) == 3
            for field in fields:       # %.4e: d.dddde[+-]dd
                assert len(field) == 10 and field[1] == '.' and field[6] == 'e'
    a, b = np.loadtxt(ref), np.loadtxt(rrf)
    assert np.all(np.diff(a[:, 0]) > 0)
    assert a[:, 0] == pytest.approx(b[:, 0])           # Qoff is 0 by default
    assert np.all(a[:, 2] > 0) and np.all(b[:, 2] > 0)


def test_rrf_q_column_is_shifted_by_qoff(loaded, qapp, recorder, tmp_path):
    ref, rrf = reduce_and_save(loaded, qapp, recorder, str(tmp_path / 'out'),
                               [0, 1], qoff=0.0005)
    a, b = np.loadtxt(ref), np.loadtxt(rrf)
    assert b[:, 0] - a[:, 0] == pytest.approx(0.0005, abs=6e-7)


def test_norm_factor_divides_both_columns(loaded, qapp, recorder, tmp_path):
    """As coded: the typed factor is applied on top of the automatic
    normalisation to the plateau below Qc, to value and error alike."""
    ref1, _ = reduce_and_save(loaded, qapp, recorder, str(tmp_path / 'a'),
                              [0, 1])
    plain = np.loadtxt(ref1)
    loaded.ui.refNormLineEdit.setText('2.5')
    loaded.ui.refNormFacCheckBox.setChecked(True)
    qapp.processEvents()
    recorder.save_name = str(tmp_path / 'b')
    loaded.ui.refExportPushButton.click()
    qapp.processEvents()
    scaled = np.loadtxt(str(tmp_path / 'b_ref.txt'))
    assert scaled[:, 1] == pytest.approx(plain[:, 1] / 2.5, rel=2e-4)
    assert scaled[:, 2] == pytest.approx(plain[:, 2] / 2.5, rel=2e-4)


def test_qz2_display_option_does_not_change_saved_q(loaded, qapp, recorder,
                                                    tmp_path):
    ref, rrf = reduce_and_save(loaded, qapp, recorder, str(tmp_path / 'out'),
                               [0, 1], qz2=True)
    a, b = np.loadtxt(ref), np.loadtxt(rrf)
    assert b[:, 0] == pytest.approx(a[:, 0], rel=2e-4)


def test_merge_scales_the_new_scan_in_place_as_coded(window):
    """Hand-off trap T3: oneDjoin(mtype='merge') writes the scaled values
    back into the array it was given, so joining the same scan twice scales
    it twice. Two reduction chains must each work on their own copies."""
    import synth
    q1, q2 = np.linspace(0.01, 0.05, 9), np.linspace(0.04, 0.10, 13)
    mk = lambda q, f: np.column_stack(
        [q, 250 * synth.reflectivity(q) / f, 0.25 * synth.reflectivity(q) / f])
    new = mk(q2, 1.42)
    before = new.copy()
    window.oneDjoin(mk(q1, 1.0), new, mtype='merge')
    assert new[:, 1] == pytest.approx(before[:, 1] * 1.42)
    assert not np.allclose(new[:, 2], before[:, 2])


# ---- #372: the legacy files beside a joint patch (the "+ legacy" box) ------

@pytest.mark.parametrize('case', list(SYNTHETIC_CASES))
def test_legacy_box_writes_the_fixtures_beside_the_default_patch(case, loaded, qapp, recorder, tmp_path,
                                                                 monkeypatch):
    """Acceptance test 1 of docs/handoff/19 (section 2.5) in the window: with the default (joint) patch and the
    "+ legacy" box ticked (owner, 2026-12-07), Export also writes <name>_ref_legacy.txt and _rrf_legacy.txt,
    which hold the legacy fixtures to rule 3's tolerance. The error model and flat field are the fixtures' own
    (they were written with them); the patch method and the main files are the window's default."""
    loaded.setPreference('ref_qoff_mode', 'manual')    # the fixtures have Qoff 0 (the qoff case sets its own)
    loaded.refLegacyCheckBox.setChecked(True)
    seen = legacy_golden.capture(monkeypatch)
    out = str(tmp_path / 'out')
    ref, rrf = reduce_and_save(loaded, qapp, recorder, out, [0, 1], method=None, **SYNTHETIC_CASES[case])
    assert loaded.prefs.get('ref_patch_method', 'joint') != 'legacy'
    assert os.path.exists(ref) and os.path.exists(rrf)
    for kind in ('ref', 'rrf'):
        fixture = '%s_%s' % (SAME_AS.get((case, kind), case), kind)
        legacy_golden.compare('%s_%s' % (case, kind), '%s_%s_legacy.txt' % (out, kind), seen, fixture)
    assert any('Legacy files written' in str(m) for m in recorder.messages)


def test_legacy_box_is_off_by_default_and_writes_nothing_then(loaded, qapp, recorder, tmp_path):
    """Owner, 2026-12-07: the everyday export stays two files."""
    assert not loaded.refLegacyCheckBox.isChecked()
    out = str(tmp_path / 'out')
    reduce_and_save(loaded, qapp, recorder, out, [0, 1], method=None)
    assert os.path.exists(out + '_ref.txt') and os.path.exists(out + '_rrf.txt')
    assert not [f for f in os.listdir(tmp_path) if f.endswith('_legacy.txt')]
