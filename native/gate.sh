#!/bin/bash
# heavy-job gate: <=2 heavy (by process name) and >2 GB available; waits
while :; do n=$(ps -eo comm | grep -cE '^(quartus_|nextpnr|openroad|klayout|ngspice)'); n2=$(ps -eo args | grep -c '[r]oute3c_v.py'); a=$(awk '/MemAvailable/{print int($2/1048576)}' /proc/meminfo)
  [ $((n+${n2:-0})) -le 1 ] && [ "$a" -ge 2 ] && break; sleep 60; done
