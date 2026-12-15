import asyncio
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
                         timeout=0, timeout_char=0, rxbuf=16384)
        self.jobs = []
        self.worker = None
        self.sockets = {}
        self.saved_context = None
        self.ip = "0.0.0.0"
        self.activated = False

    async def _write_all(self, view, deadline):
        offset = 0
        while offset < len(view):
            written = self.uart.write(view[offset:])
            if written:
                offset += written
            else:
                await asyncio.sleep_ms(1)
            if time.ticks_diff(deadline, time.ticks_ms()) <= 0:
                raise OSError("EC801E UART write timeout")

    async def _exact(self, count):
        data = bytearray()
        deadline = time.ticks_add(time.ticks_ms(), 10000)
        while len(data) < count:
            part = self.uart.read(count - len(data))
            if part:
                data.extend(part)
            else:
                await asyncio.sleep_ms(1)
            if time.ticks_diff(deadline, time.ticks_ms()) <= 0:
                raise OSError("EC801E UART payload timeout")
        return data

    async def _line(self, deadline):
        data = bytearray()
        while time.ticks_diff(deadline, time.ticks_ms()) > 0:
            part = self.uart.read(1)
            if part:
                if len(data) >= 1024:
                    raise OSError("EC801E AT line too long")
                data.extend(part)
                if part == b"\n":
                    return bytes(data).strip()
            else:
                await asyncio.sleep_ms(1)
        raise OSError("EC801E AT response timeout")

    def _notice(self, line):
        if line.startswith(b'+QIURC: "closed",'):
            index = int(line.rsplit(b",", 1)[1])
            if index in self.sockets:
                self.sockets[index].remote_closed = True

    async def command(self, command, timeout=10000):
        deadline = time.ticks_add(time.ticks_ms(), timeout)
        await self._write_all((command + "\r").encode(), deadline)
        lines = []
        while True:
            line = await self._line(deadline)
            self._notice(line)
            if line == b"OK":
                return lines
            if line == b"ERROR" or line.startswith(b"+CME ERROR:"):
                raise OSError("EC801E " + command.split("=", 1)[0]
                              + ": " + line.decode())
            if line and line != command.encode():
                if len(lines) >= 16:
                    raise OSError("EC801E too many response lines")
                lines.append(line)

    async def open(self, apn="cmnet"):
        await self.command("AT")
        await self.command("ATE0")
        sim = await self.command("AT+CPIN?")
        if b"+CPIN: READY" not in sim:
            raise OSError("EC801E SIM is not ready")
        for line in await self.command("AT+QICSGP=1"):
            if line.startswith(b"+QICSGP:"):
                self.saved_context = line.split(b":", 1)[1].strip().decode()
        if self.saved_context is None:
            raise OSError("EC801E PDP configuration unavailable")
        await self.command('AT+QICSGP=1,1,"' + apn + '","","",0')
        await self.command("AT+QIACT=1", 30000)
        self.activated = True
        for line in await self.command("AT+QIACT?"):
            if line.startswith(b"+QIACT: 1,"):
                self.ip = line.split(b'"')[1].decode()

        self.worker = asyncio.create_task(self._serve())

    def submit(self, operation):
        result = []
        self.jobs.append((operation, result))
        return result

    async def _serve(self):
        # 单串口逐条处理，TLS 的同步 poll 回调只提交请求、读取结果。
        while True:
            if not self.jobs:
                await asyncio.sleep_ms(2)
                continue
            operation, result = self.jobs.pop(0)
            if operation is None:
                return
            try:
                value = await operation
            except Exception as exc:
                value = exc
            # 连接等待方已取消，仍需回收迟到的连接。
            if result and isinstance(value, ATStream):
                value.close()
            else:
                result.append(value)

    async def connect(self, host, port):
        result = self.submit(self._connect(host, port))
        try:
            while not result:
                await asyncio.sleep_ms(2)
        except asyncio.CancelledError:
            if not result:
                result.append(None)
            elif isinstance(result[0], ATStream):
                result[0].close()
            raise
        if isinstance(result[0], Exception):
            raise result[0]
        return result[0]

    async def _connect(self, host, port):
        index = next(i for i in range(12) if i not in self.sockets)
        stream = ATStream(self, index)
        try:
            lines = await self.command('AT+QIOPEN=1,{},"TCP","{}",{},0,0'.format(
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
                line = await self._line(deadline)
                self._notice(line)
                lines = [line]
        except BaseException:
            await stream._close()
            raise

    async def send(self, index, data):
        count = min(len(data), 1460)
        deadline = time.ticks_add(time.ticks_ms(), 10000)
        await self._write_all("AT+QISEND={},{}\r".format(index, count).encode(), deadline)
        prompt = bytearray()
        while time.ticks_diff(deadline, time.ticks_ms()) > 0:
            part = self.uart.read(1)
            if part:
                if len(prompt) >= 1024:
                    raise OSError("EC801E send prompt too long")
                prompt.extend(part)
                if part == b">":
                    break
                if b"ERROR" in prompt:
                    raise OSError("EC801E TCP send rejected")
            else:
                await asyncio.sleep_ms(1)
        else:
            raise OSError("EC801E TCP send prompt timeout")
        await self._write_all(memoryview(data)[:count], deadline)
        while True:
            line = await self._line(deadline)
            self._notice(line)
            if line == b"SEND OK":
                return count
            if line in (b"SEND FAIL", b"ERROR"):
                raise OSError("EC801E TCP send failed")

    async def receive(self, index):
        deadline = time.ticks_add(time.ticks_ms(), 10000)
        await self._write_all("AT+QIRD={},1500\r".format(index).encode(), deadline)
        data = b""
        while True:
            line = await self._line(deadline)
            self._notice(line)
            if line.startswith(b"+QIRD:"):
                count = int(line.split(b":", 1)[1])
                if not 0 <= count <= 1500:
                    raise OSError("EC801E invalid QIRD length")
                if count:
                    data = await self._exact(count)
            elif line == b"OK":
                return data
            elif line == b"ERROR" or line.startswith(b"+CME ERROR:"):
                if self.sockets[index].remote_closed:
                    return b""
                raise OSError("EC801E TCP receive failed")

    async def close(self):
        try:
            if self.worker is not None:
                self.submit(None)
                await self.worker
                self.worker = None
            for stream in list(self.sockets.values()):
                await stream._close()
            if self.activated:
                await self.command("AT+QIDEACT=1", 10000)
                self.activated = False
            if self.saved_context is not None:
                await self.command("AT+QICSGP=1," + self.saved_context)
                self.saved_context = None
            await self.command("ATE1")
        finally:
            self.uart.deinit()


class ATStream(io.IOBase):
    """供 MicroPython TLS 使用的非阻塞 TCP 流。"""

    def __init__(self, modem, index):
        self.modem = modem
        self.index = index
        self.buffer = b""
        self.remote_closed = False
        self.eof = False
        self.closed = False
        self.rx = None
        self.tx = None

    def _fill(self):
        if self.buffer or self.closed or self.eof:
            return
        if self.rx:
            if isinstance(self.rx[0], Exception):
                raise self.rx[0]
            self.buffer = self.rx[0]
            self.rx = None
            if not self.buffer and self.remote_closed:
                self.eof = True
                return
        if not self.buffer and self.rx is None:
            self.rx = self.modem.submit(self.modem.receive(self.index))

    def readinto(self, buffer):
        self._fill()
        count = min(len(buffer), len(self.buffer))
        if count:
            buffer[:count] = self.buffer[:count]
            self.buffer = self.buffer[count:]
            return count
        return 0 if self.closed or self.eof else None

    def read(self, size=-1):
        self._fill()
        if not self.buffer:
            return b"" if self.closed or self.eof else None
        count = len(self.buffer) if size < 0 else min(size, len(self.buffer))
        data = self.buffer[:count]
        self.buffer = self.buffer[count:]
        return data

    def readline(self):
        self._fill()
        if not self.buffer:
            return b"" if self.closed or self.eof else None
        end = self.buffer.find(b"\n")
        return self.read(end + 1 if end >= 0 else len(self.buffer))

    def write(self, buffer):
        if self.closed or self.remote_closed:
            raise OSError("EC801E TCP stream is closed")
        if self.tx is None:
            data = bytes(memoryview(buffer)[:1460])
            self.tx = self.modem.submit(self.modem.send(self.index, data))
        if not self.tx:
            return None
        count = self.tx[0]
        self.tx = None
        if isinstance(count, Exception):
            raise count
        return count

    def setblocking(self, blocking):
        if blocking:
            raise ValueError("EC801E stream requires nonblocking TLS")

    def ioctl(self, request, arg):
        if request == 3:
            if self.closed:
                return 32
            result = (arg & 4) if self.tx is None or self.tx else 0
            if arg & 1:
                if not self.rx or not isinstance(self.rx[0], Exception):
                    self._fill()
                if self.buffer or self.eof or self.rx:
                    result |= 1
            return result
        if request == 4:
            self.close()
            return 0
        raise OSError(22)

    def close(self):
        if not self.closed:
            self.closed = True
            self.modem.submit(self._close())

    async def _close(self):
        self.closed = True
        try:
            await self.modem.command("AT+QICLOSE={}".format(self.index))
        finally:
            self.modem.sockets.pop(self.index, None)
