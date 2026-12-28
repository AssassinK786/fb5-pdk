#!/bin/bash
# usage: s1probe.sh LABEL "ENV=.. ENV=.." f dBm  -> appends to div16A_s1probe.csv (one ngspice at a time, gate by process name)
cd "$(dirname "$0")"; . ./s1env.sh
lab=$1; shift; ev=$1; shift
for kv in $ev; do export "$kv"; done
for i in $(seq 15); do
  n=$(ps -eo comm | grep -cE '^(openroad|ngspice|nextpnr|quartus|klayout)'); l=$(cut -d' ' -f1 /proc/loadavg); mem=$(awk '/MemAvailable/{print int($2/1024)}' /proc/meminfo)
  if [ "$n" -le 1 ] && awk "BEGIN{exit !($l<3)}" && [ "$mem" -gt 2000 ]; then break; fi; sleep 60
done
timeout 300 nice -n 19 python3 s1probe.py "$@" "$lab" | tee -a div16A_s1probe.csv
