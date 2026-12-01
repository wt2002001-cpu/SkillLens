import {connect, storage} from './api.js';
import {chrome, confirmDialog, fmt, inspector, presetDialog, previewDialog, renderView,
  rootsDialog, settingsDialog, visibleSkills} from './ui.js';

const $ = selector => document.querySelector(selector);
const main = $('#main'), dialog = $('#dialog');
const filters = {query: '', root: 'all', status: 'all', sort: 'cost', selected: new Set()};
const viewIds = ['dashboard','skills','conflicts','presets'];
const view = () => viewIds.includes(location.hash.slice(1)) ? location.hash.slice(1) : 'dashboard';
let api, state, localAvailable, pendingAction, deleting, removing, busy = false, toastTimer;
let theme = storage.get('skilllens_theme') || (matchMedia('(prefers-color-scheme: dark)').matches ? 'dark' : 'light');
document.documentElement.dataset.theme = theme;

function render() {
  if (!state) return;
  const ids = new Set(state.skills.map(s => s.id));
  filters.selected = new Set([...filters.selected].filter(id => ids.has(id)));
  if (filters.root !== 'all' && !state.roots.some(r => r.id === filters.root)) filters.root = 'all';
  chrome(state,view(),api.mode,localAvailable,theme);
  main.innerHTML = renderView(view(),state,filters);
  main.setAttribute('aria-busy','false');
  document.title = main.querySelector('h1').textContent + ' · SkillLens';
}
function go(tab) {
  if (view() !== tab) history.pushState(null,'','#' + tab);
  render();
  window.scrollTo({top:0});
}
function show(html, type = '') {
  if (type !== 'preview') pendingAction = null;
  dialog.className = type;
  $('#dialog-body').innerHTML = html;
  if (!dialog.open) dialog.showModal();
  dialog.scrollTop = 0;
  dialog.querySelector('.dialog-content')?.scrollTo(0,0);
}
function notify(message) {
  const el = $('#toast');
  el.textContent = message;
  el.hidden = false;
  clearTimeout(toastTimer);
  toastTimer = setTimeout(() => { el.hidden = true; }, 4000);
}
async function run(work) {
  if (busy) return;
  busy = true;
  try { await work(); }
  catch (error) {
    const message = error?.message || '操作失败，请刷新后重试';
    if (dialog.open) {
      let notice = dialog.querySelector('.error-notice');
      if (!notice) {
        notice = document.createElement('p');
        notice.className = 'blocked error-notice';
        notice.setAttribute('role','alert');
        dialog.querySelector('.dialog-head').after(notice);
      }
      notice.textContent = message;
    } else notify(message);
  } finally { busy = false; }
}
async function preview(action) {
  const p = await api.preview(action);
  pendingAction = {...action, preview_id:p.preview_id};
  show(previewDialog(p),'preview');
}
async function updateLimit(n) {
  state = await api.settings({['budget_limit_' + state.budget.budget_unit]:n});
  render();
}
function resetFilters() {
  Object.assign(filters,{query:'',root:'all',status:'all'});
  $('#search').value = '';
}
async function dispatch(action,id) {
  switch (action) {
    case 'close': dialog.close(); break;
    case 'theme':
      theme = theme === 'dark' ? 'light' : 'dark';
      document.documentElement.dataset.theme = theme;
      storage.set('skilllens_theme',theme);
      render(); break;
    case 'refresh': state = await api.state(); render(); notify('体检结果已更新'); break;
    case 'switch-mode': {
      const url = new URL(location.href);
      if (api.mode === 'local') { url.searchParams.set('mode','demo'); url.searchParams.set('from','local'); }
      else { url.searchParams.delete('mode'); url.searchParams.delete('from'); }
      location.assign(url); break;
    }
    case 'reset': show(confirmDialog('重置示例','恢复 28 个示例的初始启停、预算、预设与撤销记录。','confirm-reset','重置示例')); break;
    case 'confirm-reset': state = api.reset(); filters.selected.clear(); resetFilters(); dialog.close(); go('dashboard'); notify('示例已重置'); break;
    case 'all-skills': resetFilters(); go('skills'); break;
    case 'killers': resetFilters(); filters.status = 'killer'; go('skills'); break;
    case 'conflicts': go('conflicts'); break;
    case 'root-filter': filters.root = id; go('skills'); break;
    case 'roots': show(rootsDialog(state,api.mode==='demo')); break;
    case 'root-toggle':
      state = await api.root({action:'toggle',id}); render(); show(rootsDialog(state,api.mode==='demo')); break;
    case 'root-remove':
      removing = id;
      show(confirmDialog('移除扫描目录','移除「' + state.roots.find(r=>r.id===id).label + '」的扫描配置。磁盘上的文件会保留。','confirm-root-remove','移除目录')); break;
    case 'confirm-root-remove':
      state = await api.root({action:'remove',id:removing}); render(); show(rootsDialog(state,api.mode==='demo')); break;
    case 'settings': show(settingsDialog(state)); break;
    case 'unit': state = await api.settings({budget_unit:id}); render(); break;
    case 'limit': await updateLimit(Number(id)); break;
    case 'inspect': {
      const s = state.skills.find(row=>row.id===id);
      show(inspector(s,await api.content(id)),'drawer'); break;
    }
    case 'copy': {
      const raw = $('#raw-markdown').textContent;
      if (navigator.clipboard?.writeText) await navigator.clipboard.writeText(raw);
      else {
        const field = document.createElement('textarea');
        dialog.append(field); field.value = raw; field.select();
        const copied = document.execCommand('copy'); field.remove();
        if (!copied) throw Error('请在原文区选中并复制文本');
      }
      const copyButton = dialog.querySelector('[data-action="copy"]');
      copyButton.textContent = '已复制'; break;
    }
    case 'toggle': await preview({type:'toggle',skill_id:id,target_enabled:!state.skills.find(s=>s.id===id).enabled}); break;
    case 'batch-on': case 'batch-off':
      await preview({type:'batch',skill_ids:[...filters.selected],target_enabled:action === 'batch-on'}); break;
    case 'dedupe': {
      const g = state.conflicts.exact_duplicates.find(row=>row.id===id);
      await preview({type:'batch',skill_ids:g.skill_ids.slice(1),target_enabled:false}); break;
    }
    case 'preset': await preview({type:'preset',preset_id:id}); break;
    case 'apply': {
      if (!dialog.open || !pendingAction) throw Error('请重新打开操作预览');
      const result = await api.apply(pendingAction);
      state = result.state; filters.selected.clear(); dialog.close(); render();
      notify('已更新 ' + result.applied.moved_count + ' 个技能，可一键撤销'); break;
    }
    case 'undo': {
      const result = await api.undo();
      state = result.state; render(); notify('已撤销「' + result.undone.label + '」'); break;
    }
    case 'new-preset': show(presetDialog(state)); break;
    case 'edit-preset': show(presetDialog(state,state.presets.find(p=>p.id===id))); break;
    case 'import-enabled': {
      const enabled = new Set(state.skills.filter(s=>s.enabled).map(s=>s.id));
      dialog.querySelectorAll('[name="skill"]').forEach(el=>{ el.checked = enabled.has(el.value); }); break;
    }
    case 'delete-preset':
      deleting = id;
      show(confirmDialog('删除自定义预设','删除「' + state.presets.find(p=>p.id===id).name + '」的预设配置。','confirm-delete','删除预设')); break;
    case 'confirm-delete':
      state = await api.deletePreset(deleting); dialog.close(); render(); notify('预设已删除'); break;
  }
}
document.addEventListener('click',event=>{
  const el = event.target.closest('[data-action]');
  if (!el || el.disabled || !api) return;
  event.preventDefault();
  run(()=>dispatch(el.dataset.action,el.dataset.id));
});
dialog.addEventListener('click',event=>{
  if (event.target !== dialog) return;
  const r = dialog.getBoundingClientRect();
  if (event.clientX < r.left || event.clientX > r.right || event.clientY < r.top || event.clientY > r.bottom) dialog.close();
});
// close 事件异步派发，快速重开时应保留新预览。
dialog.addEventListener('close',()=>{ if (!dialog.open) pendingAction = null; });
document.addEventListener('change',event=>{
  const el = event.target;
  if (el.id === 'status-filter') { filters.status = el.value; render(); }
  if (el.id === 'sort-filter') { filters.sort = el.value; render(); }
  if (el.id === 'budget-slider') run(()=>updateLimit(Number(el.value)));
  if (el.id === 'select-all') {
    for (const s of visibleSkills(state,filters)) el.checked ? filters.selected.add(s.id) : filters.selected.delete(s.id);
    render();
  }
  if (el.classList.contains('skill-check')) {
    if (el.checked) filters.selected.add(el.dataset.id); else filters.selected.delete(el.dataset.id);
    render();
  }
});
document.addEventListener('input',event=>{
  if (event.target.id === 'budget-slider') {
    const slider = event.target;
    $('#slider-value').textContent = fmt(slider.value);
    slider.style.setProperty('--progress',100*slider.value/slider.max + '%');
  }
});
$('#search').addEventListener('input',event=>{ filters.query = event.target.value; if (state) go('skills'); });
document.addEventListener('keydown',event=>{
  if (event.key === '/' && !dialog.open && !['INPUT','TEXTAREA','SELECT'].includes(event.target.tagName)) {
    event.preventDefault(); $('#search').focus();
  }
});
document.addEventListener('submit',event=>{
  event.preventDefault();
  const form = event.target, data = new FormData(form);
  run(async ()=>{
    if (form.id === 'root-form') {
      state = await api.root({action:'add',path:data.get('path'),label:data.get('label')});
      render(); show(rootsDialog(state,api.mode==='demo'));
    } else if (form.id === 'preset-form') {
      const payload = {name:data.get('name').trim(),description:data.get('description'),icon:'layers',skill_names:[],skill_ids:data.getAll('skill')};
      if (form.dataset.id) payload.id = form.dataset.id;
      state = await api.preset(payload); dialog.close(); render(); notify('预设已保存');
    } else if (form.id === 'settings-form') {
      const changes = Object.fromEntries([...data].map(([k,v])=>[k,k==='budget_unit' ? v : Number(v)]));
      state = await api.settings(changes); dialog.close(); render(); notify('预算设置已保存');
    }
  });
});
window.addEventListener('hashchange',()=>{ render(); window.scrollTo({top:0}); });
try {
  ({api,localAvailable} = await connect());
  state = await api.state();
  render();
  performance.mark('skilllens-ready');
} catch (error) {
  main.setAttribute('aria-busy','false');
  main.textContent = '无法载入工作台。' + error.message;
  const retry = document.createElement('button');
  retry.className = 'button'; retry.textContent = '重新连接';
  retry.addEventListener('click',()=>location.reload()); main.append(retry);
}
