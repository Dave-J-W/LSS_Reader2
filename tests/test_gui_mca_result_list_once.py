"""#743 (Fit lines "and not freeze"): the result list's per-element tooltips find the paired per-element result once
per redraw of the list, not once per row.

The heartbeat (views/heartbeat.py) found the window frozen for over a second on a real seven-element scan in
updateMcaInt: each row's tooltip (mcaElementsTip) asked mcaElementsPaired again, which digests every spectrum
(mcaElementsStale), so the work grew as the square of the rows. The tooltips are the same; only the count changes,
and it no longer grows with the rows."""
import sweep
import test_fitlines_window as tfw


def _counts(window, qapp, tmp_path, recorder, monkeypatch, npts):
    """Fit lines with the per-element fits on a synthetic seven-element scan of ``npts`` spectra, then one redraw of
    the result list: (pairings, digests per spectrum, rows), the tooltips checked unchanged by the redraw."""
    w = window
    spec = tfw._elements_spec(tmp_path, npts=npts)
    w.prefs['auto_save'] = False
    w.prefs['save_asks_note'] = False
    w.setPreference('mca_elements', True)
    w.openSpecFile(fname=spec)
    w.directory = str(tmp_path)
    qapp.processEvents()
    sweep._select_scans(w, qapp, None)
    sweep._select_images(w, qapp, None)
    w.ui.mcaRanLineEdit.setText(tfw.EL_RANGE)
    w.mcaFitLines()
    qapp.processEvents()
    assert recorder.exceptions == []
    assert w.mcaElementsPaired() is not None          # the per-element result pairs with the rows
    rows = len(w.mcaIntData)
    tips = [w.ui.mcaDataListWidget.item(i).toolTip() for i in range(rows)]
    assert any('Per-element fits' in t for t in tips), tips[:2]
    calls = {'digest': 0, 'paired': 0}
    digest, paired = w.mcaElementsDigest, w.mcaElementsPaired

    def counted_digest(n):
        calls['digest'] += 1
        return digest(n)

    def counted_paired():
        calls['paired'] += 1
        return paired()
    monkeypatch.setattr(w, 'mcaElementsDigest', counted_digest)
    monkeypatch.setattr(w, 'mcaElementsPaired', counted_paired)
    w.updateMcaInt()
    monkeypatch.undo()
    assert [w.ui.mcaDataListWidget.item(i).toolTip() for i in range(rows)] == tips    # the same tooltips
    assert recorder.exceptions == []
    return calls['paired'], calls['digest'] / len(w.mcaElementsData.key['spectra']), rows


def test_the_result_list_digests_each_spectrum_a_fixed_number_of_times_whatever_the_rows(
        window, qapp, tmp_path, recorder, monkeypatch):
    """Two scans, of 3 and 6 spectra: the pairings in one redraw of the list, and the digests per spectrum, are the
    same for both and small. Before the fix they grew with the rows (one pairing per row, each digesting every
    spectrum)."""
    small = _counts(window, qapp, tmp_path / 'small', recorder, monkeypatch, 3)
    large = _counts(window, qapp, tmp_path / 'large', recorder, monkeypatch, 6)
    assert large[2] > small[2] > 1, (small, large)    # more rows
    assert small[0] == large[0] <= 3, (small, large)  # pairings: once for the list (and the plot's own), not a row
    assert small[1] == large[1] <= 3, (small, large)  # digests per spectrum: flat, not rows x
