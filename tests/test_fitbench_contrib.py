"""Contributions: the manifest's check and its registry entry (fitbench.contrib; phase 7 plan, task 3).
Every file is made under tmp_path; no real path and no real account name is used."""
import builtins
import copy
import hashlib
import io
import os
import pathlib

import pytest

from fitbench import contrib as C
from fitbench import registry as R

ACCOUNT = 'zqxbenchacct'      # a made-up account name, set into the environment by the fixture


@pytest.fixture(autouse=True)
def _fake_account(monkeypatch):
    """The check reads the machine's account from the environment: give it a made-up one, so the tests never
    depend on (or print) the real one."""
    for var in ('USERNAME', 'USER', 'LOGNAME'):
        monkeypatch.setenv(var, ACCOUNT)
    for var in ('USERPROFILE', 'HOME'):
        monkeypatch.setenv(var, '/nowhere/' + ACCOUNT)


def _write_mca(path, counts):
    """One SPEC MCA file the reader's MCA reader reads (as tests/synth.write_mca)."""
    with open(path, 'w') as f:
        f.write('#F %s\n\n#S 1  getandsave_mca 1\n#@CTIME 1.0 1.0 0.9\n#Monc 100000\n#Q 0 0 0.02\n'
                '#@CALIB 0.0 0.01 0.0\n#Energy 10\n' % os.path.basename(path))
        chunks = [counts[k:k + 16] for k in range(0, len(counts), 16)]
        for k, ch in enumerate(chunks):
            f.write(('@A ' if k == 0 else '') + ' '.join(map(str, ch)) + ('\\\n' if k < len(chunks) - 1 else '\n'))
        f.write('\n')


def _write_csv(path, n=128, e0=1.0, step=0.01):
    with open(path, 'w') as f:
        f.write('# a made-up blank\nenergy_keV,counts\n')
        for i in range(n):
            f.write('%.4f,%d\n' % (e0 + i * step, 100 + i % 7))


def _sha(path):
    return hashlib.sha256(pathlib.Path(path).read_bytes()).hexdigest()


@pytest.fixture
def contribution(tmp_path):
    """(manifest, data_root): a good contribution of one MCA file and one table."""
    root = tmp_path / 'data'
    (root / 'spectra').mkdir(parents=True)
    _write_mca(root / 'spectra' / 'run_a_mca', [50 + (i % 9) for i in range(256)])
    _write_csv(root / 'spectra' / 'run_b.csv')
    m = {
        'schema_version': 1,
        'id': 'sdd_lines_10kev',
        'contributor': 'beam-fan_7',
        'kind': 'real_lines',
        'title': 'Br lines on a silicon drift detector',
        'elements': ['Br'],
        'detector': {'type': 'silicon drift', 'model': 'four-element SDD', 'channels': 256},
        'beam': {'energy_keV': 15.0},
        'readout': {'mode': 'sum of four elements', 'live_time_s': 9.5, 'real_time_s': 10.0},
        'calibration': {'offset_keV': 0.0, 'gain_keV_per_channel': 0.01},
        'files': [
            {'path': 'spectra/run_a_mca', 'sha256': _sha(root / 'spectra' / 'run_a_mca'), 'format': 'mca',
             'truth': {'line': 'Br Ka', 'energy_keV': 11.92}},
            {'path': 'spectra/run_b.csv', 'sha256': _sha(root / 'spectra' / 'run_b.csv'), 'format': 'csv',
             'reference': {'line': 'Br Ka', 'amount': 1.5, 'unit': 'ions per nm2'}},
        ],
        'terms': {'licence': 'collaborators only, no redistribution', 'access': 'collaborators'},
        'publish_derived': True,
    }
    return m, root


def _one(problems, *words):
    """Exactly the problems that hold every one of ``words``: at least one, and the rest empty."""
    hits = [p for p in problems if all(w in p for w in words)]
    assert hits, problems
    return hits


# ---------------------------------------------------------------------------------------------------------------
# a good contribution

def test_a_good_manifest_passes(contribution):
    m, root = contribution
    assert C.check(m, root) == []


def test_a_good_manifest_passes_from_its_json_file(contribution, tmp_path):
    import json
    m, root = contribution
    f = tmp_path / 'manifest.json'
    f.write_text(json.dumps(m), encoding='utf-8')
    assert C.check(f, root) == []


