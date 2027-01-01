"""File › Preferences… of the Experiment layout (the Preferences gap, 2026-12-24): the old window's dialog
(``prefsdialog.build``), hosted rather than rewritten, as the owner decided on 2026-12-23 ("moved in rather than
rewritten"). Both windows keep their preferences in the one file of ``lss_core.preferences``.

``LayoutPrefs`` is the window the dialog is built on: the preferences, ``setPreference`` and the three methods a row
reads its value from. A change is kept, saved and acted on here, never through ``prefsdialog.set_preference``, whose
hooks are the old window's. Each row of the dialog is in one of three buckets in the layout:

- the layout follows it already (its badges, the ORSO header of File › Export…, the monitor rule,
  the worker processes; Starts in, read at the next start): ``ACTS`` and the badges make a change show at once where
  that is cheap;
- wired here, in ``NOTES`` (the tooltip says when the layout takes it): the patch method and the between-scan step
  when a file opens; the foil prior, the low-background count and saturated points at the next reduction
  (``expgui.refl.ReflModel``); Save every reduction automatically at once (each model's ``auto_save``). At their
  defaults nothing changes: every recipe and number is as before;
- greyed, in ``GREYED``: what the layout does not do yet, what means something in the old GUI only, or what the
  layout sets with a control of its own (the PILATUS3 reading: Monitors and detectors › Pilatus, #918; the calibrated
  foils and their energy range: Absorbers › Foils, #961 batch C). Such a row still applies in the old GUI.
"""
import logging

from lss_core import preferences as prefs_store

log = logging.getLogger(__name__)
NOT_YET = '; the layout does not follow this yet'
OLD_ONLY = '; the old GUI only'
BADGES = '; the old GUI only (the layout follows the badges)'   # 2027-01-01: GISAXS's raw counts are the badges' counts
PILATUS_TAB = '; in the layout, Monitors and detectors › Pilatus sets it'   # the layout's own control (#918)
FOILS_TAB = '; in the layout, Absorbers › Foils sets it'           # the layout's own control (#961 batch C)
FOILS_RANGE = '; in the layout, Absorbers › Foils gives it'
AT_OPEN = '; the layout takes it when a file opens'
AT_REDUCE = '; the layout takes it at the next reduction'
AT_ONCE = '; the layout takes it at once'

# the rows the layout follows already (bucket A): State badges (ExperimentWindow.update_badges), the ORSO header
# (File › Export…), the monitor rule (ExperimentModel.
# follow_monitor_doubt), the worker processes (lss_core.procpool, which the layout's reductions use) and Starts in
# (read at the start, LSS_Reader.start_window: nothing acts at once)
FOLLOWED = ('state_badges', 'orso_owner_name', 'orso_owner_affiliation', 'monitor_doubt',
            'worker_processes', 'start_window')

# the rows the layout shows greyed: key -> the clause its tooltip gains
GREYED = {
    'gisaxs_raw_counts': BADGES,           # 2027-01-01: GISAXS follows both badges, as every page does
    # the layout's own setting is the Absorbers dialog's Foils tick (expgui.divide's calibrated_foils, kept in
    # exp_normalisation, on by default as the layout always was); the row is the old GUI's
    'calibrated_foils': FOILS_TAB,
    'patch_auto_known_ratio': NOT_YET,     # the layout's patch never switches to the known ratio by itself
    'patch_threshold_percent': NOT_YET,
    'ref_patch_output': NOT_YET,           # the layout's patch gives the stitched curve
    'save_asks_note': NOT_YET,             # the layout's Save asks for no note
    'restore_workbook_settings': NOT_YET,
    'ngui': OLD_ONLY,
    'map_display': NOT_YET,                # the layout's maps draw their pixels as they are
    'map_export': NOT_YET,
    'plot_line_weight': NOT_YET,
    'sum_all_legacy_average': NOT_YET,     # the old frame list's Sum All (gap 'frames')
    'repeats_legacy_average': NOT_YET,     # the layout merges no repeated scans
    # the PILATUS3 reading: the layout's own setting is the Pilatus tab's flat field (expgui.divide, kept in
    # exp_normalisation), whose default follows this row through images.FLAT_FIELD_EXACT; the row is the old GUI's
    'pilatus_ff_legacy': PILATUS_TAB,
    'burn_legacy_tab': OLD_ONLY,           # the old burn dialog's Legacy tab
}

# rows with no key greyed with them: the foils' energy range goes with the calibrated foils (Absorbers › Foils says it)
GREYED_NAMES = {'prefFoilRangeLabel': FOILS_RANGE}

# the rows wired in the layout: key -> the clause its tooltip gains (when the layout takes the change)
NOTES = {
    'ref_patch_method': AT_OPEN,
    'patch_between_scans': AT_OPEN,
    'patch_foil_prior': AT_REDUCE,
    'ref_low_background': AT_REDUCE,
    'ref_keep_saturated': AT_REDUCE,
    'auto_save': AT_ONCE,
}


def patch_method(p):
    """The preference 'ref_patch_method', 'joint' or 'legacy' (as the old window's refPatchMethod reads it)."""
    from lss_core import reflectivity
    m = p.get('ref_patch_method', reflectivity.DEFAULT_PATCH_METHOD)
    return m if m in reflectivity.PATCH_METHODS else reflectivity.DEFAULT_PATCH_METHOD


def patch_output(p):
    """The preference 'ref_patch_output' (as the old window's refPatchOutput reads it)."""
    from lss_core import experiment
    o = p.get('ref_patch_output', experiment.DEFAULT_REF_OUTPUT)
    return o if o in experiment.REF_OUTPUTS else experiment.DEFAULT_REF_OUTPUT


