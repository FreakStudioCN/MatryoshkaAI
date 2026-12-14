import json
import re
from http.cookies import SimpleCookie
from http.server import SimpleHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from urllib.error import HTTPError, URLError
from urllib.request import Request, urlopen


class Handler(SimpleHTTPRequestHandler):
    def __init__(self, *args, **kwargs):
        super().__init__(*args, directory=str(Path(__file__).parent), **kwargs)

    def do_GET(self):
        if self.path.startswith("/api/"):
            self.forward()
        elif self.path in ("/", "/index.html"):
            super().do_GET()
        else:
            self.send_error(404)

    def do_POST(self):
        self.forward()

    def forward(self):
        allowed = {
            "GET": r"/api/(?:auth/captcha|agents|user/tts-list|agents/[0-9]+(?:/devices)?)",
            "POST": r"/api/(?:auth/login|agents/[0-9]+/config)",
        }
        if not re.fullmatch(allowed[self.command], self.path.split("?", 1)[0]):
            self.send_error(404)
            return
        origin = self.headers.get("Origin")
        if origin and origin != "http://" + self.headers.get("Host", ""):
            self.send_error(403)
            return
        headers = {"Accept": "application/json"}
        cookies = SimpleCookie(self.headers.get("Cookie", ""))
        if "acw_tc" in cookies:
            headers["Cookie"] = "acw_tc=" + cookies["acw_tc"].value
        for key in ("Authorization", "Content-Type"):
            if self.headers.get(key):
                headers[key] = self.headers[key]
        body = None
        if self.command == "POST":
            body = self.rfile.read(int(self.headers.get("Content-Length", "0")))
        request = Request("https://xiaozhi.me" + self.path, data=body,
                          headers=headers, method=self.command)
        try:
            response = urlopen(request, timeout=30)
        except HTTPError as error:
            response = error
        except URLError:
            data = json.dumps({"success": False, "message": "本机服务无法连接小智官方接口"}).encode()
            self.reply(502, "application/json", data)
            return
        with response:
            self.reply(response.status, response.headers.get("Content-Type", "application/json"),
                       response.read(), response.headers.get_all("Set-Cookie", []))

    def reply(self, status, content_type, data, cookie_headers=()):
        self.send_response(status)
        self.send_header("Content-Type", content_type)
        self.send_header("Content-Length", str(len(data)))
        self.send_header("Cache-Control", "no-store")
        for value in cookie_headers:
            cookies = SimpleCookie(value)
            if "acw_tc" in cookies:
                cookie = cookies["acw_tc"]
                cookie["domain"] = ""
                cookie["path"] = "/api"
                cookie["httponly"] = True
                cookie["samesite"] = "Strict"
                self.send_header("Set-Cookie", cookie.OutputString())
        self.end_headers()
        self.wfile.write(data)


if __name__ == "__main__":
    ThreadingHTTPServer(("0.0.0.0", 8765), Handler).serve_forever()
