import cocotb
from cocotb.clock import Clock
from cocotb.triggers import RisingEdge


@cocotb.test()
async def test_tx_one_frame(dut):
    dut._log.info("Hello from my first test")


    cocotb.start_soon(Clock(dut.tx_clk, 8, units="ns").start())

    #for i in range(10):
     #   await RisingEdge(dut.tx_clk)
    #dut._log.info("10 clock cycles done")


    dut.tx_clk_enable.value=0
    dut.tx_mii_select.value=0
    dut.cfg_ifg.value=12
    dut.cfg_tx_enable.value=1
    dut._log.info("settings are done")
    

    dut.tx_rst.value = 1
    for i in range(5):
        await RisingEdge(dut.tx_clk)

    dut.tx_rst.value = 0
    for i in range(5):
        await RisingEdge(dut.tx_clk)

    dut._log.info("Reset is done")







