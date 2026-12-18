"""#465 plan 3 (spec C2): prefsdialog's table is consistent, and kept beside lss_core.preferences.DEFAULTS:
every row's key is a preference, and every preference is a row or says where the window sets it."""
from lss_core import preferences

import prefsdialog

KINDS = ('check', 'combo', 'spin', 'line', 'label', 'custom')


def test_every_row_writes_a_kept_preference_of_its_type():
    for r in prefsdialog.ROWS:
        assert r.kind in KINDS, r
        if r.kind == 'label':
            assert r.key == '' and r.label, r
            continue
        if r.kind == 'custom' and not r.key:              # the foil table: shown, writes nothing
            assert r.build in prefsdialog.BUILDERS, r
            continue
        assert r.key in preferences.DEFAULTS, r.key
        default = preferences.DEFAULTS[r.key]
        if r.kind == 'check':
            assert isinstance(default, bool) and r.label and r.tip and r.name, r.key
        elif r.kind == 'combo':
            assert default in [data for _text, data in r.items] and r.tip and r.name, r.key
        elif r.kind == 'spin':
            assert isinstance(default, float) and len(r.spin) == 5 and r.tip and r.name, r.key
        elif r.kind == 'line':
            assert isinstance(default, str) and r.label and r.tip and r.name, r.key
        else:
            assert r.build in prefsdialog.BUILDERS, r.key
        assert r.write in ('setPreference', 'setMapPreference', 'setNgui'), r.key


def test_every_preference_is_a_row_or_says_where_it_is_set():
    rows = {r.key for r in prefsdialog.ROWS if r.key}
    assert rows.isdisjoint(prefsdialog.NOT_IN_DIALOG)
    assert sorted(rows | set(prefsdialog.NOT_IN_DIALOG)) == sorted(preferences.DEFAULTS)
    assert all(prefsdialog.NOT_IN_DIALOG.values())


def test_groups_rows_and_names_fit_together():
    titles = [g.title for g in prefsdialog.GROUPS]
    # Monitor doubt (#601) made 10; Fluorescence detector went to the MCA tab's Data strip (#738 Task 5b)
    assert len(titles) == len(set(titles)) == 9
    assert sorted({g.column for g in prefsdialog.GROUPS}) == [0, 1, 2]         # #479: three columns
    assert {r.group for r in prefsdialog.ROWS} == set(titles)                  # every group holds a row
    names = [r.name for r in prefsdialog.ROWS if r.name]
    assert len(names) == len(set(names)) and all(n.startswith('pref') for n in names)
    grids = {g.title for g in prefsdialog.GROUPS if g.layout == 'grid'}
    made = []
    for r in prefsdialog.ROWS:
        if r.group in grids and r.kind != 'custom':
            assert len(r.cell) in (2, 4), r
        if r.enabled_by:
            assert r.enabled_by in made, r                                     # a check box made before it
        made.append(r.name)
