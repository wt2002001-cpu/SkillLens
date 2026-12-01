import json
import subprocess
import sys
from concurrent.futures import ThreadPoolExecutor
from http.client import HTTPConnection
from threading import Thread
from urllib.parse import urlencode
from unittest.mock import patch

from skilllens.config import Configuration
from skilllens.server import SkillServer
from support import IsolatedCase


class CliTests(IsolatedCase):
    def test_cli_serves_only_explicit_root(self):
        self.fixture("cli-sample")
        proc = subprocess.Popen([sys.executable, "-m", "skilllens", "--only-custom-roots",
                                 "--roots", str(self.root), "--no-browser", "--port", "0"],
                                stdout=subprocess.PIPE, stderr=subprocess.PIPE)
        try:
            first = proc.stdout.readline().decode("ascii").strip()
            self.assertTrue(first.startswith("SkillLens running at http://127.0.0.1:"))
            conn = HTTPConnection("127.0.0.1", int(first.rsplit(":", 1)[1]), timeout=5)
            try:
                conn.request("GET", "/api/state")
                state = json.load(conn.getresponse())
            finally:
                conn.close()
            self.assertEqual([r["path"] for r in state["roots"]], [str(self.root.resolve())])
            self.assertEqual(state["skills"][0]["name"], "cli-sample")
        finally:
            proc.terminate()
            proc.communicate(timeout=10)


class ApiTests(IsolatedCase):
    def test_second_server_cannot_share_listening_port(self):
        with self.assertRaises(OSError):
            with SkillServer(("127.0.0.1", self.server.server_port), self.config):
                self.fail("第二个实例占用了正在使用的端口")

    def setUp(self):
        super().setUp()
        self.fixture("paper")
        self.server = SkillServer(("127.0.0.1", 0), self.config)
        thread = Thread(target=self.server.serve_forever, kwargs={"poll_interval": 0.02})
        thread.start()
        self.addCleanup(self.server.server_close)
        self.addCleanup(thread.join)
        self.addCleanup(self.server.shutdown)

    def request(self, method, path, body=None, status=200, headers=None):
        conn = HTTPConnection("127.0.0.1", self.server.server_port, timeout=5)
        try:
            conn.request(method, path, json.dumps(body).encode() if body is not None else None,
                         {"Content-Type": "application/json", **(headers or {})})
            response = conn.getresponse()
            self.assertEqual(response.getheader("Content-Type"), "application/json; charset=utf-8")
            value = json.load(response)
            self.assertEqual(response.status, status, value)
            return value
        finally:
            conn.close()

    def test_health_state_content_actions(self):
        self.assertEqual(self.request("GET", "/api/health"),
                         dict(ok=True, mode="local", version="0.1.0", platform=sys.platform))
        state = self.request("GET", "/api/state")
        skill = state["skills"][0]
        body = self.request("GET", "/api/skill/content?" + urlencode({"id": skill["id"]}))
        self.assertEqual(body["frontmatter"]["name"], "paper")
        self.assertIn("SKILL.md", body["file_tree"])
        action = self.action("paper")
        preview = self.request("POST", "/api/actions/preview", action)
        self.assertEqual(preview["delta_chars"], -skill["meta_chars"])
        self.assertFalse((self.root / ".disabled").exists())
        result = self.request("POST", "/api/actions/apply", {**action, "preview_id": preview["preview_id"]})
        self.assertEqual(result["state"]["budget"], preview["after_budget"])
        self.assertTrue((self.root / ".disabled" / "paper" / "SKILL.md").is_file())
        after = self.request("POST", "/api/actions/undo")["state"]
        self.assertEqual(after["budget"], state["budget"])
        self.request("POST", "/api/actions/undo", status=400)

    def test_roots_settings_presets_persist(self):
        path = self.base / "future"
        state = self.request("POST", "/api/roots", dict(action="add", path=str(path), label="待创建"))
        root = state["roots"][-1]
        self.assertFalse(root["exists"])
        toggled = self.request("POST", "/api/roots", dict(action="toggle", id=root["id"]))
        self.assertFalse(toggled["roots"][-1]["enabled"])
        self.assertFalse(path.exists())
        self.request("POST", "/api/roots", dict(action="remove", id=root["id"]))
        self.request("POST", "/api/settings", {"budget_unit": "tokens", "budget_limit_tokens": 980})
        preset = dict(name="独立工作", skill_ids=[self.root_id + "::paper"], description="一项技能")
        saved = self.request("POST", "/api/presets", preset)["presets"][-1]
        self.request("POST", "/api/presets", {**saved, "name": "新名称"})
        reread = Configuration([self.root], only_custom=True)
        self.assertEqual(reread.settings["budget_limit_tokens"], 980)
        self.assertEqual(reread.custom_presets[0]["name"], "新名称")
        self.assertNotIn(b"\r\n", self.config.file.read_bytes())
        self.assertEqual(len(self.request("DELETE", "/api/presets/" + saved["id"])["presets"]), 5)
        self.assertTrue((self.root / "paper").is_dir())

    def test_invalid_arguments_and_foreign_origin(self):
        self.request("GET", "/api/skill/content?id=unknown", status=404)
        self.request("GET", "/api/missing", status=404)
        self.request("POST", "/api/settings", {"budget_limit_chars": -1}, 400)
        self.request("POST", "/api/settings", {"budget_limit_tokens": True}, 400)
        self.request("POST", "/api/roots", {"action": "add", "path": ""}, 400)
        self.request("DELETE", "/api/presets/enable-all", status=400)
        self.request("POST", "/api/actions/apply", self.action("../../elsewhere"), 409)
        self.request("POST", "/api/settings", {}, 403, {"Origin": "https://example.invalid"})
        self.request("GET", "/api/state", status=403, headers={"Host": "example.invalid"})
        self.assertFalse(self.config.file.exists())

    def test_concurrent_apply_rechecks_preview(self):
        act = self.action("paper")
        p = self.request("POST", "/api/actions/preview", act)
        data = json.dumps({**act, "preview_id": p["preview_id"]})
        def submit(_):
            conn = HTTPConnection("127.0.0.1", self.server.server_port, timeout=5)
            try:
                conn.request("POST", "/api/actions/apply", data, {"Content-Type": "application/json"})
                response = conn.getresponse()
                response.read()
                return response.status
            finally:
                conn.close()
        with ThreadPoolExecutor(2) as pool:
            self.assertEqual(sorted(pool.map(submit, range(2))), [200, 409])
        self.assertEqual(len(self.server.manager.history), 1)

    def test_failed_config_write_restores_state(self):
        with patch.object(self.config, "save", side_effect=PermissionError("只读")):
            self.request("POST", "/api/settings", {"budget_limit_chars": 8}, 409)
        self.assertEqual(self.request("GET", "/api/state")["settings"]["budget_limit_chars"], 32000)
