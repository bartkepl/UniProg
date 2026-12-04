"""Memory models of the simulator: I2C EEPROM 24Cxx and SPI NOR (doc/app/testy.md, 2)."""

import struct
import time
from collections.abc import Generator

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


class SimStm32Boot:
    """STM32 on the UART lines (AN3155): the system bootloader starts when reset ends with
    BOOT0 (AUX) high; otherwise the application runs and ignores the UART. Flash keeps
    AND semantics (writes need an erase), ``flash_size_reg`` holds the size in KiB."""

    def __init__(
        self,
        pid: int = 0x435,
        flash_kib: int = 256,
        flash_size_reg: int = 0x1FFF75E0,
        boot: bool = True,
    ) -> None:
        from uniprog.hw.uart import LineFormat

        self.line = LineFormat("E", 1)
        self.pid = pid
        self.flash_base = 0x08000000
        self.flash = bytearray(b"\xff" * (flash_kib * 1024))
        self.info = {flash_size_reg: flash_kib.to_bytes(2, "little")}
        self.mode = "bootloader" if boot else "app"
        """"bootloader", "app" or "reset"; ``boot=True`` stands for a BOOT0 jumper."""
        self.boot0_jumper = boot
        self.started_at: int | None = None
        """Address of the last GO."""
        self.resets = 0
        self._aux: bool | None = None
        self._buffer = bytearray()
        self._session = self._run()
        next(self._session)

    # --- pins ---------------------------------------------------------------------

    def pins(self, reset: bool, aux: bool | None) -> None:
        if reset:
            if self.mode != "reset":
                self.resets += 1
            self.mode = "reset"
        elif self.mode == "reset":
            boot0 = aux if aux is not None else self.boot0_jumper
            self.mode = "bootloader" if boot0 else "app"
            self._restart()
        self._aux = aux

    def _restart(self) -> None:
        self._buffer.clear()
        self._session = self._run()
        next(self._session)

    # --- UART ------------------------------------------------------------------------

    def receive(self, data: bytes) -> bytes:
        if self.mode != "bootloader":
            return b""
        out = bytearray()
        for byte in data:
            reply = self._session.send(byte)
            if reply:
                out += reply
        return bytes(out)

    def _memory(self, address: int, size: int) -> bytes | None:
        offset = address - self.flash_base
        if offset >= 0 and offset + size <= len(self.flash):
            return bytes(self.flash[offset : offset + size])
        for base, value in self.info.items():
            if base <= address and address + size <= base + len(value):
                return value[address - base : address - base + size]
        return None

    def _run(self) -> Generator[bytes, int]:
        """Byte-driven protocol: each ``send`` gets one byte and returns the answer."""
        ack, nack = bytes([0x79]), bytes([0x1F])
        reply: bytes = b""

        def take(n: int) -> Generator[bytes, int, bytes]:
            nonlocal reply
            data = bytearray()
            while len(data) < n:
                data.append((yield reply))
                reply = b""
            return bytes(data)

        while (yield from take(1)) != b"\x7f":
            pass
        reply = ack
        while True:
            code, check = yield from take(2)
            if code ^ check != 0xFF:
                reply = nack
                continue
            if code == 0x00:
                cmds = bytes([0x00, 0x01, 0x02, 0x11, 0x21, 0x31, 0x44, 0x63, 0x73, 0x82, 0x92])
                reply = ack + bytes([len(cmds)]) + bytes([0x31]) + cmds + ack
            elif code == 0x02:
                reply = ack + bytes([1]) + self.pid.to_bytes(2, "big") + ack
            elif code in (0x11, 0x21, 0x31):
                reply = ack
                raw = yield from take(5)
                xor = raw[0] ^ raw[1] ^ raw[2] ^ raw[3]
                address = int.from_bytes(raw[:4], "big")
                if xor != raw[4]:
                    reply = nack
                    continue
                if code == 0x21:
                    self.started_at = address
                    reply = ack
                    self.mode = "app"
                    while True:  # the answer to GO still goes out
                        yield from take(1)
                if code == 0x11:
                    reply = ack
                    n, n_check = yield from take(2)
                    data = self._memory(address, n + 1)
                    reply = ack + data if n ^ n_check == 0xFF and data is not None else nack
                    continue
                reply = ack
                (n,) = yield from take(1)
                body = yield from take(n + 2)
                block, xor = body[:-1], body[-1]
                frame_xor = n
                for b in block:
                    frame_xor ^= b
                offset = address - self.flash_base
                if frame_xor != xor or offset < 0 or offset + len(block) > len(self.flash):
                    reply = nack
                    continue
                for i, b in enumerate(block):
                    self.flash[offset + i] &= b
                reply = ack
            elif code == 0x44:
                reply = ack
                head = yield from take(2)
                if head == b"\xff\xff":
                    yield from take(1)
                    self.flash[:] = b"\xff" * len(self.flash)
                    reply = ack
                else:
                    count = int.from_bytes(head, "big") + 1
                    yield from take(2 * count + 1)
                    reply = ack
            else:
                reply = nack


