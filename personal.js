/* Personal analysis page — talks to /api/analyze (local credentialed server when
   available, otherwise the hosted public API in api-config.js) so visitors can
   type an osu! ID and query immediately with zero configuration.
   Dark theme (shares styles.css with the public site). The filter panel and
   table columns are modelled on AlphaOSU's Recommend page (filtered locally
   over /api/analyze results, with localStorage persistence). */
(() => {
  'use strict';

  const $ = (id) => document.getElementById(id);
  const HISTORY_KEY = 'taiko-personal-history';
  const FILTER_KEY = 'taiko-personal-filter';
  const MAX_HISTORY = 5;
  const ALL_MODS = ['NM', 'HD', 'HR', 'DT', 'HD+HR', 'HD+DT', 'HR+DT', 'HD+HR+DT'];
  const MOD_SCHEMA = 8;
  const SORT_LABELS = {
    gainExpect: 'PP 提升潜力', gainBreak: 'PP 提升（破纪录）', ppPred: '预测 PP',
    breakProb: '破纪录概率', passRate: '上榜概率', star: '难度星级',
  };

  const state = {
    data: null,
    busy: false,
    term: '',
    apiBase: null, // null = not checked yet; '' = same-origin; URL = hosted API
    apiLabel: '在线',
    f: {
      search: '', passMin: 20, passMax: 100, breakMin: 20, breakMax: 100,
      starMin: 0, starMax: 12, hidePlayed: false, onlyReachable: true,
      mods: new Set(ALL_MODS), sort: 'gainExpect',
    },
  };

  /* ---- helpers ---------------------------------------------------------- */

  function modClass(mods) {
    const list = Array.isArray(mods) && mods.length ? mods : ['NM'];
    if (list.length === 1 && ['NM', 'HD', 'HR', 'DT'].includes(list[0])) {
      return `mod-${list[0].toLowerCase()}`;
    }
    return 'mod-mixed';
  }

  function fmtTime(sec) {
    const total = Math.max(0, Math.round(Number(sec) || 0));
    return `${Math.floor(total / 60)}:${String(total % 60).padStart(2, '0')}`;
  }

  function safeUrl(url, id) {
    const fallback = `https://osu.ppy.sh/beatmaps/${encodeURIComponent(id)}`;
    return typeof url === 'string' && url.startsWith('https://osu.ppy.sh/') ? url : fallback;
  }

  const fmtInt = (n) => Number(n || 0).toLocaleString('en-US');

  function pctColor(rate) {
    const h = Math.max(0, Math.min(120, Number(rate) * 120));
    return `hsl(${h.toFixed(0)}, 72%, 60%)`;
  }

  function warnIcon(title) {
    const wrap = document.createElement('span');
    wrap.className = 'warn-icon';
    wrap.title = title;
    const ns = 'http://www.w3.org/2000/svg';
    const svg = document.createElementNS(ns, 'svg');
    svg.setAttribute('viewBox', '0 0 24 24');
    svg.setAttribute('width', '15');
    svg.setAttribute('height', '15');
    svg.setAttribute('aria-hidden', 'true');
    const tri = document.createElementNS(ns, 'path');
    tri.setAttribute('d', 'M12 3 L22.5 20 H1.5 Z');
    tri.setAttribute('fill', '#e7bb00');
    const bar = document.createElementNS(ns, 'rect');
    bar.setAttribute('x', '11');
    bar.setAttribute('y', '9');
    bar.setAttribute('width', '2');
    bar.setAttribute('height', '6');
    bar.setAttribute('fill', '#1a1600');
    const dot = document.createElementNS(ns, 'circle');
    dot.setAttribute('cx', '12');
    dot.setAttribute('cy', '17.4');
    dot.setAttribute('r', '1.15');
    dot.setAttribute('fill', '#1a1600');
    svg.append(tri, bar, dot);
    wrap.appendChild(svg);
    return wrap;
  }

  /* ---- localStorage persistence ---------------------------------------- */

  function loadHistory() {
    try {
      const raw = JSON.parse(localStorage.getItem(HISTORY_KEY) || '[]');
      return Array.isArray(raw)
        ? raw.filter((x) => typeof x === 'string' && x.trim()).slice(0, MAX_HISTORY)
        : [];
    } catch (e) {
      return [];
    }
  }

  function remember(term) {
    const list = loadHistory().filter((x) => x.toLowerCase() !== term.toLowerCase());
    list.unshift(term);
    try {
      localStorage.setItem(HISTORY_KEY, JSON.stringify(list.slice(0, MAX_HISTORY)));
    } catch (e) { /* storage unavailable */ }
    renderHistory();
  }

  function renderHistory() {
    const list = loadHistory();
    const wrap = $('history-wrap');
    const box = $('history-chips');
    box.innerHTML = '';
    wrap.hidden = list.length === 0;
    list.forEach((name) => {
      const b = document.createElement('button');
      b.type = 'button';
      b.className = 'chip';
      b.textContent = name;
      b.title = `重新分析 ${name}`;
      b.onclick = () => {
        $('uid-input').value = name;
        analyze(name);
      };
      box.appendChild(b);
    });
  }

  function loadSavedFilter() {
    try {
      const raw = JSON.parse(localStorage.getItem(FILTER_KEY) || 'null');
      return raw && typeof raw === 'object' ? raw : {};
    } catch (e) {
      return {};
    }
  }

  function saveFilter() {
    const f = state.f;
    const payload = {
      passMin: f.passMin, passMax: f.passMax,
      breakMin: f.breakMin, breakMax: f.breakMax,
      starMin: f.starMin, starMax: f.starMax,
      hidePlayed: f.hidePlayed, onlyReachable: f.onlyReachable,
      mods: Array.from(f.mods), sort: f.sort, modSchema: MOD_SCHEMA,
      // search intentionally not persisted (same as AlphaOSU)
    };
    try {
      localStorage.setItem(FILTER_KEY, JSON.stringify(payload));
    } catch (e) { /* storage unavailable */ }
  }

  /* ---- view switching --------------------------------------------------- */

  function showEntry() {
    $('entry-view').classList.remove('hidden');
    $('result-view').classList.add('hidden');
  }

  function showResult() {
    $('entry-view').classList.add('hidden');
    $('result-view').classList.remove('hidden');
  }

  function hideError() {
    $('error-panel').classList.add('hidden');
  }

  function showError(err, options = {}) {
    const panel = $('error-panel');
    panel.classList.remove('hidden');
    const msg = err && err.message ? err.message : String(err);
    const onlineBase = String(window.TAIKO_PUBLIC_API || '').replace(/\/+$/, '');
    if (msg === 'API_UNAVAILABLE') {
      $('error-text').textContent = '暂时连不上分析服务（可能正在启动或过载），请稍后再点一次「分析」。';
      if (onlineBase) {
        const link = document.createElement('a');
        link.href = onlineBase + '/';
        link.target = '_blank';
        link.rel = 'noopener';
        link.textContent = '点此直接打开在线查询站 →';
        $('error-hint').textContent = '也可以 ';
        $('error-hint').appendChild(link);
      } else {
        $('error-hint').textContent = '请稍后重试。';
      }
    } else {
      $('error-text').textContent = msg;
      if (err && err.status === 404) {
        $('error-hint').textContent = '请检查 osu! 用户名或 ID 是否正确（支持直接输入数字 ID，如 18484921）。';
      } else if (err && err.status === 429) {
        $('error-hint').textContent = '查询频率过高或同时使用的人数较多，休息十几秒再试即可。';
      } else if (err && err.status === 503) {
        $('error-hint').textContent = '分析服务暂时不可用，请稍后重试。';
      } else {
        $('error-hint').textContent = '';
      }
    }
    if (!options.keepResult) showEntry();
    panel.scrollIntoView({ behavior: 'smooth', block: 'center' });
  }

  /* ---- dual range slider ------------------------------------------------- */

  function bindDualRange(minEl, maxEl, fillEl, onChange) {
    const sync = (event) => {
      const lo = Number(minEl.min);
      const hi = Number(maxEl.max);
      let a = Number(minEl.value);
      let b = Number(maxEl.value);
      if (a > b) {
        if (event && event.target === minEl) {
          b = a;
          maxEl.value = String(b);
        } else {
          a = b;
          minEl.value = String(a);
        }
      }
      const span = hi - lo || 1;
      fillEl.style.left = `${((a - lo) / span) * 100}%`;
      fillEl.style.width = `${((b - a) / span) * 100}%`;
      minEl.style.zIndex = a >= b ? '3' : '1';
      onChange(a, b);
    };
    minEl.addEventListener('input', (e) => sync(e));
    maxEl.addEventListener('input', (e) => sync(e));
    sync(null);
    return () => sync(null);
  }

  /* ---- rendering -------------------------------------------------------- */

  function tile(label, value, foot, extraClass = '') {
    const el = document.createElement('div');
    el.className = `panel tile${extraClass ? ' ' + extraClass : ''}`;
    const small = document.createElement('small');
    small.textContent = label;
    const strong = document.createElement('strong');
    strong.textContent = value;
    const footEl = document.createElement('span');
    footEl.className = 'tile-foot';
    footEl.textContent = foot;
    el.append(small, strong, footEl);
    return el;
  }

  function renderProfile(profile) {
    const box = $('profile-bento');
    box.innerHTML = '';

    const featured = document.createElement('div');
    featured.className = 'panel featured';
    const label = document.createElement('small');
    label.className = 'tile-label';
    label.textContent = 'osu!taiko profile · 公开数据';
    const name = document.createElement('div');
    name.className = 'profile-name';
    name.textContent = profile.username || '—';
    const note = document.createElement('p');
    note.className = 'featured-note';
    note.textContent = `#${fmtInt(profile.globalRank)} · ${Number(profile.pp).toFixed(2)} PP · `
      + `${Number(profile.accuracy).toFixed(2)}% · ${fmtInt(profile.playCount)} 次游玩`
      + (profile.country ? ` · ${profile.country}` : '');
    const foot = document.createElement('span');
    foot.className = 'tile-foot';
    foot.textContent = `Top100 共 ${profile.topCount} 条：普通池 ${profile.plainCount} 条`
      + `（中位 ${(profile.plainAcc * 100).toFixed(2)}% @ ${Number(profile.plainStar).toFixed(2)}★），改速池 ${profile.rateCount} 条`
      + (profile.minStar != null ? `；星数 ${Number(profile.minStar).toFixed(2)}–${Number(profile.maxStar).toFixed(2)}★` : '');
    featured.append(label, name, note, foot);
    box.appendChild(featured);

    box.append(
      tile('舒适星数', `${Number(profile.plainStar).toFixed(2)}★`, `普通池中位 · 门控上限 ${Number(profile.starCap).toFixed(2)}★`),
      tile('普通池准确率', `${(profile.plainAcc * 100).toFixed(2)}%`, `Top100 中位（${profile.plainCount} 条）`),
      tile('BP1 / BP100', `${profile.top1Pp != null ? Number(profile.top1Pp).toFixed(1) : '—'} / ${profile.bp100Pp != null ? Number(profile.bp100Pp).toFixed(1) : '—'}`, 'Top100 PP 门槛'),
      tile('可达候选', `${profile.reachableCount} / ${profile.candidateCount}`,
        `Modded★ ≤ ${Number(profile.starCap).toFixed(2)}★ 且通过率 ≥ ${Math.round(Number(profile.minPassRate) * 100)}%`, 'tile-b'),
      tile('加权 Top100 基线', `${Math.round(Number(profile.baseWeightedPp))}`, '0.95ⁿ 衰减求和'),
    );
  }

  function renderRows(rows) {
    const box = $('rows');
    box.innerHTML = '';
    if (!rows.length) {
      const tr = document.createElement('tr');
      tr.className = 'empty-row';
      const td = document.createElement('td');
      td.colSpan = 10;
      td.textContent = '没有符合条件的谱面，放宽过滤条件试试。';
      tr.appendChild(td);
      box.appendChild(tr);
      return;
    }

    const frag = document.createDocumentFragment();
    rows.forEach((r, index) => {
      const tr = document.createElement('tr');

      const tdIdx = document.createElement('td');
      tdIdx.className = 'col-index';
      tdIdx.textContent = String(index + 1).padStart(2, '0');
      tr.appendChild(tdIdx);

      // map title + warning icon + secondary line
      const tdMap = document.createElement('td');
      tdMap.className = 'col-map';
      const mapWrap = document.createElement('div');
      mapWrap.className = 'map-cell';
      const link = document.createElement('a');
      link.className = 'map-title';
      link.href = safeUrl(r.url, r.id);
      link.target = '_blank';
      link.rel = 'noopener noreferrer';
      link.textContent = r.title || `Beatmap ${r.id}`;
      mapWrap.appendChild(link);
      if (!r.accurate) {
        mapWrap.appendChild(warnIcon('外推较远或触及准确率下限：由于数据外推范围较大，本推荐结果可能不准确'));
      }
      const sub = document.createElement('span');
      sub.className = 'map-sub';
      const baseBits = [`基础 ${Number(r.baseStar).toFixed(2)}★`, `时长 ${fmtTime(r.lengthSec)}`];
      if (r.played) baseBits.push('已游玩');
      sub.textContent = baseBits.join(' · ');
      const sub2 = document.createElement('span');
      sub2.className = 'map-sub';
      sub2.textContent = `预测准确率 ${(Number(r.accPred) * 100).toFixed(1)}%`;
      tdMap.append(mapWrap, sub, sub2);
      tr.appendChild(tdMap);

      const tdMod = document.createElement('td');
      const pill = document.createElement('span');
      const mods = Array.isArray(r.mods) && r.mods.length ? r.mods : ['NM'];
      pill.className = `mod-pill ${modClass(mods)}`;
      pill.textContent = mods.join('+');
      tdMod.appendChild(pill);
      tr.appendChild(tdMod);

      const tdStar = document.createElement('td');
      tdStar.className = 'num';
      const star = document.createElement('span');
      star.className = 'star-value';
      star.textContent = `${Number(r.star).toFixed(2)}★`;
      tdStar.appendChild(star);
      tr.appendChild(tdStar);

      // current PP (with the mod set of that play)
      const tdCur = document.createElement('td');
      tdCur.className = 'num';
      if (r.currentPP != null) {
        const curWrap = document.createElement('div');
        curWrap.className = 'cur-cell';
        const curVal = document.createElement('span');
        curVal.className = 'len-value';
        curVal.textContent = Number(r.currentPP).toFixed(1);
        const curMod = document.createElement('span');
        curMod.className = 'map-sub';
        const cm = Array.isArray(r.currentMods) && r.currentMods.length ? r.currentMods : ['NM'];
        curMod.textContent = cm.join('+');
        curWrap.append(curVal, curMod);
        tdCur.appendChild(curWrap);
      } else {
        tdCur.textContent = '—';
      }
      tr.appendChild(tdCur);

      const tdPp = document.createElement('td');
      tdPp.className = 'num';
      const pp = document.createElement('span');
      pp.className = 'pp-value';
      pp.textContent = `${Number(r.ppPred).toFixed(1)}`;
      tdPp.appendChild(pp);
      tr.appendChild(tdPp);

      const tdBreak = document.createElement('td');
      tdBreak.className = 'num';
      if (r.played) {
        const brk = document.createElement('span');
        brk.className = 'pct-text';
        brk.style.color = pctColor(r.breakProb);
        brk.textContent = `${(Number(r.breakProb) * 100).toFixed(1)}%`;
        tdBreak.appendChild(brk);
      } else {
        const dash = document.createElement('span');
        dash.className = 'len-value';
        dash.textContent = '—';
        dash.title = '未游玩过：没有旧纪录可破；右侧提升按新图直接进入 Top100 计算';
        tdBreak.appendChild(dash);
      }
      tr.appendChild(tdBreak);

      const tdGainBreak = document.createElement('td');
      tdGainBreak.className = 'num';
      const gb = document.createElement('span');
      const gbVal = Number(r.gainBreak);
      gb.className = gbVal >= 0.05 ? 'gain-pos' : 'gain-zero';
      gb.textContent = gbVal >= 0.05 ? `+${gbVal.toFixed(2)}` : '0';
      if (!r.played) gb.title = '未游玩：新图成绩进入 Top100 带来的净提升';
      tdGainBreak.appendChild(gb);
      tr.appendChild(tdGainBreak);

      const tdPass = document.createElement('td');
      tdPass.className = 'num';
      const passSpan = document.createElement('span');
      passSpan.className = 'pct-text';
      passSpan.style.color = pctColor(r.passRate);
      passSpan.textContent = `${Math.round(Number(r.passRate) * 100)}%`;
      passSpan.title = '社区通过率（passcount / playcount）作为上榜概率的近似';
      tdPass.appendChild(passSpan);
      tr.appendChild(tdPass);

      const tdExpect = document.createElement('td');
      tdExpect.className = 'num';
      const ge = document.createElement('span');
      ge.className = 'gain-pos';
      ge.textContent = `${Number(r.gainExpect).toFixed(2)}`;
      tdExpect.appendChild(ge);
      tr.appendChild(tdExpect);

      frag.appendChild(tr);
    });
    box.appendChild(frag);
  }

  function applyFilters() {
    if (!state.data) return;
    const f = state.f;
    const q = f.search.trim().toLowerCase();
    const all = state.data.recommendations || [];
    const rows = all.filter((r) => {
      if (f.onlyReachable && !r.reachable) return false;
      if (f.hidePlayed && r.played) return false;
      const mods = Array.isArray(r.mods) ? r.mods : [];
      const comboKey = mods.length ? mods.join('+') : 'NM';
      if (!f.mods.has(comboKey)) return false;
      const passPct = Number(r.passRate) * 100;
      if (passPct < f.passMin || passPct > f.passMax) return false;
      const breakPct = Number(r.breakProb) * 100;
      if (breakPct < f.breakMin || breakPct > f.breakMax) return false;
      const star = Number(r.star);
      if (star < f.starMin - 1e-9 || star > f.starMax + 1e-9) return false;
      if (q) {
        const hay = `${r.title || ''} ${r.id} ${mods.join('+')}`.toLowerCase();
        if (!hay.includes(q)) return false;
      }
      return true;
    });
    rows.sort((a, b) => {
      if (f.sort === 'gainExpect') {
        return (Number(b.gainExpect) - Number(a.gainExpect)) || (Number(b.gainBreak) - Number(a.gainBreak));
      }
      return Number(b[f.sort]) - Number(a[f.sort]);
    });
    $('table-summary').textContent = `共 ${rows.length} 条（已过滤）· 总计 ${all.length} 条候选`;
    $('table-sort-label').textContent = `按${SORT_LABELS[f.sort] || 'PP 提升潜力'}排序`;
    renderRows(rows);
    saveFilter();
  }

  function applySavedFilter(starMax) {
    const saved = loadSavedFilter();
    const f = state.f;
    f.search = '';
    const num = (v, dflt) => (typeof v === 'number' && Number.isFinite(v) ? v : dflt);
    f.passMin = num(saved.passMin, 20);
    f.passMax = num(saved.passMax, 100);
    f.breakMin = num(saved.breakMin, 20);
    f.breakMax = num(saved.breakMax, 100);
    f.starMin = num(saved.starMin, 0);
    f.starMax = num(saved.starMax, starMax);
    f.hidePlayed = Boolean(saved.hidePlayed);
    f.onlyReachable = saved.onlyReachable === undefined ? true : Boolean(saved.onlyReachable);
    const savedMods = saved.modSchema === MOD_SCHEMA && Array.isArray(saved.mods)
      ? saved.mods.filter((m) => ALL_MODS.includes(m))
      : ALL_MODS.slice();
    f.mods = new Set(savedMods);
    f.sort = SORT_LABELS[saved.sort] ? saved.sort : 'gainExpect';

    // reflect into DOM controls (slider dispatch below updates fills/readouts)
    $('search-input').value = '';
    $('pass-min').value = String(f.passMin);
    $('pass-max').value = String(f.passMax);
    $('break-min').value = String(f.breakMin);
    $('break-max').value = String(f.breakMax);
    $('star-min').max = String(starMax);
    $('star-max').max = String(starMax);
    $('star-tick-max').textContent = String(starMax);
    $('star-min').value = String(Math.max(0, Math.min(f.starMin, starMax)));
    $('star-max').value = String(Math.max(0, Math.min(f.starMax, starMax)));
    $('hide-played').setAttribute('aria-checked', String(f.hidePlayed));
    $('only-reachable').setAttribute('aria-checked', String(f.onlyReachable));
    $('mod-group').querySelectorAll('input').forEach((c) => { c.checked = f.mods.has(c.value); });
    $('sort-by').value = f.sort;

    $('pass-min').dispatchEvent(new Event('input'));
    $('break-min').dispatchEvent(new Event('input'));
    $('star-min').dispatchEvent(new Event('input'));
  }

  function renderResult(data) {
    state.data = data;
    const p = data.profile || {};
    const ds = data.dataset || {};

    renderProfile(p);
    $('result-meta').textContent = `分析 ${p.username} · 数据快照 ${ds.generatedAt || '—'}`
      + `（${ds.mapCount || 0} 张谱面 / ${ds.itemCount || 0} 条）`;
    $('footer-stats').textContent = '不保存任何成绩 · 过滤条件保存在本机 localStorage';
    $('gate-hint').textContent = `Modded★ ≤ ${Number(p.starCap).toFixed(2)}★（舒适点 + 1.15★）`
      + ` 且通过率 ≥ ${Math.round(Number(p.minPassRate) * 100)}%`;

    const recs = data.recommendations || [];
    const maxStar = recs.length ? Math.max(...recs.map((r) => Number(r.star) || 0)) : 10;
    const starMax = Math.max(1, Math.ceil(maxStar));
    applySavedFilter(starMax);

    $('method-dataset').textContent = `候选数据：仓库 data/recommend.json 中的 ${ds.mapCount} 张 ranked taiko 谱面 × 4 Mod = ${ds.itemCount} 条`
      + `（数据快照 ${ds.generatedAt}），全部来自 osu! API v2 公开端点。`;
    $('method-profile').textContent = `画像拟合：osu! 公开 Top100 中普通池 ${p.plainCount} 条`
      + `（中位 ${(p.plainAcc * 100).toFixed(2)}% @ ${Number(p.plainStar).toFixed(2)}★）作为舒适点；`
      + '每高 1★ 扣 2.2%，Mod 惩罚可叠加（DT 扣 1.2%、HD 扣 0.8%、HR 扣 1.5%），下限 80%。';
    $('method-pp').textContent = '预测 PP：按预测准确率用 osu!lazer 公开 taiko 公式（全连假设）重算；'
      + '目前 PP 取你在该谱面上现有最高成绩的 PP（含其使用的 Mod，未游玩过显示 —）。';
    $('method-gate').textContent = '破纪录概率与提升列参考 AlphaOSU：已游玩的谱面用「预测 PP 高于目前 PP 的概率」正态近似破纪录概率'
      + '（标准差 = 预测 PP × 15%），PP 提升（破纪录）= 破纪录时对 Top100 加权总和（0.95ⁿ）的提升；'
      + '未游玩的谱面没有旧纪录（破纪录概率显示 —），提升按新图直接进入 Top100 的净变化计算；'
      + 'PP 提升潜力 = PP 提升 × 破纪录概率 × Pass 概率（未游玩时破纪录概率按 100% 计）。';
    $('method-alpha').innerHTML = '';
    const alphaStrong = document.createElement('b');
    alphaStrong.textContent = '与 AlphaOSU 的口径差异（重要）';
    $('method-alpha').append(
      alphaStrong,
      '：AlphaOSU 的「上榜概率」是模型估计的个人通过概率（通过且进入 BP 的概率），本站用社区通过率 passRate 近似；'
      + '过滤面板默认区间与持久化行为参考其 Recommend 页（搜索词不持久化）；标题旁 ⚠ 表示外推较远/触及准确率下限，结果仅供参考。过滤条件的默认值与行为可自由调整。',
    );

    showResult();
    applyFilters();
    window.scrollTo({ top: 0, behavior: 'smooth' });
  }

  /* ---- analysis request ------------------------------------------------- */

  function publicApiBase() {
    return String(window.TAIKO_PUBLIC_API || '').trim().replace(/\/+$/, '');
  }

  function buildApiUrl(base, pathAndQuery) {
    if (!base) return pathAndQuery; // same-origin: no sharecode needed
    const code = String(window.TAIKO_PUBLIC_SHARECODE || '').trim();
    if (!code) return base + pathAndQuery;
    const sep = pathAndQuery.includes('?') ? '&' : '?';
    return `${base}${pathAndQuery}${sep}sharecode=${encodeURIComponent(code)}`;
  }

  async function fetchJson(url, timeoutMs) {
    const ctrl = new AbortController();
    const timer = setTimeout(() => ctrl.abort(), timeoutMs || 45000);
    try {
      const res = await fetch(url, {
        cache: 'no-store',
        signal: ctrl.signal,
        credentials: url.startsWith('/') ? 'same-origin' : 'omit',
      });
      let payload = null;
      try {
        payload = await res.json();
      } catch (e) {
        payload = null;
      }
      return { res, payload };
    } finally {
      clearTimeout(timer);
    }
  }

  function setBadge(text, live) {
    const badge = $('api-badge');
    badge.textContent = text;
    badge.className = `badge personal-badge ${live ? 'live' : 'demo'}`;
  }

  async function checkApi() {
    // 1) Prefer a same-origin backend that already has osu! credentials (or that
    //    can proxy to the hosted API itself).
    try {
      const { res, payload } = await fetchJson('/api/health', 4000);
      if (res.ok && payload && payload.ok && payload.personal) {
        if (payload.credentials) {
          state.apiBase = '';
          state.apiLabel = '本地';
          setBadge('分析服务已连接 · 本地', true);
          return '';
        }
        // Local server without its own keys: it proxies /api/analyze upstream.
        const pub = publicApiBase();
        if (pub) {
          state.apiBase = ''; // same-origin proxy avoids cross-origin browser quirks
          state.apiLabel = '免配置';
          setBadge('分析服务已连接 · 免配置', true);
          return '';
        }
      }
    } catch (e) { /* static hosting (GitHub Pages) or server without proxy */ }

    // 2) Static hosting (e.g. GitHub Pages): call the hosted public API directly.
    const pub = publicApiBase();
    if (pub) {
      try {
        const { res, payload } = await fetchJson(buildApiUrl(pub, '/api/health'), 10000);
        if (res.ok && payload && payload.ok && payload.personal && payload.credentials) {
          state.apiBase = pub;
          state.apiLabel = '免配置';
          setBadge('在线分析服务已连接 · 免配置', true);
          return pub;
        }
      } catch (e) { /* fall through */ }
    }

    state.apiBase = '';
    setBadge('分析服务暂未连接（点分析重试）', false);
    return '';
  }

  async function analyze(term, opts = {}) {
    term = String(term || '').trim();
    if (!term || state.busy) return;
    hideError();
    state.busy = true;
    const syncBtn = $('sync-btn');
    const mainBtn = $('analyze-btn');
    if (opts.sync) {
      syncBtn.disabled = true;
      syncBtn.textContent = '同步中…';
    } else {
      mainBtn.disabled = true;
      mainBtn.textContent = '分析中…';
    }
    try {
      if (state.apiBase === null) await checkApi();
      const pub = publicApiBase();
      const bases = [state.apiBase];
      if (pub && state.apiBase !== pub) bases.push(pub);

      let lastErr = null;
      for (const base of bases) {
        const suffix = opts.sync ? '&refresh=1' : '';
        let res;
        let payload;
        try {
          ({ res, payload } = await fetchJson(buildApiUrl(base, '/api/analyze?uid=' + encodeURIComponent(term) + suffix), 45000));
        } catch (e) {
          lastErr = new Error('API_UNAVAILABLE');
          continue; // try next endpoint
        }
        if (!payload || typeof payload !== 'object') {
          lastErr = new Error('API_UNAVAILABLE');
          continue; // HTML 404 page on static hosts etc.
        }
        if ((res.status === 503 || res.status === 502) && bases.length > 1) {
          lastErr = new Error(payload.error || '服务未就绪');
          lastErr.status = 503;
          continue; // e.g. local server running without credentials
        }
        if (!res.ok || payload.ok === false) {
          const err = new Error(payload.error || `请求失败（HTTP ${res.status}）`);
          err.status = res.status;
          throw err;
        }
        if (base !== state.apiBase) {
          state.apiBase = base;
          setBadge(base === '' ? `分析服务已连接 · ${state.apiLabel}` : '在线分析服务已连接 · 免配置', true);
        }
        state.term = (payload.profile && payload.profile.username) || term;
        remember(state.term);
        renderResult(payload);
        lastErr = null;
        break;
      }
      if (lastErr) throw lastErr;
    } catch (err) {
      showError(err, { keepResult: Boolean(opts.sync && state.data) });
    } finally {
      state.busy = false;
      mainBtn.disabled = false;
      mainBtn.textContent = '分析';
      syncBtn.disabled = false;
      syncBtn.textContent = '立即同步 osu! 数据';
    }
  }

  /* ---- init ------------------------------------------------------------- */

  function init() {
    renderHistory();
    checkApi();

    bindDualRange($('pass-min'), $('pass-max'), $('pass-fill'), (a, b) => {
      state.f.passMin = a;
      state.f.passMax = b;
      $('pass-readout').textContent = `${a}% – ${b}%（社区通过率近似）`;
      applyFilters();
    });
    bindDualRange($('break-min'), $('break-max'), $('break-fill'), (a, b) => {
      state.f.breakMin = a;
      state.f.breakMax = b;
      $('break-readout').textContent = `${a}% – ${b}%`;
      applyFilters();
    });
    bindDualRange($('star-min'), $('star-max'), $('star-fill'), (a, b) => {
      state.f.starMin = a;
      state.f.starMax = b;
      $('star-readout').textContent = `${a.toFixed(1)} – ${b.toFixed(1)} ★`;
      applyFilters();
    });

    $('analyze-form').addEventListener('submit', (e) => {
      e.preventDefault();
      analyze($('uid-input').value);
    });

    $('back-btn').addEventListener('click', () => {
      showEntry();
      hideError();
      $('uid-input').value = state.term || $('uid-input').value;
      $('uid-input').focus();
      $('uid-input').select();
    });

    $('sync-btn').addEventListener('click', () => {
      analyze(state.term || $('uid-input').value, { sync: true });
    });

    $('filter-toggle').addEventListener('click', () => {
      const panel = $('filter-panel');
      const collapsed = panel.classList.toggle('collapsed');
      $('filter-toggle').setAttribute('aria-expanded', String(!collapsed));
    });

    $('search-input').addEventListener('input', (e) => {
      state.f.search = e.target.value;
      applyFilters();
    });

    $('hide-played').addEventListener('click', () => {
      const el = $('hide-played');
      const next = el.getAttribute('aria-checked') !== 'true';
      el.setAttribute('aria-checked', String(next));
      state.f.hidePlayed = next;
      applyFilters();
    });

    $('only-reachable').addEventListener('click', () => {
      const el = $('only-reachable');
      const next = el.getAttribute('aria-checked') !== 'true';
      el.setAttribute('aria-checked', String(next));
      state.f.onlyReachable = next;
      applyFilters();
    });

    $('mod-group').addEventListener('change', () => {
      const mods = new Set();
      $('mod-group').querySelectorAll('input:checked').forEach((c) => mods.add(c.value));
      state.f.mods = mods;
      applyFilters();
    });

    $('sort-by').addEventListener('change', (e) => {
      state.f.sort = e.target.value;
      applyFilters();
    });

    const preset = new URLSearchParams(location.search).get('uid');
    if (preset) {
      $('uid-input').value = preset;
      analyze(preset);
    }
  }

  init();
})();