def test_register_gives_a_contribution_source_without_data(contribution):
    m, _ = contribution
    s = C.register(m)
    assert isinstance(s, R.DataSource)
    assert s.id == 'contrib_sdd_lines_10kev' and s.status == 'contributions'
    assert 'beam-fan_7' in s.today and 'Br Ka' in s.today and 'not in the repository' in s.today
    assert 'spectra/' not in repr(s)          # no file path enters the registry
    # it fits a registry
    reg = R.Registry((s,), (), (), (), (), (), ())
    assert reg.validate() == []


def test_register_refuses_a_bad_manifest(contribution):
    m, _ = contribution
    del m['terms']
    with pytest.raises(ValueError, match="'terms' is missing"):
        C.register(m)


# ---------------------------------------------------------------------------------------------------------------
# refusals: the form

@pytest.mark.parametrize('field', C.TOP_REQUIRED)
def test_a_missing_field_fails(contribution, field):
    m, root = contribution
    del m[field]
    _one(C.check(m, root), repr(field), 'missing')


def test_an_unknown_field_fails(contribution):
    m, root = contribution
    m['owner_name'] = 'x'
    _one(C.check(m, root), 'unknown field', 'owner_name')


def test_a_wrong_schema_version_fails(contribution):
    m, root = contribution
    m['schema_version'] = 2
    _one(C.check(m, root), 'schema_version must be 1')


def test_an_email_contributor_fails(contribution):
    m, root = contribution
    m['contributor'] = 'someone@example.org'
    _one(C.check(m, root), 'e-mail')


def test_a_name_with_spaces_as_contributor_fails(contribution):
    m, root = contribution
    m['contributor'] = 'Ann Example'
    _one(C.check(m, root), 'contributor must be a handle')


def test_an_unknown_kind_fails(contribution):
    m, root = contribution
    m['kind'] = 'images'
    _one(C.check(m, root), "kind 'images'")


def test_a_detector_image_format_fails(contribution):
    m, root = contribution
    m['files'][0]['format'] = 'tif'
    _one(C.check(m, root), "format 'tif'", 'detector images')


def test_a_line_kind_needs_its_line(contribution):
    m, root = contribution
    del m['files'][0]['truth']
    _one(C.check(m, root), 'files[0]', 'states its line')


def test_a_bad_hash_form_fails(contribution):
    m, root = contribution
    m['files'][0]['sha256'] = 'abc'
    _one(C.check(m, root), 'files[0].sha256', '64 hexadecimal')


# ---------------------------------------------------------------------------------------------------------------
# refusals: paths

@pytest.mark.parametrize('rel, why', [
    ('/abs/run_a_mca', 'absolute path'),
    ('../outside/run_a_mca', "'..'"),
    ('spectra/../../run_a_mca', "'..'"),
    ('C:/data/run_a_mca', 'drive letter'),
    ('c:run_a_mca', 'drive letter'),
    ('\\\\server\\share\\run_a_mca', 'backslash'),
    ('//server/share/run_a_mca', 'UNC'),
    ('spectra\\run_a_mca', 'backslash'),
    ('~/run_a_mca', "'~'"),
    ('spectra//run_a_mca', "empty or '.'"),
    ('./spectra/run_a_mca', "empty or '.'"),
    ('spectra/run:a', "':'"),
])
def test_a_path_outside_the_root_fails(contribution, rel, why):
    m, root = contribution
    m['files'][0]['path'] = rel
    hits = _one(C.check(m, root), 'files[0].path', why)
    assert all(rel not in h for h in hits)      # the problem names the field, not the path


def test_a_link_leading_outside_the_root_fails(contribution, tmp_path):
    m, root = contribution
    outside = tmp_path / 'elsewhere.csv'
    _write_csv(outside)
    try:
        (root / 'spectra' / 'link.csv').symlink_to(outside)
    except (OSError, NotImplementedError):
        pytest.skip('this system cannot make a symbolic link here')
    m['files'][1]['path'] = 'spectra/link.csv'
    m['files'][1]['sha256'] = _sha(outside)
    _one(C.check(m, root), 'files[1]', 'outside the data folder')


def test_a_duplicate_path_fails(contribution):
    m, root = contribution
    m['files'][1]['path'] = 'Spectra/RUN_A_MCA'
    _one(C.check(m, root), 'files[1].path', 'same file')


# ---------------------------------------------------------------------------------------------------------------
# refusals: privacy

