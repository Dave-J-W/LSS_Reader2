"""A whole synthetic beamtime in one folder, sized for tests, benchmarks or stress runs (#398; owner, 2026-12-03:
"figure out how to make fake data of the most popular varieties and include that in a way that everyone can use
again").

    from synthetic import beamtime
    m = beamtime.make_beamtime(tmp_path, 'small', seed=0)       # a few seconds, a few tens of MB
    m = beamtime.cached('medium')                               # built once under $LSS_SYNTHETIC_CACHE, then reused
    for d in m.datasets:
        result = m.run(d)                                       # d.call, evaluated on a fresh Experiment of d.spec
        print(d.name, d.kind, d.frames, d.spectra, d.call)

A real beamtime folder holds several SPEC files that share one ``pilatus/`` (and ``vortex/``, ``pilatus1m/``)
folder, every frame named ``<SPEC file>_SCAN-<n>_<point>.tif``; this writes that, one SPEC file per kind of
experiment, each by an existing generator (docs/SYNTHETIC_DATA.md), so every file keeps the physics and the truth
of its generator:

========================  ===============================================  ===================================
data set (SPEC file)      what                                             generator
========================  ===============================================  ===================================
``xrr_water``, ``xrr_dppc``, ``xrr_film``
                          reflectivity series of three samples (bare       ``xrr``, ``xrr_scans``, ``xrr_images``
                          water, a DPPC monolayer, a 200 Å film with
                          Kiessig fringes), scans joined by absorbers
``gid``                   GID Det_Th scans at several Qz levels, pinhole   ``gid_pinhole``
                          geometry
``xfntr``                 fluorescence near total reflection, one MCA      ``xfntr``
                          file per Qz (a surface and a bulk ion)
``mca``                   an MCA series: a Zn line decaying in time on     ``mca``
                          the beam's scatter (12 keV)
``burn_xrr``              a reflectivity burn: one spot, the reflected     here, with ``synth``'s images
                          peak decaying as exp(-t/400 s)
``burn_gid``              a GID burn: the Bragg rod fading               here, with ``synth``'s images
``sh``                    sample-height scans (``a2scan sh oh``): the      here, NX layout
                          beam's rising edge through the sample
``dynamics``              an interleaved GID / MCA run with kinetics       ``interleaved``
``p1m``                   Pilatus 1M reflectivity scans                       ``pilatus1m``
``escan``                 an energy scan (``escan``) across an edge        here, as ``tests/test_exafs.py``
========================  ===============================================  ===================================

**Sizes** are the dataclasses of ``SIZES`` (one table; pass your own ``Size`` instead of a name):

* ``small``: for the quick suite: about 200 Pilatus frames, a few tens of spectra, a few tens of MB, written in
  seconds; frame files deflate-compressed (the pixels are identical to an uncompressed write; real frames are not
  compressed, only these are smaller);
* ``medium``: for benchmarks: about 530 frames and a few hundred spectra, a few hundred MB, uncompressed as the
  detector writes them;
* ``large``: for stress: thousands of frames (7 GID levels of 3 scans, burns of 400 frames, 20 height scans, a
  long interleaved run, an MCA series of 400 spectra), compressed.

**Manifest.** ``make_beamtime`` returns a ``Manifest`` and writes it as ``root/beamtime.json`` (paths relative to
the root, so the folder can be moved). Each ``DataSet`` lists its kind, SPEC file, scans, the call that reduces it
(a Python expression on ``exp``, an ``Experiment`` of that SPEC file, with ``np``, ``dynamics`` and ``exafs`` in
scope; ``Manifest.run`` evaluates it), its truth files (``root/truth/<name>.json``, and ``.csv`` for a curve), and
its size (frames, spectra, bytes). The truth files hold what the generator drew from: R(Qz) and the true join
factors of the reflectivity series, the rods and level scales of the GID set, the lines of the fluorescence sets,
the decay time of the burns, the beam's height of the height scans, the kinetics of the run, the spot of every 1M
frame, the absorption of the energy scan.

**What is invented.** Everything the generators invent (their docstrings say which parts copy a real layout);
the combination here is invented too: dates, the set of samples, the sizes. ``seed`` fixes every Poisson draw: the
same seed gives identical files (the tests hash them). Writes only under ``root`` (``cached``: under
``$LSS_SYNTHETIC_CACHE``).
"""
import json
import math
import os
import re
import shutil
import tempfile
import time
from dataclasses import asdict, dataclass, field, replace

