"""lss_core.exafs (F36, #150): the EXAFS curve of an energy scan, and its column file for Athena/Larch.

Known truth: a synthetic energy scan (``escan``) across 6.06-6.68 keV with one absorber unit in, its per-point
MCA file in the real layout (``synthetic.interleaved.mca_file`` with per-block energies, live time 0.95 of
real), a line whose counts are mu(E) x monitor / (absorber factor at E) x live/real. The real energy scans on
the owner's PC have this shape (151-159 points, 2 s, absorber 1-8, the 7-element detector); read there
(2026-12-01, data session): the header layout and the scan command only.

- The default, the absorber factor at each point's energy, gives mu back to rounding on noiseless counts.
- One factor for the scan (``absorbers='scan'``, as ``Experiment.fluorescence``) tilts it by the foil's change
  across the scan: 5.23 / 3.49 = 1.50 for one unit (the calibrated foil 0, 54.7 µm Al) from 6.06 to 6.68
  keV. Real energy scans' scatter follows the per-point factor (``lss_core.exafs`` docstring).
- ``merge`` adds two scans as ΣIF / ΣI0; ``save`` writes a file whose last '#' line names the columns.
"""
import os

import numpy as np
import pytest

from lss_core import absorbers as absmod
from lss_core import exafs
from lss_core.experiment import Experiment
from synthetic import interleaved as il
from lss_core.prereduce import PreReduction

NAME = 'escan'
E = np.round(np.linspace(6.06, 6.68, 32), 4)          # keV
LINE_KEV = 5.0                                         # a line below the edge region: the window 4.8-5.2 keV
CHAN = int(round(LINE_KEV / il.CALIB[1]))              # channel of the line (0.005 keV per channel)
COLUMNS = ['en', 'H', 'K', 'L', 'Epoch', 'Seconds', 'Monc', 'Monb', 'Vortex']
ABSORBER = 1


def mu_true(e):
    """an edge-like step at 6.3 keV with a wiggle above: any smooth shape does."""
    return 1e-3 * (1.0 + 0.8 / (1.0 + np.exp(-(e - 6.3) / 0.005)) + 0.05 * np.sin((e - 6.3) * 80) * (e > 6.3))


def _write(root, scans=(1,), noise=False, seed=0):
    os.makedirs(os.path.join(root, 'vortex'), exist_ok=True)
    rng = np.random.default_rng(seed)
    motors = {m: 0.0 for m in il.MOTORS}
    motors['Absorber'] = ABSORBER
    text = il.file_header(NAME, il.T0_EPOCH)
    ctime = 2.0
    for n in scans:
        mon = (2e5 * (1 + 0.1 * np.sin(np.arange(len(E)) + n))).astype(int)     # the monitor wanders
        a = np.array([absmod.attenuation(absmod.for_energy(e)[0], ABSORBER) for e in E])
        expected = mu_true(E) * mon / a * 0.95                                 # live / real = 0.95
        counts = rng.poisson(expected) if noise else np.round(expected * 1000) / 1000
        spectra = []
        for c in counts:
            y = np.zeros(1200)
            y[CHAN] = c
            spectra.append(y)
        epochs = [il.T0_EPOCH + 100 * n + 3.0 * k for k in range(len(E))]
        mca = '%s_%d_mca' % (NAME, n)
        # integer counts only in the file (mca_file writes ints): noiseless counts scaled up instead
        il.mca_file(os.path.join(root, 'vortex', mca), NAME, n, epochs,
                    [np.rint(s * (1 if noise else 1000)) for s in spectra], ctime, mon * (1 if noise else 1000),
                    energies=E)
        rows = [[E[k], 0, 0, 0.016, epochs[k] - il.T0_EPOCH, ctime, mon[k], mon[k], counts[k]] for k in range(len(E))]
        t = il.scan_text(n, 'escan 6.21 6.06 6.68 2 0.000000', il.T0_EPOCH + 100 * n, ctime, motors, COLUMNS, rows,
                         mca=mca)
        text += t.replace('#A Absorber 0', '#A Absorber %d' % ABSORBER).replace(
            '#W Wavelength %g' % il.WAVELENGTH, '#W Wavelength %g' % (12.398419843320026 / 6.21))
    path = os.path.join(root, NAME)
    with open(path, 'w', newline='\n') as f:
        f.write(text)
    return path


@pytest.fixture(scope='module')
def clean(tmp_path_factory):
    return _write(str(tmp_path_factory.mktemp('exafs')), scans=(1, 2))


def test_noiseless_mu_comes_back(clean):
    exp = Experiment(clean)
    assert exp.scans[1].parameters['Absorber'] == ABSORBER
    r = exafs.exafs(exp, [1], window=(LINE_KEV - 0.2, LINE_KEV + 0.2), absorbers='point', errors='legacy',
                    monitor_gain=False)
    assert r.rows.shape == (len(E), 5)
    assert np.allclose(r.rows[:, 0], E * 1000)
    assert np.allclose(r.rows[:, 3], mu_true(E), rtol=1e-4)
    # the factor applied is one unit's at each point's energy
    assert r.absorber[0] == pytest.approx(5.2285, rel=1e-4) and r.absorber[-1] == pytest.approx(3.4880, rel=1e-4)


def test_one_factor_per_scan_tilts_the_curve(clean):
    exp = Experiment(clean)
    r = exafs.exafs(exp, [1], window=(4.8, 5.2), absorbers='scan', errors='legacy', monitor_gain=False)
    ratio = r.rows[:, 3] / mu_true(E)
    assert np.allclose(r.absorber, r.absorber[0])               # the #W energy's factor everywhere
    assert np.allclose(exafs.exafs(exp, [1], window=(4.8, 5.2), errors='legacy', monitor_gain=False).rows[:, 3],
                       mu_true(E), rtol=1e-4)                  # the default is 'point'
    assert ratio[-1] / ratio[0] == pytest.approx(5.2285 / 3.4880, rel=1e-3)


