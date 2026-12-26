# fb5n - native standard cells for the FB5 CMOS part (work in progress)

Own cell family for the 0.5 um / 3.3 V CMOS of the FB5 SiGe BiCMOS PDK. Drawn by `gen_cells.py` from the public
SCMOS SUBM lambda rules (lambda = 0.3 um) used by `klayout/fb5.drc`; no third-party layout is read or copied.
Status: steps N0 (port proof), N1 (first 9 cells) and N2 (liberty tt/ss/ff + OpenROAD read test) done; wire/layout parasitics not yet included.

## Frame
- Row height 30.0 um (100 lambda), site 2.4 um (8 lambda) = the pitch and height of the OSU cells in `digital/`, so fb5n and OSU cells can share a row/site (`SITE core`).
- m1 rails 1.8 um wide centred on y = 0 (gnd) and y = 30 (vdd); ptap / ntap on the rails inside every cell;
  n-well y 15..31.5 um, overhanging the sides by 1.2 um so abutting cells keep well spacing.
- Pins: metal1, on the 2.4 um vertical track grid (same as the tech LEF metal2 pitch); output on the second track.
- Layer numbers: `klayout/layers.txt`. SPICE models nfet/pfet, L = 0.6 um.

## Rule table
`gen_cells.py` carries `RULES` = (lambda multiple, FB5 rule id, line in `klayout/fb5.drc`): poly width/gate 2, poly space 3,
end cap 2, source/drain beyond gate 3, contact 2 / space 3 / active-enc 1 / poly-enc 1 / m1-enc 1 / contact-gate 2,
select enclosure 2, m1 width/space 3/3, nwell 12 wide, 6 to active, 6 space, via1 2/3.
Method: geometry is authored on a 0.2 um design grid (ported from an earlier 0.35 um native library) and scaled by 1.5 on write,
so every lambda rule scales exactly; schematics are scaled the same way (w x1.5, l 0.4 -> 0.6 um).

## Cells (um2; OSU from `digital/`)
INVX1 144 (OSU 144), INVX2 216 (144), NAND2X1 216 (216), NOR2X1 216 (216; N3a: series PMOS 12 um = OSU, same footprint), BUFX2 288 (216), TIEHI 144, TIELO 144, FILL 72, FILL2 144.
All: DRC 0, LVS MATCH; abutment test (row + mirrored row) DRC 0; LEF built from GDS (`lefchk/lef_from_gds.py`) and checked (`lefchk/lef_vs_gds.py`).

## Run
**Note:** `gen_cells.py` builds only the cells listed in `NCELLS` (comma list). If `NCELLS` is unset it
defaults to `INVX1` and overwrites `fb5n_cells.gds/.spice/.lef` with INVX1 alone, so always export the full
list below before regenerating.
```
cd native
export NCELLS=INVX1,INVX2,NAND2X1,NOR2X1,BUFX2,TIEHI,TIELO,FILL,FILL2
klayout -b -zz -r gen_cells.py -rd out=.     # fb5n_cells.gds / .spice / .lef
./check.sh                                   # DRC + LVS per cell -> rpt/
klayout -b -zz -r abut_test.py               # abut_test.gds, then DRC with top=ABUT
klayout -b -zz -r lefchk/lef_vs_gds.py
```
`gen_cells.py` still contains the other builders (NAND3, OAI21, AOI21, MUX2, ...) from the port; they are not yet
enabled or checked for FB5.

## N2 - liberty (characterization)
    cd native/lib && OMP_WAIT_POLICY=passive CHARPOOL=2 nice -n 19 python3 charlib.py --corner tt   # also ss, ff (~1 min each)
