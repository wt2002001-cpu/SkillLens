import json
from threading import Thread

from browser import Browser, executable
from skilllens.analyzer import analyze
from skilllens.config import builtin_presets
from skilllens.manager import preset_ids
from skilllens.server import SkillServer
from support import IsolatedCase


class BrowserParityTests(IsolatedCase):
    def test_demo_and_unicode_match_python(self):
        exe = executable()
        if not exe:
            self.skipTest("未安装 Chromium 浏览器，可通过 SKILLLENS_TEST_BROWSER 指定")
        server = SkillServer(("127.0.0.1", 0), self.config)
        thread = Thread(target=server.serve_forever, kwargs={"poll_interval": 0.02})
        thread.start()
        self.addCleanup(server.server_close)
        self.addCleanup(thread.join)
        self.addCleanup(server.shutdown)
        browser = Browser(exe, self.base / "profile")
        self.addCleanup(browser.close)
        browser.navigate(f"http://127.0.0.1:{server.server_port}/?mode=demo")
        browser.wait_for("document.querySelectorAll('.kpi').length === 4")
        ready = browser.evaluate("performance.getEntriesByName('skilllens-ready')[0].startTime")
        print(f"\nDemo interactive: {ready:.0f} ms")
        self.assertLess(ready, 3000)
        browser.evaluate("""(async () => {
          window.engine = await import('/js/analyzer.js');
          window.demo = await import('/js/demo-data.js');
        })()""")
        records = browser.evaluate("demo.demoRecords")
        self.assertEqual(browser.evaluate("demo.demoPresets"), builtin_presets())
        mixed = [{**records[i], "folder_name": folder, "name": name, "description": desc, "enabled": True}
                 for i, (folder, name, desc) in enumerate([
                     ("a", "SAMPLE", "中文词组 manuscript-polish A1!🙂"),
                     ("A", " sample ", "引用校验 bibliography"), ("𐀀", "图表", "中文词组 manuscript-polish"),
                     ("\ue000", "charts", "中文词组 manuscript-polish"), ("b", "空白", "\u0085\t\u3000")])]
        for rows, settings in [(records, {}), (records, {"budget_unit": "tokens", "budget_limit_tokens": 900}),
                               (mixed, {"budget_limit_chars": 70}), ([], {})]:
            with self.subTest(size=len(rows), settings=settings):
                expected = analyze(rows, settings)
                expr = "engine.analyze(" + json.dumps(rows) + "," + json.dumps(settings) + ")"
                actual = browser.evaluate(expr)
                self.assertEqual(actual["budget"], expected["budget"])
                self.assertEqual(actual["conflicts"], expected["conflicts"])
                self.assertEqual(actual["skills"], expected["skills"])
        demo_settings = browser.evaluate('demo.demoSettings')
        initial = analyze(records, demo_settings)
        b, c = initial["budget"], initial["conflicts"]
        summary = (b["total_meta_chars"], b["total_est_tokens"], b["enabled_count"], b["token_killer_count"],
                   b["truncated_count"], len(c["exact_duplicates"]), len(c["overlap_groups"]))
        print("\nDemo (chars, tokens, enabled, killers, risks, duplicates, overlaps):", summary)
        print("Overlap members:", [g["skill_names"] for g in c["overlap_groups"]])
        self.assertEqual(len(records), 28)
        self.assertEqual((b["enabled_count"], b["disabled_count"]), (24, 4))
        self.assertTrue(16400 <= b["total_used"] <= 17400, summary)
        self.assertEqual(b["truncated_count"], 3, summary)
        self.assertEqual((b["token_killer_count"], len(c["exact_duplicates"]), len(c["overlap_groups"])), (3, 1, 3))
        for preset, count in zip(builtin_presets(), (7, 6, 6, 5, 28)):
            ids = preset_ids(preset, initial["skills"], self.config.settings)
            result = analyze([{**s, "enabled": s["id"] in ids} for s in records], demo_settings)
            self.assertEqual(len(ids), count)
            if count != 28:
                self.assertEqual(result["conflicts"]["total_conflict_groups"], 0, preset["id"])
            if preset["id"] in ("research-writing", "minimal-core"):
                print(preset["id"], result["budget"]["usage_percent"])
                self.assertEqual(result["budget"]["status"], "healthy")
            if preset["id"] == "research-writing":
                self.assertTrue(32 <= result["budget"]["usage_percent"] <= 42)
        for pid, count in (("research-writing", 7), ("minimal-core", 5)):
            browser.evaluate(f"""document.querySelector('[data-action="preset"][data-id="{pid}"]').click()""")
            browser.wait_for("document.querySelector('#dialog').open")
            browser.evaluate("""document.querySelector('[data-action="apply"]').click()""")
            browser.wait_for("!document.querySelector('#dialog').open")
            self.assertEqual(browser.evaluate("document.querySelector('.kpi-number').innerText.split('/')[0].trim()"), str(count))
            self.assertEqual(browser.evaluate("document.querySelector('[data-action=conflicts] .kpi-number').innerText"), "0")
            browser.evaluate("document.querySelector('#undo').click()")
            browser.wait_for("document.querySelector('#undo').disabled")
        self.assertEqual(browser.errors, [])