import numpy as np
from PIL import Image, TiffImagePlugin

import synth
from synthetic import gid_pinhole as gp
from synthetic import interleaved as il
from synthetic import mca as mcas
from synthetic import pilatus1m as p1m
from synthetic import xfntr as xf
from synthetic import xrr, xrr_images, xrr_scans as xs

VERSION = 1                      # part of the cache key: change it when a generator's output changes
KINDS = ('xrr', 'gid', 'xfntr', 'mca', 'burn_xrr', 'burn_gid', 'sh', 'dynamics', 'pilatus1m', 'escan')
XRR_SAMPLES = ('water', 'dppc', 'film')
FILM_THICKNESS = 200.0           # Å: Kiessig period 2π/d = 0.031 Å⁻¹
XFNTR_WINDOW = (6.0, 7.4)        # keV: Fe Kα and Kβ of ``xfntr.Line``
MCA_ELEMENT, MCA_BEAM_KEV, MCA_WINDOW = 'Zn', 12.0, (8.2, 9.1)
ESCAN_LINE_KEV = 5.0
ESCAN_ABSORBER = 1
XFNTR_ABSFAC = 1.4247            # the reader's calibrated foil factor, as the call the manifest gives


@dataclass(frozen=True)
class Size:
    """How much of each kind a beamtime holds (frames or spectra per data set)."""
    name: str = 'custom'
    xrr_plan: tuple = ('standard', 2, 0.1)     # ('standard', scans, Qz max) or ('nx',): scans per reflectivity sample
    xrr_samples: tuple = XRR_SAMPLES
    gid_levels: int = 2
    gid_scans: int = 1                         # scans per level
    gid_points: int = 15                       # frames per scan
    xfntr_points: int = 8                      # spectra
    mca_spectra: int = 8
    mca_channels: int = 2048
    burn_xrr_frames: int = 11
    burn_gid_frames: int = 11
    sh_scans: int = 3
    sh_points: int = 11
    dynamics: tuple = (('cycles', 2), ('gid_frames', 3), ('mca_points', 3), ('map_scans', 1), ('map_points', 3),
                       ('xfntr_points', 3), ('block_every', 1), ('pre_maps', 1))     # interleaved.Protocol fields
    p1m_kinds: tuple = ('moving',)
    p1m_override: tuple = (('qz', (0.04, 0.08, 0.12)),)
    escan_scans: int = 1
    escan_points: int = 12
    compress: bool = True


SIZES = {
    'small': Size('small'),
    'medium': Size('medium', xrr_plan=('standard', 3, 0.2), gid_levels=3, gid_scans=2, gid_points=17, xfntr_points=24,
                   mca_spectra=60, burn_xrr_frames=50, burn_gid_frames=50, sh_scans=4, sh_points=21, dynamics=(),
                   p1m_kinds=('moving', 'following', 'reversed'), p1m_override=(), escan_scans=2, escan_points=60,
                   compress=False),
    'large': Size('large', xrr_plan=('standard', 5, 0.6), gid_levels=7, gid_scans=3, gid_points=41, xfntr_points=60,
                  mca_spectra=400, burn_xrr_frames=400, burn_gid_frames=400, sh_scans=20, sh_points=21,
                  dynamics=(('cycles', 12), ('gid_frames', 10), ('mca_points', 8), ('map_points', 9),
                            ('block_every', 3)),
                  p1m_kinds=('moving', 'following', 'reversed'), p1m_override=(), escan_scans=4, escan_points=150,
                  compress=True),
}


def resolve(size):
    if isinstance(size, Size):
        return size
    if size not in SIZES:
        raise ValueError('size %r: one of %s, or a Size' % (size, ', '.join(SIZES)))
    return SIZES[size]


# ---- the manifest -----------------------------------------------------------------------------------------------
@dataclass
class DataSet:
    name: str                  # also the SPEC file's name
    kind: str                  # one of KINDS
    spec: str                  # SPEC file, relative to the root
    scans: list
    call: str                  # a Python expression on ``exp`` (module docstring)
    truth: list                # truth files, relative to the root
    frames: int = 0
    spectra: int = 0
    bytes: int = 0
    seconds: float = 0.0       # time to write
    info: dict = field(default_factory=dict)


