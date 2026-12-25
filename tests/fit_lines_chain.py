"""Fit lines' own chain as ``fluorescence.fit_line_series`` ran it before LSS_Reader2 #739 step 9b, kept
here as the reference the engine is held to: ``tests/test_line_test.py``'s gate (rung 0 is this chain at
every point, to the bit) and the checks that Fit lines' numbers did not move when it went through the engine.
Since 9b the reader's ``fit_line_series`` is the engine's rung 0 (``elements.fit_lines_options``); this
copy is not called by the reader. It calls Fit lines' own pieces in fitcore through their module, as the old
code looked them up, so it follows them, and a test's monkeypatch on one reaches it too.
"""
import dataclasses

import numpy as np

from lss_core.fitcore import peaks
from lss_core.fitcore import fluorescence as _fl
from lss_core.fitcore._deps import ensure


def _median_beam(beam_kev):
    """The one beam energy the engine's line test takes (``elements._run_beam``): the value, or the median of the
    finite ones; None where there is none."""
    if beam_kev is None:
        return None
    b = np.asarray(beam_kev, float).ravel()
    b = b[np.isfinite(b)]
    return None if not len(b) else float(np.median(b))


def fit_line_series_before_9b(data, options, poisson=True, detector_width=None, noise_kev=0.12,
                              strip_escapes=True, credible=True, limits_when_refused=True, progress=None,
                              fallback=True, noise_set=None, family=None, beam_kev=None, width_from_run=True,
                              measured_noise=None, on_fit=None, on_xeray=None, escape_scale=1.0, target=None,
                              **law):
    """``fluorescence.fit_line_series`` before #739 step 9b (module docs): its arguments and its result.
    ``law`` (#739, width law C): ``_fallback_fits``' law inputs (``n_elements``, ``rates_mcps``,
    ``series_rate_mcps``), handed to it as they are; none given, this is the chain as it ran."""
    prog = ensure(progress)
    prog.start(100, 'Fitting lines')
    n_spectra = len(data)
    x = np.asarray(data[0], float)[:, 0]
    step = float(np.median(np.abs(np.diff(x))))
    centre = options.centres[0] if options.centres else None
    xr = []
    with prog.stage(55, n_spectra, 'XeRay fits') as sp:
        for k, d in enumerate(data):
            xr.append(_fl.xeray_fit(x, d[:, 1], d[:, 2], options.x_range, centre))
            if on_xeray is not None:
                on_xeray(k, xr[-1])
            sp.step()
    data = [np.asarray(d, float) for d in data]
    given = abs(float(noise_kev) - _fl.NOISE_KEV_DEFAULT) > 1e-12
    if noise_set is None:
        noise_set = given
    noise_measured, noise_source = None, 'set' if noise_set else 'given' if given else 'default'
    if width_from_run and beam_kev and not noise_set:      # #459: the detector's width measured from the run
        noise_measured = measured_noise if measured_noise is not None else \
            _fl.measure_run_noise(x, data, beam_kev, options, family or target)
        if noise_measured['used']:
            noise_kev, noise_source = noise_measured['noise_kev'], 'run'
    box = options.x_range
    options, edges = _fl.edge_options(options, family, beam_kev, noise_kev)     # #365: the family's lines at the edge
    mode = _fl.escape_mode(strip_escapes)
    escape = None
    if mode in ('auto', 'fit') and centre is not None and options.x_range:
        tot = np.column_stack([x, np.sum([d[:, 1] for d in data], axis=0),
                               np.sqrt(np.sum([d[:, 2] ** 2 for d in data], axis=0))])
        escape = _fl.fit_escape(tot, centre, _fl.detector_fwhm(centre, noise_kev), options.x_range, force=mode == 'fit')
    templates, scale = None, 0.0
    if escape is not None and escape['used']:
        fdata = data
        templates, scale = [_fl.escape_template(d, escape['shift']) for d in data], escape['scale']
    elif mode == 'none':
        fdata = list(data)
    else:                                             # 'strip', or 'auto' where the escape needs no fit
        fdata = [_fl.strip_escape(d, escape_scale) for d in data]
    o, width_at = options, None
    # #739, width law C: the law's level and the series' rate where the law is handed in; none: the noise, no rate
    law_level = _fl.held_level(noise_kev, noise_source, law.get('n_elements'), law.get('series_rate_mcps'))[0]
    law_rate = law.get('series_rate_mcps') or 0.0
    if detector_width is None:                        # #334: the detector's width for one spectrum
        detector_width = len(data) == 1
    if detector_width:                                # (a series under law C is Fit lines' width from the sum: C0)
        found = [f.centre for f in xr if f.ok]
        width_at = centre if centre is not None else (float(np.median(found)) if found else None)
        if width_at is not None:
            o = dataclasses.replace(o, fwhm=_fl.detector_fwhm(width_at, law_level, rate_mcps=law_rate))
    if options.x_range and not o.window and (centre is not None or o.n_peaks == 1):   # #407: the window is the box
        lo, hi = min(options.x_range), max(options.x_range)
        o = dataclasses.replace(o, window=max(abs(centre - lo), abs(hi - centre)) if centre is not None else hi - lo)
    prog.step(5)                                      # the escape
    with prog.stage(30, text='Line fits') as sp:
        ref, each = peaks.fit_series(x, [d[:, 1] for d in fdata], [d[:, 2] for d in fdata], o,
                                     weights='poisson' if poisson else 'data', templates=templates,
                                     template_scale=scale, progress=sp, on_fit=on_fit)
    j = peaks.line_index(ref, o.centres) if each else None
    refused, limits, why_fallback, found_at, fallback_kind, delta_chi2 = '', [], '', None, '', None
    match, named, options_plain, why_plain = None, [], options, ''     # card s127 (7): the fallback without them
    if credible and each and j is not None:
        refused = _fl.credible_line(ref, j, centre, law_level, rate_mcps=law_rate)
        # #762 (the owner's choice of 2026-12-24, card s126): another element's line or the scatter, refused with no
        # found_at; the engine's line test calls the same function on the same sum, beam and family
        match = None if refused else _fl.other_element_match(ref, j, centre, data, _median_beam(beam_kev), law_level,
                                                             family or target, rate_mcps=law_rate)
        other = match['words'] if match else ''
        if other:                                     # the owner's choice of 2026-12-24: the fallback fits that
            refused = why_plain = other               # element's lines beside the asked one ("Fit the other line too")
            options_plain = options
            options, named = _fl.other_lines_options(options, match, law_level, law_rate)
            refused += _fl.other_lines_words(match, named)
        elif not refused and not o.fwhm and centre is not None and options.x_range:
            fw = _fl.detector_fwhm(centre, law_level, rate_mcps=law_rate)
            delta_chi2 = _fl.line_delta_chi2(x, fdata, templates, scale, ref, j, at=(centre, fw))
            if not delta_chi2 > _fl.LINE_DELTA_CHI2:  # the owner's rule (#441, #446)
                refused = _fl.line_test_refusal(ref, j, fw, delta_chi2, centre)
        if refused:                                   # the sum's shape is not the element's line (#259)
            if not other:                             # kept for the fallback where the fit at the asked energy fails
                found_at = float(ref.peaks[j].centre)
            ref, each, j = dataclasses.replace(ref, ok=False, message=refused), [], None
    asked = centre is not None and bool(options.x_range)
    if asked and not each and not _fl._in_box(centre, box, noise_kev):
        asked = False                                 # #407 review: no fallback, no limits (they would read 0 ± 0)
        refused = _fl.OUTSIDE_BOX % (centre, min(box), max(box))
        ref = dataclasses.replace(ref, ok=False, message=refused)
    limit_weight = 10
    if not each and fallback and asked:               # #407: never refuse; the line at the detector's width
        why = refused or ('no line in the sum (%s)' % ref.message if getattr(ref, 'message', '') else
                          'no line in the sum')
        with prog.stage(5, text='Fallback fits') as sp:
            got = _fl._fallback_fits(x, fdata, templates, options, centre, noise_kev, poisson, why, sp,
                                 found_at=found_at, noise_set=noise_set, measured=noise_measured, on_fit=on_fit,
                                 **law)
            if named:                                 # card s127 (7): the named lines only where they lower the BIC
                got0 = _fl._fallback_fits(x, fdata, templates, options_plain, centre, noise_kev, poisson, why_plain,
                                          sp, found_at=found_at, noise_set=noise_set, measured=noise_measured,
                                          on_fit=on_fit, **law)
                keep, more = _fl.other_lines_kept(None if isinstance(got, str) else got[0],
                                                  None if isinstance(got0, str) else got0[0], match, named)
                if not keep:
                    got, options = _fl.plain_fallback(got, got0, why_plain, more), options_plain
                    why = why_plain + more
        limit_weight = 5
        if isinstance(got, str):                      # no fallback number either: say why
            refused = '%s; %s' % (why, got)
            ref = dataclasses.replace(ref, ok=False, message=refused)
        else:
            ref, each, j, o, why_fallback, width_at, fallback_kind = got
            refused = ''
    if not each and not refused:                      # no number: say why (#407 review)
        refused = 'no line in the sum (%s)' % ref.message if getattr(ref, 'message', '') else 'no line in the sum'
    if (not each or why_fallback) and limits_when_refused and asked:     # refused, fallen back, or no line found
        with prog.stage(limit_weight, text='Limits') as sp:
            limits = _fl.line_limits(data, centre, _fl.detector_fwhm(centre, noise_kev), box,
                                 escape if escape is not None and escape['used'] else None, progress=sp,
                                 escape_scale=escape_scale)
    width_err = None
    if each and j is not None and not why_fallback and not o.fwhm:    # #420: the sum's width, fitted, has an error
        width_err = _fl.width_errors(x, fdata, templates, scale, o, ref, j, poisson)
    elif each and j is not None and noise_source == 'run' and width_at is not None and (why_fallback or detector_width):
        # #459: the line read at the detector's width measured from the run: that width's own error
        sw = _fl.measured_fwhm_err(width_at, noise_measured)     # #799 item 2: its error holds measure_noise's scale
        r = dataclasses.replace(ref, peaks=[dataclasses.replace(q, fwhm_err=sw) if k == j else q
                                            for k, q in enumerate(ref.peaks)])
        width_err = _fl.width_errors(x, fdata, templates, scale, o, r, j, poisson)
    prog.finish()
    return dict(xeray=xr, ref=ref, each=each, j=j, step=step, options=o, width_at=width_at, refused=refused,
                fallback=why_fallback, fallback_kind=fallback_kind, escape=escape, escape_mode=mode, limits=limits,
                escape_scale=float(escape_scale) if mode in ('strip', 'auto') else 1.0,
                width_err=width_err, edge_lines=edges, delta_chi2=delta_chi2,
                noise=dict(kev=float(noise_kev), source=noise_source, measured=noise_measured))
