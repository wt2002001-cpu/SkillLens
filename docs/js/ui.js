import {compare, orderByLoad} from './analyzer.js';
import {presetIds} from './api.js';

const paths = {
  grid: '<rect x="3" y="3" width="7" height="7" rx="1.4"/><rect x="14" y="3" width="7" height="7" rx="1.4"/><rect x="3" y="14" width="7" height="7" rx="1.4"/><rect x="14" y="14" width="7" height="7" rx="1.4"/>',
  layers: '<path d="m3 8 9-5 9 5-9 5zM3 12l9 5 9-5M3 16l9 5 9-5"/>',
  conflict: '<path d="M4 6h3c5 0 5 12 10 12h3m-4-4 4 4-4 4M4 18h3c1.5 0 2.7-1.4 3.7-3.3M13.5 8.4C14.6 6.8 15.6 6 17 6h3m-4-4 4 4-4 4"/>',
  preset: '<path d="M4 7h16M4 17h16"/><rect x="8" y="4" width="4" height="6" rx="1" fill="currentColor"/><rect x="14" y="14" width="4" height="6" rx="1" fill="currentColor"/>',
  folder: '<path d="M3 7V5a1 1 0 0 1 1-1h5l2 3h9a1 1 0 0 1 1 1v10a2 2 0 0 1-2 2H5a2 2 0 0 1-2-2z"/>',
  scan: '<path d="M4 9V5a1 1 0 0 1 1-1h4m6 0h4a1 1 0 0 1 1 1v4m0 6v4a1 1 0 0 1-1 1h-4m-6 0H5a1 1 0 0 1-1-1v-4M3 12h18"/>',
  gauge: '<path d="M3.5 17a9 9 0 1 1 17 0H3.5zM12 13l4-5"/><circle cx="12" cy="13" r="1"/>',
  bolt: '<path d="m13 2-9 12h7l-1 8 10-13h-8z"/>',
  chart: '<path d="M3 4v16h18M7 16v-4m5 4V8m5 8v-6"/>',
  pulse: '<path d="M2 13h5l3-8 4 14 3-8 2 2h3"/>',
  pen: '<path d="m16 3 5 5-12 12-6 1 1-6zM13 6l5 5"/>',
  document: '<path d="M5 3h9l5 5v13H5zM14 3v6h5M8 13h8m-8 4h6"/>',
  search: '<circle cx="10" cy="10" r="6.6"/><path d="m15 15 5 5"/>',
  undo: '<path d="M9 5 4 10l5 5M5 10h10a5.5 5.5 0 0 1 0 11"/>',
  moon: '<path d="M20 15A8.6 8.6 0 0 1 9 4 8.8 8.8 0 1 0 20 15z"/>',
  sun: '<circle cx="12" cy="12" r="4"/><path d="M12 2v2m0 16v2M2 12h2m16 0h2M5 5l1.5 1.5m11 11L19 19M5 19l1.5-1.5m11-11L19 5"/>',
  github: '<path d="M9 20c-4 1-4-2-6-2m12 4v-3c0-.8-.2-1.4-.7-1.8 3-.3 6.2-1.5 6.2-6.6a5 5 0 0 0-1.4-3.6 4.7 4.7 0 0 0-.1-3.6s-1.2-.4-3.8 1.4a13 13 0 0 0-6.8 0C5.8 3 4.6 3.4 4.6 3.4a4.7 4.7 0 0 0-.1 3.6A5 5 0 0 0 3.1 11c0 5 3.2 6.2 6.2 6.5-.5.5-.8 1.2-.7 2V22"/>',
  chevron: '<path d="m9 5 7 7-7 7"/>', arrow: '<path d="M4 12h16m-6-6 6 6-6 6"/>',
  refresh: '<path d="M20 10a8 8 0 0 0-14-5L3 8m0-5v5h5m-4 6a8 8 0 0 0 14 5l3-3m0 5v-5h-5"/>',
  copy: '<rect x="8" y="8" width="12" height="13" rx="2"/><path d="M16 8V4H4v13h4"/>',
  info: '<circle cx="12" cy="12" r="9"/><path d="M12 11v6m0-10v.1"/>',
  check: '<path d="m4 12 5 5L20 6"/>', close: '<path d="m6 6 12 12M6 18 18 6"/>',
  plus: '<path d="M12 4v16M4 12h16"/>', trash: '<path d="M3 6h18M9 6V3h6v3M6 6l1 15h10l1-15M10 10v7m4-7v7"/>',
};
export function icon(name, size = 18) {
  return `<svg aria-hidden="true" width="${size}" height="${size}" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.65" stroke-linecap="round" stroke-linejoin="round">${paths[name] || paths.layers}</svg>`;
}
export const esc = value => String(value ?? '').replace(/[&<>"']/g, c => ({'&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;', "'": '&#39;'}[c]));
export const fmt = number => Number(number).toLocaleString('en-US');
const percent = number => Number(number).toFixed(1) + '%';
const unitName = b => b.budget_unit === 'chars' ? '字符' : 'Token';
const badge = (value, tone = 'neutral') => `<span class="badge ${tone}">${esc(value)}</span>`;
const idAttr = id => `data-id="${esc(id)}"`;
const rootColor = order => ['mint', 'violet', 'amber', 'blue', 'rose'][Math.abs(order) % 5];
const presetTone = id => ({'research-writing': 'mint', 'data-analysis': 'blue', 'doc-office': 'amber', 'minimal-core': 'violet', 'enable-all': 'slate'}[id] || 'mint');
const swatch = tone => `<i class="swatch ${tone}"></i>`;
const glyph = (name, tone) => `<span class="glyph ${tone}">${icon(name)}</span>`;
const button = (action, label, symbol, extra = '') => `<button class="button" data-action="${action}" ${extra}>${symbol ? icon(symbol, 15) : ''}${esc(label)}</button>`;
const views = {dashboard: ['体检总览', 'grid'], skills: ['技能管理', 'layers'], conflicts: ['冲突体检', 'conflict'], presets: ['场景预设', 'preset']};
const estimates = new WeakMap();
function forecasts(state) {
  if (estimates.has(state)) return estimates.get(state);
  const result = new Map();
  for (const p of state.presets) {
    const ids = presetIds(p, state.skills, state.settings);
    const used = state.skills.reduce((n, s) => n + (ids.has(s.id) ? (state.budget.budget_unit === 'chars' ? s.meta_chars : s.est_tokens) : 0), 0);
    result.set(p.id, {count: ids.size, percent: percent(100 * used / state.budget.budget_limit)});
  }
  estimates.set(state, result);
  return result;
}

export function chrome(state, view, mode, localAvailable, theme) {
  const nav = document.querySelector('#navigation'), b = state.budget, c = state.conflicts;
  nav.innerHTML = Object.entries(views).map(([id, [name, symbol]]) => `<a href="#${id}" class="nav-item ${id === view ? 'active' : ''}" ${id === view ? 'aria-current="page"' : ''}>${icon(symbol)}<span>${name}</span>${id === 'conflicts' && c.total_conflict_groups ? `<b>${c.total_conflict_groups}</b>` : ''}</a>`).join('');
  document.querySelector('#sources').innerHTML = state.roots.map(r => {
    const count = b.per_root_breakdown.find(x => x.root_id === r.id)?.total || 0;
    return `<button class="source" data-action="root-filter" ${idAttr(r.id)} title="${esc(r.path)}">${swatch(rootColor(r.order))}<span>${esc(r.label)}</span><small>${r.enabled ? count : '停扫'}</small></button>`;
  }).join('') || '<span class="rail-empty">尚未添加目录</span>';
  const demo = mode === 'demo';
  document.querySelector('#mode-tools').innerHTML = `<span class="mode ${mode}" id="mode-label"><i></i>${demo ? '在线 Demo' : '本地模式'}</span>` +
    (demo ? '<button class="quiet" data-action="reset">重置示例</button>' : '<button class="quiet" data-action="switch-mode">Demo 预览</button>') +
    (demo && localAvailable ? '<button class="quiet" data-action="switch-mode">返回本地</button>' : '');
  document.querySelector('#storage-label').textContent = demo ? '示例保存在此浏览器' : '本地文件服务已连接';
  const undo = document.querySelector('#undo');
  undo.innerHTML = icon('undo', 16) + `<span>撤销</span><small>${state.undo_stack.length}</small>`;
  undo.disabled = !state.undo_stack.length;
  undo.title = state.undo_stack[0]?.label || '暂无可撤销操作';
  document.querySelector('#theme').innerHTML = icon(theme === 'dark' ? 'sun' : 'moon', 17);
  document.querySelector('#theme').setAttribute('aria-label', theme === 'dark' ? '切换浅色主题' : '切换深色主题');
  document.querySelector('#search-icon').innerHTML = icon('search', 15);
  const repo = document.querySelector('#repo');
  repo.innerHTML = icon('github', 17);
  const project = location.pathname.split('/').filter(Boolean)[0];
  repo.href = location.hostname.endsWith('.github.io') && project ?
    'https://github.com/' + location.hostname.split('.')[0] + '/' + encodeURIComponent(project) :
    'https://github.com/wt2002001-cpu/SkillLens';
}

function heading(title, subtitle, action = '') {
  return `<div class="page-heading"><div><h1>${title}</h1><p>${subtitle}</p></div>${action}</div>`;
}
function kpi(label, symbol, tone, value, sub, action = '', extra = '') {
  const tag = action ? 'button' : 'div';
  return `<${tag} class="kpi" ${action ? `data-action="${action}"` : ''}><span class="kpi-label">${glyph(symbol, tone)}${label}</span><span class="kpi-number">${value}${extra}</span><span class="kpi-detail">${sub}</span></${tag}>`;
}
function ring(b) {
  const ratio = Math.min(1, b.usage_ratio);
  return `<svg class="ring ${b.status}" viewBox="0 0 40 40" aria-hidden="true"><circle cx="20" cy="20" r="15" class="track"/><circle cx="20" cy="20" r="15" pathLength="100" stroke-dasharray="${ratio * 100} 100" transform="rotate(-90 20 20)"/></svg>`;
}
function waterline(state) {
  const b = state.budget, enabled = state.skills.filter(s => s.enabled), w = 580, h = 94;
  const cap = Math.max(b.total_used, b.budget_limit) * 1.1;
  const x = i => 42 + (w - 54) * i / Math.max(enabled.length, 1);
  const y = value => h - (h - 10) * value / cap;
  const points = [[x(0), y(0)], ...enabled.map((s, i) => [x(i + 1), y(s.cumulative_cost)])];
  const line = points.map(([a, v]) => a.toFixed(2) + ',' + v.toFixed(2)).join(' ');
  const costKey = b.budget_unit === 'chars' ? 'meta_chars' : 'est_tokens';
  const scale = Math.max(b.total_used, b.budget_limit, 1);
  const segments = enabled.map(s => `<button class="segment ${s.truncation_risk ? 'risk' : rootColor(s.root_order)}" style="width:${100 * s[costKey] / scale}%" data-action="inspect" ${idAttr(s.id)} title="${esc(s.name)} · 累计 ${fmt(s.cumulative_cost)} ${unitName(b)}" aria-label="检查 ${esc(s.name)}"></button>`).join('');
  const label = (n) => n >= 1000 ? (n / 1000).toFixed(n % 1000 ? 1 : 0) + 'k' : fmt(n);
  const grid = [0, b.budget_limit / 2, b.budget_limit].map(n => `<line x1="42" x2="568" y1="${y(n)}" y2="${y(n)}" class="${n === b.budget_limit ? 'limit-line' : 'grid-line'}"/><text x="34" y="${y(n) + 3}" text-anchor="end">${label(n)}</text>`).join('');
  const risk = b.truncated_count ? badge(b.truncated_count + ' 项截断风险', 'rose') : badge('全部在预算内', 'mint');
  return `<div class="water-head"><h3>截断水位线</h3>${risk}</div><div class="chart-legend"><span><i class="line-key"></i>累计开销</span><span><i class="limit-key"></i>预算上限</span></div>
    <svg class="water-chart" viewBox="0 0 580 100" preserveAspectRatio="none" role="img" aria-label="按加载顺序累计开销 ${fmt(b.total_used)}，上限 ${fmt(b.budget_limit)}"><defs><linearGradient id="fill-chart" x1="0" y1="0" x2="0" y2="1"><stop offset="0%" stop-color="#21aa96" stop-opacity=".28"/><stop offset="100%" stop-color="#21aa96" stop-opacity=".03"/></linearGradient></defs>${grid}<polygon points="${line} ${x(enabled.length)},${h}" fill="url(#fill-chart)"/><polyline points="${line}" class="usage-line"/>${enabled.filter(s => s.truncation_risk).map((s,i,a) => `<circle cx="${x(enabled.length-a.length+i+1)}" cy="${y(s.cumulative_cost)}" r="2.6" class="risk-dot"><title>${esc(s.name)}</title></circle>`).join('')}</svg>
    <div class="segments">${segments}<i class="budget-marker" style="left:clamp(0px, ${100 * b.budget_limit / scale}%, calc(100% - 2px))" title="100% 预算红线"></i></div>
    <div class="axis-label"><span>加载顺序 · ${enabled.length} 项</span><span>红线 100% · ${fmt(b.budget_limit)} ${unitName(b)}</span></div>`;
}
function budgetPanel(state) {
  const b = state.budget, chars = b.budget_unit === 'chars';
  const levels = chars ? [16000, 32000, 48000, 64000] : [4000, 8000, 12000, 16000];
  const max = Math.max(chars ? 120000 : 32000, b.budget_limit, Math.ceil(b.total_used * 1.1));
  return `<section class="panel budget-panel"><div class="panel-heading"><h2>上下文预算</h2><div class="segmented" aria-label="计量单位">${['chars','tokens'].map(u => `<button data-action="unit" data-id="${u}" aria-pressed="${u === b.budget_unit}">${u === 'chars' ? '字符' : 'Token'}</button>`).join('')}</div></div>
    <div class="budget-values"><div><strong>${fmt(b.total_used)}</strong><span> / ${fmt(b.budget_limit)} ${unitName(b)}</span></div><button class="icon-btn" data-action="settings" aria-label="预算与 Token 阈值设置" title="Token ≈ ⌈1.0 × 中日韩字符 + 1.3 × 英文词 + 0.5 × 其他字符⌉，每项另加 6。">${icon('preset',17)}</button></div>
    <label class="sr" for="budget-slider">预算上限</label><input id="budget-slider" type="range" min="1" max="${max}" step="1" value="${b.budget_limit}" style="--progress:${100*b.budget_limit/max}%">
    <div class="budget-levels"><span>预算上限 <output id="slider-value">${fmt(b.budget_limit)}</output></span><div>${levels.map(n => `<button class="small-pill ${n === b.budget_limit ? 'chosen' : ''}" data-action="limit" data-id="${n}">${n/1000}K</button>`).join('')}</div></div>
    <div class="water">${waterline(state)}</div></section>`;
}
function quickPresets(state) {
  const f = forecasts(state);
  return `<section class="panel quick"><div class="panel-heading"><h2>场景快捷切换</h2><a class="text-link" href="#presets">全部 ${icon('chevron',12)}</a></div>
    <div class="list-caption">预设场景<span>预计占用</span></div>${state.presets.filter(p => p.mode === 'builtin').map(p => `<button class="quick-row" data-action="preset" ${idAttr(p.id)}>${glyph(p.icon,presetTone(p.id))}<span><strong>${esc(p.name)}</strong><small>${f.get(p.id).count} 个技能</small></span><b>${f.get(p.id).percent}</b>${icon('chevron',13)}</button>`).join('')}</section>`;
}
function consumers(state) {
  const top = state.budget.top_consumers;
  return `<section class="panel consumers"><div class="panel-heading"><div><h2>Top 消耗榜</h2><p>按已启用技能的元数据字符数排序</p></div><a class="text-link" href="#skills">技能管理 ${icon('arrow',14)}</a></div>${top.length ? top.map((s,i) => `<div class="rank-row"><span class="rank">${String(i+1).padStart(2,'0')}</span><div class="rank-name"><button data-action="inspect" ${idAttr(s.id)}>${esc(s.name)}</button><small>${esc(s.root_label)}</small></div><div class="rank-track"><i style="width:${100*s.meta_chars/top[0].meta_chars}%"></i></div><b>${fmt(s.meta_chars)} <small>字符</small></b><span class="rank-badge">${s.is_token_killer ? badge('Token 杀手','amber') : ''}</span><button class="quiet" data-action="toggle" ${idAttr(s.id)}>预览停用</button></div>`).join('') : empty('暂无已启用技能','启用技能后即可查看开销排行。')}</section>`;
}
function dashboard(state) {
  const b = state.budget, c = state.conflicts, level = {healthy:'健康',warning:'接近上限',critical:b.usage_ratio > 1 ? '预算超限' : '预算告急'}[b.status];
  return heading('体检总览', `${state.roots.filter(r => r.enabled).length} 个扫描目录 · 按当前启用集合估算上下文开销`, button('refresh','重新体检','refresh')) +
    `<div class="kpis">${kpi('已启用技能','layers','mint',`${b.enabled_count}<small> / ${b.total_skills}</small>`,`${b.disabled_count} 个技能已停用`,'all-skills')}
    ${kpi('预算占用率','gauge','blue',`${b.usage_percent.toFixed(1)}<small>%</small>`,badge(level,b.status === 'healthy' ? 'mint' : b.status === 'warning' ? 'amber' : 'rose'),'settings',ring(b))}
    ${kpi('Token 杀手','bolt','amber',String(b.token_killer_count),'查看高开销技能 ' + icon('arrow',12),'killers')}
    ${kpi('冲突组','conflict','violet',String(c.total_conflict_groups),`${c.exact_duplicates.length} 组重名 · ${c.overlap_groups.length} 组触发重叠`,'conflicts')}</div>
    <div class="dashboard-grid">${budgetPanel(state)}${quickPresets(state)}</div>${consumers(state)}`;
}

export function visibleSkills(state, f) {
  const needle = f.query.trim().toLowerCase();
  const tests = {all: () => true, enabled: s => s.enabled, disabled: s => !s.enabled, killer: s => s.is_token_killer,
    risk: s => s.truncation_risk, conflict: s => s.conflict_ids.length};
  const rows = state.skills.filter(s => (f.root === 'all' || f.root === s.root_id) &&
    (tests[f.status] || tests.all)(s) && (!needle || [s.name,s.folder_name,s.description,s.root_label,...s.tags].join(' ').toLowerCase().includes(needle)));
  const sorter = f.sort === 'name' ? (a,b) => compare(a.name.toLowerCase(),b.name.toLowerCase()) :
    f.sort === 'root' ? orderByLoad : (a,b) => b.meta_chars-a.meta_chars || orderByLoad(a,b);
  return rows.sort(sorter);
}
function empty(title, detail) {
  return `<div class="empty">${glyph('scan','mint')}<h3>${esc(title)}</h3><p>${esc(detail)}</p></div>`;
}
const option = (value, text, current) => `<option value="${value}" ${value === current ? 'selected' : ''}>${text}</option>`;
function skillsView(state, f) {
  const rows = visibleSkills(state,f), b = state.budget;
  const rootPills = [{id:'all',label:'全部目录', order:0}, ...state.roots];
  return heading('技能管理', `已扫描 ${b.total_skills} 个技能 · 当前显示 ${rows.length} 个`, button('roots','管理目录','folder')) +
    `<section class="panel skills-panel"><div class="filters">${rootPills.map(r => `<button class="filter-pill ${f.root === r.id ? 'chosen' : ''}" data-action="root-filter" ${idAttr(r.id)}>${r.id === 'all' ? '' : swatch(rootColor(r.order))}${esc(r.label)} <small>${r.id==='all' ? b.total_skills : b.per_root_breakdown.find(x=>x.root_id===r.id)?.total || 0}</small></button>`).join('')}</div>
    <div class="filter-line"><div><label>状态 <select id="status-filter">${Object.entries({all:'全部状态',enabled:'已启用',disabled:'已停用',killer:'Token 杀手',risk:'截断风险',conflict:'有冲突'}).map(([v,t])=>option(v,t,f.status)).join('')}</select></label>
    <label>排序 <select id="sort-filter">${[['cost','开销降序'],['name','名称'],['root','目录']].map(([v,t])=>option(v,t,f.sort)).join('')}</select></label></div>
    <div class="batch"><span>已选 ${f.selected.size}</span>${button('batch-on','批量启用','',f.selected.size ? '' : 'disabled')}${button('batch-off','批量停用','',f.selected.size ? '' : 'disabled')}</div></div>
    <div class="table-scroll"><table class="skills-table"><thead><tr><th><input type="checkbox" id="select-all" aria-label="全选当前结果" ${rows.length && rows.every(s=>f.selected.has(s.id)) ? 'checked' : ''}></th><th>技能 / 来源</th><th>元数据开销</th><th>体检提示</th><th>启停</th><th>原文</th></tr></thead><tbody>
    ${rows.map(s=>`<tr><td><input type="checkbox" class="skill-check" ${idAttr(s.id)} aria-label="选择 ${esc(s.name)}" ${f.selected.has(s.id) ? 'checked' : ''}></td><td class="skill-name"><button class="name-link" data-action="inspect" ${idAttr(s.id)}>${esc(s.name)}</button><small>${swatch(rootColor(s.root_order))}${esc(s.root_label)}</small><p>${esc(Array.from(s.description).slice(0,110).join(''))}</p></td><td class="numbers">${fmt(s.meta_chars)} 字符<small>≈ ${fmt(s.est_tokens)} Token</small></td><td><div class="tags">${s.is_token_killer ? badge('Token 杀手','amber') : ''}${s.truncation_risk ? badge('截断风险','rose') : ''}${s.conflict_ids.length ? badge('冲突','violet') : ''}${!s.valid ? badge('解析警告','amber') : ''}${!s.is_token_killer && !s.truncation_risk && !s.conflict_ids.length && s.valid ? '—' : ''}</div></td><td><button class="switch" role="switch" aria-checked="${s.enabled}" aria-label="切换 ${esc(s.name)}" data-action="toggle" ${idAttr(s.id)}></button></td><td><button class="icon-btn" data-action="inspect" ${idAttr(s.id)} aria-label="查看 ${esc(s.name)} 原文">${icon('document',17)}</button></td></tr>`).join('')}</tbody></table></div>
    ${rows.length ? '' : empty('没有匹配的技能','可调整筛选条件、搜索词或扫描目录。')}</section>`;
}
function members(items) {
  return `<div class="member-list">${items.map(s=>`<div><span><strong>${esc(s.name)}</strong><small>${esc(s.root_label)}</small></span><b>${fmt(s.meta_chars)} 字符 <small>≈ ${fmt(s.est_tokens)} Token</small></b></div>`).join('')}</div>`;
}
function conflictsView(state) {
  const c = state.conflicts;
  let html = heading('冲突体检', `${c.total_conflict_groups} 组冲突涉及 ${c.affected_skill_ids.length} 个已启用技能`);
  if (!c.total_conflict_groups) return html + '<section class="panel">' + empty('当前启用集合零冲突','未发现同名副本或达到阈值的触发描述重叠。') + '</section>';
  html += `<h2 class="section-title">跨目录重名 <small>${c.exact_duplicates.length}</small></h2>`;
  for (const g of c.exact_duplicates) {
    const items = g.skill_ids.map(id => state.skills.find(s=>s.id===id));
    html += `<article class="panel conflict-card"><div class="card-title">${glyph('layers','rose')}<h3>${esc(g.name)}</h3>${badge('高危','rose')}</div>${members(items)}<div class="card-action"><p>${esc(g.recommendation)}</p>${button('dedupe','仅保留主目录','scan',idAttr(g.id))}</div></article>`;
  }
  if (!c.exact_duplicates.length) html += '<p class="muted">当前没有重名冲突。</p>';
  html += `<h2 class="section-title">触发描述重叠 <small>${c.overlap_groups.length}</small></h2>`;
  for (const g of c.overlap_groups) {
    const heavy = g.members.reduce((a,b)=>a.meta_chars>=b.meta_chars ? a : b);
    html += `<article class="panel conflict-card"><div class="card-title">${glyph('conflict','violet')}<h3>相似度 ${percent(100*g.similarity_score)}</h3>${badge(g.severity === 'high' ? '高' : '中',g.severity === 'high' ? 'rose' : 'amber')}</div><div class="tags term-list">${g.shared_terms.map(t=>badge(t,'violet')).join('')}</div>${members(g.members)}<div class="card-action"><p>${esc(g.recommendation)}</p>${button('toggle','预览停用最重项','',idAttr(heavy.id))}</div></article>`;
  }
  if (!c.overlap_groups.length) html += '<p class="muted">当前没有触发描述重叠。</p>';
  return html;
}
function presetsView(state) {
  const f = forecasts(state);
  let html = heading('场景预设','切换前可查看完整启停清单与预计预算变化。',button('new-preset','创建预设','plus'));
  for (const [mode,title] of [['builtin','内置预设'],['explicit','自定义预设']]) {
    const list = state.presets.filter(p=>p.mode===mode);
    html += `<h2 class="section-title">${title} <small>${list.length}</small></h2><div class="preset-grid">` +
      list.map(p=>`<article class="panel preset-card"><div class="card-title">${glyph(p.icon,presetTone(p.id))}<h3>${esc(p.name)}</h3></div><p>${esc(p.description)}</p><div class="forecast"><div><small>预计预算占用</small><strong>${percent(state.budget.usage_percent)} ${icon('arrow',15)} ${f.get(p.id).percent}</strong></div><span>${f.get(p.id).count} 个技能</span></div><div class="card-buttons">${button('preset','预览并切换','',idAttr(p.id))}${mode==='explicit' ? button('edit-preset','编辑','pen',idAttr(p.id)) + button('delete-preset','删除','trash',idAttr(p.id)) : ''}</div></article>`).join('') + '</div>';
    if (!list.length) html += '<div class="panel">' + empty('暂无自定义预设','可从当前启用集合导入，或手动选择技能。') + '</div>';
  }
  return html;
}
export function renderView(view,state,filters) {
  return ({dashboard, skills:skillsView, conflicts:conflictsView, presets:presetsView}[view] || dashboard)(state,filters);
}

function dialogHead(title, eyebrow = '') {
  return `<div class="dialog-head"><div>${eyebrow ? `<small>${esc(eyebrow)}</small>` : ''}<h2 id="dialog-title">${esc(title)}</h2></div><button class="icon-btn" data-action="close" aria-label="关闭">${icon('close')}</button></div>`;
}
const foot = (action, label, disabled = false) => `<footer class="dialog-foot">${button('close','取消')}<button class="button primary" data-action="${action}" ${disabled ? 'disabled' : ''}>${esc(label)}</button></footer>`;
const signed = n => (n > 0 ? '+' : n < 0 ? '−' : '') + fmt(Math.abs(n));
export function previewDialog(p) {
  const b = p.before_budget, a = p.after_budget;
  const columns = [[p.will_disable,'移入 .disabled/','停用'],[p.will_enable,'移回启用目录','启用']];
  return dialogHead(p.summary_title,'Dry-Run 操作预览') +
    `<div class="dialog-content"><div class="diff-summary"><div><small>执行前</small><strong>${fmt(b.total_used)} <em>${unitName(b)}</em></strong><span>${percent(b.usage_percent)}</span></div>${icon('arrow',22)}<div><small>执行后</small><strong>${fmt(a.total_used)} <em>${unitName(a)}</em></strong><span>${percent(a.usage_percent)}</span></div></div>
    <p class="delta">净变化 <b>${signed(p.delta_chars)} 字符</b><b>${signed(p.delta_tokens)} Token</b><span>${p.unchanged_count} 项保持当前状态</span></p>
    ${p.blocked.length ? `<div class="blocked"><strong>本批操作已阻止</strong>${p.blocked.map(x=>`<p>${esc(x.name)} · ${esc(x.reason)}</p>`).join('')}</div>` : ''}
    <div class="move-grid">${columns.map(([list,title,label])=>`<section><h3>${title} <small>${list.length}</small></h3>${list.map(m=>`<article><b>${esc(m.name)}</b><small>${esc(m.root_label)} · ${fmt(m.meta_chars)} 字符</small><code>${esc(m.from_path)}</code><code class="to-path">→ ${esc(m.to_path)}</code></article>`).join('') || `<p class="muted">没有需要${label}的技能</p>`}</section>`).join('')}</div></div>` +
    foot('apply','确认执行（可撤销）',!p.can_apply);
}
export function inspector(s, c) {
  return dialogHead(s.name,'SKILL.md Inspector') + `<div class="dialog-content inspector">
    <div class="tags">${badge(s.enabled ? '已启用' : '已停用',s.enabled ? 'mint' : 'neutral')}${badge(s.root_label)}${s.tags.map(t=>badge(t)).join('')}</div>
    <h3>完整路径</h3><code class="path-block">${esc(c.path)}</code>
    <h3>元数据开销</h3><div class="inspector-stats"><div><b>${fmt(s.meta_chars)}</b><small>字符 · 名称 ${s.name_chars} + 描述 ${s.desc_chars} + 16</small></div><div><b>${fmt(s.est_tokens)}</b><small>估算 Token（含结构开销）</small></div></div>
    ${s.parse_warnings.length ? `<div class="blocked">${s.parse_warnings.map(esc).join('<br>')}</div>` : ''}
    <h3>Frontmatter</h3><dl class="frontmatter">${Object.entries(c.frontmatter).map(([k,v])=>`<div><dt>${esc(k)}</dt><dd>${esc(typeof v === 'string' ? v : JSON.stringify(v))}</dd></div>`).join('')}</dl>
    <h3>目录文件 <small>${c.walk_limited ? '至少 ' : ''}${c.file_count ?? s.file_count} 个文件 · ${fmt(c.total_bytes ?? s.total_bytes)} B</small></h3><pre class="tree">${esc(c.file_tree.join('\n'))}${c.tree_truncated ? '\n已显示前 ' + c.file_tree.length + ' 项，其余 ' + c.omitted_entries + (c.walk_limited ? '+' : '') + ' 项已省略' : ''}</pre>
    <div class="panel-heading"><h3>SKILL.md 原文</h3>${button('copy','复制原文','copy')}</div><pre class="raw" id="raw-markdown">${esc(c.raw_markdown)}</pre></div>`;
}
export function rootsDialog(state, demo) {
  return dialogHead('管理扫描目录') + `<div class="dialog-content"><p class="muted">${demo ? '示例目录在浏览器中模拟。' : '移除目录只更新扫描配置，技能文件保留在原位。'}</p>
    <div class="roots-list">${state.roots.map(r=>`<div><span>${swatch(rootColor(r.order))}<b>${esc(r.label)}</b> ${!r.exists ? badge('尚不存在','amber') : ''}<code>${esc(r.path)}</code>${(r.scan_warnings || []).map(w=>`<small>${esc(w)}</small>`).join('')}</span><button class="switch" data-action="root-toggle" role="switch" aria-checked="${r.enabled}" ${idAttr(r.id)} aria-label="切换扫描 ${esc(r.label)}"></button>${button('root-remove','移除','',idAttr(r.id))}</div>`).join('')}</div>
    <form id="root-form" class="form-stack"><h3>添加目录</h3><label>目录路径<input name="path" required placeholder="${demo ? '/demo/custom/skills' : '输入绝对路径或 ~/skills'}"></label><label>显示名称<input name="label" placeholder="可选"></label><button class="button primary" type="submit">添加目录</button></form></div>`;
}
export function presetDialog(state,p) {
  const selected = p ? presetIds(p,state.skills,state.settings) : new Set();
  return dialogHead(p ? '编辑自定义预设' : '创建自定义预设') + `<form id="preset-form" data-id="${esc(p?.id || '')}"><div class="dialog-content form-stack">
    <label>预设名称<input name="name" required maxlength="100" value="${esc(p?.name || '')}" autocomplete="off"></label>
    <label>说明<textarea name="description" rows="2">${esc(p?.description || '')}</textarea></label>
    <div class="panel-heading"><h3>选择技能</h3><button type="button" class="button" data-action="import-enabled">导入当前启用集合</button></div><div class="pick-list">
    ${state.skills.map(s=>`<label><input type="checkbox" name="skill" value="${esc(s.id)}" ${selected.has(s.id) ? 'checked' : ''}><span>${esc(s.name)}</span><small>${esc(s.root_label)}</small></label>`).join('')}</div></div>
    <footer class="dialog-foot"><button type="button" class="button" data-action="close">取消</button><button type="submit" class="button primary">保存预设</button></footer></form>`;
}
export function settingsDialog(state) {
  const s = state.settings;
  return dialogHead('预算与阈值设置') + `<form id="settings-form"><div class="dialog-content form-stack"><label>预算单位<select name="budget_unit">${option('chars','字符',s.budget_unit)}${option('tokens','估算 Token',s.budget_unit)}</select></label>
    ${[['budget_limit_chars','字符预算上限'],['budget_limit_tokens','Token 预算上限'],['token_killer_chars','Token 杀手 · 描述字符阈值'],['token_killer_tokens','Token 杀手 · 估算 Token 阈值']].map(([k,t])=>`<label>${t}<input type="number" min="1" max="9007199254740991" step="1" required name="${k}" value="${s[k]}"></label>`).join('')}
    <p class="formula">名称与描述按码点计数，每项加 16 字符。Token 估算取 ⌈中日韩字符 × 1.0 + 英文词 × 1.3 + 其他非空白字符 × 0.5⌉，每项另加 6。</p></div>
    <footer class="dialog-foot"><button class="button" type="button" data-action="close">取消</button><button class="button primary" type="submit">保存设置</button></footer></form>`;
}
export const confirmDialog = (title, detail, action, label) => dialogHead(title) + `<div class="dialog-content"><p>${esc(detail)}</p></div>` + foot(action,label);
