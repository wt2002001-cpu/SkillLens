from unittest.mock import patch

from skilllens import manager
from skilllens.manager import ActionError
from skilllens.scanner import _ensure_within_root, skill_path
from support import IsolatedCase, directory_link


class FileManagementTests(IsolatedCase):
    def test_scan_and_read_without_writes(self):
        folder = self.fixture("active", "中文")
        self.fixture("asleep", disabled=True)
        (folder / "scripts").mkdir()
        (folder / "scripts" / "job.txt").write_bytes(b"sample")
        state = self.manager.state()
        self.assertEqual(state["budget"]["enabled_count"], 1)
        s = state["skills"][0]
        self.assertIsNone(s["file_count"])
        self.assertIsNone(s["total_bytes"])
        detail = self.manager.skill_content(s["id"])
        self.assertEqual(detail["file_count"], 2)
        self.assertTrue(s["has_scripts"])
        self.assertEqual(detail["total_bytes"], (folder / "SKILL.md").stat().st_size + 6)
        self.assertIn("scripts/job.txt", self.manager.skill_content(s["id"])["file_tree"])
        self.assertFalse(self.config.file.exists())

    def test_round_trip_and_dry_run(self):
        folder = self.fixture("notes")
        (folder / "binary.dat").write_bytes(bytes(range(256)))
        act = self.action("notes")
        before = {p.name: p.read_bytes() for p in folder.iterdir()}
        p = self.manager.preview(act)
        self.assertFalse((self.root / ".disabled").exists())
        self.assertEqual(p["after_budget"]["enabled_count"], 0)
        result = self.manager.apply(dict(act, preview_id=p["preview_id"]))
        self.assertFalse(folder.exists())
        self.assertEqual(result["state"]["skills"][0]["id"], act["skill_id"])
        self.assertTrue((self.root / ".disabled" / "notes").is_dir())
        self.manager.apply(self.action("notes", True))
        self.assertEqual(before, {p.name: p.read_bytes() for p in folder.iterdir()})

    def test_traversal_and_same_name_blocked(self):
        for path in [self.root, self.root / ".." / "other"]:
            with self.assertRaises(ValueError):
                _ensure_within_root(path, self.root)
        for folder in ["../outside", ".disabled", ".", "a/b", "a\\b"]:
            with self.assertRaises(ValueError):
                skill_path(self.root, folder, True)
        self.fixture("a")
        self.fixture("a", disabled=True)
        for target in (False, True):
            p = self.manager.preview(self.action("a", target))
            self.assertFalse(p["can_apply"])
            self.assertIn("同名", p["blocked"][0]["reason"])
            with self.assertRaises(ActionError):
                self.manager.apply(self.action("a", target))
        self.assertTrue(self.manager.preview(self.action("../x"))["blocked"])

    def test_preset_and_undo(self):
        self.fixture("polish-paper", disabled=True)
        self.fixture("other")
        self.fixture("origami")
        before = self.manager.state()["skills"]
        act = dict(type="preset", preset_id="research-writing")
        p = self.manager.preview(act)
        self.assertEqual((len(p["will_disable"]), len(p["will_enable"])), (2, 1))
        result = self.manager.apply(act)
        self.assertEqual(result["applied"]["moved_count"], 3)
        restored = self.manager.undo()["state"]
        self.assertEqual(restored["undo_stack"], [])
        self.assertEqual([(s["id"], s["enabled"]) for s in restored["skills"]],
                         [(s["id"], s["enabled"]) for s in before])

    def test_failure_rolls_back_without_overwrite(self):
        a, b = self.fixture("a"), self.fixture("b")
        original = manager.rename_directory
        def locked(src, dst):
            if src == b:
                raise PermissionError("目录被占用")
            original(src, dst)
        act = dict(type="batch", skill_ids=[self.root_id + "::a", self.root_id + "::b"], target_enabled=False)
        with patch.object(manager, "rename_directory", side_effect=locked):
            with self.assertRaisesRegex(ActionError, "已回滚"):
                self.manager.apply(act)
        self.assertTrue(a.is_dir() and b.is_dir())
        self.assertFalse(self.manager.history)
        self.manager.apply(act)
        a.mkdir()
        with self.assertRaises(ActionError):
            self.manager.undo()
        self.assertTrue((self.root / ".disabled" / "b").is_dir())
        self.assertEqual(len(self.manager.history), 1)

    def test_changed_preview_and_missing_manifest(self):
        (self.root / "empty").mkdir()
        s = self.manager.state()["skills"][0]
        self.assertFalse(s["valid"])
        self.assertEqual(self.manager.skill_content(s["id"])["raw_markdown"], "")
        act = self.action("empty")
        p = self.manager.preview(act)
        self.config.settings["budget_limit_chars"] += 1
        with self.assertRaisesRegex(ActionError, "重新预览"):
            self.manager.apply(dict(act, preview_id=p["preview_id"]))

    def test_nested_configured_root_cannot_be_moved(self):
        from skilllens.config import root_config
        nested = self.root / "collection" / "inner"
        nested.mkdir(parents=True)
        self.config.roots.append(root_config(nested))
        act = self.action("collection")
        self.assertIn("根目录", self.manager.preview(act)["blocked"][0]["reason"])
        with self.assertRaises(ActionError):
            self.manager.apply(act)
        self.assertTrue(nested.is_dir())

    def test_external_link_is_never_opened_or_moved(self):
        other = self.base / "outside"
        other.mkdir()
        (other / "SKILL.md").write_text("external sentinel", encoding="utf-8")
        alias = self.root / "alias"
        directory_link(alias, other)
        self.assertFalse(self.manager.state()["skills"])
        self.assertFalse(self.manager.preview(self.action("alias"))["can_apply"])
        with self.assertRaises(KeyError):
            self.manager.skill_content(self.root_id + "::alias")

    def test_disabled_directory_changed_after_preview_is_blocked(self):
        source = self.fixture("keep")
        action = self.action("keep")
        preview = self.manager.preview(action)
        outside = self.base / "unrelated"
        outside.mkdir()
        directory_link(self.root / ".disabled", outside)
        self.assertFalse(self.manager.preview(action)["can_apply"])
        with self.assertRaises(ActionError):
            self.manager.apply({**action, "preview_id": preview["preview_id"]})
        self.assertTrue(source.is_dir())
        self.assertEqual(list(outside.iterdir()), [])

    def test_large_tree_only_walked_on_demand(self):
        from skilllens import scanner
        folder = self.fixture("large")
        assets = folder / "references"
        assets.mkdir()
        for i in range(520):
            (assets / str(i)).write_bytes(b"x")
        with patch.object(scanner, "inventory", side_effect=AssertionError("unexpected walk")):
            record = scanner.scan(self.config.roots)[1][0]
        detail = scanner.content(record)
        self.assertEqual(len(detail["file_tree"]), 500)
        self.assertEqual(detail["omitted_entries"], 22)
        self.assertTrue(detail["tree_truncated"])
        self.assertEqual(detail["file_count"], 521)
        limited = scanner.inventory(folder, self.root, max_entries=5, max_walk=15)
        self.assertTrue(limited["walk_limited"])
        self.assertLessEqual(limited["file_count"], 15)

    def test_manifest_cache_and_invalidation(self):
        import os
        from skilllens import scanner
        manifest = self.fixture("cached") / "SKILL.md"
        with patch.object(scanner, "parse_markdown", wraps=scanner.parse_markdown) as parser:
            scanner.scan(self.config.roots)
            scanner.scan(self.config.roots)
            self.assertEqual(parser.call_count, 1)
            info = manifest.stat()
            os.utime(manifest, ns=(info.st_atime_ns, info.st_mtime_ns + 2000000000))
            scanner.scan(self.config.roots)
            self.assertEqual(parser.call_count, 2)
            manifest.write_text("---\nname: updated\ndescription: new\n---", encoding="utf-8")
            self.assertEqual(scanner.scan(self.config.roots)[1][0]["name"], "updated")
            self.assertEqual(parser.call_count, 3)

    def test_scan_220_skills_reuses_manifest_summaries(self):
        from time import perf_counter
        from skilllens import scanner
        for i in range(220):
            self.fixture(f"sample-{i}")
        start = perf_counter()
        cold = scanner.scan(self.config.roots)
        middle = perf_counter()
        with patch.object(scanner, "parse_markdown", side_effect=AssertionError("unexpected parse")):
            warm = scanner.scan(self.config.roots)
        end = perf_counter()
        self.assertEqual(len(cold[1]), 220)
        self.assertEqual(cold, warm)
        print(f"\n220 skills: cold {(middle-start)*1000:.0f} ms, warm {(end-middle)*1000:.0f} ms")
