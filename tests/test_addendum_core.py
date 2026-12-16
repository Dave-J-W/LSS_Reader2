"""lss_core.addendum: the manual's Addendum read for the window, the tooltips' pointers and F1 (the spec:
docs/superpowers/specs/2026-12-14-tooltip-addendum-design.md)."""
from lss_core import addendum as A

TEXT = '''# Addendum

## 9. Fluorescence line fits
<!-- section: 9; manual: 08_fluorescence.md -->

<a id="mca.fit-lines"></a>
### Fit lines
<!-- key: mca.fit-lines; controls: mcaFitLinesPushButton; also: 10 -->
*Main window › MCA tab › Fit options*

Fits the line in every selected spectrum. See [Range](#mca.range).

<a id="mca.range"></a>
### Range (MCA Fit options)
<!-- key: mca.range; controls: mcaRangeLineEdit -->
*Main window › MCA tab › Fit options › This fit*

The energy window, in the tab's units.
'''

GLOSSARY = '''# Glossary

| Term | Meaning |
|---|---|
| **absfac** | The absorbers' transmission factor per unit. |
| **absorber setting** (`#A`) | The binary foils in the beam, in units; 0 is none |
'''


def test_sections_are_the_fourteen_of_the_spec():
    assert [n for n, _ in A.SECTIONS] == list(range(1, 15))
    assert dict(A.SECTIONS)[9] == 'Fluorescence line fits' and dict(A.SECTIONS)[14] == 'Glossary'


def test_parse_reads_entries_sections_and_manual_chapters():
    b = A.parse(TEXT, GLOSSARY)
    assert b.problems == []
    e = b.entries['mca.fit-lines']
    assert (e.title, e.section, e.controls, e.also) == ('Fit lines', 9, ('mcaFitLinesPushButton',), (10,))
    assert e.where == 'Main window › MCA tab › Fit options'
    assert e.text.startswith('Fits the line') and '[Range](#mca.range)' in e.text
    assert b.sections[9].manual == ('08_fluorescence.md',)
    assert b.entries['mca.range'].title == 'Range (MCA Fit options)'


def test_the_glossary_is_section_14():
    b = A.parse(TEXT, GLOSSARY)
    g = b.entries['glossary.absorber-setting']
    assert g.section == 14 and g.title == 'absorber setting (`#A`)' and g.text.startswith('The binary foils')
    assert b.entries['glossary.absfac'].section == 14


def test_problems_are_words_not_crashes():
    bad = TEXT.replace('<!-- key: mca.range; controls: mcaRangeLineEdit -->', '') + '\n## 15. Nothing\n'
    b = A.parse(bad, GLOSSARY)
    assert any('Range (MCA Fit options)' in p for p in b.problems)
    assert any('15' in p for p in b.problems)
    assert 'mca.fit-lines' in b.entries


def test_a_key_twice_and_an_anchor_that_differs_are_problems():
    twice = TEXT + TEXT.split('## 9. Fluorescence line fits')[1].replace('mca.range', 'mca.other').replace(
        '<a id="mca.other"></a>', '<a id="mca.wrong"></a>')
    b = A.parse(twice)
    assert any("'mca.fit-lines' twice" in p for p in b.problems)
    assert any('mca.wrong' in p for p in b.problems)


def test_too_long_is_over_the_limit_or_more_than_one_sentence():
    assert not A.too_long('Fits the line in every selected spectrum.')
    assert A.too_long('x' * (A.LIMIT + 1))
    assert A.too_long('Fits the line. Then it draws it.')
    assert not A.too_long('Fits the line (e.g. the strongest) in each spectrum.')


def test_pointer_names_the_entry_and_its_section():
    b = A.parse(TEXT)
    p = A.pointer(b.entries['mca.fit-lines'], b)
    assert "'Fit lines'" in p and 'Fluorescence line fits' in p and 'F1' in p


def test_entry_and_section_markdown():
    b = A.parse(TEXT)
    m = A.entry_markdown(b.entries['mca.fit-lines'], b)
    assert m.startswith('# Fit lines') and 'Main window › MCA tab' in m and 'Also used in: 10.' in m
    s = A.section_markdown(9, b)
    assert '[Fit lines](#mca.fit-lines)' in s and '[08_fluorescence.md](08_fluorescence.md)' in s


def test_load_reads_the_repository_files_without_problems():
    A.cached.cache_clear()
    b = A.cached()
    assert b.problems == []
    assert any(e.section == 14 for e in b.entries.values())          # the glossary is there


def test_greek_terms_get_keys_and_the_real_glossary_parses_cleanly():
    assert A.slug('α, β') == 'alpha-beta' and A.slug('β − α') == 'beta-minus-alpha'
    assert A.slug('β - α') == 'beta-minus-alpha' and A.slug('2θ') == '2theta'
    import os
    path = os.path.join(A.manual_dir(), 'glossary.md')
    with open(path, encoding='utf-8') as f:
        b = A.parse('', f.read())
    assert b.problems == []
    keys = list(b.entries)
    assert keys and len(set(keys)) == len(keys) and all(k.split('.', 1)[1] for k in keys)
    assert 'glossary.alpha-beta' in b.entries


def test_an_empty_slug_falls_back_to_a_numbered_key():
    b = A.parse('', '| Term | Meaning |\n|---|---|\n| **a** | x |\n| **?!** | y |\n| **??** | z |\n')
    assert b.problems == [] and 'glossary.term-2' in b.entries and 'glossary.term-3' in b.entries


def test_a_non_numeric_also_is_a_problem():
    b = A.parse(TEXT.replace('also: 10', 'also: 10, ten'))
    assert any("'ten'" in p and 'Fit lines' in p for p in b.problems)
    assert b.entries['mca.fit-lines'].also == (10,)


def test_a_section_heading_without_its_comment_is_a_problem():
    b = A.parse(TEXT.replace('<!-- section: 9; manual: 08_fluorescence.md -->\n', ''))
    assert any('section 9' in p and 'meta' in p for p in b.problems)


def test_a_glossary_row_that_does_not_parse_is_a_problem():
    b = A.parse('', GLOSSARY + '| plain term | no bold |\n')
    assert any('plain term' in p for p in b.problems)
    assert A.parse('', GLOSSARY).problems == []
