#from eth_coverage import sample_size
from cocotb_coverage.coverage import CoverPoint, coverage_db



def size_bin(size):
    if size < 60:
        return "Runt"
    elif size==60:
        return "Min"
    elif size > 60 and size < 1514:
        return "Normal"
    elif size==1514:
        return "Max"
    elif size > 1514:
        return "Oversize"


@CoverPoint("eth.size",
            xf=size_bin,
            bins=["Runt", "Min", "Normal", "Max", "Oversize"])
def sample_size(size):
    pass

@CoverPoint("eth.error",
            bins=["none", "bad_crc", "rx_er", "tx_er"])
def sample_error(err):
    pass

@CoverPoint("eth.ifg",
            bins=[12, 20])
def sample_ifg(ifg):
    pass
