"""Absorber foils: the transmission factor per absorber unit.

At ChemMatCARS 15-ID-C each absorber unit is 50 µm more aluminium at
10 keV and at every lower energy (the foils are not changed below 10 keV);
at 30 keV the foils are copper (owner, 2026-11-17). Aluminium is assumed up
to 15 keV (owner, 2026-12-11; ``AL_MAX_KEV``). SPEC's ``#A`` gives the
number of units n, and the beam is attenuated by absfac**-n with

    absfac = exp(μ/ρ · ρ · t)      (Beer–Lambert)

μ/ρ is the total mass attenuation coefficient (coherent scattering
included: a scattered photon leaves the beam), from the NIST table of
J. H. Hubbell and S. M. Seltzer, X-Ray Mass Attenuation Coefficients, NIST
Standard Reference Database 126,
https://physics.nist.gov/PhysRefData/XrayMassCoef/ElemTab/z13.html
(doi:10.18434/T4D01F). The rows below were copied from that page as saved
by the owner on 2026-11-18 (μ/ρ column only, energies above the Al K edge).
ρ = 2.699 g/cm³ is the density NIST uses for Al (its Table 1); that value
is cited from memory, the saved page does not give it.

Between table energies μ/ρ is interpolated linearly in log μ/ρ against
log E (there is no absorption edge of Al between 1.56 keV and 20 MeV).
Measured on these rows: a local quadratic in log–log differs from the
linear one by 0.07–0.08 % in μ/ρ at 6.21 keV and 0.11–0.13 % at 7.51 keV.
μ/ρ enters as absfac**n = exp(n·μ/ρ·ρ·t), so that is ≈0.1 % of ln(absfac**n):
×1.01 on an attenuation of 10⁴.

The factor is nominal. The setting n is a sum of six binary-weighted foils
(1, 2, 4, …, 32 units; owner, 2026-11-18), so a thickness error is a sum
over the foils in use, not n times a per-unit error. Measured on NX school
scans 6–9 at 10 keV (`tests/tools/absorber_steps.py`, PHYSICS_ISSUES P28):
each step attenuates 7–11 % more than nominal (1.458–1.481 per unit).
Where the scale between scans is measured (Ref Patch), no nominal factor
is used.

Calibrated foils (``Foils``, ``calibrated``): the six foils measured on the
owner's data, 2025-12 to 2026-10, at 10 keV (provenance in
``CAL_PROVENANCE``). A setting n then attenuates by exp(μ Σ b_k t_k), not
absfac**n. ``attenuation(absfac, n)`` is the one place the reader turns a
setting into a factor; with a number it is absfac**n exactly as before.
"""
import math
import sys

HC_KEV_ANGSTROM = 12.39842      # keV·Å, the constant the program uses for E = hc/λ

# NIST SRD 126, aluminium (Z = 13): energy (keV), μ/ρ (cm²/g), above the K edge
AL_MU_RHO = (
    (2.0, 2263.0), (3.0, 788.0), (4.0, 360.5), (5.0, 193.4), (6.0, 115.3),
    (8.0, 50.33), (10.0, 26.23), (15.0, 7.955), (20.0, 3.441), (30.0, 1.128),
    (40.0, 0.5685), (50.0, 0.3681), (60.0, 0.2778), (80.0, 0.2018), (100.0, 0.1704),
)
AL_MU_RHO_10KEV = 26.23        # cm²/g, the 10 keV row above
AL_DENSITY = 2.699             # g/cm³ (NIST SRD 126, Table 1; from memory)
UNIT_THICKNESS_UM = 50.0       # µm of Al per absorber unit (owner)

AL_MAX_KEV = 15.0              # Al foils up to 15 keV (owner, 2026-12-11: "assume we use aluminum up to 15 keV";
                               # was 10.52 keV, D28, D30, 2026-11-18)
ENERGY_STEP_KEV = 0.01         # energies are rounded to 10 eV first: 1.24 Å (9.9987 keV)
                               # and 1.239835 Å (10.00004 keV) are both "10 keV"
CU_KEV = 30.0                  # Cu foils at 30 keV (owner, D28); thickness not known


def factor(mu_rho=AL_MU_RHO_10KEV, density=AL_DENSITY, thickness_um=UNIT_THICKNESS_UM):
    """Transmission factor of one absorber unit, exp(μ/ρ · ρ · t)."""
    return math.exp(mu_rho * density * thickness_um * 1e-4)


ABSFAC_10KEV = round(factor(), 4)   # 1.4247, the window's and the scripts' default


