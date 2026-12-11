"""A fluorescence burn scan (#399, the experiment layout's Fluorescence › Dynamics): 'ascan ih 0 0 N-1 ctime' with
the Vortex alone, one MCA spectrum per point in the real per-point layout (synthetic.interleaved), a Gaussian line at
LINE_KEV whose area falls as exp(-decay t) (t: each spectrum's middle, s from the first one's start) over a flat
background. Known truth: the area per spectrum."""
import os

import numpy as np

from synthetic import interleaved as il

LINE_KEV = 6.40
CHANNELS = 2048             # 0 to 10.24 keV at interleaved.CALIB's 5 eV a channel: the line and its window inside
SIGMA_CH = 14.5             # the line's sigma, channels: 0.17 keV FWHM at 6.4 keV, the detector's width
BACKGROUND = 20.0           # counts per channel
AREA0 = 5e4                 # the line's counts at t = 0


def write(root, npts=8, decay=0.0, ctime=2.0, seed=0, name='burnfluo', nscans=1):
    """Write the SPEC file and vortex/ into ``root``; returns (spec path, dict(t_mid, area, line_kev)). ``nscans``:
    that many burn scans, S# 1, 2, ..., one after another, each with the same truth and noise of its own (the
    first's is the one made with ``nscans`` 1); the truth returned is the first's."""
    rng = np.random.default_rng(seed)
    root = str(root)
    os.makedirs(os.path.join(root, 'vortex'), exist_ok=True)
    chan = int(round(LINE_KEV / il.CALIB[1]))
    ch = np.arange(CHANNELS)
    assert il.CALIB[0] == 0.0 and il.CALIB[2] == 0.0 and chan + 10 * SIGMA_CH < CHANNELS   # the line on the array
    text = il.file_header(name, il.T0_EPOCH)
    first = None
    for k in range(1, int(nscans) + 1):
        epochs = [il.T0_EPOCH + 10.0 + ctime * (j + (k - 1) * (npts + 5)) for j in range(npts)]
        t_mid = np.array(epochs) - epochs[0] + ctime / 2
        area = AREA0 * np.exp(-decay * t_mid)
        spectra = [rng.poisson(BACKGROUND + a * np.exp(-0.5 * ((ch - chan) / SIGMA_CH) ** 2)
                               / (SIGMA_CH * np.sqrt(2 * np.pi))).astype(float) for a in area]
        mon = np.full(npts, 100000)
        mca = '%s_%d_mca' % (name, k)
        il.mca_file(os.path.join(root, 'vortex', mca), name, k, epochs, spectra, ctime, mon)
        columns = ['ih', 'H', 'K', 'L', 'Epoch', 'Seconds', 'Monc', 'Vortex']
        rows = [[0.0, 0, 0, 0.016, epochs[j] - il.T0_EPOCH, ctime, mon[j], spectra[j].sum()] for j in range(npts)]
        text += il.scan_text(k, 'ascan ih 0 0 %d %g' % (npts - 1, ctime), epochs[0], ctime,
                             {m: 0.0 for m in il.MOTORS}, columns, rows, mca=mca)
        first = first or dict(t_mid=t_mid, area=area, line_kev=LINE_KEV)
    spec = os.path.join(root, name)
    with open(spec, 'w', newline='\n') as f:
        f.write(text)
    return spec, first
