"""ORSO reflectivity files (``<name>.ort``; F25, issue #148).

The owner, 2026-11-27: Export writes the ORSO file beside ``_ref.txt`` and
``_rrf.txt`` when "+ ORSO" is ticked, and it is ticked by default; its
columns are Qz, R, sR and sQz; the owner's name and affiliation come from
Preferences and the sample's name from the series macro
(``docs/notes/2026-11-27-orso-export.md``).

The file follows the ORSO text format, version 1.2 (``orsopy``, the format's
reference implementation, writes and reads it; https://www.reflectometry.org/
and https://orsopy.readthedocs.io/). Its YAML header records:

- ``data_source``: the owner, the experiment (beamline, facility, probe
  x-ray, the date of the first scan), the sample's name, and the measurement
  (incident-angle range from the Qz range and the wavelength, the wavelength,
  the SPEC file and its scans);
- ``reduction``: the software and its version, the time, the corrections
  applied in words, and ``call``, the lss_core script that reproduces the
  curve;
- ``columns``: Qz (1/angstrom), R, sR (one standard deviation of R, the error
  model in use, as in ``_ref.txt``), and sQz (the Qz resolution, one
  standard deviation) when it is known.

**sQz from the curve's own critical edge** (``sqz='edge'``; the owner,
2026-11-28, #168: "From each curve's edge fit"). ``edge_sqz`` fits Qoff and
σ_Q together at the edge (``fresnel.fit_edge_resolution``: the subphase's
Fresnel curve with absorption, smeared by a Gaussian of σ_Q, over 0.6 Qc to
0.030 Å⁻¹) and writes that σ_Q on every row: one number per curve. Constant
in Qz because the angular divergence it measures gives δQ = (4π/λ) cos α δα,
and cos α > 0.997 up to Qz 0.7 Å⁻¹ at 10 keV; the wavelength spread's part,
Qz δλ/λ, which grows with Qz, is not in it (the header says so; with
1.4 × 10⁻⁴ FWHM it is a tenth of a typical σ_Q at Qz 0.7). The header's wavelength
carries that spread as its error (``DLAMBDA_OVER_LAMBDA_FWHM``, an estimate; #290), so a
fitter can add it. Where the
fit is flagged (σ_Q at its bound, too few points on a side of the edge,
ill-conditioned) or fails, the file has no sQz column and the header says
why. σ_Q on a real edge is fragile: it rests on the few points beside the
edge, and the assumed edge shape moves it by up to a third (#162), so the
header gives the fit's χ²/dof and error beside it.

R and sR are written as in ``_ref.txt``; the legacy text files do not change.
"""
import datetime
import math
import platform

import numpy as np

INSTRUMENT = '15-ID-C ChemMatCARS liquid surface spectrometer'
FACILITY = 'Advanced Photon Source'
SQZ_REFUSED_BY = ('sigma_q at its bound', 'few points below the edge', 'few points above the edge', 'ill-conditioned')
SQZ_BOOTSTRAP = 100      # replicates for σ_Q's error in the header (under a second)
# The monochromator's relative bandwidth, written as the wavelength's error in the header (#290). The owner,
# 2026-12-01 (docs/notes/2026-12-01-dlambda-over-lambda-estimate.md): 1.4e-4 FWHM, an ESTIMATE (Si(111)'s
# intrinsic bandwidth from memory; not measured at ChemMatCARS, no energy or crystal dependence assumed). Kept as
# the FWHM given: a σ would assume a Gaussian line, and Si(111)'s is not one.
DLAMBDA_OVER_LAMBDA_FWHM = 1.4e-4
DLAMBDA_COMMENT = ('estimate, not measured: the Si(111) monochromator\'s intrinsic relative bandwidth, '
                   'dlambda/lambda = 1.4e-4 FWHM, taken as independent of energy (the owner, 2026-12-01)')


def available():
    """True when orsopy can be imported (it is in requirements.txt)."""
    try:
        import orsopy  # noqa: F401
        return True
    except ImportError:
        return False


def incident_angles(qz, wavelength):
    """(min, max) incident angle in degrees for Qz values (1/Å) at ``wavelength`` (Å): α = asin(Qz λ / 4π)."""
    q = np.asarray(qz, float)
    q = q[np.isfinite(q)]
    s = np.clip(q * float(wavelength) / (4 * math.pi), -1, 1)
    a = np.degrees(np.arcsin(s))
    return float(np.min(a)), float(np.max(a))