def al_mu_rho(energy_kev):
    """μ/ρ of Al (cm²/g) at ``energy_kev``, log–log interpolation of the
    NIST rows; ValueError outside them."""
    rows = AL_MU_RHO
    if not rows[0][0] <= energy_kev <= rows[-1][0]:
        raise ValueError('energy %g keV outside the Al table (%g to %g keV)'
                         % (energy_kev, rows[0][0], rows[-1][0]))
    for (e0, m0), (e1, m1) in zip(rows, rows[1:]):
        if energy_kev <= e1:
            w = math.log(energy_kev / e0) / math.log(e1 / e0)
            return math.exp(math.log(m0) + w * math.log(m1 / m0))


def energy_kev(wavelength_angstrom):
    """Photon energy (keV) from the wavelength (Å) of SPEC's ``#W`` line."""
    return HC_KEV_ANGSTROM / wavelength_angstrom


def factor_at(energy):
    """Absorber factor per unit at ``energy`` (keV, rounded to 10 eV; at
    10 keV a 5 eV change is 0.15 % in μ/ρ), rounded like the field
    (4 decimals), and a note saying where it came from. ``(None, reason)``
    where the foil or its thickness is not known; nothing is guessed."""
    if energy is None or not energy > 0:
        return None, 'energy not known'
    e = round(round(energy / ENERGY_STEP_KEV) * ENERGY_STEP_KEV, 2)
    if e <= AL_MAX_KEV:
        if e < AL_MU_RHO[0][0]:
            return None, '%.2f keV is below the Al table' % e
        return round(factor(al_mu_rho(e)), 4), '50 um Al at %.2f keV (NIST SRD 126)' % e
    if abs(e - CU_KEV) <= 0.5:
        return None, '%.2f keV: Cu foils, unit thickness not known yet' % e
    return None, ('%.2f keV: the foils used at this energy are not known '
                  '(Al at <= %g keV, Cu at 30 keV)' % (e, AL_MAX_KEV))


# --- calibrated foils (measured) ------------------------------------------

# Al-equivalent thickness (µm) at 10 keV of foil k (bit k of #A, 2**k units).
# Fit of 389 joins (of 409) across which Monc/Monp did not change, 10 keV,
# absorber removed, owner's data 2025-12 to 2026-10; reproduced to 0.1 µm by
# the analysing agent (hand-off 03 answer). tests/tools/foil_fit_from_joins.py.
CAL_FOILS_UM = (54.7, 112.2, 218.0, 432.1, 862.7, 1725.1)
CAL_FOILS_FIT_ERR_UM = (0.1, 0.1, 0.2, 0.2, 0.4, 0.5)   # statistical, from the fit
# Run-to-run (leave-one-run-out) spread of each foil, µm; ABSORBER_RATIOS.md
# (docs/handoff_out/03-answer), measured on 17 runs.
CAL_FOILS_RUN_UM = (0.6, 0.5, 0.8, 0.6, 1.3, 1.3)
# A ratio's relative error: the spreads of the foils that differ, in
# quadrature, plus the scatter of one step about the fit, 0.5 %. Tested
# there by predicting runs left out: right-sized for overlaps below
# Qz = 0.25 1/Å (68 % of errors within 0.95 σ); above it single steps
# scatter 3.2 times more (68 % within 3.19 σ), so σ is scaled by 3.2.
CAL_STEP_SCATTER = 0.005
CAL_HIGH_QZ = 0.25             # 1/Å
CAL_HIGH_QZ_SCALE = 3.2
CAL_ENERGY_KEV = 10.0
# Used at every energy of the Al foils (the Al table's 2 keV up to AL_MAX_KEV, 15 keV since 2026-12-11),
# with μ of Al at the energy (owner, 2026-12-02: "Yes, extend them"). Until
# then 9.70-10.30 keV only, because nobody knew whether the 10 keV thicknesses
# carry to other energies (DATA_NEEDS row 25). The scatter of energy scans
# with absorbers in says they do at 7.1-7.8 keV: slope 1.00 ± 0.02 with these
# foils, 1.08 ± 0.01 with nominal 50 µm per unit
# (docs/notes/2026-12-02-measured-foils-hold-at-7-kev.md). Not checked below
# 7.1 keV, nor across an impurity's K edge other than Fe's.
CAL_RANGE_KEV = (AL_MU_RHO[0][0], AL_MAX_KEV)
CAL_PROVENANCE = ('Measured on the owner\'s reflectivity data, 2025-12 to 2026-10: 389 joins at '
                  '10 keV across which Monc/Monp did not change (docs/physics_notes.md, '
                  '2026-11-18; docs/handoff_out/02, 03; PHYSICS_ISSUES P28)')


