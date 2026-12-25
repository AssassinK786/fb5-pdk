# FB5 second paper circuit: SiGe ECL static frequency divider (outline / plan, nothing simulated yet)

## 1. Source and how to compare
**Paper:** E. Sönmez, S. Chartier, P. Abele, A. Trasser, H. Schumacher (Univ. Ulm), "Sensitivity Matched Static Frequency Divider
Using A 0.8 µm SiGe HBT Technology", GeMiC 2005 (German Microwave Conference), pp. 152-155 (open copy, Duisburg-Essen
DuEPublico, file 6a_1.pdf). SOURCES.md only said "ECL divider paper (0.8 um SiGe ECL BiCMOS)"; this is the best match found.
Paper confirmed 2026-12-25 (local copy in docs/, gitignored). Extra details from the full text: emitter length 1.4 um (smallest device, chosen for speed), divider core 95 x 73 um2, current sources are high-ohmic resistors (no mirrors), single feedback emitter follower per latch, about 5 fF differential sub-collector coupling between the upper current-switch strips counted twice in the RL-C corner.
**Circuit:** 16:1 divider = four cascaded 2:1 static master-slave toggle flip-flops, each two ECL D-latches (reading pair +
latching pair, one feedback emitter follower per latch, current sources as plain high-ohmic resistors, 3 levels, single-ended
clock drive, complementary input AC-grounded). Key idea: "sensitivity matching" - stage 2 is detuned (load 150 -> 250 ohm, lower
bias) so its self-oscillation frequency sits at stage 1's output frequency, so no buffer is needed. Per-stage RC supply filters.
**Technology vs FB5:** paper = Atmel 0.8 µm SiGe HBT, 0.5 µm effective emitter, 3 Al layers, fT 80 GHz (selective collector
implant), 4 V; stage device 1.4 µm emitter, CJS 19 fF. FB5 = IBM-5HP-class, 0.5 µm CMOS, fT/fMAX 47/65 GHz (hp), 3.3 V.
**Interpretation:** FB5 is ~1.7x slower in fT, so absolute frequencies cannot match; do not tune FB5 to hit 25 GHz. Compare
(a) shape and ordering (sensitivity curve: floor at low f from slew rate, peak near self-oscillation f, roll-off above), (b) power
per stage, and (c) a scaled figure of merit, f_max / fT, and f_SO / fT. Also run an "fT-scaled" check (TF and CJ scaled to fT = 80 GHz,
labelled as a what-if, not a claim about FB5). Paper SPICE-vs-measurement agreement is only as good as its device model; do not claim more.

## 2. Targets from the paper (headline values only; my own summary)
| item | quantity | use |
|---|---|---|
| abstract / Fig. 11 | 16:1 divider works up to ~25 GHz, 240 mW at 4 V (~60 mA over 4 stages), input sensitivity about -2 dBm at 24 GHz | power per stage, sensitivity level |
| Fig. 11 | single-ended input-sensitivity vs clock frequency for stage 1, stage 2 alone and the full chain (dBm, 0-28 GHz) | main curve to reproduce (stage 1 alone, stage 2 alone) |
| Fig. 11 text | low-f sensitivity loss from sine-wave slew rate; stage-1 self-oscillation and sensitivity shift up when loaded by stage 2 (100 fF DC block, small bases) instead of pad + 50 ohm | loading effect: run stage 1 with both loads |
| design text | RL range limits: lower end loop gain < 1 (no self-oscillation), upper end self-oscillation f drops; stage-2 RL 150 -> 250 ohm; RL x CJS low-pass limits fmax | RL sweep vs f_SO |
| Fig. 5 | CJS vs emitter length (ceb electrode), 19 fF at 1.4 µm | check against FB5 CJS (8 fF for 0.5 x 2.5 um; scale) |
| Figs. 7-10 (supply filters, >40 dB isolation 9-50 GHz) | passive filter measurements | NOT reproduced (no models) |
Chip area / photographs (Figs. 3, 6): not reproduced.

## 3. Circuit plan in FB5
- **2:1 stage:** two ECL latches in master-slave, standard topology of the paper (Figs. 1, 2, 4); resistors sized by me because the paper
  gives only RL (~150 ohm stage 1 region, 230 ohm quoted estimate, 250 ohm stage 2). Start: swing ~250-300 mV (as the FB5 ECL ring), tail
  Iee per latch 1-1.5 mA hp-equivalent, RL = swing/Iee_switched, follower 0.5 mA, emitter resistors as current sources (R = (Vcc-Vbe stack)/I).
