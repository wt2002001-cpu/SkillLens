# PLAN.md — SkillLens 完整架构规范与实施计划

> 本计划面向 Codex 执行，包含 SkillLens 的目录结构、数据模型、核心算法、REST API、前端交互、28 个脱敏 Demo Skills 蓝图以及 5 个里程碑的验收清单。执行前请先阅读 `AGENTS.md`。

---

## 1. 项目概览与目标目录树

```text
SkillLens/
├── AGENTS.md                     # Codex 规范与安全红线（已创建）
├── PLAN.md                       # 本实施计划文档（已创建）
├── README.md                     # 项目说明、功能截图位、架构说明、快速开始、在线 Demo 与开源致谢
├── LICENSE                       # MIT License
├── .gitignore                    # Python / OS / IDE 忽略规则
├── .github/
│   └── workflows/
│       └── pages.yml             # GitHub Pages 自动部署工作流（发布 docs/）
├── skilllens/                    # 纯 Python 3.10+ 标准库后端包（零第三方依赖）
│   ├── __init__.py               # __version__ = "0.1.0"
│   ├── __main__.py               # 单命令 CLI 入口：python -m skilllens
│   ├── config.py                 # 默认多目录发现、~/.skilllens/config.json 持久化、内置 Preset 定义
│   ├── parser.py                 # 轻量 YAML frontmatter 解析器与容错降级
│   ├── scanner.py                # 跨目录统一扫描（含同级 .disabled/）、文件统计与路径规范化
│   ├── analyzer.py               # 上下文预算、双语 Token 估算、截断模拟、重名与触发冲突体检
│   ├── manager.py                # 无损启停移动器、Dry-Run 预览、Preset 解析与内存撤销栈
│   └── server.py                 # ThreadingHTTPServer：/api/* REST 接口 + docs/ 静态托管
├── docs/                         # 原生 ES Modules 单页应用（同时作为 GitHub Pages 根目录）
│   ├── index.html                # 主页面骨架与语义化结构
│   ├── favicon.svg               # 简洁矢量图标
│   ├── css/
│   │   └── styles.css            # 浅色/深色主题变量系统、仪表盘与响应式布局
│   └── js/
│       ├── app.js                # 应用状态管理、双模式启动流程、事件分发
│       ├── api.js                # 双模式数据层（自动探测 /api/health，失败或 ?mode=demo 切 Demo）
│       ├── analyzer.js           # 与 skilllens/analyzer.py 同源一致的纯 JS 分析引擎
│       ├── demo-data.js          # 28 个脱敏科研/数据分析/办公/开发示例 Skills 与 Demo Preset
│       └── ui.js                 # 视图渲染（总览仪表盘、技能列表、冲突体检、Preset、预览弹窗、SKILL.md 抽屉）
└── tests/                        # 纯 unittest 自动化测试（全程临时目录隔离）
    ├── test_parser.py
    ├── test_scanner_manager.py
    ├── test_analyzer.py
    └── test_server_api.py
```

---

## 2. 数据模型与配置持久化规范

### 2.1 默认跨平台扫描目录（`skilllens/config.py`）

程序启动时自动按顺序构建以下默认目录（使用 `Path.home()`，跨 Windows / macOS / Linux）：

| `id` | `label` | 默认路径 |
| :--- | :--- | :--- |
| `agents` | `Agents 通用` | `~/.agents/skills` |
| `gemini` | `Gemini / Antigravity` | `~/.gemini/config/skills` |
| `claude` | `Claude Code` | `~/.claude/skills` |
| `codex` | `Codex` | `~/.codex/skills` |
| `cursor` | `Cursor` | `~/.cursor/skills` |

- 支持通过 Web UI 或 CLI `--roots DIR1 DIR2 ...` 添加自定义目录；若通过 `--roots` 传入目录，可通过 `--only-custom-roots` 仅扫描指定目录（便于测试和隔离演示）。
- 配置文件路径：优先读取环境变量 `SKILLLENS_CONFIG_DIR`，未设置时默认为 `~/.skilllens`，配置文件为 `<config_dir>/config.json`。
- `config.json` 存储结构：
  ```json
  {
    "roots": [
      { "id": "agents", "label": "Agents 通用", "path": "...", "enabled": true, "is_default": true }
    ],
    "settings": {
      "budget_unit": "chars",
      "budget_limit_chars": 32000,
      "budget_limit_tokens": 8000,
      "token_killer_chars": 650,
      "token_killer_tokens": 180
    },
    "custom_presets": []
  }
  ```
- **双模式默认预算说明**：本地模式（`DEFAULT_SETTINGS`）默认预算为 **`32,000` 字符 / `8,000` Token**（适配多工具日常使用）；在线 Demo 模式初始预算独立设为 **`16,000` 字符 / `4,000` Token**（模拟紧凑型 Agent 预算档位，确保访客打开 GitHub Pages 3 秒即可直观看到超限与截断预警）。

### 2.2 核心数据结构（前后端 JSON 字段严格统一）

1. **`RootConfig`**：
   - `id: str`, `label: str`, `path: str`, `enabled: bool`, `exists: bool`, `is_default: bool`, `order: int`