class Foils:
    """A binary foil set: setting n = Σ b_k 2**k puts foil k in when bit k
    is set; the beam is attenuated by exp(μ Σ b_k t_k), μ = μ/ρ·ρ of Al at
    ``energy_kev``, t_k the Al-equivalent thickness of foil k (µm)."""

    def __init__(self, thickness_um=CAL_FOILS_UM, energy_kev=CAL_ENERGY_KEV,
                 sigma_um=CAL_FOILS_RUN_UM):
        self.thickness_um = tuple(float(t) for t in thickness_um)
        self.energy_kev = round(float(energy_kev), 2)
        self.mu_per_um = al_mu_rho(self.energy_kev) * AL_DENSITY * 1e-4
        self.sigma_um = tuple(float(s) for s in sigma_um)

    def _bits(self, n):
        n = int(n)
        if not 0 <= n < 2 ** len(self.thickness_um):
            raise ValueError('absorber setting %r outside 0..%d' % (n, 2 ** len(self.thickness_um) - 1))
        return [(n >> k) & 1 for k in range(len(self.thickness_um))]

    def thickness(self, n):
        """Al-equivalent thickness (µm) in the beam at setting n."""
        return sum(t for b, t in zip(self._bits(n), self.thickness_um) if b)

    def factor(self, n):
        """1/T(n): what a count at setting n is multiplied by."""
        return math.exp(self.mu_per_um * self.thickness(n))

    def step(self, n_a, n_b, qz=None):
        """(T(n_a)/T(n_b), relative error): the scale between a scan at n_a
        and one at n_b. The error is μ·σ_k of each foil that differs, in
        quadrature, ⊕ CAL_STEP_SCATTER; × CAL_HIGH_QZ_SCALE when the overlap
        is at ``qz`` ≥ CAL_HIGH_QZ (1/Å). No error when n_a == n_b."""
        a, b = self._bits(n_a), self._bits(n_b)
        ratio = math.exp(-self.mu_per_um * (self.thickness(n_a) - self.thickness(n_b)))
        var = sum((self.mu_per_um * s) ** 2 for x, y, s in zip(a, b, self.sigma_um) if x != y)
        if var == 0:
            return ratio, 0.0
        rel = math.sqrt(var + CAL_STEP_SCATTER ** 2)
        if qz is not None and qz >= CAL_HIGH_QZ:
            rel *= CAL_HIGH_QZ_SCALE
        return ratio, rel

    def __eq__(self, other):
        return (isinstance(other, Foils) and self.thickness_um == other.thickness_um
                and self.energy_kev == other.energy_kev and self.sigma_um == other.sigma_um)

    def __hash__(self):
        return hash((self.thickness_um, self.energy_kev, self.sigma_um))

    def __repr__(self):         # a script line rebuilds it
        if (self.thickness_um, self.sigma_um) == (CAL_FOILS_UM, CAL_FOILS_RUN_UM):
            return 'absorbers.calibrated(%r)' % self.energy_kev
        return 'absorbers.Foils(%r, %r, %r)' % (self.thickness_um, self.energy_kev, self.sigma_um)

    __str__ = __repr__


def calibrated(energy):
    """The calibrated foils at ``energy`` (keV, rounded to 10 eV), or None
    outside CAL_RANGE_KEV."""
    if energy is None or not energy > 0:
        return None
    e = round(round(energy / ENERGY_STEP_KEV) * ENERGY_STEP_KEV, 2)
    if not CAL_RANGE_KEV[0] <= e <= CAL_RANGE_KEV[1]:
        return None
    return Foils(energy_kev=e)


def for_energy(energy, calibrated_foils=True):
    """(absfac, note): the reader's best factor model at ``energy`` (keV), as the window's "from E" (F49): the
    calibrated foils at every Al energy, ``CAL_RANGE_KEV`` (``calibrated_foils``, the preference, on by default),
    else 50 µm Al per unit at the energy (``factor_at``). ``(None, reason)`` where the foils at that energy are not known."""
    cal = calibrated(energy) if calibrated_foils else None
    if cal is not None:
        return cal, 'calibrated foils at %.2f keV' % cal.energy_kev
    return factor_at(energy)


def model_for(energy, setting=0, absfac=None, calibrated_foils=True):
    """(model, note): the absorber factor model for ``setting`` units at ``energy`` (keV), the one lookup every
    reduction and the dose take (#934): ``absfac`` (a factor per unit, or ``Foils``) where given; else ``for_energy``'s
    model (the calibrated foils where known and ``calibrated_foils``, the preference, else 50 µm Al per unit at the
    energy); 1.0 where neither is known and no absorber is in (nothing to divide); (None, reason) where one is in and
    its factor is not known, which each caller refuses its own way (or keeps the absorbers in and says so)."""
    if absfac is not None:
        return absfac, 'factor %s given' % (absfac,)
    model, how = for_energy(energy, calibrated_foils)
    if model is not None:
        return model, how
    if not setting:
        return 1.0, 'no absorber'
    return None, how


