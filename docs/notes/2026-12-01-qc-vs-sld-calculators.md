# The reader's Qc and β per subphase against the SLD calculators (#283)

- **Date, who:** 2026-12-01, Reflection guy (data session), for #283.
- **Answer:**
  - **Electron counting agrees.** The reader's `fresnel.SUBPHASES` give the same electron density, and so the
    same Qc from Z alone, as periodictable to better than 5 × 10⁻⁵, for all nine subphases. The molar masses
    in `SOLUTES` agree to 6 × 10⁻⁵. Periodictable is the library behind SasView's SLD calculator and, from
    memory, NIST's online one.
  - **The calculators' Qc is 0.1–0.3 % higher, and depends on the energy.** They use the Henke f₁, which
    sits a little above Z. The reader uses Z (`fresnel` docstring: "away from absorption edges"). At 30 keV
    the two agree to 1–3 × 10⁻⁴.
  - **β differs by convention, not by error.** The reader's β comes from the total attenuation, which
    includes coherent and Compton scattering (xraylib `CS_Total_CP`). xraydb's total attenuation agrees with
    it to 0.02 % at every energy here. Periodictable's β (from Henke's f₂) counts photoabsorption only, so
    the reader's is higher: by 4 % at 8 keV, 8 % at 10 keV and 54 % at 20 keV, for water (corrected in review:
    periodictable's is 35 % lower at 20 keV, not 54 %). At high energy scattering
    dominates water's attenuation, so the gap grows.
- **Table** (the reader's densities used on both sides; reader / calculator − 1):

  | Subphase | ρₑ (e/Å³) | Qc, Z only (Å⁻¹) | Qc with f₁ at 10 keV | ΔQc at 8 / 10 / 20 keV | β at 10 keV, reader / photoabsorption only |
  |---|---|---|---|---|---|
  | water | 0.33330 | 0.02173 | 0.02177 | −0.26 / −0.18 / −0.04 % | 5.24 / 4.85 × 10⁻⁹ (+8 %) |
  | D₂O | 0.33208 | 0.02169 | 0.02173 | −0.27 / −0.18 / −0.04 % | 5.22 / 4.83 × 10⁻⁹ (+8 %) |
  | NaCl 1 % | 0.33560 | 0.02180 | 0.02184 | −0.27 / −0.18 / −0.04 % | 5.64 / 5.23 × 10⁻⁹ (+8 %) |
  | NaCl 3 % | 0.33944 | 0.02193 | 0.02197 | −0.28 / −0.19 / −0.05 % | 6.43 / 5.99 × 10⁻⁹ (+7 %) |
  | NaCl 6 % | 0.34523 | 0.02211 | 0.02216 | −0.30 / −0.21 / −0.05 % | 7.66 / 7.18 × 10⁻⁹ (+7 %) |
  | NaCl 10 % | 0.35302 | 0.02236 | 0.02241 | −0.32 / −0.23 / −0.06 % | 9.38 / 8.83 × 10⁻⁹ (+6 %) |
  | KCl 7 % | 0.34552 | 0.02212 | 0.02217 | −0.31 / −0.22 / −0.06 % | 10.05 / 9.69 × 10⁻⁹ (+4 %) |
  | CaCl₂ 5 % | 0.34564 | 0.02213 | 0.02217 | −0.30 / −0.21 / −0.06 % | 8.81 / 8.35 × 10⁻⁹ (+5 %) |
  | CaCl₂ 10 % | 0.35773 | 0.02251 | 0.02257 | −0.33 / −0.24 / −0.07 % | 12.64 / 12.13 × 10⁻⁹ (+4 %) |

  The fixed preset `QC_WATER = 0.0217` is 0.13 % below the water row's Z-only value, and 0.31 % below the
  10 keV value with f₁.
- **What the differences are worth:**
  - **Qc:** a 0.2 % change of Qc moves R/R_F far above the edge by about 0.8 %, from (1 + Δ/Qc)⁴. Qc and Qoff
    are nearly degenerate (`fresnel` docstring), so most of it would go into Qoff. That is well inside the
    preset's own rounding and the edge fits' Qoff spread.
  - **β:** a wrong β moves the edge fit's σ_Q, and Qoff barely (`docs/studies/qoff_resolution/summary.md`,
    "A wrong β"). An 8 % change of β is far smaller than the factor 2 tested there.
  - **So no number of the reader needs to change.** If the owner wants f₁ rather than Z, it is a small rule
    11 change (`OUTPUT_DECISIONS`). Which β convention belongs in the Fresnel factor is a physics choice. The
    total cross-section matches the optical theorem; Henke's f₂ is the usual tabulation.
- **Not checked:** the densities themselves. Both sides took the reader's values (CRC Handbook, from memory).
  Neither calculator has a table of solution densities.
- **How it is known:** a run, with periodictable 2.1.0 and xraydb 4.6.2 in a venv apart from the reader's.
  It used `periodictable.xray_sld(formula, density=ρ, energy=E)`, with the formula by mass fraction
  (`'3%wt NaCl // H2O'`). Then Qc = 4√(π · SLD), and β = λ² · SLD_imag / 2π. xraydb used
  `material_mu('H2O', E, density=ρ, kind='total')`. The reader's values came from `lss_core.fresnel`
  (`SUBPHASES`, `beta_of`). Nothing in the reader changed.
