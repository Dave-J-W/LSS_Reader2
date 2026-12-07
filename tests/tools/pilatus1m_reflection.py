"""Where the specular spot lands on Pilatus 1M frames, frame by frame, and how the reader's search follows it (#238,
hand-off 12, `docs/handoff_out/12-pilatus-1m-reflection.md`).

On the 1M the spot moves along the beam's row, but by how much and which way depends on the run: with the detector
still, D tan 2α / p from the beam (``lss_core.reflectivity.spot_shift``) toward smaller reader columns in a 2026
run; the other way and by 450 px per Å⁻¹ before 2019; and in specular scans above Qz 0.2 not at all, the 1M's stage
following the reflection, except on the first frame or two (#335, #338). So the reader finds the spot frame by
frame (``SpotTrack``, used by ``Experiment.reflectivity`` and the window's Ref Patch): it fits the scan's geometry
(the coupling of the 1M's stage to the reflection, the roll, the tilt, the beam pixel's error) to the spots found so
far and searches about its prediction (#464). This runner reduces every 1M scan it is given exactly as
``Experiment.reflectivity`` does (same slit, background, direction, errors and search), frames below Qz
``QZ_MAX`` only (above it the scans are not specular), and measures:

- each frame: the spot's offset from the beam pixel along the row and across it, the still detector's
  prediction there, how far the spot was from where the track expected it, whether it was found, its strength
  (net / error), and whether it sat at the edge of the search (the box may then be on something else);
- per scan: the coupling the track fitted last (0: a still 1M; 1: followed; above 1: the other way), the kind
  (followed: the coupling within ``COUPLED`` of 1; else moving), the offsets per Å⁻¹ along and across, the motion
  over the still detector's (1: still; negative: the other way; near 0: followed), the first frame's lag in a
  followed scan (from the first spot on the track's last model, so a lag of two or three frames is measured too), and
  the track's largest miss.

    python tests/tools/pilatus1m_reflection.py --spec SPEC [SPEC ...] --out DIR [--scans N ...]

Writes into DIR: ``public_frames.csv`` and ``public_scans.csv`` (anonymous labels R1M-01..., energy, Qz and pixel
offsets from the beam only, which are geometry: no file names, scan numbers, dates or images) and
``key_private.csv`` (label -> SPEC file and scan: keep it private). DIR must be outside the repository or under
``sample_data/private/``; copy the two public tables to ``docs/studies/pilatus1m/`` after reading them. Tested on
synthetic 1M frames of the three kinds (``tests/test_pilatus1m_reflection.py``)."""
import argparse
import csv
import math
import os
import sys

import numpy as np

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
sys.path.insert(0, ROOT)

CLEAR_SNR = 5.0        # a frame's spot is clear when its net signal is 5 errors or more
QZ_MAX = 1.25          # frames at or above this Qz are left out: no specular spot there on real scans (#464 item 5)
COUPLED = 0.05         # a scan is followed when its fitted coupling is this near 1 (#464): a run before 2019, 1.14
EDGE_PX = 2            # a spot this near the search rectangle's border is "at the edge"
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
    qz = [f.qz for f in frames if f.qz < QZ_MAX]
    return len(qz) >= 3 and max(qz) - min(qz) > 0.005


def measure_scan(exp, scan, slit=(21, 11), bg_offset=0.5, direction='H', errors=None):
    """Every frame of ``scan``, reduced as ``Experiment.reflectivity`` reduces it: a dict per frame with qz, still
    (the still detector's offset, px), along and across (the spot's offset from the beam pixel), dx and dy (from
    where the track expected it), found, snr and edge, and the coupling the track fitted last and whether the frame's
    spot is on that last model ('on_model'). Frames at Qz ``QZ_MAX`` and above are left out."""
    from TwoDDetector import TwoDDetector
    from lss_core import reflectivity as refl
    from lss_core.errors import as_model
    det = TwoDDetector('Pilatus')
    det.errors = as_model(errors)
    sp = exp.scans[scan].parameters
    track, rows, first = None, [], True
    for f in exp.frames([scan]):
        if not f.qz < QZ_MAX:
            continue
        det.openFile(f.path)
        if track is None:
            track = refl.SpotTrack(sp['Wavelength'], f.distance)
        beam = refl.beam_pixel(det.imageData, f.beam_xy)
        row, info = refl.frame_row(det, det.imageData, det.errorData, f.monitor, f.beam_xy, f.qz, slit, bg_offset,
                                   direction, f.distance, low_qz_slit=first, axis='columns', track=track)
        first = False
        (cx, cy), (c0, c1, r0, r1) = info['centre'], info['search']
        edge = min(cx - c0, c1 - cx, cy - r0, r1 - cy) < EDGE_PX
        rows.append(dict(qz=float(f.qz), still=float(refl.spot_shift(f.qz, sp['Wavelength'], f.distance)),
                         along=float(cx - beam[0]), across=float(cy - beam[1]),
                         dx=float(info['offset'][0]), dy=float(info['offset'][1]), found=bool(info['found']),
                         snr=float(row[1] / row[2]) if row[2] > 0 else float('nan'), edge=bool(edge),
                         n_spots=len(track.history)))
    coupling = float(track.params[3]) if track is not None and track.params is not None else float('nan')
    for r in rows:
        r['coupling'] = coupling
        r['on_model'] = r.pop('n_spots') > track.start
    return rows


