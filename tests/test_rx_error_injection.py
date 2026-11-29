import cocotb
import random
from cocotb.clock import Clock
from cocotb.triggers import RisingEdge
from cocotbext.axi import AxiStreamBus, AxiStreamSink
from cocotbext.eth import GmiiSource, GmiiFrame
from eth_coverage import sample_error

@cocotb.test()
async def test_rx_error_injection(dut):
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



    payload= bytes(random.getrandbits(8) for k in range(64))

    await gmii_source.send(GmiiFrame.from_payload(payload))

    dut._log.info("Sent Good Data to DUT")

    rx = await axis_sink.recv()
    assert bytes(rx.tdata)==payload, "Case 1 : PAYLOAD MISMATCH"
    assert rx.tuser==0, "Case 1 : CRC MISMATCH"
    dut._log.info("Case 1: Good Frame ok")
    sample_error("none")
    dut._log.info("///////////////////////////////////////////////////////////////////////////")

###################CASE:2###############################################
    bad_frame = GmiiFrame.from_payload(payload)
    bad_frame.data[-1] ^= 0xFF
    await gmii_source.send(bad_frame)
    dut._log.info("Sent Bad Data to DUT")
    dut._log.info("Sent frame :%s",bad_frame.data.hex(" "))

    rx = await axis_sink.recv()
    assert bytes(rx.tdata)==payload, "Case 2 : PAYLOAD MISMATCH"
    assert rx.tuser[-1]==1, "Case 2: Bad CRC NOT detected"
    dut._log.info("Case 2: Bad CRC Detected")
    dut._log.info("Rx frame :%s",rx.tdata.hex(" "))
    sample_error("bad_crc")

    dut._log.info("///////////////////////////////////////////////////////////////////////////")

###################CASE:3###############################################

    err_frame = GmiiFrame.from_payload(payload)
    err_frame.error= [0] * len(err_frame)
    err_frame.error[30]=1
    await gmii_source.send(err_frame)
    dut._log.info("Sent frame with rx_er on byte 30")
    dut._log.info("Sent frame :%s",err_frame.data.hex(" "))


    
    rx = await axis_sink.recv()
    assert rx.tuser[-1]==1, "Case 3: rx_er NOT detected"
    assert len(rx.tdata) < len(payload),"Case 3: frame NOT cut short after rx_er"
    dut._log.info("Case 3: rx_er detected, frame cut short (%d bytes)", len(rx.tdata))
    sample_error("rx_er")

###################CASE:4###############################################

    await gmii_source.send(GmiiFrame.from_payload(payload))

    dut._log.info("Sent Good Data to DUT after the 3rd Case or Wrong data")

    rx = await axis_sink.recv()
    assert bytes(rx.tdata)==payload, "Case 4 : PAYLOAD MISMATCH"
    assert rx.tuser==0, "Case 4 : Good frame reported bad after error injection"
    dut._log.info("Case 4: Good Frame ok")
    sample_error("none")
    dut._log.info("///////////////////////////////////////////////////////////////////////////")