2. **`SkillRecord`**：
   - `id: str`：稳定唯一标识，格式 `f"{root_id}::{folder_name}"`（停用/启用切换时保持 `id` 不变，方便前端状态追踪与撤销！）
   - `root_id: str`, `root_label: str`, `root_path: str`, `root_order: int`
   - `folder_name: str`（目录名，如 `humanizer`）
   - `path: str`（当前实际目录绝对路径；启用时为 `<root>/<folder>`，停用时为 `<root>/.disabled/<folder>`）
   - `enabled: bool`（位于 `<root>/<folder>` 为 `True`，位于 `<root>/.disabled/<folder>` 为 `False`）
   - `name: str`（frontmatter `name`，缺失时回退为 `folder_name`）
   - `description: str`（frontmatter `description`，缺失时回退为正文首段摘要 ≤200 字符）
   - `valid: bool`（是否存在合法 `SKILL.md` 与 frontmatter）
   - `parse_warnings: list[str]`
   - `name_chars: int`, `desc_chars: int`, `meta_chars: int`, `est_tokens: int`
   - `file_count: int | None`, `total_bytes: int | None`（**按需延迟计算**：`scan()` 列表扫描阶段不再递归遍历子目录，置为 `None`；仅在 `GET /api/skill/content?id=...` 打开单个技能详情抽屉时计算并返回 `file_count`、`total_bytes`、`file_tree`、`tree_truncated: bool`、`omitted_entries: int`）
   - `has_scripts: bool`, `has_references: bool`（仅做顶层目录安全存在性检查，不递归）
   - `modified_at: str`（ISO-8601 UTC 字符串，取 `SKILL.md` 或技能目录的 `st_mtime`）
   - `tags: list[str]`（若 frontmatter 提供 `tags` 则读取，否则为空数组）
   - 分析阶段附加字段：
     - `is_token_killer: bool`
     - `truncation_risk: bool`
     - `cumulative_cost: int`（按当前 `budget_unit` 统计的累计消耗，未启用项为 `0`）
     - `conflict_ids: list[str]`（关联的重名/重叠冲突组 ID）
3. **`BudgetAnalysis`**：
   - `budget_unit: "chars" | "tokens"`
   - `budget_limit: int`（按 `budget_unit` 取 `budget_limit_chars` 或 `budget_limit_tokens`）
   - `budget_limit_chars: int`, `budget_limit_tokens: int`
   - `token_killer_chars: int`, `token_killer_tokens: int`
   - `total_skills: int`, `enabled_count: int`, `disabled_count: int`
   - `total_meta_chars: int`, `total_est_tokens: int`, `total_used: int`
   - `usage_ratio: float`（保留 4 位小数）, `usage_percent: float`（保留 1 位小数）
   - `status: "healthy" | "warning" | "critical"`
   - `token_killer_ids: list[str]`, `token_killer_count: int`
   - `truncation_risk_ids: list[str]`, `truncated_count: int`
   - `per_root_breakdown: list[{root_id, root_label, total, enabled, meta_chars, est_tokens}]`
   - `top_consumers: list[{id, name, root_label, meta_chars, est_tokens, desc_chars, is_token_killer, truncation_risk}]`（按 `meta_chars` 降序取前 8 项）
   - `ordered_enabled_ids: list[str]`（按确定性加载顺序排列的已启用 ID，供前端绘制截断水位线）
4. **`ConflictReport`**：
   - `exact_duplicates: list[{id, name, severity, skill_ids, roots, recommendation}]`
   - `overlap_groups: list[{id, severity, similarity_score, skill_ids, skill_names, shared_terms, members, recommendation}]`
     - 其中 `members` 为 `[{id, name, root_label, meta_chars, est_tokens}]`
   - `total_conflict_groups: int`, `affected_skill_ids: list[str]`
5. **`ActionPreview`**：
   - `action_type: "toggle" | "batch" | "preset"`
   - `summary_title: str`
   - `will_disable: list[{id, name, root_label, from_path, to_path, meta_chars, est_tokens}]`
   - `will_enable: list[{id, name, root_label, from_path, to_path, meta_chars, est_tokens}]`
   - `unchanged_count: int`
   - `blocked: list[{id, name, reason}]`
   - `can_apply: bool`（无阻塞或存在可执行变更时判定规则清晰）
   - `before_budget: BudgetAnalysis`
   - `after_budget: BudgetAnalysis`
   - `delta_chars: int`, `delta_tokens: int`
6. **`UndoEntry`**：
   - `id: str`, `timestamp: str`, `label: str`, `moved_count: int`
   - 内部保存 `operations: list[{skill_id, from_path, to_path}]`（撤销时按逆序将 `to_path` 移回 `from_path`）。

---

## 3. 核心解析与分析算法规范（Python 与 JS 必须严格一致）

### 3.1 `SKILL.md` Frontmatter 解析器（`skilllens/parser.py`）

1. 使用 `utf-8-sig` 读取文本，将 `\r\n` 与 `\r` 统一规范化为 `\n`。
2. 检查首行（忽略前导空行）是否为 `---`：
   - 寻找后续独立的 `---` 或 `...` 结束行。
   - 若找到，提取中间 YAML 文本，正文为结束行之后的剩余内容。
   - 若未找到，标记 `valid = False`，追加警告 `"未检测到合法的 YAML frontmatter"`。
3. 纯标准库 YAML 子集解析要求：
   - 支持单行 `key: value`（自动去除包裹的单引号 `'...'` 或双引号 `"..."` 并处理基本转义）。
   - 支持块标量：`key: |`、`|-`、`|+`、`>`、`>-`、`>+`：
     - 收集后续缩进大于当前 key 缩进的所有行（允许中间空行），去除公共最小缩进。
     - `|` 系列保留换行；`>` 系列将单换行折叠为空格、保留空行分段；`-` 去除末尾换行。
   - 支持单层嵌套映射（如 `metadata:\n  version: "4.0.0"`），解析为 `dict`。
   - 支持 inline 列表（如 `tags: [writing, latex]`）及简单短横线列表（`tags:\n  - writing`）。
   - 忽略 `#` 注释行与空行。
