import cocotb
import random
from cocotb.clock import Clock
from cocotb.triggers import RisingEdge
from cocotbext.axi import AxiStreamBus, AxiStreamSink
from cocotbext.eth import GmiiSource, GmiiFrame

@cocotb.test()
async def test_rx_sizes(dut):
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
    
    gmii_source = GmiiSource(dut.gmii_rxd, dut.gmii_rx_er, dut.gmii_rx_dv, dut.rx_clk, dut.rx_rst, dut.rx_clk_enable, dut.rx_mii_select)
    axis_sink = AxiStreamSink(AxiStreamBus.from_prefix(dut, "rx_axis"), dut.rx_clk, dut.rx_rst)
    dut._log.info("VIP connected")


    dut.rx_rst.value = 1
    for i in range(5):
        await RisingEdge(dut.rx_clk)

    dut.rx_rst.value = 0
    for i in range(5):
        await RisingEdge(dut.rx_clk)

    dut._log.info("Reset is done")

    sizes = [2,20,59,60,61,1514,2000]
    expected = []

    for i in sizes:
        payload = bytes(random.getrandbits(8) for k in range (i))
        expected.append(payload)
        await gmii_source.send(GmiiFrame.from_payload(payload,min_len=0))

    dut._log.info("Sent Different sizes of Frames to DUT")


    for i in range(len(sizes)):
        rx = await axis_sink.recv()
        assert bytes(rx.tdata)==expected[i], f"frame{i} : PAYLOAD MISMATCH"
        assert rx.tuser==0, f"frame{i}: CRC ERROR"
        dut._log.info("size %d ok (%d bytes out", sizes[i],len(expected[i]))
