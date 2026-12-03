"""Memory models of the simulator: I2C EEPROM 24Cxx and SPI NOR (doc/app/testy.md, 2)."""

import struct
import time

# --- I2C EEPROM -------------------------------------------------------------------


class Sim24Cxx:
    """24Cxx with page wrap, block bits in the device address, write cycle and WP."""

    def __init__(
        self,
        size: int,
        page: int,
        addr_bytes: int,
        block_bits: int,
        base: int = 0x50,
        write_cycle_s: float = 0.002,
        wp_high: bool = False,
    ) -> None:
        self.size = size
        self.page = page
        self.addr_bytes = addr_bytes
        self.block_bits = block_bits
        self.base = base
        self.write_cycle_s = write_cycle_s
        self.wp_high = wp_high
        """WP pin pulled high on the target board (write protected unless forced low)."""
        self.data = bytearray(b"\xff" * size)
        self.pointer = 0
        self.busy_until = 0.0
        self.flip_bit_at: int | None = None
        """Fault injection: the read of this address returns one inverted bit."""

    def handles(self, address: int) -> bool:
        return self.base <= address < self.base + (1 << self.block_bits)

    def busy(self) -> bool:
        return time.monotonic() < self.busy_until

    def _full(self, address: int, word: int) -> int:
        block = address - self.base
        return ((block << (8 * self.addr_bytes)) | word) % self.size

    def write(self, address: int, data: bytes, wp_forced_low: bool) -> bool:
        """Returns False (NACK) while the internal write cycle runs."""
        if self.busy():
            return False
        if len(data) < self.addr_bytes:
            return True
        word = int.from_bytes(data[: self.addr_bytes], "big")
        full = self._full(address, word)
        payload = data[self.addr_bytes :]
        if not payload:
            self.pointer = full
            return True
        protected = self.wp_high and not wp_forced_low
        page_start = full - full % self.page
        for i, value in enumerate(payload):
            if not protected:
                self.data[page_start + (full - page_start + i) % self.page] = value
        self.pointer = page_start + (full - page_start + len(payload)) % self.page
        self.busy_until = time.monotonic() + self.write_cycle_s
        return True

    def read(self, length: int) -> bytes:
        out = bytearray()
        for _ in range(length):
            value = self.data[self.pointer]
            if self.flip_bit_at == self.pointer:
                value ^= 0x01
            out.append(value)
            self.pointer = (self.pointer + 1) % self.size
        return bytes(out)


# --- SPI NOR ----------------------------------------------------------------------


def build_sfdp(size_bytes: int, erase_types: list[tuple[int, int]], addr4: bool = False) -> bytes:
    """Minimal JESD216 SFDP: header, one parameter header, 9-DWORD basic table."""
    bfpt_offset = 0x30
    header = b"SFDP" + bytes([6, 1, 0, 0xFF])
    param = bytes([0x00, 6, 1, 9]) + bfpt_offset.to_bytes(3, "little") + b"\xff"
    erase_4k = next((op for size, op in erase_types if size == 4096), 0xFF)
    dw1 = 0x01 | (erase_4k << 8) | ((1 if addr4 else 0) << 17)
    bits = size_bytes * 8
    dw2 = (bits - 1) if bits <= 1 << 31 else (0x80000000 | (bits.bit_length() - 1))
    types = [*erase_types, (0, 0), (0, 0), (0, 0), (0, 0)][:4]
    fields = [(size.bit_length() - 1 if size else 0) | (op << 8) for size, op in types]
    dw8 = fields[0] | (fields[1] << 16)
    dw9 = fields[2] | (fields[3] << 16)
    bfpt = struct.pack("<9I", dw1, dw2, 0, 0, 0, 0, 0, dw8, dw9)
    body = header + param
    return body + b"\xff" * (bfpt_offset - len(body)) + bfpt