class SimEspRom:
    """ESP chip on the UART lines: GPIO0 (AUX) low at the end of reset starts the ROM
    download mode, which answers every SLIP frame (0xC0 ... 0xC0) with a response frame;
    otherwise the application runs and prints its banner after reset."""

    SYNC_REPLY = b"\xc0\x01\x08\x04\x00\x07\x07\x12\x20\x00\x00\x00\x00\xc0"
    BANNER = b"app: hello\r\n"

    def __init__(self) -> None:
        from uniprog.hw.uart import LineFormat

        self.line = LineFormat()
        self.mode = "app"
        self.resets = 0
        self.boot_modes: list[str] = []
        self._frame = bytearray()
        self._pending = b""

    def pins(self, reset: bool, aux: bool | None) -> None:
        if reset:
            if self.mode != "reset":
                self.resets += 1
            self.mode = "reset"
        elif self.mode == "reset":
            self.mode = "download" if aux is False else "app"
            self.boot_modes.append(self.mode)
            self._frame.clear()
            self._pending = self.BANNER if self.mode == "app" else b""

    def receive(self, data: bytes) -> bytes:
        out, self._pending = self._pending, b""
        if self.mode != "download":
            return out
        for byte in data:
            if byte == 0xC0 and self._frame:
                self._frame.clear()
                out += self.SYNC_REPLY
            elif byte == 0xC0 or self._frame:
                self._frame.append(byte)
        return out


