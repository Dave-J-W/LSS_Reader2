"""The words of the MCA preset panel (views/mcapresetpanel.py, #636: the spec of the MCA fit options as presets): its
choices and its tooltips, kept apart so that the panel's file holds its logic. Rule 9: labels short, the why here."""

MCA_ESCAPE_TEXT = (('strip', 'strip (Reed\'s fraction)'), ('auto', 'auto (fitted where it matters)'), ('fit', 'fitted'),
                   ('none', 'none'))
MCA_WIDTH_TEXT = (('auto', 'auto (detector for one spectrum, the sum for a series)'), ('detector', 'from the detector'),
                  ('sum', 'from the sum'))
HELD_TEXT = ((True, 'held: fitted on the sums, then held at each point'), (False, 'free at each point'))
HELD_TIP = ('Held: its size is fitted once on the sums and then held in proportion to the line at each point, so '
            'it adds no free number per point; free: fitted at each point.')
CUSTOM_TERMS = 'custom terms'
FALLBACK = 'The rate blur is fitted without: no count rates yet'
NO_DETECTOR = 'none: no rate law, or a law file'
TITLE = 'Fit options'

COMBO_TIP = ('A preset holds every choice of the MCA fit: the sum fit\'s shape, background, width and escapes, the '
             'line model of the per-element fits (tail, step, pulls) and their background. The line itself (its '
             'centres) and the energy range come from the scan and the Range field, below in "This fit", and are not '
             'part of a preset. The built-ins come first; your own, saved with "Save preset…", after the line. '
             '"(modified)": the options differ from the preset chosen. The detector\'s noise is the detector\'s, not '
             'the method\'s: choosing a preset leaves the window\'s noise as it is, and a preset saved with another '
             'noise is not "(modified)" for it.')
KEPT = (' Typed in the MCA tab\'s units, eV as its axis and Range field (channels with the calibration off); the fit '
        'gets keV.')
WIDTH_TIP = ('The reader\'s fit (not XeRay\'s): where the line width comes from. "From the detector" fixes it at the '
             'detector\'s resolution at the first centre (the element\'s line), or at the line XeRay found when no '
             'centre is given: FWHM = sqrt(noise^2 + 8 ln2 x 3.65 eV x 0.115 x E); the Fixed FWHM above is then '
             'ignored. "From the sum" fits it on the sum of the selected spectra and holds it for each. "Auto", the '
             'default (the owner, #308 item 2; #334): the detector for one spectrum, the sum for a series (on a public '
             'blank with a known line, one spectrum\'s bias went from -8 % to -2 % with honest errors; OUTPUT_DECISIONS '
             '2026-12-01). The detector\'s width needs the detector\'s own noise (measured 0.065 and 0.105 keV on the '
             'owner\'s two readouts) and reads about 6 % low with real line shapes (C69), 32 % low where the line is '
             '1.65 x the model\'s width. The Script pane writes detector_width=None, True or False to match.')
NOISE_TIP = ('The detector\'s electronic noise as a FWHM (keV): calibrate it on a strong peak, noise^2 = FWHM^2 - 8 ln2 '
             'x 3.65 eV x 0.115 x E (0.12 keV is typical of a Vortex; an assumption). Once you change it, the reader '
             'remembers that you set it: only then does the fit chosen from the conditions (Preferences) use a fit '
             'with the width from the detector. Until you set it, Fit lines measures the noise from the elastic '
             'peak\'s width on the series\' sum wherever the beam energy is known (#Energy, else the scan\'s '
             'wavelength; #459), and uses that in place of 0.12 keV; the Messages pane says what it measured, or why '
             'it could not (the elastic outside the spectra, a line on it, a poor fit).')
ESCAPE_TIP = ('The reader\'s fit (not XeRay\'s): the Si K escape peaks. "Strip", the default until the owner chooses '
              '(#261): before fitting, subtract each spectrum\'s escape spectrum, what was measured 1.740 keV higher '
              'times Reed\'s escape fraction (about 0.1 % at 10 keV; constants from memory). Under 10 keV the '
              'elastic\'s escape peak at 8.26 keV sits under Zn Ka (C42). "Auto": the escape\'s size and offset fitted '
              'on the series\' sum, and then kept as a free term of each spectrum, only where it is large under the '
              'line\'s box and apart from the line (the gate, set on the ten public blanks); elsewhere the strip. On '
              'the 6.1 keV blanks it took the Ti K bias from -8 % to +1 % and the limits\' coverage from 0.60 to 0.96; '
              'at 9.2 and 10 keV it never fits the escape (C92). "Fitted": always fitted (worse where the line sits on '
              'the escape, Ni K at 9.2 keV). "None": no escape treatment. What was done is said in the Messages pane.')

