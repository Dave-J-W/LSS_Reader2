"""A synthetic interleaved GID / MCA run in the real file layout, with known kinetics, for the Dynamics tab
(F115, #206).

`synthetic.dynamics` (GUI manager) is the small core-test run: one rod, one line, `getandsave_mca` scans
with a bare header. This one is the fuller run: alignment scans, MCA steps as `ascan` with full headers,
Det_Th maps and XFNTR blocks, and presets with other elements and peaks.

The experiment the tab is for alternates detectors on one spot: a GID step (Pilatus 200K frames, several
at a fixed Det_Th), then an MCA step (Vortex spectra, a per-point MCA file beside the SPEC file), then GID,
MCA and so on, with alignment scans between them. At intervals the cycles stop for Det_Th maps (a patched
GID map) and XFNTR scans; such a block also ends the run.

**Format.** The file layout copies real 15-ID-C files: the SPEC header lines (`#O`/`#P` motor names, then the
values on the bare `#` line after each; `#W #M #A #B0 #B1 #V #N #L`), each point's `Epoch` (seconds since the
file's `#E`, as in real files) and `Seconds`, the
last `#L` column being the scan's own detector (`Pilatus` or `Vortex`), and the per-point MCA files
`vortex/<spec>_<scan>_mca`. Those hold one `mca_save_point` block per point, with
`#T #Q #Energy #Monc #@MCA #@CHANN #@CTIME #@CALIB #N #L` and `@A` lines continued with `\\`. A real
file can hold fewer blocks than its scan has points, and `drop_spectra` reproduces that. Everything else
here is invented: the protocol's sizes, times, energies, elements, peaks and kinetics. They copy no
measurement.

    from synthetic import interleaved
    spec, truth = interleaved.make_run(tmp_path, preset='ordering', seed=1)
    truth.gid      # one row per GID-step frame: time (s), scan, point, and per peak area, centre, fwhm, height
    truth.mca      # one row per MCA-step spectrum: time (s), scan, point, and per element its K photons
    truth.scans    # (scan, kind) in file order: 'align', 'gid', 'mca', 'map', 'xfntr'
    truth.peak_at(t), truth.line_at(t)      # the kinetics themselves

Presets (``PRESETS``) differ in their dynamics, elements and GID peaks:

* ``'ordering'``: one peak grows from nothing (a sigmoid in time), narrows and shifts to higher Qxy; Br
  is taken up while Zn is released.
* ``'two_phase'``: peak A fades exponentially while peak B, at a lower Qxy, appears after a delay. Fe holds
  steady and Cu grows linearly.
* ``'melting'``: two peaks broaden and lose height, at constant area for a while and then fading, while
  their centres move apart. Ga decays and Ni steps up halfway.

**Truth in Qxy.** A frame is drawn in columns. Column c sits at
2θ = Det_Th + arctan((c − c0)·p/D_p), the reader's horizontal-cut transform (`lss_core.cuts`), and its Qxy
is 4π sin(θ)/λ, the cut's 'Q' axis (exact Qxy only at α = β = 0, as `lss_core.cuts` says). Each peak is a
Gaussian in Qxy of the given FWHM and area (counts per frame summed over its rows, at the frame's monitor).
It stands on a Bragg rod from the horizon row up, with diffuse scatter and a flat background, as in
`synth.gid_burn_image`.
"""
import math
import os
import time as _time
from dataclasses import dataclass, field

import numpy as np

import synth
from synthetic import mca as mcas

ENERGY_KEV = 15.0
WAVELENGTH = 12.398419843320026 / ENERGY_KEV           # Å
S2D = 600.0                # sample → detector, mm (#B1 3rd)
DP = 270.0                 # S4 → detector, mm (#B1 4th): the pinhole distance
C0 = 97.0                  # direct-beam column, reader orientation
R0 = 100.0                 # direct-beam row (the horizon)
PIXEL_MM = 0.172
MONITOR = 2.0e5
GID_DTH = 11.3             # Det_Th of the GID steps (deg): the direct-beam column then sits at Qxy 1.50
T0_EPOCH = 1794700800.0    # 2026-11-15 00:00 UTC; any start does
CALIB = (0.0, 0.005, 0.0)  # keV per channel (a + b·c + c·c²)
CHANNELS = 4096