@dataclass
class Manifest:
    root: str
    size: str
    seed: int
    version: int
    datasets: list
    table: dict = field(default_factory=dict)       # the Size as written
    seconds: float = 0.0
    complete: bool = True

    @property
    def frames(self):
        return sum(d.frames for d in self.datasets)

    @property
    def spectra(self):
        return sum(d.spectra for d in self.datasets)

    @property
    def bytes(self):
        return sum(d.bytes for d in self.datasets)

    def get(self, name):
        for d in self.datasets:
            if d.name == name:
                return d
        raise KeyError(name)

    def spec_path(self, d):
        return os.path.join(self.root, (self.get(d) if isinstance(d, str) else d).spec)

    def experiment(self, d):
        from lss_core.experiment import Experiment
        return Experiment(self.spec_path(d))

    def run(self, d, exp=None):
        """The data set's call, evaluated on a fresh ``Experiment`` (or ``exp``)."""
        from lss_core import dynamics, exafs
        d = self.get(d) if isinstance(d, str) else d
        exp = exp or self.experiment(d)
        return eval(d.call, {'exp': exp, 'np': np, 'dynamics': dynamics, 'exafs': exafs})

    def to_json(self):
        d = asdict(self)
        d.pop('root')
        return json.dumps(d, indent=1, default=_jsonable)

    def save(self):
        with open(os.path.join(self.root, 'beamtime.json'), 'w', encoding='utf-8') as f:
            f.write(self.to_json())

    @classmethod
    def load(cls, root):
        with open(os.path.join(str(root), 'beamtime.json'), encoding='utf-8') as f:
            d = json.load(f)
        d['datasets'] = [DataSet(**x) for x in d['datasets']]
        return cls(root=str(root), **d)

    def check(self):
        """Problems with the folder as the manifest describes it (an empty list when it is whole)."""
        bad = []
        if not self.complete:
            bad.append('manifest marked incomplete')
        for d in self.datasets:
            if not os.path.exists(os.path.join(self.root, d.spec)):
                bad.append('%s: SPEC file missing' % d.name)
                continue
            f, s, b = _measure(self.root, d.name, d.spec, d.truth)
            if (f, s) != (d.frames, d.spectra) or b != d.bytes:
                bad.append('%s: %d frames, %d spectra, %d bytes on disk; manifest says %d, %d, %d'
                           % (d.name, f, s, b, d.frames, d.spectra, d.bytes))
        return bad


def _jsonable(x):
    if isinstance(x, (np.integer,)):
        return int(x)
    if isinstance(x, (np.floating,)):
        return float(x)
    if isinstance(x, np.ndarray):
        return x.tolist()
    if isinstance(x, (set, tuple)):
        return list(x)
    raise TypeError('not JSON: %r' % (x,))


def _measure(root, name, spec, truth_files):
    """(frames, spectra, bytes) of the files of data set ``name``."""
    tif = re.compile(r'^%s_SCAN-\d+_\d+\.tif$' % re.escape(name))
    mca = re.compile(r'^%s_\d+_mca$' % re.escape(name))
    frames = spectra = size = 0
    for sub in ('pilatus', 'pilatus1m', 'vortex'):
        folder = os.path.join(root, sub)
        if not os.path.isdir(folder):
            continue
        for n in sorted(os.listdir(folder)):
            p = os.path.join(folder, n)
            if sub != 'vortex' and tif.match(n):
                frames += 1
                size += os.path.getsize(p)
            elif sub == 'vortex' and mca.match(n):
                with open(p, encoding='utf-8', errors='replace') as f:
                    spectra += sum(1 for line in f if line.startswith('#@CTIME'))
                size += os.path.getsize(p)
    for rel in [spec] + list(truth_files):
        size += os.path.getsize(os.path.join(root, rel))
    return frames, spectra, size


