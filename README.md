# SkillLens

SkillLens 是一个本地 Agent Skills 上下文体检与场景管理器。多个工具各自安装技能后，同名副本和近似描述可能同时进入上下文。SkillLens 将各目录放到一张表里，估算当前启用集合的开销，列出可能被截断的技能，并在每次启停前展示预算与路径的变化。

**版本 0.1.0** · Python 3.10+ 标准库 · 原生 HTML、CSS 与 ES Modules · MIT

![SkillLens 总览，预算占用 103.7%，含截断水位线、场景快捷切换与消耗排行](docs/assets/dashboard.png)

## 快速开始

### 管理自己的本地 Skills

Windows 可双击仓库中的 `启动 SkillLens.cmd`，默认端口为 8765。也可在仓库根目录执行以下命令。默认在本机启动服务并打开浏览器，按 `Ctrl+C` 结束服务。

```sh
python -m skilllens
```

打开 [本地工作台](http://127.0.0.1:8765/)。打开 [健康检查](http://127.0.0.1:8765/api/health) 应返回 `ok: true`、`mode: "local"` 和版本号。只读体检会扫描已启用的目录，移动技能需要在界面预览后确认。

### 只体验示例

直接打开在线静态演示（无需安装任何环境）：[在线 Demo（GitHub Pages）](https://wt2002001-cpu.github.io/SkillLens/)

也可以在仓库根目录启动静态站点，仅加载项目自带的 28 个示例。

```sh
python -m http.server 8799 --bind 127.0.0.1 --directory docs
```

打开 [本机静态 Demo](http://127.0.0.1:8799/)。试选「科研写作」，在 Dry-Run 中核对两列路径和预算，确认切换后再点顶栏的「撤销」。顶栏的「重置示例」可恢复初始状态。

| 示例状态 | 启用数 | 字符预算占用 | 重名组 | 触发重叠组 |
| --- | ---: | ---: | ---: | ---: |
| 初始体检 | 24 / 28 | 16,590 / 16,000（103.7%） | 1 | 3 |
| 科研写作 | 7 / 28 | 37.0% | 0 | 0 |
| 精简模式 | 5 / 28 | 6.1% | 0 | 0 |

初始集合估算为 **3,423 Token**，包含 **3 个 Token 杀手**和 **3 个字符预算截断风险项**。文献综述与跨部门编排两个示例有意把逐项核对说明写入 Frontmatter，以展示过长描述的真实开销。所有数值都由当前集合即时计算。

## 四个工作视图

| 视图 | 可执行的操作 |
| --- | --- |
| 体检总览 | 调整字符或 Token 预算与阈值，查看按加载顺序累加的水位线，定位开销最高的 8 项并预览停用。 |
| 技能管理 | 跨目录搜索、筛选、排序和批量启停。在原文抽屉中核对 Frontmatter、路径、文件清单和解析警告。 |
| 冲突体检 | 检查同名副本，以及基于中英文加权 TF-IDF 的触发描述重叠。可预览保留主目录副本或停用组内最重项。 |
| 场景预设 | 使用科研写作、数据分析、长文档办公、精简模式和全部启用五套内置 Preset，或从当前集合创建、编辑自己的 Preset。 |

## 双模式架构

```mermaid
flowchart TD
    UI["docs/ · 同一套浏览器界面"] --> Detect{"探测 api/health"}
    Detect -->|"本机服务可用"| API["Python REST API"]
    API --> Scan["解析 SKILL.md、扫描目录"]
    Scan --> PY["Python 预算与冲突分析"]
    API --> Move["Dry-Run、同卷移动与撤销"]
    Move --> Roots["已配置根目录及其 .disabled/"]
    Detect -->|"静态托管或探测超时"| Demo["28 个内置示例"]
    UI -->|"?mode=demo"| Demo
    Demo --> JS["浏览器 JavaScript 预算与冲突分析"]
    JS --> Store["localStorage · 示例状态"]
```

本地服务和 GitHub Pages 直接提供 `docs/`。探测超时为 800 毫秒，静态站点通过 `docs/api/health` 声明 Demo 模式。示例启停、设置、预设和最多 20 条撤销记录保存在 `skilllens_demo_state_v1`。主题偏好单独保存。本地工作台顶栏可随时进入 Demo 预览并返回。

本地默认预算为 32,000 字符 / 8,000 Token，Demo 初始预算为 16,000 字符 / 4,000 Token。已有设置按保存值加载。

列表仅读取顶层元数据，按清单路径、纳秒修改时间和大小缓存解析结果。打开详情才统计附件，最多展示 500 项、遍历 5,000 项；达到遍历上限时显示已统计的数量和大小下限。

### 分析口径

- 每项元数据字符数等于名称长度、描述长度与 16 字符结构开销之和。字符按 Unicode 码点计数。
- Token 估算将规定范围内的中日韩字符数乘以 1.0，ASCII 词数乘以 1.3，其他非空白字符数乘以 0.5，合计后向上取整，每个技能另加 6 Token。
- 占用率低于 75% 为健康，75% 起为预警，95% 起为紧张。启用项按目录顺序、忽略大小写的文件夹名、稳定 ID 累加，超过预算的首项及后续项标为截断风险。这是用于比较场景的加载顺序模拟。
- 描述达到 650 字符或估算达到 180 Token 的启用项，默认标为 Token 杀手。冲突配对仅使用启用项，词频稀有度的统计覆盖全部已扫描项。

## 本地目录与文件安全

默认按顺序发现 `~/.agents/skills`、`~/.gemini/config/skills`、`~/.claude/skills`、`~/.codex/skills`、`~/.cursor/skills`。在「技能管理 → 管理目录」可添加、暂停扫描或移除目录配置。命令行支持以下参数。

```text
python -m skilllens [--host 127.0.0.1] [--port 8765]
                    [--roots DIR1 DIR2 ...] [--only-custom-roots] [--no-browser]
```

- **移动范围**固定为 `<root>/<folder>` 与 `<root>/.disabled/<folder>` 之间。技能 ID 始终为 `root_id::folder_name`。业务操作对技能文件实行零删除。
- **Dry-Run** 只读取当前状态。执行前再次解析路径、校验配置的根目录、检查同名目标和预览是否过期。符号链接和 Windows 重解析点会被跳过。只要有一项阻塞，整批操作即停止。
- **失败回滚**按已完成移动的逆序恢复，每项都重新检查目标。回滚若遇到占用或同名目录，界面会列出需要核对的项目。Windows 使用禁止覆盖的重命名，Linux 和 macOS 使用系统提供的排他重命名接口，跨卷或缺少该接口时返回错误。
- **撤销**可恢复最近 20 次成功移动。本地撤销栈属于当前服务进程，启停状态由磁盘上的实际目录位置决定。
- **配置**默认为 `~/.skilllens/config.json`。环境变量 `SKILLLENS_CONFIG_DIR` 可改用专用目录。读取兼容 UTF-8 BOM 和 CRLF，写入使用 UTF-8 与 LF。HTTP 默认仅监听 `127.0.0.1`。

本地内置预设优先精确匹配样例名称，同名时取加载顺序中的第一份。命中不足两项时使用中英文关键词，精简模式选取最多六个低开销、无冲突的候选项。自定义预设支持稳定 ID 或名称精确匹配。

## 隔离验证

以下命令会创建临时配置和技能目录，启动所需的回环服务，测试结束后关闭进程并清理测试目录。

```sh
python -m unittest discover -s tests -v
```

浏览器用例使用系统中已有的 Chrome、Edge 或 Chromium，创建独立的临时浏览器配置。可通过 `SKILLLENS_TEST_BROWSER` 指定其可执行文件。缺少浏览器时，`unittest` 会标明跳过的浏览器用例。单独复现双端一致性与界面联调可使用以下命令。

```sh
python -m unittest discover -s tests -p test_browser_parity.py -v
python -m unittest discover -s tests -p test_browser_workflows.py -v
```

验收默认使用随机空闲回环端口。设置 `SKILLLENS_TEST_FIXED_PORTS=1` 后，界面联调使用静态端口 `8799` 和本地端口 `8766`。若要手动观察真实目录的移动和撤销，在 PowerShell 中运行以下隔离示例，再打开 [临时本地工作台](http://127.0.0.1:8766/)。

```powershell
@'
import os
import subprocess
import sys
from pathlib import Path
from tempfile import TemporaryDirectory

with TemporaryDirectory() as tmp:
    base = Path(tmp)
    root = base / "skills"
    sample = root / "notes"
    sample.mkdir(parents=True)
    (sample / "SKILL.md").write_text(
        "---\nname: notes\ndescription: Summarize meeting notes.\n---\n\nMeeting notes.\n",
        encoding="utf-8", newline="\n",
    )
    env = dict(os.environ, SKILLLENS_CONFIG_DIR=str(base / "config"))
    subprocess.run([sys.executable, "-m", "skilllens", "--roots", str(root),
                    "--only-custom-roots", "--no-browser", "--port", "8766"], env=env)
'@ | python -
```

## 发布到 GitHub Pages

将项目推送到 GitHub 仓库的 `main` 分支，在 **Settings → Pages → Build and deployment** 选择一种发布方式。

1. **分支发布**。在 **Source** 选择 **Deploy from a branch**，选 `main` 和 `/docs`，点击 **Save**。`docs/.nojekyll` 保留静态资源的原始目录布局。[GitHub 发布源说明](https://docs.github.com/en/pages/getting-started-with-github-pages/configuring-a-publishing-source-for-your-github-pages-site)
2. **Actions 发布**。在 **Source** 选择 **GitHub Actions**，然后在 **Actions → Deploy SkillLens Demo → Run workflow** 选择 `main`，或推送一次 `docs/` 的变更。仓库自带工作流读取 Pages 的来源配置，在 Actions 模式下只上传 `docs/`，成功后的 `github-pages` 环境会显示站点地址。[工作流](.github/workflows/pages.yml) · [GitHub 自定义工作流说明](https://docs.github.com/en/pages/getting-started-with-github-pages/using-custom-workflows-with-github-pages)

发布成功后打开 **Settings → Pages → Visit site**，确认顶栏显示「在线 Demo」并可访问 [https://wt2002001-cpu.github.io/SkillLens/](https://wt2002001-cpu.github.io/SkillLens/)。

## 致谢与协议

感谢下列项目提供多目录统一管理与 `.disabled/` 无损停用的思路启发。SkillLens 按本仓库规格 clean-room 独立实现，采用 MIT License。[xingkongliang/skills-manager](https://github.com/xingkongliang/skills-manager) · [abubakarsiddik31/skill-manager](https://github.com/abubakarsiddik31/skill-manager) · [MIT License](LICENSE)
