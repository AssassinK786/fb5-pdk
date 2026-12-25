# usage: openroad -exit sta/read_test.tcl   (env FB5=<pdk root>, CORNER=tt_3p3v_27c)
set fb5 $::env(FB5); set c $::env(CORNER)
read_lef $fb5/digital/lef/fb5_tech.lef
read_lef $fb5/native/fb5n_cells.lef
read_liberty $fb5/native/lib/fb5n_$c.lib
read_verilog $fb5/native/sta/toy.v
link_design toy
create_clock -name vclk -period 5
set_input_delay 0 -clock vclk [get_ports {a b}]
set_output_delay 0 -clock vclk [get_ports {y z}]
report_checks -path_delay max -format full
report_cell_usage
