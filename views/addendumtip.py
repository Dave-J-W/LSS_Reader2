"""A control's short tooltip and its pointer into the manual's Addendum (the spec of 2026-12-14: one sentence or less
on the control, the explanation in its entry, F1 opens it). One place for the pointer's form."""
import logging
import os

from lss_core import addendum

SEP = '\n\n'
ACTION_TIP = 'The explanations behind the tooltips, with the glossary; F1 over a control opens its entry.'
log = logging.getLogger(__name__)


def text(short, key, more=None):
    """``short`` and the pointer to the entry ``key``: the tooltip text, for a place ``tip`` cannot reach (a list
    item's tooltip role), where F1 cannot open the entry but the pointer still names it.

    A key with no entry raises KeyError under pytest (the spec: an unknown key raises in tests); otherwise it is
    logged and the short text stays."""
    book = addendum.cached()
    e = book.entries.get(key)
    if e is None:
        if os.environ.get('PYTEST_CURRENT_TEST'):
            raise KeyError('Addendum: no entry %r for the tooltip %r' % (key, short))
        log.warning('Addendum: no entry %r for the tooltip %r', key, short)
        return short
    return short + SEP + (more or addendum.pointer(e, book))


def tip(target, short, key, more=None):
    """``target`` (a QWidget or QAction) shows ``short`` and a pointer to the entry ``key``; F1 opens it."""
    t = text(short, key, more)
    target.setToolTip(t)
    target.setProperty('addendum', key)
    return t


def tab_tip(tabs, page, short, key, more=None):
    """The tooltip of the tab of ``page`` in the QTabWidget ``tabs``: ``short`` and the pointer to the entry ``key``.
    A tab holds no property, so the page carries the key (F1 over the page and the coverage test read it)."""
    t = text(short, key, more)
    tabs.setTabToolTip(tabs.indexOf(page), t)
    page.setProperty('addendum', key)
    return t


def short_part(tooltip, has_key):
    """The tooltip without its pointer (the whole of it when the control has no entry)."""
    if has_key and SEP in (tooltip or ''):
        return tooltip.rsplit(SEP, 1)[0]
    return tooltip or ''
