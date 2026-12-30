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
  const LANG_KEY = 'taiko-personal-lang';
  const MAX_HISTORY = 5;
  const ALL_MODS = ['NM', 'HD', 'HR', 'DT', 'HD+HR', 'HD+DT', 'HR+DT', 'HD+HR+DT'];
  const MOD_SCHEMA = 8;
  // Bumping this discards previously saved filters (old default passMin=20
  // would hide low-pass high-star candidates; old sort gainExpect would hide
  // the predicted-PP view for top players).
  const FILTER_VERSION = 9;

  const I18N = {
    zh: {
      navAria: '页面导航', navPool: '公开推荐池', navPersonal: '个人查询',
      heroLede: '输入 osu! 用户名或 ID，读取你的公开 <b>Taiko Top100</b> 拟合个人准确率曲线，对候选谱面按你的预测成绩重算 PP，并估算插入 Top100 后的净提升——<b>打开就能查</b>，无需登录授权，也无需配置任何密钥。',
      uidLabel: 'osu! 用户名或 ID', uidPlaceholder: '例如 villkiss520 或 18484921', analyzeBtn: '分析',
      historyLabel: '历史分析账号',
      entryHint: '直接输入 osu! 用户名或数字 ID（也支持别人的 ID），点「分析」即可。查询的是 osu! 公开资料与公开 Top100 成绩，不需要账号密码或 OAuth 授权；历史查询账号只保存在你自己浏览器的 localStorage 里。',
      scopeNotice: '面向高段位玩家：本站主要为冲击高 PP、突破个人 Top100 的高段位玩家提供选图参考。中低段位玩家也可查询，但高星与外推结果请结合自身实力与通过率斟酌。',
      scopeResultOk: '定位高段位玩家：推荐以冲高 PP、突破个人 Top100 为目标，请结合自身手感和通过率参考。',
      scopeResultLow: (s) => `提醒：你的普通池 Top100 中位星数约 ${s}★，低于本站主要服务的高段位区间。以下预测可能偏挑战向，建议优先参考已游玩/低星项并调低难度星级上限。`,
      backBtn: '← 换个账号', profileHead: '账号画像', filterToggle: '过滤谱面', syncBtn: '立即同步 osu! 数据',
      searchLabel: '搜索谱面', searchPlaceholder: '谱面名称、谱面 id、谱面作者或版本',
      passLabel: '上榜概率', passMinAria: '最低上榜概率', passMaxAria: '最高上榜概率',
      breakLabel: '破纪录概率', breakMinAria: '最低破纪录概率', breakMaxAria: '最高破纪录概率',
      starLabel: '难度星级', starMinAria: '最低难度星级', starMaxAria: '最高难度星级',
      hidePlayedLabel: '隐藏游玩过的谱面', hidePlayedHint: '按你公开 Top100 中出现的谱面判断（非 Top100 的旧成绩无法识别）',
      onlyReachableLabel: '只看可达候选', sortLabel: '排序',
      sortOptGainExpect: 'PP 提升潜力（期望净提升）', sortOptGainBreak: 'PP 提升（破纪录）',
      sortOptPpPred: '预测 PP', sortOptPpHour: 'PP / 小时', sortOptBreakProb: '破纪录概率', sortOptPassRate: '上榜概率（通过率）', sortOptStar: '难度星级',
      shortlistHead: '个性化推荐', thMap: '谱面', thStar: '难度', thCurPP: '目前 PP', thPredPP: '预测 PP',
      thPpHour: 'PP / 小时', thPpHourTitle: '预测 PP ÷ 预计游玩时长（DT 缩短 1.5 倍）',
      thBreakProb: '破纪录概率', thGainBreak: 'PP 提升（破纪录）',
      thGainBreakTitle: '已游玩：破纪录时对 Top100 的提升；未游玩：新图进入 Top100 的净提升',
      thPassRate: '上榜概率', thPassRateTitle: '以社区通过率 passcount / playcount 近似', thPotential: 'PP 提升潜力',
      methodSummary: '这次分析怎么算的？',
      methodLimits: '<b>已知局限</b>：全连假设偏乐观、没有考虑 miss、近期手感与图池熟悉度；准确率是按 Top100 的粗略外推，舒适星数以上的预测可信度会明显下降。仅用于选图参考，不是真实成绩预测。',
      methodPrivacy: '个人分析只读取 osu! 公开资料与公开 Top100，不把个人成绩写入仓库或数据库；历史查询记录只保存在你自己的浏览器里。',
      footerLeft: '个人刷图分析 · 读取 osu! API v2 公开数据 · 免登录免配置 · <a href="index.html">查看公开推荐池</a>',
      metaTitle: '个人分析 · 刷图推荐 osu!taiko',
      metaDesc: '个人刷图分析：输入 osu! 用户名或 ID 即可查询，基于公开 Taiko Top100 拟合准确率，计算预测 PP、破纪录概率与 Top100 提升推荐。无需登录、无需配置密钥。',
      sortLabels: { gainExpect: 'PP 提升潜力', gainBreak: 'PP 提升（破纪录）', ppPred: '预测 PP', ppPerHour: 'PP / 小时', breakProb: '破纪录概率', passRate: '上榜概率', star: '难度星级' },
      sortByLabel: (name) => `按${name}排序`,
      passReadout: (a, b) => `${a}% – ${b}%（社区通过率近似）`,
      breakReadout: (a, b) => `${a}% – ${b}%`,
      starReadout: (a, b) => `${a.toFixed(1)} – ${b.toFixed(1)} ★`,
      gateDefault: 'Modded★ ≤ 舒适星数 + 1.15★，通过率门槛随段位动态放宽（25% → 5%）',
      badgeChecking: '检测分析服务…', badgeLocal: '分析服务已连接 · 本地', badgeOnline: '在线分析服务已连接 · 免配置', badgeOffline: '分析服务暂未连接（点分析重试）',
      analyzingBtn: '分析中…', syncingBtn: '同步中…',
      historyTitle: (name) => `重新分析 ${name}`,
      warnTitle: '外推较远或触及准确率下限：由于数据外推范围较大，本推荐结果可能不准确',
      playsUnit: '次游玩',
      profileLabel: 'osu!taiko profile · 公开数据',
      profileFoot: (p) => `Top100 共 ${p.topCount} 条：普通池 ${p.plainCount} 条（中位 ${(p.plainAcc * 100).toFixed(2)}% @ ${Number(p.plainStar).toFixed(2)}★），改速池 ${p.rateCount} 条`
        + (p.rateAcc != null ? `（中位 ${(p.rateAcc * 100).toFixed(2)}% @ ${Number(p.rateStar).toFixed(2)}★）` : '')
        + (p.minStar != null ? `；星数 ${Number(p.minStar).toFixed(2)}–${Number(p.maxStar).toFixed(2)}★` : '')
        + (p.comfortSource === 'top100_fallback' ? '；普通池不足 5 条，舒适点回退为综合 Top100 分位' : ''),
      tileComfort: '舒适星数', tileComfortFoot: (cap, fb) => `${fb ? '综合 Top100 分位' : '普通池中位'} · 门控上限 ${cap}★`,
      tileAcc: '拟合准确率', tileAccFoot: (n, fb) => `${fb ? '综合 Top100 中位' : '普通池中位'}（${n} 条）`,
      tileBpFoot: 'Top100 PP 门槛', tileReach: '可达候选', tileReachFoot: (cap, pass) => `Modded★ ≤ ${cap}★ 且通过率 ≥ ${pass}%`,
      tileBase: '加权 Top100 基线', tileBaseFoot: '0.95ⁿ 衰减求和',
      emptyRow: '没有符合条件的谱面，放宽过滤条件试试。',
      baseStar: (s) => `基础 ${s}★`, lengthLabel: (t) => `时长 ${t}`, playedTag: '已游玩',
      predAcc: (a) => `预测准确率 ${a}%`,
      unplayedBreakTitle: '未游玩过：没有旧纪录可破；右侧提升按新图直接进入 Top100 计算',
      unplayedGainTitle: '未游玩：新图成绩进入 Top100 带来的净提升',
      gainZeroTitle: (bp) => `预测 PP 未超过你当前 Top100 末位（${bp} PP），进不了 Top100；可改用「预测 PP」排序查看冲榜候选`,
      gainZeroTag: '未进 Top100',
      gainZeroNote: (bp, maxPp, sortedByPp) => `当前可见候选在 0.95 加权 Top100 口径下的净提升均为 0：预测 PP 最高也只有 ${maxPp} PP，未超过你的 Top100 末位（${bp} PP）。${sortedByPp ? '已按「预测 PP」排序。' : ''}世界前列玩家受 0.95 加权边际递减影响，净增益趋近 0 属预期现象；可结合「预测 PP」查看冲击 Top1 的目标。`,
      unreachableTag: '未达可达门槛',
      passProxyTitle: '社区通过率（passcount / playcount）作为上榜概率的近似',
      summaryText: (n, total) => `共 ${n} 条（已过滤）· 总计 ${total} 条候选`,
      resultMeta: (name, ds) => `分析 ${name} · 数据快照 ${ds.generatedAt || '—'}（${ds.mapCount || 0} 张谱面 / ${ds.itemCount || 0} 条）`,
      footerStats: '不保存任何成绩 · 过滤条件保存在本机 localStorage',
      gateText: (cap, pass) => `Modded★ ≤ ${cap}★（舒适点 + 1.15★） 且通过率 ≥ ${pass}%`,
      methodDataset: (ds) => `候选数据：仓库 data/recommend.json 中的 ${ds.mapCount} 张 ranked taiko 谱面，共 ${ds.itemCount} 个「谱面 × Mod 组合」条目（数据快照 ${ds.generatedAt}），全部来自 osu! API v2 公开端点。`,
      methodProfile: (p) => {
        const fb = p.comfortSource === 'top100_fallback';
        const star = Number(p.comfortStar != null ? p.comfortStar : p.plainStar).toFixed(2);
        const acc = ((Number(p.comfortAcc != null ? p.comfortAcc : p.plainAcc)) * 100).toFixed(2);
        let txt = fb
          ? `画像拟合：普通池成绩不足 5 条，回退为全 Top100 中位准确率 ${acc}% 与 75 分位星数 ${star}★ 作为综合舒适点；`
          : `画像拟合：普通池 ${p.plainCount} 条拟合舒适点 ${acc}% @ ${star}★；`;
        if (p.rateCount >= 3 && p.rateAcc != null) {
          txt += `改速池 ${p.rateCount} 条（中位 ${(p.rateAcc * 100).toFixed(2)}% @ ${Number(p.rateStar).toFixed(2)}★）单独拟合，DT/NC 候选按改速曲线预测且不再额外扣 DT 惩罚；`;
        }
        txt += '每高 1★ 扣 2.2%，HD 扣 0.8%、HR 扣 1.5%（普通池曲线下 DT 另扣 1.2%），下限 80%。';
        return txt;
      },
      methodPp: '预测 PP：按预测准确率用 osu!lazer 公开 taiko 公式（全连假设）重算；目前 PP 取你在该谱面上现有最高成绩的 PP（含其使用的 Mod，未游玩过显示 —）。',
      methodGate: '破纪录概率与提升列参考 AlphaOSU：已游玩的谱面用「预测 PP 高于目前 PP 的概率」正态近似破纪录概率（标准差 = 预测 PP × 15%），PP 提升（破纪录）= 破纪录时对 Top100 加权总和（0.95ⁿ）的提升；未游玩的谱面没有旧纪录（破纪录概率显示 —），提升按新图直接进入 Top100 的净变化计算；PP 提升潜力 = PP 提升 × 破纪录概率 × Pass 概率（未游玩时破纪录概率按 100% 计）。可达门槛：Modded★ ≤ 舒适星数 + 1.15★，且通过率不低于随舒适星数从 25% 线性放宽到 5% 的动态下限（≥9★ 触底）；当可达候选的期望净提升全部低于 1 PP 时，默认改用「预测 PP」排序（世界前列玩家受 0.95 加权边际递减影响，净增益趋近 0 属预期）。',
      alphaStrong: '与 AlphaOSU 的口径差异（重要）',
      alphaBody: '：AlphaOSU 的「上榜概率」是模型估计的个人通过概率（通过且进入 BP 的概率），本站用社区通过率 passRate 近似；过滤面板默认区间与持久化行为参考其 Recommend 页（搜索词不持久化）；标题旁 ⚠ 表示外推较远/触及准确率下限，结果仅供参考。过滤条件的默认值与行为可自由调整。',
      errorHead: '无法完成分析',
      errApiTitle: '暂时连不上分析服务（可能正在启动或过载），请稍后再点一次「分析」。',
      errApiLink: '点此直接打开在线查询站 →', errApiPrefix: '也可以 ', errRetryLater: '请稍后重试。',
      err400: '缺少或无效的 osu! 用户名 / ID 参数。', err404: (term) => `找不到 osu! 用户「${term}」（或该用户没有 taiko 资料）`,
      err429: '查询太频繁了或同时使用的人数较多，请稍后再试。', err503: '分析服务暂时不可用，请稍后重试。',
      errHint404: '请检查 osu! 用户名或 ID 是否正确（支持直接输入数字 ID，如 18484921）。',
      errHint429: '查询频率过高或同时使用的人数较多，休息十几秒再试即可。',
      errHint503: '分析服务暂时不可用，请稍后重试。', errHintGeneric: '请稍后重试，或切换网络后再试。',
    },
    en: {
      navAria: 'Page navigation', navPool: 'Public Pool', navPersonal: 'Personal',
      heroLede: 'Type an osu! username or user ID. We fit your accuracy curve from public <b>Taiko Top100</b> scores, recalculate PP on candidate maps and estimate your net Top100 gain — <b>instant results</b>, no login and no API keys required.',
      uidLabel: 'osu! username or user ID', uidPlaceholder: 'e.g. villkiss520 or 18484921', analyzeBtn: 'Analyze',
      historyLabel: 'Recent players',
      entryHint: 'Enter any osu! username or numeric ID (yours or someone else’s) and click Analyze. Uses only public osu! profile and Top100 scores — no password or OAuth sign-in needed. Recent searches stay only in your browser’s localStorage.',
      scopeNotice: 'Built primarily for higher-skill players pushing PP and Top-100 scores. Lower-bracket players can still look up profiles, but treat high-star and extrapolated picks with care.',
      scopeResultOk: 'Aimed at higher-skill players pushing PP and Top-100 scores — use alongside your own form and pass-rate filters.',
      scopeResultLow: (s) => `Heads-up: your non-rate Top100 median is ~${s}★, below the higher-skill bracket this tool primarily serves. Estimates below may be stretch goals — consider lowering the max star filter.`,
      backBtn: '← Another player', profileHead: 'Player Profile', filterToggle: 'Filter maps', syncBtn: 'Sync osu! data now',
      searchLabel: 'Search maps', searchPlaceholder: 'Beatmap title, ID, artist or difficulty name',
      passLabel: 'Top100 chance', passMinAria: 'Minimum Top100 chance', passMaxAria: 'Maximum Top100 chance',
      breakLabel: 'Break chance', breakMinAria: 'Minimum break chance', breakMaxAria: 'Maximum break chance',
      starLabel: 'Star rating', starMinAria: 'Minimum star rating', starMaxAria: 'Maximum star rating',
      hidePlayedLabel: 'Hide played maps', hidePlayedHint: 'Based on maps in your public Top100 (older scores outside Top100 cannot be detected)',
      onlyReachableLabel: 'Reachable only', sortLabel: 'Sort by',
      sortOptGainExpect: 'Potential PP gain (expected net)', sortOptGainBreak: 'PP gain (if beaten)',
      sortOptPpPred: 'Predicted PP', sortOptPpHour: 'PP per hour', sortOptBreakProb: 'Break chance', sortOptPassRate: 'Top100 chance (pass rate)', sortOptStar: 'Star rating',
      shortlistHead: 'Personalized Picks', thMap: 'Beatmap', thStar: 'Stars', thCurPP: 'Current PP', thPredPP: 'Est. PP',
      thPpHour: 'PP/hr', thPpHourTitle: 'Predicted PP ÷ estimated play time (DT shortens by 1.5×)',
      thBreakProb: 'Break chance', thGainBreak: 'Gain (if beaten)',
      thGainBreakTitle: 'Played: Top100 gain when beating your score; unplayed: net gain from a new score entering Top100',
      thPassRate: 'Top100 chance', thPassRateTitle: 'Approximated by community pass rate (passcount / playcount)', thPotential: 'Potential gain',
      methodSummary: 'How this analysis works',
      methodLimits: '<b>Known limitations</b>: the full-combo assumption is optimistic and ignores misses, current form and map familiarity; accuracy is a rough extrapolation from Top100 and becomes much less reliable well above your comfort star rating. Use for map-picking guidance only, not as a score prediction.',
      methodPrivacy: 'Personal analysis only reads public osu! profile data and public Top100 scores; your scores are never written to a database or repository. Recent player names stay in your own browser.',
      footerLeft: 'Personal PP analysis · Public osu! API v2 data · No login or setup · <a href="index.html">Public pool (中文)</a>',
      metaTitle: 'Personal PP Analysis · osu!taiko Beatmap Picker',
      metaDesc: 'osu!taiko personal PP analysis: enter an osu! username or ID to get predicted PP, break chance and Top100 gain recommendations from your public Top100. No login or API key needed.',
      sortLabels: { gainExpect: 'potential gain', gainBreak: 'PP gain (if beaten)', ppPred: 'predicted PP', ppPerHour: 'PP per hour', breakProb: 'break chance', passRate: 'Top100 chance', star: 'star rating' },
      sortByLabel: (name) => `Sorted by ${name}`,
      passReadout: (a, b) => `${a}% – ${b}% (community pass rate proxy)`,
      breakReadout: (a, b) => `${a}% – ${b}%`,
      starReadout: (a, b) => `${a.toFixed(1)} – ${b.toFixed(1)} ★`,
      gateDefault: 'Modded★ ≤ comfort star + 1.15★; the pass-rate floor relaxes with skill (25% → 5%)',
      badgeChecking: 'Checking service…', badgeLocal: 'API connected · local', badgeOnline: 'Online API connected · zero setup', badgeOffline: 'Service offline (click Analyze)',
      analyzingBtn: 'Analyzing…', syncingBtn: 'Syncing…',
      historyTitle: (name) => `Analyze ${name} again`,
      warnTitle: 'Heavily extrapolated or at the accuracy floor: this estimate may be inaccurate',
      playsUnit: 'plays',
      profileLabel: 'osu!taiko profile · public data',
      profileFoot: (p) => `Top100 (${p.topCount} scores): ${p.plainCount} non-rate (median ${(p.plainAcc * 100).toFixed(2)}% @ ${Number(p.plainStar).toFixed(2)}★), ${p.rateCount} rate-modified`
        + (p.rateAcc != null ? ` (median ${(p.rateAcc * 100).toFixed(2)}% @ ${Number(p.rateStar).toFixed(2)}★)` : '')
        + (p.minStar != null ? `; star range ${Number(p.minStar).toFixed(2)}–${Number(p.maxStar).toFixed(2)}★` : '')
        + (p.comfortSource === 'top100_fallback' ? '; fewer than 5 non-rate plays — comfort falls back to overall Top100 percentiles' : ''),
      tileComfort: 'Comfort star', tileComfortFoot: (cap, fb) => `${fb ? 'Overall Top100 percentile' : 'Non-rate median'} · gate cap ${cap}★`,
      tileAcc: 'Fitted accuracy', tileAccFoot: (n, fb) => `${fb ? 'Overall Top100 median' : 'Non-rate median'} (${n} scores)`,
      tileBpFoot: 'Top100 PP thresholds', tileReach: 'Reachable maps', tileReachFoot: (cap, pass) => `Modded★ ≤ ${cap}★ and pass rate ≥ ${pass}%`,
      tileBase: 'Weighted Top100 base', tileBaseFoot: '0.95ⁿ decayed sum',
      emptyRow: 'No maps match these filters. Try widening your filter ranges.',
      baseStar: (s) => `Base ${s}★`, lengthLabel: (t) => `Length ${t}`, playedTag: 'Played',
      predAcc: (a) => `Est. accuracy ${a}%`,
      unplayedBreakTitle: 'Unplayed: no personal score to beat; gain on the right is for a new score entering Top100',
      unplayedGainTitle: 'Unplayed: net Top100 PP gain from a new score',
      gainZeroTitle: (bp) => `Predicted PP does not beat your current Top100 floor (${bp} PP), so it cannot enter Top100; switch to the "Predicted PP" sort to see push targets`,
      gainZeroTag: 'No Top100 entry',
      gainZeroNote: (bp, maxPp, sortedByPp) => `Every visible candidate has zero net gain under the 0.95-weighted Top100: even the highest predicted PP is ${maxPp} PP, below your Top100 floor (${bp} PP). ${sortedByPp ? 'Sorted by predicted PP instead. ' : ''}For world-top players, near-zero marginal gain is expected under 0.95 decay — use the predicted-PP view to see Top 1 push targets.`,
      unreachableTag: 'Outside reach gate',
      passProxyTitle: 'Community pass rate (passcount / playcount) used as a proxy for Top100 chance',
      summaryText: (n, total) => `${n} shown (filtered) · ${total} total candidates`,
      resultMeta: (name, ds) => `Analyzing ${name} · dataset ${ds.generatedAt || '—'} (${ds.mapCount || 0} beatmaps / ${ds.itemCount || 0} entries)`,
      footerStats: 'Scores are not stored · filters saved in browser localStorage',
      gateText: (cap, pass) => `Modded★ ≤ ${cap}★ (comfort + 1.15★) and pass rate ≥ ${pass}%`,
      methodDataset: (ds) => `Candidate pool: ${ds.mapCount} ranked taiko beatmaps and ${ds.itemCount} beatmap × mod combinations from data/recommend.json (snapshot ${ds.generatedAt}), all from public osu! API v2 endpoints.`,
      methodProfile: (p) => {
        const fb = p.comfortSource === 'top100_fallback';
        const star = Number(p.comfortStar != null ? p.comfortStar : p.plainStar).toFixed(2);
        const acc = ((Number(p.comfortAcc != null ? p.comfortAcc : p.plainAcc)) * 100).toFixed(2);
        let txt = fb
          ? `Profile fit: fewer than 5 non-rate Top100 plays — comfort falls back to the overall Top100 median accuracy ${acc}% and 75th-percentile star ${star}★; `
          : `Profile fit: comfort point ${acc}% @ ${star}★ from ${p.plainCount} non-rate Top100 plays; `;
        if (p.rateCount >= 3 && p.rateAcc != null) {
          txt += `a separate rate curve from ${p.rateCount} DT/NC/HT plays (median ${(p.rateAcc * 100).toFixed(2)}% @ ${Number(p.rateStar).toFixed(2)}★) predicts DT/NC candidates without an extra DT penalty; `;
        }
        txt += '-2.2% accuracy per extra ★ above the comfort point, HD -0.8%, HR -1.5% (DT -1.2% only under the non-rate curve), clamped at an 80% floor.';
        return txt;
      },
      methodPp: 'Predicted PP: recalculated with the public osu!lazer taiko formula (full combo) at the predicted accuracy; Current PP is your best existing score PP on that map (with its mods, — if unplayed).',
      methodGate: 'Break chance and gain columns follow AlphaOSU conventions: for played maps, Break chance approximates P(predicted PP > current PP) with a normal distribution (std = 15% of predicted PP), and Gain (if beaten) is the change in weighted Top100 sum (0.95ⁿ) when replacing the old score. Unplayed maps have no record to break (—), so their gain is the net change of inserting a new score into Top100. Potential gain = gain × break chance × pass chance (break chance treated as 100% for unplayed maps). Reach gate: Modded★ ≤ comfort star + 1.15★ and pass rate ≥ a dynamic floor relaxing linearly from 25% to 5% (bottoming out at 9★). When every reachable candidate has expected net gain below 1 PP, the default sort switches to Predicted PP (world-top players have near-zero marginal gain under 0.95 decay, which is expected).',
      alphaStrong: 'Difference from AlphaOSU (important)',
      alphaBody: ': AlphaOSU\'s "BP chance" models personal pass-and-into-BP probability, whereas this site uses the community pass rate (passRate) as a proxy. Filter ranges and persistence follow AlphaOSU\'s Recommend page (search queries are not persisted). ⚠ next to a title means heavy extrapolation or hitting the accuracy floor — treat results as a guide only.',
      errorHead: 'Analysis failed',
      errApiTitle: 'Cannot reach the analysis service right now (it may be starting or busy). Please click Analyze again shortly.',
      errApiLink: 'Open the online query site directly →', errApiPrefix: 'Or ', errRetryLater: 'Please try again later.',
      err400: 'Missing or invalid osu! username / ID parameter.', err404: (term) => `Player “${term}” was not found (or has no osu!taiko profile).`,
      err429: 'Too many requests right now, or the server is busy. Please try again shortly.', err503: 'The analysis service is temporarily unavailable. Please try again later.',
      errHint404: 'Check the spelling of the osu! username or numeric ID (you can type a user ID directly, e.g. 18484921).',
      errHint429: 'Queries are rate-limited per minute to protect the shared osu! API quota. Waiting ~15 seconds usually helps.',
      errHint503: 'The analysis service could not complete your request right now. Please retry in a moment.', errHintGeneric: 'Please try again in a moment or check your network connection.',
    },
  };

  function t() { return I18N[state.lang] || I18N.zh; }

  function resolveInitialLang() {
    try {
      const q = new URLSearchParams(location.search).get('lang');
      if (q === 'en' || q === 'zh') return q;
      const saved = localStorage.getItem(LANG_KEY);
      if (saved === 'en' || saved === 'zh') return saved;
    } catch (e) { /* storage unavailable */ }
    return 'zh';
  }

  const state = {
    lang: resolveInitialLang(),
    data: null,
    busy: false,
    term: '',
    apiBase: null, // null = not checked yet; '' = same-origin; URL = hosted API
    apiStatus: 'checking', // 'checking' | 'local' | 'online' | 'offline'
    sortTouched: false, // user explicitly picked a sort (otherwise profile suggestion wins)
    f: {
      search: '', passMin: 0, passMax: 100, breakMin: 20, breakMax: 100,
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
      b.title = t().historyTitle(name);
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
      filterVersion: FILTER_VERSION,
      passMin: f.passMin, passMax: f.passMax,
      breakMin: f.breakMin, breakMax: f.breakMax,
      starMin: f.starMin, starMax: f.starMax,
      hidePlayed: f.hidePlayed, onlyReachable: f.onlyReachable,
      mods: Array.from(f.mods), sort: f.sort, sortTouched: Boolean(state.sortTouched),
      modSchema: MOD_SCHEMA,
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
    const L = t();
    const onlineBase = String(window.TAIKO_PUBLIC_API || '').replace(/\/+$/, '');
    if (msg === 'API_UNAVAILABLE') {
      $('error-text').textContent = L.errApiTitle;
      if (onlineBase) {
        const link = document.createElement('a');
        const qs = [];
        if (state.lang === 'en') qs.push('lang=en');
        const code = String(window.TAIKO_PUBLIC_SHARECODE || '').trim();
        if (code) qs.push('sharecode=' + encodeURIComponent(code));
        link.href = onlineBase + '/' + (qs.length ? '?' + qs.join('&') : '');
        link.target = '_blank';
        link.rel = 'noopener';
        link.textContent = L.errApiLink;
        $('error-hint').textContent = L.errApiPrefix;
        $('error-hint').appendChild(link);
      } else {
        $('error-hint').textContent = L.errRetryLater;
      }
    } else {
      const status = err && err.status;
      if (status === 400) {
        $('error-text').textContent = L.err400;
      } else if (status === 404) {
        $('error-text').textContent = L.err404(state.querying || $('uid-input').value.trim());
      } else if (status === 429) {
        $('error-text').textContent = L.err429;
      } else if (status === 503) {
        $('error-text').textContent = L.err503;
      } else {
        $('error-text').textContent = msg;
      }
      if (status === 404) {
        $('error-hint').textContent = L.errHint404;
      } else if (status === 429) {
        $('error-hint').textContent = L.errHint429;
      } else if (status === 503) {
        $('error-hint').textContent = L.errHint503;
      } else {
        $('error-hint').textContent = L.errHintGeneric;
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
    const L = t();
    const box = $('profile-bento');
    box.innerHTML = '';

    const featured = document.createElement('div');
    featured.className = 'panel featured';
    const label = document.createElement('small');
    label.className = 'tile-label';
    label.textContent = L.profileLabel;
    const name = document.createElement('div');
    name.className = 'profile-name';
    name.textContent = profile.username || '—';
    const note = document.createElement('p');
    note.className = 'featured-note';
    note.textContent = `#${fmtInt(profile.globalRank)} · ${Number(profile.pp).toFixed(2)} PP · `
      + `${Number(profile.accuracy).toFixed(2)}% · ${fmtInt(profile.playCount)} ${L.playsUnit}`
      + (profile.country ? ` · ${profile.country}` : '');
    const foot = document.createElement('span');
    foot.className = 'tile-foot';
    foot.textContent = L.profileFoot(profile);
    featured.append(label, name, note, foot);
    box.appendChild(featured);

    const fb = profile.comfortSource === 'top100_fallback';
    const comfortStar = profile.comfortStar != null ? profile.comfortStar : profile.plainStar;
    const comfortAcc = profile.comfortAcc != null ? profile.comfortAcc : profile.plainAcc;
    const comfortN = fb ? profile.topCount : profile.plainCount;
    box.append(
      tile(L.tileComfort, `${Number(comfortStar).toFixed(2)}★`, L.tileComfortFoot(Number(profile.starCap).toFixed(2), fb)),
      tile(L.tileAcc, `${(Number(comfortAcc) * 100).toFixed(2)}%`, L.tileAccFoot(comfortN, fb)),
      tile('BP1 / BP100', `${profile.top1Pp != null ? Number(profile.top1Pp).toFixed(1) : '—'} / ${profile.bp100Pp != null ? Number(profile.bp100Pp).toFixed(1) : '—'}`, L.tileBpFoot),
      tile(L.tileReach, `${profile.reachableCount} / ${profile.candidateCount}`,
        L.tileReachFoot(Number(profile.starCap).toFixed(2), Math.round(Number(profile.minPassRate) * 100)), 'tile-b'),
      tile(L.tileBase, `${Math.round(Number(profile.baseWeightedPp))}`, L.tileBaseFoot),
    );
  }

  function renderRows(rows) {
    const L = t();
    const box = $('rows');
    box.innerHTML = '';
    if (!rows.length) {
      const tr = document.createElement('tr');
      tr.className = 'empty-row';
      const td = document.createElement('td');
      td.colSpan = 11;
      td.textContent = L.emptyRow;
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
        mapWrap.appendChild(warnIcon(L.warnTitle));
      }
      const sub = document.createElement('span');
      sub.className = 'map-sub';
      const baseBits = [L.baseStar(Number(r.baseStar).toFixed(2)), L.lengthLabel(fmtTime(r.lengthSec))];
      if (r.played) baseBits.push(L.playedTag);
      if (!r.reachable) baseBits.push(L.unreachableTag);
      sub.textContent = baseBits.join(' · ');
      const sub2 = document.createElement('span');
      sub2.className = 'map-sub';
      sub2.textContent = L.predAcc((Number(r.accPred) * 100).toFixed(1));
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

      const tdPpHour = document.createElement('td');
      tdPpHour.className = 'num';
      const pph = document.createElement('span');
      pph.className = 'len-value';
      pph.textContent = `${Number(r.ppPerHour).toFixed(1)}`;
      tdPpHour.appendChild(pph);
      tr.appendChild(tdPpHour);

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
        dash.title = L.unplayedBreakTitle;
        tdBreak.appendChild(dash);
      }
      tr.appendChild(tdBreak);

      const tdGainBreak = document.createElement('td');
      tdGainBreak.className = 'num';
      const gb = document.createElement('span');
      const gbVal = Number(r.gainBreak);
      gb.className = gbVal >= 0.05 ? 'gain-pos' : 'gain-zero';
      gb.textContent = gbVal >= 0.05 ? `+${gbVal.toFixed(2)}` : '0';
      if (gbVal < 0.05) {
        const bp = state.data && state.data.profile && state.data.profile.bp100Pp != null
          ? Number(state.data.profile.bp100Pp).toFixed(1)
          : '—';
        gb.title = L.gainZeroTitle(bp);
        tdGainBreak.appendChild(gb);
        const zeroNote = document.createElement('span');
        zeroNote.className = 'map-sub gain-zero-note';
        zeroNote.textContent = L.gainZeroTag;
        tdGainBreak.appendChild(zeroNote);
      } else {
        tdGainBreak.appendChild(gb);
        if (!r.played) gb.title = L.unplayedGainTitle;
      }
      tr.appendChild(tdGainBreak);

      const tdPass = document.createElement('td');
      tdPass.className = 'num';
      const passSpan = document.createElement('span');
      passSpan.className = 'pct-text';
      passSpan.style.color = pctColor(r.passRate);
      passSpan.textContent = `${Math.round(Number(r.passRate) * 100)}%`;
      passSpan.title = L.passProxyTitle;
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
    const L = t();
    $('table-summary').textContent = L.summaryText(rows.length, all.length);
    $('table-sort-label').textContent = L.sortByLabel(L.sortLabels[f.sort] || L.sortLabels.gainExpect);
    const noteEl = $('gain-note');
    if (noteEl) {
      const profile = (state.data && state.data.profile) || {};
      const maxBreak = rows.length ? Math.max(...rows.map((r) => Number(r.gainBreak) || 0)) : 0;
      if (rows.length && maxBreak < 0.05) {
        const maxPp = Math.max(...rows.map((r) => Number(r.ppPred) || 0));
        const bp = profile.bp100Pp != null ? Number(profile.bp100Pp).toFixed(1) : '—';
        noteEl.textContent = L.gainZeroNote(bp, maxPp.toFixed(1), f.sort === 'ppPred');
        noteEl.classList.remove('hidden');
      } else {
        noteEl.classList.add('hidden');
      }
    }
    renderRows(rows);
    saveFilter();
  }

  function applySavedFilter(starMax) {
    const loaded = loadSavedFilter();
    // Old filter payloads (no filterVersion) are discarded so new defaults
    // take effect: passMin=0 and profile-aware default sort.
    const saved = loaded.filterVersion === FILTER_VERSION ? loaded : {};
    const f = state.f;
    f.search = '';
    const num = (v, dflt) => (typeof v === 'number' && Number.isFinite(v) ? v : dflt);
    f.passMin = num(saved.passMin, 0);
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
    const profile = (state.data && state.data.profile) || {};
    const suggested = I18N.zh.sortLabels[profile.suggestedSort] ? profile.suggestedSort : 'gainExpect';
    state.sortTouched = Boolean(saved.sortTouched);
    f.sort = state.sortTouched && I18N.zh.sortLabels[saved.sort] ? saved.sort : suggested;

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

  function renderResultTexts(data) {
    const L = t();
    const p = (data && data.profile) || {};
    const ds = (data && data.dataset) || {};
    $('result-meta').textContent = L.resultMeta(p.username || state.term || '—', ds);
    const scopeEl = $('scope-banner');
    if (scopeEl) {
      const rawStar = p.comfortStar != null ? p.comfortStar : p.plainStar;
      const ps = rawStar != null ? Number(rawStar) : NaN;
      const low = Number.isFinite(ps) && ps < 5.0;
      scopeEl.classList.toggle('warn', low);
      scopeEl.textContent = low ? L.scopeResultLow(ps.toFixed(2)) : L.scopeResultOk;
    }
    $('footer-stats').textContent = L.footerStats;
    if (p.starCap != null && p.minPassRate != null) {
      $('gate-hint').textContent = L.gateText(Number(p.starCap).toFixed(2), Math.round(Number(p.minPassRate) * 100));
    } else {
      $('gate-hint').textContent = L.gateDefault;
    }

    $('method-dataset').textContent = L.methodDataset(ds);
    $('method-profile').textContent = L.methodProfile(p);
    $('method-pp').textContent = L.methodPp;
    $('method-gate').textContent = L.methodGate;
    $('method-alpha').innerHTML = '';
    const alphaStrong = document.createElement('b');
    alphaStrong.textContent = L.alphaStrong;
    $('method-alpha').append(alphaStrong, L.alphaBody);
  }

  function renderResult(data) {
    state.data = data;
    const recs = data.recommendations || [];

    renderProfile(data.profile || {});
    renderResultTexts(data);

    const maxStar = recs.length ? Math.max(...recs.map((r) => Number(r.star) || 0)) : 10;
    const starMax = Math.max(1, Math.ceil(maxStar));
    applySavedFilter(starMax);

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

  function updateBadge() {
    const badge = $('api-badge');
    const L = t();
    const live = state.apiStatus === 'local' || state.apiStatus === 'online';
    let text = L.badgeChecking;
    if (state.apiStatus === 'local') text = L.badgeLocal;
    else if (state.apiStatus === 'online') text = L.badgeOnline;
    else if (state.apiStatus === 'offline') text = L.badgeOffline;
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
          state.apiStatus = 'local';
          updateBadge();
          return '';
        }
        // Local server without its own keys: it proxies /api/analyze upstream.
        const pub = publicApiBase();
        if (pub) {
          state.apiBase = ''; // same-origin proxy avoids cross-origin browser quirks
          state.apiStatus = 'online';
          updateBadge();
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
          state.apiStatus = 'online';
          updateBadge();
          return pub;
        }
      } catch (e) { /* fall through */ }
    }

    state.apiBase = '';
    state.apiStatus = 'offline';
    updateBadge();
    return '';
  }

  async function analyze(term, opts = {}) {
    term = String(term || '').trim();
    if (!term || state.busy) return;
    state.querying = term;
    hideError();
    state.busy = true;
    const L = t();
    const syncBtn = $('sync-btn');
    const mainBtn = $('analyze-btn');
    if (opts.sync) {
      syncBtn.disabled = true;
      syncBtn.textContent = L.syncingBtn;
    } else {
      mainBtn.disabled = true;
      mainBtn.textContent = L.analyzingBtn;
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
          lastErr = new Error(payload.error || 'Service unavailable');
          lastErr.status = 503;
          continue; // e.g. local server running without credentials
        }
        if (!res.ok || payload.ok === false) {
          const err = new Error(payload.error || `Request failed (HTTP ${res.status})`);
          err.status = res.status;
          throw err;
        }
        if (base !== state.apiBase || state.apiStatus === 'offline') {
          state.apiBase = base;
          state.apiStatus = base === '' ? (state.apiStatus === 'local' ? 'local' : 'online') : 'online';
          updateBadge();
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
      const cur = t();
      mainBtn.disabled = false;
      mainBtn.textContent = cur.analyzeBtn;
      syncBtn.disabled = false;
      syncBtn.textContent = cur.syncBtn;
    }
  }

  /* ---- language switching ----------------------------------------------- */

  function applyLang(lang, updateUrl) {
    state.lang = lang === 'en' ? 'en' : 'zh';
    const L = t();
    try { localStorage.setItem(LANG_KEY, state.lang); } catch (e) { /* storage unavailable */ }
    document.documentElement.lang = state.lang === 'en' ? 'en' : 'zh-CN';
    document.title = L.metaTitle;
    const meta = document.querySelector('meta[name="description"]');
    if (meta) meta.setAttribute('content', L.metaDesc);

    document.querySelectorAll('[data-lang-btn]').forEach((btn) => {
      const active = btn.getAttribute('data-lang-btn') === state.lang;
      btn.classList.toggle('active', active);
      btn.setAttribute('aria-pressed', String(active));
    });

    document.querySelectorAll('[data-i18n]').forEach((el) => {
      const v = L[el.getAttribute('data-i18n')];
      if (typeof v === 'string') el.textContent = v;
    });
    document.querySelectorAll('[data-i18n-html]').forEach((el) => {
      const v = L[el.getAttribute('data-i18n-html')];
      if (typeof v === 'string') el.innerHTML = v;
    });
    const attrMap = [
      ['data-i18n-placeholder', 'placeholder'],
      ['data-i18n-title', 'title'],
      ['data-i18n-aria', 'aria-label'],
    ];
    attrMap.forEach(([attr, target]) => {
      document.querySelectorAll(`[${attr}]`).forEach((el) => {
        const v = L[el.getAttribute(attr)];
        if (typeof v === 'string') el.setAttribute(target, v);
      });
    });

    renderHistory();
    updateBadge();
    if (state.data) {
      renderProfile(state.data.profile || {});
      renderResultTexts(state.data);
    } else {
      $('gate-hint').textContent = L.gateDefault;
    }
    // Re-run slider callbacks to refresh range readouts (and visible rows) in current language.
    $('pass-min').dispatchEvent(new Event('input'));
    $('break-min').dispatchEvent(new Event('input'));
    $('star-min').dispatchEvent(new Event('input'));

    if (updateUrl) {
      try {
        const url = new URL(location.href);
        url.searchParams.set('lang', state.lang);
        history.replaceState(null, '', url.toString());
      } catch (e) { /* history API unavailable */ }
    }
  }

  /* ---- init ------------------------------------------------------------- */

  function init() {
    applyLang(state.lang, false);
    renderHistory();
    checkApi();

    bindDualRange($('pass-min'), $('pass-max'), $('pass-fill'), (a, b) => {
      state.f.passMin = a;
      state.f.passMax = b;
      $('pass-readout').textContent = t().passReadout(a, b);
      applyFilters();
    });
    bindDualRange($('break-min'), $('break-max'), $('break-fill'), (a, b) => {
      state.f.breakMin = a;
      state.f.breakMax = b;
      $('break-readout').textContent = t().breakReadout(a, b);
      applyFilters();
    });
    bindDualRange($('star-min'), $('star-max'), $('star-fill'), (a, b) => {
      state.f.starMin = a;
      state.f.starMax = b;
      $('star-readout').textContent = t().starReadout(a, b);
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
      state.sortTouched = true;
      state.f.sort = e.target.value;
      applyFilters();
    });

    document.querySelectorAll('[data-lang-btn]').forEach((btn) => {
      btn.addEventListener('click', () => {
        applyLang(btn.getAttribute('data-lang-btn'), true);
      });
    });

    const preset = new URLSearchParams(location.search).get('uid');
    if (preset) {
      $('uid-input').value = preset;
      analyze(preset);
    }
  }

  init();
})();
