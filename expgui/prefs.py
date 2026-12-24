"""File › Preferences… of the Experiment layout (the Preferences gap, 2026-12-24): the old window's dialog
(``prefsdialog.build``), hosted rather than rewritten, as the owner decided on 2026-12-23 ("moved in rather than
rewritten"). Both windows keep their preferences in the one file of ``lss_core.preferences``.

``LayoutPrefs`` is the window the dialog is built on: the preferences, ``setPreference`` and the three methods a row
reads its value from. A change is kept, saved and acted on here, never through ``prefsdialog.set_preference``, whose
hooks are the old window's. Each row of the dialog is in one of three buckets in the layout:

- the layout follows it already (its badges, GISAXS raw counts, the ORSO header of File › Export…, the monitor rule,
  the worker processes): ``ACTS`` and the badges make a change show at once where that is cheap;
- wired here, in ``NOTES`` (the tooltip says when the layout takes it): the patch method and the between-scan step
  when a file opens; the foil prior, the low-background count and saturated points at the next reduction
  (``expgui.refl.ReflModel``); Save every reduction automatically at once (each model's ``auto_save``). At their
  defaults nothing changes: every recipe and number is as before;
- greyed, in ``GREYED``: what the layout does not do yet, or what means something in the old GUI only. Such a row
  still applies in the old GUI.
"""
import logging

from lss_core import preferences as prefs_store

log = logging.getLogger(__name__)
NOT_YET = '; the layout does not follow this yet'
OLD_ONLY = '; the old GUI only'
AT_OPEN = '; the layout takes it when a file opens'
AT_REDUCE = '; the layout takes it at the next reduction'

# the rows the layout follows already (bucket A): State badges (ExperimentWindow.update_badges), GISAXS raw counts
# (GISAXSModel.follow_preference), the ORSO header (File › Export…), the monitor rule (ExperimentModel.
# follow_monitor_doubt) and the worker processes (lss_core.procpool, which the layout's reductions use)
FOLLOWED = ('state_badges', 'gisaxs_raw_counts', 'orso_owner_name', 'orso_owner_affiliation', 'monitor_doubt',
            'worker_processes')

# the rows the layout shows greyed: key -> the clause its tooltip gains
GREYED = {
    'calibrated_foils': NOT_YET,           # the layout's reductions take the calibrated foils (absorber_model)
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
    'pilatus_ff_legacy': NOT_YET,
    'burn_legacy_tab': OLD_ONLY,           # the old burn dialog's Legacy tab
}

# the rows wired in the layout: key -> the clause its tooltip gains (when the layout takes the change)
NOTES = {
    'ref_patch_method': AT_OPEN,
    'patch_between_scans': AT_OPEN,
    'patch_foil_prior': AT_REDUCE,
    'ref_low_background': AT_REDUCE,
    'ref_keep_saturated': AT_REDUCE,
    'auto_save': AT_REDUCE,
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


def _gisaxs_raw(window, value):
    model = window.models.get('gisaxs')
    if model is not None:
        model.follow_preference()


def _worker_processes(window, value):          # #424: the one pool of the program, started or stopped
    from lss_core import procpool
    if value:
        procpool.start(on_ready=lambda state: log.info('worker processes: %s', procpool.describe()))
    else:
        procpool.stop()


def _auto_save(window, value):
    for model in window.models.values():
        model.auto_save = bool(value)


# what the layout does at once when a preference changes in its dialog; the badges follow every change, State
# badges among them (ExperimentWindow.update_badges reads it)
ACTS = {'gisaxs_raw_counts': _gisaxs_raw, 'worker_processes': _worker_processes, 'auto_save': _auto_save}


class LayoutPrefs:
    """The window ``prefsdialog.build`` is given in the Experiment layout: the preferences (``prefs``), the writes
    its rows call and the reads its rows take their value from, each with the old window's meaning."""

    def __init__(self, window):
        self.window = window
        self.prefs = prefs_store.load()
        self.log = log
        self.save_noted = False

    def setPreference(self, key, value):
        """Keep ``value``, save it with the preferences as the file holds them now (another window may have changed
        them), and act on it in the layout (``ACTS``). An unchanged value does nothing; a failed save is said once,
        as a warning."""
        if self.prefs.get(key) == value:
            return
        self.prefs = prefs_store.load()
        self.prefs[key] = value
        err = prefs_store.save(self.prefs)
        if err and not self.save_noted:
            self.save_noted = True
            self.window.say('Preferences could not be saved (%s); the layout reads them from that file, so this '
                            'change is not followed.' % err, warning=True)
        if key in ACTS:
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
    d = window.preferencesDialog = prefsdialog.build(window.preferencesHost, greyed=GREYED, notes=NOTES,
                                                     parent=window)
    d.show()
    d.raise_()
    return d
