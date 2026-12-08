"""A GID patch and its regridding made once in a test process (#439), for tests of the window that only show, cut or
save a map: lss_core.gid's pinhole_patch and products as they are, their results kept by what they were given (every
array of every frame and the settings; the map's arrays, the axes, the angles, Relax) and handed out as deep
copies, so that no test sees what another did with its map. The first test to ask for one makes it, so a test is
the same whichever ran before it. ``keep(monkeypatch)`` puts both in lss_core.gid for one test; a test that
replaces either after that (a refusal, a count of calls) replaces the kept one.

Not for a test of the patch or the regridding themselves: those make their own."""
import copy
import dataclasses
import hashlib

import numpy as np

from lss_core import gid as gidmod

_KEPT = {}
_REAL = dict(pinhole_patch=gidmod.pinhole_patch, products=gidmod.products)


def digest(*items):
    """A hash of ``items``: arrays by their shape, type and bytes, dataclasses field by field, lists, tuples and
    dicts item by item, anything else by its repr."""
    h = hashlib.blake2b(digest_size=20)

    def add(v):
        if isinstance(v, np.ndarray):
            v = np.ascontiguousarray(v)
            h.update(repr((v.shape, v.dtype.str)).encode())
            h.update(v.data if v.size else b'')
        elif dataclasses.is_dataclass(v) and not isinstance(v, type):
            h.update(type(v).__name__.encode())
            for f in dataclasses.fields(v):
                add(getattr(v, f.name))
        elif isinstance(v, (list, tuple)):
            h.update(b'(%d' % len(v))
            for x in v:
                add(x)
            h.update(b')')
        elif isinstance(v, dict):
            h.update(b'{')
            for k in sorted(v, key=repr):
                h.update(repr(k).encode())
                add(v[k])
            h.update(b'}')
        else:
            h.update(repr(v).encode())
    for v in items:
        add(v)
    return h.hexdigest()


def pinhole_patch(frames, params, log=None, progress=None, workers=None):
    """lss_core.gid.pinhole_patch, kept: the log it wrote is written again, and ``progress`` told each level mapped
    and the levels joined, as the patch tells it."""
    key = ('patch', digest(list(frames), params))
    if key not in _KEPT:
        own = [] if log is None else log
        start = len(own)
        out = _REAL['pinhole_patch'](frames, params, log=own, progress=progress, workers=workers)
        _KEPT[key] = copy.deepcopy((out, own[start:]))
        return out
    out, own = copy.deepcopy(_KEPT[key])
    if log is not None:
        log.extend(own)
    if progress is not None:
        n = len(out[1])
        for k in range(n):
            progress('level', k, n)
        progress('joined', n, n)
    return out


def products(X, Y, D, E, axes, alpha, wavelength, relax=False, parts=None):
    """lss_core.gid.products, kept."""
    key = ('products', digest(X, Y, D, E, axes, alpha, wavelength, relax, parts))
    if key not in _KEPT:
        out = _REAL['products'](X, Y, D, E, axes, alpha, wavelength, relax=relax, parts=parts)
        _KEPT[key] = copy.deepcopy(out)
        return out
    return copy.deepcopy(_KEPT[key])


def keep(monkeypatch, patch=True, regrid=True):
    """Put the kept pinhole_patch (``patch``) and products (``regrid``) in lss_core.gid for one test."""
    if patch:
        monkeypatch.setattr(gidmod, 'pinhole_patch', pinhole_patch)
    if regrid:
        monkeypatch.setattr(gidmod, 'products', products)
