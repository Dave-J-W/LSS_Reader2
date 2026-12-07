"""#496: Experiment.frames finds a scan's frame files from one listing of its image folder (lss_core.experiment
.FrameListing), which a caller may keep between calls: a folder is listed again only when its modification time
changed. The files found are those the old glob ``<spec>_SCAN-<n>_*`` found (checked on NX school)."""
import glob
import os

import pytest

from lss_core.experiment import Experiment, FrameListing

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
NX = os.path.join(ROOT, 'sample_data', 'NX_school', '2026sep', '20260923')


def _touch(folder, *names):
    for name in names:
        (folder / name).write_bytes(b'')


def test_a_listing_matches_scan_and_point_and_is_kept_until_the_folder_changes(tmp_path):
    _touch(tmp_path, 'run_SCAN-1_0.tif', 'run_SCAN-1_2.tif', 'run_SCAN-12_0.tif', 'run_SCAN-1_x.tif',
           'other_SCAN-1_1.tif', 'run_SCAN-1.tif')
    folder = str(tmp_path)
    listing = FrameListing()
    assert sorted(listing.files(folder, 'run', 1)) == [0, 2]          # not scan 12's, another file's or a bad index
    assert sorted(listing.files(folder, 'run', 12)) == [0]
    assert listing.files(folder, 'run', 1)[2] == os.path.join(folder, 'run_SCAN-1_2.tif')
    assert listing.listed == 1                                         # one read for both scans
    _touch(tmp_path, 'run_SCAN-1_3.tif')
    st = os.stat(folder)
    os.utime(folder, ns=(st.st_atime_ns, st.st_mtime_ns + 5_000_000_000))   # whatever the filesystem's resolution
    assert sorted(listing.files(folder, 'run', 1)) == [0, 2, 3] and listing.listed == 2
    assert listing.files(str(tmp_path / 'missing'), 'run', 1) == {}


def test_in_one_pass_a_folder_is_looked_at_once(tmp_path, monkeypatch):
    _touch(tmp_path, 'run_SCAN-1_0.tif')
    listing = FrameListing()
    listing.new_pass()
    listing.files(str(tmp_path), 'run', 1)
    stats = []
    real = os.stat
    monkeypatch.setattr(os, 'stat', lambda p, *a, **k: (stats.append(p) if isinstance(p, str) else None,
                                                          real(p, *a, **k))[1])
    listing.files(str(tmp_path), 'run', 2)
    monkeypatch.undo()
    assert stats == [] and listing.listed == 1


@pytest.mark.skipif(not os.path.exists(NX), reason='NX_school data not present')
def test_frames_find_the_files_the_old_glob_found_on_nx_school():
    exp = Experiment(NX)
    name = os.path.basename(exp.specfile)
    listing = FrameListing()
    seen = 0
    for n, scan in exp.scans.items():
        if 'Pilatus' not in scan.detectors:
            continue
        old = {}
        for path in glob.glob(os.path.join(exp.image_folder(n), '%s_SCAN-%d_*' % (name, n))):
            try:
                old[int(path.split('_')[-1].split('.')[0])] = path
            except ValueError:
                pass
        want = sorted((j, os.path.normcase(p)) for j, p in old.items() if j < len(scan.columns['L']))
        for got in (exp.frames([n]), exp.frames([n], listing=listing)):
            assert sorted((f.index, os.path.normcase(f.path)) for f in got) == want
        seen += bool(want)
    assert seen > 0
    assert listing.listed == len({exp.image_folder(n) for n, s in exp.scans.items() if 'Pilatus' in s.detectors})
