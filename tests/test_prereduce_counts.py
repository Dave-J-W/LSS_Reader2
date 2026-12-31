"""Pre-reduction stage 3 (#935, of the refactor #929): in the budget error model the line cuts, GIXOS and GISAXS divide
the counts they use once, by a frame's normalisation number n = M / (A(n) x gain) or by Σ n for frames summed
(lss_core.cuts.CountSum, normalise.divide_counts), instead of normalising every pixel of every frame first.

The owner, 2026-12-27 ("File the relaxed version"): bit for bit is relaxed for this refactor to 1e-12 relative. So each
result is held here to the per-pixel arithmetic it replaced, built by hand from the functions the legacy paths still
use (normalise.normalise_frame, cuts.sum_frames, stack.masked_sum, normalise.subtract_background, cuts.frame_cut,
gioxs.reduce), at rtol 1e-12: the values, their errors and the budget model's monitor amplitudes, on the public NX file
(scan 6, its absorbers in; a gain other than 1 set on a copy of its header) with a background from scan 7.

- A value that cancels in a background's subtraction is compared against the terms subtracted (``_close_terms``): its
  rounding is that of the terms, not of the small difference (measured: <= 5.1e-15 of them on NX and synthetic sets).
- The legacy error model, the legacy mean and a background clipped by ignore negative keep the per-pixel arithmetic,
  bit for bit.
"""
import os

import numpy as np
import pytest

from lss_core import cuts, gioxs, normalise as norm, stack
from lss_core.errors import as_model, MonitorTerms
from lss_core.experiment import Experiment, _cut_monitor, _pilatus
from lss_core import divisor
from lss_core.prereduce import PreReduction

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
NX = os.path.join(ROOT, 'sample_data', 'NX_school', '2026sep', '20260923')
BG = {7: [0, 3, 6, 9]}
RTOL = 1e-12            # the owner's tolerance for this refactor (#935)


@pytest.fixture(scope='module')
def nx():
    return Experiment(NX)


@pytest.fixture(scope='module')
def nx_gain():
    """NX with Monc's gain recorded as 2 µA/V on scans 6 and 7: a gain factor of 2.5, so that the gain's place in the
    arithmetic is tried (NX records the reference gain, a factor of 1)."""
    exp = Experiment(NX)
    for s in (6, 7):
        exp.scans[s].parameters['MoncGain'] = 2e-6
    return exp


def _close(a, b):
    np.testing.assert_allclose(np.asarray(a, float), np.asarray(b, float), rtol=RTOL, atol=0)


def _close_terms(got, want, terms):
    """|got − want| <= RTOL × the size of the terms that made it (where a difference cancels)."""
    got, want, terms = (np.asarray(v, float) for v in (got, want, terms))
    assert np.all(np.abs(got - want) <= RTOL * terms), float(np.max(np.abs(got - want) / terms))


def _frames(exp, scans, pre, model, points=None):
    """[(Frame, R, σ_R, n, absorber factor)] the per-pixel way: each frame read and normalised by
    Experiment._frame_normalised (normalise.normalise_frame), and its weight in Sum All."""
    det = _pilatus(pre, model)
    out = []
    for f in exp.frames(scans, **({} if pre.divide_by is None else {'divide_by': pre.divide_by})):
        if points is not None and f.index not in points:
            continue
        det.openFile(f.path, bad_pix=pre.bad_pixel_iterations, bad_fac=pre.bad_pixel_factor)
        d, e, af, g = exp._frame_normalised(det, f, pre, model)
        out.append((f, d, e, cuts.frame_normaliser(f.monitor, af, f.absorber, g), af))
    return det, out


PRES = [PreReduction(), PreReduction(by='Monp'), PreReduction(by='none'), PreReduction(by='photons'),
        PreReduction(absorbers=False, gain=False)]


@pytest.mark.parametrize('pre', PRES, ids=repr)
@pytest.mark.parametrize('direction, rng, axes', [('Pix V', (90, 100), 'Pixels'), ('Q H', (0.0, 0.5), 'Q')])
def test_a_cut_of_each_frame_is_the_per_pixel_one(nx, pre, direction, rng, axes):
    model = divisor.error_model(as_model(None), pre.divide_by)
    got = nx.cut([6], direction, rng, axes=axes, pre=pre)
    det, frames = _frames(nx, [6], pre, model)
    assert len(got.cuts) == len(frames)
    for k, ((f, d, e, _n, af), c, mon) in enumerate(zip(frames, got.cuts, got.monitor)):
        g = nx._cut_geometry(f, det.NCOLS, axes=axes)
        want = cuts.frame_cut(det, d, e, direction, rng[0], rng[1], g, axes, absfac=af, absnum=f.absorber,
                              terms=norm.frame_terms(('', k), d, f.monitor, model))
        amps = _cut_monitor(det, direction)
        np.testing.assert_array_equal(c[:, 0], want[:, 0])
        _close(c[:, 1:], want[:, 1:])
        assert list(mon) == list(amps)
        for key in amps:
            _close(mon[key], amps[key])


