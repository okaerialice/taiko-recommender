const MODES = [
  { id: 1, label: 'osu!taiko' },
  { id: 0, label: 'osu!' },
  { id: 3, label: 'osu!mania' }
];
const MODS = ['NM', 'HD', 'HR', 'DT', 'HD+HR', 'HD+DT', 'HR+DT', 'HD+HR+DT'];
const SVG_NS = 'http://www.w3.org/2000/svg';
const PERF_KEY = 'taikopicks-perf';
const LANG_KEY = 'taikopicks-lang';

const I18N = {
  zh: {
    htmlLang: 'zh-CN',
    metaTitle: '刷图推荐 · osu!taiko',
    metaDesc: 'osu!taiko 公开刷图推荐：社区通过率 × Modded 星数 × 预计 PP，纯静态无登录。',
    navAria: '页面导航', navFilters: '筛选', navPicks: '推荐', navMethod: '方法', navPersonal: '个人查询',
    perfTitle: '关闭噪点、光斑与动画等重效果，降低渲染负担', perfToggle: '性能模式', perfOn: '性能模式 · 开',
    badgeLoading: '加载中…', badgeSample: '示例数据', badgeLive: '公开数据', badgeError: '加载失败',
    heroLede: '公开 ranked taiko 谱面池，用 <b>社区通过率</b> 与 <b>osu!lazer 公开表现分算法</b>，估算每张谱面在 NM / HD / HR / DT 下的存活率与刷图效率——不用登录，不读取你的任何成绩。',
    asideAria: '数据口径概览',
    asideModVariants: 'Mod 变体', asideModVariantsSub: '基础 4 种 · 复合 4 种组合',
    asideBaseline: '基准准确率', asideBaselineSub: '全连基准估算单次 PP',
    asideZero: '登录与追踪', asideZeroSub: '纯静态公开数据',
    loadErrorTitle: '数据加载失败',
    loadErrorMsg: (m) => `无法读取 data/recommend.json（${m}）。请通过 HTTP 服务访问本站，例如在仓库根目录运行 python -m http.server 8000。`,
    overviewTitle: '池子概览', featuredLabel: '当前筛选 · Candidates', unitMaps: '张谱面',
    noticeSample: '示例数据，仅供界面预览。', noticeZh: '公开数据',
    noticeEn: 'Public community data: pass rate is the aggregate osu! API passcount/playcount (all mods combined, smoothed for small samples). Estimated PP uses the public osu!lazer taiko formula at a full-combo 97% accuracy baseline; not a personalized prediction.',
    updatedLoading: '数据加载中…', updatedFor: (d) => `数据更新于 ${d}`,
    tileMaxPph: '最高 PP / 小时', tileCurrentFilter: '当前筛选结果',
    tileAvgPass: '平均存活率', tilePassFoot: '社区 passcount / playcount',
    tileEntries: '数据条目', tileEntriesFoot: '全 Mod 变体合计',
    tileBaselineLabel: '基准准确率', tileBaselineFoot: '全连 · lazer taiko 公式',
    filtersTitle: '筛选与排序', fieldMode: '模式', modeGroupAria: '游戏模式', resetBtn: '重置筛选',
    modGroupAria: 'Mod 筛选（多选）', modHint: '按所选 Mod 组合取并集（如 HD 不含 HD+HR），不选则全部显示',
    fieldStar: '难度区间', starMinAria: '最低定数', starMaxAria: '最高定数',
    fieldPass: '最低存活率', passMinAria: '最低存活率', fieldSort: '排序依据',
    sortOptPpHour: 'PP / 每小时', sortOptNetPP: '预计 PP', sortOptPassRate: '预计存活率', sortOptStar: '定数',
    sortLabels: { ppPerHour: 'PP / 每小时', netPP: '预计 PP', passRate: '预计存活率', star: '定数' },
    chartTitle: '收益 × 难度', legendMixed: '组合', axisNote: '横轴 定数 ★ · 纵轴 PP / 小时',
    chartAria: '定数与 PP 每小时散点图', chartEmpty: '没有符合筛选条件的谱面',
    chartEmptyNote: '当前筛选结果为空，放宽条件后图表会重新绘制。',
    axisY: 'PP / h', axisX: '定数 ★',
    chartNote: (n, xMin, xMax, yMax) => `当前筛选 ${n} 条 · 横轴定数 ${xMin}–${xMax}★，纵轴 PP / 小时 0–${yMax}；颜色按 Mod 区分，悬停圆点查看谱面详情。`,
    picksTitle: '推荐谱面', thMap: '谱面', thStar: '定数', thPass: '存活率', thPp: '预计 PP', thLen: '时长',
    emptyRow: '没有符合条件的谱面，试试放宽筛选条件。',
    tableSummary: (n) => `当前显示 ${n} 条`,
    sortByDesc: (name) => `按 ${name} 降序`,
    methodTitle: '这些数字怎么来的？',
    method1: '<b>谱面池</b>：<code>scripts/build_dataset.py</code> 通过 osu! API v2 公开 endpoints（client credentials）获取 ranked taiko 谱面：200 张最常玩谱面（按游玩次数，保证社区样本量）+ 120 张高星分层补充（7.2–8.2★ 与 &gt;8.2★ 区间按难度降序扫描后按游玩次数挑选），共 320 张 × 8 种 Mod 组合。',
    method2: '<b>Modded 星数</b>：对 NM / HD / HR / DT 及其 8 种组合分别调用 <code>POST /beatmaps/{id}/attributes</code>，采用真实 <code>star_rating</code>、<code>max_combo</code> 与 <code>mono_stamina_factor</code>。',
    method3: '<b>存活率</b>：来自谱面公开统计 <code>passcount / playcount</code> 的社区通过率，按全池通过率做小样本平滑。公开 API 不提供分 Mod 通过次数，因此这是全 Mod 综合值。',
    method4: '<b>预计 PP</b>：移植 osu!lazer 开源的 <code>TaikoPerformanceCalculator</code> 公式，以「全连 + 97% 准确率」为基准与公开 Modded 属性估算；公开接口未返回的 <code>rhythm_difficulty</code> / <code>consistency_factor</code> 取中性默认，属于可解释的公开口径估算。',
    method5: '<b>PP / 小时</b>：<code>预计 PP ÷ 预计游玩时长</code>，DT 按 1.5 倍速缩短时长。所有数据来自仓库内公开的 <code>data/recommend.json</code>。',
    method6: '<b>隐私</b>：本站是纯静态页面，不收集或存储任何个人成绩、Cookie 或账号凭据，也不会请求任何 osu! 用户授权。',
    footerLeft: '非官方工具 · 数据来自 osu! API v2 公开端点 · <a href="https://github.com/okaerialice/taiko-recommender" target="_blank" rel="noopener noreferrer">源码</a>',
    footerStats: (n, d) => `${n} 条 · ${d}`, dateUnknown: '日期未知',
    toastReset: '已重置筛选条件',
    toastPerfOn: '性能模式已开启：已关闭噪点、光斑与动画',
    toastSaveData: '检测到省流模式，已自动开启性能模式',
    toastLowFps: (fps) => `检测到帧率偏低（约 ${fps} fps），已自动开启性能模式`,
  },
  en: {
    htmlLang: 'en',
    metaTitle: 'TaikoPicks · osu!taiko Beatmap Recommender',
    metaDesc: 'Public osu!taiko beatmap recommender: community pass rate × modded star rating × estimated PP. Static, no login.',
    navAria: 'Page navigation', navFilters: 'Filters', navPicks: 'Picks', navMethod: 'Method', navPersonal: 'Personal',
    perfTitle: 'Disable noise, glow and animations to reduce render cost', perfToggle: 'Performance', perfOn: 'Performance · on',
    badgeLoading: 'Loading…', badgeSample: 'Sample data', badgeLive: 'Public data', badgeError: 'Failed',
    heroLede: 'A public ranked taiko beatmap pool estimating survival rate and farming efficiency under NM / HD / HR / DT using <b>community pass rate</b> and the <b>public osu!lazer performance formula</b> — no login, no access to your scores.',
    asideAria: 'Data methodology overview',
    asideModVariants: 'Mod variants', asideModVariantsSub: '4 basic · 4 stacked combos',
    asideBaseline: 'Baseline accuracy', asideBaselineSub: 'Full-combo single-play PP estimate',
    asideZero: 'Logins & tracking', asideZeroSub: 'Static public data',
    loadErrorTitle: 'Failed to load data',
    loadErrorMsg: (m) => `Could not read data/recommend.json (${m}). Serve the site over HTTP, e.g. run python -m http.server 8000 in the repo root.`,
    overviewTitle: 'Pool snapshot', featuredLabel: 'Current filter · Candidates', unitMaps: 'beatmaps',
    noticeSample: 'Sample data for layout preview only.', noticeZh: 'Public data',
    noticeEn: 'Public community data: pass rate is the aggregate osu! API passcount/playcount (all mods combined, smoothed for small samples). Estimated PP uses the public osu!lazer taiko formula at a full-combo 97% accuracy baseline; not a personalized prediction.',
    updatedLoading: 'Loading data…', updatedFor: (d) => `Data updated ${d}`,
    tileMaxPph: 'Best PP / hour', tileCurrentFilter: 'Current filter',
    tileAvgPass: 'Average pass rate', tilePassFoot: 'Community passcount / playcount',
    tileEntries: 'Data entries', tileEntriesFoot: 'All mod variants combined',
    tileBaselineLabel: 'Baseline accuracy', tileBaselineFoot: 'Full combo · lazer taiko formula',
    filtersTitle: 'Filter & sort', fieldMode: 'Mode', modeGroupAria: 'Game mode', resetBtn: 'Reset filters',
    modGroupAria: 'Mod filter (multi-select)', modHint: 'Union of selected mod combos (HD does not include HD+HR); none selected shows all',
    fieldStar: 'Star range', starMinAria: 'Minimum star rating', starMaxAria: 'Maximum star rating',
    fieldPass: 'Min pass rate', passMinAria: 'Minimum pass rate', fieldSort: 'Sort by',
    sortOptPpHour: 'PP / hour', sortOptNetPP: 'Est. PP', sortOptPassRate: 'Pass rate', sortOptStar: 'Stars',
    sortLabels: { ppPerHour: 'PP / hour', netPP: 'Est. PP', passRate: 'Pass rate', star: 'Stars' },
    chartTitle: 'PP × difficulty', legendMixed: 'Mixed', axisNote: 'X: star rating ★ · Y: PP / hour',
    chartAria: 'Scatter plot of star rating vs PP per hour', chartEmpty: 'No beatmaps match the filters',
    chartEmptyNote: 'No results for the current filters; the chart redraws when you widen them.',
    axisY: 'PP / h', axisX: 'Stars ★',
    chartNote: (n, xMin, xMax, yMax) => `${n} entries shown · star range ${xMin}–${xMax}★, PP/hour 0–${yMax}; colors distinguish mods, hover a dot for details.`,
    picksTitle: 'Recommended maps', thMap: 'Beatmap', thStar: 'Stars', thPass: 'Pass rate', thPp: 'Est. PP', thLen: 'Length',
    emptyRow: 'No beatmaps match these filters. Try widening them.',
    tableSummary: (n) => `Showing ${n} entries`,
    sortByDesc: (name) => `Sorted by ${name} (desc)`,
    methodTitle: 'How these numbers are made?',
    method1: '<b>Beatmap pool</b>: <code>scripts/build_dataset.py</code> fetches ranked taiko beatmaps via public osu! API v2 endpoints (client credentials): the 200 most-played maps (by play count, for solid community samples) plus a 120-map high-star stratified supplement (scanned by <code>difficulty_desc</code> and picked by play count from the 7.2–8.2★ and &gt;8.2★ bands) — 320 beatmaps × 8 mod combinations.',
    method2: '<b>Modded stars</b>: calls <code>POST /beatmaps/{id}/attributes</code> for NM / HD / HR / DT and all 8 mod combinations, using the real <code>star_rating</code>, <code>max_combo</code> and <code>mono_stamina_factor</code>.',
    method3: '<b>Pass rate</b>: community aggregate <code>passcount / playcount</code> from public beatmap stats, smoothed toward the pool-wide rate. The public API does not expose per-mod pass counts, so this is an all-mod aggregate.',
    method4: '<b>Estimated PP</b>: ports the open-source osu!lazer <code>TaikoPerformanceCalculator</code> formula at full combo + 97% accuracy using public modded attributes; fields the public API does not return (<code>rhythm_difficulty</code> / <code>consistency_factor</code>) use neutral defaults — an explainable public-data estimate.',
    method5: '<b>PP / hour</b>: <code>estimated PP ÷ estimated play time</code>, with DT shortening duration by 1.5×. All data lives in the public <code>data/recommend.json</code>.',
    method6: '<b>Privacy</b>: this site is fully static; it collects or stores no personal scores, cookies or credentials and requests no osu! user authorization.',
    footerLeft: 'Unofficial tool · Data from public osu! API v2 endpoints · <a href="https://github.com/okaerialice/taiko-recommender" target="_blank" rel="noopener noreferrer">Source</a>',
    footerStats: (n, d) => `${n} entries · ${d}`, dateUnknown: 'unknown date',
    toastReset: 'Filters reset',
    toastPerfOn: 'Performance mode on: noise, glow and animations disabled',
    toastSaveData: 'Data-saver detected: performance mode enabled automatically',
    toastLowFps: (fps) => `Low frame rate (~${fps} fps): performance mode enabled automatically`,
  }
};

