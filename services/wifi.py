import asyncio
import network
import time

import config


async def sync_time():
    import aiohttp
    from machine import RTC

    # 仅用公开响应的 Date 校时，配置及凭据仍通过验证证书的 HTTPS 传输。
    url = config.OTA_URL.replace("https://", "http://", 1)
    date = None
    async with aiohttp.ClientSession() as session:
        reader = await session.request_raw(
            "HEAD", url, headers={"Connection": "close"}
        )
        try:
            await reader.readline()
            while True:
                line = await reader.readline()
                if not line or line == b"\r\n":
                    break
                if line.lower().startswith(b"date:"):
                    date = line.split(b":", 1)[1].strip().decode()
                    break
        finally:
            await reader.aclose()
    if date is None:
        raise OSError("Official time endpoint did not provide a Date header")
    fields = date.split()
    months = ("Jan", "Feb", "Mar", "Apr", "May", "Jun", "Jul", "Aug", "Sep", "Oct", "Nov", "Dec")
    hour, minute, second = (int(value) for value in fields[4].split(":"))
    stamp = time.mktime((int(fields[3]), months.index(fields[2]) + 1, int(fields[1]),
                        hour, minute, second, 0, 0))
    utc = time.gmtime(stamp)
    RTC().datetime((utc[0], utc[1], utc[2], utc[6], utc[3], utc[4], utc[5], 0))


async def connect(ssid, password):
    wlan = network.WLAN(network.WLAN.IF_STA)
    wlan.active(True)
    if wlan.isconnected():
        return wlan
    wlan.config(reconnects=0)
    wlan.connect(ssid, password)
    deadline = time.ticks_add(time.ticks_ms(), config.WIFI_TIMEOUT_MS)
    while not wlan.isconnected():
        status = wlan.status()
        if status not in (network.STAT_IDLE, network.STAT_CONNECTING, network.STAT_GOT_IP):
            raise OSError("Wi-Fi connection failed: {}".format(status))
        if time.ticks_diff(deadline, time.ticks_ms()) <= 0:
            wlan.disconnect()
            raise OSError("Wi-Fi connection timed out")
        await asyncio.sleep_ms(100)
    return wlan
