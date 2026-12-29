const MODES = [
  { id: 1, label: 'osu!taiko' },
  { id: 0, label: 'osu!' },
  { id: 3, label: 'osu!mania' }
];
const MODS = ['NM', 'HD', 'HR', 'DT', 'HD+HR', 'HD+DT', 'HR+DT', 'HD+HR+DT'];
const SORT_LABELS = {
  ppPerHour: 'PP / 每小时',
  netPP: '预计 PP',
  passRate: '预计存活率',
  star: '定数'
};
const SVG_NS = 'http://www.w3.org/2000/svg';
const PERF_KEY = 'taikopicks-perf';

const DEFAULT_STATE = { mode: 1, mods: [], starMin: 1, starMax: 10, passMin: 0, sortBy: 'ppPerHour' };
let dataset = { generatedAt: '', notice: '', items: [] };
let state = { ...DEFAULT_STATE, mods: [] };
// Star slider bounds are derived from the loaded dataset so real data below
// 1★ (or above 10★) is never silently filtered out by hard-coded limits.
let starBounds = { min: DEFAULT_STATE.starMin, max: DEFAULT_STATE.starMax };

const $ = (id) => document.getElementById(id);
const numberFormat = new Intl.NumberFormat('en-US');
const prefersReducedMotion = window.matchMedia?.('(prefers-reduced-motion: reduce)').matches ?? false;

function effectiveMods(item) {
  return Array.isArray(item.mods) && item.mods.length ? item.mods : ['NM'];
}

function modLabel(item) {
  const mods = effectiveMods(item);
  return mods.join('+');
}

function modClass(item) {
  const mods = effectiveMods(item);
  if (mods.length === 1 && ['NM', 'HD', 'HR', 'DT'].includes(mods[0])) return `mod-${mods[0].toLowerCase()}`;
  return 'mod-mixed';
}

function fmtTime(sec) {
  const total = Math.max(0, Math.round(Number(sec) || 0));
  const m = Math.floor(total / 60);
  const s = String(total % 60).padStart(2, '0');
  return `${m}:${s}`;
}

function fmtAxis(value) {
  if (value >= 100) return String(Math.round(value));
  if (value >= 10) return value.toFixed(0);
  return value.toFixed(1);
}

/* ---- reveal-on-scroll ---------------------------------------------------- */

const revealObserver =
  'IntersectionObserver' in window
    ? new IntersectionObserver(
        (entries, observer) => {
          for (const entry of entries) {
            if (!entry.isIntersecting) continue;
            entry.target.classList.add('in');
            observer.unobserve(entry.target);
          }
        },
        // threshold 0 (any visible pixel counts): a fixed ratio like 0.06 can
        // never be reached by tall elements (e.g. a real-data table with
        // hundreds of rows), which would leave them permanently hidden.
        { threshold: 0, rootMargin: '0px 0px -30px 0px' }
      )
    : null;

function watchReveals() {
  const targets = document.querySelectorAll('.reveal:not(.in)');
  for (const target of targets) {
    if (document.body.classList.contains('lite') || prefersReducedMotion || !revealObserver) {
      target.classList.add('in');
    } else {
      revealObserver.observe(target);
    }
  }
}

/* ---- performance mode ---------------------------------------------------- */

let glowPending = false;
let glowTarget = null;
let glowPoint = { x: 0, y: 0 };
let toastTimer = null;

function showToast(message) {
  const toast = $('toast');
  if (!toast) return;
  toast.textContent = message;
  toast.classList.add('show');
  clearTimeout(toastTimer);
  toastTimer = setTimeout(() => toast.classList.remove('show'), 4200);
}

function applyPerf(lite, persist) {
  document.body.classList.toggle('lite', lite);
  const toggle = $('perf-toggle');
  if (toggle) {
    toggle.setAttribute('aria-pressed', String(lite));
    toggle.textContent = lite ? '性能模式 · 开' : '性能模式';
  }
  if (persist) {
    try {
      localStorage.setItem(PERF_KEY, lite ? 'lite' : 'full');
    } catch {
      /* storage may be unavailable */
    }
  }
  if (lite) {
    for (const node of document.querySelectorAll('.reveal:not(.in)')) node.classList.add('in');
  }
}

function readPerfPreference() {
  try {
    return localStorage.getItem(PERF_KEY);
  } catch {
    return null;
  }
}

