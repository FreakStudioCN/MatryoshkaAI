import asyncio
import aiohttp
import binascii
import esp
import json
import os
import struct

import config


def _client_id():
    try:
        with open(config.IDENTITY_FILE) as file:
            return json.load(file)["client_id"]
    except OSError as exc:
        if exc.args[0] != 2:
            raise
    value = bytearray(os.urandom(16))
    value[6] = (value[6] & 15) | 64
    value[8] = (value[8] & 63) | 128
    value = binascii.hexlify(value).decode()
    client_id = "{}-{}-{}-{}-{}".format(
        value[:8], value[8:12], value[12:16], value[16:20], value[20:]
    )
    with open(config.IDENTITY_FILE, "w") as file:
        json.dump({"client_id": client_id}, file)
    return client_id


class XiaozhiClient:
    """官方配置、激活及 WebSocket 音频传输，编解码由调用方处理。"""

    def __init__(self, wlan, tls):
        self.wlan = wlan
        self.tls = tls
        self.client_id = _client_id()
        self.device_id = ":".join("{:02x}".format(x) for x in wlan.config("mac"))
        self.connection = None
        self.version = 1
        self.session_id = ""
        self.ws = None
        self._ws_context = None
        self._session = None
        self._vision = None
        self._tools_ready = False
        self.features = {
            "mcp": True,
            "mcp_20260728": False,
            "udp_probe": False,
            "aec": False,
            "glyph_push": False,
        }

    def _headers(self):
        return {
            "Device-Id": self.device_id,
            "Client-Id": self.client_id,
            "User-Agent": "matryoshka-ai/" + config.APP_VERSION,
            "Accept-Language": "zh-CN",
            "Activation-Version": "1",
            "Content-Type": "application/json",
        }

    def _device_info(self):
        return {
            "version": 2,
            "language": "zh-CN",
            "flash_size": esp.flash_size(),
            "mac_address": self.device_id,
            "uuid": self.client_id,
            "chip_model_name": "esp32s3",
            "application": {"name": "MatryoshkaAI", "version": config.APP_VERSION},
            "board": {
                "type": "matryoshka-ai",
                "name": "emakefun-esp32s3-cam",
                "ip": self.wlan.ifconfig()[0],
                "mac": self.device_id,
            },
            "protocol": {"features": self.features},
        }

    async def _post(self, url, body):
        async with aiohttp.ClientSession() as session:
            async with session.post(
                url, data=json.dumps(body), headers=self._headers(), ssl=self.tls
            ) as response:
                if isinstance(response, aiohttp.ChunkedClientResponse):
                    body = bytearray()
                    while True:
                        chunk = await response.read()
                        if not chunk:
                            break
                        body.extend(chunk)
                else:
                    body = await response.read()
                if response.status not in (200, 202):
                    return response.status, {}
                return response.status, json.loads(body) if body else {}

    async def _request(self, url, body):
        return await asyncio.wait_for_ms(
            self._post(url, body), config.HTTP_TIMEOUT_MS
        )

    async def configure(self):
        status, settings = await self._request(config.OTA_URL, self._device_info())
        if status != 200:
            raise OSError("Official configuration HTTP {}".format(status))
        activation = settings.get("activation")
        if activation:
            print("请在 https://xiaozhi.me 绑定设备，激活码：{}".format(
                activation.get("code", "")
            ))
            if not activation.get("challenge"):
                raise RuntimeError("Official activation response has no challenge")
            for _ in range(config.ACTIVATION_POLL_COUNT):
                status, _ = await self._request(
                    config.OTA_URL.rstrip("/") + "/activate", {}
                )
                if status == 200:
                    break
                if status != 202:
                    raise OSError("Official activation HTTP {}".format(status))
                await asyncio.sleep_ms(config.ACTIVATION_POLL_MS)
            else:
                raise OSError("Device binding is still pending")
            status, settings = await self._request(config.OTA_URL, self._device_info())
            if status != 200 or settings.get("activation"):
                raise OSError("Official configuration unavailable after binding")
        connection = settings.get("websocket")
        if not connection or not connection.get("url"):
            raise RuntimeError("Official service did not provide WebSocket settings")
        if not connection["url"].startswith("wss://"):
            raise ValueError("Official WebSocket URL must use wss://")
        self.version = connection.get("version", 1) or 1
        if self.version not in (1, 2, 3):
            raise ValueError("Unsupported official audio protocol version")
        self.connection = connection

    async def open_audio_channel(self, input_format="opus"):
        if self.connection is None:
            raise RuntimeError("Call configure before opening the audio channel")
        headers = {
            "Device-Id": self.device_id,
            "Client-Id": self.client_id,
            "Protocol-Version": str(self.version),
        }
        token = self.connection.get("token", "")
        if token:
            headers["Authorization"] = token if " " in token else "Bearer " + token
        self._session = aiohttp.ClientSession(headers=headers)
        self._ws_context = self._session.ws_connect(
            self.connection["url"], ssl=self.tls
        )
        try:
            self.ws = await asyncio.wait_for_ms(
                self._ws_context.__aenter__(), config.HTTP_TIMEOUT_MS
            )
            await self.ws.send_json({
                "type": "hello",
                "version": self.version,
                "transport": "websocket",
                "features": self.features,
                "audio_params": {
                    "format": input_format, "sample_rate": config.SAMPLE_RATE,
                    "channels": 1, "frame_duration": 60,
                },
            })
            hello = await asyncio.wait_for_ms(self.ws.receive_json(), 10000)
            if hello.get("type") != "hello" or hello.get("transport") != "websocket":
                raise ValueError("Unexpected official server hello")
            params = hello.get("audio_params", {})
            if params.get("format", "opus") != "opus" or params.get("channels", 1) != 1:
                raise ValueError("Unsupported official server audio format")
            self.session_id = hello.get("session_id", "")
            return params
        except BaseException:
            await self.close()
            raise

    async def start_listening(self):
        await self.ws.send_json({
            "session_id": self.session_id, "type": "listen",
            "state": "start", "mode": "manual",
        })

    async def stop_listening(self):
        await self.ws.send_json({
            "session_id": self.session_id, "type": "listen", "state": "stop",
        })

    async def send_audio(self, packet, timestamp=0):
        if self.version == 2:
            packet = struct.pack("!HHIII", 2, 0, 0, timestamp, len(packet)) + packet
        elif self.version == 3:
            packet = struct.pack("!BBH", 0, 0, len(packet)) + packet
        await self.ws.send_bytes(packet)

    async def prepare_tools(self):
        while not self._tools_ready:
            kind, data = await self.receive()
            if kind != "json" or data.get("type") != "mcp":
                raise ValueError("Unexpected message during MCP initialization")
            await self.handle_mcp(data)

    async def handle_mcp(self, message):
        request = message.get("payload", {})
        if "id" not in request:
            return
        reply = {"jsonrpc": "2.0", "id": request["id"]}
        method = request.get("method")
        params = request.get("params", {})
        if method == "initialize":
            self._vision = params.get("capabilities", {}).get("vision")
            reply["result"] = {
                "protocolVersion": "2024-11-05",
                "capabilities": {"tools": {}},
                "serverInfo": {"name": "MatryoshkaAI", "version": config.APP_VERSION},
            }
        elif method == "tools/list":
            if params.get("cursor"):
                reply["error"] = {"code": -32602, "message": "Invalid tool cursor"}
            else:
                reply["result"] = {"tools": [{
                    "name": "self.camera.take_photo",
                    "description": "Take a photo and answer a question about it. "
                                   "Use when the user asks you to look at something.",
                    "inputSchema": {
                        "type": "object",
                        "properties": {"question": {"type": "string"}},
                        "required": ["question"],
                    },
                }]}
        elif method == "tools/call":
            question = params.get("arguments", {}).get("question")
            if params.get("name") != "self.camera.take_photo" or not isinstance(question, str):
                reply["error"] = {"code": -32602, "message": "Invalid camera tool or question"}
            else:
                try:
                    text = await self._take_photo(question)
                    reply["result"] = {
                        "content": [{"type": "text", "text": text}], "isError": False,
                    }
                except (OSError, ValueError, RuntimeError, asyncio.TimeoutError) as exc:
                    reply["error"] = {"code": -32603, "message": "Camera recognition failed"}
                    print("拍照识图失败：" + type(exc).__name__)
        else:
            reply["error"] = {"code": -32601, "message": "Method not implemented"}
        await self.ws.send_json({
            "session_id": self.session_id, "type": "mcp", "payload": reply,
        })
        if method == "tools/list" and "result" in reply:
            self._tools_ready = True
            print("小智拍照工具已注册，识图配置：{}。".format(
                "已下发" if self._vision else "未下发"
            ))

    async def _take_photo(self, question):
        from drivers.camera import Camera

        vision = self._vision
        if not isinstance(vision, dict):
            raise RuntimeError("Official vision configuration is missing")
        url = vision.get("url", "")
        if not isinstance(url, str) or not url.startswith(("https://", "http://")):
            raise ValueError("Invalid official vision URL")
        camera = Camera()
        try:
            camera.open()
            for _ in range(20):
                camera.capture()
                await asyncio.sleep_ms(250)
            image = camera.capture_jpeg()
        finally:
            camera.close()
        print("已拍摄 JPEG：{} 字节，正在请求官方识图。".format(len(image)))
        return await asyncio.wait_for_ms(
            self._upload_photo(question, image, vision), config.HTTP_TIMEOUT_MS
        )

    async def _upload_photo(self, question, image, vision):
        boundary = "----ESP32_CAMERA_BOUNDARY"
        head = (
            "--" + boundary + "\r\n"
            'Content-Disposition: form-data; name="question"\r\n\r\n'
            + question + "\r\n--" + boundary + "\r\n"
            'Content-Disposition: form-data; name="file"; filename="camera.jpg"\r\n'
            "Content-Type: image/jpeg\r\n\r\n"
        ).encode()
        tail = ("\r\n--" + boundary + "--\r\n").encode()
        headers = {
            "Device-Id": self.device_id, "Client-Id": self.client_id,
            "Content-Type": "multipart/form-data; boundary=" + boundary,
            "Content-Length": str(len(head) + len(image) + len(tail)),
            "Connection": "close",
        }
        token = vision.get("token", "")
        if token:
            headers["Authorization"] = "Bearer " + token
        url = vision["url"]
        async with aiohttp.ClientSession() as session:
            reader, writer = await session.request_raw(
                "POST", url, headers=headers, is_handshake=True,
                ssl=self.tls if url.startswith("https://") else None,
            )
            try:
                for part in (head, image, tail):
                    await writer.awrite(part)
                status = int((await reader.readline()).split()[1])
                response_headers = {}
                while True:
                    line = await reader.readline()
                    if not line or line == b"\r\n":
                        break
                    key, value = line.decode().split(":", 1)
                    response_headers[key.lower()] = value.strip()
                if status != 200:
                    raise OSError("Official vision HTTP {}".format(status))
                if response_headers.get("transfer-encoding", "").lower() == "chunked":
                    response = aiohttp.ChunkedClientResponse(reader)
                    response.headers = response_headers
                    body = bytearray()
                    while True:
                        chunk = await response.read()
                        if not chunk:
                            break
                        body.extend(chunk)
                elif "content-length" in response_headers:
                    body = await reader.readexactly(int(response_headers["content-length"]))
                else:
                    body = await reader.read()
                print("官方识图已返回结果。")
                return body.decode()
            finally:
                await reader.aclose()

    async def receive(self):
        message = await self.ws.__anext__()
        if message.type == aiohttp.WSMsgType.TEXT:
            return "json", json.loads(message.data)
        if message.type != aiohttp.WSMsgType.BINARY:
            raise OSError("Unexpected WebSocket message type")
        packet = message.data
        if self.version == 2:
            if len(packet) < 16:
                raise ValueError("Incomplete audio protocol 2 header")
            version, kind, _, _, size = struct.unpack("!HHIII", packet[:16])
            if version != 2 or kind != 0 or size != len(packet) - 16:
                raise ValueError("Invalid audio protocol 2 frame")
            packet = packet[16:]
        elif self.version == 3:
            if len(packet) < 4:
                raise ValueError("Incomplete audio protocol 3 header")
            kind, _, size = struct.unpack("!BBH", packet[:4])
            if kind != 0 or size != len(packet) - 4:
                raise ValueError("Invalid audio protocol 3 frame")
            packet = packet[4:]
        return "opus", packet

    async def close(self):
        try:
            if self.ws is not None:
                await self._ws_context.__aexit__(None, None, None)
        finally:
            self.ws = None
            self._ws_context = None
            self._session = None
            self.session_id = ""
            self._vision = None
            self._tools_ready = False