class SimSpiNor:
    """SPI NOR flash: JEDEC ID, SFDP, WIP, write enable, BP protection, 1->0 programming."""

    PAGE = 256

    def __init__(
        self,
        jedec: bytes = b"\xef\x40\x14",
        size: int = 1 << 20,
        sfdp: bool = True,
        protected: bool = False,
        busy_s: float = 0.0005,
    ) -> None:
        self.jedec = jedec
        self.size = size
        self.data = bytearray(b"\xff" * size)
        self.sfdp = (
            build_sfdp(size, [(4096, 0x20), (65536, 0xD8)], addr4=size > 1 << 24) if sfdp else b""
        )
        self.status = 0x1C if protected else 0x00  # BP2..BP0
        self.wel = False
        self.addr4 = False
        self.busy_until = 0.0
        self.busy_s = busy_s

    def busy(self) -> bool:
        return time.monotonic() < self.busy_until

    def _start_busy(self, factor: float) -> None:
        self.busy_until = time.monotonic() + self.busy_s * factor
        self.wel = False

    def _address(self, frame: bytes, four: bool) -> tuple[int, bytes]:
        n = 4 if four else 3
        return int.from_bytes(frame[1 : 1 + n], "big") % self.size, frame[1 + n :]

    def exchange(self, out: bytes, read_length: int) -> bytes:
        if not out:
            return b"\xff" * read_length
        command = out[0]
        if self.busy() and command not in (0x05, 0x9F):
            return b"\xff" * read_length
        protected = bool(self.status & 0x1C)
        if command == 0x9F:
            return (self.jedec + b"\xff" * read_length)[:read_length]
        if command == 0x5A:
            address = int.from_bytes(out[1:4], "big")
            chunk = self.sfdp[address : address + read_length]
            return (chunk + b"\xff" * read_length)[:read_length]
        if command == 0x05:
            status = self.status | (0x01 if self.busy() else 0) | (0x02 if self.wel else 0)
            return bytes([status]) * read_length
        if command == 0x06:
            self.wel = True
        elif command == 0x04:
            self.wel = False
        elif command == 0x01 and self.wel and len(out) > 1:
            self.status = out[1] & 0x1C
            self._start_busy(1)
        elif command == 0xB7:
            self.addr4 = True
        elif command == 0xE9:
            self.addr4 = False
        elif command in (0x03, 0x13, 0x0B):
            address, _ = self._address(out, command == 0x13 or self.addr4)
            data = bytes(self.data[(address + i) % self.size] for i in range(read_length))
            return data
        elif command in (0x02, 0x12) and self.wel and not protected:
            address, payload = self._address(out, command == 0x12 or self.addr4)
            page_start = address - address % self.PAGE
            for i, value in enumerate(payload):
                index = page_start + (address - page_start + i) % self.PAGE
                self.data[index] &= value
            self._start_busy(1)
        elif command in (0x20, 0x21, 0xD8, 0xDC) and self.wel and not protected:
            address, _ = self._address(out, command in (0x21, 0xDC) or self.addr4)
            block = 4096 if command in (0x20, 0x21) else 65536
            start = address - address % block
            self.data[start : start + block] = b"\xff" * block
            self._start_busy(10)
        elif command in (0xC7, 0x60) and self.wel and not protected:
            self.data[:] = b"\xff" * self.size
            self._start_busy(50)
        return b"\xff" * read_length


class SimIce40:
    """iCE40 in SPI slave configuration (Lattice FPGA-TN-02001): SS_B low at the rising
    edge of CRESET_B selects slave mode; the bitstream starts with the synchronisation
    word 0x7EAA997E; CDONE rises when at least 49 clocks follow the bitstream."""

    SYNC = b"\x7e\xaa\x99\x7e"
    MIN_DUMMY = 7
    """Bytes (56 clocks) after the bitstream in the frame that ends the load."""

    def __init__(self) -> None:
        self.mode = "reset"
        self.received = bytearray()
        self.cdone = False
        self.loaded = b""

    def creset(self, low: bool, ss_low: bool) -> None:
        if low:
            self.mode = "reset"
            self.cdone = False
            self.received.clear()
        elif self.mode == "reset":
            self.mode = "slave" if ss_low else "master"

    def frame(self, out: bytes, stop: bool) -> None:
        if self.mode != "slave" or self.cdone:
            return
        self.received += out
        if not stop:
            return
        data = bytes(self.received)
        start = data.find(self.SYNC)
        body = data.rstrip(b"\x00")
        dummy = len(data) - len(body)
        if start >= 0 and dummy >= self.MIN_DUMMY:
            self.cdone = True
            self.loaded = body[start:]
