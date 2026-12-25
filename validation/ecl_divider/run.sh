#!/bin/bash
# FB5 ECL divider validation, step 0: generate the 2:1 toggle-FF netlist and (optionally) run a DC operating point.
cd "$(dirname "$0")"; export OMP_WAIT_POLICY=passive
python3 divider.py gen
[ "$1" = tran ] && nice -n 19 python3 divider.py tran
[ "$1" = op ] && nice -n 19 python3 divider.py op | tee op.txt