function measureFrameRate(durationMs = 2400) {
  return new Promise((resolve) => {
    if (!('requestAnimationFrame' in window) || prefersReducedMotion) {
      resolve({ fps: 60, longRatio: 0 });
      return;
    }
    let frames = 0;
    let longFrames = 0;
    let start = 0;
    let last = 0;
    function step(timestamp) {
      if (!start) {
        start = timestamp;
        last = timestamp;
      }
      const delta = timestamp - last;
      last = timestamp;
      if (delta > 34) longFrames++;
      frames++;
      if (timestamp - start < durationMs) {
        requestAnimationFrame(step);
      } else {
        resolve({
          fps: (frames - 1) / ((timestamp - start) / 1000),
          longRatio: longFrames / Math.max(frames, 1)
        });
      }
    }
    requestAnimationFrame(step);
  });
}

function initPerformance() {
  const stored = readPerfPreference();
  if (stored === 'lite') {
    applyPerf(true, false);
    return;
  }
  if (stored === 'full') {
    applyPerf(false, false);
    return;
  }
  if (navigator.connection?.saveData) {
    applyPerf(true, false);
    showToast('检测到省流模式，已自动开启性能模式');
    return;
  }
  setTimeout(async () => {
    if (readPerfPreference() !== null || document.body.classList.contains('lite')) return;
    const result = await measureFrameRate();
    if (readPerfPreference() !== null || document.body.classList.contains('lite')) return;
    if (result.fps < 42 || result.longRatio > 0.35) {
      applyPerf(true, false);
      showToast(`检测到帧率偏低（约 ${Math.max(1, Math.round(result.fps))} fps），已自动开启性能模式`);
    }
  }, 1400);
}

document.addEventListener(
  'pointermove',
  (event) => {
    if (document.body.classList.contains('lite')) return;
    const panel = event.target?.closest?.('.panel');
    if (!panel) return;
    glowTarget = panel;
    glowPoint = { x: event.clientX, y: event.clientY };
    if (glowPending) return;
    glowPending = true;
    requestAnimationFrame(() => {
      glowPending = false;
      if (!glowTarget || document.body.classList.contains('lite')) return;
      const rect = glowTarget.getBoundingClientRect();
      glowTarget.style.setProperty('--mx', `${glowPoint.x - rect.left}px`);
      glowTarget.style.setProperty('--my', `${glowPoint.y - rect.top}px`);
    });
  },
  { passive: true }
);

/* ---- filtering ----------------------------------------------------------- */

function filtered() {
  return dataset.items
    .filter((x) => x.gameMode === state.mode)
    .filter((x) => state.mods.length === 0 || state.mods.some((m) => modLabel(x) === m))
    .filter((x) => x.star >= state.starMin && x.star <= state.starMax)
    .filter((x) => x.passRate * 100 >= state.passMin)
    .sort((a, b) => b[state.sortBy] - a[state.sortBy]);
}

function renderChips() {
  const availableModes = new Set(dataset.items.map((x) => x.gameMode));
  const modeBox = $('mode-group');
  modeBox.innerHTML = '';
  MODES.forEach((m) => {
    const b = document.createElement('button');
    b.type = 'button';
    b.className = `seg${state.mode === m.id ? ' active' : ''}`;
    b.textContent = m.label;
    b.disabled = !availableModes.has(m.id);
    b.onclick = () => {
      state.mode = m.id;
      state.mods = [];
      renderChips();
      render();
    };
    modeBox.appendChild(b);
  });

  const modBox = $('mod-group');
  modBox.innerHTML = '';
  MODS.forEach((mod) => {
    const b = document.createElement('button');
    b.type = 'button';
    b.className = `chip${state.mods.includes(mod) ? ' active' : ''}`;
    b.textContent = mod;
    b.setAttribute('aria-pressed', String(state.mods.includes(mod)));
    b.onclick = () => {
      const i = state.mods.indexOf(mod);
      if (i >= 0) state.mods.splice(i, 1);
      else state.mods.push(mod);
      renderChips();
      render();
    };
    modBox.appendChild(b);
  });
}

/* ---- chart --------------------------------------------------------------- */

function svgEl(tag, attrs = {}) {
  const el = document.createElementNS(SVG_NS, tag);
  for (const [key, value] of Object.entries(attrs)) el.setAttribute(key, String(value));
  return el;
}

