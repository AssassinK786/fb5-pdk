#!/bin/bash
# DRC + LVS of every cell in fb5n_cells.gds, single cells, nice 19 (klayout is a gated heavy job: run one at a time)
D=$(cd "$(dirname "$0")" && pwd); K=$D/..; KL=${KLAYOUT:-klayout}; mkdir -p $D/rpt
gate() { bash $D/gate.sh; }
cells=${@:-$(grep -o '^.subckt [A-Za-z0-9_]*' $D/fb5n_cells.spice | awk '{print $2}')}
for c in $cells; do
  gate; rm -f $D/rpt/${c}_drc.lyrdb
  nice -n 19 $KL -b -zz -r $K/klayout/fb5.drc -rd input=$D/fb5n_cells.gds -rd top=$c -rd report=$D/rpt/${c}_drc.lyrdb > $D/rpt/${c}_drc.log 2>&1
  d=$(grep -c "<item>" $D/rpt/${c}_drc.lyrdb 2>/dev/null); d=${d:-NA}
  gate; nice -n 19 $KL -b -zz -r $K/klayout/fb5.lvs -rd input=$D/fb5n_cells.gds -rd schematic=$D/fb5n_cells.spice -rd top=$c -rd report=$D/rpt/$c.lvsdb > $D/rpt/${c}_lvs.log 2>&1
  grep -q "Congratulations\|LVS MATCH" $D/rpt/${c}_lvs.log && l=MATCH || l=MISMATCH
  echo "$c DRC=$d LVS=$l"
done