def _recompress(root, name):
    """Re-save the TIFF frames of ``name`` deflate-compressed (identical pixels, as the reader reads them)."""
    for sub in ('pilatus', 'pilatus1m'):
        folder = os.path.join(root, sub)
        if not os.path.isdir(folder):
            continue
        for n in sorted(os.listdir(folder)):
            if n.startswith(name + '_SCAN-') and n.endswith('.tif'):
                p = os.path.join(folder, n)
                with Image.open(p) as im:
                    im.load()
                    img = im.copy()
                    desc = im.tag_v2.get(270)          # a camserver header (synthetic.camserver) is kept
                kw = {}
                if desc is not None:
                    info = TiffImagePlugin.ImageFileDirectory_v2()
                    info[270] = desc
                    kw['tiffinfo'] = info
                img.save(p, compression='tiff_adobe_deflate', **kw)


def _write_truth(root, name, obj, csv=None):
    os.makedirs(os.path.join(root, 'truth'), exist_ok=True)
    rel = ['truth/%s.json' % name]
    with open(os.path.join(root, rel[0]), 'w', encoding='utf-8') as f:
        json.dump(obj, f, indent=1, default=_jsonable)
    if csv is not None:
        arr, header = csv
        rel.append('truth/%s.csv' % name)
        np.savetxt(os.path.join(root, rel[1]), arr, delimiter=',', header=header, comments='# ')
    return rel


# ---- the data sets ----------------------------------------------------------------------------------------------
def _xrr(root, size, seed, k, sample, camserver=False):
    name = 'xrr_' + sample
    sig = dict(film=lambda: xrr.film(FILM_THICKNESS), water=xrr.bare_water, dppc=xrr.dppc)[sample]()
    plan = xs.nx_like_plan() if size.xrr_plan[0] == 'nx' else xs.standard_plan(size.xrr_plan[1], size.xrr_plan[2])
    bl = replace(xs.Beamline(), **xs.REAL_MONITOR)
    data = xs.measure(sig, plan, beamline=bl, errors='counting+monitor', seed=10 * seed + k)
    spec = xrr_images.render(data, root, name, seed=10 * seed + k, camserver=camserver)
    qz = np.linspace(0.01, float(max(r.qz.max() for r in data.scans.values())), 400)
    truth = dict(sample=sample, thickness_A=FILM_THICKNESS if sample == 'film' else None, plan=list(size.xrr_plan),
                 scans=sorted(data.scans), true_join_factors={str(j): float(v) for j, v in data.true_join_factors().items()},
                 kiessig_period=xrr.kiessig_period(FILM_THICKNESS) if sample == 'film' else None,
                 absorbers={str(n): int(r.absorber) for n, r in data.scans.items()})
    files = _write_truth(root, name, truth, (np.column_stack([qz, data.truth(qz)]), 'true reflectivity: Qz (1/A), R'))
    scans = sorted(data.scans)
    return spec, scans, 'exp.reflectivity(%s)' % scans, files, dict(sample=sample, points=[len(data.scans[n].qz) for n in scans])


def _gid(root, size, seed, k):
    spec, t = gp.make_set(root, 'gid', levels=size.gid_levels, scans_per_level=size.gid_scans, points=size.gid_points,
                          seed=seed, level_scales=[1.0 - 0.15 * i for i in range(size.gid_levels)],
                          compress=size.compress)
    truth = dict(levels=t.levels, scans={str(n): s for n, s in t.scans.items()}, constants=t.constants,
                 rods=[asdict(r) for r in t.truth.rods], diffuse=t.truth.diffuse,
                 true_factors={str(n): v for n, v in t.true_factors().items()},
                 note='map = first scan scale x T(2theta, beta) x mean monitor; GIDTruth.binned_map gives it binned')
    files = _write_truth(root, 'gid', truth)
    scans = t.scan_numbers()
    return spec, scans, 'exp.gid(%s)' % scans, files, dict(levels=size.gid_levels, scans_per_level=size.gid_scans)


def _xfntr(root, size, seed, k):
    qz = np.round(np.linspace(0.006, 0.04, size.xfntr_points), 4)
    counts, t = xf.measure(qz, xf.Sample(1.0, 2e-4), seed=10 * seed + k)
    spec = xf.write_dataset(root, counts, t, name='xfntr')
    files = _write_truth(root, 'xfntr', dict(window_keV=XFNTR_WINDOW),
                         (np.column_stack([t.qz, t.line_counts]), 'expected counts in the fluorescence line: Qz (1/A), counts'))
    scans = list(range(1, len(qz) + 1))
    return spec, scans, 'exp.fluorescence(%s, window=%s, absfac=%s)' % (scans, XFNTR_WINDOW, XFNTR_ABSFAC), files, {}