def wavelength_value(wavelength):
    """The header's wavelength (Å) with its spread: error_value λ·dλ/λ (FWHM, ``DLAMBDA_OVER_LAMBDA_FWHM``),
    error_type 'resolution', marked as an estimate (#290). Readers that need it (Refl1D reads
    ``wavelength.error.error_value``, #280) find it; the sQz column does not include it."""
    from orsopy import fileio as fo
    from orsopy.fileio.base import ErrorValue
    lam = float(wavelength)
    return fo.Value(lam, 'angstrom', error=ErrorValue(float('%.4g' % (lam * DLAMBDA_OVER_LAMBDA_FWHM)),
                                                    error_type='resolution',
                                                    value_is='FWHM', comment=DLAMBDA_COMMENT))


def header(data, spec_file, scans, wavelength, start_date=None, owner_name='', owner_affiliation='',
           sample_name='', corrections=(), call='', version='', comment=None):
    """The ORSO header (orsopy.fileio.Orso) of a reflectivity curve. ``data``: (N, 3) Qz, R, sR, or (N, 4)
    with sQz; ``spec_file``: its path (its base name and the scans go in data_files); ``wavelength``: Å;
    ``start_date``: datetime of the first scan (None: unknown, the file's own time is used)."""
    from orsopy import fileio as fo
    d = np.asarray(data, float)
    owner = fo.Person(name=str(owner_name or ''), affiliation=str(owner_affiliation or ''))
    when = start_date or datetime.datetime.now()
    import os
    base = os.path.basename(str(spec_file or ''))
    scans = [int(s) for s in scans]
    title = '%s, scans %s' % (base, ', '.join(str(s) for s in scans)) if base else 'reflectivity'
    lo, hi = incident_angles(d[:, 0], wavelength)
    source = fo.DataSource(
        owner=owner,
        experiment=fo.Experiment(title=title, instrument=INSTRUMENT, start_date=when, probe='x-ray',
                                 facility=FACILITY),
        sample=fo.Sample(name=str(sample_name or '')),
        measurement=fo.Measurement(
            instrument_settings=fo.InstrumentSettings(
                incident_angle=fo.ValueRange(round(lo, 6), round(hi, 6), 'deg'),
                wavelength=wavelength_value(wavelength)),
            data_files=[fo.File(file=base or str(spec_file), comment='scans %s' % ', '.join(str(s) for s in scans))],
            scheme='angle-dispersive'))
    reduction = fo.Reduction(
        software=fo.Software(name='LSS_Reader', version=str(version or ''), platform=platform.system()),
        timestamp=datetime.datetime.now(), creator=owner,
        corrections=[str(c) for c in corrections] or None, call=str(call) if call else None)
    columns = [fo.Column('Qz', '1/angstrom'), fo.Column('R'),
               fo.ErrorColumn('R', error_type='uncertainty', value_is='sigma')]
    if d.shape[1] >= 4:
        columns.append(fo.ErrorColumn('Qz', error_type='resolution', value_is='sigma'))
    return fo.Orso(data_source=source, reduction=reduction, columns=columns, comment=comment)


def edge_sqz(data, qc=None, energy_kev=10.0, beta=None, bootstrap=SQZ_BOOTSTRAP, seed=0):
    """sQz of a reflectivity curve from its critical edge: ``(sigma_q, text)``
    with σ_Q in Å⁻¹ from ``fresnel.fit_edge_resolution`` on ``data``'s
    columns Qz, R, sR (any scale of R), or ``(None, text)`` when the fit is
    not made or is flagged (``SQZ_REFUSED_BY``). ``qc``: the subphase's
    critical Qz (None: water's); ``beta``: its absorption at ``energy_kev``
    (None: water's). ``text`` says how σ_Q was found, or why there is none."""
    from lss_core import fresnel
    d = np.asarray(data, float)
    qc = fresnel.QC_WATER if qc is None else float(qc)
    try:
        f = fresnel.fit_edge_resolution(d[:, 0], d[:, 1], d[:, 2], qc=qc, beta=beta, energy_kev=energy_kev,
                                        bootstrap=bootstrap, seed=seed)
    except (ValueError, np.linalg.LinAlgError) as err:
        return None, 'No sQz column: the edge fit failed (%s).' % err
    if not f.ok:
        return None, 'No sQz column: %s.' % f.note
    bad = [x for x in f.flags if x in SQZ_REFUSED_BY]
    if bad or not (np.isfinite(f.sigma_q) and f.sigma_q > 0):
        return None, ('No sQz column: the edge fit is flagged (%s): %s.'
                      % (', '.join(bad) or 'sigma_q not positive', f.note))
    err = (' ± %.1e' % f.sigma_q_err) if np.isfinite(f.sigma_q_err) else ''
    return f.sigma_q, ('sQz is the Qz resolution fitted at this curve\'s critical edge (lss_core.fresnel.'
                       'fit_edge_resolution): sigma_Q %.3e%s 1/angstrom, chi2/dof %.2f, %d points %.4g-%.4g at '
                       'Qc %.5f, beta %.2e, %.2f keV%s. One value for the curve: the angular divergence it '
                       'measures gives a constant sigma_Q in Qz; the wavelength spread\'s part (Qz dlambda/lambda) '
                       'is not included.' % (f.sigma_q, err, f.chi2_dof, f.n_points, f.points[0], f.points[-1],
                                             qc, f.beta, f.energy_kev,
                                             ('; flags: ' + ', '.join(f.flags)) if f.flags else ''))


