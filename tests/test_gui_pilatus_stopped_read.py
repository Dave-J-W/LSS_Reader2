"""#592: a Pilatus frame read stopped by Cancel keeps only the frames it read selected, so that no tab draws a frame
never read (before: KeyError in pilFrameNormalised, logged by the exception hook)."""
import sweep


def test_a_stopped_read_keeps_the_frames_read_and_says_so(loaded, qapp, recorder, monkeypatch):
    w = loaded
    sweep._select_scans(w, qapp, [0])
    w.flushPendingSelection()
    qapp.processEvents()
    total = w.ui.imageListWidget.count()
    assert total > 3
    real = w.stepProgress
    frames = []

    def cancel_after_two(p, n=1, text=None):                # Cancel pressed while the third frame is read
        stopped = real(p, n, text)
        if text and text.startswith('frame #'):
            frames.append(text)
            return stopped or len(frames) >= 2
        return stopped
    monkeypatch.setattr(w, 'stepProgress', cancel_after_two)
    w.pilData.clear()
    w.pilErrorData.clear()
    recorder.messages.clear()
    sweep._select_images(w, qapp)                           # every frame selected
    w.flushPendingSelection()
    qapp.processEvents()
    assert recorder.exceptions == []
    rows = sorted(w.ui.imageListWidget.row(it) for it in w.ui.imageListWidget.selectedItems())
    assert rows == list(w.selectedPilFramesNums) and len(rows) == 2
    assert all(i in w.pilData for i in rows)
    assert len(w.pilSelectedQzs) == len(w.pilSelected_AbsNum) == 2
    assert not w.ui.imageSelectAllCheckBox.isChecked()
    assert any('2 of the %d selected were read' % total in m for m in recorder.messages)
    assert w.ui.refQzListWidget.count() == 2               # #588's list: the frames read
    monkeypatch.undo()
    sweep._select_images(w, qapp)                           # all again, read in full
    w.flushPendingSelection()
    qapp.processEvents()
    assert len(w.selectedPilFramesNums) == total and recorder.exceptions == []