@pytest.mark.parametrize('exp_name', ['nx', 'nx_gain'])
@pytest.mark.parametrize('pre', PRES[:3], ids=repr)
def test_frames_summed_are_the_weighted_sum_of_the_normalised_frames(request, exp_name, pre):
    """Σ N / Σ n against cuts.sum_frames of the normalised frames, and their monitor terms, as the cut sums them."""
    exp = request.getfixturevalue(exp_name)
    model = divisor.error_model(as_model(None), pre.divide_by)
    got = exp.cut([6], 'Pix V', (90, 100), summed=True, pre=pre)
    det, frames = _frames(exp, [6], pre, model)
    d, e = cuts.sum_frames([x[1] for x in frames], [x[2] for x in frames], [x[3] for x in frames])
    t = MonitorTerms()
    for k, ((f, dk, _e, _n, _af), share) in enumerate(zip(frames, cuts.sum_weights([x[3] for x in frames]))):
        t.extend(norm.frame_terms(('', k), dk, f.monitor, model), share)
    g = exp._cut_geometry(frames[0][0], det.NCOLS)
    want = cuts.frame_cut(det, d, e, 'Pix V', 90, 100, g, 'Pixels', terms=t)
    amps = _cut_monitor(det, 'Pix V')
    _close(got.cuts[0][:, 1:], want[:, 1:])
    assert list(got.monitor[0]) == list(amps)
    for key in amps:
        _close(got.monitor[0][key], amps[key])


@pytest.mark.parametrize('summed', [False, True])
@pytest.mark.parametrize('fac', [1.0, 0.7])
def test_a_background_is_taken_off_as_from_each_normalised_frame(nx, summed, fac):
    """The per-pixel way: B off each normalised frame (normalise.subtract_background, B's monitor terms at −fac), then
    summed or cut; the counts form takes B's cut off each frame's cut, or B off the frames' sum."""
    pre, model = PreReduction(), as_model(None)
    got = nx.cut([6], 'Pix V', (90, 100), summed=summed, background=BG, background_factor=fac)
    plain = nx.cut([6], 'Pix V', (90, 100), summed=summed)
    B, eB, bt = nx._background_image(BG, None, pre)
    det, frames = _frames(nx, [6], pre, model)
    data, errs, terms = [], [], []
    for k, (f, d, e, _n, _af) in enumerate(frames):
        d, e, t = norm.subtract_background(d, e, B, eB, fac, False, norm.frame_terms(('', k), d, f.monitor, model), bt)
        data.append(d)
        errs.append(e)
        terms.append(t)
    g = nx._cut_geometry(frames[0][0], det.NCOLS)
    if summed:
        d, e = cuts.sum_frames(data, errs, [x[3] for x in frames])
        t = MonitorTerms()
        for x, share in zip(terms, cuts.sum_weights([x[3] for x in frames])):
            t.extend(x, share)
        wants = [cuts.frame_cut(det, d, e, 'Pix V', 90, 100, g, 'Pixels', terms=t)]
    else:
        wants = [np.array(cuts.frame_cut(det, d, e, 'Pix V', 90, 100, g, 'Pixels', terms=t))
                 for d, e, t in zip(data, errs, terms)]
    fb = got.background[0][:, 1]
    for c, want, p in zip(got.cuts, wants, plain.cuts):
        _close_terms(c[:, 1], want[:, 1], np.abs(p[:, 1]) + np.abs(fb))
        _close(c[:, 2], want[:, 2])