Outputs `lib/fb5n_tt_3p3v_27c.lib`, `fb5n_ss_3p0v_25c.lib`, `fb5n_ff_3p6v_25c.lib` (corners/conditions as the re-characterized FB5 OSU libs, `tools/run_recharz_fb5.sh`: 3.3 / 3.0 / 3.6 V; tt at 27 C = model TNOM, ss/ff 25 C). Models `../models/fb5.lib` (tt/ss/ff cards, fb5n/fb5p), schematic `fb5n_cells.spice` + estimated junction areas, N3b: **layout-extracted netlist** `fb5n_cells_pex.spice` (`pex_extract.py`, `charlib.py --pex`): true AS/AD/PS/PD + lumped wire/poly C per net, no wire R. Index tables identical to the FB5 OSU liberty (load 0.025..0.6 pF, slew 0.06..1.2 ns). NLDM delay/transition (max over side-input states), pin caps, leakage (gmin-extrapolated), internal power; TIE/FILL are no-arc cells with area + pg_pin. Comparison with OSU: `rpt/n2_vs_osu.txt` (`lib/compare_osu.py`). OpenROAD read test: `sta/read_test.tcl` + `sta/toy.v` (env FB5=<pdk root>, CORNER=<lib suffix>); logs `sta/read_test_*.log`. `lib/work*/` are scratch decks (regenerable).
Note: the FB5 OSU liberty pin caps are carried over unchanged from the 5 V OSU lib (recharz re-simulates delay/power only), so the pin-cap column of the comparison is not like-for-like.

## Next (N3)
Parasitic-extracted spice (KLayout extraction) for wire/pin caps, wider cell set (NAND3, NOR3, AOI/OAI, XOR, MUX, latch/DFF, drive strengths), then P&R trial with fb5n mixed with OSU cells.

## Later: ECL / CML family with the SiGe NPN (plan only, no layout yet)
Needs a layout builder for the NPN (pbase layer 58, emitter = n+ in pbase, B.16.x rules, collector = nwell with n+ tap and
deep-collector spacing) and an RP (hires, layer 34) resistor builder; LVS already extracts npn and resistors need a deck addition.
- Differential buffer / level shifter: NPN pair + tail current source (NMOS mirror or NPN + RE), load resistors RC, emitter followers
  for output level shift; swing ~300-400 mV, tail 0.5-1 mA.
- Latch: two stacked diff pairs (data pair over clock pair) with cross-coupled hold pair, same loads; D flip-flop = 2 latches.
- XOR / mux: stacked pairs (2-level series gating), top level shifted by an emitter follower.
- Cell frame: height tied to a tail-bias rail (extra rail vbias + vee/vcc), diff pins as adjacent track pairs, matched-pair
  placement (equal NPN orientation, common-centroid for the tail mirror), generous guard rings (collector wells share vcc).
- Needed first: swing/bias convention, a CMOS-to-ECL and ECL-to-CMOS level converter, bias generator cell, and a small 
  characterization (delay vs tail current) against the ECL ring numbers in `validation/`.

## N3b - extracted parasitics
    cd ~/pdks/fb5/native && nice -n 19 klayout -b -zz -r pex_extract.py          # -> fb5n_cells_pex.spice, rpt/pex_fb5n.txt
    cd lib && OMP_WAIT_POLICY=passive CHARPOOL=2 nice -n 19 python3 charlib.py --corner tt --pex   # also ss, ff; python3 n3b_delta.py fb5n = change vs the schematic libs (*.lib.pre_n3b)
Caps in the header of `pex_extract.py` (IBM 5HP-derived area caps, PROXY fringe); no wire R, no poly fringe.

### N3b results (extracted vs schematic, from rpt/n3b_delta.txt)
- Input pin cap +2.3...+5 % (INVX2 +15 %: wide drain/gate overlap in the layout); delay at 0.1 pF -1...+2.4 %, except BUFX2 +12 % (internal node cap between the two stages; +16...+18 % at light load). Same trend in tt/ss/ff.
- BUFX2 is the candidate for compaction (N3c).

### Speed table (extracted libs, A->Y, 50 fF load, 180 ps input slew; ps)

| cell | arc | tt rise/fall | ss rise/fall | ff rise/fall |
|---|---|---|---|---|
| INVX1 | A->Y | 163 / 159 | 197 / 183 | 139 / 141 |
| INVX2 | A->Y | 115 / 114 | 139 / 132 | 97 / 100 |
| NAND2X1 | A->Y | 212 / 136 | 258 / 170 | 180 / 111 |
| NAND2X1 | B->Y | 184 / 144 | 222 / 170 | 157 / 123 |
| NOR2X1 | A->Y | 183 / 233 | 238 / 272 | 144 / 205 |
| NOR2X1 | B->Y | 170 / 191 | 209 / 221 | 141 / 169 |
| BUFX2 | A->Y | 273 / 292 | 329 / 358 | 233 / 246 |

Table from the Liberty NLDM tables (bilinear interpolation).