def summarise(rows):
    """Per scan: frames, found, clear (found, 5 errors, not at the edge), at the edge; the kind; the offsets per
    Å⁻¹ along and across (least squares through the beam, clear frames after the first); the motion over the
    still detector's; the first frame's lag when followed; the track's largest miss after the first two frames."""
    clear = [r for r in rows if r['found'] and np.isfinite(r['snr']) and r['snr'] >= CLEAR_SNR and not r['edge']]
    later = [r for r in clear if r is not rows[0]]
    coupling = rows[0]['coupling'] if rows else float('nan')
    followed = bool(later) and abs(coupling - 1.0) <= COUPLED

    def per(sel, key, by='qz'):
        x = np.array([r[by] for r in sel], float)
        y = np.array([r[key] for r in sel], float)
        return float(np.sum(x * y) / np.sum(x * x)) if len(sel) and np.any(x) else float('nan')
    held = [r for r in clear if r['on_model']]
    lag = rows[0]['along'] - held[0]['along'] if followed and rows[0] in clear and held and held[0] is not rows[0] \
        else float('nan')
    miss = [math.hypot(r['dx'], r['dy']) for r in clear if r is not rows[0] and r is not rows[1]] if len(rows) > 2 \
        else []
    return dict(frames=len(rows), found=sum(r['found'] for r in rows), clear=len(clear),
                at_edge=sum(r['edge'] for r in rows), kind='followed' if followed else ('moving' if later else 'unclear'),
                along_per_qz=per(later, 'along'), across_per_qz=per(later, 'across'),
                over_still=per(later, 'along', by='still'), first_lag=lag,
                max_miss=float(max(miss)) if miss else float('nan'), coupling=coupling)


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
            if not rows:
                continue
            n += 1
            label = 'R1M-%02d' % n
            energy = HC_KEV_A / float(exp.scans[scan].parameters['Wavelength'])
            key.append((label, os.path.basename(spec), scan))
            for r in rows:
                frames_out.append((label, '%.2f' % energy, '%.5f' % r['qz'], '%.1f' % r['still'], '%.0f' % r['along'],
                                   '%.0f' % r['across'], '%.0f' % r['dx'], '%.0f' % r['dy'], int(r['found']),
                                   '%.1f' % r['snr'], int(r['edge'])))
            s = summarise(rows)
            scans_out.append((label, '%.2f' % energy, s['frames'], s['found'], s['clear'], s['at_edge'], s['kind'],
                              '%.0f' % s['along_per_qz'], '%.0f' % s['across_per_qz'], '%.3f' % s['over_still'],
                              '%.0f' % s['first_lag'], '%.1f' % s['max_miss'], '%.3f' % s['coupling']))
            print('%s: %d frames, %d found, %d clear, %d at the edge; %s, %s px per 1/A along, %s across, %s of a '
                  'still detector' % (label, s['frames'], s['found'], s['clear'], s['at_edge'], s['kind'],
                                      '%.0f' % s['along_per_qz'], '%.0f' % s['across_per_qz'], '%.3f' % s['over_still']))

    def write(name, header, rows):
        with open(os.path.join(out, name), 'w', newline='', encoding='utf-8') as f:
            w = csv.writer(f, lineterminator='\n')
            w.writerow(header)
            w.writerows(rows)
    write('public_frames.csv', ['label', 'energy_kev', 'qz', 'still_px', 'along_px', 'across_px', 'dx_px', 'dy_px',
                                'found', 'snr', 'at_edge'], frames_out)
    write('public_scans.csv', ['label', 'energy_kev', 'frames', 'found', 'clear', 'at_edge', 'kind',
                               'along_px_per_inv_a', 'across_px_per_inv_a', 'over_still', 'first_lag_px',
                               'max_miss_px', 'coupling'], scans_out)
    write('key_private.csv', ['label', 'spec_file', 'scan'], key)
    print('%d scan%s; tables in %s (key_private.csv stays private)' % (n, '' if n == 1 else 's', out))
    return scans_out


if __name__ == '__main__':
    main()
