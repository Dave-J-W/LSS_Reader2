"""The words of the MCA preset panel (views/mcapresetpanel.py, #636: the spec of the MCA fit options as presets): its
choices and its short tooltips, kept apart so that the panel's file holds its logic. Rule 9: labels and tooltips short;
the why is in the Addendum (docs/manual/addendum.md), at the entry each tooltip below names.

Each ``*_TIP`` is ``(short sentence, entry key)``, for ``addendumtip.tip(widget, *TIP)``. The panel's shape, background,
sensitivity, window, fixed FWHM, range and centres fields are built by views.fitfields, whose MCA_ENTRIES has theirs."""

MCA_ESCAPE_TEXT = (('strip', 'strip (Reed\'s fraction)'), ('auto', 'auto (fitted where it matters)'), ('fit', 'fitted'),
                   ('none', 'none'))
MCA_WIDTH_TEXT = (('auto', 'auto (detector for one spectrum, the sum for a series)'), ('detector', 'from the detector'),
                  ('sum', 'from the sum'))
HELD_TEXT = ((True, 'held: fitted on the sums, then held at each point'), (False, 'free at each point'))
CUSTOM_TERMS = 'custom terms'
FALLBACK = 'The rate blur is fitted without: no count rates yet'
NO_DETECTOR = 'none: no rate law, or a law file'
TITLE = 'Fit options'

COMBO_TIP = ('A preset holds every choice of the MCA fit: the sum fit, and the line and background of the '
             'per-element fits.', 'mca.preset-choose')
SAVE_TIP = ('Keep the options as they are now as a preset of your own, under a name you give.', 'mca.preset-save')
DELETE_TIP = ('Delete the preset of your own that is chosen, after asking.', 'mca.preset-delete')
# the group titles: a click folds or unfolds the group
SUM_GROUP_TIP = ('How Fit lines fits the sum of the selected spectra and each spectrum; click the title to fold it.',
                 'mca.fit-sum-group')
LINE_GROUP_TIP = ('The line model of each element\'s fits; click the title to fold the group.',
                  'mca.preset-line-group')
BACKGROUND_GROUP_TIP = ('Where each element\'s fit gets its background; click the title to fold the group.',
                        'mca.preset-background-group')
THIS_GROUP_TIP = ('What this fit is of: the range and the line, which come from the scan; click the title to fold it.',
                  'mca.fit-this')

WIDTH_TIP = ('Where the line width comes from: the detector, the sum of the spectra, or automatic.', 'mca.fit-width')
NOISE_TIP = ('The detector\'s electronic noise as a FWHM, in keV.', 'mca.fit-noise')
ESCAPE_TIP = ('How the Si K escape peaks are treated: stripped, fitted or left alone.', 'mca.fit-escape')

# the controls built from the presets' paths (views.mcapresetpanel._add): path -> (short, key). A term tick's path is
# '<path>.<term>', a bound's '<path>.lo' or '.hi'
PRESET_TIPS = {
    'line.tail.on': ('Fits a low-side tail on each line, from charge lost in the detector.', 'mca.preset-tail-on'),
    'line.tail.held': ('Whether the tail is fitted once on the sums and held, or free at each point.',
                       'mca.preset-tail-held'),
    'line.step.on': ('Fits a step under each line, from photons absorbed in the detector\'s front layer.',
                     'mca.preset-step-on'),
    'line.step.held': ('Whether the step is fitted once on the sums and held, or free at each point.',
                       'mca.preset-step-held'),
    'line.pull_centre_ev': ('A soft pull of the line\'s centre toward the sum\'s, in eV; 0 is no pull.',
                            'mca.preset-pull-centre'),
    'line.pull_fwhm_ev': ('A soft pull of the line\'s FWHM toward the sum\'s, in eV; 0 is no pull.',
                          'mca.preset-pull-fwhm'),
    'line.fwhm_bounds_kev.lo': ('The lower bound of the line\'s FWHM, in the tab\'s units.', 'mca.preset-bounds-lo'),
    'line.fwhm_bounds_kev.hi': ('The upper bound of the line\'s FWHM, in the tab\'s units.', 'mca.preset-bounds-hi'),
    'background.source': ('own: a polynomial of its own; scale: the sum fit\'s, scaled; held: the sum fit\'s, held.',
                          'mca.preset-source'),
    'background.scatter.on': ('Holds the elastic and Compton scatter peaks under each line.',
                              'mca.preset-scatter-on'),
    'background.scatter.elastic': ('Holds the elastic scatter peak under each line.', 'mca.preset-scatter-elastic'),
    'background.scatter.compton': ('Holds the Compton scatter peak under each line.', 'mca.preset-scatter-compton'),
    'background.scatter.rate_blur': ('Blurs the held scatter by a count-rate law.', 'mca.preset-scatter-rate-blur'),
    'background.scatter.detector': ('The detector whose count-rate law blurs the scatter.', 'mca.preset-detector'),
    'background.scatter.other_lines': ('family: the other lines of the element\'s family held with the scatter; none: '
                                       'left to the fit.', 'mca.preset-scatter-other-lines'),
}
SUM_TERMS_TIP = {t: ('The polynomial\'s %s term in the sum fit\'s background.' % t, 'mca.preset-sum-terms-' + t)
                 for t in ('constant', 'slope', 'curvature', 'cubic')}
