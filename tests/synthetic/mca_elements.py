"""A synthetic seven-element MCA file (#570), in the text format ``mca_routines.mcaread.APS_15IDC`` parses.

One ``#S`` block per scan point and detector element, as the seven-element detector's per-point files have them:
``#Monc x y``, ``#Q``, ``#@CHANNEL k`` (the element, 1-based, 1 = centre), ``#@CTIME t t t`` (the preset count time,
not a live time), ``#@CALIB a b c``, ``#@DCT a b f flag`` (good events, all events, the dead-time factor, the
flag), ``#Energy`` and the counts after ``@A``. As in real files, the counts are already multiplied by the
dead-time factor when the flag is ``Enable``, so they are not integers, and ``b`` (all events) is 0 unless
``all_events`` is given.

``missing``, ``dead`` and ``dct_blocks`` name blocks by (point, element number): point 0-based, element 1-based
(``dead`` takes element numbers only). Counts are Poisson draws (seeded) of one line at 5 keV on a flat background,
scaled by each element's share. Writes only to the path it is given.
"""
import numpy as np


def write_mca_elements(path, npts=3, nchan=7, nbins=1000, share=None, calib_offsets=None, calib_lins=None, dt_factors=None,
                       dead=(), missing=(), dct=True, dct_blocks=None, flag='Enable', all_events=0.0,
                       scans=(1,), channel_lines=True, energy=10.0, seed=0, name='syn', scale=1.0):
    """Write the file; return a dict of what was written: ``npts`` (points per scan), ``nbins``, ``monc``,
    ``monp``, ``q`` (per point, scans one after the other), ``good`` (points x elements: ``#@DCT`` a as written,
    NaN where no such line was written), ``counts`` (points x elements x bins as written, 0 where missing).
    ``scale``: every element's counts times this (30 makes a busy scan, about 0.2 to 0.3 Mcps per element, #656)."""
    rng = np.random.default_rng(seed)
    share = np.ones(nchan) if share is None else np.asarray(share, float)
    off = np.zeros(nchan) if calib_offsets is None else np.asarray(calib_offsets, float)
    lin = np.full(nchan, 0.01) if calib_lins is None else np.asarray(calib_lins, float)   # keV per channel
    fac = np.ones(nchan) if dt_factors is None else np.asarray(dt_factors, float)
    missing, dead = set(missing), set(dead)
    out = ['#F ./vortex/%s_%d_mca' % (name, scans[0]), '#E 0', '#D (date removed)', '']
    nP = len(scans) * npts
    truth = dict(npts=npts, nbins=nbins, monc=np.zeros(nP), monp=np.zeros(nP), q=np.zeros(nP),
                 good=np.full((nP, nchan), np.nan), counts=np.zeros((nP, nchan, nbins)))
    x = np.arange(nbins)
    k = 1
    for si, scan in enumerate(scans):
        for p in range(npts):
            gp = si * npts + p
            monc, monp, q = 100000.0 * (1 + 0.01 * gp), 5000.0 + 10 * gp, 0.01 + 0.005 * gp
            truth['monc'][gp], truth['monp'][gp], truth['q'][gp] = monc, monp, q
            for c in range(1, nchan + 1):
                if (p, c) in missing:
                    continue
                f = fac[c - 1]
                if c in dead:
                    y = np.zeros(nbins)
                else:
                    mu = scale * share[c - 1] * (2.0 + 400.0 * (1 + 0.5 * p) * np.exp(-0.5 * ((x - 500) / 4.0) ** 2))
                    y = rng.poisson(mu) * (f if flag == 'Enable' else 1.0)
                truth['counts'][gp, c - 1] = y
                out += ['#S %d mca_save_point Point:%d Scan:%d Datafile:%s' % (k, p, scan, name),
                        '#Monc %.0f %.0f' % (monc, monp), '#Q 0 0 %g' % q]
                if channel_lines:
                    out.append('#@CHANNEL %d' % c)
                out += ['#@CTIME 1 1 1', '#@CALIB %g %g 0' % (off[c - 1], lin[c - 1])]
                if dct and (dct_blocks is None or (p, c) in set(dct_blocks)):
                    a = round(1000.0 * share[c - 1] * (1 + 0.1 * p), 1)
                    truth['good'][gp, c - 1] = a
                    out.append('#@DCT %g %g %.3f %s' % (a, all_events, f, flag))
                out.append('#Energy %g' % energy)
                vals = ['%d' % v if v == int(v) else '%.4f' % v for v in y]
                chunks = [vals[i:i + 32] for i in range(0, len(vals), 32)]
                for i, ch in enumerate(chunks):
                    out.append(('@A ' if i == 0 else '') + ' '.join(ch) + ('\\' if i < len(chunks) - 1 else ''))
                out.append('')
                k += 1
    with open(path, 'w') as fh:
        fh.write('\n'.join(out) + '\n')
    # what the parser will read, not what was drawn: the counts are written to 4 decimals
    return truth