function niceMax(value) {
  if (!(value > 0)) return 1;
  const exp = Math.floor(Math.log10(value));
  const fraction = value / 10 ** exp;
  const nice = fraction <= 1 ? 1 : fraction <= 2 ? 2 : fraction <= 5 ? 5 : 10;
  return nice * 10 ** exp;
}

function renderChart(rows) {
  const svg = $('pp-chart');
  while (svg.firstChild) svg.removeChild(svg.firstChild);
  const W = 760;
  const H = 290;
  const L = 50;
  const R = 16;
  const T = 18;
  const B = 36;
  const plotW = W - L - R;
  const plotH = H - T - B;

  if (!rows.length) {
    const empty = svgEl('text', { x: W / 2, y: H / 2, 'text-anchor': 'middle', class: 'chart-empty' });
    empty.textContent = '没有符合筛选条件的谱面';
    svg.appendChild(empty);
    $('chart-note').textContent = '当前筛选结果为空，放宽条件后图表会重新绘制。';
    return;
  }

  const stars = rows.map((r) => r.star);
  const pphs = rows.map((r) => r.ppPerHour);
  let xMin = Math.min(...stars);
  let xMax = Math.max(...stars);
  if (xMax - xMin < 0.5) {
    const mid = (xMin + xMax) / 2;
    xMin = mid - 0.25;
    xMax = mid + 0.25;
  } else {
    const pad = (xMax - xMin) * 0.06;
    xMin = Math.max(0, xMin - pad);
    xMax += pad;
  }
  const yMax = niceMax(Math.max(...pphs, 0.1) * 1.08);
  const sx = (v) => L + ((v - xMin) / (xMax - xMin)) * plotW;
  const sy = (v) => T + plotH - (v / yMax) * plotH;

  for (let i = 0; i <= 4; i++) {
    const value = (yMax * i) / 4;
    const y = sy(value);
    svg.appendChild(svgEl('line', { x1: L, x2: L + plotW, y1: y, y2: y, class: i === 0 ? 'chart-axis' : 'chart-grid' }));
    const label = svgEl('text', { x: L - 8, y: y + 3, 'text-anchor': 'end', class: 'chart-label' });
    label.textContent = fmtAxis(value);
    svg.appendChild(label);
  }

  for (let i = 0; i <= 4; i++) {
    const value = xMin + ((xMax - xMin) * i) / 4;
    const x = sx(value);
    svg.appendChild(svgEl('line', { x1: x, x2: x, y1: T, y2: T + plotH, class: 'chart-grid' }));
    const label = svgEl('text', { x, y: T + plotH + 16, 'text-anchor': 'middle', class: 'chart-label' });
    label.textContent = value.toFixed(1);
    svg.appendChild(label);
  }

  const yTitle = svgEl('text', { x: L - 8, y: T - 6, 'text-anchor': 'start', class: 'chart-label' });
  yTitle.textContent = 'PP / h';
  svg.appendChild(yTitle);
  const xTitle = svgEl('text', { x: L + plotW, y: H - 6, 'text-anchor': 'end', class: 'chart-label' });
  xTitle.textContent = '定数 ★';
  svg.appendChild(xTitle);

  const radius = rows.length > 40 ? 3.5 : 5;
  rows.forEach((r) => {
    const mods = effectiveMods(r);
    const cls = mods.length === 1 && ['NM', 'HD', 'HR', 'DT'].includes(mods[0]) ? mods[0].toLowerCase() : 'mixed';
    const dot = svgEl('circle', {
      cx: sx(r.star).toFixed(1),
      cy: sy(r.ppPerHour).toFixed(1),
      r: radius,
      class: `chart-dot ${cls}`
    });
    const title = svgEl('title');
    title.textContent = `${r.title} · ${r.star.toFixed(2)}★ · ${modLabel(r)} · ${Math.round(r.passRate * 100)}% · ≈${r.netPP.toFixed(1)} PP · ${r.ppPerHour.toFixed(1)}/h`;
    dot.appendChild(title);
    svg.appendChild(dot);
  });

  $('chart-note').textContent = `当前筛选 ${rows.length} 条 · 横轴定数 ${xMin.toFixed(1)}–${xMax.toFixed(1)}★，纵轴 PP / 小时 0–${fmtAxis(yMax)}；颜色按 Mod 区分，悬停圆点查看谱面详情。`;
}

/* ---- table --------------------------------------------------------------- */

function passClass(rate) {
  if (rate >= 0.9) return 'good';
  if (rate >= 0.75) return 'warn';
  return 'bad';
}

