"""#864 (owner, 2026-12-21: "get q offset as best as we can, along with the resolution of q, don't scale by any bogus
factors, and do these things without user input"): Qoff set by itself by the Qres and Qoff joint fit
(``fresnel.propose_qoff(method='qres_qoff')``), on the owner's real reflectivity edges. Private data, not in the
repository (AGENTS.md rule 16); skipped where they are absent. The SPEC files are found at run time under
``private_data.bu()`` and ``private_data.private()``. Nothing here names them or their scans, and the summary the
test leaves (one warning, for the PC runner's log) holds derived numbers only.

The edges are the first scan of every reflectivity series that crosses the critical edge (from below 0.875 Qc to
above 1.2 Qc at water's Qc: the edge-width studies' selection, docs/studies/qz_resolution), up to ``CAP`` of them
spread evenly over the files. On them:

- no fit raises (a scan the reader cannot reduce, its frames absent say, is counted by its refusal's kind, named
  by a fixed phrase of the Experiment API's message so that no scan or file is said, and left out), and nine edges in ten or more get a Qoff, the joint fit's or, where it reads no width, the sharp edge
  fit's (a scan with an empty plateau gets none either way);
- no error is widened by the misfit: the joint fit's error is the bootstrap's spread over the counting errors;
- the joint fit reads a width on a fair share of the edges (the studies: about 86 % of the 0.04 mm edges, fewer
  among the older and released runs; this set holds every run), with a median angle spread σ_Q/(4π/λ) in the
  beamline's range (the studies: 37 µrad; the runs' medians 28–53 µrad); where it reads none, the flags that sent
  the edge to the sharp fit are counted;
- its Qoff lies above the sharp fit's by a median within the studies' range (+0.94e-4 Å⁻¹ per edge, quartiles
  +0.33e-4 to +1.66e-4, docs/studies/qoff_resolution_real §4);
- and R/R_F divided by R_F smeared by that width ('R_F with resolution') is smoother through the edge, at the joint
  fit's Qoff, than with the sharp R_F, on most of those edges."""
import collections
import os
import warnings

import numpy as np
import pytest

import private_data

# The Experiment API's refusals, told apart by a fixed phrase of their messages; the label alone is reported (the
# messages name the scan and the file, which stay private: docs/PRIVACY.md)
REFUSALS = (('no frame found', 'no frames'), ('no frames with images', 'no frames'),
            ('is not a Pilatus scan', 'not a Pilatus scan'), ('factor is not known', 'absorber factor unknown'),
            (' column', 'a column missing'))


def _refusal(e):
    """The kind of refusal ``e`` is, by REFUSALS' phrases; else its type's name and 'other'."""
    msg = str(e)
    for phrase, label in REFUSALS:
        if phrase in msg:
            return '%s: %s' % (type(e).__name__, label)
    return '%s: other' % type(e).__name__

pytestmark = [pytest.mark.private, pytest.mark.slow]

CAP = 150                      # edges tried at most (each: one scan reduced, two fits)
BELOW, ABOVE = 0.875, 1.2      # × Qc: the studies' selection
PRUNE = {'pilatus', 'pilatus1m', 'vortex', 'do_files', 'images', 'mca', '__pycache__', 'extracted_data', 'logfiles'}
MAX_BYTES = 200 * 1024 * 1024


def _spec_files():
    """The sorted SPEC files under the private sets (first non-empty line starts with ``#F``)."""
    found = []
    for top in (private_data.bu(), private_data.private()):
        if not os.path.isdir(top):
            continue
        for root, dirs, files in os.walk(top):
            dirs[:] = [d for d in dirs if d.lower() not in PRUNE and not d.startswith('.')]
            for name in files:
                path = os.path.join(root, name)
                try:
                    if os.path.getsize(path) > MAX_BYTES:
                        continue
                    with open(path, 'r', errors='ignore') as fh:
                        for line in fh:
                            if line.strip():
                                if line.startswith('#F'):
                                    found.append(path)
                                break
                except OSError:
                    continue
    return sorted(set(found))