4. 容错降级：
   - 若缺少 `name`：回退为 `folder_name`，追加警告 `"frontmatter 缺少 name 字段，已回退为目录名"`。
   - 若缺少 `description`：取正文首个非标题、非空段落并截断至 200 字符，追加警告 `"frontmatter 缺少 description 字段，已回退为正文摘要"`。

### 3.2 上下文预算、双语 Token 估算与截断模拟

1. **单条 Skill 元数据开销**：
   ```text
   name_chars = len(name)
   desc_chars = len(description)
   meta_chars = name_chars + desc_chars + 16
   ```
   （固定 `+16` 代表 `- <name> (<path>): <desc>\n` 的结构模板开销，避免不同操作系统用户路径长度干扰评估。）
2. **中英双语 Token 估算 `estimate_tokens(text)`**：
   - CJK 正则：`[\u3400-\u4dbf\u4e00-\u9fff\u3000-\u303f\uff00-\uffef]`
   - `cjk_count` = CJK 字符匹配数
   - 将 CJK 字符替换为空格得到 `non_cjk`
   - `ascii_words` = `non_cjk` 中 `[A-Za-z0-9_'-]+` 的匹配数
   - 将上述 ASCII 词与空白移除后，剩余字符数为 `other_chars`
   - 若 `text.strip() == ""` 返回 `0`，否则（采用贴近现代 Gemini / GPT-4o / Claude 分词器的中文 1.0 系数）：
     ```text
     est_tokens = max(1, ceil(cjk_count * 1.0 + ascii_words * 1.3 + other_chars * 0.5))
     # 整数十分之一口径（避免浮点误差）：max(1, (10 * cjk + 13 * words + 5 * other + 9) // 10)
     ```
   - 单条 Skill 估算 Token：
     ```text
     skill_est_tokens = estimate_tokens(name + " " + description) + 6
     ```
3. **预算状态分级**：
   - `total_used = total_meta_chars`（当 `budget_unit == "chars"`）或 `total_est_tokens`（当 `budget_unit == "tokens"`）
   - `usage_ratio = total_used / max(1, budget_limit)`
   - `usage_ratio < 0.75` → `"healthy"`
   - `0.75 <= usage_ratio < 0.95` → `"warning"`
   - `usage_ratio >= 0.95` → `"critical"`
4. **Token 杀手判定**：
   - 仅统计已启用 Skill：`desc_chars >= token_killer_chars`（默认 `650`）**或** `est_tokens >= token_killer_tokens`（默认 `180`），使英文 ~650 字符与 ~180 Token 处于同一量级，仅精准标出头部 10%–15% 异常冗长技能，避免误报。
5. **截断水位线模拟**：
   - 对所有 `enabled == True` 的 Skills 按 `(root_order, folder_name.lower(), id)` 升序排序。
   - 依次累加单项成本（`meta_chars` 或 `est_tokens`）；一旦 `cumulative > budget_limit`，将该项及之后所有已启用项标记 `truncation_risk = True`。

### 3.3 触发描述重叠与冲突体检

仅针对 **已启用（`enabled == True`）** 的 Skills 执行冲突检测（确保用户在界面停用冲突项后警报立即实时消失）。

1. **类型 A：跨目录重名冲突（`exact_duplicates`）**
   - 按 `name.strip().lower()` 分组；若某组内已启用 Skill 数量 `>= 2`，生成一条 `severity = "high"` 的重名记录，列出所有涉及的 `skill_ids` 与 `roots`，给出建议：`"检测到多个目录同时启用了同名 Skill，建议仅保留主目录版本并停用其余副本。"`
2. **类型 B：触发描述重叠冲突（`overlap_groups`）**
   - **分词与特征权重**：
     - 英文：转小写，匹配 `[a-z][a-z0-9-]{1,}`；若含 `-`，同时加入完整词与长度 `>= 2` 的子词。过滤英文停用词：
       `{"the","and","for","with","from","that","this","into","your","have","will","when","what","where","which","while","about","after","before","between","through","under","over","also","only","more","most","some","such","than","then","them","they","their","there","these","those","use","used","using","uses","skill","skills","agent","agents","tool","tools","help","helps","helper","support","supports","supported","based","workflow","workflows","task","tasks","data","file","files","local","mode","make","build","create","run","runs","work","works","working","can","may","not","are","was","were","has","had","but","all","any","one","two","new","via","per","etc"}`
     - 中文：匹配连续汉字 `[\u4e00-\u9fff]{2,}`，生成滑动 2-gram。过滤中文模板停用词：
       `{"用于","适用","用于","支持","进行","处理","相关","提供","自动","智能","工具","技能","任务","基于","以及","可以","需要","使用","场景","模式","系统","帮助","用户","能够","实现","完成","或者","并且","通过","针对","包含","包括","主要","常见","快速","高效","一键","本地","平台","文件","数据","内容","结果","输出","输入","生成","管理"}`
     - `name` 中提取的每个词元权重计 `2.0`，`description` 中提取的每个词元权重计 `1.0`（同一词元出现多次采用子线性平滑 `1 + log(tf)` 或直接累加并封顶，推荐统一为：`raw_tf = 2.0 * count_in_name + 1.0 * count_in_desc`，`tf = 1.0 + math.log(raw_tf)` 当 `raw_tf > 0`）。
   - **IDF 计算**：
     - 基于全部已扫描 Skills（总文档数 `N = len(all_skills)`）计算文档频次 `df(t)`：`idf(t) = math.log((N + 1) / (df(t) + 1)) + 1.0`。
   - **相似度与聚类**：
     - 对每对已启用 Skill `(i, j)`（排除已在 `exact_duplicates` 中完全重名的配对或允许同时展示，建议排除同组完全重名对以免重复噪音），计算 TF-IDF 向量余弦相似度 `sim` 及交集词 `shared_terms`。
     - 判定边条件：`(sim >= 0.24 and len(shared_terms) >= 2) or (sim >= 0.36 and len(shared_terms) >= 1)`。
     - 使用并查集（Union-Find）将相连的 Skill 聚合成 `overlap_groups`，每组按最大配对相似度 `max_sim` 降序排列。
     - 严重度：`max_sim >= 0.42` 为 `"high"`，否则 `"medium"`。
     - `shared_terms` 按 `idf` 降序取前 5 个词元展示。
     - 精简建议生成规则：找出组内 `meta_chars` 最大的成员 `heaviest` 与最轻成员 `lightest`，生成明确建议，例如：
       `"触发词高度重叠（共享词：...），易导致 Agent 误触发。建议优先停用开销较大的「{heaviest.name}」（{heaviest.est_tokens} tokens），或在双方 description 末尾补充“不用于...”互斥边界。"`