ROW_BAND_QZ_TOL = 5e-5     # a frame's Qz and a curve row's: the same point (as the window's marks match them)


def row_band_column(qz, row_band):
    """#506: each curve row's largest share of a band along the 1M's row among the frames at its Qz
    (``row_band``: (scan, point, qz, share) of every 1M frame, ``ReflectivityResult.row_band``); NaN where no frame
    is at that Qz."""
    q = np.asarray(qz, float)
    out = np.full(len(q), np.nan)
    for _, _, fq, share in row_band or ():
        if not np.isfinite(share):
            continue
        k = np.nonzero(np.abs(q - float(fq)) < ROW_BAND_QZ_TOL)[0]
        out[k] = np.where(np.isnan(out[k]), share, np.maximum(out[k], share))
    return out


def write_ort(path, data, spec_file, scans, wavelength, sqz=None, qc=None, beta=None, row_band=None, **kw):
    """Write ``path`` (.ort): the header (``header``; its keywords) and the columns Qz R sR [sQz]. ``sqz``:
    None, sQz from ``data``'s fourth column when it has one with finite values; 'edge', σ_Q from the curve's
    own critical edge (``edge_sqz`` at ``qc`` and ``beta``, the energy from ``wavelength``), or no sQz
    column with the reason in the header where that fit is flagged; a number, that σ_Q on every row.

    ``row_band`` (#506; owner, 2026-12-07: flag it only): the 1M frames' shares of a band along the row
    (``ReflectivityResult.row_band``). The header's comment lists the rows at
    ``reflectivity.ROW_BAND_WARN`` or more, and with an sQz column a fifth column ``row_band`` gives every
    row's share (``row_band_column``). ORSO's fourth column is sQz, so there is no fifth column without one.
    R is as measured. Returns the path."""
    from orsopy import fileio as fo
    d = np.asarray(data, float)
    if d.ndim != 2 or d.shape[1] < 3:
        raise ValueError('ORSO export: the data need columns Qz, R, sR')
    if sqz is None:
        has_dq = d.shape[1] >= 4 and np.all(np.isfinite(d[:, 3]))
        d = d[:, :4] if has_dq else d[:, :3]
        comment = None if has_dq else 'No Qz resolution is recorded by this reduction, so there is no sQz column.'
    else:
        if isinstance(sqz, str):
            if sqz != 'edge':
                raise ValueError("ORSO export: sqz is None, 'edge' or a number")
            from lss_core import absorbers
            sigma, comment = edge_sqz(d, qc=qc, energy_kev=absorbers.energy_kev(float(wavelength)), beta=beta)
        else:
            sigma, comment = float(sqz), None
            if not (math.isfinite(sigma) and sigma > 0):
                raise ValueError('ORSO export: sQz must be a positive number')
        d = d[:, :3] if sigma is None else np.column_stack([d[:, :3], np.full(len(d), sigma)])
    extra = None
    if row_band:
        from . import reflectivity as refl
        share = row_band_column(d[:, 0], row_band)
        hit = np.nonzero(share >= refl.ROW_BAND_WARN)[0]
        said = ('%d row%s of this curve (Qz %s) hold%s a 1M frame whose signal box is %d %% or more a band along '
                "the beam's row, which the background boxes across the row leave in: kept as measured, flagged "
                '(#506).' % (len(hit), 's' if len(hit) != 1 else '', ', '.join('%.4f' % d[k, 0] for k in hit),
                             '' if len(hit) != 1 else 's', round(100 * refl.ROW_BAND_WARN))) if len(hit) else None
        if said:
            comment = said if not comment else comment + ' ' + said
        if d.shape[1] >= 4:
            extra = share
    info = header(d, spec_file, scans, wavelength, comment=comment, **kw)
    if extra is not None:
        info.columns.append(fo.Column('row_band', comment="the share of the 1M signal box a band along the beam's "
                                      'row accounts for, the largest of the frames at this Qz (#506); NaN: no 1M '
                                      'frame'))
        d = np.column_stack([d, extra])
    fo.save_orso([fo.OrsoDataset(info, d)], path)
    return path
