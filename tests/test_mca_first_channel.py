"""The MCA channels are numbered from the file's first channel (#353; owner, 2026-12-01). SPEC writes
'#@CHANN n first last reduction', and the calibration E = a + b·ch + c·ch² counts from that first channel (0 in
the files seen); the reader counted from 1, so every energy was one channel high."""
import numpy as np
import pytest

import synth


def test_channels_are_counted_from_the_files_first(tmp_path):
    """SPEC's '#@CHANN n first last reduction' gives the first channel's number, 0 in the files seen; the calibration
    counts from it (owner, 2026-12-01: "Yes, it sounds like you found a problem to fix"). Without it, 1 as before."""
    from lss_core.fitcore import fluorescence as fl
    from mca_routines import mcaread
    p = tmp_path / 'one_mca'
    synth.write_mca(str(p), [np.arange(1.0, 33.0)])                          # 32 channels
    text = p.read_text()
    assert '#@CALIB 0.0 0.01 0.0\n' in text
    p.write_text(text.replace('#@CALIB 0.0 0.01 0.0\n', '#@CHANN 32 0 31 1\n#@CALIB 100 10 0\n'))
    m = mcaread(str(p))
    assert m.Par[0]['FirstChannel'] == 0 and 'Channel' not in m.Par[0]       # not '#@CHANNEL', the element
    d = fl.normalise_spectrum(m.Data[0]['Vortex'], m.Par[0], None, m.Par[0]['Calib'])
    assert list(d[:4, 0]) == pytest.approx([0.100, 0.110, 0.120, 0.130])       # 100 eV + 10 eV x (0, 1, 2, 3), in keV
    before = fl.normalise_spectrum([1, 2, 3, 4], {}, None, (100, 10, 0))      # no #@CHANN: from 1
    assert list(before[:, 0]) == pytest.approx([0.110, 0.120, 0.130, 0.140])
    assert fl.first_channel({'FirstChannel': 0}) == 0 and fl.first_channel(None) == 1