function safeBeatmapUrl(url, id) {
  const fallback = `https://osu.ppy.sh/beatmaps/${encodeURIComponent(id)}`;
  return typeof url === 'string' && url.startsWith('https://osu.ppy.sh/') ? url : fallback;
}

function renderTable(rows) {
  const box = $('rows');
  box.innerHTML = '';
  if (!rows.length) {
    const tr = document.createElement('tr');
    tr.className = 'empty-row';
    const td = document.createElement('td');
    td.colSpan = 8;
    td.textContent = '没有符合条件的谱面，试试放宽筛选条件。';
    tr.appendChild(td);
    box.appendChild(tr);
    return;
  }

  rows.forEach((x, index) => {
    const tr = document.createElement('tr');
    tr.style.animationDelay = `${Math.min(index, 12) * 45}ms`;

    const tdIdx = document.createElement('td');
    tdIdx.className = 'col-index';
    tdIdx.textContent = String(index + 1).padStart(2, '0');
    tr.appendChild(tdIdx);

    const tdMap = document.createElement('td');
    tdMap.className = 'col-map';
    const link = document.createElement('a');
    link.className = 'map-title';
    link.href = safeBeatmapUrl(x.url, x.id);
    link.target = '_blank';
    link.rel = 'noopener noreferrer';
    link.textContent = x.title || `Beatmap ${x.id}`;
    const sub = document.createElement('span');
    sub.className = 'map-sub';
    sub.textContent = x.note || '';
    tdMap.append(link, sub);
    tr.appendChild(tdMap);

    const tdStar = document.createElement('td');
    tdStar.className = 'num';
    const star = document.createElement('span');
    star.className = 'star-value';
    star.textContent = `${Number(x.star).toFixed(2)}★`;
    tdStar.appendChild(star);
    tr.appendChild(tdStar);

    const tdMod = document.createElement('td');
    const pill = document.createElement('span');
    pill.className = `mod-pill ${modClass(x)}`;
    pill.textContent = modLabel(x);
    tdMod.appendChild(pill);
    tr.appendChild(tdMod);

    const tdPass = document.createElement('td');
    tdPass.className = 'num';
    const chance = document.createElement('span');
    chance.className = `chance ${passClass(x.passRate)}`;
    const pct = Math.max(0, Math.min(100, Math.round(x.passRate * 100)));
    const b = document.createElement('b');
    b.textContent = `${pct}%`;
    const bar = document.createElement('span');
    bar.className = 'chance-bar';
    const fill = document.createElement('i');
    fill.style.width = `${pct}%`;
    bar.appendChild(fill);
    chance.append(b, bar);
    tdPass.appendChild(chance);
    tr.appendChild(tdPass);

    const tdPp = document.createElement('td');
    tdPp.className = 'num';
    const pp = document.createElement('span');
    pp.className = 'pp-value';
    pp.textContent = `≈ ${Number(x.netPP).toFixed(1)}`;
    tdPp.appendChild(pp);
    tr.appendChild(tdPp);

    const tdPph = document.createElement('td');
    tdPph.className = 'num';
    const pph = document.createElement('span');
    pph.className = 'pph-value';
    pph.textContent = Number(x.ppPerHour).toFixed(1);
    tdPph.appendChild(pph);
    tr.appendChild(tdPph);

    const tdLen = document.createElement('td');
    tdLen.className = 'num';
    const len = document.createElement('span');
    len.className = 'len-value';
    len.textContent = fmtTime(x.lengthSec);
    tdLen.appendChild(len);
    tr.appendChild(tdLen);

    box.appendChild(tr);
  });
}

/* ---- render -------------------------------------------------------------- */

function render() {
  const rows = filtered();
  $('m-count').textContent = String(rows.length);
  $('m-pp').textContent = rows.length ? Math.max(...rows.map((x) => x.ppPerHour)).toFixed(1) : '0';
  $('m-pass').textContent = rows.length
    ? `${Math.round((rows.reduce((s, x) => s + x.passRate, 0) / rows.length) * 100)}%`
    : '0%';
  $('table-summary').textContent = `当前显示 ${rows.length} 条`;
  $('table-sort-label').textContent = `按 ${SORT_LABELS[state.sortBy] || state.sortBy} 降序`;
  renderChart(rows);
  renderTable(rows);
}

/* ---- events & init ------------------------------------------------------- */

