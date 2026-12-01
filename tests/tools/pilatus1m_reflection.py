"""Where the specular spot lands on Pilatus 1M frames, frame by frame, against where the reader looks for it (#238,
hand-off 12, `docs/handoff_out/12-pilatus-1m-reflection.md`).

On the 1M the detector does not follow the reflection: the spot sits on the beam's row, D tan 2α / p columns
from the direct beam (``lss_core.reflectivity.spot_shift``). The reflectivity box is put at the brightest pixel
within ``SEARCH_1M`` pixels of that prediction (``frame_row(axis='columns')``). On real frames (#236) the
prediction held to 1 px up to 55 px out and fell 3–13 px short further out. This runner measures, on every 1M
scan it is given:

- each frame's offset of the found spot from the prediction (dx along the row, dy across it), the spot's strength
  (net / error) and whether the search stopped at its edge (the box then sits on something else);
- per scan: how far the box follows the spot (the last Qz with a clear spot), and the ratio of the measured to the
  predicted displacement (an effective distance over the header's), near (≤ 55 px) and far out.

It reduces each frame exactly as ``Experiment.reflectivity`` does (same slit, background offset, direction, errors,
search window), so the numbers are the reader's own.

    python tests/tools/pilatus1m_reflection.py --spec SPEC [SPEC ...] --out DIR [--scans N ...]

Writes into DIR: ``public_frames.csv`` and ``public_scans.csv`` (anonymous labels R1M-01..., energy, Qz and pixel
offsets only: no file names, scan numbers, dates or images) and ``key_private.csv`` (label -> SPEC file and scan:
keep it private). DIR must be outside the repository or under ``sample_data/private/``; copy the two public
tables to ``docs/studies/pilatus1m/`` after reading them. Tested on synthetic 1M frames
(``tests/test_pilatus1m_reflection.py``)."""
import argparse
import csv
import math
import os
import sys

import numpy as np

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
sys.path.insert(0, ROOT)

CLEAR_SNR = 5.0        # a frame's spot is clear when its net signal is 5 errors or more
NEAR_PX = 55.0         # up to here the prediction held to 1 px on real frames (#236)
HC_KEV_A = 12.398419843   # h c in keV Å


def guard_out(out):
    """The folder the runner may write into: outside the repository, or under its sample_data/private/."""
    real = os.path.realpath(out)
    root = os.path.realpath(ROOT)
    private = os.path.join(root, 'sample_data', 'private')
    if (real == root or real.startswith(root + os.sep)) and not (real == private or real.startswith(private + os.sep)):
        raise SystemExit('--out %s is inside the repository: use a folder outside it, or under sample_data/private/'
                         % out)
    os.makedirs(real, exist_ok=True)
    return real


def is_1m_reflectivity(exp, scan):
    """A 1M scan whose frames step through Qz (a reflectivity scan), with three frames or more."""
    sc = exp.scans.get(scan)
    if sc is None or sc.parameters.get('DetectorModel') != 'Pilatus 1M':
        return False
    try:
        frames = exp.frames([scan])
    except Exception:
        return False
    qz = [f.qz for f in frames]
    return len(qz) >= 3 and max(qz) - min(qz) > 0.005


def measure_scan(exp, scan, slit=(21, 11), bg_offset=0.5, direction='H', errors=None):
    """Every frame of ``scan``: (qz, predicted px, dx, dy, net / error, at the search's edge), reduced as
    ``Experiment.reflectivity`` reduces it."""
    from TwoDDetector import TwoDDetector
    from lss_core import reflectivity as refl
    from lss_core.errors import as_model
    det = TwoDDetector('Pilatus')
    det.errors = as_model(errors)
    sp = exp.scans[scan].parameters
    rows, first = [], True
    for f in exp.frames([scan]):
        det.openFile(f.path)
        pred = refl.spot_shift(f.qz, sp['Wavelength'], f.distance)
        row, info = refl.frame_row(det, det.imageData, det.errorData, f.monitor, f.beam_xy, f.qz, slit, bg_offset,
                                   direction, f.distance, low_qz_slit=first, axis='columns', shift=pred,
                                   search=refl.SEARCH_1M)
        first = False
        dx, dy = (float(v) for v in info['offset'])
        snr = float(row[1] / row[2]) if row[2] > 0 else float('nan')
        edge = max(abs(dx), abs(dy)) >= refl.SEARCH_1M
        rows.append((float(f.qz), float(pred), dx, dy, snr, bool(edge)))
    return rows


