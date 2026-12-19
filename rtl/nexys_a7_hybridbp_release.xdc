## ILA-free release constraints for hybridbp_release_top
## Nexys A7-100T, Artix-7 XC7A100T-CSG324-1

set_property PACKAGE_PIN E3 [get_ports clk]
set_property IOSTANDARD LVCMOS33 [get_ports clk]
create_clock -period 10.000 -name sys_clk_pin [get_ports clk]

set_property PACKAGE_PIN C12 [get_ports rst_btn]
set_property IOSTANDARD LVCMOS33 [get_ports rst_btn]

set_property PACKAGE_PIN J15 [get_ports mode]
set_property IOSTANDARD LVCMOS33 [get_ports mode]

set_property PACKAGE_PIN H17 [get_ports {led[0]}]
set_property IOSTANDARD LVCMOS33 [get_ports {led[0]}]
set_property PACKAGE_PIN K15 [get_ports {led[1]}]
set_property IOSTANDARD LVCMOS33 [get_ports {led[1]}]
set_property PACKAGE_PIN J13 [get_ports {led[2]}]
set_property IOSTANDARD LVCMOS33 [get_ports {led[2]}]
set_property PACKAGE_PIN N14 [get_ports {led[3]}]
set_property IOSTANDARD LVCMOS33 [get_ports {led[3]}]
set_property PACKAGE_PIN R18 [get_ports {led[4]}]
set_property IOSTANDARD LVCMOS33 [get_ports {led[4]}]
set_property PACKAGE_PIN V17 [get_ports {led[5]}]
set_property IOSTANDARD LVCMOS33 [get_ports {led[5]}]
set_property PACKAGE_PIN U17 [get_ports {led[6]}]
set_property IOSTANDARD LVCMOS33 [get_ports {led[6]}]
set_property PACKAGE_PIN U16 [get_ports {led[7]}]
set_property IOSTANDARD LVCMOS33 [get_ports {led[7]}]

set_false_path -from [get_ports rst_btn]

## The physical mode switch is asynchronous. Cut only its path to the first
## synchronizer stage; the mode_sync_reg[0] -> mode_sync_reg[1] path and all
## synchronized register-to-core paths remain timed.
set_false_path -from [get_ports mode] -to [get_pins {mode_sync_reg[0]/D}]

## LEDs are human-visible status indicators, not synchronous data outputs to
## an external capture clock. Exclude only these output endpoints from timing.
set_false_path -to [get_ports {led[*]}]