def _edges(files, qc):
    """(spec, scan) of the first scan of every reflectivity series that crosses the edge."""
    import spec_routines
    from lss_core import series as sermod
    out = []
    for spec in files:
        try:
            s = spec_routines.specread(spec)
            info = sermod.scan_info(s.Data, s.Par)
        except Exception:          # noqa: BLE001 (a file the reader cannot read is not this test's)
            continue
        for x in sermod.all_series(info):
            if x.kind != 'reflectivity':
                continue
            for n in x.data_scans:
                qz = np.asarray((s.Data.get(n) or {}).get('L', []), float)
                if len(qz) and np.nanmin(qz) < BELOW * qc and np.nanmax(qz) > ABOVE * qc:
                    out.append((spec, int(n)))
                    break
    return out


def _roughness(q, r, qoff, rf):
    """Σ of the squared second differences of ln(R/R_F) from 0.8 Qc to 1.4 Qc: how far R/R_F is from a smooth curve
    through the edge (the scale of R and a straight trend drop out)."""
    from lss_core import fresnel as F
    qc = F.subphase('water').qc
    sel = (q > 0.8 * qc) & (q < 1.4 * qc)
    if np.sum(sel) < 4:
        return np.nan
    qq, y = q[sel], np.log(r[sel] / rf(q[sel] + qoff))
    o = np.argsort(qq)
    qq, y = qq[o], y[o]
    if np.any(np.diff(qq) <= 0) or not np.all(np.isfinite(y)):
        return np.nan
    a, b, c = F._second_difference(qq)
    return float(np.sum((a * y[:-2] + b * y[1:-1] + c * y[2:]) ** 2))