- **Devices:** `fb5npn_hp` everywhere (fT peak ~1 mA/unit; smallest device, area 1-2 as in "smallest transistor is optimal"). `hb` not needed
  (no tail transistors: resistor sources); use `hb` only if the VCE of a level exceeds 3.3 V in a 4 V variant. Supply 3.3 V main run
  (3-level stack incl. follower needs ~2.5 V + swing), 4 V as option to match the paper's power.
- **Parasitics:** no layout. Add wiring C of 5-15 fF per critical node (collectors, latch cross-couples) as a sweep; pad on first-stage input
  (50 fF) and output (pad + 50 ohm) as in the paper's stand-alone stage test. No spirals; stage filters replaced by ideal supply + 100 fF-class
  decoupling (optionally an RC supply filter for the cascade).
- **Testbench:** (i) DC op point, VCE/VBE table; (ii) self-oscillation: clock input off, find the free-running frequency at the output via
  transient + FFT/period count; (iii) sensitivity: sine at f_clk with amplitude A (dBm into 50 ohm, single-ended, DC level at ECL common
  mode), transient 40-80 clock periods, divide-by-2 check = output period count and spectral line at f/2 vs f/3 or f; bisect A for lock at 8-10
  frequencies per stage; (iv) power from the supply current; (v) cascade 2 x 2:1 with the paper's detune (RL 150 -> 250 ohm).
- Use `.option` tuned for transient (reltol 1e-4, small tstep = period/50); startup kick on the latch.

## 4. Steps (each <= 45 min; heavy = long ngspice, run alone, nice 19, OMP_WAIT_POLICY=passive)
| # | step | time |
|---|---|---|
| 0 | skeleton `divider.py` generator copied from gilbert.py (env variables RL, IEE, CPAR) | 30 min |
| 1 | 2:1 netlist (stage 1), DC op point table, VCE check | 40 min |
| 2 | self-oscillation: f_SO vs RL and Iee (heavy, ~10 transient runs, ~10 min) | 40 min |
| 3 | divide check at one frequency with large drive; verify f/2 output, swing | 30 min |
| 4 | sensitivity sweep, stage 1 (frequency x amplitude bisect; **heavy**, ~20-30 min runtime) | 45 min |
| 5 | stage 2 detuned (RL 250 ohm, low bias) + sensitivity (**heavy**) | 45 min |
| 6 | cascade stage1 -> stage2 loading study, f_SO shift (**heavy**) | 40 min |
| 7 | corners (HBT-only, CMOS cards irrelevant): res_low/typ/high, +-10 % supply, 27/85 C; and VBIC `_v` cross-check (**heavy**) | 40 min |
| 8 | Cpar and fT-scaled what-if sensitivity runs | 30 min |
| 9 | comparison table + README.md in the style of gilbert_glenn95 (Circuit / table / Discussion / Not modelled / Files), `run.sh`, `make check`-compatible smoke test | 45 min |
Total ~6 h in 9 light steps; heavy runs total < 1.5 h CPU.

## 5. Risks, unknowns and "agrees"
- Rbb' 124 ohm (user value; papers say ~200-290) strongly limits ECL latch bandwidth; run once with 200 ohm to bound the effect.
- CJS/CCS: FB5 CJS 8 fF (0.5 x 2.5 um) is a PDK estimate; paper device is 19 fF at 1.4 µm, sub-collector coupling 5 fF measured; RL x CJS pole matters.
- Unpublished: resistor/current values, device multiplicity, bias details, input dBm reference plane and cable/pad loss. Atmel model not public.
- GP model has no breakdown/self-heating; keep VCE < 3.3 V (VBIC check in step 7).
- The 80 vs 47 GHz fT gap may make FB5 divider f_max ~20-30 % lower or the f_SO/fT scaling differ.
**Agrees if:** (1) FB5 stage-1 divides to a few tens of GHz and f_max/fT is within ~0.3x-1.0x of the paper (25 GHz/80 GHz = 0.31 for the full chain,
stage-1 higher); (2) sensitivity curve has the paper's shape (rising at low f, minimum near f_SO, roll-off); (3) detuned stage 2 has lower f_SO and a minimum
shifted lower than stage 1, and loaded stage 1 shifts up relative to unloaded; (4) power per stage within ~2x of 60 mW at 4 V. Disagreement is reported
as is, with the dominant cause (rbb', CJS, fT) named, as in the Gilbert validation.
