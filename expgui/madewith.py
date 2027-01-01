"""How a run that File › Export… writes was made, recorded in its provenance sidecar (#961 row 2).

The black-box audit of #961 (the owner, 2027-01-01: "We must make the reduction less black-boxed in all cases") found
that an exported run could be neither explained nor remade from its own files: its ``<stem>.provenance.json`` held
the settings and the factors per frame, spectrum or point, not the call that made the result, the error model or the
monitor rule. ``complete`` adds the three to the page's ``lss_core.prereduce.Provenance`` before
``ExperimentWindow.provenance_beside`` writes it:

- ``recipe``: the recipe of the result **as made** (with the settings it was made with,
  ``ExperimentModel.save_settings``, never newer ones on show, as batch A of #961 made the labels do): its ``text`` as
  the Script pane shows it (``script_head`` and the recipes) and its ``calls``, each reduction's structured form as
  ``lss_core.live.parse`` reads it (None for one it cannot read);
- ``error_model``: the model that made the error column, by name and terms (``prereduce.error_record``: the budget
  model's monitor, counting scale, Reflectivity's low-background count and X); {'name': 'none', 'why': ...} where the
  reductions take none (Alignment's curves);
- ``monitor_rule``: whether the reduction took the rule (the experiments that take it: ``monitorrule.TAKEN_BY``; the
  legacy patch never does); where it did, the rule's settings as the reduction took them (its report's) and what it
  left out, each point with the test that left it out, or the result's notes where that is all it says (EXAFS).

A page says how its run was made with ``export_made()`` (``base.ExportsOnShow``; by default ``of_model``, the
model's): a dict of ``what`` (the experiment's name), ``recipes``, ``settings``, ``errors`` (an ``ErrorModel``, None
where none is taken), ``takes_rule``, ``rule_why`` (why not) and ``core`` (the core result whose provenance is
written: its monitor rule's report and notes). Nothing here changes a number or a data file.

A figure File › Export… writes carries its title, the provenance sentence of the run it shows and the program with
its version in the file's own metadata (#961 row 12, ``figure_metadata``).
"""
import dataclasses
import logging
import os
from types import SimpleNamespace

from lss_core import prereduce

log = logging.getLogger(__name__)
# the lines the Script pane puts above a result's recipe, so that it runs as copied in the SPEC file's folder
SCRIPT_HEAD = 'from lss_core.experiment import Experiment\nexp = Experiment(%r)\n\n'
WORDS = {'recipe': 'recipe', 'error_model': 'error model', 'monitor_rule': 'monitor rule'}


def script_head(spec):
    """``SCRIPT_HEAD`` for the SPEC file ``spec`` (its name only; 'the SPEC file' without one)."""
    return SCRIPT_HEAD % os.path.basename(spec or 'the SPEC file')


def recipes_of(model):
    """The recipes of the model's result as made, one per reduction, in the Script pane's order: its items' as a save
    writes them (``save_items`` of ``save_settings``, as ``ExperimentModel.script_text`` joins them), else the Script
    pane's text as one (Reflectivity's ``script_line``); [] with no result."""
    if getattr(model, 'result', None) is None:
        return []
    items = model.save_items(model.save_settings())
    out = list(dict.fromkeys(it.get('recipe') for _k, it in items if it.get('recipe')))
    if not out:
        text = model.script_text()
        out = [text] if text else []
    return out


def of_model(model):
    """How the model's result on show was made (``ExportsOnShow.export_made``'s default): its recipes as made, the
    settings it was made with, the error model they give (``expgui.errors.model_of``, the reductions' default where
    they give none; None for a model whose reductions take none, ``ERRORS``), whether its reductions take the monitor
    rule (``MONITOR_DOUBT``) and the result itself; {} with no result."""
    from lss_core import errors as errmod
    from . import errors as errpane
    from . import layout as L
    if getattr(model, 'result', None) is None:
        return {}
    st = dict(model.save_settings() or {})
    what = L.EXP_NAME.get(model.NAME, model.NAME)
    return dict(what=what, recipes=recipes_of(model), settings=st,
                errors=(errpane.model_of(st) or errmod.DEFAULT) if model.ERRORS else None,
                errors_why='' if model.ERRORS else '%s takes no error model' % what,
                takes_rule=bool(model.MONITOR_DOUBT), core=model.result)