def test_qoff_and_the_resolution_on_the_owners_edges():
    from lss_core import absorbers
    from lss_core import fresnel as F
    from lss_core.experiment import Experiment
    files = _spec_files()
    if not files:
        pytest.skip('the private data are not here')
    water = F.subphase('water')
    qc = water.qc
    edges = _edges(files, qc)
    if not edges:
        pytest.skip('no reflectivity edge in the private data here')
    pick = edges if len(edges) <= CAP else [edges[int(i)] for i in np.linspace(0, len(edges) - 1, CAP)]
    exps, rows, raised, unreduced, why = {}, [], {}, {}, {}
    for spec, n in pick:
        try:
            exp = exps.get(spec) or exps.setdefault(spec, Experiment(spec))
            lam = exp.scans[n].parameters.get('Wavelength')
            energy = float(absorbers.energy_kev(lam)) if isinstance(lam, (int, float)) and lam > 0 else 10.0
            beta = F.subphase_beta(water, energy)
            d = np.asarray(exp.reflectivity([n], errors='budget').per_scan[n], float)
            q, r, s = d[:, 0], d[:, 1], d[:, 2]
        except Exception as e:     # noqa: BLE001 (a scan the reader cannot reduce here: counted by type, left out)
            kind = _refusal(e)
            unreduced[kind] = unreduced.get(kind, 0) + 1
            continue
        try:
            joint = F.propose_qoff(q, r, s, qc=qc, method='qres_qoff', bootstrap=20, beta=beta, energy_kev=energy)
            sharp = F.propose_qoff(q, r, s, qc=qc, method='edge', bootstrap=0)
        except Exception as e:     # noqa: BLE001 (counted, and failed below: a fit must not raise)
            raised[type(e).__name__] = raised.get(type(e).__name__, 0) + 1
            continue
        if joint.method != 'qres_qoff':
            f = joint.edge_fit
            for flag in (f.flags if f is not None and f.ok else ['not made']):
                if flag in F.QRES_QOFF_REFUSED_BY or flag == 'not made':
                    why[flag] = why.get(flag, 0) + 1
        row = dict(ok=joint.ok, method=joint.method, energy=energy)
        if joint.method == 'qres_qoff':
            f = joint.edge_fit
            smear = dict(sigma_q=f.sigma_q, beta=f.beta, energy_kev=f.energy_kev)
            row.update(sigma_q=f.sigma_q, alpha=f.sigma_alpha_urad, delta=joint.qoff - sharp.qoff if sharp.ok else np.nan,
                       unscaled=joint.sigma == f.qoff_err_counting,
                       smoother=_roughness(q, r, joint.qoff, lambda x: F.rf_of(x, qc, smear))
                       < _roughness(q, r, joint.qoff, lambda x: F.rf_of(x, qc)))
        rows.append(row)
    joints = [x for x in rows if x['method'] == 'qres_qoff']
    sig = np.array([x['sigma_q'] for x in joints])
    alpha = np.array([x['alpha'] for x in joints])
    delta = np.array([x['delta'] for x in joints if np.isfinite(x['delta'])])
    smoother = sum(bool(x['smoother']) for x in joints)
    q25 = lambda v, p: float(np.percentile(v, p)) if len(v) else np.nan
    warnings.warn(
        '#864 summary: %d files, %d edges found, %d tried, not reduced %s, fits raised %s, %d fitted; Qoff set on %d; '
        'Qres and Qoff joint fit read a width on %d (%.0f %%), the rest to the sharp fit by %s; energies %s keV; sigma_Q median '
        '%.2e (quartiles %.2e to %.2e) 1/A; angle spread median %.0f urad (quartiles %.0f to %.0f); joint minus '
        'sharp Qoff median %+.2e (quartiles %+.2e to %+.2e) 1/A; R/R_F smoother with the smeared R_F on %d of %d'
        % (len(files), len(edges), len(pick), unreduced or 'none', raised or 'none', len(rows),
           sum(bool(x['ok']) for x in rows), len(joints),
           100.0 * len(joints) / max(len(rows), 1), why or 'none', sorted({round(x['energy'], 1) for x in rows}),
           q25(sig, 50), q25(sig, 25), q25(sig, 75), q25(alpha, 50), q25(alpha, 25), q25(alpha, 75),
           q25(delta, 50), q25(delta, 25), q25(delta, 75), smoother, len(joints)), UserWarning)
    if not rows:
        pytest.skip('no edge here could be reduced: %s' % unreduced)
    assert not raised                                                   # a fit never raises
    assert sum(bool(x['ok']) for x in rows) >= 0.9 * len(rows)          # a Qoff on nine edges in ten
    assert all(x['unscaled'] for x in joints)                           # no error widened by the misfit
    assert len(joints) >= 0.3 * len(rows)                              # the joint way works on real edges
    assert 25 < q25(alpha, 50) < 60                                    # the beamline's angle spread (studies: 37)
    assert 1e-5 < q25(delta, 50) < 3e-4                                # the sharp fit reads the width as offset
    assert smoother >= 0.6 * len(joints)                               # 'R_F with resolution' smooths the edge


RUNS_CAP = 24                  # runs (SPEC files with at least 4 edges) worked out at most, spread over the files


def _edge_kind(e):
    """Why an edge of a run gave no width, by a fixed label (no scan, no file): 'below the floor' (a width read
    below qres_run.FLOOR), 'no width' (fitted, refused), a REFUSALS label for an edge not reduced, 'not fitted'
    (reduced, no point the fit could use), else 'other'."""
    if 'below the floor' in e.flags:
        return 'below the floor'
    if not e.error:
        return 'no width'
    if e.error.startswith('not fitted'):
        return 'not fitted'
    return next((label for phrase, label in REFUSALS if phrase in e.error), 'other')