MOTORS = ('Chi', 'In_Ht', 'In_Rot', 'Sample_H', 'Det_Th', 'Out_Ht', 'Out_Rot', 'Two_Thet',
          'Phi', 'Sample_X', 'Absorber', 'S1T', 'S1B', 'S1L', 'S1R', 'S4L',
          'S4R', 'S4T', 'S4B', 'S5L', 'S5R', 'en')


# ---- kinetics --------------------------------------------------------------------------------------------
def sigmoid(t, t_half, width):
    return 1.0 / (1.0 + np.exp(-(np.asarray(t, float) - t_half) / width))


def expo(t, tau):
    return np.exp(-np.asarray(t, float) / tau)


@dataclass
class Peak:
    """A GID peak: area (counts per frame), centre (Å⁻¹) and FWHM (Å⁻¹) as functions of time u, in units of
    ``Protocol.time_unit``."""
    name: str
    area: object
    centre: object
    fwhm: object

    def at(self, t):
        a, c, w = float(self.area(t)), float(self.centre(t)), float(self.fwhm(t))
        return dict(area=a, centre=c, fwhm=w, height=a / (w / 2.354820045 * math.sqrt(2 * math.pi)) if w > 0 else 0.0)


@dataclass
class Preset:
    peaks: tuple
    lines: dict                 # element -> K photons per spectrum (at the spectrum's monitor) as a function of u
    elastic: float = 3.0e4      # Rayleigh photons per spectrum
    note: str = ''


PRESETS = {
    'ordering': Preset(
        peaks=(Peak('A', lambda t: 6.0e4 * sigmoid(t, 1.2, 0.35),
                    lambda t: 1.505 + 0.012 * (1 - expo(t, 1.5)),
                    lambda t: 0.012 + 0.020 * expo(t, 1.0)),),
        lines={'Br': lambda t: 400 + 5000 * (1 - expo(t, 1.0)),
               'Zn': lambda t: 300 + 3000 * expo(t, 0.8)},
        note='one peak grows (sigmoid), narrows and shifts up; Br taken up, Zn released'),
    'two_phase': Preset(
        peaks=(Peak('A', lambda t: 5.0e4 * expo(t, 1.0), lambda t: 1.525 + 0 * t, lambda t: 0.015 + 0 * t),
               Peak('B', lambda t: 4.0e4 * sigmoid(t, 1.8, 0.25), lambda t: 1.465 + 0 * t,
                    lambda t: 0.018 + 0 * t)),
        lines={'Fe': lambda t: 2500 + 0 * t, 'Cu': lambda t: 500 + 1500 * t / 3},
        note='peak A fades, peak B appears later at lower Qxy; Fe steady, Cu grows linearly'),
    'melting': Preset(
        peaks=(Peak('A', lambda t: 4.0e4 * np.where(t < 1.5, 1.0, expo(t - 1.5, 0.7)),
                    lambda t: 1.480 - 0.006 * t / 3, lambda t: 0.010 + 0.020 * t / 3),
               Peak('B', lambda t: 2.5e4 * np.where(t < 1.5, 1.0, expo(t - 1.5, 0.7)),
                    lambda t: 1.540 + 0.006 * t / 3, lambda t: 0.012 + 0.018 * t / 3)),
        lines={'Ga': lambda t: 600 + 3000 * expo(t, 1.2), 'Ni': lambda t: 800 + 1200 * (t > 1.5)},
        note='two peaks broaden and fade while moving apart; Ga decays, Ni steps up halfway'),
}


# ---- geometry and frames ---------------------------------------------------------------------------------
def column_q(dth_deg, ncols=synth.PIL_H, c0=C0, dp=DP, wavelength=WAVELENGTH):
    """Qxy (Å⁻¹, the cut's 4π sin θ/λ) of every column at Det_Th ``dth_deg``."""
    tth = math.radians(dth_deg) + np.arctan((np.arange(ncols) - c0) * PIXEL_MM / dp)
    return 4 * np.pi * np.sin(tth / 2) / wavelength