def call_of(recipe):
    """A recipe's structured form as ``lss_core.live.parse`` reads it, as JSON keeps it: the reduction's ``method``,
    its ``args`` and ``kwargs``, and what follows it where there is any (a cut's fit, a GID cut, merges); None where the
    recipe cannot be read."""
    from lss_core import live
    try:
        c = live.parse(recipe)
    except (ValueError, TypeError, SyntaxError):        # live.RecipeError is a ValueError
        return None
    d = {'method': c.method, 'args': c.args, 'kwargs': c.kwargs}
    for k in ('merges', 'fitted', 'fit', 'summed_label', 'lines', 'gid_cut'):
        v = getattr(c, k)
        if v:
            d[k] = v
    return prereduce.as_json(d)


def recipe_record(recipes, spec=''):
    """{'text': the recipes as the Script pane shows them, 'calls': each one's ``call_of``}."""
    text = '\n'.join(recipes)
    return {'text': script_head(spec) + text if text else '', 'calls': [call_of(r) for r in recipes]}


def errors_record(made):
    """The error model of ``made`` (``export_made``) as the provenance keeps it (``prereduce.error_record``), or
    {'name': 'none', 'why': ...} where its reductions take none."""
    m = made.get('errors')
    if m is None:
        return {'name': 'none', 'why': made.get('errors_why') or '%s takes no error model' % made.get('what', 'it')}
    return prereduce.error_record(m)


def rule_record(made):
    """The monitor rule of ``made`` (``export_made``) as the provenance keeps it: 'taken' False and why where the
    reduction does not take it; else 'applied', the settings as the reduction took them (its report's, the whole
    rule) and what it left out ('left_out': each point's scan, point and test; None where the result does not say
    point by point) with the rule's 'notes'; 'applied' False, with the settings it was given, where the result holds
    no report of the rule."""
    from lss_core import monitordoubt as md
    from . import monitorrule
    if not made.get('takes_rule'):
        return {'taken': False, 'why': made.get('rule_why') or '%s does not take the monitor rule; %s take it'
                % (made.get('what', 'it'), monitorrule.TAKEN_BY)}
    core = made.get('core')
    rep = getattr(core, 'doubt', None)
    if isinstance(rep, md.Report):
        why = rep.reasons()
        return {'taken': True, 'applied': True, 'settings': prereduce.as_json(rep.settings.as_dict()),
                'left_out': [{'scan': prereduce.as_json(s), 'point': prereduce.as_json(p), 'why': str(why[(s, p)])}
                             for s, p in rep.left_out()],
                'notes': [str(n) for n in rep.notes()]}
    if isinstance(rep, dict) and rep:             # EXAFS: each scan's judgement, cut at the result's level
        s = (getattr(core, 'settings', None) or md.SETTINGS).as_dict()
        if getattr(core, 'level', None) is not None:
            s['level'] = core.level
        s['drift_cut'] = getattr(core, 'drift_cut', None)
        base = list(getattr(core, 'notes_base', None) or [])
        return {'taken': True, 'applied': True, 'settings': prereduce.as_json(s), 'left_out': None,
                'notes': [str(n) for n in getattr(core, 'notes', None) or () if n not in base]}
    given = (made.get('settings') or {}).get('monitor_doubt')
    return {'taken': True, 'applied': False, 'settings': prereduce.as_json(given),
            'why': 'its result holds no report of the rule: it was made without it'}


def _named(prov, name):
    """``prov`` (and its parts) with the error model's ``name`` where it recorded none."""
    parts = tuple(_named(p, name) for p in prov.parts)
    return dataclasses.replace(prov, errors=prov.errors or name, parts=parts)