---

## 4. 无损文件管理与 REST API 契约

### 4.1 无损启停与目录校验（`skilllens/manager.py`）

- 校验函数 `_ensure_within_root(target: Path, root: Path)`：使用 `.resolve()` 检查 `target.is_relative_to(root.resolve())`，严禁越界。
- 停用：
  - 源：`<root>/<folder>`
  - 目标：`<root>/.disabled/<folder>`
  - 若目标已存在：记录到 `blocked`（`"停用目录 .disabled 中已存在同名文件夹，为避免覆盖已跳过"`）。
- 启用：
  - 源：`<root>/.disabled/<folder>`
  - 目标：`<root>/<folder>`
  - 若目标已存在：记录到 `blocked`（`"启用目录中已存在同名文件夹，为避免覆盖已跳过"`）。
- 执行移动使用 `shutil.move(str(src), str(dst))`（同目录同卷直接原子重命名）。批量执行时记录已完成移动列表，一旦捕获 `PermissionError` / `OSError`，立即逆序将已移动项移回并抛出带中文提示的异常。
- 撤销栈：保存在服务实例内存中（上限 20 条），每次 `apply` 成功且实际移动数 `> 0` 时压栈。

### 4.2 REST API 规范（`skilllens/server.py`）

默认监听 `127.0.0.1:8765`，静态资源根目录为仓库内 `docs/`。所有 API 返回 `Content-Type: application/json; charset=utf-8`。

| 方法与路径 | 请求体 / 参数 | 响应要点 |
| :--- | :--- | :--- |
| `GET /api/health` | 无 | `{"ok": true, "mode": "local", "version": "0.1.0", "platform": sys.platform}` |
| `GET /api/state` | 无 | `{"roots": [...], "skills": [...], "budget": {...}, "conflicts": {...}, "presets": [...], "settings": {...}, "undo_stack": [...]}` |
| `GET /api/skill/content?id=...` | Query `id` | `{"id", "name", "path", "enabled", "frontmatter": {...}, "raw_markdown": "...", "body_markdown": "...", "file_count": int, "total_bytes": int, "file_tree": [...], "tree_truncated": bool, "omitted_entries": int}` |
| `POST /api/roots` | `{"action": "add"\|"remove"\|"toggle", "path"?, "label"?, "id"?}` | 更新配置并返回最新 `state`（`add` 时校验路径格式；允许添加尚不存在的目录并标记 `exists: false`） |
| `POST /api/actions/preview` | `{"type": "toggle"\|"batch"\|"preset", "skill_id"?, "skill_ids"?, "target_enabled"?, "preset_id"?}` | 返回 `ActionPreview`（含前后预算对比，绝不修改磁盘文件） |
| `POST /api/actions/apply` | 同 `/api/actions/preview` | 执行移动并压入撤销栈，返回 `{"applied": {...}, "state": {...}}` |
| `POST /api/actions/undo` | 无 | 撤销栈顶操作，返回 `{"undone": {...}, "state": {...}}`（栈空返回 400） |
| `POST /api/presets` | `{"id"?, "name", "description", "icon"?, "skill_names": [...]}` | 创建或更新自定义 Preset，返回最新 `state` |
| `DELETE /api/presets/<id>` | Path `id` | 删除自定义 Preset（内置 Preset 返回 400 拒绝删除），返回最新 `state` |
| `POST /api/settings` | `{"budget_unit"?, "budget_limit_chars"?, "budget_limit_tokens"?, "token_killer_chars"?, "token_killer_tokens"?}` | 持久化设置并返回最新 `state` |

### 4.3 CLI 启动入口（`skilllens/__main__.py`）

```bash
python -m skilllens [--host 127.0.0.1] [--port 8765] [--roots PATH [PATH ...]] [--only-custom-roots] [--no-browser]
```

- 启动成功后在终端打印清晰地址（如 `SkillLens running at http://127.0.0.1:8765`）与已扫描目录摘要。
- 默认尝试 `webbrowser.open(...)`（除非传入 `--no-browser`），支持 `Ctrl+C` 优雅关闭。

---

## 5. 场景预设（Presets）双模式设计

内置 5 个场景预设，定义在 `config.py` 与 `docs/js/demo-data.js` 中保持一致：

