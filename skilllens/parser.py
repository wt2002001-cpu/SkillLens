"""解析 SKILL.md 使用的 YAML 子集，保留可供检查的原文和警告。"""

import json
import re
from textwrap import dedent


KEY = re.compile(r"^([\w-]+)\s*:\s*(.*)$")


def scalar(value):
    value = value.strip()
    if len(value) >= 2 and value.startswith("'") and value.endswith("'"):
        return value[1:-1].replace("''", "'")
    if len(value) >= 2 and value.startswith('"') and value.endswith('"'):
        try:
            return json.loads(value)
        except ValueError:
            return value[1:-1]
    if value.startswith("[") and value.endswith("]"):
        items = re.findall(r"""(?:[^,'"]+|'(?:''|[^'])*'|"(?:\\.|[^"\\])*")+""", value[1:-1])
        return [scalar(item) for item in items if item.strip()]
    return re.split(r"\s+#", value, maxsplit=1)[0].rstrip()


def block_value(lines, style):
    raw = dedent("\n".join(lines) + "\n")
    if style.startswith(">"):
        # 段内换行折叠；空行成为段落边界。
        raw = re.sub(r"(?<=\S)\n(?=\S)", " ", raw)
        raw = re.sub(r"(?<=\S)\n(\n+)(?=\S)", r"\1", raw)
    if style.endswith("+"):
        return raw
    return raw.rstrip("\n") + ("" if style.endswith("-") or not raw.strip() else "\n")


def fields(lines):
    result = {}
    i = 0
    while i < len(lines):
        line = lines[i]
        i += 1
        match = KEY.fullmatch(line.strip())
        if not match or line[:1].isspace():
            continue
        key, value = match.groups()
        if value not in ("", "|", "|-", "|+", ">", ">-", ">+"):
            result[key] = scalar(value)
            continue
        start = i
        while i < len(lines) and (not lines[i].strip() or lines[i][:1].isspace()):
            i += 1
        nested = lines[start:i]
        if value:
            result[key] = block_value(nested, value)
        else:
            children = [s.strip() for s in nested if s.strip() and not s.lstrip().startswith("#")]
            if children and children[0].startswith("- "):
                result[key] = [scalar(s[2:]) for s in children if s.startswith("- ")]
            else:
                result[key] = fields(dedent("\n".join(nested)).splitlines()) if children else ""
    return result


def first_paragraph(body):
    paragraph = []
    for line in body.splitlines():
        line = line.strip()
        if not line or line.startswith("#"):
            if paragraph:
                break
        else:
            paragraph.append(line)
    return " ".join(paragraph)[:200]


def parse_markdown(text, folder_name):
    raw = text.removeprefix("\ufeff").replace("\r\n", "\n").replace("\r", "\n")
    lines = raw.lstrip("\n").split("\n")
    while lines and not lines[0].strip():
        lines.pop(0)
    meta = {}
    body = raw
    warnings = []
    if lines and lines[0].strip() == "---":
        end = next((i for i in range(1, len(lines)) if lines[i].rstrip() in ("---", "...")), None)
        if end is not None:
            meta = fields(dedent("\n".join(lines[1:end])).split("\n"))
            body = "\n".join(lines[end + 1:])
    valid = bool(meta)
    if not valid:
        warnings.append("未检测到合法的 YAML frontmatter")
    name = meta.get("name")
    if not isinstance(name, str) or not name.strip():
        name = folder_name
        warnings.append("frontmatter 缺少 name 字段，已回退为目录名")
    description = meta.get("description")
    if not isinstance(description, str) or not description.strip():
        description = first_paragraph(body)
        warnings.append("frontmatter 缺少 description 字段，已回退为正文摘要")
    tags = meta.get("tags", [])
    return dict(name=name, description=description, valid=valid, parse_warnings=warnings,
                tags=[s for s in tags if isinstance(s, str)] if isinstance(tags, list) else [],
                frontmatter=meta, raw_markdown=raw, body_markdown=body)