def test_merge_and_the_file(clean, tmp_path):
    exp = Experiment(clean)
    one = exafs.exafs(exp, [1], window=(4.8, 5.2), absorbers='point', errors='legacy', monitor_gain=False)
    both = exafs.exafs(exp, [1, 2], window=(4.8, 5.2), absorbers='point', errors='legacy', monitor_gain=False).merge()
    assert len(both.rows) == len(E)
    assert np.allclose(both.rows[:, 3], mu_true(E), rtol=1e-4)
    assert np.all(both.rows[:, 4] < one.rows[:, 4])            # two scans' counts: a smaller error
    path = both.save(str(tmp_path / 'e.dat'))
    lines = open(path, encoding='utf-8').read().splitlines()
    head = [s for s in lines if s.startswith('#')]
    assert head[-1].split()[1:] == list(exafs.COLUMNS)
    data = np.loadtxt(path)
    assert data.shape == (len(E), 5) and np.allclose(data[:, 3], both.rows[:, 3], rtol=1e-5)


def test_errors_cover_the_noise(tmp_path):
    """Poisson counts: the scatter of mu about the truth, in units of mu_err, is about 1."""
    path = _write(str(tmp_path), scans=(1,), noise=True, seed=4)
    r = exafs.exafs(Experiment(path), [1], window=(4.8, 5.2), absorbers='point', errors='legacy', monitor_gain=False)
    z = (r.rows[:, 3] - mu_true(E)) / r.rows[:, 4]
    assert 0.6 < np.std(z) < 1.5


def _edit_mca(path, scan, old, new, count=1):
    mca = os.path.join(os.path.dirname(path), 'vortex', '%s_%d_mca' % (NAME, scan))
    text = open(mca, encoding='utf-8').read()
    assert old in text
    with open(mca, 'w', newline='\n', encoding='utf-8') as f:
        f.write(text.replace(old, new, count))


def test_edge_cases_found_by_the_review(tmp_path):
    """Review of #363: a point with no monitor stopped the whole export (ZeroDivisionError); a point with no
    counts had mu_err 0; a block without #Energy raised TypeError; several unmerged scans saved as one file
    whose energy restarts. Now: the point is left out and said; the error is one count's; a ValueError names
    the point; save asks for merge()."""
    path = _write(str(tmp_path), scans=(1, 2))
    with open(os.path.join(os.path.dirname(path), 'vortex', '%s_1_mca' % NAME), encoding='utf-8') as f:
        first_monc = next(l for l in f if l.startswith('#Monc '))
    _edit_mca(path, 1, first_monc, '#Monc 0 0\n')                       # a beam dump at the first point
    exp = Experiment(path)
    r = exafs.exafs(exp, [1], window=(4.8, 5.2), errors='legacy', monitor_gain=False)
    assert len(r.rows) == len(E) - 1 and any('1 point with no Monc left out' in n for n in r.notes)
    assert np.all(np.isfinite(r.rows))
    # no counts in the window: mu is 0 and its error that of one count, not 0
    z = exafs.exafs(exp, [2], window=(1.0, 1.2), errors='legacy', monitor_gain=False)
    assert np.all(z.rows[:, 3] == 0)
    assert np.allclose(z.rows[:, 4], z.absorber / 0.95 / z.rows[:, 1], rtol=1e-3)    # tc x a / I0, tc = 1/0.95
    with pytest.raises(ValueError, match='merge'):
        exafs.exafs(exp, [1, 2], window=(4.8, 5.2), errors='legacy', monitor_gain=False).save(str(tmp_path / 'x'))
    exafs.exafs(exp, [2], window=(4.8, 5.2), errors='legacy', monitor_gain=False).save(str(tmp_path / 'one'))
    _edit_mca(path, 2, '#Energy ', '#Energx ')
    with pytest.raises(ValueError, match='scan 2, point .*no #Energy'):
        exafs.exafs(Experiment(path), [2], window=(4.8, 5.2), errors='legacy', monitor_gain=False)


def test_a_bad_absorber_mode_raises(tmp_path):
    path = _write(str(tmp_path), scans=(1,))
    exp = Experiment(path)
    with pytest.raises(ValueError, match="absorbers: 'point' or 'scan'"):
        exafs.exafs(exp, [1], window=(4.8, 5.2), absorbers='both')


def _without_gain(path, scan):
    """The scan's '#M Monc Gain' line taken out (the synthetic header writes 2 uA/V in every scan)."""
    with open(path, encoding='utf-8') as f:
        s = f.read()
    i = s.index('#S %d ' % scan)
    j = s.index('#M Monc Gain', i)
    with open(path, 'w', newline='\n', encoding='utf-8') as f:
        f.write(s[:j] + s[s.index('\n', j) + 1:])


def test_the_defaults_gain_and_budget_errors(tmp_path):
    """#397: the defaults, ``monitor_gain=True`` and the budget error model. At the header's 2 uA/V, I0 is
    Monc on the 5 uA/V reference scale (Monc / 2.5), so mu is 2.5 x the counts' mu. A scan without a #M line
    (and none before it to carry) gets no factor, and the notes say so. The budget's monitor term is never
    below Poisson's."""
    path = _write(str(tmp_path), scans=(1, 2))
    _without_gain(path, 1)
    exp = Experiment(path)
    assert exp.scans[1].parameters.get('MoncGain') is None and exp.scans[2].parameters['MoncGain'] == 2e-6
    plain = exafs.exafs(exp, [1, 2], window=(4.8, 5.2), errors='legacy', monitor_gain=False)
    dflt = exafs.exafs(exp, [1, 2], window=(4.8, 5.2))
    one = np.array(plain.scans) == 1
    assert np.allclose(dflt.rows[~one, 3], 2.5 * plain.rows[~one, 3], rtol=1e-12)
    assert np.allclose(dflt.rows[one, 3], plain.rows[one, 3], rtol=1e-12)
    assert dflt.notes == ['scan 1: Monc gain unknown, no gain factor']
    rel_d, rel_p = dflt.rows[:, 4] / dflt.rows[:, 3], plain.rows[:, 4] / plain.rows[:, 3]
    assert np.all(rel_d >= rel_p * (1 - 1e-12))