BACKGROUND_TERMS_TIP = {t: ('The polynomial\'s %s term in each element\'s background.' % t,
                            'mca.preset-background-terms-' + t) for t in ('constant', 'slope', 'curvature', 'cubic')}

# the rate blur's law, in words, on the rate blur's tick and the fallback label (live: what the preset names)
NO_LAW = 'No rate law ships yet.'
LAW_FILE = ('The rate law named: the file %s (kept with the preset; not used until input count rates reach the fit '
            'from the window).')
LAW_DETECTOR = ("The rate law: the detector %s's (shipped; not used until input count rates reach the fit from the "
                "window).")
# the fallback label's tooltip: what Fit lines leaves out of the preset now (live), then the pointer
FALLBACK_TIP = 'Fit lines leaves out: %s.'
FALLBACK_KEY = 'mca.preset-fallback'

# ---- #719: the six built-in presets' item tooltips (fitcore's BUILT_IN_TIPS are its own words, read by other code, so
# they stay; the views show one short sentence and the pointer to the entry that holds fitcore's text) ----
BUILT_IN_SHORT = {
    'gauss': ('Rung 1 of the ladder of line models: Gaussian peaks on a plain background, no tail, step or held '
              'scatter.', 'mca.preset-built-in-gauss'),
    'gauss-step': ('Rung 2: a Gaussian with a step on its low side, fitted on the series\' sums and held at each '
                   'point.', 'mca.preset-built-in-gauss-step'),
    'tail': ('Rung 3, the Hypermet shape: a Gaussian core with a low-side tail and a step, fitted on the sums and '
             'held at each point.', 'mca.preset-built-in-tail'),
    'gauss-scatter': ('Rungs 1 and 4: a Gaussian on a straight background with the elastic and Compton scatter held '
                      'under it.', 'mca.preset-built-in-gauss-scatter'),
    'tail-scatter': ('Rungs 3 and 4, the default: the tail shape with the scatter held under it.',
                     'mca.preset-built-in-tail-scatter'),
    'tail-scatter-rate': ('Rungs 3 and 5: the tail shape and held scatter, the scatter blurred by the detector\'s '
                          'count-rate law.', 'mca.preset-built-in-tail-scatter-rate'),
}


def built_in_tip(pid):
    """The item tooltip of the built-in preset ``pid``: its short sentence and the pointer to its entry."""
    from views import addendumtip
    short, key = BUILT_IN_SHORT[pid]
    return addendumtip.text(short, key)


def item_tip(tip):
    """The item tooltip for a Compare presets choice's ``tip`` (``lss_core.mcacompare.Choice.tip``): a built-in's is
    fitcore's text, shown as the short sentence with its pointer; a preset of the user's keeps its own note. A built-in
    is known by its text (Choice carries no id): a user's note equal to a built-in's text word for word would show the
    built-in's short sentence, which says the same (save_user copies no note today)."""
    from lss_core import mcapresets
    for pid, text in mcapresets.BUILT_IN_TIPS.items():
        if tip == text and pid in BUILT_IN_SHORT:
            return built_in_tip(pid)
    return tip

# ---- #421: the pile-up correction (the detector's setting, not a preset's) ----
PILEUP_TEXT = 'on'
PILEUP_AUTO = 'Automatic'
PILEUP_TIP = ('Corrects every fitted line for pile-up at high count rates.', 'mca.pileup')
PILEUP_AUTO_TIP = ('Back to the default: on for the seven-element Xspress3X\'s files, off for any other detector\'s.',
                   'mca.pileup-auto')
PILEUP_TAU_TIP = ('tau, the loss per event, in us; type one for a detector whose tau is not measured.',
                  'mca.pileup-tau')
PILEUP_SIGMA_TIP = ('The error of tau, in us; it goes into _flu_pileup.txt, not into the error bars.',
                    'mca.pileup-sigma')
# the per-scan tau check (#421, the owner's answer of 2026-12-16): one label in each window, the same words
SCAN_TAU_TIP = ("This scan's own tau, read from its elements' lines: a check, not the correction.",
                'mca.pileup-scan-tau')
SCAN_TAU_FLAGGED_STYLE = 'color: #a00000; font-weight: bold;'     # as the layout marks a value to look at


def show_scan_tau(label, scan_tau):
    """Show ``scan_tau`` (``lss_core.pileup.ScanTau``) on ``label``: its one line of words (``ScanTau.text``, the one
    source of both windows' words), drawn in red where it is flagged; None: nothing, the label hidden."""
    if scan_tau is None:
        label.setText('')
        label.setStyleSheet('')
        label.setVisible(False)
        return
    label.setText(scan_tau.text)
    label.setStyleSheet(SCAN_TAU_FLAGGED_STYLE if scan_tau.flagged else '')
    label.setProperty('flagged', bool(scan_tau.flagged))
    label.setVisible(True)