| ID | 名称 | 说明 | Demo 精确匹配（示例） | 本地通用关键词回退（中英文） |
| :--- | :--- | :--- | :--- | :--- |
| `research-writing` | 科研写作 | 仅启用论文写作、润色、引用核查、科研绘图与审稿回复 | 精选 7 个无冲突科研写作技能 | `paper, manuscript, writing, polish, citation, latex, review, figure, 论文, 写作, 润色, 引用, 审稿, 绘图` |
| `data-analysis` | 数据分析 | 仅启用统计分析、表格处理、可视化与 Python/SQL 数据清洗 | 精选 6 个无冲突数据分析技能 | `data, pandas, sql, stats, chart, plot, excel, csv, 统计, 数据, 表格, 可视化, 建模` |
| `doc-office` | 长文档办公 | 仅启用 PDF/Word/PPT 转换、纪要整理与邮件周报 | 精选 6 个无冲突办公技能 | `pdf, docx, ppt, slide, markdown, meeting, email, report, 文档, 纪要, 汇报, 周报, 转换` |
| `minimal-core` | 精简模式 | 极致轻量化：关闭所有 Token 杀手与冲突项，仅留核心通用技能 | 精选 5 个极轻量基础技能（预算 < 30%） | 若无精确匹配：排除 Token 杀手与重名副本后，保留开销最小的前 6 个核心技能 |
| `enable-all` | 全部启用 | 恢复全部已扫描目录中的所有 Skills（便于体检或对照） | 全部 28 个技能 | 所有已扫描技能设为 `enabled = True` |

- **本地模式匹配规则**：
  - 自定义 Preset（`mode: "explicit"`）按保存的 `skill_names` / `skill_ids` 精确匹配。
  - 内置场景 Preset 优先匹配 `demo_skill_names`；若当前扫描集合中命中数 `< 2`（说明用户是自己的本地真实 Skills 库），自动回退使用 `keywords` 匹配，同时在 Dry-Run 预览中清晰展示即将启用/停用的完整列表，用户确认后才生效。

---

## 6. 前端 SPA 与 28 个脱敏 Demo Skills 蓝图（`docs/`）

### 6.1 双模式自动切换机制（`docs/js/api.js`）

1. 页面初始化时检查 URL 查询参数：若包含 `?mode=demo`，直接进入 **在线 Demo 模式**。
2. 否则发起 `GET /api/health`（通过 `AbortController` 设置 `800ms` 超时）：
   - 响应 `200` 且 `ok === true` → 进入 **本地模式（Local Mode）**。
   - 失败/超时/非 JSON → 自动无缝降级为 **在线 Demo 模式（Online Demo Mode）**。
3. Demo 模式使用 `localStorage`（key: `skilllens_demo_state_v1`）保存用户的启停、预算阈值、自定义预设与撤销记录，并提供顶栏「重置示例」按钮一键恢复初始体检现场。
4. 本地模式下允许用户通过顶栏切换按钮临时进入「Demo 预览」，并可随时一键切回「本地模式」。

### 6.2 界面布局与 4 大核心视图（`docs/index.html` + `docs/css/styles.css` + `docs/js/ui.js`）

- **顶栏（Header）**：
  - 品牌标识：`SkillLens` + 副标题「Agent Skills 上下文体检仪」
  - 运行模式徽章：`● 本地模式`（翠绿）或 `● 在线 Demo`（靛紫，附带「重置示例」按钮）
  - 快捷操作：全局搜索框、一键撤销按钮（显示可撤销次数）、浅色/深色主题切换按钮、GitHub 仓库链接占位。
- **主导航 Tab（4 个视图）**：
  1. **体检总览（Dashboard）**：
     - 4 张核心 KPI 卡片：已启用/总计 Skills、上下文预算占用率（配动态 SVG 环形进度条与状态徽章）、Token 杀手数量、冲突组数量（后两项点击可跳转筛选）。
     - **预算控制面板**：切换计数单位（字符数 / 估算 Token）、交互式滑块 + 快捷档位按钮（字符模式 `16K / 32K / 48K / 64K`，滑块上限至少 `120K` 且自适应当前总开销；Token 模式 `4K / 8K / 12K / 16K`，滑块上限至少 `32K` 且自适应当前总开销）、悬浮提示展示透明的双语 Token 估算公式（`Token ≈ ⌈1.0 × 中日韩字符 + 1.3 × 英文词 + 0.5 × 其他字符⌉，每项另加 6`）。
     - **截断水位线可视化条**：将所有已启用 Skill 按加载顺序绘制为分段进度条，明确标出 `100%` 预算红线，落于红线右侧的截断风险项以珊瑚红斜纹高亮，悬停展示 Skill 名称与累计开销。
     - **场景预设快捷栏（Quick Presets）**：横向卡片展示 5 个预设的预计占用率，一键点击即打开 Dry-Run 预览确认框。
     - **Top Token 消耗榜**：横向柱状条列出最占上下文的 8 个已启用 Skill，标记「Token 杀手」标签并提供一键「预览停用」按钮。
  2. **技能管理（Skills）**：
     - 工具栏：目录筛选胶囊（全部 + 各根目录 + 计数）、状态筛选（全部 / 已启用 / 已停用 / Token 杀手 / 截断风险 / 有冲突）、排序下拉（开销降序 / 名称 / 目录）、批量操作条（全选当前、批量停用、批量启用）、「管理目录」按钮。
     - 技能表格/卡片列表：勾选框、名称与目录标签、描述摘要、字符数与估算 Token、风险徽章（Token 杀手 / 截断风险 / 冲突）、启停开关（点击弹出 Dry-Run 预览确认弹窗）、查看原文按钮。
     - **右侧滑出抽屉（SKILL.md Inspector）**：展示完整路径、状态、字符/Token 分解、Frontmatter 结构化键值对、目录文件列表（`scripts/`、`references/` 等）、以及 `SKILL.md` 原文预览（带一键复制）。
  3. **冲突体检（Conflicts）**：
     - 区块 A：**跨目录重名冲突（高危）** — 展示同名 Skill 所在目录、开销，提供「仅保留主目录，停用副本」快捷预览按钮。
     - 区块 B：**触发描述重叠聚类** — 每张卡片展示相似度百分比、严重度徽章、共享触发词胶囊、成员开销对比表、具体中文精简建议，以及「预览停用最重项」一键按钮。
     - 全部消除冲突时展示精致的「零冲突健康态」空状态插画/卡片。
  4. **场景预设（Presets）**：
     - 内置 Preset 卡片区 + 自定义 Preset 卡片区：每张卡片实时计算并显示“切换后预计启用数”与“预计预算占用率”（如 `105.2% → 38.4%`），点击「预览并切换」弹出 Dry-Run 对比弹窗。
     - **创建自定义 Preset 面板**：支持「从当前已启用集合一键导入」或勾选任意 Skills，填写名称与说明后保存；自定义 Preset 支持编辑与删除。
