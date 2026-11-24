import cocotb
from cocotb.clock import Clock
from cocotb.triggers import RisingEdge
from cocotbext.axi import AxiStreamBus, AxiStreamSink
from cocotbext.eth import  GmiiSource ,GmiiFrame


@cocotb.test()
async def test_rx_one_frame(dut):
    dut._log.info("Hello from my first test")


    cocotb.start_soon(Clock(dut.rx_clk, 8, units="ns").start())

    #for i in range(10):
     #   await RisingEdge(dut.tx_clk)
    #dut._log.info("10 clock cycles done")


    dut.rx_clk_enable.value=1
    dut.rx_mii_select.value=0
    dut.cfg_ifg.value=12
    dut.cfg_rx_enable.value=1
    dut._log.info("settings are done")
    
    gmii_source = GmiiSource (dut.gmii_rxd, dut.gmii_rx_er, dut.gmii_rx_dv,dut.rx_clk, dut.rx_rst, dut.rx_clk_enable, dut.rx_mii_select)
    axis_sink = AxiStreamSink(AxiStreamBus.from_prefix(dut, "rx_axis"), dut.rx_clk, dut.rx_rst)   
    dut._log.info("VIP connected")


    dut.rx_rst.value = 1
    for i in range(5):
        await RisingEdge(dut.rx_clk)

    dut.rx_rst.value = 0
    for i in range(5):
        await RisingEdge(dut.rx_clk)

    dut._log.info("Reset is done")


    payload = bytes(range(64))
    dut._log.info("Payload: %s", payload.hex(" "))
    await gmii_source.send(GmiiFrame.from_payload(payload))
    rx = await axis_sink.recv()
    dut._log.info("RX data: %s", bytes(rx.tdata).hex(" "))
    assert bytes(rx.tdata) == payload, "Data mismatch"
    assert rx.tuser == 0, "DUT flagged frame as bad"
    dut._log.info("All RX checks passed")