def _mca(root, size, seed, k):
    n = size.mca_spectra
    rng = np.random.default_rng([seed, k])
    beam = mcas.Beam(energy=MCA_BEAM_KEV, compton_core=0.2)
    photons = 2000.0 * np.exp(-np.arange(n) / (n / 2.0))
    spectra = [mcas.spectrum({MCA_ELEMENT: float(p)}, elastic=2.0e4, beam=beam, detector=mcas.Detector(),
                             background=0.5, channels=size.mca_channels) for p in photons]
    counts = [rng.poisson(s.expected).astype(float) for s in spectra]
    spec = mcas.write_dataset(root, spectra, counts, qz=np.full(n, 0.02), monitor=1e6, name='mca')
    files = _write_truth(root, 'mca', dict(element=MCA_ELEMENT, beam_keV=MCA_BEAM_KEV, window_keV=MCA_WINDOW,
                                           channels=size.mca_channels),
                         (np.column_stack([np.arange(1, n + 1), photons]), 'true K photons of the line: scan, photons'))
    scans = list(range(1, n + 1))
    return spec, scans, 'exp.fluorescence(%s, window=%s)' % (scans, MCA_WINDOW), files, {}


BURN_TAU, BURN_CTIME = synth.BURN_TAU, synth.BURN_CTIME


def _burn(root, size, seed, k, gid):
    name = 'burn_gid' if gid else 'burn_xrr'
    n = size.burn_gid_frames if gid else size.burn_xrr_frames
    rng = np.random.default_rng([seed, k])
    z = np.zeros(n)
    peak = (synth.PIL_H - synth.DB_X - 1, synth.DB_Y)
    imgs, sums = [], []
    for j in range(n):
        if gid:
            mu = synth.gid_burn_image(synth.GID_ROD['amplitude'] * np.exp(-j * BURN_CTIME / BURN_TAU))
        else:
            mu = synth.pilatus_image(peak=peak, amplitude=2.0e5 * np.exp(-j * BURN_CTIME / BURN_TAU))
        img = rng.poisson(mu)
        imgs.append(img)
        sums.append(float(img.sum()))
    if gid:
        cols = ['In_Ht', 'H', 'K', 'L', 'Det_Th', 'Seconds', 'Monc', 'Pilatus']
        rows = np.column_stack([z, z, z, z + 0.02, z + synth.GID_BURN_DTH, z + BURN_CTIME, z + synth.MONITOR, sums])
    else:
        cols = ['In_Ht', 'H', 'K', 'L', 'Seconds', 'Monc', 'Pilatus']
        rows = np.column_stack([z, z, z, z + 0.05, z + BURN_CTIME, z + synth.MONITOR, sums])
    text = synth.spec_scan(1, name, cols, rows, command='ascan  ih 0 0  %d %g' % (n - 1, BURN_CTIME))
    os.makedirs(os.path.join(root, 'pilatus'), exist_ok=True)
    spec = synth.write_spec(os.path.join(root, name), [text])
    for j, img in enumerate(imgs):
        gp.write_frame(os.path.join(root, 'pilatus', '%s_SCAN-1_%04d.tif' % (name, j)), img, compress=size.compress)
    files = _write_truth(root, name, dict(tau_s=BURN_TAU, count_time_s=BURN_CTIME, frames=n, geometry='GID' if gid else 'reflectivity',
                                          decay='exp(-t/tau) on the Bragg rod' if gid else 'exp(-t/tau) on the reflected peak'))
    return spec, [1], 'exp.burn(1)', files, dict(tau_s=BURN_TAU)


SH_COLUMNS = ['Sample_H', 'Out_Ht', 'H', 'K', 'L', 'Epoch', 'Monb', 'Monp', 'Pil300K', 'Vortex', 'Apex2', 'YAP',
              'Pilatus1M', 'Mond', 'PSD', 'Seconds', 'Monc', 'Pilatus']
SH_SIGMA_MM = 0.013            # the beam's vertical σ at the sample: the height √(2π)σ = 0.0326 mm (NX school: 0.033)


