import {analyze, defaults, normalizeName} from './analyzer.js';
import {demoContent, demoPath, demoPresets, demoRecords, demoRoots, demoSettings} from './demo-data.js';

const storageKey = 'skilllens_demo_state_v1';
export const storage = {
  get(key) { try { return localStorage.getItem(key); } catch { return null; } },
  set(key, value) { try { localStorage.setItem(key, value); } catch { /* 私密浏览仍可在当前页面体验 */ } },
};
const initial = () => ({flags: {}, settings: {...demoSettings}, roots: demoRoots.map(r => ({...r})), custom: [], history: []});
const uid = () => typeof crypto.randomUUID === 'function' ? crypto.randomUUID() : Date.now().toString(36) + Math.random().toString(36).slice(2);
const copy = value => JSON.parse(JSON.stringify(value));

export function presetIds(preset, skills, settings) {
  if (preset.mode === 'explicit') {
    const ids = new Set(preset.skill_ids || []), names = new Set(preset.skill_names || []);
    return new Set(skills.filter(s => ids.has(s.id) || names.has(s.name)).map(s => s.id));
  }
  if (preset.id === 'enable-all') return new Set(skills.map(s => s.id));
  const primary = new Map();
  for (const s of skills) {
    const key = normalizeName(s.name);
    if (!primary.has(key)) primary.set(key, s);
  }
  const candidates = [...primary.values()];
  const hits = candidates.filter(s => preset.demo_skill_names.includes(s.name));
  if (hits.length >= 2) return new Set(hits.map(s => s.id));
  if (preset.id === 'minimal-core') {
    const all = analyze(candidates.map(s => ({...s, enabled: true})), settings);
    return new Set(all.skills.filter(s => !s.is_token_killer && !s.conflict_ids.length)
      .sort((a, b) => a.meta_chars - b.meta_chars).slice(0, 6).map(s => s.id));
  }
  return new Set(candidates.filter(s => {
    const text = [s.name, s.description, ...(s.tags || [])].join(' ').toLowerCase();
    return preset.keywords.some(w => text.includes(w));
  }).map(s => s.id));
}

