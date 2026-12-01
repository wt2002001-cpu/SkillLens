<div align="center">

# SkillLens

**本地跨平台 Agent Skills 上下文体检与场景管理器**

[![Online Demo](https://img.shields.io/badge/Live_Demo-立即在线体验-21aa96?style=for-the-badge)](https://wt2002001-cpu.github.io/SkillLens/)
[![Python](https://img.shields.io/badge/Python-3.10%2B_零依赖-3776ab?style=for-the-badge)](https://www.python.org/)
[![License: MIT](https://img.shields.io/badge/License-MIT-64748b?style=for-the-badge)](LICENSE)

[**👉 3 秒在线体验 Demo（无需安装）**](https://wt2002001-cpu.github.io/SkillLens/) · [**快速启动**](#-30-秒本地启动) · [**核心功能**](#-核心功能) · [**安全说明**](#-安全与设计)

</div>

<br>

![SkillLens 工作台预览](docs/assets/dashboard.png)

---

## 为什么做 SkillLens？

当你同时使用 Antigravity / Gemini、Claude Code、Codex、Cursor 等多个 AI 编程与科研工具，本地往往很快就会攒下几十甚至上百个 `SKILL.md`。随之而来的是三个常见却很难察觉的问题：

1. **上下文悄悄超限**：冗长的技能描述不断挤占系统提示词预算，排在后面的技能会被 Agent 静默截断。
2. **重名与抢触发**：不同目录下装了同名副本或描述高度相似的技能，Agent 经常调错工具。
3. **不敢随便清理**：换任务想精简技能列表，但直接删文件夹又怕以后找不回来。

**SkillLens** 把所有本地 Skills 目录收进同一个工作台：先帮你算清上下文开销和触发冲突，再用**零删除、可预览、可撤销**的方式按场景一键切换。

---

## ✨ 核心功能

- **跨目录统一扫描与无损启停**
  自动聚合多个 Agent 工具目录。停用技能时仅移入同级 `.disabled/` 目录，绝不删除任何文件；每次操作前提供 **Dry-Run 预算与路径预览**，执行后支持 **一键撤销**，并可随时在右侧抽屉查看 `SKILL.md` 原文与目录结构。
- **上下文预算仪表盘与截断预警**
  实时统计已启用 Skills 的总字符数与中英双语估算 Token，支持自定义预算上限与快捷档位（`16K / 32K / 48K / 64K` 字符或 `4K / 8K / 12K / 16K` Token），直观标出 **Token 杀手** 与超出预算红线的 **截断风险项**。
- **重名覆盖与抢触发冲突体检**
  自动识别跨目录同名副本，并基于中英双语加权 TF-IDF 检测触发描述高度重叠的技能组，列出共享触发词与精简建议，支持一键预览停用较重项。
- **场景预设（Presets）一键切换**
  内置「科研写作」「数据分析」「长文档办公」「精简模式」「全部启用」五套预设，切换前实时预估上下文占用率变化；支持将当前启用集合保存为自定义预设。

---

## 🚀 30 秒本地启动

后端仅依赖 **Python 3.10+ 标准库**，前端为原生 HTML / CSS / ES Modules——**无需 `pip install`，无需 `npm install`**。

```bash
git clone https://github.com/wt2002001-cpu/SkillLens.git
cd SkillLens
python -m skilllens
```

启动后自动打开 `http://127.0.0.1:8765/`（Windows 用户也可直接双击根目录的 `启动 SkillLens.cmd`）。

默认自动扫描以下目录，也可在界面「技能管理 → 管理目录」中随时增删自定义路径：

- `~/.agents/skills`（Agents 通用）
- `~/.gemini/config/skills`（Gemini / Antigravity）
- `~/.claude/skills`（Claude Code）
- `~/.codex/skills`（Codex）
- `~/.cursor/skills`（Cursor）

---

## 🛡 安全与设计

- **绝不删除用户文件**：所有启停操作仅在 `<root>/<skill>` 与 `<root>/.disabled/<skill>` 之间执行同卷无覆盖移动，自动跳过符号链接与重解析点，批量移动失败时自动回滚。
- **本地优先**：服务默认仅监听 `127.0.0.1` 回环地址，并校验同源请求；全部扫描与计算均在本机完成，不上传任何数据。
- **单代码源双模式**：本地服务与 GitHub Pages 共享同一套 `docs/` 前端。检测到本地服务时操作真实目录；脱离后端静态托管时自动切换为内置 28 个脱敏示例的 **在线 Demo 模式**。
- **大目录友好**：列表扫描仅读取 `SKILL.md` 并带轻量缓存，目录文件树延迟至打开单技能详情时按需读取，200+ 技能环境下也能毫秒级响应。

---

<details>
<summary><b>开发者与技术参考（CLI 参数 / Token 估算口径 / 运行测试）</b></summary>

### 命令行参数

```bash
python -m skilllens [--host 127.0.0.1] [--port 8765] [--roots DIR1 DIR2 ...] [--only-custom-roots] [--no-browser]
```

- 配置文件默认保存于 `~/.skilllens/config.json`，可通过环境变量 `SKILLLENS_CONFIG_DIR` 指定自定义目录。
- 仅本地体验静态 Demo（不扫描本机目录）：
  ```bash
  python -m http.server 8799 --bind 127.0.0.1 --directory docs
  ```

### 上下文开销与 Token 估算口径

- **单条元数据字符数**：`len(name) + len(description) + 16`（含结构模板开销）。
- **中英双语估算 Token**：`ceil(1.0 × CJK字符 + 1.3 × 英文词 + 0.5 × 其他非空白字符) + 6`。
- **预算与阈值默认值**：本地模式默认 `32,000` 字符 / `8,000` Token，Token 杀手默认阈值 `650` 字符或 `180` Token（均可于界面实时调整）；在线 Demo 默认使用 `16,000` 字符紧凑档位以便直接展示截断预警。
- 前后端分析引擎（`skilllens/analyzer.py` 与 `docs/js/analyzer.js`）保持逐码点一致。

### 运行测试

所有测试均在临时目录隔离运行，不会读取或修改本机真实 Skills 目录：

```bash
python -m unittest discover -s tests -v
```

</details>

---

## 🙏 致谢与协议

多目录统一管理与 `.disabled/` 无损停用的设计思路受到 [xingkongliang/skills-manager](https://github.com/xingkongliang/skills-manager) 与 [abubakarsiddik31/skill-manager](https://github.com/abubakarsiddik31/skill-manager) 的启发。SkillLens 为独立 clean-room 实现，基于 [MIT License](LICENSE) 开源。
