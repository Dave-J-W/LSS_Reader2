"""Qoff and the Qz resolution set by themselves at the edge (LSS_Reader2 #429 and #864), for the Experiment layout.

The owner, 2026-12-21, on #864 (the fitted Qz resolution beside Qoff): "get q offset as best as we can, along with the
resolution of q, don't scale by any bogus factors, and do these things without user input". After each reflectivity
the Qres and Qoff joint fit (``fresnel.propose_qoff(method='qres_qoff')``) reads Qoff and the Qz resolution sigma_Q
together at the edge. Where it can't separate a width from the offset it falls back to the sharp edge fit, and the
way (``MODES``) chooses what sets Qoff:

- 'qres_qoff' (the default): the joint fit's Qoff;
- 'edge', 'smooth': the sharp edge fit's, or the roughness fit's;
- 'informed': not built yet (``lss_core.qoff_informed``), so the sharp edge fit's, and the message says so;
- 'manual': none; the Qoff typed stays.

A Qoff typed since the last one set by itself also stays, unless the way was just chosen (``force``). No error is
widened by the misfit: chi2/dof is said beside it. 'R_F with resolution' (off by default) divides R/R_F by R_F
smeared by the fitted sigma_Q (``smear``). The old GUI's Reflectivity tab makes the same steps in its own code
(``reftab.refAutoProposeQoff``); the old GUI takes fixes only (#795), so it is left as it is.
"""
from dataclasses import dataclass

import numpy as np

MODES = (('qres_qoff', 'Qres and Qoff joint fit'), ('edge', 'Edge fit, sharp'), ('smooth', 'Roughness'),
         ('informed', 'Edge fit + SPEC file (not yet)'), ('manual', 'Manual'))
WHAT = {'qres_qoff': 'Qres and Qoff joint fit', 'edge': 'sharp edge fit', 'smooth': 'roughness'}
DEFAULT_MODE = 'qres_qoff'
TYPED_TOL = 5e-7        # a Qoff within this of the last one set by itself is that one (the box shows 1e-5)
MIN_POINTS = 5          # fewer points: no fit, Qoff kept


def mode_of(mode):
    """``mode`` where it is a way of ``MODES``, else the default."""
    return mode if mode in dict(MODES) else DEFAULT_MODE


def usable(fit):
    """The joint fit's sigma_Q can be shown and used: fitted, finite, above 0, and not flagged as not separable
    from the offset (``fresnel.QRES_QOFF_REFUSED_BY``)."""
    from . import fresnel
    return (fit is not None and bool(getattr(fit, 'ok', False)) and np.isfinite(getattr(fit, 'sigma_q', np.nan))
            and fit.sigma_q > 0 and not any(f in fresnel.QRES_QOFF_REFUSED_BY for f in fit.flags))


def beta_of(qc, energy_kev):
    """The absorption of the subphase whose Qc is ``qc`` (``fresnel.SUBPHASES``, else water's) at ``energy_kev``;
    None outside the absorption table (the joint fit then takes water's)."""
    from . import fresnel
    sub = next((s for s in fresnel.SUBPHASES if abs(s.qc - qc) < 5e-6), fresnel.subphase('water'))
    try:
        return fresnel.subphase_beta(sub, energy_kev)
    except ValueError:
        return None


def smear(fit):
    """{sigma_q, beta, energy_kev} of the joint fit ``fit`` where its sigma_Q is ``usable``, else None: the
    parameters of the smeared R_F (``Experiment.reflectivity``'s ``rf_smear``)."""
    if not usable(fit):
        return None
    return dict(sigma_q=float(fit.sigma_q), beta=float(fit.beta), energy_kev=float(fit.energy_kev))