def test_a_fixed_factor_and_an_unknown_foil(tmp_path):
    """#397: ``absfac=`` puts one factor per unit on every point (2 here: mu × 2 / the foil's factor at E);
    a point at an energy whose foils are not known (20 keV; aluminium is assumed up to 15 keV) raises, naming the scan and asking for absfac=."""
    path = _write(str(tmp_path), scans=(1,))
    exp = Experiment(path)
    r = exafs.exafs(exp, [1], window=(4.8, 5.2), errors='legacy', monitor_gain=False, absfac=2.0)
    a = np.array([absmod.attenuation(absmod.for_energy(e)[0], ABSORBER) for e in E])
    assert np.all(r.absorber == 2.0) and 'absorbers=fixed' in r.command
    assert np.allclose(r.rows[:, 3], mu_true(E) * 2.0 / a, rtol=1e-4)
    _edit_mca(path, 1, '#Energy %g\n' % E[0], '#Energy 20\n')
    with pytest.raises(ValueError, match=r'scan 1 has absorber 1 in, and its factor at 20\.000 keV is not known.*absfac='):
        exafs.exafs(Experiment(path), [1], window=(4.8, 5.2), errors='legacy', monitor_gain=False)


def _seven_elements(root, calib_of_7='0 0.01 0'):
    """A 7-element file (one block per element and point, #@CHANNEL, the detector's own dead time), two points
    at one energy (a fixed-energy scan); element c has 100 c (p + 1) counts in each of 10 channels at 5 keV."""
    import synth
    os.makedirs(os.path.join(root, 'vortex'))
    out, k = ['#F ./vortex/m_1_mca', '#E 0', '#D (date removed)', ''], 1
    for p in range(2):
        for c in range(1, 8):
            y = np.zeros(1000, int)
            y[495:505] = 100 * c * (p + 1)
            out += ['#S %d mca_save_point Point:%d Scan:1 Datafile:m' % (k, p), '#Monc 100000 0', '#Q 0 0 0.01',
                    '#@CHANNEL %d' % c, '#@CTIME 1 1 1', '#@CALIB %s' % (calib_of_7 if c == 7 else '0 0.01 0'),
                    '#Energy 10']
            vals = [str(v) for v in y]
            chunks = [vals[i:i + 32] for i in range(0, len(vals), 32)]
            out += [('@A ' if i == 0 else '') + ' '.join(ch) + ('\\' if i < len(chunks) - 1 else '')
                    for i, ch in enumerate(chunks)] + ['']
            k += 1
    with open(os.path.join(root, 'vortex', 'm_1_mca'), 'w', newline='\n') as f:
        f.write('\n'.join(out) + '\n')
    rows = np.column_stack([np.zeros(2), np.zeros(2), np.full(2, 0.01), np.ones(2), np.full(2, 1e5), np.zeros(2)])
    head, body = synth.spec_scan(1, 'm', ['H', 'K', 'L', 'Seconds', 'Monc', 'Vortex'], rows,
                                 command='hklscan 0 0 0 0 0.01 0.01 1 1', image=False).split('\n', 1)
    return synth.write_spec(os.path.join(root, 'm'), [head + '\n#V vortex data:./vortex/m_1_mca\n' + body])


def test_seven_elements_and_a_fixed_energy_merge(tmp_path):
    """#397: the 7-element detector, all elements summed by default (EXAFS, D49) or those in ``channels``;
    elements whose calibrations differ are said in the notes and the file; ``merge`` of a fixed-energy scan
    makes one row of its points and says so."""
    exp = Experiment(_seven_elements(str(tmp_path / 'a')))
    every = exafs.exafs(exp, [1], window=(4.9, 5.1), errors='legacy', monitor_gain=False)
    centre = exafs.exafs(exp, [1], window=(4.9, 5.1), errors='legacy', monitor_gain=False, channels=[4])
    assert np.allclose(every.rows[:, 2], [28000, 56000]) and np.allclose(centre.rows[:, 2], [4000, 8000])
    assert "channels=all" in every.command and 'channels=[4]' in centre.command and every.notes == []
    m = every.merge()
    assert len(m.rows) == 1 and m.rows[0, 2] == 84000 and m.rows[0, 1] == 2e5
    assert m.notes == ['scan 1: 2 points within 0.1 eV of another of its own merged into one row '
                       '(a fixed-energy scan?)']
    assert any('fixed-energy' in s for s in open(m.save(str(tmp_path / 'm.dat')), encoding='utf-8')
               if s.startswith('#'))
    off = exafs.exafs(Experiment(_seven_elements(str(tmp_path / 'b'), '0 0.0102 0')), [1], window=(4.9, 5.1),
                      errors='legacy', monitor_gain=False)
    assert off.notes == ["scan 1: 2 points whose elements have different energy calibrations, summed on the first "
                         "one's axis"]
    assert any('different energy calibrations' in s for s in open(off.save(str(tmp_path / 'off.dat')),
                                                                     encoding='utf-8'))


# --- the line fitted instead of summed (exafs.fitted; the owner, 2026-12-08) -----------------------------------

FWHM_KEV = 0.15             # the synthetic line's width, about the 7-element detector's at 5 keV
BG = 2.0                    # flat background, counts per channel