def test_reject_leaves_the_same_pixels_out_of_both_sums(nx, monkeypatch):
    """With a mask (stack.find's; here none, then a few pixels forced, since the frames of a reflectivity scan do not
    share one rate), Σ_kept N / Σ_kept n is stack.masked_sum of the normalised frames; with nothing masked it is the
    plain sum, bit for bit (one code)."""
    import dataclasses
    real_find = stack.find
    forced = {}

    def find(counts, weights, **kw):
        rej = real_find(counts, weights, **kw)
        mask = np.zeros_like(rej.mask)
        for k, region in forced.items():
            mask[(k,) + region] = True
        return dataclasses.replace(rej, mask=mask)

    monkeypatch.setattr(stack, 'find', find)
    plain = nx.cut([6], 'Pix V', (90, 100), summed=True)
    none = nx.cut([6], 'Pix V', (90, 100), summed=True, reject=True)
    assert not np.any(none.rejection.mask) and np.array_equal(none.cuts[0], plain.cuts[0])
    forced.update({2: np.s_[200:260, 90:101], 5: np.s_[230:240, 92:98]})
    got = nx.cut([6], 'Pix V', (90, 100), summed=True, reject=True)
    pre, model = PreReduction(), as_model(None)
    det, frames = _frames(nx, [6], pre, model)
    d, e = stack.masked_sum([x[1] for x in frames], [x[2] for x in frames], [x[3] for x in frames], got.rejection.mask)
    want = cuts.frame_cut(det, d, e, 'Pix V', 90, 100, nx._cut_geometry(frames[0][0], det.NCOLS), 'Pixels')
    _close(got.cuts[0][:, 1], want[:, 1])
    # the counting part: the budget cut's σ also holds the monitor term, the hand-made one does not
    cnt = np.sqrt(got.cuts[0][:, 2] ** 2 - sum(a ** 2 for a in got.monitor[0].values()))
    np.testing.assert_allclose(cnt, want[:, 2], rtol=1e-9)
    assert not np.allclose(got.cuts[0][:, 1], plain.cuts[0][:, 1], rtol=1e-6)        # the mask mattered


@pytest.mark.parametrize('pre', [PreReduction(), PreReduction(by='time')], ids=repr)
def test_gioxs_is_the_per_pixel_reduction(nx, pre):
    """Experiment.gioxs reads on only the band's columns, divides them once and averages them; gioxs.reduce of the
    whole normalised frames gives the same profiles and background profile."""
    model = divisor.error_model(as_model(None), pre.divide_by)
    got = nx.gioxs([6], background=BG, aveframe=4, avepoint=3, pre=pre)
    det, frames = _frames(nx, [6], pre, model)
    geometry = nx._gioxs_geometry(frames[0][0], det.NCOLS)
    B, eB, bt = nx._background_image(BG, None, pre)
    terms = [norm.frame_terms(('', k), d, f.monitor, model) for k, (f, d, _e, _n, _af) in enumerate(frames)]
    want = gioxs.reduce([x[1] for x in frames], [x[2] for x in frames], geometry, B, eB, got.band, 4, 3,
                        labels=list(range(len(frames))), terms=terms, bg_terms=bt)
    assert got.band == want.band and got.names == want.names
    _close(got.background[:, 1:], want.background[:, 1:])
    for (_a, p), (_b, q) in zip(got.profiles, want.profiles):
        np.testing.assert_array_equal(p[:, 0], q[:, 0])
        bgavg = np.max(np.abs(want.background[:, 1]))
        _close_terms(p[:, 1], q[:, 1], np.abs(q[:, 1]) + bgavg)
        _close(p[:, 2], q[:, 2])


@pytest.mark.parametrize('pre', [PreReduction(), PreReduction(by='none')], ids=repr)
def test_a_gisaxs_frame_is_the_normalised_frames_sum(nx_gain, pre):
    model = divisor.error_model(as_model(None), pre.divide_by)
    det, frames = _frames(nx_gain, [6], pre, model)
    d, e = cuts.sum_frames([x[1] for x in frames], [x[2] for x in frames], [x[3] for x in frames])
    got = nx_gain.gisaxs_frame([6], pre=pre)
    _close(got.data, d)
    _close(got.error, e)
    one = nx_gain.gisaxs_frame([6], points={6: [4]}, pre=pre)          # one frame: divided once
    _close(one.data, frames[4][1])
    _close(one.error, frames[4][2])


