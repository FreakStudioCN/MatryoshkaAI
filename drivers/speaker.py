import asyncio
from machine import I2S, Pin

import config


class Speaker:
    """通过 I2S1 向 MAX98357 播放 16 位单声道 PCM。"""

    def __init__(self, sample_rate=config.SAMPLE_RATE):
        self.sample_rate = sample_rate
        self.i2s = None
        self.writer = None

    def open(self):
        self.i2s = I2S(
            config.SPEAKER_I2S_ID,
            sck=Pin(config.SPEAKER_BCLK_PIN),
            ws=Pin(config.SPEAKER_LRCLK_PIN),
            sd=Pin(config.SPEAKER_DIN_PIN),
            mode=I2S.TX,
            bits=16,
            format=I2S.MONO,
            rate=self.sample_rate,
            ibuf=config.SPEAKER_BUFFER_BYTES,
        )
        self.writer = asyncio.StreamWriter(self.i2s)

    async def write(self, pcm):
        self.writer.write(pcm)
        await self.writer.drain()

    async def finish(self):
        # drain 完成后，I2S 内部仍可能有尚未输出的采样。
        await self.write(bytearray(config.SPEAKER_BUFFER_BYTES))
        await asyncio.sleep_ms(
            config.SPEAKER_BUFFER_BYTES * 1000 // (self.sample_rate * 2) + 20
        )

    def close(self):
        if self.i2s is not None:
            self.i2s.deinit()
            self.i2s = None
            self.writer = None
