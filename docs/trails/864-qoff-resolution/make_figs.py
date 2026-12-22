"""The figures of the #864 trail (Qoff and the Qz resolution set by themselves), from public data and calculation only.

    python docs/trails/864-qoff-resolution/make_figs.py        # from the repository root

s01a: NX school scan 6 through the edge, the joint fit and the sharp fit, and the joint fit's residuals.
s02a: an edge smeared by a known resolution, 0.3 % noise, sampled at four positions: each way's Qoff, and R/R_F at
       the edge. (Exactly noiseless edges are flagged ill-conditioned at two positions, a numerical quirk of the
       condition number at zero residual, and fall back to the sharp fit; with noise they never are.)
s03a: the errors before and after #864 on NX school ('before': lss_core/fresnel.py at ef329b11, from git): scan 6
       alone with the budget errors, and the patch of scans 6-9 with the default errors.
"""
import os
import subprocess
import sys
import types

import numpy as np

sys.path.insert(0, os.getcwd())
import matplotlib                                        # noqa: E402
matplotlib.use('Agg')
import matplotlib.pyplot as plt                          # noqa: E402

from lss_core import fresnel as F                        # noqa: E402
from lss_core.experiment import Experiment               # noqa: E402

HERE = os.path.dirname(os.path.abspath(__file__))
NX = 'sample_data/NX_school/2026sep/20260923'
QC = F.QC_WATER
BETA = F.subphase_beta(F.subphase('water'), 10.0)


def _label(fig, text):
    fig.text(0.01, 0.985, text, fontsize=18, fontweight='bold', va='top', ha='left')


def _old_fresnel():
    """lss_core/fresnel.py as it was before #864 (ef329b11), loaded beside the new one."""
    src = subprocess.run(['git', 'show', 'ef329b11:lss_core/fresnel.py'], capture_output=True, text=True,
                         check=True).stdout.replace('from . import procpool', 'from lss_core import procpool')
    mod = types.ModuleType('fresnel_before_864')
    exec(compile(src, 'fresnel_before_864', 'exec'), mod.__dict__)
    return mod


def _nx(scans):
    """One scan alone with the budget errors (as the studies took it), or the patched curve with the default
    errors (as the window makes it)."""
    e = Experiment(NX)
    if len(scans) == 1:
        d = np.asarray(e.reflectivity(scans, errors='budget').per_scan[scans[0]], float)
    else:
        d = np.asarray(e.reflectivity(scans).ref, float)
    return d[:, 0], d[:, 1], d[:, 2]


def s01():
    q, r, s = _nx([6])
    joint = F.fit_edge_resolution(q, r, s, qc=QC, energy_kev=10.0, bootstrap=100)
    sharp = F.propose_qoff(q, r, s, qc=QC, method='edge', bootstrap=0)
    fig, (a, b) = plt.subplots(1, 2, figsize=(11, 4.2))
    _label(fig, 's01a')
    sel = q <= 0.030
    a.errorbar(q[sel], r[sel], s[sel], fmt='o', ms=4, color='k', label='NX school scan 6')
    qq = np.linspace(q[sel].min(), 0.030, 400)
    a.plot(qq, joint.model(qq), color='C0', label='joint fit: Qoff %+.2e, sigma_Q %.0e (at its bound)' % (joint.qoff, joint.sigma_q))
    a.plot(qq, sharp.curve(qq), color='C3', ls='--', label='sharp edge fit: Qoff %+.2e' % sharp.qoff)
    a.set_yscale('log')
    a.set_xlabel('Qz (1/A)')
    a.set_ylabel('R (counts per monitor)')
    a.set_title('s01a1  the edge: no width read (flags: %s)' % ', '.join(joint.flags), fontsize=9)
    a.legend(fontsize=7)
    b.axhline(0, color='0.6', lw=0.8)
    b.plot(joint.points, joint.residuals, 'o-', color='C0')
    b.axvline(QC - joint.qoff, color='0.6', ls=':', label='the edge, Qc - Qoff')
    b.set_xlabel('Qz (1/A)')
    b.set_ylabel('(ln R - model) / sigma(ln R)')
    b.set_title('s01a2  joint fit residuals: chi2/dof %.0f' % joint.chi2_dof, fontsize=9)
    b.legend(fontsize=7)
    fig.tight_layout(rect=(0, 0, 1, 0.93))
    fig.savefig(os.path.join(HERE, 'figs', 's01a-nx-edge.png'), dpi=110)
    plt.close(fig)