ROD = dict(horizon=int(R0), decay=60.0)


def gid_frame(peaks, dth_deg, background=2.0, diffuse=4.0):
    """Expected frame (rows × columns, as the reader returns it) with ``peaks`` (dicts from Peak.at).
    A peak's area is its counts summed over all rows and columns."""
    q = column_q(dth_deg)
    dq = np.abs(np.gradient(q))
    rows = np.arange(synth.PIL_W, dtype=float)
    above = rows >= ROD['horizon']
    shape = np.where(above, np.exp(-(rows - ROD['horizon']) / ROD['decay']), 0.0)
    shape = shape / shape.sum()
    prof = np.zeros_like(q)
    for p in peaks:
        if p['area'] <= 0:
            continue
        s = p['fwhm'] / 2.354820045
        prof += p['area'] * np.exp(-0.5 * ((q - p['centre']) / s) ** 2) / (s * math.sqrt(2 * math.pi)) * dq
    diff = diffuse * np.where(above, np.exp(-(rows - ROD['horizon']) / (3 * ROD['decay'])), 0.0)
    return background + shape[:, None] * prof[None, :] + diff[:, None]


# ---- SPEC text -------------------------------------------------------------------------------------------
def _date(epoch):
    return _time.strftime('%a %b %d %H:%M:%S %Y', _time.gmtime(epoch))


