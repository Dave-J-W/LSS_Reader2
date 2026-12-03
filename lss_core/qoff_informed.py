"""Qoff from the critical edge helped by the rest of the SPEC file (#429, owner 2026-12-03: "stub-out a fancier
edge fit that uses other data from the spec file to help"). A stub: the interface and the plan, nothing fitted.

The plain edge fit (``lss_core.fresnel.propose_qoff(method='edge')``) sees only the reflectivity's own points
near Qc, where Qoff, Qc and the Qz resolution are strongly correlated (+0.9 to +1.0,
docs/studies/qoff/summary.md). Other measurements in the same file constrain the same angle offset:

- the sh scans and half-cuts (the sample height and the direct beam's position at the time of the scans);
- the neighbouring reflectivity series of the same sample (one offset shared, each Qc its own);
- the energy (the wavelength sets Qz from the angles, and the subphase's Qc and absorption);
- the Pilatus frames' specular spot position against the direct beam (an angle measured, not fitted).

``propose(...)`` will combine them as priors on the edge fit's Qoff; until then it raises NotImplementedError and
the window uses the edge fit, saying so."""

NOT_YET = 'the edge fit helped by the SPEC file is not built yet'


def propose(qz, r, sigma, qc, experiment=None, scans=None, **kw):
    """Qoff for the reflectivity (``qz``, ``r``, ``sigma``) at ``qc``, helped by ``experiment``'s other scans
    (``lss_core.experiment.Experiment``) around ``scans``. Not built yet."""
    raise NotImplementedError(NOT_YET)