WIN_TIP = ('Half width of each line\'s fit window; 0: three times the line\'s estimated FWHM (at least 6 points). Lines '
           'whose windows overlap are fitted together.' + KEPT)
FW_TIP = ('A fixed FWHM for every line (e.g. the detector\'s resolution, about 150 eV at 6 keV); 0: fitted, or as "Line '
          'width" below says.' + KEPT)
RNG_TIP = 'The energy range to fit, "min:max"; empty: the Range field\'s.' + KEPT
CEN_TIP = ('Line energies to start from, comma-separated, e.g. 8047.8 for Cu Ka1; empty: found automatically. Fit lines '
           'then fits the first one (the element\'s line) and needs it inside the range.' + KEPT + ' Options saved '
           'before 2026-12-08 held the number as typed: an energy no line can have in keV (a centre of 100 or more) is '
           'read as eV.')
DELETE_TIP = ('Delete the preset of your own that is chosen (asked first); the options go back to the preset the window '
              'starts at (the default, "Tail, scatter held", since #640).')
FALLBACK_TIP = ('Every part of a preset is fitted as asked (lss_core.fitcore.presets.to_options, since 2026-12-14), '
                'except the rate blur: it needs each element\'s input count rates and a count-rate law, and no input '
                'count rates reach the per-element fit from the window or the Experiment layout yet (the seven-element '
                'detector\'s two laws ship since 2026-12-14). So the scatter is held without the blur, whatever law '
                'the preset names. '
                'Fit lines fits the rest, and its command says what it left out: ')
NO_LAW = 'No rate law ships yet.'
LAW_FILE = ('The rate law named: the file %s (kept with the preset; not used until input count rates reach the fit '
            'from the window).')
LAW_DETECTOR = ("The rate law: the detector %s's (shipped; not used until input count rates reach the fit from the "
                "window).")

# ---- #421: the pile-up correction (the detector's setting, not a preset's) ----
PILEUP_TEXT = 'on'
PILEUP_AUTO = 'Automatic'
PILEUP_TIP = ('Pile-up correction: after the fits, every line is multiplied by e^(tau r) per detector element and '
              'spectrum, r the element\'s own count rate (counts over the preset count time, as the dead-time factor '
              'leaves them). At high rates two photons within the pulse-pair time are counted as one, and the '
              'dead-time correction does not give them back: on the beamline\'s seven-element Xspress3X a line reads '
              'about 8 % low at 0.1 Mcps per element and 23 % at 0.3 Mcps (#631, the study of how a line\'s share '
              'falls with the element\'s rate; tau 0.85 +- 0.12 us measured on real 10 keV scans). The per-element '
              'fits take each element\'s own factor; the sum\'s rows take the elements\' factors weighted by their '
              'rates.\n\nTicked by default for the seven-element Xspress3X\'s files (the owner, 2026-12-14), unticked '
              'for any other detector, whose tau has not been measured: type one to correct those. Ticking or '
              'unticking it keeps your choice for every file; "Automatic" goes back to the default.\n\nThe factor\'s '
              'error from tau is the same for every spectrum at once, so it is not in the error bars: Export writes '
              'it to _flu_pileup.txt beside _flu.txt. The command text and the recipe record the correction. It needs '
              'the files read per element (Preferences\' per-element fits, on by default). It is the detector\'s '
              'setting: choosing a preset leaves it as it is.')
PILEUP_AUTO_TIP = ('Back to the default: the correction on for the seven-element Xspress3X\'s files, off for any '
                   'other detector\'s (unless a tau is typed). Greyed while it is the default.')
PILEUP_TAU_TIP = ('tau, the loss per event (us): "measured" is the seven-element Xspress3X\'s 0.85 us (#631). Type one '
                  'for another detector, measured on its own busy scans; a typed tau corrects any detector\'s files.')
PILEUP_SIGMA_TIP = ('The error of the typed tau (us); "measured" is 0.10 us with the measured tau, none with a typed '
                    'one. It goes into the factor\'s error in _flu_pileup.txt, not into the error bars.')