def attenuation(absfac, n, power=1):
    """The factor for setting n: absfac.factor(n)**power for Foils, else
    absfac**n (power 1) or absfac**(power*n), the legacy arithmetic exactly."""
    if isinstance(absfac, Foils):
        return absfac.factor(n) ** power
    return absfac ** n if power == 1 else absfac ** (power * n)



# --- the transmission of a setting, for people and other programs (2026-12-11) ---------------------------------

def transmission(energy, n):
    """What the foils at SPEC setting ``n`` (``abs n``, ``#A``) let through at ``energy`` (keV), as a dict:

    - ``energy_kev`` (rounded to 10 eV), ``setting``, ``foils``: the foils in, by their weight in units (n = their
      sum: 52 = 4 + 16 + 32), and ``thickness_um``, their calibrated Al-equivalent thickness;
    - ``transmission`` (T, 0 to 1), ``rel_error`` (relative, 1 sigma: the run-to-run spread of the foils in, plus
      CAL_STEP_SCATTER; 0 at n = 0) and ``factor`` = 1/T, what a count at setting n is multiplied by;
    - ``nominal_transmission``: with 50 µm Al per unit instead, for comparison;
    - ``aluminium_assumed``: True above AL_MAX_KEV (15 keV), where the foils are not known (copper at 30 keV): the
      number is then right only if aluminium foils were in. ``note`` says which.

    Always a number for an energy inside the Al table (2 to 100 keV); ValueError outside it or for n outside 0-63.
    """
    e = round(round(float(energy) / ENERGY_STEP_KEV) * ENERGY_STEP_KEV, 2)
    f = Foils(energy_kev=e)                       # ValueError outside the Al table
    t, rel = f.step(n, 0)
    n = int(n)
    assumed = e > AL_MAX_KEV
    if assumed:
        note = ('aluminium assumed: the foils used above %g keV are not known (copper at %g keV), so this is right '
                'only if the aluminium foils were in' % (AL_MAX_KEV, CU_KEV))
    else:
        note = ('calibrated foils (measured at %g keV on 389 joins; checked against data at 7.1-7.8 keV; aluminium '
                'assumed up to %g keV)' % (CAL_ENERGY_KEV, AL_MAX_KEV))
    return {'energy_kev': e, 'setting': n, 'foils': [2 ** k for k, b in enumerate(f._bits(n)) if b],
            'thickness_um': round(f.thickness(n), 1), 'transmission': t, 'rel_error': rel, 'factor': 1.0 / t,
            'nominal_transmission': math.exp(-f.mu_per_um * UNIT_THICKNESS_UM * n),
            'aluminium_assumed': assumed, 'note': note}


def _setting(text):
    """52 from '52', 'abs 52' or 'abs52' (any case)."""
    s = str(text).strip().lower()
    if s.startswith('abs'):
        s = s[3:].strip()
    return int(s)


def _line(r):
    foils = '+'.join(str(u) for u in r['foils']) or 'none'
    err = ' +/- %.1f %%' % (100 * r['rel_error']) if r['rel_error'] else ''
    return ('abs %d at %.2f keV: foils %s in (%.1f um Al), transmission %.4g%s (factor %.4g); nominal 50 um per '
            'unit: %.4g' % (r['setting'], r['energy_kev'], foils, r['thickness_um'], r['transmission'], err,
                            r['factor'], r['nominal_transmission']))


def main(argv=None):
    """``python -m lss_core.absorbers ENERGY SETTING [SETTING ...]``: see ``docs/SCRIPTING.md``."""
    import argparse
    import json
    ap = argparse.ArgumentParser(prog='python -m lss_core.absorbers',
                                 description='Transmission of the absorber foils at a SPEC setting (abs n) and an '
                                             'energy, with the calibrated foils.')
    ap.add_argument('energy', type=float, help='photon energy in keV (or the wavelength in A with --angstrom)')
    ap.add_argument('settings', nargs='*', default=None,
                    help="SPEC's absorber settings, 0-63: 52, 'abs 52' or abs52 (default: every setting)")
    ap.add_argument('--angstrom', action='store_true', help="ENERGY is the wavelength in A (SPEC's #W line)")
    ap.add_argument('--json', action='store_true', help='one JSON object per setting, for other programs')
    args = ap.parse_intermixed_args(argv)
    energy = energy_kev(args.energy) if args.angstrom else args.energy
    words = ' '.join(args.settings or []).replace(',', ' ').lower().replace('abs ', 'abs').split()
    try:
        rows = [transmission(energy, _setting(w)) for w in words] if words else \
            [transmission(energy, n) for n in range(64)]
    except ValueError as exc:
        print('refused:', exc, file=sys.stderr)
        return 2
    if args.json:
        for r in rows:
            print(json.dumps(r))
        return 0
    for r in rows:
        print(_line(r))
    print('note: ' + rows[0]['note'])
    return 0


if __name__ == '__main__':
    sys.exit(main())