class SimUpdi:
    """AVR with UPDI (tinyAVR 0/1/2, megaAVR 0) on the one-wire link: every byte comes
    back as an echo (TXD through a resistor, RXD on the pin), answers follow the echo.
    Keys, the reset request, NVM controller v0 (page buffer, ERWP) and the lock bits."""

    def __init__(
        self,
        signature: int = 0x1E9421,
        flash_kib: int = 16,
        flash_base: int = 0x8000,
        locked: bool = False,
    ) -> None:
        from uniprog.hw.uart import LineFormat

        self.line = LineFormat("E", 2)
        self.signature = signature.to_bytes(3, "big")
        self.flash_base = flash_base
        self.flash = bytearray(b"\xff" * (flash_kib * 1024))
        self.locked = locked
        self.nvmprog = False
        self.enabled = True
        self.erases = 0
        self._keys = 0
        self._buffer: dict[int, int] = {}
        self._ptr = 0
        self._repeat = 0
        self._idle = True
        """Waiting for SYNCH: a 0x00 character here is a BREAK."""
        self._session = self._run()
        next(self._session)

    def pins(self, reset: bool, aux: bool | None) -> None:
        pass

    def receive(self, data: bytes) -> bytes:
        out = bytearray(data)
        for byte in data:
            if byte == 0 and self._idle:
                self.enabled = True  # BREAK while idle: the UPDI is enabled again
                continue
            out += self._session.send(byte)
        return bytes(out)

    # --- memory -------------------------------------------------------------------------

    def _load(self, address: int) -> int:
        offset = address - self.flash_base
        if 0x1100 <= address < 0x1103:
            return self.signature[address - 0x1100]
        if address == 0x1002:
            return 0  # NVMCTRL.STATUS: never busy
        if 0 <= offset < len(self.flash):
            return self.flash[offset] if self.nvmprog and not self.locked else 0
        return 0

    def _store(self, address: int, value: int) -> None:
        offset = address - self.flash_base
        if address == 0x1000 and self.nvmprog:
            if value == 0x04:  # PBC
                self._buffer.clear()
            elif value == 0x03:  # ERWP: erase the touched pages, write the buffer
                for page in {o & ~63 for o in self._buffer}:
                    self.flash[page : page + 64] = b"\xff" * 64
                for o, b in self._buffer.items():
                    self.flash[o] = b
                self._buffer.clear()
        elif 0 <= offset < len(self.flash) and self.nvmprog:
            self._buffer[offset] = value

    def _cs_read(self, address: int) -> int:
        if address == 0x00:
            return 0x30  # UPDI revision 3
        if address == 0x07:
            return self._keys
        if address == 0x0B:
            return (0x08 if self.nvmprog else 0) | (0x01 if self.locked else 0)
        return 0

    def _cs_write(self, address: int, value: int) -> None:
        if address == 0x08 and value == 0x00:  # end of the reset request
            if self._keys & 0x08:
                self.flash[:] = b"\xff" * len(self.flash)
                self.locked = False
                self.erases += 1
            self.nvmprog = bool(self._keys & 0x10) and not self.locked
            self._keys = 0
        elif address == 0x03 and value & 0x04:
            self.enabled = False
            self.nvmprog = False

    def _run(self) -> Generator[bytes, int]:
        reply = b""

        def take(n: int) -> Generator[bytes, int, bytes]:
            nonlocal reply
            data = bytearray()
            while len(data) < n:
                data.append((yield reply))
                reply = b""
            return bytes(data)

        while True:
            self._idle = True
            if (yield from take(1))[0] != 0x55:
                continue
            self._idle = False
            op = (yield from take(1))[0]
            group = op & 0xE0
            if group == 0x80:
                reply = bytes([self._cs_read(op & 0x0F)])
            elif group == 0xC0:
                self._cs_write(op & 0x0F, (yield from take(1))[0])
            elif group == 0x00:
                address = int.from_bytes((yield from take(2)), "little")
                reply = bytes([self._load(address)])
            elif group == 0x40:
                address = int.from_bytes((yield from take(2)), "little")
                reply = b"\x40"
                self._store(address, (yield from take(1))[0])
                reply = b"\x40"
            elif op == 0x69:
                self._ptr = int.from_bytes((yield from take(2)), "little")
                reply = b"\x40"
            elif group == 0xA0:
                self._repeat = (yield from take(1))[0] + 1
            elif op == 0x24:
                count, self._repeat = self._repeat or 1, 0
                reply = bytes(self._load(self._ptr + i) for i in range(count))
                self._ptr += count
            elif op == 0x64:
                count, self._repeat = self._repeat or 1, 0
                for _ in range(count):
                    self._store(self._ptr, (yield from take(1))[0])
                    self._ptr += 1
                    reply = b"\x40"
            elif op == 0xE5:
                reply = b"tinyAVR P:0D:0-3"
            elif op == 0xE0:
                key = (yield from take(8))[::-1]
                if key == b"NVMProg ":
                    self._keys |= 0x10
                elif key == b"NVMErase":
                    self._keys |= 0x08