def _write_line(root, last_empty=False, noise=False, seed=0):
    """An energy scan as ``_write``'s, the line a Gaussian of FWHM_KEV at LINE_KEV on a flat background of BG
    counts per channel: the line's area is mu(E) x monitor / a(E) x live/real, the background's the same at
    every point. ``last_empty``: one more point, the scan aborted, its spectrum with no count at all and a
    monitor of 10."""
    os.makedirs(os.path.join(root, 'vortex'), exist_ok=True)
    rng = np.random.default_rng(seed)
    motors = {m: 0.0 for m in il.MOTORS}
    motors['Absorber'] = ABSORBER
    text = il.file_header(NAME, il.T0_EPOCH)
    ctime, n = 2.0, 1
    mon = (2e5 * (1 + 0.1 * np.sin(np.arange(len(E)) + n))).astype(int)
    a = np.array([absmod.attenuation(absmod.for_energy(e)[0], ABSORBER) for e in E])
    area = mu_true(E) * mon / a * 0.95
    x = np.arange(1200) * il.CALIB[1]
    sig = FWHM_KEV / 2.3548
    shape = il.CALIB[1] * np.exp(-0.5 * ((x - LINE_KEV) / sig) ** 2) / (sig * np.sqrt(2 * np.pi))
    scale = 1 if noise else 1000                     # noiseless: counts and monitor x 1000, written as integers
    spectra = [(rng.poisson(A * shape + BG) if noise else np.rint((A * shape + BG) * scale)) for A in area]
    energies, monitors = list(E), list(mon * scale)
    if last_empty:
        spectra.append(np.zeros(1200))
        energies.append(E[-1] + 0.005)
        monitors.append(10)
    epochs = [il.T0_EPOCH + 100 * n + 3.0 * k for k in range(len(spectra))]
    mca = '%s_%d_mca' % (NAME, n)
    il.mca_file(os.path.join(root, 'vortex', mca), NAME, n, epochs, spectra, ctime, np.array(monitors),
                energies=np.array(energies))
    rows = [[energies[k], 0, 0, 0.016, epochs[k] - il.T0_EPOCH, ctime, monitors[k] / scale, monitors[k] / scale, 0]
            for k in range(len(spectra))]
    t = il.scan_text(n, 'escan 6.21 6.06 6.68 2 0.000000', il.T0_EPOCH + 100 * n, ctime, motors, COLUMNS, rows,
                     mca=mca)
    text += t.replace('#A Absorber 0', '#A Absorber %d' % ABSORBER).replace(
        '#W Wavelength %g' % il.WAVELENGTH, '#W Wavelength %g' % (12.398419843320026 / 6.21))
    path = os.path.join(root, NAME)
    with open(path, 'w', newline='\n') as f:
        f.write(text)
    return path


BOX = (LINE_KEV - 0.275, LINE_KEV + 0.275)


def test_the_fitted_line_gives_mu_without_the_background(tmp_path):
    """Noiseless: the fitted area gives mu(E) back (the line named, either background), on ``exafs``' scale;
    the window sum carries the background on top (BG x the box's channels per point), the fit does not."""
    exp = Experiment(_write_line(str(tmp_path)))
    s = exafs.exafs(exp, [1], window=BOX, errors='legacy', monitor_gain=False)
    for bg in ('quadratic', 'linear'):
        r = exafs.fitted(exp, [1], BOX, line_kev=LINE_KEV, background=bg, errors='legacy', monitor_gain=False)
        assert r.rows.shape == (len(E), 5) and np.allclose(r.rows[:, 0], E * 1000)
        assert np.allclose(r.rows[:, 3], mu_true(E), rtol=2e-3), bg
        assert np.allclose(r.rows[:, 2], r.rows[:, 3] * r.rows[:, 1])       # IF = mu x I0
        assert 'EXAFS Fit lines' in r.command and 'line=5 keV' in r.command and 'background=%s' % bg in r.command
        assert set(r.fits) == {1} and not r.fits[1].get('fallback')
    assert np.all(s.rows[:, 3] > r.rows[:, 3] * 1.2)            # the sum holds the background too
    assert np.allclose(r.absorber, s.absorber)                   # the same per-point factor


def test_an_empty_aborted_point_is_left_out_and_said(tmp_path):
    """A real aborted scan's last spectrum held no count in the box, and until #626 the whole scan's Fit lines
    raised (LinAlgError from fitcore's Poisson step); now fitcore gives that spectrum 0 with one count's error. The
    owner's 2000 counts/s rule leaves such a point out first (its monitor counted 10 in 2 s); with the rule off
    (``min_monitor_cps=0``), ``fitted`` gives it 0 with one count's error at its own monitor (the window sum's),
    fits the rest without it, and says so."""
    from lss_core.fitcore import peaks
    path = _write_line(str(tmp_path), last_empty=True)
    exp = Experiment(path)
    # #936: Fluorescence leaves the slow point out by default, as EXAFS does, and says so; kept (the option off), its
    # window's Fit lines shows 0 with one count's error (#626)
    out = exp.fluorescence([1], window=BOX, errors='legacy', monitor_gain=False)
    assert len(out.rows) == len(E)
    assert out.doubt_notes == ['1 point whose Monc counted below 2000 counts/s (a beam off or slow) left out']
    flu = exp.fluorescence([1], window=BOX, errors='legacy', pre=PreReduction(gain=False, slow_points_out=False))
    flu.fit_lines(peaks.FitOptions(background='quadratic', n_peaks=1, x_range=BOX, centres=[LINE_KEV]))
    assert flu.rows[-1][3] == 0 and flu.rows[-1][4] > 0         # what the window's Fit lines now shows (#626)
    dflt = exafs.fitted(exp, [1], BOX, line_kev=LINE_KEV, errors='legacy', monitor_gain=False)
    assert len(dflt.rows) == len(E) and np.allclose(dflt.rows[:, 3], mu_true(E), rtol=2e-3)
    assert dflt.notes == ['scan 1: 1 point with Monc below 2000 counts/s left out'], dflt.notes
    r = exafs.fitted(exp, [1], BOX, line_kev=LINE_KEV, errors='legacy', monitor_gain=False, min_monitor_cps=0)
    assert len(r.rows) == len(E) + 1 and np.allclose(r.rows[:-1, 3], mu_true(E), rtol=2e-3)
    assert any('point %d held no count in the window' % (len(E) + 1) in n for n in r.notes), r.notes
    # the empty point: 0, its error one count's (tc x a / I0, as the window sum's), never left without a number
    s = exafs.exafs(exp, [1], window=BOX, errors='legacy', monitor_gain=False, min_monitor_cps=0)
    assert r.rows[-1, 3] == 0 and r.rows[-1, 4] == pytest.approx(s.rows[-1, 4], rel=1e-9)
    assert r.rows[-1, 4] == pytest.approx(r.absorber[-1] / 0.95 / r.rows[-1, 1], rel=1e-9)


