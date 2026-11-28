"""An interleaved GID/MCA run with known kinetics (F115, #206).

The owner's experiment (2026-11-28) alternates a GID scan of a few Pilatus
frames at one detector angle and an MCA scan of a few fluorescence spectra,
until the dynamics are complete. This writes such a run as the beamline
does, so that the Dynamics tab (``lss_core.dynamics``) can be tested against
a known truth before the real run arrives (its shape is asked in #207):

- **SPEC, old time format:** every scan's ``#D`` is its start, and the GID
  scans' ``Epoch`` column counts seconds since the file's ``#E``. The file is
  read as UTC: ``#E`` is the file date as Unix seconds.
- **GID scans:** ``ascan`` at ``Det_Th`` = ``synth.GID_BURN_DTH``, ``frames``
  frames of ``COUNT`` s, with ``OVERHEAD`` s between them. Each frame is
  ``synth.gid_burn_image`` with a rod whose amplitude, column and σ change
  with time t (s since the first exposure began):

      amplitude = A0 (0.5 + 0.5 g),  column = C0 + SHIFT g,  σ = S0 − NARROW g,  g = 1 − exp(−t/TAU)

  So the area ∝ amplitude·σ, the height ∝ amplitude, and the centre and
  FWHM follow column and σ through the reader's own Qxy axis.
- **MCA scans:** ``getandsave_mca`` with only ``#S #D #V`` in the SPEC file,
  as the real headers have (``docs/studies/detector_inventory/skeletons.md``),
  and a per-point file ``vortex/<name>_<scan>_mca``. Each block has ``#D``,
  the moment the spectrum was saved after counting (the reader's
  assumption), ``#@CTIME`` (real ``REAL`` s), ``#Monc``, ``#Q``, ``#@CALIB``
  and ``#Energy``. Its line at channel ``synth.XF_PEAK_CHANNEL`` (6.40 keV)
  holds ``L0 exp(−t/TAU_LINE)`` counts.
- Poisson counts when ``seed`` is given; otherwise the expected counts, rounded.

``make_run`` returns (spec path, truth). ``truth`` holds, per exposure, the
mid-exposure Unix time and the true amplitude, column, σ or line counts.
"""
import calendar
import os
import time

import numpy as np

import synth

DATE_FORMAT = '%a %b %d %H:%M:%S %Y'
FILE_DATE = 'Sat Nov 14 12:00:00 2026'
T_FILE = calendar.timegm(time.strptime(FILE_DATE, DATE_FORMAT))   # #E: the file read as UTC
FIRST = 60.0           # s after #E when the first GID scan starts
PERIOD = 150.0         # s from one GID scan's start to the next
COUNT, OVERHEAD = 10.0, 2.0     # a GID frame's count, and the dead time after it (s)
REAL, MCA_GAP = 20.0, 2.0       # an MCA spectrum's real time, and the dead time after it (s)
TAU = 300.0            # s: the GID peak's kinetics
TAU_LINE = 600.0       # s: the fluorescence line's decay
A0 = 400.0             # rod amplitude at the end, counts per pixel (synth.GID_ROD)
C0, SHIFT = 120.0, 3.0           # columns: the peak moves by SHIFT
S0, NARROW = 3.0, 1.0            # columns: σ narrows from S0 to S0 − NARROW
L0 = 2.0e4             # counts in the fluorescence line at t = 0
MCA_MONITOR = 2.0e5


def _g(t):
    return 1.0 - np.exp(-np.asarray(t, float) / TAU)


def gid_truth(t):
    """(amplitude, column, σ) of the rod at t s after the first exposure began."""
    g = _g(t)
    return A0 * (0.5 + 0.5 * g), C0 + SHIFT * g, S0 - NARROW * g


def line_truth(t):
    """Counts in the fluorescence line at t s."""
    return L0 * np.exp(-np.asarray(t, float) / TAU_LINE)


def _date(t):
    return time.strftime(DATE_FORMAT, time.gmtime(int(round(t))))


def _spectrum(counts, rng):
    ch = np.arange(1, synth.XF_CHANNELS + 1)
    line = np.exp(-(ch - synth.XF_PEAK_CHANNEL) ** 2 / 2.0 / synth.XF_PEAK_SIGMA ** 2)
    line *= counts / line.sum()
    elastic = 3.0e3 * np.exp(-(ch - synth.XF_ELASTIC_CHANNEL) ** 2 / 2.0 / 4.0 ** 2)
    y = 5.0 + line + elastic
    return rng.poisson(y) if rng is not None else np.round(y)


