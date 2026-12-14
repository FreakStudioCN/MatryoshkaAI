import asyncio
from machine import I2S, Pin

import config


class Microphone:
    """读取 ICS43434 的一个声道，输出 16 位小端 PCM。"""

    def __init__(self):
        self.i2s = None
        self.reader = None
        samples = config.SAMPLE_RATE * config.FRAME_DURATION_MS // 1000
        self._raw = bytearray(samples * 8)
        self._pcm = bytearray(samples * 2)

    def open(self):
        self.i2s = I2S(
            config.MIC_I2S_ID,
            sck=Pin(config.MIC_SCK_PIN),
            ws=Pin(config.MIC_WS_PIN),
            sd=Pin(config.MIC_SD_PIN),
            mode=I2S.RX,
            bits=32,
            format=I2S.STEREO,
            rate=config.SAMPLE_RATE,
            ibuf=config.MIC_BUFFER_BYTES,
        )
        self.reader = asyncio.StreamReader(self.i2s)

    async def read_frame(self):
        """返回复用的缓冲区，下一次读取会覆盖其内容。"""
        view = memoryview(self._raw)
        offset = 0
        while offset < len(view):
            count = await self.reader.readinto(view[offset:])
            if not count:
                await asyncio.sleep_ms(1)
                continue
            offset += count
        channel_offset = config.MIC_CHANNEL * 4
        for i in range(len(self._pcm) // 2):
            source = i * 8 + channel_offset
            self._pcm[i * 2] = self._raw[source + 2]
            self._pcm[i * 2 + 1] = self._raw[source + 3]
        return self._pcm

    def close(self):
        if self.i2s is not None:
            self.i2s.deinit()
            self.i2s = None
            self.reader = None