@dataclass
class AutoQoff:
    """What ``decide`` found for a reflectivity. ``joint``: the joint fit's proposal (``fresnel.Proposal``; its
    ``edge_fit`` the fit of Qoff and sigma_Q), or None where no fit was made; ``proposal``: the way's (the joint's
    under 'qres_qoff' and 'manual'); ``qoff``: the Qoff it sets, rounded as the box shows it, or None where Qoff is
    kept; ``kept``: why it was kept ('manual', 'typed', 'few points', or the proposal's note); ``note``: what the
    message adds under 'informed'."""
    mode: str
    joint: object = None
    proposal: object = None
    qoff: float = None
    kept: str = ''
    note: str = ''

    @property
    def fit(self):
        return getattr(self.joint, 'edge_fit', None)

    def message(self):
        """The line Messages gets: the Qoff set by itself, its counting error, chi2/dof, the way and sigma_Q (or why
        none); or why Qoff was kept, with sigma_Q where it was read."""
        from . import fresnel
        fit = self.fit
        if usable(fit):
            res = 'the Qz resolution sigma_Q %.2e +/- %.1e 1/A (FWHM %.2e, %.0f urad)' % (
                fit.sigma_q, fit.sigma_q_err, fit.fwhm, fit.sigma_alpha_urad)
        elif fit is not None and getattr(fit, 'ok', False):
            res = ('no sigma_Q: the Qres and Qoff joint fit found no width it could separate from the offset (%s)'
                   % ', '.join(f for f in fit.flags if f in fresnel.QRES_QOFF_REFUSED_BY))
        else:
            res = 'no sigma_Q: %s' % (getattr(fit, 'note', '') or 'the Qres and Qoff joint fit was not made')
        p = self.proposal
        if self.qoff is None:
            why = {'manual': 'Manual is chosen', 'typed': 'it was typed', 'few points': 'too few points'}.get(
                self.kept, self.kept or 'no way gave one')
            return 'Qoff kept (%s); %s.' % (why, res)
        err = (' +/- %.1e' % p.sigma) if p.sigma == p.sigma and p.sigma else ''
        chi = (', chi2/dof %.1f' % p.chi2_dof) if p.chi2_dof is not None and np.isfinite(p.chi2_dof) else ''
        return ('Qoff %+.5f%s 1/A from the %s%s%s, set by itself; %s. The box beside Qoff chooses another way, or '
                'Manual.' % (self.qoff, err, WHAT.get(p.method, p.method), chi, self.note, res))


def propose(q, r, e, qc, mode, energy_kev=10.0, beta=None, bootstrap=None):
    """(the joint fit's proposal, the way's proposal) for raw Qz ``q`` (before any Qoff), R ``r`` and its sigma
    ``e``, as the old GUI's Reflectivity tab makes them: the joint fit always (sigma_Q is shown whatever sets Qoff),
    the way's own fit beside it ('informed': the sharp edge fit). ``bootstrap``: the joint fit's (default
    ``orso.SQZ_BOOTSTRAP``, as the old GUI's)."""
    from . import fresnel, orso
    joint = fresnel.propose_qoff(q, r, e, qc=qc, method='qres_qoff',
                                 bootstrap=orso.SQZ_BOOTSTRAP if bootstrap is None else bootstrap, beta=beta,
                                 energy_kev=energy_kev)
    method = 'edge' if mode == 'informed' else mode
    if method in ('qres_qoff', 'manual'):
        return joint, joint
    return joint, fresnel.propose_qoff(q, r, e, qc=qc, method=method, bootstrap=50 if method == 'edge' else 0)


def decide(q, r, e, qc, mode, qoff_now, qoff_auto=None, force=False, energy_kev=10.0, beta=None, bootstrap=None):
    """The Qoff a reflectivity takes by itself (module docs): ``q``, ``r``, ``e`` its raw Qz, R and sigma;
    ``qoff_now`` the Qoff in the box, ``qoff_auto`` the last one set by itself (None: none yet); ``force``: the way
    was just chosen, so a typed Qoff gives way. Returns an ``AutoQoff``."""
    from . import qoff_informed
    mode = mode_of(mode)
    q, r, e = (np.asarray(a, float) for a in (q, r, e))
    if len(q) < MIN_POINTS:
        return AutoQoff(mode, kept='few points')
    joint, prop = propose(q, r, e, qc, mode, energy_kev, beta, bootstrap)
    note = ' (%s; the sharp edge fit is used)' % qoff_informed.NOT_YET if mode == 'informed' else ''
    if mode == 'manual':
        return AutoQoff(mode, joint, prop, kept='manual')
    typed = (qoff_now is not None and qoff_now != 0.0 and
             (qoff_auto is None or abs(qoff_now - qoff_auto) > TYPED_TOL))
    if typed and not force:
        return AutoQoff(mode, joint, prop, kept='typed', note=note)
    if not getattr(prop, 'ok', False):
        return AutoQoff(mode, joint, prop, kept=getattr(prop, 'note', '') or 'not fitted', note=note)
    return AutoQoff(mode, joint, prop, qoff=round(float(prop.qoff), 5) + 0.0, note=note)
