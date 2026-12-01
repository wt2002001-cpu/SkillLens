// 所有目录、说明和附件均为本项目编写的虚构示例。
import {defaults} from './analyzer.js';
export const demoSettings = {...defaults, budget_limit_chars: 16000, budget_limit_tokens: 4000};

export const demoRoots = [
  ['agents', 'Agents 通用'], ['gemini', 'Gemini / Antigravity'], ['claude', 'Claude Code'], ['codex', 'Codex'],
].map(([id, label], order) => ({id, label, order, path: '/demo/' + id + '/skills', enabled: true, exists: true, is_default: true}));

const presets = [
  ['research-writing', '科研写作', '论文写作、证据梳理与投稿修订。', 'pen',
    'academic-paper-writer manuscript-polisher citation-verifier rebuttal-assistant literature-review-synthesizer latex-table-formatter experiment-log-recorder',
    'paper manuscript writing polish citation latex review figure 论文 写作 润色 引用 审稿 绘图'],
  ['data-analysis', '数据分析', '从清洗表格到建模与图表交付。', 'chart',
    'stats-model-advisor tabular-data-cleaner scientific-chart-maker sql-query-workbench python-notebook-auditor latex-table-formatter',
    'data pandas sql stats chart plot excel csv 统计 数据 表格 可视化 建模'],
  ['doc-office', '长文档办公', '提取文档、组织汇报与日常沟通。', 'document',
    'pdf-markdown-extractor meeting-notes-distiller slide-deck-architect weekly-report-composer email-tone-refiner changelog-generator',
    'pdf docx ppt slide markdown meeting email report 文档 纪要 汇报 周报 转换'],
  ['minimal-core', '精简模式', '保留日常整理与开发所需的轻量技能。', 'layers',
    'meeting-notes-distiller git-commit-helper weekly-report-composer code-review-checklist regex-playground', ''],
  ['enable-all', '全部启用', '启用所有已扫描技能，重新体检完整集合。', 'grid', '', ''],
];
export const demoPresets = presets.map(([id, name, description, icon, names, words]) =>
  ({id, name, description, icon, mode: 'builtin', demo_skill_names: names.split(' ').filter(Boolean), keywords: words.split(' ').filter(Boolean)}));

