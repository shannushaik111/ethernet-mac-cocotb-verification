# Ethernet 1G MAC Verification with cocotb

Python/cocotb verification environment for an open-source Gigabit Ethernet MAC
([`eth_mac_1g`](https://github.com/alexforencich/verilog-ethernet) from verilog-ethernet).
The testbench drives and checks both directions of the MAC (TX and RX) using
open-source verification IP, with scoreboarding, error injection, functional
coverage, and a seed-based Python regression runner.

**Result:** 10/10 tests passing, 100% functional coverage, and one DUT bug found
(see [Bugs found](#bugs-found)).

---

## DUT

`eth_mac_1g` is a 1 Gbps Ethernet MAC with:

| Side | Interface | Direction |
|------|-----------|-----------|
| User side | AXI-Stream (`tx_axis_*`, `rx_axis_*`) | Payload in / payload out |
| Line side | GMII, 8 bits @ 125 MHz (`gmii_tx*`, `gmii_rx*`) | Full Ethernet frame to/from the PHY |

- **TX:** takes a payload on AXI-Stream, adds preamble + SFD, pads to 60 bytes,
  appends the CRC-32 (FCS), inserts the inter-frame gap, and sends it on GMII.
- **RX:** takes a frame from GMII, strips preamble/SFD/FCS, checks the CRC, and
  reports good/bad on `rx_axis_tuser` (on the last byte).

---

## Testbench architecture

The testbench surrounds the MAC on both sides: on the GMII side it plays the
**PHY**, and on the AXI-Stream side it plays the **rest of the chip**.

```
TX:  AxiStreamFrame → axis_source → tx_axis_* → [ MAC ] → gmii_tx*  → gmii_sink → GmiiFrame
RX:  GmiiFrame      → gmii_source → gmii_rx*  → [ MAC ] → rx_axis_* → axis_sink → AxiStreamFrame
```

### Verification IP (driver / monitor)

| Component     | Direction | Pins        | UVM equivalent |
|---------------|-----------|-------------|----------------|
| `axis_source` | TB → DUT  | `tx_axis_*` | Driver         |
| `gmii_sink`   | DUT → TB  | `gmii_tx*`  | Monitor        |
| `gmii_source` | TB → DUT  | `gmii_rx*`  | Driver         |
| `axis_sink`   | DUT → TB  | `rx_axis_*` | Monitor        |

VIP: [`cocotbext-axi`](https://github.com/alexforencich/cocotbext-axi) and
[`cocotbext-eth`](https://github.com/alexforencich/cocotbext-eth).

### Frame objects (sequence items)

| Object           | Holds                                    | Used with                   |
|------------------|------------------------------------------|-----------------------------|
| `AxiStreamFrame` | Payload only + `tuser`                   | `axis_source` / `axis_sink` |
| `GmiiFrame`      | Preamble + SFD + payload + CRC + `error` | `gmii_source` / `gmii_sink` |

### Checking

|            | TX tests (output = GMII)          | RX tests (output = AXI-Stream)  |
|------------|-----------------------------------|---------------------------------|
| Payload    | `frame.get_payload() == expected` | `bytes(rx.tdata) == expected`   |
| CRC        | `frame.check_fcs()`               | `rx.tuser == 0` (DUT checks it) |
| Error flag | `frame.error` (`gmii_tx_er`)      | `rx.tuser[-1]` (1 = bad frame)  |

**CRC reference model:** the DUT computes CRC-32 in hardware (LFSR, one byte per
clock); the testbench checks it against an independent software model
(`zlib.crc32`), so a CRC bug in the DUT can't be hidden by shared code.

### Error signals

| Signal          | Driven by | Meaning                                  |
|-----------------|-----------|------------------------------------------|
| `tx_axis_tuser` | TB        | Upstream says "this frame is bad"        |
| `gmii_tx_er`    | DUT       | MAC tells the PHY "this frame is bad"    |
| `gmii_rx_er`    | TB (PHY)  | PHY says "this byte is damaged"          |
| `rx_axis_tuser` | DUT       | MAC reports a bad frame (CRC or `rx_er`) |

---

## Tests

| Test | What it checks |
|------|----------------|
| `test_tx_basic` | One frame through TX: payload, CRC, preamble/SFD, no `tx_er` |
| `test_rx_basic` | One frame through RX: payload, good-CRC verdict |
| `test_tx_scoreboard` | 20 random-size (60–1500), random-data frames through TX, scoreboard check |
| `test_rx_scoreboard` | Same, through RX |
| `test_tx_sizes` | Runt (2, 20, 59), min (60), 61, max (1514), oversize (2000); TX pads short payloads to 60 |
| `test_rx_sizes` | Same sizes through RX (no padding on RX) |
| `test_rx_error_injection` | Good frame; corrupted FCS → `tuser=1`; `rx_er` mid-frame → frame cut short + `tuser=1`; recovery with a good frame |
| `test_tx_error_injection` | `tuser=1` on input → MAC raises `gmii_tx_er`; recovery with a good frame |
| `test_tx_ifg` | 4 back-to-back frames: gap between frames equals `cfg_ifg` (checked for 12 and 20), no merge or drop |
| `test_coverage_report` | Prints the coverage report and fails if coverage < 100% |

### Observed DUT behaviour (characterised, not bugs)

- **RX does not filter runt or oversize frames.** It passes them through and only
  checks the CRC.
- **TX does not enforce a maximum size.** A 2000-byte payload is sent as one frame.
- **`rx_er` mid-frame:** the MAC ends the output frame at the flagged byte
  (e.g. `rx_er` on frame byte 30 → 23 payload bytes out) and sets `tuser=1`.
- **`tuser=1` on TX:** the payload and FCS are sent unchanged, and `gmii_tx_er` is
  raised on the last 4 bytes (the FCS).

---

## Functional coverage

Built with [`cocotb-coverage`](https://github.com/mciepluc/cocotb-coverage)
(`tests/eth_coverage.py`). The tests sample the coverpoints, and
`test_coverage_report` runs last and asserts 100%.

| Coverpoint  | Bins |
|-------------|------|
| `eth.size`  | Runt (<60), Min (60), Normal (61–1513), Max (1514), Oversize (>1514) |
| `eth.error` | none, bad_crc, rx_er, tx_er |
| `eth.ifg`   | 12, 20 |

**Coverage: 11/11 bins hit (100%).**

---

## Regression and triage

`tests/run_regression.py` runs the full suite several times, each with a new
random seed:

1. Runs `make RANDOM_SEED=<seed>` and saves the output to `run_<seed>.log`
2. Parses cocotb's JUnit `results.xml` for pass/fail per test
3. On failure, prints the failing test, the assertion message from the log, and
   a one-line repro command
4. Prints a final summary of clean runs and failing seeds

Example output (the 1-byte bug deliberately reintroduced in `test_tx_sizes`):

```
Run 1  seed 48864 Pass 9 Fail 1
Failed test_tx_sizes.test_tx_sizes
 Reason for Failure    AssertionError: frame0 : PAYLOAD MISMATCH
     repro:  make RANDOM_SEED=48864
```

All tests share one seed per run (cocotb 1.9), so the exact repro is the full
run with the same `RANDOM_SEED`.

---

## Bugs found

### TX: a 1-byte packet is merged with the next packet

**Full write-up (repro steps, root cause, fix, verification):
[`docs/bug_tx_1byte_merge.md`](docs/bug_tx_1byte_merge.md)**

- **Symptom:** when the transmitter receives a 1-byte AXI-Stream packet, it does not end
  the frame after that byte. The next packet's bytes are sent in the same frame, so two
  packets go out as one.
- **Found by:** `test_tx_sizes` in this project (payload mismatch on the first frame).
  Isolated with sizes `[1, 2, 3]` (fails) vs `[2, 3, 43]` (passes).
- **Also present in the successor library:** verilog-ethernet is deprecated, so I
  checked its successor, [taxi](https://github.com/fpganinja/taxi). Its own testbench
  only tests sizes from 4 bytes up. Changing it to start at 1 byte reproduces the
  same merge in all 4 modes (GMII/MII, with and without clock-enable gaps).
- **Root cause:** the first payload byte is taken at the end of the preamble, but its
  `tlast` is never checked there. The FSM always moves to the payload state and takes
  another byte, which, for a 1-byte packet, belongs to the next packet.
- **Fix (taxi):** at the end of the preamble, if the first byte was also the last, go
  straight to the last-byte state; plus generate the PTP start-of-packet pulse there.
  With the fix, taxi's own testbench passes **16/16** with 1-byte packets included, in
  all modes. Submitted upstream as
  [fpganinja/taxi PR #51](https://github.com/fpganinja/taxi/pull/51).
- **In this repo:** the sizes test uses 2 bytes as the smallest runt, so the
  verilog-ethernet regression stays green (verilog-ethernet itself is no longer
  maintained).

---

## Repository layout

```
.
├── rtl_src/                 # verilog-ethernet (git submodule) – DUT source
├── tests/
│   ├── Makefile             # cocotb + Icarus; MODULE lists all tests
│   ├── test_*.py            # tests (see table above)
│   ├── eth_coverage.py      # coverpoints
│   └── run_regression.py    # seed-based regression + triage
└── docs/
    ├── known_issues.md
    └── bug_tx_1byte_merge.md   # full bug write-up: repro, root cause, fix
```

---

## How to run

**Requirements:** Linux or WSL, Python 3.12, Icarus Verilog 12.

```bash
# clone with the RTL submodule
git clone --recursive https://github.com/shannushaik111/ethernet-mac-cocotb-verification.git
cd ethernet-mac-cocotb-verification

# simulator
sudo apt install iverilog

# Python environment
python3 -m venv ~/eth-venv
source ~/eth-venv/bin/activate
pip install cocotb==1.9.2 cocotbext-axi cocotbext-eth cocotb-coverage

# run all tests once
cd tests
make

# run one test
make MODULE=test_tx_ifg

# reproduce a specific run
make RANDOM_SEED=12345

# multi-seed regression with triage
python run_regression.py
```

---

## Tools

cocotb 1.9.2 · Icarus Verilog 12 · Python 3.12 · cocotbext-axi · cocotbext-eth ·
cocotb-coverage
