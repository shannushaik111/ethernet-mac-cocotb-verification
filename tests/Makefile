SIM ?= icarus
TOPLEVEL_LANG = verilog

RTL_DIR = ../rtl_src/rtl

TOPLEVEL = eth_mac_1g
VERILOG_SOURCES += $(RTL_DIR)/eth_mac_1g.v
VERILOG_SOURCES += $(RTL_DIR)/axis_gmii_tx.v
VERILOG_SOURCES += $(RTL_DIR)/axis_gmii_rx.v
VERILOG_SOURCES += $(RTL_DIR)/mac_ctrl_tx.v
VERILOG_SOURCES += $(RTL_DIR)/mac_ctrl_rx.v
VERILOG_SOURCES += $(RTL_DIR)/mac_pause_ctrl_tx.v
VERILOG_SOURCES += $(RTL_DIR)/mac_pause_ctrl_rx.v
VERILOG_SOURCES += $(RTL_DIR)/lfsr.v
MODULE = test_tx_basic,test_rx_basic,test_tx_scoreboard,test_rx_scoreboard,test_tx_sizes,test_rx_sizes,test_rx_error_injection,test_tx_error_injection,test_tx_ifg,test_coverage_report
include $(shell cocotb-config --makefiles)/Makefile.sim