function detectLang() {
  try {
    const param = new URLSearchParams(location.search).get('lang');
    if (param === 'en' || param === 'zh') return param;
    const saved = localStorage.getItem(LANG_KEY);
    if (saved === 'en' || saved === 'zh') return saved;
  } catch { /* ignore */ }
  return 'zh';
}

let lang = detectLang();
const t = () => I18N[lang];

const DEFAULT_STATE = { mode: 1, mods: [], starMin: 1, starMax: 10, passMin: 0, sortBy: 'ppPerHour' };
let dataset = { generatedAt: '', notice: '', items: [] };
let state = { ...DEFAULT_STATE, mods: [] };
let datasetLoaded = false;
// Star slider bounds are derived from the loaded dataset so real data below
// 1★ (or above 10★) is never silently filtered out by hard-coded limits.
let starBounds = { min: DEFAULT_STATE.starMin, max: DEFAULT_STATE.starMax };

const $ = (id) => document.getElementById(id);
const numberFormat = new Intl.NumberFormat('en-US');
const prefersReducedMotion = window.matchMedia?.('(prefers-reduced-motion: reduce)').matches ?? false;

/* ---- i18n ---------------------------------------------------------------- */

function applyStaticI18n() {
  const L = t();
  document.documentElement.lang = L.htmlLang;
  document.title = L.metaTitle;
  document.querySelectorAll('[data-i18n]').forEach((el) => {
    const v = L[el.getAttribute('data-i18n')];
    if (typeof v === 'string') el.textContent = v;
  });
  document.querySelectorAll('[data-i18n-html]').forEach((el) => {
    const v = L[el.getAttribute('data-i18n-html')];
    if (typeof v === 'string') el.innerHTML = v;
  });
  const attrMap = [
    ['data-i18n-title', 'title'],
    ['data-i18n-aria', 'aria-label']
  ];
  attrMap.forEach(([attr, target]) => {
    document.querySelectorAll(`[${attr}]`).forEach((el) => {
      const v = L[el.getAttribute(attr)];
      if (typeof v === 'string') el.setAttribute(target, v);
    });
  });
  const meta = document.querySelector('meta[data-i18n-meta="metaDesc"]');
  if (meta) meta.setAttribute('content', L.metaDesc);
  document.querySelectorAll('[data-lang-btn]').forEach((btn) => {
    const active = btn.getAttribute('data-lang-btn') === lang;
    btn.classList.toggle('active', active);
    btn.setAttribute('aria-pressed', String(active));
  });
}

