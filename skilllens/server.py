"""本机 JSON API 与 docs/ 静态资源共用同一服务。"""

import json
import re
import socket
import sys
from copy import deepcopy
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from urllib.parse import parse_qs, unquote, urlsplit
from uuid import uuid4

from . import __version__
from .config import builtin_presets, root_config, validate_settings
from .manager import ActionError, Manager
from .scanner import safe_path


DOCS = Path(__file__).resolve().parents[1] / "docs"
TYPES = {".html": "text/html; charset=utf-8", ".css": "text/css; charset=utf-8",
         ".js": "text/javascript; charset=utf-8", ".svg": "image/svg+xml", ".png": "image/png"}


def required_text(data, key):
    value = data.get(key)
    if not isinstance(value, str) or not value.strip():
        raise ValueError(f"{key} 应为非空文本")
    return value.strip()


def edit_roots(config, data):
    action = data.get("action")
    if action == "add":
        value = required_text(data, "path")
        if not Path(value).expanduser().is_absolute():
            raise ValueError("请输入绝对目录路径或以 ~/ 开头的路径")
        label = data.get("label", "")
        if not isinstance(label, str):
            raise ValueError("目录名称应为文本")
        root = root_config(value, label.strip())
        path = Path(root["path"])
        if path.exists() and not path.is_dir():
            raise ValueError("此路径指向文件，请选择目录")
        if any(Path(r["path"]) == path for r in config.roots):
            raise ValueError("该目录已添加")
        config.roots.append(root)
        config.session_root_ids.add(root["id"])
        return
    if action not in ("remove", "toggle"):
        raise ValueError("未知的目录操作")
    root = next((r for r in config.roots if r["id"] == data.get("id")), None)
    if not root:
        raise KeyError("目录不存在")
    if action == "remove":
        config.roots.remove(root)
    else:
        root["enabled"] = not root["enabled"]


def edit_presets(config, data, deleting=False):
    pid = data.get("id") if "id" in data else "custom-" + uuid4().hex[:12]
    if not isinstance(pid, str) or not re.fullmatch(r"[a-zA-Z0-9_-]{1,100}", pid):
        raise ValueError("预设 ID 无效")
    if any(p["id"] == pid for p in builtin_presets()):
        raise ValueError("内置预设受保护")
    current = next((p for p in config.custom_presets if p["id"] == pid), None)
    if deleting:
        if not current:
            raise KeyError("自定义预设不存在")
        config.custom_presets.remove(current)
        return
    name = required_text(data, "name")
    preset = dict(id=pid, mode="explicit", name=name)
    for key in ("skill_names", "skill_ids"):
        values = data.get(key, [])
        if not isinstance(values, list) or not all(isinstance(v, str) and v for v in values):
            raise ValueError("预设中的技能清单格式无效")
        preset[key] = list(dict.fromkeys(values))
    for key, default in (("description", ""), ("icon", "layers")):
        value = data.get(key, default)
        if not isinstance(value, str):
            raise ValueError("预设说明和图标应为文本")
        preset[key] = value
    if current is None:
        config.custom_presets.append(preset)
    else:
        current.update(preset)


class SkillServer(ThreadingHTTPServer):
    daemon_threads = True

    def server_bind(self):
        if sys.platform == "win32":
            # Windows 的 SO_REUSEADDR 会允许多个进程同时监听同一地址。
            self.allow_reuse_address = False
            self.socket.setsockopt(socket.SOL_SOCKET, socket.SO_EXCLUSIVEADDRUSE, 1)
        super().server_bind()

    def __init__(self, address, config):
        self.manager = Manager(config)
        super().__init__(address, Handler)


