# Bug report: a 1-byte TX packet is merged with the next packet

**Module:** Ethernet MAC transmitter (AXI-Stream in → GMII out)
**Affects:** `axis_gmii_tx.v` in [verilog-ethernet](https://github.com/alexforencich/verilog-ethernet)
and its successor `taxi_axis_gmii_tx.sv` in [taxi](https://github.com/fpganinja/taxi)
(tested at commit `cc70b27`, 2026-08-28)
**Status:** root-caused and fixed in taxi; all of taxi's own tests pass with the fix.
Submitted upstream as [fpganinja/taxi PR #51](https://github.com/fpganinja/taxi/pull/51)
(branch [`fix-tx-1byte-merge`](https://github.com/shannushaik111/taxi/tree/fix-tx-1byte-merge)).

---

## 1. Summary

When the transmitter receives an AXI-Stream packet that is **exactly 1 byte long**, it does
not end the Ethernet frame after that byte. It keeps reading, and the **next packet's bytes
are sent inside the same frame**. Two packets go out as one frame.

| Sent into the MAC (AXI-Stream) | Expected on the wire (GMII) | Actual on the wire |
|---|---|---|
| packet A = `00` (1 byte) | frame 1: `00` + padding | **one frame:** `00 00 01` + padding |
| packet B = `00 01` (2 bytes) | frame 2: `00 01` + padding | *(packet B is inside frame 1)* |

Packets of 2 bytes or more are not affected.

---

## 2. How it was found (verilog-ethernet)

1. My cocotb testbench for verilog-ethernet's `eth_mac_1g` has a frame-size test
   (`tests/test_tx_sizes.py`) that sends payloads of many sizes, including runt sizes below
   the 60-byte minimum.
2. With a 1-byte payload in the list, the test failed with `frame0 : PAYLOAD MISMATCH`.
3. I narrowed it down by changing the size list:
   - `[1, 2, 3]` → **fails**
   - `[2, 3, 43]` → **passes**

   So the trigger is a 1-byte packet.
4. The log showed the first frame contained the 1-byte payload **plus** the next packet's bytes.

verilog-ethernet is deprecated (no longer maintained), so I checked whether its successor,
**taxi**, has the same problem.

---

## 3. Reproducing it in taxi

taxi already has its own cocotb testbench for the transmitter. Its size list starts at
**4 bytes**, so 1–3 byte packets were never tested:

```python
# src/eth/tb/taxi_axis_gmii_tx/test_taxi_axis_gmii_tx.py
def size_list():
    return list(range(4, 128)) + [512, 1514] + [60]*10
```

Changing **one number** (4 → 1) is enough to reproduce the bug with the author's own test.

### Steps to reproduce

**Requirements:** Linux or WSL, Python 3.12, **Verilator ≥ 5.036**, cocotb 2.x.

```bash
# 1. get taxi
git clone https://github.com/fpganinja/taxi.git
cd taxi/src/eth/tb/taxi_axis_gmii_tx

# 2. Python environment (cocotb 2.x)
python3 -m venv ~/taxi-venv
source ~/taxi-venv/bin/activate
pip install "cocotb>=2.0" cocotbext-axi cocotbext-eth cocotb-test pytest

# 3. check the unmodified tests pass first (expect 16/16 PASS)
make

# 4. include 1-byte packets: in test_taxi_axis_gmii_tx.py, change size_list() to
#        return list(range(1, 128)) + [512, 1514] + [60]*10

# 5. run the size test
make COCOTB_TEST_FILTER=run_test
```

### Result

All 4 variants of `run_test` fail (GMII and MII mode, with and without clock-enable gaps),
at the payload check:

```
File "test_taxi_axis_gmii_tx.py", line 169, in run_test
    assert rx_frame.get_payload() == test_data.ljust(60, b'\x00')
AssertionError: assert bytearray(b'\x00\x00\x01\x00...') == bytearray(b'\x00\x00\x00\x00...')
```

Reading the log:

```
TX frame: AxiStreamFrame(tdata=bytearray(b'\x00'), ...)        ← packet A, 1 byte
TX frame: AxiStreamFrame(tdata=bytearray(b'\x00\x01'), ...)    ← packet B, 2 bytes
RX frame: GmiiFrame(data=bytearray(b'UUUUUU\xd5\x00\x00\x01\x00\x00...'), ...)
                                    └preamble┘SFD└A ┘└ B  ┘└padding
```

With `range(2, 128)` all tests pass, which confirms the trigger is exactly a 1-byte packet.

---

## 4. Root cause

The transmitter is a state machine:

```
IDLE → PREAMBLE → PAYLOAD → LAST → PAD → FCS → IFG → IDLE
```

It works **one byte ahead**: while it sends one byte on GMII, it takes the next byte from
AXI-Stream and checks that byte's `tlast` to know when the packet ends.

The **first** payload byte is taken at the end of the preamble, in `STATE_PREAMBLE`. That
branch takes the byte but **never checks its `tlast`**. It always moves to `STATE_PAYLOAD`
and stays ready (`tready = 1`) for another byte:

```systemverilog
end else if (pre_cnt_reg == 0) begin
    // end of preamble; start payload
    if (s_axis_tx_tready_reg) begin
        s_axis_tx_tready_next = 1'b1;     // stay ready for the next byte
        s_tdata_next = s_axis_tx.tdata;   // store the first byte
    end
    gmii_txd_next = ETH_SFD;
    start_packet_int_next = 1'b1;
    state_next = STATE_PAYLOAD;           // always go to PAYLOAD - tlast never checked
end
```

`tlast` is only checked in `STATE_PAYLOAD`, on the **next** byte taken. For a packet of 2+
bytes that is fine: the next byte belongs to the same packet. For a **1-byte packet**, the
next byte already belongs to the **next packet**:

| Clock | State | Byte taken from AXI-Stream | Byte sent on GMII |
|---|---|---|---|
| 8 | PREAMBLE (last clock) | `A0` (packet A, `tlast = 1`), **not checked** | SFD |
| 9 | PAYLOAD | `B0` (packet B, `tlast = 0`), **wrong packet** | `A0` |
| 10 | PAYLOAD | `B1` (packet B, `tlast = 1`) → go to LAST | `B0` |
| 11 | LAST | — | `B1` |

Packet A's `tlast` was only visible on clock 8, where nothing checks it. So packet B is
pulled into packet A's frame.

The same structure exists in verilog-ethernet's `axis_gmii_tx.v` (`STATE_PREAMBLE`,
`frame_ptr_reg == 6` / `== 7`).

---

## 5. Fix

Two small changes in `src/eth/rtl/taxi_axis_gmii_tx.sv`.

**Change 1 – end of `STATE_PREAMBLE`:** if the first byte was also the last byte, stop
accepting input and go to `STATE_LAST` instead of `STATE_PAYLOAD`.

```diff
                 end else if (pre_cnt_reg == 0) begin
                     // end of preamble; start payload
+                    state_next = STATE_PAYLOAD;
                     if (s_axis_tx_tready_reg) begin
                         s_axis_tx_tready_next = 1'b1;
                         s_tdata_next = s_axis_tx.tdata;
                     end
+                    if (!frame_next) begin
+                        // first byte was also the last byte: single-byte frame
+                        s_axis_tx_tready_next = 1'b0;
+                        state_next = STATE_LAST;
+                    end
                     gmii_txd_next = ETH_SFD;
                     start_packet_int_next = 1'b1;
-                    state_next = STATE_PAYLOAD;
                 end else begin
```

`frame_next` is an existing signal. It is set to `!tlast` on **every** AXI-Stream handshake,
outside the clock-enable / MII hold logic, so it correctly tells "the first byte was the
last byte" in all modes.

**Change 2 – `STATE_LAST`:** generate the start-of-packet pulse (used for the PTP
timestamp). It normally comes from `STATE_PAYLOAD`, which a 1-byte packet now skips.

```diff
                 stat_tx_byte_next = 1'b1;

+                start_packet_next = start_packet_int_reg;
+                start_packet_int_next = 1'b0;
+
                 if (PADDING_EN && frame_min_count_reg != 0) begin
```

For packets of 2+ bytes, `start_packet_int_reg` is already 0 when they reach `STATE_LAST`,
so this change has no effect on them.

### Why a simpler fix was not enough

My first attempt checked `s_axis_tx.tlast` only when `s_axis_tx_tready_reg` was 1 at the
end of the preamble. The full test run showed two problems:

- **MII and clock-enable modes still merged.** In those modes the first byte's handshake
  happens one clock earlier, during a hold cycle, so `tready` is already 0 at the end of
  the preamble and the check never ran. Using `frame_next` fixes this.
- **The PTP timestamp test failed** (672 ns error), because skipping `STATE_PAYLOAD` also
  skipped the start-of-packet pulse. Change 2 fixes this.

---

## 6. Verification

All runs use taxi's own testbench (`run_test`, `run_test_underrun`, `run_test_error`,
`run_test_oversize`), each in 4 modes: GMII/MII × clock-enable on/toggling.

| `size_list()` | RTL | Result |
|---|---|---|
| `range(4, 128)` (original) | original | 16/16 PASS |
| `range(1, 128)` | original | **12/16 – all 4 `run_test` FAIL** (merge) |
| `range(2, 128)` | original | 16/16 PASS (trigger is exactly 1 byte) |
| `range(1, 128)` | **fixed** | **16/16 PASS** |
| `[1, 1] + range(1, 128) + ... + [1]` | **fixed** | **all 4 `run_test` PASS** (back-to-back 1-byte packets, and a lone 1-byte packet at the end) |

`run_test` checks every frame's payload, FCS, error flag and PTP timestamp, plus the packet
and byte counters, so the fix is checked beyond the payload alone.

Sanity check on the simulation time of `run_test` (GMII mode):

| `size_list()` | Sim time |
|---|---|
| `range(2, 128)` | 126,192 ns |
| `range(1, 128)`, fixed | 126,864 ns |

The difference, 672 ns, is exactly one minimum frame plus the inter-frame gap
(8 preamble/SFD + 60 payload + 4 FCS + 12 IFG = 84 clocks × 8 ns). So the 1-byte packet
now goes out as its own frame.

---

## 7. Open points

- **`tuser` on a 1-byte packet.** The fix does not set the frame error flag from
  `tuser[0]` for a 1-byte packet, so a 1-byte packet marked bad may not raise `gmii_tx_er`.
  Not tested yet.
- **Is a 1-byte packet valid input?** A real Ethernet frame is always at least 14 bytes
  (destination MAC, source MAC, EtherType), so the author may consider 1-byte packets
  unsupported. Even so, the current behaviour lets one malformed packet corrupt the
  **next, valid** packet, which seems worth handling or documenting.