@pytest.mark.parametrize('value', [
    'copied from C:\\Work\\beamtime',
    'see D:/stuff/run',
    'on \\\\fileserver\\group\\run',
    'from /home/someone/run',
    'from /Users/someone/run',
    'in ~/beamtime',
    'under %USERPROFILE%',
    'under $HOME/beamtime',
    'Documents/beamtime/run',
])
def test_a_machine_path_in_a_field_fails(contribution, value):
    m, root = contribution
    m['detector']['note'] = value
    hits = _one(C.check(m, root), 'detector.note', 'path of a machine')
    assert all(value not in h for h in hits)


def test_a_machine_path_deep_in_a_file_entry_fails(contribution):
    m, root = contribution
    m['files'][1]['reference']['source'] = 'E:\\certificates\\lot7.pdf'
    _one(C.check(m, root), 'files[1].reference.source', 'path of a machine')


@pytest.mark.parametrize('where', ['title', 'contributor', 'readout.note', 'files[0].path'])
def test_the_account_name_in_a_field_fails(contribution, where):
    m, root = contribution
    if where == 'title':
        m['title'] = 'Br lines from %s' % ACCOUNT
    elif where == 'contributor':
        m['contributor'] = ACCOUNT.upper()
    elif where == 'readout.note':
        m['readout']['note'] = 'made by %s_backup' % ACCOUNT
    else:
        (root / ACCOUNT).mkdir()
        (root / 'spectra' / 'run_a_mca').rename(root / ACCOUNT / 'run_a_mca')
        m['files'][0]['path'] = ACCOUNT + '/run_a_mca'
    problems = C.check(m, root)
    _one(problems, where, 'account name')
    assert all(ACCOUNT not in p.lower() for p in problems)      # never repeated


def test_the_account_is_read_at_check_time(contribution, monkeypatch):
    m, root = contribution
    m['title'] = 'Br lines, a fresh title'
    assert C.check(m, root) == []
    for var in ('USERNAME', 'USER', 'LOGNAME'):
        monkeypatch.setenv(var, 'fresh')
    _one(C.check(m, root), 'title', 'account name')


# ---------------------------------------------------------------------------------------------------------------
# refusals: files

def test_a_wrong_hash_fails(contribution):
    m, root = contribution
    m['files'][0]['sha256'] = '0' * 64
    _one(C.check(m, root), 'files[0]', 'SHA-256 does not match')


def test_a_missing_file_fails(contribution):
    m, root = contribution
    m['files'][0]['path'] = 'spectra/not_there_mca'
    _one(C.check(m, root), 'files[0]', 'not a file')


def test_a_file_the_reader_cannot_read_fails(contribution):
    m, root = contribution
    bad = root / 'spectra' / 'bad_mca'
    bad.write_text('not a spec file\n')
    m['files'][0].update(path='spectra/bad_mca', sha256=_sha(bad))
    _one(C.check(m, root), 'files[0]', 'not an MCA file')


def test_a_binary_file_as_a_table_fails(contribution):
    m, root = contribution
    bad = root / 'spectra' / 'bad.csv'
    bad.write_bytes(bytes(range(256)) * 4)
    m['files'][1].update(path='spectra/bad.csv', sha256=_sha(bad))
    _one(C.check(m, root), 'files[1]', 'cannot be read')


def test_a_data_root_that_is_not_a_folder_fails(contribution, tmp_path):
    m, _ = contribution
    _one(C.check(m, tmp_path / 'none'), 'not a folder')


# ---------------------------------------------------------------------------------------------------------------
# refusals: implausible energies and counts

@pytest.mark.parametrize('change, words', [
    (lambda m: m['beam'].update(energy_keV=500.0), ('beam.energy_keV', 'implausible')),
    (lambda m: m['beam'].update(energy_keV=0.2), ('beam.energy_keV', 'implausible')),
    (lambda m: m['calibration'].update(gain_keV_per_channel=10.0), ('gain_keV_per_channel', 'implausible')),
    (lambda m: m['calibration'].update(offset_keV=50.0), ('offset_keV', 'implausible')),
    (lambda m: m['files'][0]['truth'].update(energy_keV=20.0), ('files[0].truth.energy_keV', 'below the beam')),
    (lambda m: m['files'][0]['truth'].update(energy_keV='12'), ('files[0].truth.energy_keV', 'number')),
    (lambda m: m['readout'].update(live_time_s=20.0), ('live_time_s', 'real_time_s')),
    (lambda m: m['detector'].update(channels=8), ('detector.channels', 'implausible')),
    (lambda m: m['files'][1]['reference'].update(amount=-1), ('reference.amount', 'zero or more')),
])
def test_implausible_metadata_fails(contribution, change, words):
    m, root = contribution
    change(m)
    _one(C.check(m, root), *words)