def _sh(root, size, seed, k):
    from scipy.stats import norm
    name = 'sh'
    rng = np.random.default_rng([seed, k])
    os.makedirs(os.path.join(root, 'pilatus'), exist_ok=True)
    n = size.sh_points
    texts, sigmas, edges = [], [], []
    epoch = gp.T0_EPOCH + 600.0
    peak = (synth.PIL_H - synth.DB_X - 1, synth.DB_Y)
    rr, cc = np.mgrid[0:synth.PIL_W, 0:synth.PIL_H].astype(float)
    kernel = np.exp(-((cc - peak[0]) ** 2 + (rr - peak[1]) ** 2) / 2.0 / synth.PEAK_SIGMA ** 2)
    kernel /= kernel.sum()
    for s in range(size.sh_scans):
        sigma = SH_SIGMA_MM * (1 + 0.08 * ((s % 3) - 1))
        c1 = -2.24 + 0.004 * ((s % 5) - 2)
        c2 = c1 + 0.08
        x = np.linspace(-2.2785, -2.1185, n)
        shape = 0.03 + norm.cdf((x - c1) / sigma) * norm.cdf((c2 - x) / 0.013)
        mon = np.round(1e5 * (1 + 0.003 * rng.standard_normal(n)))
        rows = []
        for i in range(n):
            img = rng.poisson(5e4 * shape[i] * kernel)
            gp.write_frame(os.path.join(root, 'pilatus', '%s_SCAN-%d_%04d.tif' % (name, s + 1, i)), img, size.compress)
            rows.append([x[i], -1.3711936 + 0.32 * i / max(n - 1, 1), 0, 3.14e-08, 0.0179905, epoch - gp.T0_EPOCH + 2 * i,
                         0, 0.0025 * mon[i], 29, 29254, 0, 0, 0, 0, 0, 1, mon[i], float(img.sum())])
        motors = dict(In_Rot=0.1018, Det_Th=0.0, Sample_H=x[0], Out_Rot=0.1016, S1T=0.00796535, S1B=0.00796535,
                      S4L=5.0, S4R=5.0, S4T=2.0, S4B=2.0, S5L=8.49986, S5R=8.49986, Absorber=52.0, Sample_X=18.0)
        texts.append(gp.scan_text(s + 1, 'a2scan  sh %g %g  oh %g %g  %d 1' % (x[0], x[-1], rows[0][1], rows[-1][1], n - 1),
                                  epoch, 1.0, SH_COLUMNS, rows, motors, qz=0.0179905, hk=(0.0, 3.14e-08),
                                  image='%s_SCAN-%d_0000.tif' % (name, s + 1), absorber=52))
        sigmas.append(sigma)
        edges.append(c1)
        epoch += 2 * n + 60
    spec = os.path.join(root, name)
    with open(spec, 'w', newline='\n') as f:
        f.write(gp.file_header(name))
        f.writelines(texts)
    files = _write_truth(root, name, dict(sigma_mm=sigmas, rising_edge_mm=edges, s1_gap_mm=0.0159307,
                                          height_mm=[math.sqrt(2 * math.pi) * s for s in sigmas],
                                          note='the beam height the dose takes is sqrt(2 pi) sigma (invariant I42)'))
    scans = list(range(1, size.sh_scans + 1))
    return spec, scans, 'exp.beam_height(%s)' % scans, files, dict(height_mm=math.sqrt(2 * math.pi) * SH_SIGMA_MM)


def _dynamics(root, size, seed, k):
    pr = il.Protocol(**dict(size.dynamics))
    spec, t = il.make_run(root, preset='ordering', name='dynamics', seed=10 * seed + k, protocol=pr)
    files = _write_truth(root, 'dynamics', dict(preset=t.preset, protocol=asdict(pr), scans=t.scans, gid=t.gid, mca=t.mca,
                                                det_th=t.dth))
    scans = [n for n, _ in t.scans]
    return spec, scans, 'dynamics.run(exp, list(exp.scans))', files, dict(preset=t.preset, kinds=sorted(set(kd for _, kd in t.scans)))