// 两个反例把本应放在正文的核对清单逐条写进 description，开销由原文直接计算。
function evidenceDescription() {
  const designs = ['prospective cohort', 'archival comparison', 'interview series', 'registry linkage',
    'interrupted series', 'panel survey', 'natural experiment'];
  const checks = [
    design => 'For each ' + design + ', record the eligibility window and the sampling frame beside the extraction identifier, including the reason for each borderline inclusion.',
    design => 'In the ' + design + ' stratum, distinguish the preregistered endpoint from exploratory outcomes and preserve any uncertainty interval exactly as reported.',
    design => 'For a ' + design + ', reconcile the measurement instrument and follow-up horizon before assigning a comparable evidence grade to a reported finding.',
    design => 'During adjudication of a ' + design + ', retain the first reviewer decision, the second reviewer decision and a dated explanation of the final consensus.',
  ];
  return ['系统综述与证据矩阵。Extract eligibility criteria, harmonize exposure definitions and maintain a reproducible screening ledger.',
    ...designs.flatMap(design => checks.map(check => check(design)))].join(' ');
}
function orchestrationDescription() {
  const events = ['vendor intake', 'purchase authorization', 'service onboarding', 'capacity reservation',
    'asset custody transfer', 'exception escalation', 'retention renewal', 'delivery acceptance',
    'invoice reconciliation'];
  const checks = [
    event => 'At the start of ' + event + ', identify the responsible owner, the approving delegate and the effective date in the routing ledger before assigning work.',
    event => 'For ' + event + ', record the authorized scope and explain each unresolved variance.',
    event => 'At the decision point for ' + event + ', distinguish an exception requiring approval from a discrepancy that the assigned coordinator can reconcile.',
    event => 'Before closing ' + event + ', request a countersignature from the receiving owner and record the escalation deadline for incomplete evidence.',
    event => 'On reopening ' + event + ', restore the original routing identifier, attach the reason for reopening and acknowledge the new accountable owner.',
  ];
  return ['跨部门交接与审批编排。Route a fictional operations request between purchasing, accounting, facilities and the service desk.',
    ...events.flatMap(event => checks.map(check => check(event))),
    'Retain the routing ledger when a case returns from approval.'].join(' ');
}
const prose = '论文润色与表达。Polish academic manuscript prose for clarity, diction, paragraph cohesion and a consistent scholarly voice. Preserve claims while revising awkward syntax and redundant transitions.';
const charts = '科研绘图，图表，多面板。Compose a publication figure with matplotlib axes, scatter plot layers, chart legends, aligned panels, vector export and accessible palettes.';
const extraction = '文档转换与解析。Extract PDF text and table regions into Markdown with OCR fallback, reading order, page anchors and aligned cells. Preserve captions and multi-column boundaries.';
// 每项提供专属任务、示例交付物，以及可在 Inspector 中阅读的操作步骤。
const rows = [
  ['agents', 'academic-paper-writer', '科研写作',
    '从研究问题、方法和主要发现整理出论文初稿。Draft a structured introduction and a methods narrative from a supplied outline. Tie each claim to the supplied evidence and flag passages that still need a source.', '论文初稿与待补证据清单'],
  ['agents', 'manuscript-polisher', '科研写作', prose, '润色稿与修改理由'],
  ['agents', 'citation-verifier', '科研写作',
    '核验参考文献题录与 BibTeX 键。Resolve each DOI against the supplied bibliography, reconcile author order and publication year, then record ambiguous titles in a separate verification ledger.', '逐项引文核查表'],
  ['agents', 'rebuttal-assistant', '科研写作',
    '按审稿编号逐点组织回复信。Map each referee concern to a revision location, page number and supporting rationale. Distinguish completed revisions from questions that still need an author decision.', '回复信与修订位置索引'],
  ['agents', 'publication-figure-studio', '科研绘图',
    [charts, 'For each matplotlib figure, align subplot margins, reserve space for chart legends, and choose scatter plot markers that remain distinct in grayscale. Verify line weights at final print size. Match axis labels across panels so a reader can compare units directly. Check the vector export against the raster proof. Document palette choices and tick spacing next to the corresponding chart. 科研绘图时逐项检查多面板图表的位置、线宽、标注和字体。 Confirm that panel letters remain legible after scaling and compare the printed legend with the final proof.'].join(' '), '多面板图、导出参数与配色记录'],
  ['agents', 'stats-model-advisor', '数据分析',
    '根据因变量量表与抽样策略选择统计检验。Compare regression specifications, estimate effect sizes, and report interval estimates alongside residual diagnostics. Separate model assumptions from observable diagnostics.', '模型比较表与效应量摘要'],
  ['agents', 'tabular-data-cleaner', '数据分析',
    '清洗 CSV 与 Excel 中的宽表和缺失字段。Normalize spreadsheet headers, reconcile duplicate keys, and reshape repeated measurements into tidy columns. Export a reconciliation summary for each affected worksheet.', '清洗后的工作表与变更记录'],
  ['agents', 'pdf-markdown-extractor', '文档办公', extraction, '含页码锚点的 Markdown'],
  ['agents', 'meeting-notes-distiller', '文档办公',
    '将会议转写稿整理成决议和行动项。Distill agenda items into decisions, owners and due dates. Separate open questions from agreed actions and retain timestamps for disputed wording.', '会议决议与行动项清单'],
  ['agents', 'git-commit-helper', '通用开发',
    '从暂存区差异归纳 Git 提交说明。Read the staged diff, identify the intent of the change and draft a concise subject with a scoped explanation of user-visible effects.', '提交标题与变更摘要'],
  ['gemini', 'literature-review-synthesizer', '科研写作', evidenceDescription(), '研究筛选日志与证据矩阵'],
  ['gemini', 'academic-prose-rewriter', '科研写作', prose + ' Annotate revisions to sentence rhythm and explain changes in scholarly diction.', '逐句改写与风格说明'],
  ['gemini', 'latex-table-formatter', '科研写作',
    '整理 LaTeX 三线表与跨栏表头。Align decimal places, choose booktabs rules and typeset multirow cells. Retain footnotes and mathematical notation while adapting the tabular environment to the text width.', '可编译的 LaTeX 三线表'],
  ['gemini', 'scientific-chart-maker', '科研绘图', charts + ' Check plotting scales and export a print proof.', '带图例与误差线的印刷图表'],
  ['gemini', 'sql-query-workbench', '数据分析',
    '围绕业务口径编写 SQL 并核对聚合粒度。Inspect joins, compare grouping keys and trace null propagation. Supply a readable query and a small reconciliation query for the final metric.', '查询脚本与指标口径表'],
  ['gemini', 'slide-deck-architect', '文档办公',
    '将组会汇报组织成可讲述的演示结构。Storyboard slides around a single audience question, reserve space for exhibits and attach speaker cues. Balance the presentation sequence against the allotted speaking time.', '幻灯片分镜与讲稿提纲'],
  ['gemini', 'weekly-report-composer', '文档办公',
    '按周整理已完成事项、障碍和下周计划。Compile milestones and unresolved dependencies into a short status brief. Attribute each update to the relevant project and retain its reporting period.', '周报与下周安排'],
  ['gemini', 'regex-playground', '通用开发',
    '构造正则表达式并核对边界样本。Explain anchors, capturing groups and quantifiers on sample strings, then show matching and nonmatching cases in a compact table.', '匹配样例与表达式说明'],
  ['claude', 'citation-verifier', '科研写作',
    '整理脚注编号、转引标记与文后书目。Audit footnote numbering, identify unresolved cross-references and reconcile abbreviated journal names against the supplied style sheet. Flag entries requiring a librarian decision.', '引注编号与差异清单'],
  ['claude', 'experiment-log-recorder', '科研写作',
    '按日期记录实验设置、观测和偏离方案之处。Capture instrument calibration, operator notes and environmental conditions in a dated YAML entry. Link each observation to its run identifier for later replication.', '实验台账与参数快照'],
  ['claude', 'document-pdf-converter', '文档办公', extraction + ' Recheck scanned columns and rebuild the Markdown table after OCR.', '可检索的转换稿与版面核对记录'],
  ['claude', 'email-tone-refiner', '文档办公',
    '针对收件人调整学术邮件和商务通信的语气。Revise the salutation, request and closing for the expected relationship. Keep deadlines explicit and preserve the original commitment.', '邮件正文与主题行'],
  ['claude', 'enterprise-workflow-orchestrator', '通用开发', orchestrationDescription(), '交接登记册与审批路径'],
  ['claude', 'shell-oneliner-guide', '通用开发',
    '解释跨平台 Shell 单行命令的引用与转义。Compare quoting conventions, pipe behavior and working directory assumptions using small, read-only examples.', '命令释义与平台差异表'],
  ['codex', 'python-notebook-auditor', '数据分析',
    '检查 Jupyter Notebook 的执行顺序与可复现性。Trace cell dependencies, inspect random seeds and note hidden kernel state. Assemble a repeatable execution order with explicit input artifacts.', '笔记本复现性检查表'],
  ['codex', 'code-review-checklist', '通用开发',
    '复核 PR 的行为变化、异常分支与回归覆盖。Inspect the proposed patch against the stated requirement. Place reproducible findings beside the relevant lines and summarize remaining uncertainty.', '逐项审查意见'],
  ['codex', 'api-schema-validator', '通用开发',
    '核对 REST API 请求响应与 JSON Schema 的一致性。Validate required properties, nullable fields and enumeration values. Record a minimal example for each mismatch between the schema and a documented response.', '接口契约与边界样例'],
  ['codex', 'changelog-generator', '通用开发',
    '从版本历史整理 Release Notes。Group merged changes by feature, fix and migration impact. Translate internal commit subjects into concise release entries for maintainers.', '版本变更说明'],
];
const off = new Set(['regex-playground', 'shell-oneliner-guide', 'changelog-generator', 'email-tone-refiner']);
export const demoPath = (s, enabled) => s.root_path + (enabled ? '/' : '/.disabled/') + s.folder_name;
const contents = new Map();
export const demoRecords = rows.map(([rootId, name, tag, description, deliverable]) => {
  const root = demoRoots.find(r => r.id === rootId);
  const id = rootId + '::' + name;
  const frontmatter = {name, description, tags: [tag], metadata: {version: '1.0'}};
  const body = '# ' + name + '\n\n## 适用场景\n\n需要交付「' + deliverable + '」时使用。\n\n## 步骤\n\n' +
    '1. 确认示例材料的范围与期望格式。\n2. 依据说明逐项核查，并记录需要核实的细节。\n3. 整理' + deliverable +
    '，交付前对照原材料复核。\n\n## 示例材料\n\n参见 references/example.md。\n';
  const raw = '---\nname: ' + name + '\ndescription: ' + JSON.stringify(description) + '\ntags: [' + tag +
    ']\nmetadata:\n  version: "1.0"\n---\n\n' + body;
  contents.set(id, {frontmatter, raw_markdown: raw, body_markdown: '\n' + body,
    file_tree: ['SKILL.md', 'references/', 'references/example.md']});
  const s = {id, name, folder_name: name, root_id: root.id, root_label: root.label, root_path: root.path,
    root_order: root.order, enabled: !off.has(name), description, valid: true, parse_warnings: [], tags: [tag],
    file_count: 2, total_bytes: new TextEncoder().encode(raw + deliverable).length,
    has_scripts: false, has_references: true, modified_at: '2026-01-01T00:00:00Z'};
  return {...s, path: demoPath(s, s.enabled)};
});
export function demoContent(s) {
  return {id: s.id, name: s.name, path: s.path, enabled: s.enabled, file_count: s.file_count, total_bytes: s.total_bytes, tree_truncated: false, omitted_entries: 0, ...contents.get(s.id)};
}
