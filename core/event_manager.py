import asyncio
import time
from machine import Pin

import config


class Button:
    def __init__(self):
        self.pin = Pin(config.BUTTON_PIN, Pin.IN)
        self._raw = self.pin.value()
        self._stable = self._raw
        self._changed_at = time.ticks_ms()

    def is_pressed(self):
        value = self.pin.value()
        now = time.ticks_ms()
        if value != self._raw:
            self._raw = value
            self._changed_at = now
        if time.ticks_diff(now, self._changed_at) >= config.BUTTON_DEBOUNCE_MS:
            self._stable = value
        return self._stable == 0

    async def wait_pressed(self):
        while not self.is_pressed():
            await asyncio.sleep_ms(10)

    async def wait_released(self):
        while self.is_pressed():
            await asyncio.sleep_ms(10)