def test_count_sum_against_sum_frames():
    """CountSum on synthetic frames: Σ N / Σ n equals cuts.sum_frames of the frames normalised per pixel to 1e-12;
    its background step at factor 0 is the plain sum, bit for bit; a frame without a positive normalisation number is
    refused as sum_frames refuses it."""
    rng = np.random.default_rng(935)
    counts = [rng.poisson(rng.uniform(0, 400), (40, 30)).astype(np.int64) for _ in range(5)]
    errs = [np.sqrt(c) for c in counts]
    mons, absn, gains = [1.3e5, 2.2e5, 1.9e5, 3.1e5, 2.7e5], [0, 1, 2, 1, 3], [1.0, 2.5, 2.5, 0.8, 1.0]
    model = as_model('budget')
    data, sig, w = [], [], []
    s = cuts.CountSum()
    for c, er, m, k, g in zip(counts, errs, mons, absn, gains):
        d, e = norm.normalise_frame(c, er, m, 1.4729, k, model=model, gain=g)
        data.append(d)
        sig.append(e)
        w.append(cuts.frame_normaliser(m, 1.4729, k, g))
        s.add(c, er, norm.counts_per_unit(m, 1.4729, k, g))
    want = cuts.sum_frames(data, sig, w)
    got = s.result()
    _close(got[0], want[0])
    _close(got[1], want[1])
    B, eB = rng.uniform(0, 1e-3, (40, 30)), rng.uniform(0, 1e-4, (40, 30))
    zero = s.result(B, eB, 0.0)
    assert np.array_equal(zero[0], got[0]) and np.array_equal(zero[1], got[1])
    sub = s.result(B, eB, 0.6)
    wd, we = cuts.sum_frames([d - 0.6 * B for d in data], [np.sqrt(e ** 2 + 0.36 * eB ** 2) for e in sig], w)
    _close_terms(sub[0], wd, np.abs(want[0]) + 0.6 * B)
    _close(sub[1], we)
    again = cuts.CountSum.of([np.array(c, float) for c in counts], [np.square(e) for e in errs], w)
    assert np.array_equal(again.result()[0], got[0]) and np.array_equal(again.result()[1], got[1])
    bad = cuts.CountSum().add(counts[0], errs[0], 1e5).add(counts[1], errs[1], 0.0)
    with pytest.raises(ValueError, match='positive monitor'):
        bad.check()


@pytest.mark.parametrize('kind', ['legacy', 'legacy mean', 'clipped background'])
def test_the_per_pixel_paths_are_kept_bit_for_bit(nx, kind):
    """The legacy error model (its I²/M³ term is per pixel), the legacy mean (sum_mode='mean') and a background clipped
    by ignore negative (per pixel and per frame) keep normalise_frame's arithmetic exactly: each against its
    per-pixel arithmetic built by hand, bit for bit."""
    pre = PreReduction()
    model = as_model('legacy' if kind == 'legacy' else None)
    det, frames = _frames(nx, [6], pre, model)
    g = nx._cut_geometry(frames[0][0], det.NCOLS)
    terms = [norm.frame_terms(('', k), d, f.monitor, model) if model.budget else None
             for k, (f, d, _e, _n, _af) in enumerate(frames)]
    if kind == 'legacy':
        got = nx.cut([6], 'Pix V', (90, 100), errors='legacy')
        wants = [cuts.frame_cut(det, d, e, 'Pix V', 90, 100, nx._cut_geometry(f, det.NCOLS), 'Pixels', absfac=af,
                                absnum=f.absorber) for f, d, e, _n, af in frames]
    elif kind == 'legacy mean':
        got = nx.cut([6], 'Pix V', (90, 100), summed=True, sum_mode='mean')
        d, e = cuts.mean_frame([x[1] for x in frames], [x[2] for x in frames])
        t = MonitorTerms()
        for x in terms:
            t.extend(x, 1.0 / len(frames))
        wants = [cuts.frame_cut(det, d, e, 'Pix V', 90, 100, g, 'Pixels', absfac=frames[0][4],
                                absnum=frames[0][0].absorber, terms=t)]
    else:
        got = nx.cut([6], 'Pix V', (90, 100), background=BG, background_factor=40.0, ignore_negative=True)
        B, eB, bt = nx._background_image(BG, None, pre)
        wants = []
        for (f, d, e, _n, af), t in zip(frames, terms):
            d, e, t = norm.subtract_background(d, e, B, eB, 40.0, True, t, bt)
            wants.append(cuts.frame_cut(det, d, e, 'Pix V', 90, 100, nx._cut_geometry(f, det.NCOLS), 'Pixels',
                                        absfac=af, absnum=f.absorber, terms=t))
        assert any(np.any(w[:, 1] == 0) for w in wants)          # the clip acted
    assert len(got.cuts) == len(wants)
    for c, want in zip(got.cuts, wants):
        assert np.array_equal(c, np.asarray(want, float))