function noticeText() {
  const L = t();
  if (lang === 'en') return dataset.noticeEn || L.noticeEn;
  return dataset.notice || L.noticeZh;
}

function refreshDatasetTexts() {
  const L = t();
  const date = dataset.generatedAt || L.dateUnknown;
  $('updated').textContent = L.updatedFor(dataset.generatedAt || L.dateUnknown);
  $('notice').textContent = noticeText();
  $('method-note').textContent = noticeText();
  const badge = $('mode-badge');
  const isSample = /示例/.test(dataset.notice || '');
  badge.textContent = isSample ? L.badgeSample : L.badgeLive;
  badge.classList.remove('demo', 'live');
  badge.classList.add(isSample ? 'demo' : 'live');
  $('footer-stats').textContent = L.footerStats(dataset.items.length, date);
}

function setLang(next, opts = {}) {
  if (next !== 'zh' && next !== 'en') return;
  lang = next;
  try {
    localStorage.setItem(LANG_KEY, lang);
  } catch { /* storage may be unavailable */ }
  if (opts.updateUrl !== false) {
    try {
      const url = new URL(location.href);
      url.searchParams.set('lang', lang);
      history.replaceState(null, '', url.toString());
    } catch { /* history API unavailable */ }
  }
  applyStaticI18n();
  applyPerf(document.body.classList.contains('lite'), false);
  if (datasetLoaded) {
    refreshDatasetTexts();
    render();
  }
}

