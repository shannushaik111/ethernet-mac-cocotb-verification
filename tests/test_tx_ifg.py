import cocotb
import random
from cocotb.clock import Clock
from cocotb.triggers import RisingEdge
from cocotbext.axi import AxiStreamBus, AxiStreamSource, AxiStreamFrame
from cocotbext.eth import GmiiSink
from eth_coverage import sample_ifg


@cocotb.test()
async def test_tx_ifg(dut):
    dut._log.info("Hello from my first test")


    cocotb.start_soon(Clock(dut.tx_clk, 8, units="ns").start())

    #for i in range(10):
     #   await RisingEdge(dut.tx_clk)
    #dut._log.info("10 clock cycles done")

    for ifg in [12,20]:
        dut.tx_clk_enable.value=1
        dut.tx_mii_select.value=0
        dut.cfg_ifg.value=ifg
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
        frames    = []

        for i in range(4):
            size= random.randint(60,1500)
            payload = bytes(random.getrandbits(8) for k in range (size))
            expected.append(payload)
            await axis_source.send(AxiStreamFrame(payload))

        dut._log.info("Sent 4 back to back frames")


        for i in range(4):
            frame = await gmii_sink.recv()
            assert frame.get_payload()==expected[i], f"frame{i} : PAYLOAD MISMATCH"
            assert frame.check_fcs(), f"frame{i}: CRC ERROR"
            frames.append(frame)
            
        for i in range(3):
            gap_ps = frames[i+1].sim_time_start - frames[i].sim_time_end
            gap_clk = gap_ps // 8000
            dut._log.info("Frame %d Gap time %d ", i+1,gap_clk)
            assert gap_clk==ifg, f"frame {i+1}: expected 12 clocks, got {gap_clk}"

        sample_ifg(ifg)

