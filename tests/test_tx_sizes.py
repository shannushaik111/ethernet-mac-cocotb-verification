import cocotb
import random
from cocotb.clock import Clock
from cocotb.triggers import RisingEdge
from cocotbext.axi import AxiStreamBus, AxiStreamSource, AxiStreamFrame
from cocotbext.eth import GmiiSink
from eth_coverage import sample_size

@cocotb.test()
async def test_tx_sizes(dut):
    dut._log.info("Hello from my first test")


    cocotb.start_soon(Clock(dut.tx_clk, 8, units="ns").start())

    #for i in range(10):
     #   await RisingEdge(dut.tx_clk)
    #dut._log.info("10 clock cycles done")


    dut.tx_clk_enable.value=1
    dut.tx_mii_select.value=0
    dut.cfg_ifg.value=12
    dut.cfg_tx_enable.value=1
    dut._log.info("settings are done")
    
    axis_source = AxiStreamSource( AxiStreamBus.from_prefix(dut, "tx_axis"), dut.tx_clk, dut.tx_rst )
    gmii_sink = GmiiSink(dut.gmii_txd, dut.gmii_tx_er, dut.gmii_tx_en, dut.tx_clk, dut.tx_rst, dut.tx_clk_enable, dut.tx_mii_select)
    dut._log.info("VIP connected")


    dut.tx_rst.value = 1
    for i in range(5):
        await RisingEdge(dut.tx_clk)

    dut.tx_rst.value = 0
    for i in range(5):
        await RisingEdge(dut.tx_clk)

    dut._log.info("Reset is done")


    sizes = [2,20,59,60,61,1514,2000]
    expected = []

    for i in sizes:
        payload = bytes(random.getrandbits(8) for k in range (i))
        sample_size(i)
        if(i<60):
            exp= payload+bytes(60-i)
        else:
            exp = payload
        expected.append(exp)
        await axis_source.send(AxiStreamFrame(payload))


    dut._log.info("Sent Different sizes of Payload to DUT")


    for i in range(len(sizes)):
        frame = await gmii_sink.recv()
        assert frame.get_payload()==expected[i], f"frame{i} : PAYLOAD MISMATCH"
        assert frame.check_fcs(), f"frame{i}: CRC ERROR"
        dut._log.info("size %d ok (%d bytes out", sizes[i],len(expected[i]))