def _p1m(root, size, seed, k):
    spec, frames = p1m.make_run(root, name='p1m', kinds=size.p1m_kinds, seed=10 * seed + k, **dict(size.p1m_override))
    truth = [{kk: v for kk, v in asdict(f).items() if kk != 'path'} for f in frames]
    files = _write_truth(root, 'p1m', dict(kinds=list(size.p1m_kinds), frames=truth))
    scans = list(range(1, len(size.p1m_kinds) + 1))
    return (spec, scans, "[exp.reflectivity([n], errors='legacy', rrf=False, low_qz_slit=False) for n in %s]" % scans,
            files, dict(kinds=list(size.p1m_kinds)))


def _mu_true(e):
    """An edge-like step at 6.3 keV with a wiggle above: any smooth shape does (as tests/test_exafs.py)."""
    return 1e-3 * (1.0 + 0.8 / (1.0 + np.exp(-(e - 6.3) / 0.005)) + 0.05 * np.sin((e - 6.3) * 80) * (e > 6.3))


def _escan(root, size, seed, k):
    from lss_core import absorbers as absmod
    name = 'escan'
    rng = np.random.default_rng([seed, k])
    os.makedirs(os.path.join(root, 'vortex'), exist_ok=True)
    E = np.round(np.linspace(6.06, 6.68, size.escan_points), 4)
    chan = int(round(ESCAN_LINE_KEV / il.CALIB[1]))
    columns = ['en', 'H', 'K', 'L', 'Epoch', 'Seconds', 'Monc', 'Monb', 'Vortex']
    motors = {m: 0.0 for m in il.MOTORS}
    motors['Absorber'] = ESCAN_ABSORBER
    text = il.file_header(name, il.T0_EPOCH)
    ctime = 2.0
    att = np.array([absmod.attenuation(absmod.for_energy(e)[0], ESCAN_ABSORBER) for e in E])
    for n in range(1, size.escan_scans + 1):
        mon = (2e5 * (1 + 0.1 * np.sin(np.arange(len(E)) + n))).astype(int)
        counts = rng.poisson(_mu_true(E) * mon / att * 0.95 * 1000).astype(float)    # the line's counts, scaled up to be countable
        spectra = []
        for c in counts:
            y = np.zeros(1200)
            y[chan] = c
            spectra.append(y)
        epochs = [il.T0_EPOCH + 100 * n + 3.0 * j for j in range(len(E))]
        mca = '%s_%d_mca' % (name, n)
        il.mca_file(os.path.join(root, 'vortex', mca), name, n, epochs, spectra, ctime, mon * 1000, energies=E)
        rows = [[E[j], 0, 0, 0.016, epochs[j] - il.T0_EPOCH, ctime, mon[j] * 1000, mon[j] * 1000, counts[j]] for j in range(len(E))]
        t = il.scan_text(n, 'escan 6.21 6.06 6.68 2 0.000000', il.T0_EPOCH + 100 * n, ctime, motors, columns, rows, mca=mca)
        text += t.replace('#A Absorber 0', '#A Absorber %d' % ESCAN_ABSORBER).replace(
            '#W Wavelength %g' % il.WAVELENGTH, '#W Wavelength %g' % (12.398419843320026 / 6.21))
    spec = os.path.join(root, name)
    with open(spec, 'w', newline='\n') as f:
        f.write(text)
    files = _write_truth(root, name, dict(line_keV=ESCAN_LINE_KEV, absorber=ESCAN_ABSORBER, edge_keV=6.3,
                                          note='counts = mu(E) x monitor / A(E) x 0.95 x 1000 (monitor and counts scaled alike)'),
                         (np.column_stack([E, _mu_true(E)]), 'true mu(E): energy (keV), mu'))
    scans = list(range(1, size.escan_scans + 1))
    return spec, scans, "exafs.exafs(exp, %s, window=(%g, %g), absorbers='point', errors='legacy')" % (
        scans, ESCAN_LINE_KEV - 0.2, ESCAN_LINE_KEV + 0.2), files, {}


def _builders(size, camserver=False):
    out = []
    for i, sample in enumerate(size.xrr_samples):
        out.append(('xrr_' + sample, 'xrr', lambda r, s, sd, k, smp=sample: _xrr(r, s, sd, k, smp, camserver)))
    out += [('gid', 'gid', _gid), ('xfntr', 'xfntr', _xfntr), ('mca', 'mca', _mca),
            ('burn_xrr', 'burn_xrr', lambda r, s, sd, k: _burn(r, s, sd, k, False)),
            ('burn_gid', 'burn_gid', lambda r, s, sd, k: _burn(r, s, sd, k, True)),
            ('sh', 'sh', _sh), ('dynamics', 'dynamics', _dynamics), ('p1m', 'pilatus1m', _p1m),
            ('escan', 'escan', _escan)]
    return out


