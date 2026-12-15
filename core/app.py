import asyncio
import config


async def _blink_cellular(led):
    try:
        while True:
            led.on()
            await asyncio.sleep_ms(200)
            led.off()
            await asyncio.sleep_ms(1800)
    finally:
        led.off()


async def _run_wifi(client, wlan, button):
    from core.voice_app import run_official

    voice = asyncio.create_task(run_official(client, button))

    async def watch_connection():
        while wlan.isconnected():
            await asyncio.sleep_ms(500)
        print("Wi-Fi 已断开，切换到 4G。")
        voice.cancel()

    watcher = asyncio.create_task(watch_connection())
    try:
        await voice
        return True
    except (asyncio.CancelledError, OSError, asyncio.TimeoutError):
        if wlan.isconnected():
            raise
        return False
    finally:
        watcher.cancel()
        try:
            await watcher
        except asyncio.CancelledError:
            pass


async def run():
    if config.APP_MODE == "audio":
        from core.event_manager import Button
        from core.voice_app import run_audio

        await run_audio(Button())
        return

    if config.APP_MODE == "camera":
        from drivers.camera import Camera
        from binascii import hexlify
        from os import urandom

        camera = Camera()
        try:
            camera.open()
            image = camera.capture()
            path = "photo-{}.rgb565".format(hexlify(urandom(8)).decode())
            with open(path, "wb") as file:
                file.write(image)
            print("拍照完成：320×240 RGB565，{} 字节，已保存为 {}。".format(len(image), path))
        finally:
            camera.close()
        return

    if config.APP_MODE != "official":
        raise ValueError("APP_MODE must be official, audio or camera")

    try:
        import secrets
    except ImportError:
        secrets = None

    from services.wifi import connect, sync_time
    from ai.xiaozhi_client import XiaozhiClient
    from core.event_manager import Button
    from core.voice_app import run_official
    from machine import Pin, mem32
    import ssl
    import time

    # GPIO44 已接 4G 模块，隔离 UART0 输入，保留原生 USB 调试。
    mem32[0x60004184] = 0xB8
    led = Pin(config.NETWORK_LED_PIN, Pin.OUT, value=0)
    tls = ssl.SSLContext(ssl.PROTOCOL_TLS_CLIENT)
    tls.verify_mode = ssl.CERT_REQUIRED
    tls.load_verify_locations(cafile=config.TLS_CA_FILE)
    button = Button()
    wifi_ready = False
    if secrets is not None and secrets.WIFI_SSID:
        try:
            print("正在连接已配置的 Wi-Fi。")
            wlan = await connect(secrets.WIFI_SSID, secrets.WIFI_PASSWORD)
            if time.gmtime()[0] == 2000:
                await asyncio.wait_for_ms(sync_time(), config.HTTP_TIMEOUT_MS)
            client = XiaozhiClient(wlan, tls)
            await client.configure()
            wifi_ready = True
        except (OSError, asyncio.TimeoutError) as exc:
            print("Wi-Fi 连接或官方服务配置失败，切换到 4G：{}".format(exc))
    else:
        print("未配置 Wi-Fi，使用 4G。")

    if wifi_ready:
        led.on()
        print("当前使用 Wi-Fi，网络指示灯常亮。")
        try:
            if await _run_wifi(client, wlan, button):
                return
        finally:
            led.off()

    from services.cellular import Cellular

    cellular = Cellular()
    indicator = None
    try:
        await cellular.open()
        if time.gmtime()[0] == 2000:
            await asyncio.wait_for_ms(sync_time(), config.HTTP_TIMEOUT_MS)
        client = XiaozhiClient(cellular, tls)
        await client.configure()
        indicator = asyncio.create_task(_blink_cellular(led))
        print("当前使用 4G，网络指示灯每两秒闪一次。")
        await run_official(client, button, prebuffer_ms=config.CELLULAR_REPLY_PREBUFFER_MS)
    finally:
        if indicator is not None:
            indicator.cancel()
            try:
                await indicator
            except asyncio.CancelledError:
                pass
        led.off()
        await cellular.close()


def main():
    asyncio.run(run())