function syncFilterInputs() {
  $('star-min').value = String(state.starMin);
  $('star-max').value = String(state.starMax);
  $('pass-min').value = String(state.passMin);
  $('sort-by').value = state.sortBy;
  $('star-val').textContent = `${state.starMin.toFixed(1)} – ${state.starMax.toFixed(1)} ★`;
  $('pass-val').textContent = `${state.passMin}%`;
}

function applyStarBounds() {
  const stars = dataset.items.map((x) => Number(x.star)).filter(Number.isFinite);
  if (!stars.length) return;
  starBounds = {
    min: Math.max(0, Math.floor(Math.min(...stars) * 10) / 10),
    max: Math.ceil(Math.max(...stars) * 10) / 10
  };
  for (const el of [$('star-min'), $('star-max')]) {
    el.min = String(starBounds.min);
    el.max = String(starBounds.max);
  }
  state.starMin = starBounds.min;
  state.starMax = starBounds.max;
}

function bind() {
  $('star-min').oninput = (e) => {
    state.starMin = Number(e.target.value);
    if (state.starMin > state.starMax) {
      state.starMax = state.starMin;
      $('star-max').value = String(state.starMax);
    }
    $('star-val').textContent = `${state.starMin.toFixed(1)} – ${state.starMax.toFixed(1)} ★`;
    render();
  };
  $('star-max').oninput = (e) => {
    state.starMax = Number(e.target.value);
    if (state.starMax < state.starMin) {
      state.starMin = state.starMax;
      $('star-min').value = String(state.starMin);
    }
    $('star-val').textContent = `${state.starMin.toFixed(1)} – ${state.starMax.toFixed(1)} ★`;
    render();
  };
  $('pass-min').oninput = (e) => {
    state.passMin = Number(e.target.value);
    $('pass-val').textContent = `${state.passMin}%`;
    render();
  };
  $('sort-by').onchange = (e) => {
    state.sortBy = e.target.value;
    render();
  };
  $('btn-reset').onclick = () => {
    const available = dataset.items.map((x) => x.gameMode);
    const firstMode = available.includes(state.mode) ? state.mode : (available[0] ?? DEFAULT_STATE.mode);
    state = { ...DEFAULT_STATE, mode: firstMode, mods: [], starMin: starBounds.min, starMax: starBounds.max };
    syncFilterInputs();
    renderChips();
    render();
    showToast('已重置筛选条件');
  };
  $('perf-toggle').onclick = () => {
    const lite = !document.body.classList.contains('lite');
    applyPerf(lite, true);
    if (lite) showToast('性能模式已开启：已关闭噪点、光斑与动画');
  };
}

function showLoadError(message) {
  $('load-error').classList.remove('hidden');
  $('load-error-message').textContent = message;
  $('mode-badge').textContent = '加载失败';
  $('updated').textContent = '数据加载失败';
}

async function init() {
  bind();
  initPerformance();
  watchReveals();
  try {
    const res = await fetch('data/recommend.json', { cache: 'no-store' });
    if (!res.ok) throw new Error(`HTTP ${res.status}`);
    dataset = await res.json();
    if (!Array.isArray(dataset.items)) dataset.items = [];

    $('updated').textContent = `数据更新于 ${dataset.generatedAt || '未知'}`;
    $('notice').textContent = dataset.notice || '公开数据';
    $('m-total').textContent = numberFormat.format(dataset.items.length);
    const modVariantEl = $('m-mod-variants');
    if (modVariantEl) {
      const comboCount = new Set(dataset.items.map(modLabel)).size;
      modVariantEl.textContent = String(comboCount).padStart(2, '0');
    }
    $('method-note').textContent = dataset.notice || '';

    const badge = $('mode-badge');
    const isSample = /示例/.test(dataset.notice || '');
    badge.textContent = isSample ? '示例数据' : '公开数据';
    badge.classList.add(isSample ? 'demo' : 'live');
    $('footer-stats').textContent = `${dataset.items.length} 条 · ${dataset.generatedAt || '日期未知'}`;

    const modes = dataset.items.map((x) => x.gameMode);
    if (modes.length && !modes.includes(state.mode)) state.mode = modes[0];
    applyStarBounds();
    syncFilterInputs();
    renderChips();
    render();
    watchReveals();
  } catch (err) {
    showLoadError(
      `无法读取 data/recommend.json（${err.message}）。请通过 HTTP 服务访问本站，例如在仓库根目录运行 python -m http.server 8000。`
    );
    renderChips();
    render();
  }
}

init();