def s02():
    true_q, true_s = -1.6e-4, 3.8e-4
    phases = np.linspace(0, 0.00075, 4)
    qs, qj = [], []
    keep = None
    for ph in phases:
        q = np.round(np.arange(0.013 + ph, 0.0601, 0.001), 6)
        r0 = F.fresnel_smeared(q + true_q, QC, true_s, BETA, 10.0)
        s = 0.003 * r0
        r = r0 + np.random.default_rng(1).normal(0, s)       # counting-like noise: exactly noiseless edges trip
        sh = F.propose_qoff(q, r, s, qc=QC, method='edge', bootstrap=0)
        jo = F.propose_qoff(q, r, s, qc=QC, method='qres_qoff', bootstrap=0)
        qs.append(sh.qoff)
        qj.append(jo.qoff)
        if keep is None and ph > 0:
            keep = (q, r, sh, jo)
    fig, (a, b) = plt.subplots(1, 2, figsize=(11, 4.2))
    _label(fig, 's02a')
    a.axhline(true_q, color='k', lw=1, label='the truth, -1.6e-4')
    a.plot(phases, qs, 's--', color='C3', label='sharp edge fit (before #864)')
    a.plot(phases, qj, 'o-', color='C0', label='Qres and Qoff joint fit (#864)')
    a.set_xlabel('where the points fall: the first point - 0.013 (1/A)')
    a.set_ylabel('Qoff (1/A)')
    a.set_title('s02a1  Qoff by sampling position (steps of 0.001, sigma_Q 3.8e-4)', fontsize=9)
    a.legend(fontsize=7)
    q, r, sh, jo = keep
    near = (q > QC - 0.004) & (q < QC + 0.008)
    top = np.max(r[q < QC - 0.002])
    sm = dict(sigma_q=jo.edge_fit.sigma_q, beta=jo.edge_fit.beta, energy_kev=10.0)
    for y, lab, st in ((r / F.rf_of(q + sh.qoff, QC), "sharp fit's Qoff, sharp R_F (today until #864)", 's--'),
                       (r / F.rf_of(q + jo.qoff, QC), 'true Qoff, sharp R_F', '^:'),
                       (r / F.rf_of(q + jo.qoff, QC, sm), "true Qoff, R_F with resolution ('R_F with resolution')", 'o-')):
        b.plot(q[near], y[near] / top, st, label=lab)
    b.axhline(1, color='0.6', lw=0.8)
    b.set_xlabel('Qz (1/A)')
    b.set_ylabel('R/R_F (plateau = 1)')
    b.set_title('s02a2  R/R_F at the edge, the points 0.00025 along', fontsize=9)
    b.legend(fontsize=7)
    fig.tight_layout(rect=(0, 0, 1, 0.93))
    fig.savefig(os.path.join(HERE, 'figs', 's02a-sampling.png'), dpi=110)
    plt.close(fig)


def s03():
    old = _old_fresnel()
    rows = []
    for name, scans in (('scan 6', [6]), ('scans 6-9', [6, 7, 8, 9])):
        q, r, s = _nx(scans)
        jo, jn = (m.fit_edge_resolution(q, r, s, qc=QC, energy_kev=10.0, bootstrap=100) for m in (old, F))
        po, pn = (m.propose_qoff(q, r, s, qc=QC, method='edge', bootstrap=50) for m in (old, F))
        rows.append((name, jo.qoff_err, jn.qoff_err, po.sigma, pn.sigma, jn.chi2_dof))
    fig, ax = plt.subplots(figsize=(8.5, 4.2))
    _label(fig, 's03a')
    x = np.arange(len(rows))
    w = 0.2
    ax.bar(x - 1.5 * w, [r_[1] for r_ in rows], w, color='C3', alpha=0.5, label='joint fit, before (x sqrt(chi2/dof))')
    ax.bar(x - 0.5 * w, [r_[2] for r_ in rows], w, color='C3', label='joint fit, after')
    ax.bar(x + 0.5 * w, [r_[3] for r_ in rows], w, color='C0', alpha=0.5, label='sharp fit, before (redraws x robust scale)')
    ax.bar(x + 1.5 * w, [r_[4] for r_ in rows], w, color='C0', label='sharp fit, after')
    ax.set_yscale('log')
    ax.set_xticks(x)
    ax.set_xticklabels(['%s (chi2/dof %.0f)' % (r_[0], r_[5]) for r_ in rows])
    ax.set_ylabel('error of Qoff (1/A)')
    ax.axhline(7.8e-5, color='k', ls=':', lw=1, label='spread between series of a run, 7.8e-5 (the sidecar keeps the larger)')
    ax.set_title('s03a1  NX school: the Qoff errors before and after #864', fontsize=9)
    ax.legend(fontsize=7)
    fig.tight_layout(rect=(0, 0, 1, 0.93))
    fig.savefig(os.path.join(HERE, 'figs', 's03a-errors.png'), dpi=110)
    plt.close(fig)
    return rows


if __name__ == '__main__':
    s01()
    s02()
    for row in s03():
        print('%s: joint %.2e -> %.2e, sharp %.2e -> %.2e, chi2/dof %.0f' % row)