def test_a_slow_monitor_is_left_out(tmp_path):
    """The owner, 2026-12-08: "if monc is below 2000 cps then don't bother with that data". A point whose Monc
    counted below 2000 per second of its real time is left out of the window sum and of the fit, and the notes
    say how many; at or above it, and with ``min_monitor_cps=0``, it stays."""
    path = _write(str(tmp_path), scans=(1,))
    with open(os.path.join(os.path.dirname(path), 'vortex', '%s_1_mca' % NAME), encoding='utf-8') as f:
        first_monc = next(l for l in f if l.startswith('#Monc '))
    _edit_mca(path, 1, first_monc, '#Monc 3998 0\n')                    # 1999 counts/s over the block's 2 s
    exp = Experiment(path)
    r = exafs.exafs(exp, [1], window=(4.8, 5.2), errors='legacy', monitor_gain=False)
    assert len(r.rows) == len(E) - 1 and r.notes == ['scan 1: 1 point with Monc below 2000 counts/s left out']
    assert len(exafs.exafs(exp, [1], window=(4.8, 5.2), errors='legacy', monitor_gain=False,
                           min_monitor_cps=0).rows) == len(E)
    assert len(exafs.exafs(exp, [1], window=(4.8, 5.2), errors='legacy', monitor_gain=False,
                           min_monitor_cps=1999).rows) == len(E)
    assert exafs.MIN_MONITOR_CPS == 2000


def test_a_scan_of_empty_points_only_still_gets_numbers(tmp_path):
    """An aborted scan whose spectra hold no count while the beam was on (a real one): with the monitor rule off
    (``monc_level=0``), every point 0 with one count's error, no fit, and the notes say so (#531). At the default
    level the detector recorded nothing where the monitor counted, a fault of the detector's (#601's ``empty``): the
    points are left out and the notes say why (before #601 they were kept as 0)."""
    path = _write_line(str(tmp_path))
    mca = os.path.join(os.path.dirname(path), 'vortex', '%s_1_mca' % NAME)
    text = open(mca, encoding='utf-8').read()
    import re
    text = re.sub(r'@A [^#]*', lambda m: re.sub(r'\d+', '0', m.group(0)), text)      # every count 0
    with open(mca, 'w', newline='\n', encoding='utf-8') as f:
        f.write(text)
    r = exafs.fitted(Experiment(path), [1], BOX, line_kev=LINE_KEV, errors='legacy', monitor_gain=False,
                     monc_level=0)
    assert len(r.rows) == len(E) and np.all(r.rows[:, 3] == 0) and np.all(r.rows[:, 4] > 0)
    assert r.fits == {1: None} and any("they are 0 with one count's error" in n for n in r.notes)
    d = exafs.fitted(Experiment(path), [1], BOX, line_kev=LINE_KEV, errors='legacy', monitor_gain=False)
    assert len(d.rows) == 0 and d.recut(0).rows.shape == r.rows.shape
    assert any(n.startswith('scan 1: %d points left out' % len(E)) and '%d where the detector recorded nothing'
               % len(E) in n for n in d.notes), d.notes
    s = exafs.exafs(Experiment(path), [1], window=BOX, errors='legacy', monitor_gain=False)
    assert len(s.rows) == 0 and len(s.recut(0).rows) == len(E)
    # the batch tool's page says there is nothing to draw, instead of drawing the one-count bands
    import importlib.util
    spec = importlib.util.spec_from_file_location(
        'exafs_batch', os.path.join(os.path.dirname(__file__), 'tools', 'exafs_batch.py'))
    tool = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(tool)
    tool.main(['--spec', path, '--out', str(tmp_path / 'out'), '--line', str(LINE_KEV)])
    assert (tmp_path / 'out' / 'exafs_page_01.png').exists()


def test_the_fitted_errors_cover_the_noise(tmp_path):
    """Poisson counts: the fitted mu about the truth, in units of its error, has a spread of about 1."""
    exp = Experiment(_write_line(str(tmp_path), noise=True, seed=3))
    r = exafs.fitted(exp, [1], BOX, line_kev=LINE_KEV, errors='legacy', monitor_gain=False)
    z = (r.rows[:, 3] - mu_true(E)) / r.rows[:, 4]
    assert 0.6 < np.std(z) < 1.5 and abs(np.mean(z)) < 0.6


def test_edge_line():
    for fam, (edge, line) in exafs._MORE_L3.items():          # every added L3 edge is found, with its La1
        assert exafs.edge_line(edge + 0.01) == (fam, edge, line)
    assert exafs.edge_line(8.98)[0] == 'Cu K' and exafs.edge_line(8.98)[2] == 8.0478
    assert exafs.edge_line(12.0) is None


