"""#864 (owner, 2026-12-21: "get q offset as best as we can, along with the resolution of q, don't scale by any bogus
factors, and do these things without user input"): Qoff set by itself by the edge fit with resolution
(``fresnel.propose_qoff(method='joint')``), on the owner's real reflectivity edges. Private data, not in the
repository (AGENTS.md rule 16); skipped where they are absent. The SPEC files are found at run time under
``private_data.bu()`` and ``private_data.private()``. Nothing here names them or their scans, and the summary the
test leaves (one warning, for the PC runner's log) holds derived numbers only.

The edges are the first scan of every reflectivity series that crosses the critical edge (from below 0.875 Qc to
above 1.2 Qc at water's Qc: the edge-width studies' selection, docs/studies/qz_resolution), up to ``CAP`` of them
spread evenly over the files. On them:

- no fit raises, and nine edges in ten or more get a Qoff, the joint fit's or, where it reads no width, the
  sharp edge fit's (a scan with an empty plateau gets none either way);
- no error is widened by the misfit: the joint fit's error is the bootstrap's spread over the counting errors;
- the joint fit reads a width on most edges (the studies: about 86 % of the 0.04 mm edges), with a median angle
  spread σ_Q/(4π/λ) in the beamline's range (the studies: 37 µrad; the runs' medians 28–53 µrad);
- its Qoff lies above the sharp fit's by a median within the studies' range (+0.94e-4 Å⁻¹ per edge, quartiles
  +0.33e-4 to +1.66e-4, docs/studies/qoff_resolution_real §4);
- and R/R_F divided by R_F smeared by that width ('R_F with resolution') is smoother through the edge, at the joint
  fit's Qoff, than with the sharp R_F, on most of those edges."""
import os
import warnings

import numpy as np
import pytest

import private_data

pytestmark = [pytest.mark.private, pytest.mark.slow]

CAP = 60                       # edges fitted at most (each: one scan reduced, two fits)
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
    exps, rows, raised = {}, [], 0
    for spec, n in pick:
        try:
            exp = exps.get(spec) or exps.setdefault(spec, Experiment(spec))
            lam = exp.scans[n].parameters.get('Wavelength')
            energy = float(absorbers.energy_kev(lam)) if isinstance(lam, (int, float)) and lam > 0 else 10.0
            beta = F.subphase_beta(water, energy)
            d = np.asarray(exp.reflectivity([n], errors='budget').per_scan[n], float)
            q, r, s = d[:, 0], d[:, 1], d[:, 2]
            joint = F.propose_qoff(q, r, s, qc=qc, method='joint', bootstrap=20, beta=beta, energy_kev=energy)
            sharp = F.propose_qoff(q, r, s, qc=qc, method='edge', bootstrap=0)
        except Exception:          # noqa: BLE001 (counted, and failed below: a fit must not raise)
            raised += 1
            continue
        row = dict(ok=joint.ok, method=joint.method, energy=energy)
        if joint.method == 'joint':
            f = joint.edge_fit
            smear = dict(sigma_q=f.sigma_q, beta=f.beta, energy_kev=f.energy_kev)
            row.update(sigma_q=f.sigma_q, alpha=f.sigma_alpha_urad, delta=joint.qoff - sharp.qoff if sharp.ok else np.nan,
                       unscaled=joint.sigma == f.qoff_err_counting,
                       smoother=_roughness(q, r, joint.qoff, lambda x: F.rf_of(x, qc, smear))
                       < _roughness(q, r, joint.qoff, lambda x: F.rf_of(x, qc)))
        rows.append(row)
    joints = [x for x in rows if x['method'] == 'joint']
    sig = np.array([x['sigma_q'] for x in joints])
    alpha = np.array([x['alpha'] for x in joints])
    delta = np.array([x['delta'] for x in joints if np.isfinite(x['delta'])])
    smoother = sum(bool(x['smoother']) for x in joints)
    q25 = lambda v, p: float(np.percentile(v, p)) if len(v) else np.nan
    warnings.warn(
        '#864 summary: %d files, %d edges found, %d fitted (%d raised); every edge set: %d; joint fit read a width on '
        '%d (%.0f %%); energies %s keV; sigma_Q median %.2e (quartiles %.2e to %.2e) 1/A; angle spread median %.0f '
        'urad (quartiles %.0f to %.0f); joint minus sharp Qoff median %+.2e (quartiles %+.2e to %+.2e) 1/A; '
        'R/R_F smoother with the smeared R_F on %d of %d'
        % (len(files), len(edges), len(rows), raised, sum(bool(x['ok']) for x in rows), len(joints),
           100.0 * len(joints) / max(len(rows), 1), sorted({round(x['energy'], 1) for x in rows}),
           q25(sig, 50), q25(sig, 25), q25(sig, 75), q25(alpha, 50), q25(alpha, 25), q25(alpha, 75),
           q25(delta, 50), q25(delta, 25), q25(delta, 75), smoother, len(joints)), UserWarning)
    assert raised == 0
    assert sum(bool(x['ok']) for x in rows) >= 0.9 * len(rows)          # a Qoff on nine edges in ten
    assert all(x['unscaled'] for x in joints)                           # no error widened by the misfit
    assert len(joints) >= 0.7 * len(rows)                              # a width read on most edges
    assert 25 < q25(alpha, 50) < 60                                    # the beamline's angle spread (studies: 37)
    assert 1e-5 < q25(delta, 50) < 3e-4                                # the sharp fit reads the width as offset
    assert smoother >= 0.6 * len(joints)                               # 'R_F with resolution' smooths the edge