def _replace_file(m, root, i, name, writer):
    f = root / 'spectra' / name
    writer(f)
    m['files'][i].update(path='spectra/' + name, sha256=_sha(f))


def test_negative_counts_fail(contribution):
    m, root = contribution
    _replace_file(m, root, 0, 'neg_mca', lambda f: _write_mca(f, [-5] + [50] * 255))
    _one(C.check(m, root), 'files[0]', 'negative counts')


def test_no_counts_fail(contribution):
    m, root = contribution
    _replace_file(m, root, 0, 'zero_mca', lambda f: _write_mca(f, [0] * 256))
    _one(C.check(m, root), 'files[0]', 'no counts')


def test_huge_counts_fail(contribution):
    m, root = contribution
    _replace_file(m, root, 0, 'huge_mca', lambda f: _write_mca(f, [10 ** 13] + [50] * 255))
    _one(C.check(m, root), 'files[0]', 'counts')


def test_a_channel_count_unlike_the_detector_fails(contribution):
    m, root = contribution
    _replace_file(m, root, 0, 'short_mca', lambda f: _write_mca(f, [50] * 128))
    _one(C.check(m, root), 'files[0]', '128 channels', 'detector.channels')


def test_table_energies_out_of_range_fail(contribution):
    m, root = contribution
    _replace_file(m, root, 1, 'far.csv', lambda f: _write_csv(f, e0=200.0))
    _one(C.check(m, root), 'files[1]', 'implausible')


def test_table_energies_that_do_not_increase_fail(contribution):
    m, root = contribution
    _replace_file(m, root, 1, 'down.csv', lambda f: _write_csv(f, e0=5.0, step=-0.01))
    _one(C.check(m, root), 'files[1]', 'do not increase')


def test_fractional_table_counts_fail(contribution):
    m, root = contribution

    def writer(f):
        f.write_text('energy_keV,counts\n' + ''.join('%.3f,%.2f\n' % (1 + i * 0.01, 10.5) for i in range(100)))
    _replace_file(m, root, 1, 'norm.csv', writer)
    _one(C.check(m, root), 'files[1]', 'whole numbers')


# ---------------------------------------------------------------------------------------------------------------
# the check writes nothing

def _tree(root):
    return sorted((str(p.relative_to(root)), p.stat().st_size, p.stat().st_mtime_ns) for p in root.rglob('*'))


def test_the_check_never_writes(contribution, tmp_path, monkeypatch):
    m, root = contribution
    m_bad = copy.deepcopy(m)
    m_bad['files'][0]['sha256'] = '0' * 64
    m_bad['detector']['note'] = 'from C:\\Work'
    before = _tree(tmp_path)

    real_open, real_io_open = builtins.open, io.open
    writes = []

    def guarded(opener):
        def o(file, mode='r', *a, **k):
            if any(c in mode for c in 'wax+'):
                writes.append(str(file))
                raise AssertionError('the check opened a file for writing')
            return opener(file, mode, *a, **k)
        return o

    def refuse(*a, **k):
        writes.append('a folder or file change')
        raise AssertionError('the check changed the file system')
    monkeypatch.setattr(builtins, 'open', guarded(real_open))
    monkeypatch.setattr(io, 'open', guarded(real_io_open))
    for name in ('mkdir', 'makedirs', 'remove', 'unlink', 'rename', 'replace', 'rmdir'):
        monkeypatch.setattr(os, name, refuse)
    try:
        assert C.check(m, root) == []
        assert C.check(m_bad, root)
        C.register(m)
    finally:
        monkeypatch.undo()
    assert writes == []
    assert _tree(tmp_path) == before


# ---------------------------------------------------------------------------------------------------------------
# the MCA parser: the reader's format, and the reader's counts where the reader is here

def _mca_text(path, text):
    pathlib.Path(path).write_text(text, encoding='utf-8')
    return path


