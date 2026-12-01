"""操作预览、同卷无覆盖移动、失败回滚与会话撤销。"""

import ctypes
import hashlib
import json
import os
import sys
from collections import deque
from datetime import datetime, timezone
from pathlib import Path
from threading import RLock
from uuid import uuid4

from .analyzer import analyze
from .scanner import content, safe_path, scan, skill_path


class ActionError(ValueError):
    def __init__(self, message, blocked=()):
        super().__init__(message)
        self.blocked = list(blocked)


def rename_directory(source, destination):
    # shutil.move 的跨卷/权限错误回退会复制后递归删除。只允许同卷、目标不存在的重命名。
    if os.name == "nt":
        source.rename(destination)
        return
    libc = ctypes.CDLL(None, use_errno=True)
    src, dst = os.fsencode(source), os.fsencode(destination)
    if sys.platform.startswith("linux") and hasattr(libc, "renameat2"):
        result = libc.renameat2(-100, src, -100, dst, 1)  # RENAME_NOREPLACE
    elif sys.platform == "darwin" and hasattr(libc, "renamex_np"):
        result = libc.renamex_np(src, dst, 4)  # RENAME_EXCL
    else:
        raise OSError("当前系统缺少同卷无覆盖重命名接口")
    if result:
        code = ctypes.get_errno()
        raise OSError(code, os.strerror(code), str(destination))


def preset_ids(preset, skills, settings):
    if preset["mode"] == "explicit":
        ids, names = set(preset.get("skill_ids", [])), set(preset.get("skill_names", []))
        return {s["id"] for s in skills if s["id"] in ids or s["name"] in names}
    if preset["id"] == "enable-all":
        return {s["id"] for s in skills}
    # 同名示例只选加载顺序中的第一份，防止预设重新引入副本。
    primary = {}
    for s in skills:
        primary.setdefault(s["name"].strip().lower(), s)
    hits = {s["id"] for s in primary.values() if s["name"] in preset["demo_skill_names"]}
    if len(hits) >= 2:
        return hits
    if preset["id"] == "minimal-core":
        candidates = analyze([dict(s, enabled=True) for s in primary.values()], settings)["skills"]
        light = [s for s in candidates if not s["is_token_killer"] and not s["conflict_ids"]]
        return {s["id"] for s in sorted(light, key=lambda s: s["meta_chars"])[:6]}
    words = preset["keywords"]
    return {s["id"] for s in primary.values() if
            any(w in " ".join([s["name"], s["description"], *s.get("tags", [])]).lower() for w in words)}


def action_targets(action, state):
    skills = state["skills"]
    kind = action.get("type")
    if kind == "preset":
        preset = next((p for p in state["presets"] if p["id"] == action.get("preset_id")), None)
        if not preset:
            raise ValueError("场景预设不存在")
        chosen = preset_ids(preset, skills, state["settings"])
        return {s["id"]: s["id"] in chosen for s in skills}, "切换至" + preset["name"]
    if kind not in ("toggle", "batch"):
        raise ValueError("未知操作类型")
    ids = [action.get("skill_id")] if kind == "toggle" else action.get("skill_ids")
    if not isinstance(ids, list) or not ids or not all(isinstance(i, str) and i for i in ids):
        raise ValueError("请选择要操作的 Skill")
    target = action.get("target_enabled")
    if type(target) is not bool:
        raise ValueError("target_enabled 必须为布尔值")
    return dict.fromkeys(ids, target), ("启用" if target else "停用") + "所选技能"


def endpoints(root, folder, to_enabled):
    src = skill_path(root, folder, not to_enabled)
    dst = skill_path(root, folder, to_enabled)
    if dst.exists():
        where = "启用目录" if to_enabled else "停用目录 .disabled"
        raise ValueError(where + "中已存在同名文件夹，为避免覆盖已跳过")
    if not src.is_dir():
        raise ValueError("源目录不存在或已改变，请刷新后重试")
    return src, dst


def identity(path):
    info = path.stat()
    return info.st_dev, info.st_ino