class Handler(BaseHTTPRequestHandler):
    server_version = "SkillLens/" + __version__

    def send_bytes(self, code, mime, body):
        self.send_response(code)
        self.send_header("Content-Type", mime)
        self.send_header("Content-Length", str(len(body)))
        self.send_header("X-Content-Type-Options", "nosniff")
        self.send_header("Cache-Control", "no-store" if mime.startswith("application/json") else "no-cache")
        self.end_headers()
        if self.command != "HEAD":
            self.wfile.write(body)

    def json(self, value, code=200):
        self.send_bytes(code, "application/json; charset=utf-8", json.dumps(value, ensure_ascii=False).encode())

    def read_json(self):
        length = int(self.headers.get("Content-Length", "0"))
        if length < 0 or length > 1024 * 1024:
            raise ValueError("请求体长度无效或超出 1 MiB")
        if length == 0:
            return {}
        if self.headers.get_content_type() != "application/json":
            raise ValueError("请求必须使用 application/json")
        data = json.loads(self.rfile.read(length).decode("utf-8-sig"))
        if not isinstance(data, dict):
            raise ValueError("请求体必须为 JSON 对象")
        return data

    def static(self, path):
        if self.command not in ("GET", "HEAD"):
            self.json({"error": "此资源不支持该方法"}, 405)
            return
        relative = unquote(path).removeprefix("/") or "index.html"
        target = safe_path(DOCS / relative, DOCS)
        mime = TYPES.get(target.suffix.lower())
        if not mime or not target.is_file():
            raise FileNotFoundError
        self.send_bytes(200, mime, target.read_bytes())

    def dispatch(self):
        url = urlsplit(self.path)
        if not url.path.startswith("/api/"):
            self.static(url.path)
            return
        host = self.headers.get("Host", "")
        origin = self.headers.get("Origin")
        bound = self.server.server_address[0]
        allowed = {"localhost", "127.0.0.1", "::1", bound}
        if ((bound != "0.0.0.0" and urlsplit("//" + host).hostname not in allowed)
                or (origin and origin != "http://" + host) or self.headers.get("Sec-Fetch-Site") == "cross-site"):
            self.json({"error": "仅接受本地服务同源请求"}, 403)
            return
        method = self.command
        path = url.path
        m = self.server.manager
        if method == "GET":
            if path == "/api/health":
                self.json(dict(ok=True, mode="local", version=__version__, platform=sys.platform))
            elif path == "/api/state":
                self.json(m.state())
            elif path == "/api/skill/content":
                self.json(m.skill_content(parse_qs(url.query).get("id", [""])[0]))
            else:
                self.json({"error": "接口不存在"}, 404)
            return
        data = self.read_json() if method == "POST" else {}
        with m.lock:
            if method == "POST" and path == "/api/actions/preview":
                result = m.preview(data)
            elif method == "POST" and path == "/api/actions/apply":
                result = m.apply(data)
            elif method == "POST" and path == "/api/actions/undo":
                result = m.undo()
            elif ((method == "POST" and path in ("/api/roots", "/api/presets", "/api/settings")) or
                  (method == "DELETE" and path.startswith("/api/presets/"))):
                cfg = m.config
                previous = deepcopy((cfg.roots, cfg.settings, cfg.custom_presets, cfg.session_root_ids))
                try:
                    if method == "DELETE":
                        edit_presets(cfg, {"id": unquote(path[len("/api/presets/"):])}, deleting=True)
                    elif path == "/api/settings":
                        cfg.settings = validate_settings(cfg.settings, data)
                    elif path == "/api/roots":
                        edit_roots(cfg, data)
                    else:
                        edit_presets(cfg, data)
                    cfg.save()
                except Exception:
                    cfg.roots, cfg.settings, cfg.custom_presets, cfg.session_root_ids = previous
                    raise
                result = m.state()
            else:
                self.json({"error": "接口不存在或方法不正确"}, 404)
                return
        self.json(result)

    def handle_request(self):
        try:
            self.dispatch()
        except ActionError as exc:
            self.json(dict(error=str(exc), blocked=exc.blocked), 409)
        except (KeyError, FileNotFoundError):
            self.json({"error": "找不到请求的资源"}, 404)
        except (ValueError, RuntimeError) as exc:
            self.json({"error": str(exc)}, 400)
        except OSError as exc:
            self.json({"error": f"文件系统操作失败：{exc}"}, 409)

    do_GET = do_POST = do_DELETE = do_HEAD = handle_request
