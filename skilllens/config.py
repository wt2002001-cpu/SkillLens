"""根目录发现、预算设置与场景配置。"""

import hashlib
import json
import os
from pathlib import Path
from tempfile import NamedTemporaryFile


DEFAULT_SETTINGS = {
    "budget_unit": "chars", "budget_limit_chars": 32000, "budget_limit_tokens": 8000,
    "token_killer_chars": 650, "token_killer_tokens": 180,
}
DEFAULT_ROOTS = (
    ("agents", "Agents 通用", ".agents/skills"),
    ("gemini", "Gemini / Antigravity", ".gemini/config/skills"),
    ("claude", "Claude Code", ".claude/skills"),
    ("codex", "Codex", ".codex/skills"),
    ("cursor", "Cursor", ".cursor/skills"),
)


def builtin_presets():
    rows = [
        ("research-writing", "科研写作", "论文写作、证据梳理与投稿修订。", "pen",
         "academic-paper-writer manuscript-polisher citation-verifier rebuttal-assistant literature-review-synthesizer latex-table-formatter experiment-log-recorder",
         "paper manuscript writing polish citation latex review figure 论文 写作 润色 引用 审稿 绘图"),
        ("data-analysis", "数据分析", "从清洗表格到建模与图表交付。", "chart",
         "stats-model-advisor tabular-data-cleaner scientific-chart-maker sql-query-workbench python-notebook-auditor latex-table-formatter",
         "data pandas sql stats chart plot excel csv 统计 数据 表格 可视化 建模"),
        ("doc-office", "长文档办公", "提取文档、组织汇报与日常沟通。", "document",
         "pdf-markdown-extractor meeting-notes-distiller slide-deck-architect weekly-report-composer email-tone-refiner changelog-generator",
         "pdf docx ppt slide markdown meeting email report 文档 纪要 汇报 周报 转换"),
        ("minimal-core", "精简模式", "保留日常整理与开发所需的轻量技能。", "layers",
         "meeting-notes-distiller git-commit-helper weekly-report-composer code-review-checklist regex-playground", ""),
        ("enable-all", "全部启用", "启用所有已扫描技能，重新体检完整集合。", "grid", "", ""),
    ]
    return [dict(id=i, name=n, description=d, icon=icon, mode="builtin",
                 demo_skill_names=names.split(), keywords=words.split())
            for i, n, d, icon, names, words in rows]


def root_config(path, label=None, root_id=None):
    path = Path(path).expanduser().resolve()
    digest = hashlib.sha256(os.path.normcase(str(path)).encode()).hexdigest()[:16]
    return dict(id=root_id or f"custom-{digest}", label=label or path.name or str(path),
                path=str(path), enabled=True, is_default=root_id is not None)


def validate_settings(current, changes):
    if not isinstance(changes, dict) or changes.keys() - DEFAULT_SETTINGS.keys():
        raise ValueError("预算设置包含未知字段")
    for key, value in changes.items():
        if key == "budget_unit":
            if value not in ("chars", "tokens"):
                raise ValueError("预算单位应为 chars 或 tokens")
        elif type(value) is not int or not 1 <= value <= 2**53 - 1:
            raise ValueError("预算及阈值必须为正整数")
    return {**current, **changes}


class Configuration:
    def __init__(self, roots=(), only_custom=False):
        config_dir = os.environ.get("SKILLLENS_CONFIG_DIR")
        self.file = (Path(config_dir).expanduser() if config_dir else Path.home() / ".skilllens") / "config.json"
        saved = json.loads(self.file.read_text(encoding="utf-8-sig")) if self.file.is_file() else {}
        if not isinstance(saved, dict):
            raise ValueError("配置文件应为 JSON 对象")
        self.settings = validate_settings(DEFAULT_SETTINGS, saved.get("settings", {}))
        self.custom_presets = saved.get("custom_presets", [])
        self.only_custom = only_custom
        self.saved_roots = saved.get("roots", [])
        # 隔离模式只暴露显式传入的目录，不检查历史目录是否存在。
        if only_custom:
            self.roots = []
        elif "roots" in saved:
            self.roots = [dict(row) for row in self.saved_roots]
        else:
            self.roots = [root_config(Path.home() / rel, label, i) for i, label, rel in DEFAULT_ROOTS]
        for path in roots:
            row = root_config(path)
            if not any(Path(r["path"]) == Path(row["path"]) for r in self.roots):
                previous = next((r for r in self.saved_roots if Path(r["path"]) == Path(row["path"])), {})
                self.roots.append({**row, **previous})
        self.session_root_ids = {r["id"] for r in self.roots}
        if only_custom and "roots" not in saved:
            self.saved_roots = [dict(id=i, label=label, path=str(Path.home() / rel),
                                     enabled=True, is_default=True) for i, label, rel in DEFAULT_ROOTS]

    def save(self):
        roots = self.roots
        if self.only_custom:
            # 单独启动的目录集不能覆盖其他会话已配置的目录。
            roots = [r for r in self.saved_roots if r["id"] not in self.session_root_ids] + roots
        data = dict(roots=roots, settings=self.settings, custom_presets=self.custom_presets)
        self.file.parent.mkdir(parents=True, exist_ok=True)
        with NamedTemporaryFile("w", encoding="utf-8", newline="\n", dir=self.file.parent,
                                prefix=".config-", suffix=".tmp", delete=False) as handle:
            json.dump(data, handle, ensure_ascii=False, indent=2)
            handle.write("\n")
        Path(handle.name).replace(self.file)

    @property
    def presets(self):
        return builtin_presets() + self.custom_presets
