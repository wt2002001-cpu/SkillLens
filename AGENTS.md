# AGENTS.md — SkillLens 开发与执行规范

本文件供 Codex 等编码 Agent 自动读取，定义 **SkillLens** 项目的架构红线、安全边界、双模式契约与验收流程。开始编写任何代码前，请先完整阅读本文件及同目录下的 `PLAN.md`。

---

## 1. 项目定位与开源规范

- **项目名称**：**SkillLens** — 本地跨平台 Agent Skills 上下文体检与场景管理器。
- **核心问题**：解决本地多 Agent 工具（Antigravity/Gemini、Claude Code、Codex、Cursor、Agents 通用目录等）安装大量 Skills 后导致的 **上下文预算截断** 与 **触发描述抢触发/冲突** 问题。
- **双模式运行**：
  - **本地模式（Local Mode）**：单命令启动纯 Python 本地 Web 服务，扫描并无损管理本机真实 Skills 目录。
  - **在线 Demo 模式（Online Demo Mode）**：纯静态前端直接托管于 GitHub Pages，内置 28 个脱敏科研/办公/数据分析示例 Skills，访客打开网页 3 秒即可交互体验全部 4 项核心能力。
- **参考与合规**：参考 `xingkongliang/skills-manager` 与 `abubakarsiddik31/skill-manager` 的多目录统一管理与 `.disabled/` 无损停用思路，采用 **clean-room 独立实现**，采用 **MIT License**，并在 `README.md` 中规范致谢。

---

## 2. 硬性技术约束（严禁违反）

1. **后端零第三方依赖**：
   - 仅允许使用 **Python 3.10+ 标准库**（`http.server`, `pathlib`, `json`, `re`, `math`, `shutil`, `urllib`, `argparse`, `unittest`, `os`, `sys`, `datetime`, `webbrowser`, `hashlib`, `tempfile` 等）。
   - **严禁** 引入 `PyYAML`、`Flask`、`FastAPI`、`uvicorn`、`click`、`pytest` 专属语法等任何第三方包。
2. **前端零构建、单代码源**：
   - 仅允许使用 **原生 HTML5 + CSS3 + ES Modules（`<script type="module">`）**，**严禁** 引入 Node.js、npm、Vite、Webpack、React/Vue 编译链或外部不可控 CDN 强依赖（确保离线/弱网也可正常渲染）。
   - 前端文件**直接放在 `docs/` 目录**，同时作为：
     1. 本地 Python 服务的静态文件根目录；
     2. GitHub Pages（`main` 分支 `/docs` 目录）的发布根目录。
   - 严禁维护两份前端代码。
3. **界面语言与视觉主题**：
   - 界面以 **简体中文为主**，保留行业通用英文技术术语（如 `Token`、`Preset`、`Dry-Run`、`SKILL.md`、`Frontmatter`、`Demo`）。
   - 必须支持 **浅色 / 深色主题切换**，并将偏好持久化至 `localStorage`。
   - 视觉风格定位为精致现代的科研/开发者工作台（高对比度、清晰的层级卡片、等宽数字对齐 `tabular-nums`、明确的状态色语义），避免简陋的原生表单或杂乱排版。
4. **跨平台兼容性（Windows / macOS / Linux）**：
   - 所有路径操作统一使用 `pathlib.Path`。
   - 读取 `SKILL.md` 与 JSON 配置文件时统一使用 `encoding="utf-8-sig"`，兼容 UTF-8 BOM 及 CRLF（`\r\n`）/ LF（`\n`）换行符。
   - 写入配置文件统一使用 `encoding="utf-8"` 且 `newline="\n"`。

---

## 3. 文件安全红线（最高优先级）

以下规则在任何情况下不可妥协：

1. **严禁删除任何用户 Skill 目录或文件**：
   - 业务代码中**绝不允许**对 Skill 目录调用 `shutil.rmtree`、`os.remove`、`os.unlink`、`Path.unlink`、`Path.rmdir`。
2. **无损可逆启停约定**：
   - 停用某个 Skill 时，仅允许将 `<root>/<skill_folder>` 移动至同级 `<root>/.disabled/<skill_folder>`（按需创建 `<root>/.disabled/`）。
   - 启用某个 Skill 时，仅允许将 `<root>/.disabled/<skill_folder>` 移回 `<root>/<skill_folder>`。
3. **严格路径穿越防护**：
   - 任何读取 `SKILL.md` 或移动目录操作前，必须对源路径与目标路径调用 `.resolve()`，确认其严格位于已配置根目录（或其 `.disabled/` 子目录）之内，拒绝任何 `..` 越界或指向根目录本身的请求。
4. **目标冲突保护**：
   - 若移动目标路径已存在（例如停用时 `.disabled/<folder>` 已存在同名目录），必须在 Dry-Run 预览与执行阶段拒绝覆盖，并在 `blocked` 列表中返回清晰中文原因。
5. **批量操作失败回滚**：
   - 批量移动（如 Preset 切换）若中途因 Windows 文件占用（`PermissionError` / `OSError`）失败，必须对本批次已完成的移动执行 best-effort 反向回滚，并返回可读中文错误信息。
6. **测试绝对隔离**：
   - 所有自动化测试必须使用 `tempfile.TemporaryDirectory()` 与环境变量 `SKILLLENS_CONFIG_DIR` 指向临时目录。
   - **严禁** 在测试中读取、扫描或修改宿主机真实的 `~/.agents/skills`、`~/.gemini/config/skills`、`~/.claude/skills`、`~/.codex/skills`、`~/.skilllens` 目录。
7. **本地服务默认仅监听回环地址**：
   - HTTP 服务默认绑定 `127.0.0.1`，禁止默认绑定 `0.0.0.0`。

---

## 4. 双模式算法一致性要求

- `skilllens/analyzer.py`（Python）与 `docs/js/analyzer.js`（JavaScript）必须严格按照 `PLAN.md` 第 3 节实现完全一致的算法，包括：
  - 单条 Skill 元数据字符数（`meta_chars`）与中英双语 Token 估算（`est_tokens`）
  - 预算占用率与状态分级（`healthy` / `warning` / `critical`）
  - Token 杀手判定
  - 按 `(root_order, folder_name.lower())` 排序的截断水位模拟
  - 跨目录重名冲突（Exact Duplicate）与中英双语加权 TF-IDF 触发重叠聚类（Trigger Overlap）
- Milestone 3 完成时，必须对同一组样本运行 Python 与 JS 一致性对比校验，确保输出指标与冲突分组一致。

---

## 5. Codex 分阶段执行与验收流程

1. 严格按照 `PLAN.md` 第 7 节的 **Milestone 1 → Milestone 5** 顺序逐步实施，不要跳过前置阶段或一次性堆砌未经测试的代码。
2. 每完成一个 Milestone，必须运行对应验收命令：
   - 单元测试：`python -m unittest discover -s tests -v`
   - 端到端冒烟：在临时目录启动服务验证核心 API，验证结束后立即关闭进程。
3. 遇到计划未涵盖的边界问题时，优先遵循“安全无损、容错降级、零外部依赖”原则，并在阶段汇报中简要说明。
4. 保持代码整洁模块化，每个文件职责单一，关键算法和边界条件保留简洁中文注释。