def complete(page, prov, part=(), spec=''):
    """``prov``, the provenance of the run ``page`` writes (its write-out ``part``), with what it lacks of how the run
    was made (``page.export_made(*part)``): the recipe (``recipe_record``, ``spec`` the SPEC file), the error model
    (``errors_record``; its name also where ``prov`` and its parts recorded none) and the monitor rule
    (``rule_record``). A record already there is kept; one that cannot be made is left out, and a note says so (all
    three where the page cannot say how its run was made: the sidecar is still written)."""
    get = getattr(page, 'export_made', None)
    try:
        made = get(*part) if callable(get) else None
    except Exception as e:                     # noqa: BLE001 (the sidecar is written as before, and says so)
        log.exception('Export: how the run was made could not be had')
        return dataclasses.replace(prov, notes=tuple(prov.notes) + ('how it was made could not be recorded: %s' % e,))
    if not made:
        return prov
    notes, new = list(prov.notes), {}
    for key, says, make in (('recipe', 'recipes', lambda: recipe_record(made.get('recipes') or [], spec)),
                            ('error_model', 'errors', lambda: errors_record(made)),
                            ('monitor_rule', 'takes_rule', lambda: rule_record(made))):
        if getattr(prov, key) is not None or says not in made:   # kept; or not said by the page: left unrecorded
            continue
        try:
            new[key] = make()
        except Exception as e:                 # noqa: BLE001 (the sidecar is written all the same, and says so)
            log.exception('Export: the %s of the run could not be recorded', WORDS[key])
            notes.append('the %s could not be recorded: %s' % (WORDS[key], e))
    out = dataclasses.replace(prov, notes=tuple(notes), **new)
    name = (out.error_model or {}).get('name')
    return _named(out, name) if name in ('budget', 'legacy') else out


def program():
    """'LSS_Reader 2.1.8 (32c0f328 (2027-01-01 10:00))': the reader and its version, with the commit where it can be
    told (``lss_core.buildinfo``, as a provenance sidecar's producer)."""
    import lss_core
    from lss_core import buildinfo
    commit = buildinfo.describe()
    return 'LSS_Reader %s%s' % (lss_core.__version__, ' (%s)' % commit if commit else '')


# each figure format's keys for the title, the sentence and the program (Matplotlib's savefig metadata): PNG takes
# free text keys (these are its standard ones), PDF only its info dictionary, SVG only Dublin Core
FIGURE_KEYS = {'png': ('Title', 'Description', 'Software'), 'pdf': ('Title', 'Subject', 'Creator'),
               'svg': ('Title', 'Description', 'Creator')}


def figure_metadata(ext, title='', sentence='', by=None):
    """Matplotlib's ``savefig(metadata=)`` for a figure written as ``ext`` (#961 row 12): its ``title``, the
    provenance ``sentence`` of the run it shows (``Provenance.describe``) and the program with its version (``by``,
    default ``program()``), each under the format's own key (``FIGURE_KEYS``), those empty left out; None for a
    format not in ``FIGURE_KEYS``, which then keeps Matplotlib's own."""
    keys = FIGURE_KEYS.get(str(ext).lower())
    if keys is None:
        return None
    return {k: v for k, v in zip(keys, (title, sentence, program() if by is None else by)) if v}


def of_run(what, run):
    """How a Dynamics run on show was made, as far as the run itself says (#961 rows 2 and 8): its own recipe where it
    keeps one (a track's). Its error model and the monitor rule are not said, so ``complete`` leaves them unrecorded
    rather than record the Reduce page's. {} with no run."""
    if run is None:
        return {}
    rec = getattr(run, 'recipe', None)
    return dict(what=what, recipes=[rec]) if rec else {'what': what}


def complete_saved(model, prov):
    """``prov`` completed for the result ``model`` saves, as File › Export… completes the run on show (``complete``,
    with the model's ``how_made()`` and its SPEC file), so that a saved result's sidecar is the one written on show
    (#961 rows 2 and 6). None for None; ``prov`` as it is where the model cannot say how its result was made."""
    if prov is None:
        return None
    get = getattr(model, 'how_made', None)
    if not callable(get):
        return prov
    return complete(SimpleNamespace(export_made=get), prov, (), spec_of(model))


def completed_run(what, run, prov, spec=''):
    """``prov`` completed as File › Export… completes a Dynamics run on show (``complete`` with ``of_run(what, run)``),
    for the run a Dynamics page saves (#961 rows 2, 6 and 8), so that its saved sidecar is the one written on show.
    The run is the one being saved, which the page may not show yet. None for None."""
    if prov is None:
        return None
    return complete(SimpleNamespace(export_made=lambda: of_run(what, run)), prov, (), spec)


def spec_of(model):
    """The SPEC file of ``model``'s experiment, which a recipe's head names; '' with none."""
    return getattr(getattr(model, 'exp', None), 'specfile', '') or ''