def summarise(rows):
    """Per scan: frames, clear frames, frames at the search's edge, median and largest |dx| of the clear ones, the
    last Qz with a clear spot, and the measured over the predicted displacement (all, near, far)."""
    clear = [r for r in rows if np.isfinite(r[4]) and r[4] >= CLEAR_SNR and not r[5]]

    def ratio(sel):
        pred = np.array([r[1] for r in sel])
        meas = pred + np.array([r[2] for r in sel])
        return float(np.sum(meas * pred) / np.sum(pred * pred)) if len(sel) and np.any(pred) else float('nan')
    near = [r for r in clear if abs(r[1]) <= NEAR_PX]
    far = [r for r in clear if abs(r[1]) > NEAR_PX]
    adx = [abs(r[2]) for r in clear]
    return dict(frames=len(rows), clear=len(clear), at_edge=sum(r[5] for r in rows),
                median_abs_dx=float(np.median(adx)) if adx else float('nan'),
                max_abs_dx=float(max(adx)) if adx else float('nan'),
                qz_last_clear=max((r[0] for r in clear), default=float('nan')),
                ratio_all=ratio(clear), ratio_near=ratio(near), ratio_far=ratio(far), far=len(far))


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__.split('\n\n')[0])
    ap.add_argument('--spec', nargs='+', required=True, help='SPEC files (private: their names stay in the key)')
    ap.add_argument('--out', required=True, help='a folder outside the repository, or under sample_data/private/')
    ap.add_argument('--scans', nargs='*', type=int, help='only these scans (default: every 1M reflectivity scan)')
    a = ap.parse_args(argv)
    out = guard_out(a.out)
    from lss_core.experiment import Experiment
    frames_out, scans_out, key = [], [], []
    n = 0
    for spec in a.spec:
        exp = Experiment(spec)
        todo = a.scans if a.scans else sorted(exp.scans)
        for scan in todo:
            if not is_1m_reflectivity(exp, scan):
                continue
            try:
                rows = measure_scan(exp, scan)
            except Exception as e:          # a scan that cannot be reduced is listed, not fatal
                print('skipped a scan: %s' % type(e).__name__)
                continue
            n += 1
            label = 'R1M-%02d' % n
            energy = HC_KEV_A / float(exp.scans[scan].parameters['Wavelength'])
            key.append((label, os.path.basename(spec), scan))
            for r in rows:
                frames_out.append((label, '%.2f' % energy, '%.5f' % r[0], '%.2f' % r[1], '%.1f' % r[2], '%.1f' % r[3],
                                   '%.1f' % r[4], int(r[5])))
            s = summarise(rows)
            scans_out.append((label, '%.2f' % energy, s['frames'], s['clear'], s['at_edge'],
                              '%.2f' % s['median_abs_dx'], '%.1f' % s['max_abs_dx'], '%.5f' % s['qz_last_clear'],
                              '%.4f' % s['ratio_all'], '%.4f' % s['ratio_near'], '%.4f' % s['ratio_far'], s['far']))
            print('%s: %d frames, %d clear, %d at the edge, measured/predicted %.3f (near %.3f, far %.3f, %d far)'
                  % (label, s['frames'], s['clear'], s['at_edge'], s['ratio_all'], s['ratio_near'], s['ratio_far'],
                     s['far']))

    def write(name, header, rows):
        with open(os.path.join(out, name), 'w', newline='', encoding='utf-8') as f:
            w = csv.writer(f, lineterminator='\n')
            w.writerow(header)
            w.writerows(rows)
    write('public_frames.csv', ['label', 'energy_kev', 'qz', 'predicted_px', 'dx_px', 'dy_px', 'snr', 'at_edge'],
          frames_out)
    write('public_scans.csv', ['label', 'energy_kev', 'frames', 'clear', 'at_edge', 'median_abs_dx_px',
                               'max_abs_dx_px', 'qz_last_clear', 'measured_over_predicted', 'near', 'far', 'far_frames'],
          scans_out)
    write('key_private.csv', ['label', 'spec_file', 'scan'], key)
    print('%d scan%s; tables in %s (key_private.csv stays private)' % (n, '' if n == 1 else 's', out))
    return scans_out


if __name__ == '__main__':
    main()
