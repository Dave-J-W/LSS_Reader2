"""PILATUS3 frames as camserver writes them (#387-#391): true incident counts in, the stored TIFF out.

What a pixel goes through, by the arithmetic measured on the 200K (S/N 2-0325, 2026-12-02; ``lss_core.pilatus3``):

1. **Response:** the pixel detects d = I / FF of the I photons it is hit by (the flat field FF corrects the
   pixel's response, so FF x detected is the incident count). With ``poisson=True`` d is drawn Poisson from
   I / FF; otherwise I is taken as already drawn and d = I / FF exactly.
2. **Counter:** the counter sees n = T x obs(d / T), DECTRIS's table at (``vrf``, threshold / energy),
   rounded to an integer. Above the table's maximum, or at 2**20 - 1, the counter is full. (A real counter's
   n is sub-Poisson; drawing d, not n, keeps the scatter of d, which is what the conservative sigma of
   ``pilatus3.pixel_uncertainty`` assumes.)
3. **Camserver:** c = round(T x inc_LUT(n / T)), clamped at Count_cutoff - 1 for a full counter;
   stored = round(q x c), q = round(FF x 1024) / 1024; -2 at camserver's masked pixel.

The header is camserver's layout (``header_text``), with Count_cutoff computed from the same table, so
``pilatus3.identify_table`` finds the ``vrf`` back. Frames are presented-oriented arrays (as
``images.read_pilatus`` gives them, (487, 195)); ``write_frame`` writes the TIFF the way camserver does
(file orientation, int32, the header in the ImageDescription tag).

The detector's own files are public (owner, 2026-12-02); the headers here carry no other content of real
frames. Invented: the response model (FF = 1 / efficiency, no charge sharing), and that the counter's
paralysis above the table's maximum fills it.
"""
from dataclasses import dataclass

import numpy as np
from PIL import Image, TiffImagePlugin

from lss_core import pilatus3

SERIAL = '2-0325'
FF_NAME = 'FF_p2-0325_E10000_T4500_vrf_m0p100.tif'
THRESHOLD_EV = 4500
ENERGY_EV = 10000
VRF = -0.121                  # what autogain chose at 4.5 keV (solved from the real cutoffs)
LUT_DIR = 'dec1775/ContinuousStandard_v1.1'


def table(vrf=VRF, threshold_ev=THRESHOLD_EV, energy_ev=ENERGY_EV, retrigger=True):
    """The ``pilatus3.RateTable`` for these settings."""
    return pilatus3.RateTable(vrf=vrf, thr_over_e=threshold_ev / energy_ev, folder=LUT_DIR, retrigger=retrigger,
                              residual_counts=0.0)


def count_cutoff(exposure_s, tab=None):
    """Camserver's Count_cutoff for an exposure, rounded as its header gives it."""
    return int(round((tab or table()).count_cutoff(exposure_s)))


def header_text(exposure_s, cutoff=None, thr=THRESHOLD_EV, ff=FF_NAME, retrigger=1, energy_ev=ENERGY_EV,
                vrf=VRF):
    """Camserver's header for one frame (the layout of the 200K's frames). ``cutoff`` None: from the table."""
    if cutoff is None:
        cutoff = count_cutoff(exposure_s, table(vrf, thr, energy_ev, bool(retrigger)))
    lines = ['# Pixel_size 172e-6 m x 172e-6 m', '# Silicon sensor, thickness 0.001000 m',
             '# Exposure_time %.7f s' % exposure_s, '# Exposure_period %.7f s' % exposure_s, '# Tau = 0 s',
             '# Count_cutoff %d counts' % cutoff, '# Threshold_setting: %d eV' % thr,
             '# Gain_setting: autog (vrf = 1.000)', '# N_excluded_pixels = 2',
             '# Excluded_pixels: badpix_mask.tif', '# Flat_field: %s' % ff,
             '# Trim_file: p%s_E%d_T%d.bin' % (SERIAL, energy_ev, thr), '# Image_path: /tmp/',
             '# Ratecorr_lut_directory: ContinuousStandard_v1.1', '# Retrigger_mode: %d' % retrigger,
             '# Wavelength %.5f A' % (pilatus3.HC_EV_A / energy_ev), '# Start_angle 0.0000 deg.']
    return '\r\n'.join(lines) + '\r\n'


@dataclass
class Frame:
    """One frame through camserver; arrays presented-oriented.

    ``incident`` the truth (photons per pixel); ``detected`` d; ``counter`` n; ``corrected`` c (after the clamp);
    ``stored`` what the TIFF holds; ``full`` the full counters; ``text`` the header."""
    incident: np.ndarray
    detected: np.ndarray
    counter: np.ndarray
    corrected: np.ndarray
    stored: np.ndarray
    full: np.ndarray
    exposure_s: float
    cutoff: int
    text: str

    @property
    def header(self):
        return pilatus3.parse_header(self.text)

    @property
    def peak_cps(self):
        """The highest incident rate on the frame (counts/s per pixel)."""
        return float(np.max(self.incident)) / self.exposure_s


def detect(incident, exposure_s, rng=None, poisson=False, vrf=VRF, threshold_ev=THRESHOLD_EV,
           energy_ev=ENERGY_EV):
    """Camserver's stored frame for true ``incident`` counts (presented, (487, 195)) in ``exposure_s``."""
    inc = np.asarray(incident, float)
    tab = table(vrf, threshold_ev, energy_ev)
    text = header_text(exposure_s, thr=threshold_ev, energy_ev=energy_ev, vrf=vrf)
    h = pilatus3.parse_header(text)
    ff = pilatus3.presented(pilatus3.flat_field(h))
    if ff.shape != inc.shape:
        raise ValueError('incident must have the presented frame shape %s, not %s' % (ff.shape, inc.shape))
    q = pilatus3.quantise(ff)
    alive = ff > 0
    with np.errstate(divide='ignore', invalid='ignore'):
        mean_d = np.where(alive, inc / ff, 0.0)
    if poisson:
        rng = rng if rng is not None else np.random.default_rng()
        d = rng.poisson(mean_d).astype(float)
    else:
        d = mean_d
    t = float(exposure_s)
    inc_t, obs_t = pilatus3._monotonic(*pilatus3.rate_table(tab.vrf, tab.thr_over_e, folder=tab.folder,
                                                            retrigger=tab.retrigger))
    beyond = d / t > inc_t[-1]                                    # past the table's maximum: paralysed
    n = np.floor(t * tab.observed(d / t) + 0.5)
    full = alive & (beyond | (n >= pilatus3.N_FULL))
    n = np.where(full, pilatus3.N_FULL, n)
    cut = count_cutoff(t, tab)
    c = np.floor(t * tab.incoming(n / t) + 0.5)
    c = np.where(full, cut - 1, np.minimum(c, cut - 1))
    stored = np.floor(q * c + 0.5)
    stored[~alive] = pilatus3.MASKED
    stored[pilatus3.presented(pilatus3.camserver_mask(h))] = pilatus3.MASKED
    return Frame(incident=inc, detected=d, counter=n, corrected=c, stored=stored.astype(np.int32), full=full,
                 exposure_s=t, cutoff=cut, text=text)


def write_frame(path, frame):
    """The TIFF as camserver writes it: file orientation, int32, the header in the ImageDescription."""
    info = TiffImagePlugin.ImageFileDirectory_v2()
    info[270] = frame.text
    Image.fromarray(np.ascontiguousarray(pilatus3.file_oriented(frame.stored).astype(np.int32))).save(
        str(path), tiffinfo=info)
    return str(path)