def test_the_batch_tool_fits_every_energy_scan(tmp_path):
    """tests/tools/exafs_batch.py on the synthetic scan with its aborted point: the summary says every fit ran,
    the point left out (its monitor below 2000 counts/s), and it writes the column files and the pages."""
    import csv
    import importlib.util
    spec = importlib.util.spec_from_file_location(
        'exafs_batch', os.path.join(os.path.dirname(__file__), 'tools', 'exafs_batch.py'))
    tool = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(tool)
    path = _write_line(str(tmp_path / 'data'), last_empty=True)
    out = tmp_path / 'out'
    tool.main(['--spec', path, '--out', str(out), '--line', str(LINE_KEV)])
    rows = list(csv.DictReader(open(out / 'summary.csv', encoding='utf-8')))
    assert [r['background'] for r in rows] == ['window sum', 'quadratic', 'linear']
    assert all(r['status'] == 'ok' for r in rows), rows
    assert all('1 point with Monc below 2000 counts/s left out' in rows[k]['notes'] for k in (0, 1, 2))
    # above the edge the line is 60-90 counts a point under BG x 111 channels of background: about 0.29
    assert 0.25 < float(rows[1]['fit_over_sum_above_edge']) < 0.33
    for f in ('%s_1_sum.dat' % NAME, '%s_1_fit_quadratic.dat' % NAME, '%s_1_fit_linear.dat' % NAME,
              'exafs_pages.pdf', 'exafs_page_01.png'):
        assert (out / f).exists(), f


# ---- #531: monitor and detector that disagree at a monc drop, the elastic the witness (the owner, 2026-12-09:
# "Leave them out", for "Monc drops only"; the private trail's s16 and s27) ----------------------------------
MONC_LOW = (10, 20)          # the monitor reads 12 % low, the beam on the sample does not drop: left out
FLUX_DIP = (15,)             # the beam drops 15 %, monitor and elastic together: a real drop, kept
EL_FWHM_KEV = 0.15


def _write_witness(root, noise=False, seed=0, drift=0):
    """An energy scan as ``_write_line``'s, with the elastic scatter (a Gaussian at each point's beam energy, about
    19 000 counts a point, as at a real scan's edge) beside the line, and the Si escape of both, drawn as the fit
    strips it (Reed's fraction at E + 1.740 keV): the elastic's escape walks into the box above 6.47 keV. The beam
    on the sample, F, wanders 2 %; the line and the elastic follow F / a(E) x live/real. The monitor reads F,
    except at MONC_LOW (0.88 F); at FLUX_DIP F itself is 0.85 of its wander. The elastic steps down 4 % across
    the edge (6.30 keV), about as much as on real scans (the private study, s27). ``drift``: the monitor reads
    0.95 down to 0.60 of F over the scan's last ``drift`` points, the beam on the sample steady (s33's slow drift
    at a scan's end, in small)."""
    from lss_core.fitcore import fluorescence as fluo
    os.makedirs(os.path.join(root, 'vortex'), exist_ok=True)
    rng = np.random.default_rng(seed)
    motors = {m: 0.0 for m in il.MOTORS}
    motors['Absorber'] = ABSORBER
    text = il.file_header(NAME, il.T0_EPOCH)
    ctime, n = 2.0, 1
    k = np.arange(len(E))
    flux = 2e5 * (1 + 0.02 * np.sin(k))
    flux[list(FLUX_DIP)] *= 0.85
    mon = flux.copy()
    mon[list(MONC_LOW)] *= 0.88
    if drift:
        mon[-drift:] *= np.linspace(0.95, 0.60, drift)
    a = np.array([absmod.attenuation(absmod.for_energy(e)[0], ABSORBER) for e in E])
    area = mu_true(E) * flux / a * 0.95
    el_area = 0.5 * flux / a * 0.95 * (1 - 0.04 / (1 + np.exp(-(E - 6.30) / 0.005)))
    x = np.arange(1500) * il.CALIB[1]
    up = x + fluo.SI_KA_KEV
    f_esc = np.array([fluo.si_escape_fraction(v) for v in up])
    sig, sig_el = FWHM_KEV / 2.3548, EL_FWHM_KEV / 2.3548

    def g(xx, c, s):
        return il.CALIB[1] * np.exp(-0.5 * ((xx - c) / s) ** 2) / (s * np.sqrt(2 * np.pi))

    def peaks(xx, j):
        return area[j] * g(xx, LINE_KEV, sig) + el_area[j] * g(xx, E[j], sig_el)
    scale = 1 if noise else 1000
    spectra = []
    for j in range(len(E)):
        y = peaks(x, j) + f_esc * peaks(up, j) + BG
        spectra.append(rng.poisson(y) if noise else np.rint(y * scale))
    epochs = [il.T0_EPOCH + 100 * n + 3.0 * j for j in range(len(E))]
    mca = '%s_%d_mca' % (NAME, n)
    il.mca_file(os.path.join(root, 'vortex', mca), NAME, n, epochs, spectra, ctime, np.rint(mon * scale),
                energies=E)
    rows = [[E[j], 0, 0, 0.016, epochs[j] - il.T0_EPOCH, ctime, mon[j], mon[j], 0] for j in range(len(E))]
    t = il.scan_text(n, 'escan 6.21 6.06 6.68 2 0.000000', il.T0_EPOCH + 100 * n, ctime, motors, COLUMNS, rows,
                     mca=mca)
    text += t.replace('#A Absorber 0', '#A Absorber %d' % ABSORBER).replace(
        '#W Wavelength %g' % il.WAVELENGTH, '#W Wavelength %g' % (12.398419843320026 / 6.21))
    path = os.path.join(root, NAME)
    with open(path, 'w', newline='\n') as f:
        f.write(text)
    return path


