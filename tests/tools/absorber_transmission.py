"""Transmission of the absorber foils at a SPEC setting (``abs n``) and an energy, with the calibrated foils.

    python tests/tools/absorber_transmission.py --energy 10 --abs 2,52

For each setting it prints:
- the foils in, by their weight in units (52 = 4 + 16 + 32);
- their calibrated aluminium-equivalent thickness;
- the transmission and its relative error, with the factor 1/T that a count is multiplied by;
- the transmission with the nominal 50 µm Al per unit, for comparison.

The foils were measured at 10 keV on 389 joins, and are used with aluminium's μ at every energy from 2 to 15 keV.
Above 15 keV the foils are not known (copper at 30 keV): the number is then printed with a note that aluminium is
assumed. ``lss_core.absorbers.transmission`` does the work; ``python -m lss_core.absorbers`` is the same from the
command line (``docs/SCRIPTING.md``, "Absorbers and the known ratio"). Reads nothing.
"""
import argparse
import os
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
sys.path.insert(0, ROOT)
from lss_core import absorbers as A               # noqa: E402


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__.split('\n')[0])
    ap.add_argument('--energy', type=float, default=10.0, help='photon energy, keV')
    ap.add_argument('--abs', default='2,52', help="SPEC's absorber settings, 0-63, separated by commas; "
                                                  "'all' for every setting")
    ap.add_argument('--angstrom', action='store_true', help="--energy is the wavelength in Å (SPEC's #W line)")
    args = ap.parse_args(argv)
    settings = [] if args.abs.strip().lower() == 'all' else [s for s in args.abs.split(',') if s.strip()]
    return A.main([str(args.energy)] + settings + (['--angstrom'] if args.angstrom else []))


if __name__ == '__main__':
    sys.exit(main())