- **Dry-Run 操作预览模态框（全局复用）**：
  - 任何启停、批量操作或 Preset 切换均先弹出此确认框：
    - 顶部展示预算变化对比（如 `16,840 chars (105.3%) → 6,120 chars (38.3%)`，释放 `-10,720 chars / -3,120 tokens`）。
    - 分栏列出「将移入 `.disabled/`（停用）」与「将恢复启用」的清单及精确路径变更（`from → to`）。
    - 若存在冲突阻塞项，黄色/红色高亮列出 `blocked` 原因。
    - 底部按钮：「取消」与「确认执行（可一键撤销）」。

### 6.3 28 个脱敏 Demo Skills 精确蓝图（`docs/js/demo-data.js`）

分布在 4 个模拟根目录，初始状态为 **24 个已启用 / 4 个已停用**。在线 Demo 模式初始预算独立设为 **`16,000` 字符 / `4,000` Token**（模拟紧凑型 Agent 档位），确保开箱 3 秒即呈现完整诊断价值：
- 初始总元数据字符数落在 **`16,400 ~ 17,400`（占用率 ~103%–109%）**，开箱即出现 **2–3 个截断风险项**；
- 恰好命中 **3 个 Token 杀手**（描述长度 `>= 650` 字符）；
- 恰好命中 **1 组跨目录重名冲突** 与 **3 组清晰的触发描述重叠聚类**；
- 切换至「科研写作」后预算降至 **~32%–42% 且 0 冲突**；切换至「精简模式」后预算降至 **健康绿区且 0 冲突**。

| # | Skill Name | 模拟目录 | 分类 | 初始状态 | 体检角色与编排要点 |
| :- | :--- | :--- | :--- | :--- | :--- |
| 1 | `academic-paper-writer` | `agents` | 科研写作 | 启用 | 正常科研写作技能（~220字）；科研写作 Preset 核心项 |
| 2 | `manuscript-polisher` | `agents` | 科研写作 | 启用 | **冲突组 A（论文润色）**：与 #12 高度共享 `manuscript, polish, academic, prose, 论文, 润色, 表达` |
| 3 | `citation-verifier` | `agents` | 科研写作 | 启用 | 文献引用多源核查与 BibTeX 校验（~240字）；科研写作核心项 |
| 4 | `rebuttal-assistant` | `agents` | 科研写作 | 启用 | 审稿意见逐点回复与修改对照表（~230字）；科研写作核心项 |
| 5 | `publication-figure-studio` | `agents` | 数据/绘图 | 启用 | **Token 杀手 #1（~680字超长描述，确保 >= 650 字符阈值）** + **冲突组 B（科研图表）**：与 #14 共享 `figure, plot, matplotlib, chart, 科研绘图, 图表, 多面板` |
| 6 | `stats-model-advisor` | `agents` | 数据分析 | 启用 | 统计检验、回归建模与效应量报告（~240字）；数据分析核心项 |
| 7 | `tabular-data-cleaner` | `agents` | 数据分析 | 启用 | CSV/Excel 清洗、缺失值与透视分析（~220字）；数据分析核心项 |
| 8 | `pdf-markdown-extractor` | `agents` | 长文档办公 | 启用 | **冲突组 C（PDF 文档解析）**：与 #21 共享 `pdf, markdown, extract, table, ocr, 文档转换, 解析` |
| 9 | `meeting-notes-distiller` | `agents` | 长文档办公 | 启用 | 会议录音纪要提炼与行动项追踪（~200字）；办公 & 精简核心项 |
| 10 | `git-commit-helper` | `agents` | 通用开发 | 启用 | 规范化 Git 提交信息与变更摘要（~150字）；精简核心项 |
| 11 | `literature-review-synthesizer` | `gemini` | 科研写作 | 启用 | **Token 杀手 #2（~520字超长描述）**：系统综述与文献证据矩阵 |
| 12 | `academic-prose-rewriter` | `gemini` | 科研写作 | 启用 | **冲突组 A（论文润色）**：与 #2 强重叠，且开销更大（~310字） |
| 13 | `latex-table-formatter` | `gemini` | 科研写作 | 启用 | 三线表与 LaTeX 表格排版生成（~190字）；科研写作核心项 |
| 14 | `scientific-chart-maker` | `gemini` | 数据/绘图 | 启用 | **冲突组 B（科研图表）**：与 #5 强重叠（~240字）；数据分析核心项 |
| 15 | `sql-query-workbench` | `gemini` | 数据分析 | 启用 | SQL 编写、查询优化与指标口径校验（~210字）；数据分析核心项 |
| 16 | `slide-deck-architect` | `gemini` | 长文档办公 | 启用 | 学术组会与汇报 PPT 结构大纲设计（~220字）；办公核心项 |
| 17 | `weekly-report-composer` | `gemini` | 长文档办公 | 启用 | 周报/月报汇总与重点提炼（~180字）；办公 & 精简核心项 |
| 18 | `regex-playground` | `gemini` | 通用开发 | 停用 | 初始停用示例：正则表达式编写与调试（~160字） |
| 19 | `citation-verifier` | `claude` | 科研写作 | 启用 | **跨目录重名冲突**：与 `agents` 下 #3 同名 `citation-verifier`（~260字） |
| 20 | `experiment-log-recorder` | `claude` | 科研写作 | 启用 | 标准化实验日志与 YAML 记录（~210字）；科研写作核心项 |
| 21 | `document-pdf-converter` | `claude` | 长文档办公 | 启用 | **冲突组 C（PDF 文档解析）**：与 #8 强重叠（~280字） |
| 22 | `email-tone-refiner` | `claude` | 长文档办公 | 启用 | 英文学术邮件与商务沟通措辞优化（~190字）；办公核心项 |
| 23 | `enterprise-workflow-orchestrator` | `claude` | 通用开发 | 启用 | **Token 杀手 #3（~610字超长描述）**：过度冗长的多场景编排技能，典型“上下文黑洞” |
| 24 | `shell-oneliner-guide` | `claude` | 通用开发 | 停用 | 初始停用示例：跨平台 Shell 单行命令助手（~150字） |
| 25 | `python-notebook-auditor` | `codex` | 数据分析 | 启用 | Jupyter Notebook 复现性与代码体检（~210字）；数据分析核心项 |
| 26 | `code-review-checklist` | `codex` | 通用开发 | 启用 | PR 代码审查与安全边界检查（~180字）；精简核心项 |
| 27 | `api-schema-validator` | `codex` | 通用开发 | 启用 | REST API JSON Schema 校验与边界用例生成（~220字，位于列表尾部触发截断预警） |
| 28 | `changelog-generator` | `codex` | 通用开发 | 停用 | 初始停用示例：从提交历史自动生成 Release Notes（~160字） |