def test_the_run_median_on_the_owners_runs():
    """#864, the owner 2026-12-22: "Add per-run median". ``Experiment.qres_run`` on up to RUNS_CAP of the owner's runs
    (SPEC files with at least 4 edges, spread evenly over them), each as the window works it out:

    - no run raises (an edge that cannot be reduced or fitted is counted with its reason);
    - where 4 or more of a run's edges read a width, its median σ_Q lies in the beamline's range: the median of the
      runs' medians within 2.5-7 × 10⁻⁴ Å⁻¹ at 10 keV (the studies: run medians 2.8-5.4 × 10⁻⁴, the scans' median 3.8;
      every run, test_qoff_and_the_resolution_on_the_owners_edges: 4.4), each run's within 1.5 × 10⁻⁴ to 1.2 × 10⁻³;
    - the spread between a run's edges is the studies' (about ±15 % robust SD, a span of the quartiles of about a fifth
      of the median): the median over the runs of (Q3 − Q1) / median at most 0.6.

    The summary it leaves is derived numbers only (no file, scan or date)."""
    from lss_core import fresnel as F, qres_run as QR
    from lss_core.experiment import Experiment
    files = _spec_files()
    if not files:
        pytest.skip('the private data are not here')
    qc = F.subphase('water').qc
    runs = []
    for spec in files:
        try:
            n = len(QR.edge_scans(Experiment(spec), qc))
        except Exception:          # noqa: BLE001 (a file the reader cannot read is not this test's)
            continue
        if n >= 4:
            runs.append(spec)
    if not runs:
        pytest.skip('no run with 4 edges here')
    pick = [runs[int(i)] for i in np.unique(np.linspace(0, len(runs) - 1, min(RUNS_CAP, len(runs))).round())]
    rows, raised, kinds = [], {}, {}
    for spec in pick:
        try:
            got = Experiment(spec).qres_run(qc=qc, cache={})
        except Exception as e:     # noqa: BLE001 (counted, and failed below: a run must not raise)
            raised[type(e).__name__] = raised.get(type(e).__name__, 0) + 1
            continue
        for e in got.edges:
            if not e.read:
                k = _edge_kind(e)
                kinds[k] = kinds.get(k, 0) + 1
        rows.append(dict(n=got.n_edges, read=got.n_read, m=got.energies[0] if got.energies else None))
    med = [r['m'] for r in rows if r['m'] is not None and r['m'].n_read >= 4]
    s = np.array([m.sigma_q for m in med], float)
    span = np.array([(m.sigma_q_q3 - m.sigma_q_q1) / m.sigma_q for m in med], float)
    alpha = np.array([m.sigma_alpha_urad for m in med], float)
    pct = lambda v, p: float(np.percentile(v, p)) if len(v) else np.nan
    warnings.warn(
        '#864 run summary: %d runs with 4 edges or more among %d files, %d worked out, raised %s; %d edges, %d read a '
        'width, the rest %s; %d runs with 4 widths or more: energies %s keV; run medians sigma_Q %.2e (quartiles %.2e '
        'to %.2e, range %.2e to %.2e) 1/A, angle spread %.0f urad (%.0f to %.0f); spread between a run\'s edges '
        '(Q3 - Q1)/median %.2f (quartiles %.2f to %.2f)'
        % (len(runs), len(files), len(rows), raised or 'none', sum(r['n'] for r in rows), sum(r['read'] for r in rows),
           kinds or 'none', len(med), sorted({round(m.energy_kev, 1) for m in med}), pct(s, 50), pct(s, 25), pct(s, 75),
           s.min() if len(s) else np.nan, s.max() if len(s) else np.nan, pct(alpha, 50), pct(alpha, 25),
           pct(alpha, 75), pct(span, 50), pct(span, 25), pct(span, 75)), UserWarning)
    assert not raised                                                  # a run never raises
    assert med, 'no run read 4 widths'
    assert 2.5e-4 < np.median(s) < 7e-4                               # the beamline's range (studies: 2.8-5.4e-4)
    assert np.all((s > 1.5e-4) & (s < 1.2e-3))
    assert np.median(span) <= 0.6                                      # the studies' spread within a run (±15 %)


LAYOUT_TRIED = 12              # edges with frames the Experiment layout's Reflectivity model is run on (each: four
#                                reductions of one scan and the fits); edges whose frames are absent are passed over


