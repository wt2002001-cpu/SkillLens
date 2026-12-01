import json
import os
import re
import shutil
import subprocess
import sys
from pathlib import Path

from browser import Browser, executable
from skilllens.parser import parse_markdown
from skilllens.server import DOCS
from support import IsolatedCase


class BrowserWorkflowTests(IsolatedCase):
    def setUp(self):
        super().setUp()
        exe = executable()
        if not exe:
            self.skipTest("浏览器验收需要 Chrome、Edge 或 Chromium")
        self.ui = Browser(exe, self.base / "profile")
        self.addCleanup(self.ui.close)
        self.fixed_ports = os.environ.get("SKILLLENS_TEST_FIXED_PORTS") == "1"

    def start_service(self, static=False):
        port = (8799 if static else 8766) if self.fixed_ports else 0
        if static:
            # 复制到项目子路径，连同相对资源地址验证 Pages 项目站点。
            public = self.base / "public"
            shutil.copytree(DOCS, public / "SkillLens")
            args = ["http.server", "--bind", "127.0.0.1", "-d", str(public), str(port)]
        else:
            args = ["skilllens", "--roots", str(self.root), "--only-custom-roots", "--no-browser", "--port", str(port)]
        process = subprocess.Popen([sys.executable, "-u", "-m", *args], stdout=subprocess.PIPE,
                                   stderr=subprocess.DEVNULL)
        def stop():
            if process.poll() is None:
                process.terminate()
            process.communicate(timeout=10)
        self.addCleanup(stop)
        line = process.stdout.readline().decode("ascii", errors="replace")
        match = re.search(r"(?:port |127\.0\.0\.1:)(\d+)", line)
        self.assertIsNotNone(match, "测试服务启动失败：" + line)
        suffix = "/SkillLens/" if static else "/"
        url = "http://127.0.0.1:" + match[1] + suffix
        self.ui.navigate(url)
        self.wait("document.querySelector('#main h1')")
        return url, stop

    def wait(self, expression):
        return self.ui.wait_for(expression)

    def click(self, selector):
        el = "document.querySelector(" + json.dumps(selector) + ")"
        self.wait(el + " && !" + el + ".disabled")
        self.ui.evaluate(el + ".click()")

    def action(self, action, sid=None):
        selector = '[data-action="' + action + '"]'
        if sid is not None:
            selector += '[data-id=' + json.dumps(sid) + ']'
        self.click(selector)

    def fill(self, selector, value, event="input"):
        self.ui.evaluate("(() => {const el=document.querySelector(" + json.dumps(selector) +
                         "); el.value=" + json.dumps(value) + "; el.dispatchEvent(new Event(" +
                         json.dumps(event) + ",{bubbles:true}));})()")

    def closed(self):
        self.wait("!document.querySelector('#dialog').open")

    def test_static_dashboard_skills_conflicts_and_state(self):
        url, _ = self.start_service(static=True)
        self.assertEqual(self.ui.evaluate("document.querySelector('#mode-label').innerText"), "在线 Demo")
        ready = self.ui.evaluate("performance.getEntriesByName('skilllens-ready')[0].startTime")
        self.assertLess(ready, 3000)
        print(f"\nStatic Pages subpath interactive: {ready:.0f} ms")
        self.action("theme")
        theme = self.ui.evaluate("document.documentElement.dataset.theme")
        self.ui.navigate(url)
        self.wait("document.querySelector('.kpi')")
        self.assertEqual(self.ui.evaluate("document.documentElement.dataset.theme"), theme)
        self.action("unit", "tokens")
        self.action("limit", "8000")
        self.fill("#budget-slider", "7100", "change")
        self.wait("document.querySelector('#slider-value').textContent === '7,100'")
        self.action("settings")
        self.fill('#settings-form [name="token_killer_tokens"]', "185")
        self.click('#settings-form [type=submit]')
        self.closed()
        self.action("killers")
        self.wait("document.querySelectorAll('.skill-check').length === 3")
        self.fill("#status-filter", "all", "change")
        self.fill("#sort-filter", "name", "change")
        self.fill("#search", "git-commit-helper")
        self.wait("document.querySelectorAll('.skill-check').length === 1")
        self.click(".name-link")
        self.wait("document.querySelector('#dialog.drawer[open]')")
        # 验证复制的确是完整原文，使用测试剪贴板避免改变系统剪贴板。
        self.ui.evaluate("Object.defineProperty(navigator,'clipboard',{configurable:true,value:{writeText:async t=>window.testCopy=t}})")
        self.action("copy")
        self.assertTrue(self.ui.evaluate("window.testCopy.startsWith('---') && window.testCopy.includes('## 步骤')"))
        self.action("close")
        self.click("#select-all")
        self.action("batch-off")
        self.wait("document.querySelector('#dialog.preview[open] .to-path')")
        self.assertIn("/.disabled/", self.ui.evaluate("document.querySelector('.to-path').innerText"))
        self.action("close")
        self.wait("document.querySelector('.switch').getAttribute('aria-checked')==='true'")
        self.action("batch-off")
        self.action("apply")
        self.closed()
        self.wait("document.querySelector('.switch').getAttribute('aria-checked')==='false'")
        self.click("#select-all")
        self.action("batch-on")
        self.action("apply")
        self.closed()
        self.click('#navigation [href="#conflicts"]')
        self.wait("document.querySelectorAll('.conflict-card').length === 4")
        self.action("dedupe")
        self.action("apply")
        self.closed()
        self.wait("document.querySelectorAll('.conflict-card').length === 3")
        self.click('.conflict-card [data-action="toggle"]')
        self.action("apply")
        self.closed()
        self.wait("document.querySelectorAll('.conflict-card').length === 2")
        self.action("undo")
        self.wait("document.querySelectorAll('.conflict-card').length === 3")
        self.ui.navigate(url + "#conflicts")
        self.wait("document.querySelectorAll('.conflict-card').length === 3")
        self.assertTrue(self.ui.evaluate("Number(document.querySelector('#undo small').textContent)>0"))
        self.action("reset")
        self.action("confirm-reset")
        self.closed()
        self.wait("document.querySelector('#undo').disabled && document.querySelectorAll('.kpi').length===4")
        self.assertEqual(self.ui.evaluate("document.querySelector('.budget-values strong').innerText"), "16,590")
        self.assertFalse(self.config.file.exists())
        self.assertEqual(list(self.root.iterdir()), [])
        self.assertEqual(self.ui.errors, [])

    def test_static_presets_directories_and_mobile(self):
        self.start_service(static=True)
        self.click('#navigation [href="#presets"]')
        self.wait("document.querySelectorAll('.preset-card').length===5")
        self.action("new-preset")
        self.fill('[name="name"]', "My selection")
        self.fill('[name="description"]', "First version")
        self.action("import-enabled")
        self.assertEqual(self.ui.evaluate("document.querySelectorAll('#preset-form :checked').length"), 24)
        self.click('#preset-form [type="submit"]')
        self.closed()
        self.action("edit-preset")
        self.fill('[name="name"]', "Edited selection")
        self.click('#preset-form [name="skill"]:checked')
        self.click('#preset-form [type="submit"]')
        self.closed()
        self.assertIn("Edited selection", self.ui.evaluate("document.querySelector('main').innerText"))
        self.action("delete-preset")
        self.action("confirm-delete")
        self.closed()
        self.action("preset", "minimal-core")
        self.action("apply")
        self.closed()
        self.click('#navigation [href="#conflicts"]')
        self.wait("document.querySelector('.empty h3')?.innerText.includes('零冲突')")
        self.click('#navigation [href="#skills"]')
        self.action("roots")
        self.fill('#root-form [name="path"]', "/sample/new-root")
        self.fill('#root-form [name="label"]', "Virtual")
        self.click('#root-form [type="submit"]')
        self.wait("document.querySelector('.roots-list').innerText.includes('Virtual')")
        self.click('.roots-list>div:last-child [data-action="root-toggle"]')
        self.wait("document.querySelector('.roots-list>div:last-child .switch').getAttribute('aria-checked')==='false'")
        self.click('.roots-list>div:last-child [data-action="root-remove"]')
        self.action("confirm-root-remove")
        self.wait("document.querySelectorAll('.roots-list>div').length===4")
        self.action("close")
        self.ui.call("Emulation.setDeviceMetricsOverride",width=390,height=844,deviceScaleFactor=1,mobile=True)
        for tab in ("dashboard", "skills", "conflicts", "presets"):
            self.click('#navigation [href="#' + tab + '"]')
            self.wait("location.hash==='#" + tab + "'")
            self.assertTrue(self.ui.evaluate("document.documentElement.scrollWidth <= innerWidth"), tab)
        raw = self.ui.evaluate("""(async () => {const d=await import('./js/demo-data.js');
          return d.demoRecords.map(s=>[s.name,s.description,d.demoContent(s).raw_markdown]);})()""")
        for name, description, markdown in raw:
            parsed = parse_markdown(markdown, name)
            self.assertEqual((parsed["name"], parsed["description"]), (name, description))
            self.assertIn("## 步骤", parsed["body_markdown"])
        self.assertEqual(self.ui.errors, [])

    def test_local_cli_move_undo_persistence_and_demo_switch(self):
        folder = self.fixture("paper-notes", "prepare a paper")
        self.fixture("archive", disabled=True)
        payload = bytes(range(256))
        (folder / "asset.bin").write_bytes(payload)
        references = folder / "references"
        references.mkdir()
        for i in range(501):
            (references / str(i)).touch()
        original = (folder / "SKILL.md").read_bytes()
        _, stop = self.start_service()
        self.assertEqual(self.ui.evaluate("document.querySelector('#mode-label').innerText"), "本地模式")
        self.action("inspect", self.root_id + "::paper-notes")
        self.wait("document.querySelector('.tree')?.textContent.includes('其余 4 项已省略')")
        self.assertIn("503 个文件", self.ui.evaluate("document.querySelector('.inspector').innerText"))
        self.action("close")
        self.action("switch-mode")
        self.wait("document.querySelector('#mode-label')?.innerText==='在线 Demo'")
        self.action("switch-mode")
        self.wait("document.querySelector('#mode-label')?.innerText==='本地模式'")
        self.action("settings")
        self.fill('#settings-form [name="budget_limit_chars"]', "8100")
        self.click('#settings-form [type="submit"]')
        self.closed()
        self.action("toggle", self.root_id + "::paper-notes")
        self.wait("document.querySelector('#dialog.preview[open]')")
        self.assertTrue(folder.is_dir())
        self.assertFalse((self.root / ".disabled" / "paper-notes").exists())
        change = len("paper-notes") + len("prepare a paper") + 16
        self.assertEqual(self.ui.evaluate("[...document.querySelectorAll('.diff-summary strong')].map(n=>n.innerText)"),
                         [f"{change} 字符", "0 字符"])
        self.action("apply")
        self.closed()
        self.assertFalse(folder.exists())
        self.assertEqual((self.root / ".disabled" / "paper-notes" / "asset.bin").read_bytes(), payload)
        self.action("undo")
        self.wait("document.querySelector('#undo').disabled")
        self.assertEqual((folder / "asset.bin").read_bytes(), payload)
        self.assertEqual((folder / "SKILL.md").read_bytes(), original)
        stop()
        self.start_service()
        self.wait("document.querySelector('.budget-values')?.innerText.includes('8,100')")
        self.assertTrue(self.config.file.is_file())
        self.assertEqual(self.ui.errors, [])
