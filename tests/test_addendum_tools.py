"""The Tools menu's short tooltips and their Addendum entries (#647, tranche 1c1): the catalogue's ``demonstrates``
text is the explanation, the entry holds it, and this keeps the two in step."""
from lss_core import addendum as A
from lss_core import readerlock
from lss_toolbox import catalog, menu


def test_every_short_tip_has_an_entry_that_holds_what_the_item_demonstrates():
    book = A.cached()
    for item_id, short in menu.SHORT.items():
        t = catalog.BY_ID[item_id]
        assert not A.too_long(short), item_id
        e = book.entries[menu.key_of(item_id)]
        assert 'actionTool_' + item_id in e.controls, item_id
        assert t.demonstrates in e.text, item_id            # the catalogue's line moved, word for word


def test_the_studies_entry_holds_the_old_tooltip():
    e = A.cached().entries[menu.STUDIES_KEY]
    assert 'actionStudiesWindow' in e.controls and 'LSS_Reader2-private' in e.text
    assert not A.too_long(menu.STUDIES_TIP)


def test_the_write_access_entry_repeats_the_retry_interval():
    assert 'tried every %d s' % int(readerlock.REFRESH_S) in A.cached().entries['main.ask-write-access'].text
