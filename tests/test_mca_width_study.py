"""The channel-width study's engine runs in the reader (#648: until 2026-12-16 it was xrf-fitbench's
``scripts/mca_width_study.py``). One seed through ``work`` and ``summary``, without the process pool: every row is
there, and the new check finds the period-4 pattern at each count level and nothing on the pattern-free twins, as
``lss_core.fitcore.mca_checks`` says the study measured on 200 seeds."""
from fitstudies import mca_width_study as study


def test_one_seed_gives_every_row_and_the_summary():
    rows = study.work(0)
    kinds = ('pattern', 'twin', 'twin, no width scatter')
    # the masks-off variant of the old check runs on the patterned spectra only
    want = {(t, k, c) for t in study.LEVELS for k in kinds for c in study.CHECKS
            if c != 'old, masks off' or k == 'pattern'}
    assert {(r['total'], r['kind'], r['check']) for r in rows} == want
    assert len(rows) == len(want)
    new = [r for r in rows if r['check'] == 'new']
    assert all(r['found'] and r['period'] == 4 and not r['refused'] for r in new if r['kind'] == 'pattern')
    assert not any(r['found'] for r in new if r['kind'] != 'pattern')
    text = study.summary(rows)
    for t in study.LEVELS:
        assert '## %.0e counts' % t in text
    assert 'false alarms 0/1' in text