def test_the_experiment_layout_sets_qoff_by_itself_on_the_owners_edges(qapp, monkeypatch):
    """#864 carried over into the Experiment layout (the owner, 2026-12-25: "And do the 864 carryover too"): its
    Reflectivity model, on real edges (one scan each, reduced as the layout reduces it), sets Qoff by itself to what the
    old GUI's way gives on the same curve (the Qres and Qoff joint fit, falling back to the sharp edge fit), makes its
    result with it, and records it in the settings its recipe remakes the result with; where that way gives none, it
    keeps the Qoff in the box. Every edge is held to that, one by one. How many edges get a Qoff at all is the claim of
    test_qoff_and_the_resolution_on_the_owners_edges, over up to 150 edges: here, on 12, one edge whose plateau gives no
    Qoff either way would fail a bound of nine in ten (5 of 6 on the first run, 2026-12-26, with every edge agreeing).
    The run's median is not worked out here (it reduces every edge of a file; test_the_run_median_on_the_owners_runs
    covers it)."""
    from expgui import refl as R
    from lss_core import fresnel, orso, qoff_auto as QA
    from lss_core.experiment import Experiment
    monkeypatch.setattr(R.ReflModel, 'start_run_res', lambda self, st: None)
    qc = fresnel.QC_WATER
    edges = _edges(_spec_files(), qc)
    if not edges:
        pytest.skip('no private reflectivity edges here')
    step = max(1, len(edges) // LAYOUT_TRIED)       # spread over the files: every step-th edge, then the next ones
    order = [e for k in range(step) for e in edges[k::step]]
    exps, refused = {}, collections.Counter()
    tried = set_ = kept = read = 0
    qoffs = []
    for spec, n in order:
        if tried >= LAYOUT_TRIED:
            break
        exp = exps.get(spec) or exps.setdefault(spec, Experiment(spec))
        m = R.ReflModel()
        m.exp, m.spec, m.scans, m.auto_save = exp, spec, [n], False
        m.follow_preferences()
        st = dict(m.settings)
        try:
            first = exp.reflectivity([n], **R.reflectivity_kwargs(st))    # the curve before Qoff: the old GUI's input
            out = m.job(exp, [n], st, **m.job_kwargs())
        except Exception as e:                                            # noqa: BLE001 (counted by its kind)
            refused[_refusal(e)] += 1
            continue
        tried += 1
        m._reduced(out, exp, spec, [n], m.settings_key(st), st)
        assert m.error is None and not isinstance(m.auto, Exception), m.auto
        ref = np.asarray(first.ref, float)
        ok = np.isfinite(ref[:, 1]) & np.isfinite(ref[:, 2]) & (ref[:, 1] > 0) & (ref[:, 2] > 0)
        energy = float(first.energy_kev) if first.energy_kev else 10.0
        joint = fresnel.propose_qoff(ref[ok, 0], ref[ok, 1], ref[ok, 2], qc=qc, method='qres_qoff',
                                     bootstrap=orso.SQZ_BOOTSTRAP, beta=QA.beta_of(qc, energy), energy_kev=energy)
        read += QA.usable(joint.edge_fit)
        if not joint.ok:
            kept += 1
            assert m.settings['qoff'] == 0.0 and m.auto.qoff is None
            continue
        set_ += 1
        qoffs.append(m.settings['qoff'])
        assert m.settings['qoff'] == m.made_settings['qoff'] == round(joint.qoff, 5) + 0.0
        assert np.array_equal(np.asarray(m.result.ref, float)[:, 0], ref[:, 0])        # ref keeps the raw Qz
        assert np.allclose(np.sort(np.asarray(m.result.rrf, float)[:, 0]),            # R/R_F at the raw Qz + Qoff
                           np.sort(ref[:, 0] + m.settings['qoff']))
        again = exp.reflectivity([n], **R.reflectivity_kwargs(m.made_settings))
        assert np.allclose(np.asarray(again.ref, float), np.asarray(m.result.ref, float), rtol=1e-12, atol=0,
                           equal_nan=True)
    q = np.percentile(qoffs, [25, 50, 75]) if qoffs else [np.nan] * 3
    warnings.warn('#864 Experiment layout on the owner\'s edges: %d tried, %d set Qoff by itself (median %+.2e, '
                  'quartiles %+.2e to %+.2e 1/A; it was 0 by default before), %d kept it (no way gave one), %d read '
                  'sigma_Q; not reduced: %s' % (tried, set_, q[1], q[0], q[2], kept, read, dict(refused) or 'none'))
    assert tried, 'no edge could be reduced'
    assert set_, 'no edge got a Qoff: the case is not there'          # each edge agreed with the old GUI's way above