class Manager:
    def __init__(self, config):
        self.config = config
        self.lock = RLock()
        self.history = deque(maxlen=20)

    def state(self):
        with self.lock:
            roots, skills = scan(self.config.roots)
            return dict(roots=roots, **analyze(skills, self.config.settings), presets=self.config.presets,
                        settings=dict(self.config.settings),
                        undo_stack=[entry for entry, _ in reversed(self.history)])

    def skill_content(self, sid):
        with self.lock:
            root_id, separator, folder = sid.partition("::")
            root = next((r for r in self.config.roots if r["enabled"] and r["id"] == root_id), None)
            if root and separator:
                for enabled in (True, False):
                    try:
                        location = skill_path(root["path"], folder, enabled)
                    except (ValueError, OSError, RuntimeError):
                        continue
                    if location.is_dir():
                        return content(dict(id=sid, root_path=root["path"], folder_name=folder, enabled=enabled))
            raise KeyError("找不到该 Skill")

    def _endpoints(self, root, folder, target):
        src, dst = endpoints(root, folder, target)
        for row in self.config.roots:
            other = Path(row["path"])
            if other != Path(root) and (other.is_relative_to(src) or other.is_relative_to(dst)):
                raise ValueError("移动会影响另一个已配置根目录，已阻止")
        return src, dst

    def _plan(self, action):
        state = self.state()
        targets, title = action_targets(action, state)
        records = {s["id"]: s for s in state["skills"]}
        operations, disable, enable, blocked = [], [], [], []
        unchanged = 0
        for sid, target in targets.items():
            s = records.get(sid)
            if not s:
                blocked.append(dict(id=sid, name=sid, reason="技能不存在或目录未参与扫描"))
                continue
            try:
                if s["enabled"] == target:
                    opposite = skill_path(s["root_path"], s["folder_name"], not target)
                    if opposite.exists():
                        raise ValueError("启用与停用目录均存在同名文件夹，已阻止覆盖")
                    unchanged += 1
                    continue
                src, dst = self._endpoints(s["root_path"], s["folder_name"], target)
                operations.append(dict(skill_id=sid, root_id=s["root_id"], root=s["root_path"],
                                       folder=s["folder_name"], target=target, identity=identity(src),
                                       from_path=str(src), to_path=str(dst)))
                (enable if target else disable).append(dict(id=sid, name=s["name"], root_label=s["root_label"],
                                                           from_path=str(src), to_path=str(dst),
                                                           meta_chars=s["meta_chars"], est_tokens=s["est_tokens"]))
            except (OSError, ValueError, RuntimeError) as exc:
                blocked.append(dict(id=sid, name=s["name"], reason=str(exc)))
        before = state["budget"]
        after = before if blocked or not operations else analyze(
            [dict(s, enabled=targets.get(s["id"], s["enabled"])) for s in records.values()],
            state["settings"])["budget"]
        stamp = json.dumps([operations, blocked, before["total_used"], state["settings"]], sort_keys=True)
        preview = dict(action_type=action["type"], summary_title=title, will_enable=enable, will_disable=disable,
                       unchanged_count=unchanged, blocked=blocked, can_apply=bool(operations) and not blocked,
                       before_budget=before, after_budget=after, delta_chars=after["total_meta_chars"] - before["total_meta_chars"],
                       delta_tokens=after["total_est_tokens"] - before["total_est_tokens"],
                       preview_id=hashlib.sha256(stamp.encode()).hexdigest())
        return preview, operations

    def preview(self, action):
        with self.lock:
            return self._plan(action)[0]

    def _move(self, op, reverse):
        if not any(r["id"] == op["root_id"] and r["path"] == op["root"] and r["enabled"] for r in self.config.roots):
            raise ValueError("原根目录未参与扫描，无法移动")
        target = not op["target"] if reverse else op["target"]
        src, dst = self._endpoints(op["root"], op["folder"], target)
        if identity(src) != op["identity"]:
            raise ValueError("源目录已被替换，请重新预览")
        if not target:
            safe_path(dst.parent, Path(op["root"])).mkdir(exist_ok=True)
        src, dst = self._endpoints(op["root"], op["folder"], target)
        rename_directory(src, dst)

    def _execute(self, operations, reverse=False):
        completed = []
        for op in operations:
            try:
                self._move(op, reverse)
                completed.append(op)
            except (OSError, ValueError, RuntimeError) as exc:
                failures = []
                for done in reversed(completed):
                    try:
                        self._move(done, not reverse)
                    except (OSError, ValueError, RuntimeError) as rollback:
                        failures.append(f"{done['skill_id']}（{rollback}）")
                result = "此前变更已回滚" if not failures else "以下项目回滚失败：" + "、".join(failures)
                raise ActionError(f"移动失败，{result}。{exc}",
                                  [dict(id=op["skill_id"], name=op["folder"], reason=str(exc))]) from exc

    def apply(self, action):
        with self.lock:
            preview, ops = self._plan(action)
            if preview["blocked"]:
                raise ActionError("本批操作存在阻塞，未执行移动", preview["blocked"])
            if action.get("preview_id", preview["preview_id"]) != preview["preview_id"]:
                raise ActionError("目录或设置已有变化，请重新预览")
            self._execute(ops)
            entry = dict(id=uuid4().hex, timestamp=datetime.now(timezone.utc).isoformat(),
                         label=preview["summary_title"], moved_count=len(ops))
            if ops:
                self.history.append((entry, ops))
            return dict(applied=entry, state=self.state())

    def undo(self):
        with self.lock:
            if not self.history:
                raise ValueError("没有可撤销的操作")
            entry, ops = self.history[-1]
            self._execute(reversed(ops), reverse=True)
            self.history.pop()
            return dict(undone=entry, state=self.state())