/* ---- helpers ------------------------------------------------------------- */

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
    const L = t();
    toggle.setAttribute('aria-pressed', String(lite));
    toggle.textContent = lite ? L.perfOn : L.perfToggle;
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
    showToast(t().toastSaveData);
    return;
  }
  setTimeout(async () => {
    if (readPerfPreference() !== null || document.body.classList.contains('lite')) return;
    const result = await measureFrameRate();
    if (readPerfPreference() !== null || document.body.classList.contains('lite')) return;
    if (result.fps < 42 || result.longRatio > 0.35) {
      applyPerf(true, false);
      showToast(t().toastLowFps(Math.max(1, Math.round(result.fps))));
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
  const L = t();
  const svg = $('pp-chart');
  while (svg.firstChild) svg.removeChild(svg.firstChild);
  const W = 760;
  const H = 290;
  const PAD_L = 50;
  const R = 16;
  const T = 18;
  const B = 36;
  const plotW = W - PAD_L - R;
  const plotH = H - T - B;

  if (!rows.length) {
    const empty = svgEl('text', { x: W / 2, y: H / 2, 'text-anchor': 'middle', class: 'chart-empty' });
    empty.textContent = L.chartEmpty;
    svg.appendChild(empty);
    $('chart-note').textContent = L.chartEmptyNote;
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
  const sx = (v) => PAD_L + ((v - xMin) / (xMax - xMin)) * plotW;
  const sy = (v) => T + plotH - (v / yMax) * plotH;

  for (let i = 0; i <= 4; i++) {
    const value = (yMax * i) / 4;
    const y = sy(value);
    svg.appendChild(svgEl('line', { x1: PAD_L, x2: PAD_L + plotW, y1: y, y2: y, class: i === 0 ? 'chart-axis' : 'chart-grid' }));
    const label = svgEl('text', { x: PAD_L - 8, y: y + 3, 'text-anchor': 'end', class: 'chart-label' });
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

  const yTitle = svgEl('text', { x: PAD_L - 8, y: T - 6, 'text-anchor': 'start', class: 'chart-label' });
  yTitle.textContent = L.axisY;
  svg.appendChild(yTitle);
  const xTitle = svgEl('text', { x: PAD_L + plotW, y: H - 6, 'text-anchor': 'end', class: 'chart-label' });
  xTitle.textContent = L.axisX;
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

  $('chart-note').textContent = L.chartNote(rows.length, xMin.toFixed(1), xMax.toFixed(1), fmtAxis(yMax));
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
    td.textContent = t().emptyRow;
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
  const L = t();
  const rows = filtered();
  $('m-count').textContent = String(rows.length);
  $('m-pp').textContent = rows.length ? Math.max(...rows.map((x) => x.ppPerHour)).toFixed(1) : '0';
  $('m-pass').textContent = rows.length
    ? `${Math.round((rows.reduce((s, x) => s + x.passRate, 0) / rows.length) * 100)}%`
    : '0%';
  $('table-summary').textContent = L.tableSummary(rows.length);
  $('table-sort-label').textContent = L.sortByDesc(L.sortLabels[state.sortBy] || state.sortBy);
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
  document.querySelectorAll('[data-lang-btn]').forEach((btn) => {
    btn.onclick = () => setLang(btn.getAttribute('data-lang-btn'));
  });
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
    showToast(t().toastReset);
  };
  $('perf-toggle').onclick = () => {
    const lite = !document.body.classList.contains('lite');
    applyPerf(lite, true);
    if (lite) showToast(t().toastPerfOn);
  };
}

function showLoadError(message) {
  $('load-error').classList.remove('hidden');
  $('load-error-message').textContent = message;
  $('mode-badge').textContent = t().badgeError;
  $('updated').textContent = t().loadErrorTitle;
}

async function init() {
  applyStaticI18n();
  bind();
  initPerformance();
  watchReveals();
  try {
    const res = await fetch('data/recommend.json', { cache: 'no-store' });
    if (!res.ok) throw new Error(`HTTP ${res.status}`);
    dataset = await res.json();
    if (!Array.isArray(dataset.items)) dataset.items = [];
    datasetLoaded = true;

    $('m-total').textContent = numberFormat.format(dataset.items.length);
    const modVariantEl = $('m-mod-variants');
    if (modVariantEl) {
      const comboCount = new Set(dataset.items.map(modLabel)).size;
      modVariantEl.textContent = String(comboCount).padStart(2, '0');
    }

    const modes = dataset.items.map((x) => x.gameMode);
    if (modes.length && !modes.includes(state.mode)) state.mode = modes[0];
    applyStarBounds();
    syncFilterInputs();
    refreshDatasetTexts();
    renderChips();
    render();
    watchReveals();
  } catch (err) {
    showLoadError(t().loadErrorMsg(err.message));
    renderChips();
    render();
  }
}

init();