class SimMsp430Bsl:
    """MSP430 FRAM device with the BSL (SLAU550): two TEST (AUX) rising edges while RST is
    low and TEST high when RST rises start the BSL, otherwise the application runs. FRAM
    from ``fram_base`` to 0xFFFF (byte writable); the password is the vector table.
    ``family`` "fr5" (FR5xx/FR6xx) gives no core response for mass erase and a wrong
    password, "fr2" (FR2xx/FR4xx) answers with messages."""

    VERSION = bytes([0x00, 0x07, 0x34, 0xB2])

    def __init__(self, family: str = "fr5", fram_base: int = 0x4400) -> None:
        from uniprog.hw.uart import LineFormat

        self.line = LineFormat("E", 1)
        self.family = family
        self.fram_base = fram_base
        self.fram = bytearray(b"\xff" * (0x10000 - fram_base))
        self.mode = "app"
        self.unlocked = False
        self.erases = 0
        self.resets = 0
        self.started_at: int | None = None
        self._reset = False
        self._test: bool | None = None
        self._edges = 0
        self._frame = bytearray()

    def pins(self, reset: bool, aux: bool | None) -> None:
        test = bool(aux)
        if reset:
            if not self._reset:
                self.resets += 1
                self._edges = 0
                self.mode = "reset"
            elif test and not self._test:
                self._edges += 1
        elif self._reset:
            self.mode = "bsl" if self._edges >= 2 and test else "app"
            self.unlocked = False
            self._frame.clear()
        self._reset, self._test = reset, test

    def _vectors(self) -> bytes:
        return bytes(self.fram[0xFFE0 - self.fram_base :])

    def _erase(self) -> None:
        self.fram[:] = b"\xff" * len(self.fram)
        self.erases += 1

    @staticmethod
    def _packet(core: bytes) -> bytes:
        from uniprog.memories.msp430_bsl import packet

        return packet(core)

    def _message(self, code: int) -> bytes:
        return b"\x00" + self._packet(bytes([0x3B, code]))

    def receive(self, data: bytes) -> bytes:
        from uniprog.memories.msp430_bsl import crc16

        if self.mode != "bsl":
            return b""
        out = bytearray()
        for byte in data:
            if not self._frame and byte != 0x80:
                out += b"\x51"
                continue
            self._frame.append(byte)
            if len(self._frame) < 3:
                continue
            length = int.from_bytes(self._frame[1:3], "little")
            if len(self._frame) < length + 5:
                continue
            core = bytes(self._frame[3 : 3 + length])
            crc = int.from_bytes(self._frame[3 + length :], "little")
            self._frame.clear()
            if crc16(core) != crc:
                out += b"\x52"
                continue
            out += self._command(core)
        return bytes(out)

    def _command(self, core: bytes) -> bytes:
        cmd = core[0]
        address = int.from_bytes(core[1:4], "little") if len(core) >= 4 else 0
        offset = address - self.fram_base
        fr5 = self.family == "fr5"
        if cmd == 0x11:
            if core[1:] == self._vectors():
                self.unlocked = True
                return self._message(0x00)
            self._erase()
            return b"\x00" if fr5 else self._message(0x05)
        if cmd == 0x15:
            self._erase()
            self.unlocked = False
            return b"\x00" if fr5 else self._message(0x00)
        if not self.unlocked:
            return self._message(0x04)
        if cmd == 0x19:
            return b"\x00" + self._packet(b"\x3a" + self.VERSION)
        if cmd == 0x17:
            self.started_at = address
            self.mode = "app"
            return b""
        if cmd == 0x10:
            block = core[4:]
            if offset < 0 or offset + len(block) > len(self.fram):
                return self._message(0x01)
            self.fram[offset : offset + len(block)] = block
            return self._message(0x00)
        if cmd == 0x18:
            size = int.from_bytes(core[4:6], "little")
            if offset < 0 or offset + size > len(self.fram):
                return self._message(0x01)
            return b"\x00" + self._packet(b"\x3a" + bytes(self.fram[offset : offset + size]))
        return self._message(0x07)
