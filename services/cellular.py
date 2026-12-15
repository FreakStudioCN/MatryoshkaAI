import asyncio
import network

from drivers.ec801e import EC801E


class Cellular:
    """把 AT TCP 流接入现有 aiohttp，TLS 在 ESP32 上执行。"""

    def __init__(self):
        self.wlan = network.WLAN(network.WLAN.IF_STA)
        self.mac = self.wlan.config("mac")
        self.wifi_active = self.wlan.active()
        self.modem = EC801E()
        self.original_open_connection = None

    async def open(self, apn="cmnet"):
        self.wlan.active(False)
        await self.modem.open(apn)
        self.original_open_connection = asyncio.open_connection
        asyncio.open_connection = self.open_connection

    async def open_connection(self, host, port, ssl=None, server_hostname=None):
        stream = await self.modem.connect(host, port)
        try:
            if ssl is not None:
                stream = ssl.wrap_socket(
                    stream, server_hostname=server_hostname or host,
                    do_handshake_on_connect=False,
                )
                stream.setblocking(False)
            result = asyncio.StreamReader(stream, {"peername": (host, port)})
            return result, result
        except BaseException:
            stream.close()
            raise

    def config(self, name):
        if name == "mac":
            return self.mac
        raise ValueError("Unsupported cellular configuration key")

    def ifconfig(self):
        return (self.modem.ip, "255.255.255.255", "0.0.0.0", "0.0.0.0")

    async def close(self):
        if self.original_open_connection is not None:
            asyncio.open_connection = self.original_open_connection
            self.original_open_connection = None
        try:
            await self.modem.close()
        finally:
            self.wlan.active(self.wifi_active)
