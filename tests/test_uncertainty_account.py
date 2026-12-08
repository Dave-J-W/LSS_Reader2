"""docs/UNCERTAINTY.md, the uncertainty account (owner, 2026-12-08, #513): every file, P-number, invariant and
comparison it cites exists, so each row can be followed to its evidence."""
import os
import re

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))


def _read(*parts):
    with open(os.path.join(ROOT, *parts), encoding='utf-8') as f:
        return f.read()


TEXT = _read('docs', 'UNCERTAINTY.md')


def test_every_file_it_cites_exists():
    cited = set(re.findall(r'`((?:docs|tests|lss_core)/[^`\s]+|[a-z_]+\.py)`', TEXT))
    assert len(cited) > 20
    assert sorted(p for p in cited if not os.path.exists(os.path.join(ROOT, p))) == []


def test_every_p_i_and_c_number_it_cites_exists():
    physics, invariants, comparisons = (_read('docs', 'PHYSICS_ISSUES.md'), _read('docs', 'physics_notes.md'),
                                        _read('docs', 'COMPARISONS.md'))
    for kind, table in (('P', physics), ('I', invariants), ('C', comparisons)):
        numbers = set(re.findall(r'\b%s([1-9]\d*)\b' % kind, TEXT))
        assert numbers, kind
        assert sorted(n for n in numbers if '| %s%s |' % (kind, n) not in table) == [], kind


def test_every_flow_has_its_table_and_every_row_its_status():
    statuses = ('exact', 'calibrated', 'approximate', 'gap', 'unmeasured', 'shift', 'a warning only', 'a limit')
    sections = re.findall(r'^## (\d+)\. ', TEXT, re.M)
    assert sections == [str(i) for i in range(1, 9)]
    for row in re.findall(r'^\| (?!Term \||---).*\|$', TEXT, re.M):
        cells = [c.strip() for c in row.strip('|').split('|')]
        if len(cells) == 6:                                     # a row of a flow's table
            assert any(cells[5].startswith(s) or s in cells[5] for s in statuses), row