> 注：以上 28 项中，默认启用 25 项（或将 #24/#18/#28 及另 1 项设为停用，保持 24 启用 / 4 停用），并且每条都附带完整的脱敏 `raw_markdown`（含真实 `---` frontmatter、适用场景、步骤说明），点击任意 Skill 均可在右侧抽屉阅读完整 `SKILL.md`。

---

## 7. 分阶段实施路线与验收清单

### Milestone 1：后端核心引擎（零外部依赖）
- **文件**：`skilllens/__init__.py`, `skilllens/config.py`, `skilllens/parser.py`, `skilllens/scanner.py`, `skilllens/analyzer.py`, `skilllens/manager.py`
- **测试**：`tests/test_parser.py`, `tests/test_scanner_manager.py`, `tests/test_analyzer.py`
- **覆盖重点**：
  - `parser`：CRLF、BOM、`|` / `>-` 块标量、引号、嵌套 metadata、缺失 frontmatter 容错降级。
  - `scanner` & `manager`：扫描启用与 `.disabled/` 目录、路径穿越拦截、同名覆盖拦截、Dry-Run 不改磁盘、停用/启用无损往返、批量 Preset 切换与撤销恢复原状。
  - `analyzer`：中英双语 Token 估算、Token 杀手识别、截断水位模拟、跨目录重名与触发描述重叠聚类。
- **验收命令**：`python -m unittest discover -s tests -v`（全部 PASS，且未触碰任何宿主机真实目录）。

### Milestone 2：本地 HTTP 服务与 CLI 入口
- **文件**：`skilllens/server.py`, `skilllens/__main__.py`
- **测试**：`tests/test_server_api.py`（使用 `ThreadingHTTPServer(("127.0.0.1", 0), ...)` 在临时目录端到端覆盖全部 REST API：health、state、content、roots、preview、apply、undo、presets、settings、错误码校验）。
- **验收命令**：`python -m unittest discover -s tests -v` 全绿。

### Milestone 3：前端双模式 SPA 与 28 个 Demo Skills
- **文件**：`docs/index.html`, `docs/favicon.svg`, `docs/css/styles.css`, `docs/js/analyzer.js`, `docs/js/demo-data.js`, `docs/js/api.js`, `docs/js/ui.js`, `docs/js/app.js`
- **验收要求**：
  - 验证 `docs/js/analyzer.js` 与 `skilllens/analyzer.py` 在相同测试数据集上的 `total_meta_chars`、`total_est_tokens`、`token_killer_ids`、`truncation_risk_ids`、`exact_duplicates`、`overlap_groups` 结果一致。
  - 验证 Demo 初始状态满足 3 秒展示效果（预算超 100% 预警、存在 3 个 Token 杀手、1 组重名、3 组重叠、2–3 个截断风险项；切换「科研写作」或「精简模式」后立即恢复健康且 0 冲突）。

### Milestone 4：双模式本地联调与端到端验证
- **静态 Demo 模式验证**：使用 `python -m http.server -d docs 8799` 启动纯静态托管，确认自动切入 Demo 模式、无控制台报错、4 大视图与所有弹窗/抽屉/主题切换/重置均正常。
- **本地真实文件模式验证**：创建临时测试技能根目录，通过 `SKILLLENS_CONFIG_DIR=<tmp_cfg> python -m skilllens --roots <tmp_root> --only-custom-roots --no-browser --port 8766` 启动，验证真实目录移动至 `.disabled/`、Preview 数值准确、一键撤销恢复原位、配置持久化生效。