def test_witness_outliers_leaves_out_a_monc_drop_the_elastic_does_not_follow():
    """``exafs.witness_outliers`` on plain arrays: a monc drop the witness does not share is left out, the witness
    up (the monitor read low) or down (the detector lower still); one it shares is kept; a witness jump without a
    monc drop is kept; a point across a gap is not judged; a real dip next to the elastic's step at the edge is
    kept; sigma 0 keeps all."""
    e = np.linspace(6.0, 6.6, 31)
    rate, wit = np.full(31, 1e5), np.ones(31)
    rate[12] *= 0.9                                   # the monitor reads 10 % low ...
    wit[12] /= 0.9                                    # ... and the elastic over it rises: the monitor read off
    assert exafs.witness_outliers(e, rate, wit) == [12]
    assert exafs.witness_outliers(e, rate, wit, sigma=0) == [] and exafs.witness_outliers(e, rate, wit, None) == []
    wit[12] = 0.9                                     # the elastic fell further than the monitor: left out too
    assert exafs.witness_outliers(e, rate, wit) == [12]
    wit[12] = 1.0                                     # the elastic fell with it: a real drop, divided out
    assert exafs.witness_outliers(e, rate, wit) == []
    wit[20] = 1.2                                     # a jump in the elastic without a monc drop: not judged
    assert exafs.witness_outliers(e, rate, wit) == []
    rate[12] /= 0.9
    wit[:] = 1.0
    e2 = np.r_[5.0, e[1:]]                            # a restarted scan's first point, far from the rest
    rate[0], wit[0] = 0.5e5, 2.0
    assert exafs.witness_outliers(e2, rate, wit) == []
    wit = np.where(e > 6.3, 0.9, 1.0)                 # the elastic steps 10 % at the edge ...
    rate = np.full(31, 1e5)
    rate[18] *= 0.85                                  # ... and the beam dips three points past it: kept
    assert exafs.witness_outliers(e, rate, wit) == []
    assert exafs.MONC_DROP == 0.05 and exafs.WITNESS_SIGMA == 4.0 and exafs.WITNESS_HALF_KEV == 0.15


def test_the_witness_rule_on_replicates():
    """60 seeded scans of 60 points, the witness scattering 1 % about a slope with a 4 % step at the edge: three
    monitors read 12 % low in each (180), six real dips of 15 % (360, monitor and witness together). Nearly every
    misreading is left out and nearly no real dip; with no drop at all, nothing. Over 200 such scans (the commit's
    run) the rule caught 586 of 600 misreadings (those it missed sat next to another drop, whose neighbours' line
    it shares) and lost 2 of 1200 real dips; with a 10 % step it lost 31, next to the step."""
    rng = np.random.default_rng(7)
    e = np.linspace(6.0, 6.6, 60)
    caught = lost = 0
    for t in range(60):
        wit = np.exp(0.01 * rng.standard_normal(60) + 0.2 * (e - 6.3) - 0.04 * (e > 6.3))
        rate = 1e5 * np.exp(0.02 * rng.standard_normal(60))
        assert exafs.witness_outliers(e, rate, wit) == []
        k = rng.choice(60, 9, replace=False)
        bad, dip = k[:3], k[3:]
        rate[bad] *= 0.88
        wit[bad] /= 0.88                              # the witness is over the monitor: it rises where monc misreads
        rate[dip] *= 0.85                             # a real dip: the elastic fell with the monitor
        out = set(exafs.witness_outliers(e, rate, wit))
        caught += len(out & set(bad.tolist()))
        lost += len(out & set(dip.tolist()))
    assert caught >= 170 and lost <= 2, (caught, lost)


@pytest.mark.parametrize('noise', [False, True])
def test_a_monc_drop_the_elastic_does_not_follow_is_left_out(tmp_path, noise):
    """At MONC_LOW the monitor reads 12 % low while the beam on the sample does not drop: mu would read 14 % high.
    The window sum and the fit both leave those points out (the step test, at the default level 1) and say so;
    the real flux dip (FLUX_DIP), and the elastic's step at the edge, stay; at ``monc_level=0`` every point
    stays."""
    exp = Experiment(_write_witness(str(tmp_path), noise=noise))
    kept = np.array([j for j in range(len(E)) if j not in MONC_LOW])
    note = ('scan 1: 2 points left out where Monc and the detector disagreed (level 1, steps): 2 where Monc '
            'dropped and the elastic over it stood more than 4 sigma off its neighbours')
    s = exafs.exafs(exp, [1], window=BOX, errors='legacy', monitor_gain=False)
    allp = exafs.exafs(exp, [1], window=BOX, errors='legacy', monitor_gain=False, monc_level=0)
    assert np.allclose(s.rows[:, 0], E[kept] * 1000) and len(allp.rows) == len(E)
    assert s.notes == [note], s.notes
    assert allp.notes == [] and s.level == 1 and allp.level == 0
    assert np.allclose(s.rows, allp.rows[kept])       # nothing else changes
    r = exafs.fitted(exp, [1], BOX, line_kev=LINE_KEV, errors='legacy', monitor_gain=False)
    assert np.allclose(r.rows[:, 0], E[kept] * 1000) and note in r.notes, r.notes
    if not noise:
        assert np.allclose(r.rows[:, 3], mu_true(E[kept]), rtol=2e-3)     # the real dip divided out
        r0 = exafs.fitted(exp, [1], BOX, line_kev=LINE_KEV, errors='legacy', monitor_gain=False, monc_level=0)
        assert np.allclose(r0.rows[list(MONC_LOW), 3] / mu_true(E[list(MONC_LOW)]), 1 / 0.88, rtol=2e-3)
        # the doubtful points are fitted with the rest: the kept points' numbers are the same either way
        assert np.allclose(r0.rows[kept], r.rows)


