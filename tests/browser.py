"""用一次性 Chromium 配置进行真实 ES Module / DOM 验收，仅连接测试回环端口。"""

import base64
import json
import os
import shutil
import socket
import struct
import subprocess
import time
from http.client import HTTPConnection
from pathlib import Path
from urllib.parse import urlsplit


# Windows Chromium 需要由系统定位默认配置以确认显式测试配置与其不同。
# 仅浏览器子进程继承系统主目录；用户数据、应用配置和 Skills 全部仍指向临时目录。
SYSTEM_HOME = {k: os.environ[k] for k in ("HOME", "USERPROFILE") if k in os.environ}


def executable():
    candidates = [os.environ.get("SKILLLENS_TEST_BROWSER"), shutil.which("chromium"),
                  shutil.which("google-chrome"), shutil.which("chromium-browser"),
                  "/Applications/Google Chrome.app/Contents/MacOS/Google Chrome"]
    for base in ("PROGRAMFILES", "PROGRAMFILES(X86)", "LOCALAPPDATA"):
        if os.environ.get(base):
            candidates += [Path(os.environ[base]) / p for p in
                           ("Google/Chrome/Application/chrome.exe", "Microsoft/Edge/Application/msedge.exe")]
    return next((str(p) for p in candidates if p and Path(p).is_file()), None)


class Browser:
    def __init__(self, exe, profile):
        self.errors = []
        self.sequence = 0
        self.sock = self.stream = None
        env = {k: v for k, v in os.environ.items() if k not in ("HOME", "USERPROFILE")}
        profile.mkdir(parents=True)
        self.proc = subprocess.Popen([exe, "--headless=new", "--disable-gpu", "--disable-extensions",
                                     "--disable-background-networking", "--disable-component-update",
                                     "--no-first-run", "--no-default-browser-check", "--disable-sync",
                                     "--window-size=1440,1000", "--remote-debugging-address=127.0.0.1",
                                     "--remote-debugging-port=0", "--user-data-dir=" + str(profile), "about:blank"],
                                     env={**env, **SYSTEM_HOME}, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
        try:
            marker = profile / "DevToolsActivePort"
            deadline = time.monotonic() + 12
            while self.proc.poll() is None and time.monotonic() < deadline:
                try:
                    port = int(marker.read_text(encoding="utf-8").splitlines()[0])
                    break
                except (FileNotFoundError, PermissionError, IndexError, ValueError):
                    # Windows 上浏览器创建文件后可能仍持有独占写入锁。
                    time.sleep(0.05)
            else:
                raise RuntimeError("浏览器未提供可读取的调试端口")
            http = HTTPConnection("127.0.0.1", port, timeout=5)
            http.request("GET", "/json/list")
            pages = json.load(http.getresponse())
            http.close()
            url = urlsplit(next(p["webSocketDebuggerUrl"] for p in pages if p["type"] == "page"))
            self.sock = socket.create_connection(("127.0.0.1", port), timeout=15)
            self.stream = self.sock.makefile("rb")
            key = base64.b64encode(os.urandom(16)).decode()
            self.sock.sendall((f"GET {url.path} HTTP/1.1\r\nHost: 127.0.0.1:{port}\r\nUpgrade: websocket\r\n"
                               f"Connection: Upgrade\r\nSec-WebSocket-Key: {key}\r\nSec-WebSocket-Version: 13\r\n\r\n").encode())
            if b" 101 " not in self.stream.readline():
                raise RuntimeError("浏览器调试连接失败")
            while self.stream.readline() not in (b"\r\n", b""):
                pass
            self.call("Runtime.enable")
            self.call("Page.enable")
            self.call("Log.enable")
        except BaseException:
            self.close()
            raise

    def send_frame(self, opcode, data):
        size = len(data)
        if size < 126:
            header = bytes([128 | opcode, 128 | size])
        elif size < 65536:
            header = bytes([128 | opcode, 254]) + struct.pack("!H", size)
        else:
            header = bytes([128 | opcode, 255]) + struct.pack("!Q", size)
        mask = os.urandom(4)
        self.sock.sendall(header + mask + bytes(c ^ mask[i % 4] for i, c in enumerate(data)))

    def receive(self):
        body = bytearray()
        while True:
            flag, size = self.stream.read(2)
            if size == 126:
                size = struct.unpack("!H", self.stream.read(2))[0]
            elif size == 127:
                size = struct.unpack("!Q", self.stream.read(8))[0]
            data = self.stream.read(size)
            if flag & 15 == 9:
                self.send_frame(10, data)
                continue
            if flag & 15 == 8:
                raise ConnectionError("浏览器关闭连接")
            body.extend(data)
            if flag & 128:
                return json.loads(body)

    def call(self, method, **params):
        self.sequence += 1
        self.send_frame(1, json.dumps(dict(id=self.sequence, method=method, params=params)).encode())
        while True:
            msg = self.receive()
            if msg.get("id") == self.sequence:
                if "error" in msg:
                    raise RuntimeError(msg["error"])
                return msg["result"]
            event, args = msg.get("method"), msg.get("params", {})
            if event == "Runtime.exceptionThrown":
                self.errors.append(args["exceptionDetails"])
            elif event == "Log.entryAdded" and args["entry"]["level"] == "error":
                self.errors.append(args["entry"])
            elif event == "Runtime.consoleAPICalled" and args["type"] == "error":
                self.errors.append(args["args"])

    def evaluate(self, expression):
        r = self.call("Runtime.evaluate", expression=expression, returnByValue=True, awaitPromise=True,
                      userGesture=True)
        if "exceptionDetails" in r:
            raise AssertionError(r["exceptionDetails"].get("exception", r["exceptionDetails"]))
        return r["result"].get("value")

    def wait_for(self, expression, seconds=6):
        deadline = time.monotonic() + seconds
        while time.monotonic() < deadline:
            if self.evaluate("Boolean(" + expression + ")"):
                return True
            time.sleep(0.04)
        notice = self.evaluate("document.querySelector('.error-notice')?.textContent || ''")
        raise AssertionError(f"等待条件超时：{expression}；界面提示：{notice}；浏览器错误：{self.errors}")

    def navigate(self, url):
        self.call("Page.navigate", url=url)
        self.wait_for("location.href === " + json.dumps(url) + " && document.readyState === 'complete'")

    def close(self):
        if self.sock and self.stream and self.proc.poll() is None:
            try:
                self.send_frame(1, b'{"id":0,"method":"Browser.close"}')
                self.proc.wait(timeout=4)
            except (OSError, subprocess.TimeoutExpired):
                pass
        if self.stream:
            self.stream.close()
        if self.sock:
            self.sock.close()
        if self.proc.poll() is None:
            self.proc.terminate()
            self.proc.wait(timeout=8)
