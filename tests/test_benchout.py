"""tests/benchout.py (#475): a bench replaces its own section of the timings table and keeps the others'."""
import benchout


def test_a_section_is_replaced_and_the_others_kept(tmp_path):
    path = str(tmp_path / 'timings.md')
    with open(path, 'w', encoding='utf-8') as f:
        f.write('# Timings\n\n| Step | Seconds |\n')
    benchout.write_section(path, 'mca-spectra', ['a 1'])
    benchout.write_section(path, 'other', ['b 1'])
    benchout.write_section(path, 'mca-spectra', ['a 2', 'a 3'])
    text = open(path, encoding='utf-8').read()
    assert text.startswith('# Timings\n\n| Step | Seconds |\n')
    assert 'a 1' not in text and text.count('<!-- bench:mca-spectra -->') == 1
    assert text.index('a 2') < text.index('b 1')                     # replaced in place
    kept = benchout.kept_sections(path)
    assert kept == ('<!-- bench:mca-spectra -->\na 2\na 3\n<!-- /bench:mca-spectra -->\n\n'
                    '<!-- bench:other -->\nb 1\n<!-- /bench:other -->')
    assert benchout.kept_sections(str(tmp_path / 'none.md')) == ''
    assert not (tmp_path / 'timings.md.lock').exists()
