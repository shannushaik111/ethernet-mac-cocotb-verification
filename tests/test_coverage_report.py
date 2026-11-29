import cocotb
from eth_coverage import coverage_db

@cocotb.test()
async def test_coverage_report(dut):
    coverage_db.report_coverage(dut._log.info, bins=True)
    assert coverage_db["eth"].cover_percentage == 100, "Coverage not 100%"