def _pblock(values):
    out = []
    names = list(MOTORS)
    for k in range(0, len(names), 8):
        chunk = names[k:k + 8]
        out.append('#P%d %s' % (k // 8, ' '.join('%-8s' % n for n in chunk)))
        out.append('#    ' + ' '.join('%g' % values[n] for n in chunk))
    return out


def file_header(name, epoch):
    lines = ['#F %s' % name, '#E %d' % int(epoch), '#D %s' % _date(epoch), '#C synthetic  User = user']
    names = list(MOTORS)
    for k in range(0, len(names), 8):
        lines.append('#O%d %s' % (k // 8, '  '.join('%8s' % n for n in names[k:k + 8])))
    return '\n'.join(lines) + '\n\n'


def scan_text(num, command, epoch, ctime, motors, columns, rows, image=None, mca=None, qz=0.0):
    lines = ['#S %d  %s' % (num, command), '#D %s' % _date(epoch), '#T %g  (Seconds)' % ctime,
             '#G0 0 0 0 0 0 1 0 0 0 0 0 0 50 0 0 0 0 0 0',
             '#G1 3.78 3.78 3.78 90 90 90 1.659 1.659 1.659 90 90 90 1 0 0 0 1 0 60 30 0 0 0 0 %g %g'
             % (WAVELENGTH, WAVELENGTH),
             '#G2 0',
             '#Q 0 0 %g' % qz]
    lines += _pblock(motors)
    lines += ['#W Wavelength %g' % WAVELENGTH, '#M Monc Gain 2 uA/V', '#A Absorber 0']
    if image:
        lines += ['#B0 %s' % image, '#B1 %d %d %g %g' % (R0, C0, S2D, DP)]
    if mca:
        lines.append('#V %s' % mca)
    lines += ['#N %d' % len(columns), '#L ' + '  '.join(columns)]
    lines += [' '.join(('%.3f' if c == 'Epoch' else '%.6g') % v for c, v in zip(columns, r)) for r in rows]
    return '\n'.join(lines) + '\n\n'


def mca_file(path, spec_name, scan, epochs, spectra, ctime, monitor, qz=0.0, date='end', energies=None):
    """One per-point MCA file in the real layout: a short file header, then one block per spectrum. ``epochs``:
    each spectrum's start; ``date``: a block's #D is the end of its counting ('end', what ``lss_core.dynamics``
    assumes) or its start ('start'). Which one real files write is still open (#207's question 3).
    ``energies``: each block's incident energy in keV (an energy scan, F36; default ENERGY_KEV for all);
    ``monitor``: one value, or one per block."""
    with open(path, 'w', newline='\n') as f:
        f.write('#F ./vortex/%s\n#E %d\n#D %s\n#C synthetic  User = user\n\n' % (os.path.basename(path), int(epochs[0]),
                                                                                 _date(epochs[0])))
        f.write('#C Saving MCA data for Scan:%d in Datafile:%s\n\n' % (scan, spec_name))
        for k, (e, y) in enumerate(zip(epochs, spectra)):
            y = [int(v) for v in y]
            f.write('#S %d mca_save_point Point:%d Scan:%d Datafile:%s\n' % (k + 1, k, scan, spec_name))
            f.write('#D %s\n#U Epics mca: synth:mca1\n#T %g  (Seconds)\n#Q 0 0 %g\n'
                    % (_date(e + ctime if date == 'end' else e), ctime, qz))
            en = ENERGY_KEV if energies is None else energies[k]
            mon = int(monitor if np.isscalar(monitor) else monitor[k])
            f.write('#Energy %g\n#Monc %d %d\n#@MCA %%32C\n#@CHANN %d 0 %d 1\n' % (en, mon, mon // 4,
                                                                               len(y), len(y) - 1))
            f.write('#@CTIME %g %g %g\n#@CALIB %g %g %g\n#N 1\n#L Epics MCA\n' % ((ctime, ctime, 0.95 * ctime) + CALIB))
            chunks = [y[j:j + 32] for j in range(0, len(y), 32)]
            for j, ch in enumerate(chunks):
                f.write(('@A ' if j == 0 else '') + ' '.join(map(str, ch)) + (' \\\n' if j < len(chunks) - 1 else '\n'))
            f.write('\n')


# ---- the run ---------------------------------------------------------------------------------------------
@dataclass
class Protocol:
    """Sizes and times of the run; the defaults are small, for tests."""
    pre_gid: int = 1             # GID steps before the first MCA step (the GID-only phase)
    pre_maps: int = 1            # map blocks in the GID-only phase
    cycles: int = 4              # alternations of MCA step and GID step
    block_every: int = 2         # a map + XFNTR block after every so many cycles (and at the end)
    gid_frames: int = 6
    gid_ctime: float = 20.0
    mca_points: int = 5
    mca_ctime: float = 20.0
    map_scans: int = 2           # Det_Th scans per map
    map_points: int = 5
    map_step_deg: float = 0.75
    map_ctime: float = 5.0
    xfntr_scans: int = 1
    xfntr_points: int = 4
    xfntr_ctime: float = 10.0
    align_points: int = 2
    align_ctime: float = 1.0
    overhead_s: float = 25.0     # dead time between scans (moves, file writes)
    point_overhead_s: float = 2.0
    pause_s: float = 600.0       # an extra wait after each block (realignment, a coffee)
    drop_spectra: int = 1        # blocks missing from the end of every MCA step's file (0: one per point)
    mca_date: str = 'end'        # a block's #D: 'end' of its counting or 'start' (mca_file)
    channels: int = CHANNELS
    time_unit: float = 1200.0    # s: the presets' kinetics run in this unit (a long run: 3600 or more)


@dataclass
class Truth:
    preset: str
    protocol: Protocol
    gid: list = field(default_factory=list)
    mca: list = field(default_factory=list)
    scans: list = field(default_factory=list)
    t0_epoch: float = T0_EPOCH
    dth: float = GID_DTH

    def peak_at(self, t):
        """Each peak's area, centre, FWHM and height at ``t`` s from the run's start, per 20 s frame."""
        return {p.name: p.at(t / self.protocol.time_unit) for p in PRESETS[self.preset].peaks}

    def line_at(self, t):
        """Each element's K photons per 20 s spectrum at ``t`` s from the run's start."""
        return {el: float(f(t / self.protocol.time_unit)) for el, f in PRESETS[self.preset].lines.items()}


def make_run(root, preset='ordering', name='dyn', seed=None, protocol=None):
    """Write the run into ``root`` (SPEC file, ``pilatus/``, ``vortex/``). Returns (spec path, Truth).
    ``seed``: Poisson counts; None: the expected counts, rounded."""
    root = str(root)
    pr = protocol or Protocol()
    ps = PRESETS[preset]
    rng = np.random.default_rng(seed) if seed is not None else None
    os.makedirs(os.path.join(root, 'pilatus'), exist_ok=True)
    os.makedirs(os.path.join(root, 'vortex'), exist_ok=True)
    truth = Truth(preset, pr)
    det = mcas.Detector()
    beam = mcas.Beam(energy=ENERGY_KEV)
    texts = []
    state = dict(num=0, epoch=T0_EPOCH)
    base = {m: 0.0 for m in MOTORS}
    base.update({'In_Rot': 0.08, 'S1T': 0.01, 'S1B': 0.01, 'S1L': 0.5, 'S1R': 0.5, 'S4L': 1.0, 'S4R': 1.0,
                 'S4T': 2.0, 'S4B': 2.0, 'S5L': 2.0, 'S5R': 2.0, 'en': ENERGY_KEV})

    def draw(x):
        return rng.poisson(np.clip(x, 0, None)) if rng is not None else np.round(x)

    def scan(kind, command, ctime, npts, columns, motors, first, frame=None, spectrum=None, qz=0.0, moving=None):
        state['num'] += 1
        n = state['num']
        e0 = state['epoch']
        epochs = e0 + np.arange(npts) * (ctime + pr.point_overhead_s)
        rows = []
        for k, e in enumerate(epochs):
            pos = moving(k) if moving else None
            vals = {'K': 0.0, 'L': qz, 'Epoch': e - T0_EPOCH, 'Seconds': ctime, 'Monc': MONITOR,
                    'Monb': MONITOR * 1.1, 'Pilatus': 0.0, 'Vortex': 0.0}
            vals[first] = pos if pos is not None else motors.get(first, vals.get(first, 0.0))
            dth = vals[first] if first == 'Det_Th' else motors['Det_Th']
            vals['H'] = 4 * np.pi * np.sin(np.radians(dth) / 2) / WAVELENGTH   # in-plane Q of Det_Th, as SPEC's H
            vals['Det_Th'] = dth
            rows.append([vals.get(c, 0.0) for c in columns])
        image = mcaname = None
        if frame is not None:
            image = '%s_SCAN-%d_0000.tif' % (name, n)
            for k, e in enumerate(epochs):
                img = draw(frame(e - T0_EPOCH, k))
                rows[k][columns.index('Pilatus')] = float(img.sum())
                synth.write_pilatus_tif(os.path.join(root, 'pilatus', '%s_SCAN-%d_%04d.tif' % (name, n, k)), img)
        if spectrum is not None:
            mcaname = '%s_%d_mca' % (name, n)
            keep = max(1, npts - pr.drop_spectra)
            specs = []
            for k, e in enumerate(epochs[:keep]):
                y = draw(spectrum(e - T0_EPOCH, k))
                specs.append(y)
                rows[k][columns.index('Vortex')] = float(y.sum())
            mca_file(os.path.join(root, 'vortex', mcaname), name, n, epochs[:keep], specs, ctime, int(MONITOR), qz,
                     date=pr.mca_date)
        texts.append(scan_text(n, command, e0, ctime, motors, columns, rows, image=image,
                               mca=mcaname, qz=qz))
        truth.scans.append((n, kind))
        state['epoch'] = epochs[-1] + ctime + pr.overhead_s
        return n, epochs

    gid_cols = lambda first: [first, 'H', 'K', 'L', 'Epoch', 'Monb', 'Seconds', 'Monc', 'Vortex', 'Pilatus']
    mca_cols = lambda first: [first, 'H', 'K', 'L', 'Epoch', 'Monb', 'Seconds', 'Monc', 'Pilatus', 'Vortex']

    def align():
        m = dict(base, Det_Th=0.0)
        scan('align', 'a2scan  sh -0.05 0.05  oh -0.05 0.05  %d %g' % (pr.align_points - 1, pr.align_ctime),
             pr.align_ctime, pr.align_points, ['Sample_H', 'Out_Ht'] + gid_cols('H')[1:], m, 'Sample_H',
             frame=lambda t, k: synth.pilatus_image(peak=(C0, R0), amplitude=2.0e4, background=1.0))

    def gid_step():
        m = dict(base, Det_Th=GID_DTH)
        n, ep = scan('gid', 'ascan  ih 0 0  %d %g' % (pr.gid_frames - 1, pr.gid_ctime), pr.gid_ctime, pr.gid_frames,
                     gid_cols('In_Ht'), m, 'In_Ht',
                     frame=lambda t, k: gid_frame([p.at(t / pr.time_unit) for p in ps.peaks], GID_DTH) * pr.gid_ctime / 20.0)
        for k, e in enumerate(ep):
            t = e - T0_EPOCH
            row = dict(time=t, scan=n, point=k)
            for p in ps.peaks:
                for key, v in p.at(t / pr.time_unit).items():
                    row['%s_%s' % (p.name, key)] = v * (pr.gid_ctime / 20.0 if key in ('area', 'height') else 1.0)
            truth.gid.append(row)

    def spectrum_at(t, scale=1.0):
        lines = {el: f(t / pr.time_unit) * scale for el, f in ps.lines.items()}
        return mcas.spectrum(lines, elastic=ps.elastic * scale, beam=beam, detector=det, background=0.5,
                             calib=CALIB, channels=pr.channels).expected

    def mca_step():
        m = dict(base, Det_Th=GID_DTH)
        sc = pr.mca_ctime / 20.0
        n, ep = scan('mca', 'ascan  ih 0 0  %d %g' % (pr.mca_points - 1, pr.mca_ctime), pr.mca_ctime, pr.mca_points,
                     mca_cols('In_Ht'), m, 'In_Ht', spectrum=lambda t, k: spectrum_at(t, sc))
        keep = max(1, pr.mca_points - pr.drop_spectra)
        for k, e in enumerate(ep[:keep]):
            t = e - T0_EPOCH
            truth.mca.append(dict(time=t, scan=n, point=k, **{el: float(f(t / pr.time_unit)) * sc for el, f in ps.lines.items()}))

    def block():
        for j in range(pr.map_scans):
            lo = GID_DTH - pr.map_step_deg * (pr.map_points - 1) / 2 + j * pr.map_step_deg * (pr.map_points - 1)
            dths = lo + pr.map_step_deg * np.arange(pr.map_points)
            m = dict(base, Det_Th=float(dths[0]))
            scan('map', 'ascan  dth %g %g  %d %g' % (dths[0], dths[-1], pr.map_points - 1, pr.map_ctime),
                 pr.map_ctime, pr.map_points, gid_cols('Det_Th'), m, 'Det_Th',
                 frame=lambda t, k, d=dths: gid_frame([p.at(t / pr.time_unit) for p in ps.peaks], float(d[k])) * pr.map_ctime / 20.0,
                 moving=lambda k, d=dths: float(d[k]))
            align()
        for j in range(pr.xfntr_scans):
            qz = np.linspace(0.005, 0.03, pr.xfntr_points)
            m = dict(base, Det_Th=GID_DTH)
            scan('xfntr', 'hklscan  0 0  0 0  %g %g  %d %g' % (qz[0], qz[-1], pr.xfntr_points - 1, pr.xfntr_ctime),
                 pr.xfntr_ctime, pr.xfntr_points, mca_cols('H')[1:], m, 'L', spectrum=lambda t, k, q=qz: spectrum_at(t, synth.xfntr_yield(q[k]) * pr.xfntr_ctime / 20.0),
                 moving=lambda k, q=qz: float(q[k]))
            align()
        state['epoch'] += pr.pause_s

    # GID-only phase, then the cycles, with blocks
    for _ in range(pr.pre_maps):
        align()
        block()
    for _ in range(pr.pre_gid):
        align()
        gid_step()
    for c in range(pr.cycles):
        align()
        mca_step()
        gid_step()
        if (c + 1) % pr.block_every == 0 and c + 1 < pr.cycles:
            block()
    block()
    spec = os.path.join(root, name)
    with open(spec, 'w', newline='\n') as f:
        f.write(file_header(name, T0_EPOCH))
        for t in texts:
            f.write(t)
    return spec, truth
