# Liberty changelog (fb5_osu_*.lib)

## pin capacitances re-measured with the FB5 models
- The earlier re-characterization (recharz, 2026-10-19) re-simulated delay and power only; the input-pin `capacitance`,
  `rise_capacitance` and `fall_capacitance` values were still the 5 V OSU values and identical in tt/ss/ff.
- They are now measured with the FB5 BSIM3 models (`models/fb5.lib`, corners tt 3.3 V / ss 3.0 V / ff 3.6 V, 25 C):
  a 0-V-0 ramp on the pin, charge integrated from the source current in a rising and a falling window, side inputs
  at sensitizing values, output unloaded (same method as the native fb5n characterizer, `native/lib/charlib.py`).
  `rise_capacitance` / `fall_capacitance` are the rise / fall charge values; `capacitance` is their mean.
- 67 input pins of the 32 core cells changed per corner (201 lines each). Pad cells and everything else are unchanged.
- Typical effect: +24 % .. +68 % (median about +45 %); e.g. INVX1 A 0.0161 -> 0.0267 pF (tt). fb5n INVX1/NAND2 and the
  OSU INVX1/NAND2 input capacitances now agree.
- Previous files: `*.lib.pre_pincap`. The `*.lib.report` files come from the recharz run and are not regenerated from the lib.

Reproduce: `OSU_NETLIST=<path>/osu050_stdcells.sp python3 tools/pincap_fb5.py measure` then
`python3 tools/pincap_fb5.py splice` (cell list in `tools/osu_core_cells.txt`; work files in `tools/pincap_work/`).