def low_background(p):
    """The preference 'ref_low_background' (#448), background counts per box (as the old window's lowBackground reads
    it: a value that is not a number, or below 0, is the default)."""
    from lss_core import errors as errmod
    try:
        v = float(p.get('ref_low_background', errmod.LOW_BACKGROUND))
    except (TypeError, ValueError):
        return errmod.LOW_BACKGROUND
    return v if v >= 0 else errmod.LOW_BACKGROUND


def _worker_processes(window, value):          # #424: the one pool of the program, started or stopped
    from lss_core import procpool
    if value:
        procpool.start(on_ready=lambda state: log.info('worker processes: %s', procpool.describe()))
    else:
        procpool.stop()


def start_worker_processes():
    """The worker processes for the layout opened alone (python -m expgui), as the old window starts them
    (LSS_Reader.start_workers): when the preference is on and no pool runs. Returns the pool's state."""
    from lss_core import procpool
    if prefs_store.load().get('worker_processes', True) and procpool.state() == 'off':
        procpool.start(on_ready=lambda state: log.info('worker processes: %s', procpool.describe()))
    return procpool.state()


def _auto_save(window, value):
    for model in window.models.values():
        model.auto_save = bool(value)


# what the layout does at once when a preference changes in its dialog; the badges follow every change, State
# badges among them (ExperimentWindow.update_badges reads it)
ACTS = {'worker_processes': _worker_processes, 'auto_save': _auto_save}


def is_old_window(w):
    """Whether ``w`` is an old window (MainWindow, or a test's stand-in): a callable ``setPreference`` and a dict
    ``prefs``."""
    return w is not None and callable(getattr(w, 'setPreference', None)) and isinstance(getattr(w, 'prefs', None), dict)


def old_window(window):
    """The old window the layout was opened from (``window.oldWindow``, which MainWindow.showExperimentLayouts gives
    it; never its Qt parent since the fix round of the flip), or None."""
    p = getattr(window, 'oldWindow', None)
    return p if is_old_window(p) else None


def keep(window, key, value):
    """Keep one of the layout's own preferences, which are no row of the dialog (the monitor's model, the series
    selector's tick, File › Export…'s formats): written into the file as it holds the preferences now (``None`` takes
    the key out). Opened from the old window, that window's ``prefs`` take it too: it saves its whole dict at its next
    change, which would otherwise drop it. Returns the save's error, or None."""
    p = prefs_store.load()
    if value is None:
        p.pop(key, None)
    else:
        p[key] = value
    err = prefs_store.save(p)
    owner = old_window(window)
    if owner is not None:
        if value is None:
            owner.prefs.pop(key, None)
        else:
            owner.prefs[key] = value
    return err


class LayoutPrefs:
    """The window ``prefsdialog.build`` is given in the Experiment layout: the preferences (``prefs``), the writes
    its rows call and the reads its rows take their value from, each with the old window's meaning.

    One source of truth (the fix round of 2026-12-24): opened from the old window, ``prefs`` is that window's dict
    and every change goes through its ``setPreference`` (its hooks act on it, it saves its whole dict, which then
    holds the change); opened alone, ``prefs`` is the file as it is now, read at each use."""

    def __init__(self, window):
        self.window = window
        self.owner = old_window(window)
        self.log = log
        self.save_noted = False

    @property
    def prefs(self):
        return self.owner.prefs if self.owner is not None else prefs_store.load()

    def setPreference(self, key, value):
        """Keep ``value`` and act on it in the layout (``ACTS``, then the badges). Opened from the old window: through
        its ``setPreference``, whose hooks then cover the worker processes. Alone: saved into the file as it holds the
        preferences now (another writer may have changed them); a failed save is said, once, as a warning, and
        nothing acts, since the layout reads the file. An unchanged value does nothing."""
        p = self.prefs
        if p.get(key) == value:
            return
        if self.owner is not None:
            import prefsdialog
            self.owner.setPreference(key, value)
            hooked = set(prefsdialog.BEFORE_SAVE) | set(prefsdialog.AFTER_SAVE)
        else:
            p[key] = value
            err = prefs_store.save(p)
            if err:
                if not self.save_noted:
                    self.save_noted = True
                    self.window.say('Preferences could not be saved (%s); the layout reads them from that file, so '
                                    'this change does not hold.' % err, warning=True)
                return
            hooked = set()
        if key in ACTS and key not in hooked:
            ACTS[key](self.window, value)
        self.window.update_badges()

    def setMapPreference(self, key, value):
        """A map row's write (greyed in the layout: the value is only kept)."""
        self.setPreference(key, value)

    def setNgui(self, on):
        """The ngui row's write (greyed in the layout: the value is only kept)."""
        self.setPreference('ngui', bool(on))

    def notify(self, text, title='Warning', level='warning'):
        self.window.say(text, warning=level == 'warning')

    def refPatchMethod(self):
        return patch_method(self.prefs)

    def refPatchOutput(self):
        return patch_output(self.prefs)

    def lowBackground(self):
        return low_background(self.prefs)


def open_dialog(window):
    """File › Preferences…: the dialog on show, raised if it is open, else built afresh on the preferences as they
    are now (the old GUI may have changed them). Returns it."""
    import prefsdialog
    d = getattr(window, 'preferencesDialog', None)
    if d is not None and d.isVisible():
        d.raise_()
        d.activateWindow()
        return d
    if d is not None:
        d.deleteLater()
    window.preferencesHost = LayoutPrefs(window)
    d = window.preferencesDialog = prefsdialog.build(window.preferencesHost, greyed=dict(GREYED, **GREYED_NAMES),
                                                     notes=NOTES, parent=window)
    d.show()
    d.raise_()
    return d
