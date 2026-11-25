import cocotb
import random
from cocotb.clock import Clock
from cocotb.triggers import RisingEdge
from cocotbext.axi import AxiStreamBus, AxiStreamSource, AxiStreamFrame
from cocotbext.eth import GmiiSink


@cocotb.test()
async def test_tx_many_frames(dut):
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


    expected = []

    for i in range(21):
        size= random.randint(60,1500)
        payload = bytes(random.getrandbits(8) for k in range (size))
        expected.append(payload)
        await axis_source.send(AxiStreamFrame(payload))

    dut._log.info("Sent 20 frames")


    for i in range(21):
        frame = await gmii_sink.recv()
        assert frame.get_payload()==expected[i], f"frame{i} : PAYLOAD MISMATCH"
        assert frame.check_fcs(), f"frame{i}: CRC ERROR"
        dut._log.info("Frame %d ok (%d bytes", i,len(expected[i]))
