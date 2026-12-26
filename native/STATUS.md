# fb5n status (native/)
- N0 done: generator ported to FB5 rules (lambda 0.3), INVX1 DRC 0 / LVS MATCH.
- N1 done: INVX1 INVX2 NAND2X1 NOR2X1 BUFX2 TIEHI TIELO FILL FILL2 all DRC 0 / LVS MATCH; abutment DRC 0; LEF from GDS checked.
- N2 done (2026-12-25): lib/charlib.py, liberty tt 3.3 V / ss 3.0 V / ff 3.6 V, rpt/n2_vs_osu.txt, OpenROAD read test (tech LEF + fb5n LEF + libs + toy) 0 warnings/errors. No wire RC yet.
- N3a done (2026-12-25): NOR2X1 series PMOS 8.4 -> 12 um (N 3 um, = OSU 12/3), still 7.2 um / 3 sites / 216 um2; DRC 0 / LVS MATCH (all 9 cells), abutment DRC 0, LEF vs GDS ok, liberty re-characterized (only NOR2X1 block changed). vs OSU at 0.1 pF/0.42 ns: rise 1.55x -> 1.21x, fall 1.04x -> 1.14x; pin cap A 0.0316 -> 0.0398 pF (OSU lib pin caps were refreshed 2026-12-25, now 0.0398). Backups *.pre_nor2.
- N3b done (2026-12-25): extracted parasitics: pex_extract.py -> fb5n_cells_pex.spice (true AS/AD/PS/PD + lumped per-net wire/poly C, no wire R), charlib.py --pex, liberty tt/ss/ff regenerated; pin caps +2.4..15 %, INV/NAND/NOR delay -1.2..+2.4 %, BUFX2 +12 %; rpt/n3b_delta.txt. Backups *.pre_n3b.
- Open: remaining cells; ECL family (see README); BUFX2 / INVX2 are wider than OSU.
