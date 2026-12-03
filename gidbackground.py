"""The GID patch computed in the background (#303, the owner, 2026-11-30): "When a patchable GID scan set is selected
begin computing the patch in the background, and when the button is pressed display the results so far and if
possible live update the result as the patching is computed."

``GidPatchJob`` runs the pinhole patch (lss_core.gid.pinhole_patch), the map's arrays and their regridding to Q
(lss_core.gid.products, 70-77 % of a map's drawing) on a daemon thread: plain Python, so that a window closed
mid-run (the tests, the sweep) never meets a Qt thread still running. The window polls ``stage`` and ``done``
(MainWindow.gidJobTick) and adopts ``result`` when GID Patch is pressed: no computing then, or the map drawn by
itself the moment the job ends. numpy and scipy release the interpreter in their loops, so the window stays usable.
"""
import hashlib
import threading
import time

import numpy as np

from lss_core import gid as gidmod
from lss_core import progress as progressmod


def products_key(args, parts, alpha, wavelength, relax):
    """The key MainWindow.gidProducts keeps a map's regridding under: a hash of the map's four arrays (and the
    error parts), the incidence angle, the wavelength and Relax."""
    h = hashlib.blake2b(digest_size=16)
    for a in tuple(args) + (tuple(parts) if parts is not None else ()):
        a = np.ascontiguousarray(a)
        h.update(repr((a.shape, a.dtype.str)).encode())
        h.update(a.data)
    return (h.hexdigest(), float(alpha), float(wavelength), bool(relax))


class GidPatchJob:
    """One pinhole GID patch of ``frames`` (lss_core.gid.GIDFrame) with ``params``, regridded to Q at ``alpha``
    (rad) and ``wavelength`` (Å). ``key``: what it was started for (the window's frames and settings); ``stage``:
    what it is doing, in words; ``done``; ``result`` (dict: patch, levels, info, joins, log, prod, prod_key) or
    ``error``; ``seconds``: how long it took. ``progress`` (#398): a tracked lss_core.progress.Progress, so that the
    status bar shows the levels done (and a Cancel stops the job: GID Patch then patches as if there were none)."""

    def __init__(self, key, frames, params, alpha, wavelength):
        self.key = key
        self.frames, self.params = list(frames), params
        self.alpha, self.wavelength = float(alpha), float(wavelength)
        self.stage = 'starting'
        self.levels_done = (0, 0)
        self.progress = progressmod.Progress('GID patch', text=self.stage, track=True)
        self.result = None
        self.error = None
        self.done = False
        self.seconds = None
        self.thread = threading.Thread(target=self._run, name='gid-patch', daemon=True)
        self.thread.start()

    def _progress(self, stage, k, n):
        if stage == 'level':
            self.levels_done = (k + 1, n)
            self.stage = 'Qz level %d of %d mapped' % (k + 1, n)
            self.progress.update(done=k + 1, total=n + 1, text=self.stage)    # the last unit: the regridding to Q
        elif stage == 'joined':
            self.stage = 'the %d levels joined' % n
            self.progress.update(text=self.stage)

    def _run(self):
        t = time.perf_counter()
        try:
            log = []
            self.stage = 'mapping the Qz levels'
            patch, levels, info, joins = gidmod.pinhole_patch(self.frames, self.params, log=log,
                                                              progress=self._progress)
            self.stage = 'regridding to Q'
            self.progress.update(text=self.stage)
            X, Y, D, E = gidmod.map_arrays(patch)
            parts = gidmod.error_parts(joins, np.shape(D))
            prod = gidmod.products(X, Y, D, E, 'Q', self.alpha, self.wavelength, relax=False, parts=parts)
            for v in list(prod.values()) + list(prod['vc'].values()) + list(prod.get('err_parts', {}).values()):
                if isinstance(v, np.ndarray):
                    v.setflags(write=False)
            self.result = dict(patch=patch, levels=levels, info=info, joins=joins, log=log, prod=prod,
                               prod_key=products_key((X, Y, D, E), parts, self.alpha, self.wavelength, False))
            self.stage = 'done'
        except Exception as e:                  # reported when the user asks for the patch
            self.error = e
            self.stage = 'cancelled' if isinstance(e, progressmod.Cancelled) else 'failed: %s' % e
        finally:
            self.progress.finish()
            self.seconds = time.perf_counter() - t
            self.done = True

    def wait(self, timeout=None):
        self.thread.join(timeout)
        return self.done