### Milestone 5：开源文档与 GitHub Pages 发布配置
- **文件**：`README.md`, `LICENSE` (MIT), `.gitignore`, `.github/workflows/pages.yml`
- **README 必备内容**：
  - 项目定位与痛点说明、核心功能亮点（4 大 MVP）、双模式架构图（Mermaid）
  - 在线体验入口（GitHub Pages 占位链接）与本地 10 秒快速启动命令（`python -m skilllens`）
  - 安全说明（无损 `.disabled/` 机制、零删除、仅本地回环监听）
  - GitHub Pages 一键开启步骤（Settings → Pages → Branch `main` / `/docs` 或 Actions）
  - **致谢与参考（Acknowledgments）**：明确致谢 `xingkongliang/skills-manager` 与 `abubakarsiddik31/skill-manager` 提供的多目录与 `.disabled/` 思路启发，并声明独立实现与 MIT 开源协议。

### Milestone 6：扫描性能优化、阈值校准与发布细节收尾

针对真实多目录环境（200+ Skills、单个技能内含上万子文件）实测暴露的启动耗时（~31s）与阈值偏严问题，执行以下增量重构：

1. **扫描与目录树解耦 + 轻量解析缓存（目标：200+ Skills 首次 `scan()` < 1.0s，热缓存 < 150ms）**：
   - **`skilllens/scanner.py`**：
     - `scan()` 移除全量递归 `inventory()`；仅对已配置根目录、每个 Skill 顶层目录及 `SKILL.md` 执行 `safe_path()` 校验与读取；
     - `has_scripts` / `has_references` 仅对顶层 `folder / "scripts"` 与 `folder / "references"` 做安全存在性检查（跳过符号链接与 Windows 重解析点，不递归）；
     - `modified_at` 取 `SKILL.md`（缺失时取技能目录）的 `st_mtime`；`file_count` 与 `total_bytes` 在列表扫描阶段置为 `None`；
     - 增加进程内轻量 `SKILL.md` 解析缓存，按 `(resolved_manifest_path, st_mtime_ns, st_size)` 索引，避免拖动滑块、修改设置、Dry-Run 预览时重复解析未变动文件。
   - **按需单技能 `inventory(folder, root, max_entries=500, max_walk=5000)`**：
     - 仅在 `content(record)`（`GET /api/skill/content?id=...`）按需调用；
     - 改用 `os.scandir()` 直接通过 `entry.is_symlink()` 与 Windows `FILE_ATTRIBUTE_REPARSE_POINT` 过滤符号链接/重解析点（不再对每个子文件重复调用 `Path.resolve()`）；
     - 在目录树条目超过 `max_entries=500` 时截断 `file_tree`，在累计遍历超过 `max_walk=5000` 时停止深层遍历防止超大目录卡死，返回 `file_count`、`total_bytes`、`file_tree`、`tree_truncated: bool`、`omitted_entries: int`。
   - **`docs/js/ui.js`**：Inspector 抽屉优先从 `content` 响应读取 `file_count`、`total_bytes`；若 `tree_truncated` 为 `true`，在文件树末尾展示清晰的省略提示（如“已显示前 500 项，其余 N+ 项已省略”）。

2. **默认预算、Token 杀手阈值与中文系数同步校准**：
   - **`skilllens/config.py` 与 `docs/js/analyzer.js`**：`DEFAULT_SETTINGS` 统一更新为 `budget_limit_chars: 32000`、`budget_limit_tokens: 8000`、`token_killer_chars: 650`、`token_killer_tokens: 180`。
   - **`docs/js/api.js` 与 `docs/js/demo-data.js`**：在线 Demo 模式初始预算独立设为 `budget_limit_chars: 16000`、`budget_limit_tokens: 4000`（`demoSettings`）；将 `#5 publication-figure-studio` 的描述扩充至 `~680` 字符（`>= 650`），确保 Demo 开箱仍精准命中 3 个 Token 杀手、3 项截断风险、1 组重名与 3 组触发重叠。
   - **`skilllens/analyzer.py` 与 `docs/js/analyzer.js`**：中文 Token 估算系数由 `1.5` 调整为 `1.0`（整数十分之一口径 `max(1, (10 * cjk + 13 * words + 5 * other + 9) // 10)`），同步更新 `docs/js/ui.js` 悬浮公式说明与 `README.md` 口径说明及示例数据表。
   - **`docs/js/ui.js`**：快捷预算档位扩容为字符 `16K / 32K / 48K / 64K`（滑块上限 `Math.max(120000, budget_limit, Math.ceil(total_used * 1.1))`）、Token `4K / 8K / 12K / 16K`（滑块上限 `Math.max(32000, budget_limit, Math.ceil(total_used * 1.1))`）。

3. **开源发布细节收尾**：
   - 将快捷启动脚本端口统一为默认 `8765`（并将 `启动 SkillLens.cmd` 重命名为英文 `start-skilllens.cmd` 或统一端口后在 `README.md` 说明）；
   - 将 `.github/workflows/pages.yml` 中的 `actions/checkout@v6` 调整为广泛兼容的稳定版本 `actions/checkout@v4`。

4. **回归与性能验收**：
   - 更新受阈值、中文系数与按需 `inventory` 影响的单元测试及浏览器测试；
   - 新增单测覆盖：含大量子文件的技能在 `scan()` 中不触发递归遍历、`content()` 正确触发 `tree_truncated` 截断提示、`SKILL.md` 解析缓存命中与文件内容/mtime 变化后自动失效；
   - 运行 `python -m unittest discover -s tests -v` 全量通过（含 Python/JS 双端一致性校验与真浏览器联调），并按最新指标同步刷新 `README.md` 与 `docs/assets/dashboard.png`。
