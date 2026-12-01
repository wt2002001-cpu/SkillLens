import os
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from skilllens.config import Configuration
from skilllens.manager import Manager


def directory_link(alias, target):
    try:
        alias.symlink_to(target, target_is_directory=True)
    except OSError:
        if sys.platform != "win32":
            raise
        subprocess.run(["cmd", "/d", "/c", "mklink", "/J", str(alias), str(target)],
                       check=True, capture_output=True)


class IsolatedCase(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.base = Path(temp.name)
        self.root = self.base / "skills"
        self.root.mkdir()
        home = self.base / "home"
        home.mkdir()
        env = patch.dict(os.environ, HOME=str(home), USERPROFILE=str(home),
                         SKILLLENS_CONFIG_DIR=str(self.base / "config"))
        env.start()
        self.addCleanup(env.stop)
        self.config = Configuration([self.root], only_custom=True)
        self.manager = Manager(self.config)
        self.root_id = self.config.roots[0]["id"]

    def fixture(self, name, desc="example", *, disabled=False, root=None):
        root = root or self.root
        folder = (root / ".disabled" if disabled else root) / name
        folder.mkdir(parents=True)
        (folder / "SKILL.md").write_text(f"---\nname: {name}\ndescription: {desc}\n---\n# 使用\n\n样本正文。\n",
                                        encoding="utf-8-sig", newline="\r\n")
        return folder

    def action(self, name, target=False):
        return dict(type="toggle", skill_id=self.root_id + "::" + name, target_enabled=target)