def test_the_parser_reads_counts_chann_and_calib(tmp_path):
    p = _mca_text(tmp_path / 'a_mca', '#F a\n\n#S 3 mca_save_point Point:1\n#@MCA %32C\n#@CHANN 20 0 19 1\n'
                  '#@CHANNEL 2\n#@CTIME 1 1 1\n#@CALIB 0.01 0.02 0\n@A ' + ' '.join(map(str, range(10))) +
                  '\\\n' + ' '.join(map(str, range(10, 20))) + '\n\n')
    (b,) = C.read_mca_blocks(p)
    assert b['counts'] == list(range(20))
    assert b['chann'] == [20, 0, 19, 1]            # #@CHANN, not the element line #@CHANNEL
    assert b['calib'] == [0.01, 0.02, 0]
    assert b['scan'].startswith('3 mca_save_point')


def test_the_parser_reads_several_blocks_and_ends_a_spectrum_at_the_file_end(tmp_path):
    p = _mca_text(tmp_path / 'b_mca', '#F b\n\n#S 1 x\n@A 1 2\\\n3 4\n\n#S 2 x\n#@CALIB 0 1 0\n@A 5 6\\\n7')
    blocks = C.read_mca_blocks(p)
    assert [b['counts'] for b in blocks] == [[1, 2, 3, 4], [5, 6, 7]]
    assert [b['chann'] for b in blocks] == [None, None] and blocks[1]['calib'] == [0, 1, 0]


def test_the_parser_holds_no_block_without_the_header_and_refuses_a_word(tmp_path):
    assert C.read_mca_blocks(_mca_text(tmp_path / 'c_mca', 'hello\n#S 1\n@A 1 2\n\n')) == []
    with pytest.raises(ValueError):
        C.read_mca_blocks(_mca_text(tmp_path / 'd_mca', '#F d\n\n#S 1\n@A 1 two\\\n3\n\n'))


def test_a_spectrum_with_a_word_in_it_fails_the_check(contribution):
    m, root = contribution
    bad = _mca_text(root / 'spectra' / 'word_mca', '#F w\n\n#S 1 x\n@A 1 2\\\nthree 4\n\n')
    m['files'][0].update(path='spectra/word_mca', sha256=_sha(bad))
    _one(C.check(m, root), 'files[0]', 'cannot be read as mca')


def _reader():
    """lss_core.mcafiles.read_mca where the reader is here (LSS_Reader2); the test skips where it is not (the
    bench's own repository)."""
    mcafiles = pytest.importorskip('lss_core.mcafiles', reason="the reader's MCA reader is not here")
    return mcafiles.read_mca


def _reader_blocks(read_mca, path):
    data, par = read_mca(str(path), cache=False)
    return [(list(data[i]['Vortex']), par[i].get('Calib')) for i in range(data.get('NumOfScans', 0))
            if 'Vortex' in data.get(i, {})]


@pytest.mark.parametrize('lengths', [(17,), (256,), (4096,), (32, 1024, 2048)])
def test_the_parser_gives_the_reader_s_counts_on_synthetic_files(tmp_path, lengths):
    read_mca = _reader()
    synth = pytest.importorskip('synth')
    spectra = [[(7 * k + 3 * (k % 5) + j) % 997 for k in range(n)] for j, n in enumerate(lengths)]
    spectra[0][0] = 0
    p = synth.write_mca(str(tmp_path / 'synth_mca'), spectra)
    ours = [(b['counts'], b['calib']) for b in C.read_mca_blocks(p)]
    assert ours == _reader_blocks(read_mca, p)
    assert [c for c, _ in ours] == spectra


def _public_mca_files():
    """The committed MCA files of the repository (git's tracked files only, never sample_data/private or
    sample_data/bu): those that start with #F and hold an @A line."""
    import subprocess
    root = pathlib.Path(C.__file__).resolve().parent.parent
    done = subprocess.run(['git', '-C', str(root), 'grep', '-l', '-I', '-e', '^@A', '--', '.',
                           ':!sample_data/private', ':!sample_data/bu'], capture_output=True, text=True)
    out = []
    for rel in done.stdout.split('\n') if done.returncode == 0 else []:
        if not rel or rel.startswith(('sample_data/private', 'sample_data/bu')):
            continue
        p = root / rel
        with open(p, 'rb') as f:
            if f.read(2) == b'#F':
                out.append(p)
    return out


def test_the_parser_gives_the_reader_s_counts_on_the_committed_mca_files():
    read_mca = _reader()
    files = _public_mca_files()
    if not files:
        pytest.skip('no MCA file is committed here')
    for p in files:
        ours = [(b['counts'], b['calib']) for b in C.read_mca_blocks(p)]
        assert ours == _reader_blocks(read_mca, p), p.name
