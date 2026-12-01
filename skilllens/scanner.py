"""在已配置根内扫描。链接与 Windows 重解析点不作为技能或其内容跟随。"""

import os
import stat
from functools import lru_cache
from datetime import datetime, timezone
from pathlib import Path

from .analyzer import metadata
from .parser import parse_markdown


def _ensure_within_root(target, root):
    root = Path(root).resolve()
    resolved = Path(target).resolve()
    if resolved == root or not resolved.is_relative_to(root):
        raise ValueError("路径越出已配置根目录，已拒绝操作")
    return resolved


def linked(path):
    try:
        info = path.lstat()
    except FileNotFoundError:
        return False
    return stat.S_ISLNK(info.st_mode) or bool(getattr(info, "st_file_attributes", 0) &
                                             stat.FILE_ATTRIBUTE_REPARSE_POINT)


def safe_path(path, root):
    root = Path(root)
    if root.resolve() != root or linked(root) or ".." in path.parts:
        raise ValueError("根目录已改变或路径包含越界分量")
    if not path.is_relative_to(root) or path == root:
        raise ValueError("路径必须位于根目录内")
    current = root
    for part in path.relative_to(root).parts:
        current = current / part
        if linked(current):
            raise ValueError("路径包含符号链接或重解析点，已跳过")
    # root 已 resolve 校验，且 path 严格位于其内，再验证最终解析结果。
    resolved = path.resolve()
    if resolved != path:
        raise ValueError("路径指向其他位置，已跳过")
    return resolved


def skill_path(root, folder, enabled):
    if (not isinstance(folder, str) or not folder or folder.startswith(".") or
            any(ch in folder for ch in ("/", "\\", "\0")) or Path(folder).anchor or
            Path(folder).name != folder):
        raise ValueError("Skill 目录名无效")
    root = Path(root)
    return safe_path((root if enabled else root / ".disabled") / folder, root)


def inventory(folder, root, max_entries=500, max_walk=5000):
    entries = []
    count = size = visible = walked = 0
    limited = False
    pending = [folder]
    while pending and not limited:
        parent = safe_path(pending.pop(), root)
        with os.scandir(parent) as children:
            for entry in children:
                if walked >= max_walk:
                    limited = True
                    break
                walked += 1
                if entry.is_symlink():
                    continue
                info = entry.stat(follow_symlinks=False)
                if getattr(info, "st_file_attributes", 0) & stat.FILE_ATTRIBUTE_REPARSE_POINT:
                    continue
                path = Path(entry.path)
                is_dir = stat.S_ISDIR(info.st_mode)
                if is_dir:
                    pending.append(path)
                elif stat.S_ISREG(info.st_mode):
                    count += 1
                    size += info.st_size
                else:
                    continue
                visible += 1
                if len(entries) < max_entries:
                    entries.append(path.relative_to(folder).as_posix() + ("/" if is_dir else ""))
        if walked >= max_walk and pending:
            limited = True
    omitted = visible - len(entries)
    return dict(file_tree=sorted(entries), file_count=count, total_bytes=size,
                tree_truncated=limited or omitted > 0, omitted_entries=omitted, walk_limited=limited)


@lru_cache(maxsize=2048)
def manifest_summary(manifest, mtime_ns, size, root):
    # 缓存仅保留列表字段，不保留完整正文。
    # safe_path 同时核对技能目录以及所有祖先，读取前再确认最终目标。
    manifest = safe_path(manifest, root)
    parsed = parse_markdown(manifest.read_text(encoding="utf-8-sig"), manifest.parent.name)
    return {key: parsed[key] for key in ("name", "description", "valid", "parse_warnings", "tags")}


def shallow_directory(path):
    try:
        info = path.lstat()
    except FileNotFoundError:
        return False
    return stat.S_ISDIR(info.st_mode) and not (getattr(info, "st_file_attributes", 0) &
                                               stat.FILE_ATTRIBUTE_REPARSE_POINT)


def read_manifest(folder, root):
    try:
        manifest = safe_path(folder / "SKILL.md", root)
        if not manifest.is_file():
            raise ValueError("缺少可读取的 SKILL.md")
        return parse_markdown(manifest.read_text(encoding="utf-8-sig"), folder.name)
    except (OSError, ValueError) as exc:
        parsed = parse_markdown("", folder.name)
        parsed["parse_warnings"].append(str(exc))
        return parsed


def scan(roots):
    records = {}
    root_rows = []
    for order, config in enumerate(roots):
        root = Path(config["path"])
        row = dict(config, order=order, exists=root.resolve() == root and root.is_dir(),
                   scan_warnings=[])
        root_rows.append(row)
        if not row["enabled"] or not row["exists"]:
            continue
        for enabled in (True, False):
            try:
                base = root if enabled else safe_path(root / ".disabled", root)
                if not base.is_dir():
                    continue
                children = sorted(base.iterdir(), key=lambda p: (p.name.lower(), p.name))
            except (OSError, ValueError, RuntimeError) as exc:
                row["scan_warnings"].append(str(exc))
                continue
            for child in children:
                if child.name.startswith("."):
                    continue
                try:
                    # base 已规范化。直接子项经 lstat 排除重解析点后即为规范路径。
                    folder = child
                    if not shallow_directory(folder):
                        continue
                    sid = row["id"] + "::" + folder.name
                    if sid in records:
                        records[sid]["parse_warnings"].append("启用与停用目录同时存在同名文件夹，移动已阻止")
                        continue
                    try:
                        manifest = folder / "SKILL.md"
                        info = manifest.lstat()
                        if (not stat.S_ISREG(info.st_mode) or getattr(info, "st_file_attributes", 0)
                                & stat.FILE_ATTRIBUTE_REPARSE_POINT):
                            raise ValueError("缺少可读取的 SKILL.md")
                        parsed = manifest_summary(manifest, info.st_mtime_ns, info.st_size, root)
                    except (OSError, ValueError) as exc:
                        info = folder.stat()
                        parsed = parse_markdown("", folder.name)
                        parsed["parse_warnings"].append(str(exc))
                    parsed = dict(parsed, parse_warnings=list(parsed["parse_warnings"]), tags=list(parsed["tags"]))
                    modified = datetime.fromtimestamp(info.st_mtime, timezone.utc).isoformat()
                    records[sid] = dict(id=sid, root_id=row["id"], root_label=row["label"],
                                        root_path=str(root), root_order=order, folder_name=folder.name,
                                        path=str(folder), enabled=enabled, file_count=None, total_bytes=None,
                                        has_scripts=shallow_directory(folder / "scripts"),
                                        has_references=shallow_directory(folder / "references"),
                                        modified_at=modified, **metadata(parsed["name"], parsed["description"]),
                                        **{k: parsed[k] for k in ("name", "description", "valid", "parse_warnings", "tags")})
                except (OSError, ValueError, RuntimeError) as exc:
                    row["scan_warnings"].append(f"{child.name}：{exc}")
    return root_rows, list(records.values())


def content(record):
    root = Path(record["root_path"])
    folder = skill_path(root, record["folder_name"], record["enabled"])
    parsed = read_manifest(folder, root)
    return dict(id=record["id"], name=parsed["name"], path=str(folder), enabled=record["enabled"],
                **inventory(folder, root), **{k: parsed[k] for k in ("frontmatter", "raw_markdown", "body_markdown")})
