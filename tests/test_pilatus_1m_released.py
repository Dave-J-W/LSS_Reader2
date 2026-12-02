"""The three real pre-2019 Pilatus 1M frames (sample_data/pilatus1m_released/, 2026-12-01).

Checks that the reader reads them as 1M frames and that frames.csv describes them: shape, the masked pixels,
no metadata tags, and the spot where the table says (in the reader's orientation).
"""
import csv
import os

import numpy as np
import pytest
from PIL import Image
from scipy.ndimage import uniform_filter

from lss_core.images import read_pilatus

HERE = os.path.dirname(os.path.abspath(__file__))
DIR = os.path.join(os.path.dirname(HERE), 'sample_data', 'pilatus1m_released')
with open(os.path.join(DIR, 'frames.csv'), newline='') as _f:
    ROWS = list(csv.DictReader(_f))
# the series' search band (file rows 600-830, columns 280-340) in the reader's orientation
ROWS_BAND, COLS_BAND = slice(280, 340), slice(1042 - 830, 1042 - 600)


def test_three_frames_listed():
    assert [r['file'] for r in ROWS] == ['moving_1_first.tif', 'moving_2_middle.tif', 'moving_3_last.tif']
    assert {r['run'] for r in ROWS} == {'before 2019'}


@pytest.mark.parametrize('row', ROWS, ids=[r['file'] for r in ROWS])
def test_frame_reads_and_spot_where_listed(row):
    path = os.path.join(DIR, row['file'])
    with Image.open(path) as im:
        tags = set(im.tag_v2)
    assert not tags & {270, 272, 305, 306, 315}          # no description, model, software, date or artist
    f = read_pilatus(path, cache=False)
    assert f.shape == (981, 1043)                        # the 1M as presented (file 1043 rows x 981 columns)
    assert int((f < 0).sum()) == int(row['pixels_masked'])
    sm = uniform_filter(np.where(f < 0, 0, f).astype(float), 5)
    sub = sm[ROWS_BAND, COLS_BAND]
    r, c = np.unravel_index(np.argmax(sub), sub.shape)
    assert abs(r + ROWS_BAND.start - float(row['spot_reader_row'])) <= 2
    assert abs(c + COLS_BAND.start - float(row['spot_reader_col'])) <= 2


def test_offset_follows_qz_and_direction():
    """The offset along the file's rows is proportional to Qz, toward smaller file rows (larger reader
    columns): opposite to the 2026 run's low-angle scans (#236). The spot also drifts sideways."""
    per_q = [float(r['offset_rows_px']) / float(r['qz_inv_A']) for r in ROWS]
    assert np.ptp(per_q) / abs(np.mean(per_q)) < 0.03
    assert all(float(r['offset_rows_px']) < 0 for r in ROWS)
    beam_col = 1042 - int(ROWS[0]['beam_y_B5'])          # the beam pixel's reader column
    assert all(float(r['spot_reader_col']) > beam_col for r in ROWS)
    side = [float(r['offset_cols_px']) for r in ROWS]
    assert side == sorted(side) and side[-1] > 10
