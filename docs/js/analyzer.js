// 与 Python 引擎保持逐码点计数和确定性排序。
export const defaults = {
  budget_unit: 'chars', budget_limit_chars: 32000, budget_limit_tokens: 8000,
  token_killer_chars: 650, token_killer_tokens: 180,
};
const stops = new Set(('the and for with from that this into your have will when what where which while ' +
  'about after before between through under over also only more most some such than then them they ' +
  'their there these those use used using uses skill skills agent agents tool tools help helps helper ' +
  'support supports supported based workflow workflows task tasks data file files local mode make ' +
  'build create run runs work works working can may not are was were has had but all any one two ' +
  'new via per etc 用于 适用 支持 进行 处理 相关 提供 自动 智能 工具 技能 任务 基于 以及 可以 需要 使用 ' +
  '场景 模式 系统 帮助 用户 能够 实现 完成 或者 并且 通过 针对 包含 包括 主要 常见 快速 高效 一键 ' +
  '本地 平台 文件 数据 内容 结果 输出 输入 生成 管理').split(' '));
const cjk = /[\u3400-\u4dbf\u4e00-\u9fff\u3000-\u303f\uff00-\uffef]/gu;
const asciiWords = /[A-Za-z0-9_'-]+/gu;
const space = /[\u0009-\u000d\u001c-\u0020\u0085\u00a0\u1680\u2000-\u200a\u2028\u2029\u202f\u205f\u3000]/gu;
const edgeSpace = /^[\u0009-\u000d\u001c-\u0020\u0085\u00a0\u1680\u2000-\u200a\u2028\u2029\u202f\u205f\u3000]+|[\u0009-\u000d\u001c-\u0020\u0085\u00a0\u1680\u2000-\u200a\u2028\u2029\u202f\u205f\u3000]+$/gu;
export const normalizeName = name => name.replace(edgeSpace, '').toLowerCase();
const length = text => Array.from(text).length;
const round = (x, places) => Math.floor(x * 10 ** places + 0.5) / 10 ** places;
const pick = (row, fields) => Object.fromEntries(fields.split(' ').map(k => [k, row[k]]));
export function compare(a, b) {
  const left = Array.from(a), right = Array.from(b);
  for (let i = 0; i < Math.min(left.length, right.length); i++) {
    const diff = left[i].codePointAt(0) - right[i].codePointAt(0);
    if (diff) return diff;
  }
  return left.length - right.length;
}
export const orderByLoad = (a, b) => a.root_order - b.root_order ||
  compare(a.folder_name.toLowerCase(), b.folder_name.toLowerCase()) || compare(a.id, b.id);

export function estimateTokens(text) {
  if (!text.replace(space, '')) return 0;
  const chinese = (text.match(cjk) || []).length;
  const rest = text.replace(cjk, ' ');
  const words = (rest.match(asciiWords) || []).length;
  const other = length(rest.replace(asciiWords, '').replace(space, ''));
  return Math.max(1, Math.ceil((10 * chinese + 13 * words + 5 * other) / 10));
}
export function metadata(name, description) {
  const name_chars = length(name), desc_chars = length(description);
  return {name_chars, desc_chars, meta_chars: name_chars + desc_chars + 16,
    est_tokens: estimateTokens(name + ' ' + description) + 6};
}
function terms(text) {
  const found = [];
  for (const word of text.toLowerCase().match(/[a-z][a-z0-9-]{1,}/g) || []) {
    const parts = word.includes('-') ? [word, ...word.split('-')] : [word];
    found.push(...parts.filter(t => t.length >= 2 && !stops.has(t)));
  }
  for (const phrase of text.match(/[\u4e00-\u9fff]{2,}/g) || []) {
    for (let i = 0; i < phrase.length - 1; i++) {
      const t = phrase.slice(i, i + 2);
      if (!stops.has(t)) found.push(t);
    }
  }
  return found;
}
function add(map, term, weight) { map.set(term, (map.get(term) || 0) + weight); }
function groupBy(rows, key) {
  const groups = new Map();
  for (const row of rows) {
    const value = key(row);
    if (!groups.has(value)) groups.set(value, []);
    groups.get(value).push(row);
  }
  return groups;
}
const normalized = s => normalizeName(s.name);

function conflictReport(skills, enabled) {
  const exact_duplicates = [], overlap_groups = [];
  for (const group of groupBy(enabled, normalized).values()) {
    if (group.length < 2) continue;
    const id = 'duplicate:' + group[0].id;
    exact_duplicates.push({id, name: group[0].name, severity: 'high', skill_ids: group.map(s => s.id),
      roots: [...new Set(group.map(s => s.root_label))],
      recommendation: '检测到多个目录同时启用了同名 Skill，建议仅保留主目录版本并停用其余副本。'});
    group.forEach(s => s.conflict_ids.push(id));
  }
  const frequency = new Map(), counts = new Map(), idf = new Map();
  for (const s of skills) {
    const weights = new Map();
    terms(s.description).forEach(t => add(weights, t, 1));
    terms(s.name).forEach(t => add(weights, t, 2));
    for (const t of weights.keys()) add(frequency, t, 1);
    counts.set(s.id, weights);
  }
  for (const [t, df] of frequency) idf.set(t, Math.log((skills.length + 1) / (df + 1)) + 1);
  const vectors = enabled.map(s => {
    const v = new Map();
    let squares = 0;
    for (const [t, n] of counts.get(s.id)) {
      const w = (1 + Math.log(n)) * idf.get(t);
      v.set(t, w);
      squares += w * w;
    }
    return {v, norm: Math.sqrt(squares)};
  });
  const parent = enabled.map((_, i) => i), edges = [];
  function find(i) {
    while (i !== parent[i]) {
      parent[i] = parent[parent[i]];
      i = parent[i];
    }
    return i;
  }
  for (let i = 0; i < enabled.length; i++) {
    for (let j = i + 1; j < enabled.length; j++) {
      if (normalized(enabled[i]) === normalized(enabled[j])) continue;
      const a = vectors[i], b = vectors[j];
      const shared = [...a.v.keys()].filter(t => b.v.has(t)).sort(compare);
      if (!shared.length) continue;
      const score = shared.reduce((n, t) => n + a.v.get(t) * b.v.get(t), 0) / (a.norm * b.norm);
      if (score >= 0.36 || (score >= 0.24 && shared.length >= 2)) {
        parent[find(j)] = find(i);
        edges.push({i, score, shared});
      }
    }
  }
  const groups = groupBy(enabled.map((s, i) => ({s, key: find(i)})), row => row.key);
  const evidence = new Map();
  for (const edge of edges) {
    const key = find(edge.i);
    if (!evidence.has(key)) evidence.set(key, {score: 0, terms: new Set()});
    const e = evidence.get(key);
    e.score = Math.max(e.score, edge.score);
    edge.shared.forEach(t => e.terms.add(t));
  }
  for (const [key, e] of evidence) {
    const group = groups.get(key).map(row => row.s);
    const id = 'overlap:' + group[0].id;
    const shared_terms = [...e.terms].sort((a, b) => idf.get(b) - idf.get(a) || compare(a, b)).slice(0, 5);
    const heavy = group.reduce((a, b) => a.meta_chars >= b.meta_chars ? a : b);
    overlap_groups.push({id, severity: e.score >= 0.42 ? 'high' : 'medium',
      similarity_score: round(Math.min(1, e.score), 4), skill_ids: group.map(s => s.id),
      skill_names: group.map(s => s.name), shared_terms,
      members: group.map(s => pick(s, 'id name root_label meta_chars est_tokens')),
      recommendation: '共享触发词「' + shared_terms.join('、') + '」。建议优先停用开销较大的「' +
        heavy.name + '」（' + heavy.est_tokens + ' tokens），或在描述中注明各自适用的任务。'});
    group.forEach(s => s.conflict_ids.push(id));
  }
  overlap_groups.sort((a, b) => b.similarity_score - a.similarity_score || compare(a.id, b.id));
  return {exact_duplicates, overlap_groups, total_conflict_groups: exact_duplicates.length + overlap_groups.length,
    affected_skill_ids: enabled.filter(s => s.conflict_ids.length).map(s => s.id)};
}

export function analyze(records, options = {}) {
  const settings = {...defaults, ...options};
  const unit = settings.budget_unit, limit = settings['budget_limit_' + unit];
  const roots = new Map();
  let used = 0, chars = 0, tokens = 0;
  const skills = records.slice().sort(orderByLoad).map(row => {
    const s = {...row, ...metadata(row.name, row.description), conflict_ids: [], is_token_killer: false,
      truncation_risk: false, cumulative_cost: 0};
    if (!roots.has(s.root_id)) roots.set(s.root_id, {root_id: s.root_id, root_label: s.root_label,
      total: 0, enabled: 0, meta_chars: 0, est_tokens: 0});
    const root = roots.get(s.root_id);
    root.total++;
    if (s.enabled) {
      used += unit === 'chars' ? s.meta_chars : s.est_tokens;
      chars += s.meta_chars;
      tokens += s.est_tokens;
      root.enabled++;
      root.meta_chars += s.meta_chars;
      root.est_tokens += s.est_tokens;
      s.cumulative_cost = used;
      s.truncation_risk = used > limit;
      s.is_token_killer = s.desc_chars >= settings.token_killer_chars || s.est_tokens >= settings.token_killer_tokens;
    }
    return s;
  });
  const enabled = skills.filter(s => s.enabled);
  const killers = enabled.filter(s => s.is_token_killer).map(s => s.id);
  const risks = enabled.filter(s => s.truncation_risk).map(s => s.id);
  const ratio = used / Math.max(limit, 1);
  const budget = {...settings, budget_limit: limit, total_skills: skills.length, enabled_count: enabled.length,
    disabled_count: skills.length - enabled.length, total_meta_chars: chars, total_est_tokens: tokens,
    total_used: used, usage_ratio: round(ratio, 4), usage_percent: round(ratio * 100, 1),
    status: ratio < 0.75 ? 'healthy' : ratio < 0.95 ? 'warning' : 'critical',
    token_killer_ids: killers, token_killer_count: killers.length, truncation_risk_ids: risks,
    truncated_count: risks.length, per_root_breakdown: [...roots.values()],
    top_consumers: enabled.slice().sort((a, b) => b.meta_chars - a.meta_chars).slice(0, 8)
      .map(s => pick(s, 'id name root_label meta_chars est_tokens desc_chars is_token_killer truncation_risk')),
    ordered_enabled_ids: enabled.map(s => s.id)};
  return {skills, budget, conflicts: conflictReport(skills, enabled)};
}