def make_beamtime(root, size='small', seed=0, kinds=None, camserver=False):
    """Write the beamtime into ``root`` (created; existing files of the same names are overwritten) and its
    ``beamtime.json``. ``size``: a name of ``SIZES`` or a ``Size``; ``kinds``: a subset of ``KINDS`` (default all).
    ``camserver``: the reflectivity frames written as the PILATUS3 200K's camserver would (``xrr_images.render``,
    ``synthetic.camserver``); not part of ``cached``'s key, so ``cached`` data sets never have it.
    Returns the ``Manifest``."""
    sz = resolve(size)
    root = str(root)
    kinds = KINDS if kinds is None else tuple(kinds)
    for kd in kinds:
        if kd not in KINDS:
            raise ValueError('kind %r: one of %s' % (kd, ', '.join(KINDS)))
    os.makedirs(root, exist_ok=True)
    t00 = time.time()
    datasets = []
    for k, (name, kind, build) in enumerate(_builders(sz, camserver)):
        if kind not in kinds:
            continue
        t0 = time.time()
        spec, scans, call, truth_files, info = build(root, sz, int(seed), k)
        if sz.compress and kind in ('xrr', 'dynamics', 'pilatus1m'):
            _recompress(root, name)
        frames, spectra, nbytes = _measure(root, name, os.path.relpath(spec, root), truth_files)
        datasets.append(DataSet(name, kind, os.path.relpath(spec, root), list(map(int, scans)), call, truth_files,
                                frames, spectra, nbytes, round(time.time() - t0, 2), info))
    m = Manifest(root, sz.name, int(seed), VERSION, datasets, json.loads(json.dumps(asdict(sz))), round(time.time() - t00, 2), True)
    m.save()
    return m


# ---- the cache --------------------------------------------------------------------------------------------------
def cache_root():
    return os.environ.get('LSS_SYNTHETIC_CACHE') or os.path.join(tempfile.gettempdir(), 'lss_synthetic_cache')


def cache_path(size='small', seed=0):
    name = size.name if isinstance(size, Size) else size
    return os.path.join(cache_root(), 'beamtime-v%d-%s-s%d' % (VERSION, name, int(seed)))


def cached(size='small', seed=0, kinds=None):
    """The beamtime of ``size`` and ``seed``, built once into a folder keyed by ``VERSION``, size and seed under
    ``$LSS_SYNTHETIC_CACHE`` (default ``lss_synthetic_cache`` in the system's temp folder) and reused afterwards;
    an incomplete folder (no ``beamtime.json``, a missing or changed file) is removed and rebuilt. The build goes
    to a private folder that is renamed into place, so two processes cannot leave a half-built one. ``kinds`` is
    part of the key only through the manifest: a cached folder built with other kinds is rebuilt. Returns the
    ``Manifest``; ``Manifest.root`` is where the files are. Tests write only under ``tmp_path``: they call
    ``make_beamtime`` there."""
    final = cache_path(size, seed)
    want = None if kinds is None else sorted(kinds)

    def usable():
        try:
            m = Manifest.load(final)
        except (OSError, ValueError, KeyError, TypeError):
            return None
        if m.version != VERSION or m.check():
            return None
        if want is not None and sorted(set(d.kind for d in m.datasets)) != want:
            return None
        return m
    m = usable()
    if m is not None:
        return m
    os.makedirs(cache_root(), exist_ok=True)
    if os.path.exists(final):
        shutil.rmtree(final, ignore_errors=True)
    tmp = tempfile.mkdtemp(prefix=os.path.basename(final) + '.tmp-', dir=cache_root())
    try:
        make_beamtime(tmp, size, seed, kinds)
        try:
            os.rename(tmp, final)
        except OSError:                   # another process won: use its folder
            shutil.rmtree(tmp, ignore_errors=True)
    except BaseException:
        shutil.rmtree(tmp, ignore_errors=True)
        raise
    m = usable()
    if m is None:
        raise RuntimeError('the cached beamtime in %s is not whole after building' % final)
    return m
