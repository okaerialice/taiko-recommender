const MODES = [
  { id: 1, label: 'osu!taiko' },
  { id: 0, label: 'osu!' },
  { id: 3, label: 'osu!mania' }
];
const MODS = ['NM', 'HD', 'HR', 'DT'];

let dataset = { generatedAt: '', notice: '', items: [] };
let state = { mode: 1, mods: [], starMin: 1, starMax: 10, passMin: 0, sortBy: 'ppPerHour' };

const $ = (id) => document.getElementById(id);

function renderChips() {
  const modes = new Set(dataset.items.map((x) => x.gameMode));
  $('mode-group').innerHTML = '';
  MODES.forEach((m) => {
    const b = document.createElement('button');
    b.type = 'button';
    b.textContent = m.label;
    b.disabled = !modes.has(m.id);
    b.className = state.mode === m.id ? 'active' : '';
    b.onclick = () => { state.mode = m.id; state.mods = []; renderChips(); render(); };
    $('mode-group').appendChild(b);
  });

  $('mod-group').innerHTML = '';
  MODS.forEach((mod) => {
    const b = document.createElement('button');
    b.type = 'button';
    b.textContent = mod;
    b.className = state.mods.includes(mod) ? 'active' : '';
    b.onclick = () => {
      const i = state.mods.indexOf(mod);
      if (i >= 0) state.mods.splice(i, 1); else state.mods.push(mod);
      renderChips(); render();
    };
    $('mod-group').appendChild(b);
  });
}

function filtered() {
  return dataset.items
    .filter((x) => x.gameMode === state.mode)
    .filter((x) => state.mods.length === 0 || state.mods.some((m) => x.mods.includes(m)))
    .filter((x) => x.star >= state.starMin && x.star <= state.starMax)
    .filter((x) => x.passRate * 100 >= state.passMin)
    .sort((a, b) => b[state.sortBy] - a[state.sortBy]);
}

function render() {
  const rows = filtered();
  $('m-count').textContent = String(rows.length);
  $('m-pp').textContent = rows.length ? Math.max(...rows.map((x) => x.ppPerHour)).toFixed(1) : '0';
  $('m-pass').textContent = rows.length
    ? Math.round((rows.reduce((s, x) => s + x.passRate, 0) / rows.length) * 100) + '%'
    : '0%';

  const box = $('rows');
  box.innerHTML = '';
  if (!rows.length) {
    box.innerHTML = '<div class="empty">没有符合条件的谱面，试试放宽筛选条件。</div>';
    return;
  }
  rows.forEach((x) => {
    const el = document.createElement('div');
    el.className = 'item';
    const title = document.createElement('div');
    title.className = 'item-title';
    const link = document.createElement('a');
    link.href = x.url || '#';
    link.target = '_blank';
    link.rel = 'noopener noreferrer';
    link.textContent = `${x.title} · ${x.star.toFixed(2)} ★ · ${x.mods.join('') || 'NM'}`;
    const p = document.createElement('p');
    p.className = 'item-meta';
    p.textContent = `${fmtTime(x.lengthSec)} · ${x.note || ''}`;
    title.append(link, p);

    const stat = document.createElement('div');
    stat.className = 'item-stat';
    stat.textContent = `${Math.round(x.passRate * 100)}% · ≈${x.netPP.toFixed(1)} PP · ${x.ppPerHour.toFixed(1)}/h`;
    el.append(title, stat);
    box.appendChild(el);
  });
}

function fmtTime(sec) {
  const m = Math.floor(sec / 60);
  const s = String(Math.round(sec % 60)).padStart(2, '0');
  return `${m}:${s}`;
}

function bind() {
  $('star-min').oninput = (e) => {
    state.starMin = Number(e.target.value);
    if (state.starMin > state.starMax) { state.starMax = state.starMin; $('star-max').value = String(state.starMax); }
    $('star-val').textContent = `${state.starMin.toFixed(1)} – ${state.starMax.toFixed(1)} ★`;
    render();
  };
  $('star-max').oninput = (e) => {
    state.starMax = Number(e.target.value);
    if (state.starMax < state.starMin) { state.starMin = state.starMax; $('star-min').value = String(state.starMin); }
    $('star-val').textContent = `${state.starMin.toFixed(1)} – ${state.starMax.toFixed(1)} ★`;
    render();
  };
  $('pass-min').oninput = (e) => { state.passMin = Number(e.target.value); $('pass-val').textContent = `${state.passMin}%`; render(); };
  $('sort-by').onchange = (e) => { state.sortBy = e.target.value; render(); };
  $('btn-info').onclick = () => { $('info-modal').hidden = false; };
  $('btn-close').onclick = () => { $('info-modal').hidden = true; };
  $('info-modal').onclick = (e) => { if (e.target === $('info-modal')) $('info-modal').hidden = true; };
}

async function init() {
  try {
    const res = await fetch('data/recommend.json', { cache: 'no-store' });
    if (!res.ok) throw new Error('HTTP ' + res.status);
    dataset = await res.json();
    $('updated').textContent = `数据更新于 ${dataset.generatedAt || '未知'}`;
    $('notice').textContent = dataset.notice || '';
    const modes = dataset.items.map((x) => x.gameMode);
    if (modes.length && !modes.includes(state.mode)) state.mode = modes[0];
  } catch (err) {
    $('updated').textContent = '数据加载失败';
    $('rows').innerHTML = `<div class="empty">无法读取 data/recommend.json（${err.message}）。若直接双击打开 HTML，请改用本地 HTTP 服务，例如 python -m http.server。</div>`;
  }
  bind();
  renderChips();
  render();
}

init();
