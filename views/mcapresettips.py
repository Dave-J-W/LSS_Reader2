"""The words of the MCA fit presets in the views (#636: the spec of the MCA fit options as presets): the built-ins' item
tooltips, the rate law in words, the per-scan pile-up check's label, and the Fit options' choices the window still
re-exports. Rule 9: labels and tooltips short; the why is in the Addendum (docs/manual/addendum.md), at the entry each
tooltip below names.

The Fit options panel these words were made for (views/mcapresetpanel.py) went in #738 Task 5b: the MCA tab's Fit setup
sub-tab (views/fitsetup.py), built from the presets' rows, holds every control it held, and the words only the panel
used went with it. Each ``*_TIP`` is ``(short sentence, entry key)``, for ``addendumtip.tip(widget, *TIP)``."""

# the Fit options' choices with their words (#636); mainwindow re-exports them, as it did when the panel held them
MCA_ESCAPE_TEXT = (('strip', 'strip (Reed\'s fraction)'), ('auto', 'auto (fitted where it matters)'), ('fit', 'fitted'),
                   ('none', 'none'))
MCA_WIDTH_TEXT = (('auto', 'auto (detector for one spectrum, the sum for a series)'), ('detector', 'from the detector'),
                  ('sum', 'from the sum'))

# the rate blur's law, in words, after the rate blur row's tooltip in the Fit setup sub-tab (live: what the preset names)
NO_LAW = 'No rate law ships yet.'
LAW_FILE = ('The rate law named: the file %s (kept with the preset; not used until input count rates reach the fit '
            'from the window).')
LAW_DETECTOR = ("The rate law: the detector %s's (shipped; not used until input count rates reach the fit from the "
                "window).")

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
