# Wavelength spread dλ/λ for the .ort header: 1.4e-4 FWHM, as an estimate

- **Date, who:** 2026-12-01, questor. Asked of the owner for #308 (item 1, #290).
- **Answer:** Use **1.4 × 10⁻⁴ as the FWHM of dλ/λ**, **marked as an estimate**. The number is the assistant's recollection of the intrinsic bandwidth of a Si(111) double-crystal monochromator; the owner said "use your 1.4e-4 FWHM, but note that it is an estimate". It has **not** been confirmed by beamline staff, and the owner gave no energy or crystal dependence (assumed none). For the header's `error_value` with `value_is: sigma` the FWHM converts to σ = FWHM / 2.355 = 5.9 × 10⁻⁵ (reading: a Gaussian profile; main man to check the convention). The `.ort` header and its comments should say "estimate, not measured".
- **How it is known:** the owner's answer only; the number comes from memory and was not checked, nothing was run.
- **Numbers that changed:** none yet. When #290 is built, sQz taking the wavelength term would be a new number (OUTPUT_DECISIONS row).
