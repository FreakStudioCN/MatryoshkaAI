import io
import time
from machine import UART, mem32

import config


class EC801E:
    """通过 EC801E 的 AT 缓冲模式提供 TCP 字节流。"""

    def __init__(self):
        # ESP32-S3 U0RXD 输入接常高，避免 GPIO44 的模块数据进入 UART0 REPL。
        mem32[0x60004184] = 0xB8
        self.uart = UART(1, baudrate=config.CELLULAR_BAUDRATE, tx=43, rx=44,
                         timeout=20, rxbuf=16384)
        self.sockets = {}
        self.saved_context = None
        self.ip = "0.0.0.0"
        self.activated = False

    def _exact(self, count):
        data = bytearray()
        deadline = time.ticks_add(time.ticks_ms(), 10000)
        while len(data) < count:
            part = self.uart.read(count - len(data))
            if part:
                data.extend(part)
            if time.ticks_diff(deadline, time.ticks_ms()) <= 0:
                raise OSError("EC801E UART payload timeout")
        return data

    def _line(self, deadline):
        data = bytearray()
        while time.ticks_diff(deadline, time.ticks_ms()) > 0:
            part = self.uart.read(1)
            if part:
                data.extend(part)
                if part == b"\n":
                    return bytes(data).strip()
        raise OSError("EC801E AT response timeout")

    def _notice(self, line):
        if line.startswith(b'+QIURC: "closed",'):
            index = int(line.rsplit(b",", 1)[1])
            if index in self.sockets:
                self.sockets[index].remote_closed = True

    def command(self, command, timeout=10000):
        self.uart.write((command + "\r").encode())
        deadline = time.ticks_add(time.ticks_ms(), timeout)
        lines = []
        while True:
            line = self._line(deadline)
            self._notice(line)
            if line == b"OK":
                return lines
            if line == b"ERROR" or line.startswith(b"+CME ERROR:"):
                raise OSError("EC801E " + command.split("=", 1)[0]
                              + ": " + line.decode())
            if line and line != command.encode():
                lines.append(line)

    def open(self, apn="cmnet"):
        self.command("AT")
        self.command("ATE0")
        if b"+CPIN: READY" not in self.command("AT+CPIN?"):
            raise OSError("EC801E SIM is not ready")
        for line in self.command("AT+QICSGP=1"):
            if line.startswith(b"+QICSGP:"):
                self.saved_context = line.split(b":", 1)[1].strip().decode()
        if self.saved_context is None:
            raise OSError("EC801E PDP configuration unavailable")
        self.command('AT+QICSGP=1,1,"' + apn + '","","",0')
        self.command("AT+QIACT=1", 30000)
        self.activated = True
        for line in self.command("AT+QIACT?"):
            if line.startswith(b"+QIACT: 1,"):
                self.ip = line.split(b'"')[1].decode()

    def connect(self, host, port):
        index = next(i for i in range(12) if i not in self.sockets)
        stream = ATStream(self, index)
        try:
            lines = self.command('AT+QIOPEN=1,{},"TCP","{}",{},0,0'.format(
                index, host, port))
            deadline = time.ticks_add(time.ticks_ms(), 30000)
            while True:
                for line in lines:
                    if line.startswith(b"+QIOPEN:"):
                        result = [int(value) for value in line.split(b":", 1)[1].split(b",")]
                        if result != [index, 0]:
                            raise OSError("EC801E TCP open error {}".format(result[-1]))
                        self.sockets[index] = stream
                        return stream
                line = self._line(deadline)
                self._notice(line)
                lines = [line]
        except BaseException:
            stream.close()
            raise

    def send(self, index, data):
        count = min(len(data), 1460)
        self.uart.write("AT+QISEND={},{}\r".format(index, count).encode())
        deadline = time.ticks_add(time.ticks_ms(), 10000)
        prompt = bytearray()
        while time.ticks_diff(deadline, time.ticks_ms()) > 0:
            part = self.uart.read(1)
            if part:
                prompt.extend(part)
                if part == b">":
                    break
                if b"ERROR" in prompt:
                    raise OSError("EC801E TCP send rejected")
        else:
            raise OSError("EC801E TCP send prompt timeout")
        view = memoryview(data)[:count]
        offset = 0
        while offset < count:
            written = self.uart.write(view[offset:])
            if written:
                offset += written
            if time.ticks_diff(deadline, time.ticks_ms()) <= 0:
                raise OSError("EC801E TCP payload write timeout")
        while True:
            line = self._line(deadline)
            self._notice(line)
            if line == b"SEND OK":
                return count
            if line in (b"SEND FAIL", b"ERROR"):
                raise OSError("EC801E TCP send failed")

    def receive(self, index):
        self.uart.write("AT+QIRD={},1500\r".format(index).encode())
        deadline = time.ticks_add(time.ticks_ms(), 10000)
        data = b""
        while True:
            line = self._line(deadline)
            self._notice(line)
            if line.startswith(b"+QIRD:"):
                count = int(line.split(b":", 1)[1])
                if count:
                    data = self._exact(count)
            elif line == b"OK":
                return data
            elif line == b"ERROR" or line.startswith(b"+CME ERROR:"):
                if self.sockets[index].remote_closed:
                    return b""
                raise OSError("EC801E TCP receive failed")

    def close(self):
        try:
            for stream in list(self.sockets.values()):
                stream.close()
            if self.activated:
                self.command("AT+QIDEACT=1", 10000)
                self.activated = False
            if self.saved_context is not None:
                self.command("AT+QICSGP=1," + self.saved_context)
                self.saved_context = None
            self.command("ATE1")
        finally:
            self.uart.deinit()


class ATStream(io.IOBase):
    """供 MicroPython TLS 使用的非阻塞 TCP 流。"""

    def __init__(self, modem, index):
        self.modem = modem
        self.index = index
        self.buffer = b""
        self.remote_closed = False
        self.closed = False

    def _fill(self):
        if not self.buffer and not self.closed:
            self.buffer = self.modem.receive(self.index)

    def readinto(self, buffer):
        self._fill()
        count = min(len(buffer), len(self.buffer))
        if count:
            buffer[:count] = self.buffer[:count]
            self.buffer = self.buffer[count:]
            return count
        return 0 if self.closed or self.remote_closed else None

    def read(self, size=-1):
        self._fill()
        if not self.buffer:
            return b"" if self.closed or self.remote_closed else None
        count = len(self.buffer) if size < 0 else min(size, len(self.buffer))
        data = self.buffer[:count]
        self.buffer = self.buffer[count:]
        return data

    def readline(self):
        self._fill()
        if not self.buffer:
            return b"" if self.closed or self.remote_closed else None
        end = self.buffer.find(b"\n")
        return self.read(end + 1 if end >= 0 else len(self.buffer))

    def write(self, buffer):
        if self.closed or self.remote_closed:
            raise OSError("EC801E TCP stream is closed")
        return self.modem.send(self.index, buffer)

    def setblocking(self, blocking):
        if blocking:
            raise ValueError("EC801E stream requires nonblocking TLS")

    def ioctl(self, request, arg):
        if request == 3:
            if self.closed:
                return 32
            result = arg & 4
            if arg & 1:
                self._fill()
                if self.buffer or self.remote_closed:
                    result |= 1
            return result
        if request == 4:
            self.close()
            return 0
        raise OSError(22)

    def close(self):
        if not self.closed:
            try:
                self.modem.command("AT+QICLOSE={}".format(self.index))
            finally:
                self.closed = True
                self.modem.sockets.pop(self.index, None)
