"""#743 (Fit lines "and not freeze"): the result list's per-element tooltips find the paired per-element result once
per redraw of the list, not once per row.

The heartbeat (views/heartbeat.py) found the window frozen for over a second on a real seven-element scan in
updateMcaInt: each row's tooltip (mcaElementsTip) asked mcaElementsPaired again, which digests every spectrum
(mcaElementsStale), so the work grew as the square of the rows. The tooltips are the same; only the count changes."""
import test_fitlines_window as tfw


def test_the_result_list_digests_each_spectrum_once_not_once_a_row(window, qapp, tmp_path, recorder, monkeypatch):
    w = tfw._open_elements(window, qapp, tmp_path)
    w.mcaFitLines()
    qapp.processEvents()
    assert recorder.exceptions == []
    assert w.mcaElementsPaired() is not None          # the per-element result pairs with the rows
    rows = len(w.mcaIntData)
    assert rows > 1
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
    spectra = len(w.mcaElementsData.key['spectra'])
    assert calls['paired'] <= 3, calls                 # once for the list (and the plot's own), not once a row
    assert calls['digest'] <= 3 * spectra, (calls, spectra, rows)     # was rows x spectra
    assert [w.ui.mcaDataListWidget.item(i).toolTip() for i in range(rows)] == tips    # the same tooltips
    assert recorder.exceptions == []