def make_run(root, name='dyn', steps=6, frames=3, spectra=2, seed=None, mca_dates=True, date_at='end'):
    """Write the run (module docstring) into ``root``: ``steps`` pairs of a GID
    scan (``frames`` frames) and an MCA scan (``spectra`` spectra), numbered
    1, 2, 3, ... in time order. ``mca_dates`` False leaves ``#D`` out of the MCA
    blocks (the reader then spaces the spectra by their real times from the
    scan's ``#D``); ``date_at`` 'start' writes each block's ``#D`` when its
    counting began instead of when it was saved (the other reading of the
    real files' field, for hand-off 11's timing question). Returns (spec path, truth): truth['gid'] and truth['mca'],
    lists of dicts per exposure in time order, and truth['t_first'] (Unix s)."""
    root = str(root)
    os.makedirs(os.path.join(root, 'pilatus'), exist_ok=True)
    os.makedirs(os.path.join(root, 'vortex'), exist_ok=True)
    rng = np.random.default_rng(seed) if seed is not None else None
    t_first = T_FILE + FIRST
    scans, truth = [], {'gid': [], 'mca': [], 't_first': t_first}
    num = 0
    for k in range(steps):
        # ---- a GID scan
        num += 1
        start = t_first + k * PERIOD
        st = start + np.arange(frames) * (COUNT + OVERHEAD)
        z = np.zeros(frames)
        rows = np.column_stack([z, z, z + 0.02, st - T_FILE, z + synth.GID_BURN_DTH, z + COUNT,
                                z + synth.MONITOR, z + 1000.0])
        cols = ['H', 'K', 'L', 'Epoch', 'Det_Th', 'Seconds', 'Monc', 'Pilatus']
        text = synth.spec_scan(num, name, cols, rows, command='ascan  ih 0 0  %d %g' % (frames - 1, COUNT),
                               fmt='%.6f')
        scans.append(text.replace('#D ' + FILE_DATE, '#D ' + _date(start), 1))
        for j in range(frames):
            mid = st[j] + COUNT / 2 - t_first
            amp, col, sig = gid_truth(mid)
            img = synth.gid_burn_image(amplitude=amp, column=col, sigma=sig)
            synth.write_pilatus_tif(os.path.join(root, 'pilatus', '%s_SCAN-%d_%04d.tif' % (name, num, j)),
                                    rng.poisson(img) if rng is not None else img)
            truth['gid'].append(dict(scan=num, point=j, t_mid=st[j] + COUNT / 2, amplitude=float(amp),
                                     column=float(col), sigma=float(sig)))
        # ---- an MCA scan, after the GID scan's last frame
        num += 1
        m0 = st[-1] + COUNT + 10.0
        scans.append('#S %d  getandsave_mca %g\n#D %s\n#V %s_%d_mca\n\n' % (num, REAL, _date(m0), name, num))
        path = os.path.join(root, 'vortex', '%s_%d_mca' % (name, num))
        with open(path, 'w') as f:
            f.write('#F %s\n\n' % os.path.basename(path))
            for j in range(spectra):
                s0 = m0 + j * (REAL + MCA_GAP)
                mid = s0 + REAL / 2 - t_first
                counts = float(line_truth(mid))
                y = [int(v) for v in _spectrum(counts, rng)]
                f.write('#S %d mca_save_point Point:%d Scan:%d Datafile:%s\n' % (j + 1, j, num, name))
                if mca_dates:
                    f.write('#D %s\n' % _date(s0 + (REAL if date_at == 'end' else 0.0)))
                f.write('#@CTIME %g %g %g\n' % (REAL, REAL, REAL * 0.9))
                f.write('#Monc %g\n#Q 0 0 0.02\n' % MCA_MONITOR)
                f.write('#@CALIB %g %g %g\n#Energy 10.0\n' % synth.XF_CALIB)
                chunks = [y[c:c + 16] for c in range(0, len(y), 16)]
                for c, ch in enumerate(chunks):
                    f.write(('@A ' if c == 0 else '') + ' '.join(map(str, ch))
                            + ('\\\n' if c < len(chunks) - 1 else '\n'))
                f.write('\n')
                truth['mca'].append(dict(scan=num, point=j, t_mid=s0 + REAL / 2, line=counts))
    spec = os.path.join(root, name)
    with open(spec, 'w') as f:
        f.write('#F %s\n#E %d\n#D %s\n\n' % (name, T_FILE, FILE_DATE))
        for s in scans:
            f.write(s)
    return spec, truth