def test_the_witness_drift_on_arrays():
    """``exafs.witness_drift``: the witness against a Theil-Sen line through every point on its side of the edge;
    nan in the edge region (-20 to +50 eV), on a side with fewer than 8 points, and with no edge."""
    e = np.round(np.arange(6.0, 6.8, 0.01), 4)       # 80 points, the edge at 6.2
    wit = np.exp(0.3 * (e - 6.0))                     # a slope on both sides, and a step at the edge
    wit[e > 6.2] *= 0.92
    d = exafs.witness_drift(e, wit, 6.2)
    fe = 1000.0 * (e - 6.2)
    region = (fe >= -20) & (fe <= 50)
    assert np.isnan(d[region]).all() and np.allclose(d[~region], 0.0, atol=1e-12)
    wit[-12:] *= np.linspace(1.04, 1.5, 12)           # the monitor reads low over the last 12 points
    d = exafs.witness_drift(e, wit, 6.2)
    assert np.all(np.abs(d[-9:]) > 0.10) and np.all(np.abs(d[e > 6.25][:-12]) < 0.02)
    assert np.isnan(exafs.witness_drift(e, wit, None)).all()
    assert np.isnan(exafs.witness_drift(e, wit, 6.06)[e < 6.06]).all()    # 6 points before the edge: not judged
    assert exafs.DRIFT_EDGE_EV == (-20.0, 50.0) and exafs.DRIFT_MIN_POINTS == 8


def test_the_levels_and_the_bar():
    """``MonitorDoubt.out`` per level: 0 nothing; 1 the step at a monc drop; 2 also a drift over 10 %; 3 also every
    monc drop and a drift over 5 %. ``drift_cut`` (the bar) replaces the level's cut and turns the drift test on
    at levels 0 and 1; each point's reason says which test left it out."""
    d = exafs.MonitorDoubt(np.arange(9) * 0.01 + 6.3, d_monc=np.array([0, -0.1, -0.1, 0, 0, 0, -0.06, 0, np.nan]),
                           step=np.array([0, 6.0, 1.0, 6.0, 0, 0, 0, 0, 0]),
                           drift=np.array([0, 0.0, 0.0, 0, 0.12, 0.07, 0.0, 0.03, np.nan]), sigma=0.01)
    want = {0: [], 1: [1], 2: [1, 4], 3: [1, 2, 4, 5, 6]}
    for level, idx in want.items():
        out, why = d.out(level)
        assert list(np.flatnonzero(out)) == idx, (level, why)
    assert list(d.out(3)[1]) == ['', 'step', 'drop', '', 'drift', 'drift', 'drop', '', '']
    assert list(np.flatnonzero(d.out(0, drift_cut=0.06)[0])) == [4, 5]          # the bar alone
    assert list(np.flatnonzero(d.out(2, drift_cut=0.02)[0])) == [1, 4, 5, 7]
    assert list(np.flatnonzero(d.out(1, sigma=0)[0])) == []                    # the step test off
    with pytest.raises(ValueError):
        d.out(4)
    assert exafs.MONC_LEVEL == 1 and sorted(exafs.MONC_LEVELS) == [0, 1, 2, 3]


def test_the_drift_test_on_replicates():
    """200 seeded post-edge stretches of 60 points, the witness scattering 1 % about a slope. With no drift the
    10 % cut leaves out no point; where the monitor reads low over the last 12 points (falling to 0.6 of the
    flux), the points it reads more than 12 % low are nearly all left out."""
    rng = np.random.default_rng(11)
    e = np.linspace(6.3, 6.9, 60)
    false = caught = want = 0
    for t in range(200):
        wit = np.exp(0.01 * rng.standard_normal(60) + 0.2 * (e - 6.6))
        false += int(np.sum(np.abs(exafs.witness_drift(e, wit, 6.2)) > 0.10))
        ramp = np.ones(60)
        ramp[-12:] = np.linspace(0.97, 0.60, 12)      # the monitor's reading over the beam's
        bad = ramp < 0.88
        d = exafs.witness_drift(e, wit / ramp, 6.2)   # the witness is over the monitor: it rises
        caught += int(np.sum(bad & (np.abs(d) > 0.10)))
        want += int(bad.sum())
    assert false == 0 and caught >= 0.95 * want, (false, caught, want)


def test_a_slow_monitor_drift_at_the_end_is_left_out_and_recut(tmp_path):
    """The monitor reads 0.95 down to 0.60 of the beam over the scan's last 6 points (``_write_witness``'s
    ``drift``): mu would rise up to 67 %. Level 2 leaves out the drifting points the step test cannot see, and
    says why; ``recut`` cuts the same result again at other levels and at the bar's cut without reading the scan,
    and gives what a fresh call gives."""
    exp = Experiment(_write_witness(str(tmp_path), drift=6))
    r2 = exafs.exafs(exp, [1], window=BOX, errors='legacy', monitor_gain=False, monc_level=2)   # not the default
    r1 = exafs.exafs(exp, [1], window=BOX, errors='legacy', monitor_gain=False, monc_level=1)
    gone2 = set(np.round(E * 1000, 1)) - set(np.round(r2.rows[:, 0], 1))
    gone1 = set(np.round(E * 1000, 1)) - set(np.round(r1.rows[:, 0], 1))
    last = set(np.round(E[-5:] * 1000, 1))           # read 12 % low or more
    assert last <= gone2 and not last <= gone1, (sorted(gone1), sorted(gone2))
    assert any('drifted more than 10 % off its line' in n for n in r2.notes), r2.notes
    for level, cut in ((0, None), (1, None), (3, None), (2, 0.03), (0, 0.2)):
        again = r2.recut(level, cut)
        fresh = exafs.exafs(exp, [1], window=BOX, errors='legacy', monitor_gain=False, monc_level=level,
                            drift_cut=cut)
        assert np.array_equal(again.rows, fresh.rows) and again.notes == fresh.notes, (level, cut)
    assert len(r2.recut(0).rows) == len(E) and r2.recut(2, 0.03).drift_cut == 0.03
    with pytest.raises(ValueError):
        r2.merge().recut(1)
    f2 = exafs.fitted(exp, [1], BOX, line_kev=LINE_KEV, errors='legacy', monitor_gain=False, monc_level=2)
    assert np.allclose(f2.rows[:, 0], r2.rows[:, 0]) and f2.recut(0).fits is f2.fits
    assert len(f2.recut(0).rows) == len(E)