function validSettings(options) {
  if (!options || !['chars', 'tokens'].includes(options.budget_unit)) throw Error('预算单位无效');
  for (const key of Object.keys(defaults).filter(k => k !== 'budget_unit')) {
    if (!Number.isSafeInteger(options[key]) || options[key] <= 0) throw Error('预算及阈值必须为正整数');
  }
  return options;
}
class Demo {
  mode = 'demo';
  constructor() {
    this.data = initial();
    try {
      const saved = JSON.parse(storage.get(storageKey));
      if (saved && Array.isArray(saved.roots) && Array.isArray(saved.history) && Array.isArray(saved.custom) &&
          saved.flags && typeof saved.flags === 'object') {
        validSettings(saved.settings);
        this.data = saved;
      }
    } catch { /* 损坏的浏览器配置自动回退到初始示例 */ }
  }
  save() { storage.set(storageKey, JSON.stringify(this.data)); }
  state() {
    const {flags, roots, settings, custom, history} = this.data;
    const active = new Set(roots.filter(r => r.enabled).map(r => r.id));
    const records = demoRecords.filter(s => active.has(s.root_id)).map(s => {
      const enabled = flags[s.id] ?? s.enabled;
      return {...s, enabled, path: demoPath(s, enabled)};
    });
    return {...analyze(records, settings), settings: {...settings}, roots: copy(roots),
      presets: [...demoPresets, ...copy(custom)], undo_stack: history.map(({operations, ...entry}) => entry).reverse()};
  }
  content(id) {
    const s = this.state().skills.find(row => row.id === id);
    if (!s) throw Error('找不到该技能');
    return demoContent(s);
  }
  preview(action) {
    const state = this.state(), sids = new Map(state.skills.map(s => [s.id, s]));
    const targets = new Map(), blocked = [], will_enable = [], will_disable = [];
    let unchanged_count = 0, title;
    if (action.type === 'preset') {
      const preset = state.presets.find(p => p.id === action.preset_id);
      if (!preset) throw Error('找不到该预设');
      const ids = presetIds(preset, state.skills, state.settings);
      for (const s of state.skills) targets.set(s.id, ids.has(s.id));
      title = '切换至' + preset.name;
    } else {
      const ids = action.type === 'batch' ? action.skill_ids : [action.skill_id];
      if (!ids?.length || typeof action.target_enabled !== 'boolean') throw Error('请选择要操作的技能');
      for (const id of ids) targets.set(id, action.target_enabled);
      title = (action.target_enabled ? '启用' : '停用') + '所选技能';
    }
    for (const [id, target] of targets) {
      const s = sids.get(id);
      if (!s) { blocked.push({id, name: id, reason: '技能不存在或目录未参与扫描'}); continue; }
      if (s.enabled === target) { unchanged_count++; continue; }
      (target ? will_enable : will_disable).push({id, name: s.name, root_label: s.root_label, from_path: s.path,
        to_path: demoPath(s, target), meta_chars: s.meta_chars, est_tokens: s.est_tokens});
    }
    const before = state.budget;
    const after = blocked.length ? before : analyze(state.skills.map(s => ({...s, enabled: targets.get(s.id) ?? s.enabled})), state.settings).budget;
    return {action_type: action.type, summary_title: title, will_enable, will_disable, unchanged_count, blocked,
      can_apply: !blocked.length && will_enable.length + will_disable.length > 0, before_budget: before, after_budget: after,
      delta_chars: after.total_meta_chars - before.total_meta_chars, delta_tokens: after.total_est_tokens - before.total_est_tokens,
      preview_id: JSON.stringify([will_enable.map(s => s.id), will_disable.map(s => s.id), before.total_used, state.settings])};
  }
  apply(action) {
    const p = this.preview(action);
    if (p.blocked.length || (action.preview_id && action.preview_id !== p.preview_id)) throw Error('预览已改变，请重新预览');
    const operations = [...p.will_enable.map(s => ({id: s.id, target: true})), ...p.will_disable.map(s => ({id: s.id, target: false}))];
    for (const op of operations) this.data.flags[op.id] = op.target;
    const entry = {id: uid(), timestamp: new Date().toISOString(), label: p.summary_title, moved_count: operations.length};
    if (operations.length) {
      this.data.history.push({...entry, operations});
      this.data.history = this.data.history.slice(-20);
    }
    this.save();
    return {applied: entry, state: this.state()};
  }
  undo() {
    const entry = this.data.history.at(-1);
    if (!entry) throw Error('没有可撤销的操作');
    const visible = new Set(this.state().skills.map(s => s.id));
    if (entry.operations.some(op => !visible.has(op.id))) throw Error('请先恢复相关扫描目录，再撤销本次操作');
    for (const op of entry.operations) this.data.flags[op.id] = !op.target;
    this.data.history.pop();
    this.save();
    return {undone: entry, state: this.state()};
  }
  settings(changes) {
    this.data.settings = validSettings({...this.data.settings, ...changes});
    this.save();
    return this.state();
  }
  preset(data) {
    if (!data.name.trim()) throw Error('请输入预设名称');
    if (demoPresets.some(p => p.id === data.id)) throw Error('内置预设受保护');
    const preset = {...data, id: data.id || 'custom-' + uid(), mode: 'explicit'};
    this.data.custom = [...this.data.custom.filter(p => p.id !== preset.id), preset];
    this.save();
    return this.state();
  }
  deletePreset(id) {
    if (!this.data.custom.some(p => p.id === id)) throw Error('找不到自定义预设');
    this.data.custom = this.data.custom.filter(p => p.id !== id);
    this.save();
    return this.state();
  }
  root(data) {
    const roots = this.data.roots;
    if (data.action === 'add') {
      const path = data.path.trim();
      if (!path || roots.some(r => r.path === path)) throw Error('请输入一个新的示例目录路径');
      roots.push({id: 'custom-' + uid(), path, label: data.label?.trim() || path, order: roots.length,
        enabled: true, exists: false, is_default: false});
    } else {
      const index = roots.findIndex(r => r.id === data.id);
      if (index < 0) throw Error('找不到该目录');
      if (data.action === 'remove') roots.splice(index, 1);
      else roots[index].enabled = !roots[index].enabled;
    }
    this.save();
    return this.state();
  }
  reset() { this.data = initial(); this.save(); return this.state(); }
}

async function request(route, method = 'GET', body, signal) {
  const response = await fetch(new URL('api/' + route, document.baseURI), {
    method, signal, cache: 'no-store', headers: body ? {'Content-Type': 'application/json'} : {},
    body: body ? JSON.stringify(body) : undefined,
  });
  const data = await response.json();
  if (!response.ok) throw Error([data.error || '本地服务请求失败', ...(data.blocked || []).map(b => b.name + ' · ' + b.reason)].join('\n'));
  return data;
}
const local = {
  mode: 'local', state: () => request('state'), content: id => request('skill/content?id=' + encodeURIComponent(id)),
  preview: a => request('actions/preview', 'POST', a), apply: a => request('actions/apply', 'POST', a),
  undo: () => request('actions/undo', 'POST', {}), settings: a => request('settings', 'POST', a),
  root: a => request('roots', 'POST', a), preset: a => request('presets', 'POST', a),
  deletePreset: id => request('presets/' + encodeURIComponent(id), 'DELETE'),
};
export async function connect() {
  const params = new URLSearchParams(location.search);
  if (params.get('mode') === 'demo') return {api: new Demo(), localAvailable: params.get('from') === 'local'};
  const controller = new AbortController();
  const timeout = setTimeout(() => controller.abort(), 800);
  try {
    const health = await request('health', 'GET', undefined, controller.signal);
    if (health.ok === true && health.mode === 'local') return {api: local, localAvailable: true};
  } catch { /* 静态托管、离线或探测超时，使用内置示例。 */ }
  finally { clearTimeout(timeout); }
  return {api: new Demo(), localAvailable: false};
}
