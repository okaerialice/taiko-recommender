#!/usr/bin/env python3
"""Generate public data/recommend.json from osu! API v2 public endpoints.

Usage:
    export OSU_CLIENT_ID=...
    export OSU_CLIENT_SECRET=...
    python scripts/build_dataset.py --limit 200 --hard-limit 120

Methodology (public, non-personalized, stdlib only):

* Beatmap pool: ranked osu!taiko beatmaps listed by /beatmapsets/search:
  the --limit most-played maps (default sort: plays_desc, so community
  statistics have enough samples) plus a deterministic high-star stratified
  supplement (--hard-limit, default 120): 60% from the 7.2-8.2★ base-star
  crossover band and the rest above 8.2★, picked by play count from a
  difficulty_desc scan. The supplement lets top players see candidates whose
  modded star rating (9.5-11.5★) and predicted PP are near their Top100.
* Per-mod difficulty: POST /beatmaps/{id}/attributes with real modded
  attributes (star_rating, max_combo, mono_stamina_factor) for all 8
  HD/HR/DT mod combinations.
* passRate: community pass ratio = passcount / playcount from public beatmap
  statistics, smoothed toward the pool-wide pass rate with a Beta prior
  (--prior-plays pseudo-plays). The number is an all-mod aggregate because
  the public API does not expose per-mod pass counts.
* netPP: estimated single-play PP using the open-source osu!lazer
  TaikoPerformanceCalculator formula (difficulty version 20260706) assuming a
  full combo at a fixed reference accuracy (--reference-accuracy, default
  0.97). The public attributes endpoint exposes mono_stamina_factor (used),
  but not rhythm_difficulty / consistency_factor, so rhythm penalty is
  disabled and consistency_factor stays at 1.0 -- a documented approximation,
  not any player's exact in-game PP.
* ppPerHour: netPP / expected play time in hours (DT shortens the beatmap by
  1.5x).

Only client-credentials (public) endpoints are used. Never commit credentials,
personal scores or OAuth user tokens.
"""

import argparse
import datetime
import json
import math
import os
import statistics
import sys
import time
import urllib.error
import urllib.parse
import urllib.request

API = "https://osu.ppy.sh/api/v2"
TOKEN_URL = "https://osu.ppy.sh/oauth/token"
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
DEFAULT_OUT = os.path.join(ROOT, "data", "recommend.json")

# (item mods label, mods sent to API). "NM" is the item-level label used by
# the frontend, while the attributes endpoint expects an empty mod list.
# taiko supports all 8 HD/HR/DT combinations (NM or any non-empty subset).
MOD_VARIANTS = [
    (["NM"], []),
    (["HD"], ["HD"]),
    (["HR"], ["HR"]),
    (["DT"], ["DT"]),
    (["HD", "HR"], ["HD", "HR"]),
    (["HD", "DT"], ["HD", "DT"]),
    (["HR", "DT"], ["HR", "DT"]),
    (["HD", "HR", "DT"], ["HD", "HR", "DT"]),
]

# High-star stratified supplement: ranked taiko maps whose base (NM) star is
# above the popular pool's ceiling. 7.2-8.2 covers the 9.5-11.5 modded range
# where top players actually gain PP; >8.2 adds NM/HR challenges for the very
# top of the leaderboard. Selection is deterministic: top playcount within
# each band from the difficulty_desc search.
HARD_BAND_MIN = 7.2
HARD_BAND_MAX = 8.2
HARD_BAND_SHARE = 0.6

_PACE = {"seconds": 1.05, "last": 0.0}


def _pace_wait(seconds: float) -> None:
    if seconds <= 0:
        return
    now = time.monotonic()
    delta = seconds - (now - _PACE["last"])
    if delta > 0:
        time.sleep(delta)
    _PACE["last"] = time.monotonic()


def _request_json(method: str, url: str, access_token: str = None, payload=None,
                  form=None, retries: int = 4):
    """Small rate-limited JSON client with retry/backoff for public endpoints."""
    headers = {
        "Accept": "application/json",
        "User-Agent": "taiko-recommender-dataset/1.0 (public static site)",
    }
    data = None
    if payload is not None:
        data = json.dumps(payload).encode("utf-8")
        headers["Content-Type"] = "application/json"
    elif form is not None:
        data = urllib.parse.urlencode(form).encode("utf-8")
        headers["Content-Type"] = "application/x-www-form-urlencoded"
    if access_token:
        headers["Authorization"] = f"Bearer {access_token}"

    for attempt in range(retries + 1):
        _pace_wait(_PACE["seconds"])
        req = urllib.request.Request(url, data=data, headers=headers, method=method)
        try:
            with urllib.request.urlopen(req, timeout=30) as res:
                raw = res.read()
                return json.loads(raw) if raw else {}
        except urllib.error.HTTPError as err:
            detail = ""
            try:
                detail = err.read().decode("utf-8", "replace")[:300]
            except Exception:
                pass
            if err.code == 429 and attempt < retries:
                retry_after = err.headers.get("Retry-After")
                time.sleep(float(retry_after) if retry_after and retry_after.isdigit() else 5 * (attempt + 1))
                continue
            if 500 <= err.code < 600 and attempt < retries:
                time.sleep(2 ** attempt)
                continue
            hint = ""
            if err.code in (401, 403):
                hint = "（检查 OSU_CLIENT_ID / OSU_CLIENT_SECRET 是否正确）"
            raise RuntimeError(f"osu! API {method} {url} 失败：HTTP {err.code}{hint} {detail}".strip()) from None
        except urllib.error.URLError as err:
            if attempt < retries:
                time.sleep(2 ** attempt)
                continue
            raise RuntimeError(f"osu! API {method} {url} 失败：{err.reason}") from None
        except OSError as err:
            # Read timeouts / connection resets raise raw OSError (not URLError).
            if attempt < retries:
                time.sleep(2 ** attempt)
                continue
            raise RuntimeError(f"osu! API {method} {url} 失败：{err}") from None


def token(client_id: str, client_secret: str) -> str:
    res = _request_json("POST", TOKEN_URL, form={
        "client_id": client_id,
        "client_secret": client_secret,
        "grant_type": "client_credentials",
        "scope": "public",
    })
    access_token = res.get("access_token")
    if not access_token:
        raise RuntimeError(f"获取 osu! token 失败：{res}")
    return access_token


def search_ranked_taiko(access: str, limit: int, sort: str = "plays_desc") -> list:
    """Collect beatmap IDs for ranked taiko beatmaps via cursor pagination."""
    ids = []
    seen = set()
    cursor = None
    seen_cursors = set()
    for _ in range(100):
        params = {"m": 1, "s": "ranked", "sort": sort}
        if cursor:
            params["cursor_string"] = cursor
        url = API + "/beatmapsets/search?" + urllib.parse.urlencode(params)
        data = _request_json("GET", url, access)
        beatmapsets = data.get("beatmapsets") or []
        for beatmapset in beatmapsets:
            for bm in beatmapset.get("beatmaps") or []:
                mode_ok = bm.get("mode_int") == 1 or bm.get("mode") == "taiko"
                status_ok = bm.get("status", "ranked") == "ranked"
                if mode_ok and status_ok and bm.get("id") not in seen:
                    seen.add(bm["id"])
                    ids.append(bm["id"])
                    if len(ids) >= limit:
                        return ids
        next_cursor = data.get("cursor_string")
        if not next_cursor or next_cursor in seen_cursors:
            break
        seen_cursors.add(next_cursor)
        cursor = next_cursor
    return ids


def search_hard_taiko(access: str, limit: int, min_plays: int = 50, max_pages: int = 12) -> list:
    """Deterministically pick high-star ranked taiko maps for the supplement.

    Scans beatmapsets/search sorted by difficulty_desc and keeps ranked taiko
    beatmaps with enough public plays, bucketed into the modded-crossover band
    [7.2, 8.2] and the harder >8.2 band. Within each band the maps with the
    most plays win (more reliable pass statistics). Returns up to `limit` IDs.
    """
    if limit <= 0:
        return []
    band = {}
    high = {}
    cursor = None
    seen_cursors = set()
    for _ in range(max_pages):
        params = {"m": 1, "s": "ranked", "sort": "difficulty_desc"}
        if cursor:
            params["cursor_string"] = cursor
        url = API + "/beatmapsets/search?" + urllib.parse.urlencode(params)
        data = _request_json("GET", url, access)
        for beatmapset in data.get("beatmapsets") or []:
            for bm in beatmapset.get("beatmaps") or []:
                mode_ok = bm.get("mode_int") == 1 or bm.get("mode") == "taiko"
                status_ok = bm.get("status", "ranked") == "ranked"
                if not (mode_ok and status_ok):
                    continue
                plays = int(bm.get("playcount") or 0)
                star = float(bm.get("difficulty_rating") or 0.0)
                if plays < min_plays or star <= 0:
                    continue
                entry = {"id": bm["id"], "star": star, "plays": plays}
                if HARD_BAND_MIN <= star <= HARD_BAND_MAX:
                    band[bm["id"]] = entry
                elif star > HARD_BAND_MAX:
                    high[bm["id"]] = entry
        next_cursor = data.get("cursor_string")
        if not next_cursor or next_cursor in seen_cursors:
            break
        seen_cursors.add(next_cursor)
        cursor = next_cursor

    def ranked(entries):
        return sorted(entries.values(), key=lambda e: (-e["plays"], -e["star"], e["id"]))

    band_ranked = ranked(band)
    high_ranked = ranked(high)
    band_quota = min(len(band_ranked), max(1, int(round(limit * HARD_BAND_SHARE))))
    high_quota = min(len(high_ranked), limit - band_quota)
    chosen = [e["id"] for e in band_ranked[:band_quota]]
    chosen += [e["id"] for e in high_ranked[:high_quota]]
    # Top up from whichever band still has candidates (e.g. small --limit).
    if len(chosen) < limit:
        picked = set(chosen)
        for entries in (band_ranked, high_ranked):
            for e in entries:
                if len(chosen) >= limit:
                    break
                if e["id"] not in picked:
                    picked.add(e["id"])
                    chosen.append(e["id"])
    return chosen[:limit]


def _load_existing_items(path: str) -> dict:
    """Load items from an existing dataset for --reuse-existing (best effort)."""
    if not path or not os.path.isfile(path):
        return {}
    try:
        with open(path, encoding="utf-8") as fd:
            payload = json.load(fd)
    except (OSError, ValueError):
        return {}
    out = {}
    for item in payload.get("items") or []:
        if isinstance(item, dict) and item.get("id") is not None:
            out[(item["id"], tuple(item.get("mods") or []))] = item
    return out


def fetch_beatmaps(access: str, ids: list) -> dict:
    """Fetch BeatmapExtended objects in batches of 50 via ids[]."""
    out = {}
    for start in range(0, len(ids), 50):
        batch = ids[start:start + 50]
        query = urllib.parse.urlencode([("ids[]", i) for i in batch])
        data = _request_json("GET", f"{API}/beatmaps?{query}", access)
        items = data.get("beatmaps", []) if isinstance(data, dict) else data
        for bm in items or []:
            if isinstance(bm, dict) and bm.get("id") is not None:
                out[bm["id"]] = bm
    return out


def fetch_attributes(access: str, beatmap_id: int, mods: list) -> dict:
    """Real modded difficulty attributes (star_rating, rhythm_difficulty, ...)."""
    data = _request_json(
        "POST",
        f"{API}/beatmaps/{beatmap_id}/attributes",
        access,
        payload={"mods": mods, "ruleset": "taiko"},
    )
    if isinstance(data, dict) and isinstance(data.get("attributes"), dict):
        return data["attributes"]
    return data if isinstance(data, dict) else {}


# ---------------------------------------------------------------------------
# osu!taiko PP estimate (port of osu!lazer TaikoPerformanceCalculator)
# ---------------------------------------------------------------------------

def _clamp(value: float, low: float = 0.0, high: float = 1.0) -> float:
    return max(low, min(high, value))


def deviation_upper_bound(great_fraction: float, total_hits: int, great_window: float) -> float:
    """Upper bound of tap deviation (ms) for a given great fraction (lazer formula)."""
    z = 2.32634787404  # 99% one-tailed normal critical value
    n = max(1, int(total_hits))
    p = _clamp(great_fraction, 1e-9, 1.0)
    p_lower = (n * p + z * z / 2) / (n + z * z) - z / (n + z * z) * math.sqrt(
        n * p * (1 - p) + z * z / 4
    )
    p_lower = _clamp(p_lower, 1e-9, 1.0)
    # sqrt(2) * erf_inv(p) == NormalDist().inv_cdf((p + 1) / 2)
    return great_window / statistics.NormalDist().inv_cdf((p_lower + 1) / 2)


def _logistic(x: float, midpoint: float, multiplier: float, max_value: float) -> float:
    exponent = _clamp(-(x - midpoint) * multiplier, -60.0, 60.0)
    return max_value / (1.0 + math.exp(exponent))


def taiko_pp(star: float, rhythm_difficulty, od: float, mods, total_hits: int,
             reference_accuracy: float = 0.97, mono_stamina_factor: float = 0.0) -> float:
    """Estimate PP for a full-combo play at reference accuracy.

    Ported from osu!lazer's open-source TaikoPerformanceCalculator
    (difficulty version 20260706). Public attributes do not expose
    rhythm_difficulty / consistency_factor, so rhythm penalty is skipped and
    consistency_factor stays 1.0; mono_stamina_factor is taken from the API.
    """
    if star <= 0 or total_hits <= 0 or not (0.5 < reference_accuracy <= 1.0):
        return 0.0
    mods = set(mods)
    total_hits = max(1, int(total_hits))
    clock_rate = 1.5 if "DT" in mods else 1.0
    od_eff = min(10.0, od * 1.4) if "HR" in mods else od
    great_window = (math.floor(50.0 - 3.0 * od_eff) - 0.5) / clock_rate
    if great_window <= 0:
        return 0.0

    # Accuracy = (great + 0.5 * ok) / total; with no miss/meh this maps accuracy
    # to the great fraction used by lazer's deviation estimator.
    great_fraction = 2.0 * reference_accuracy - 1.0
    ur = deviation_upper_bound(great_fraction, total_hits, great_window) * 10.0
    if ur <= 0:
        return 0.0

    rhythm_factor = 0.0
    if rhythm_difficulty is not None:
        rhythm_factor = _clamp((float(rhythm_difficulty) / star - 0.15) / (0.4 - 0.15))
    exp_ur = deviation_upper_bound(1.0, total_hits, great_window) * 10.0
    max_ur = deviation_upper_bound(0.8, total_hits, great_window) * 10.0
    rhythm_penalty = 1.0 - _logistic(
        ur,
        midpoint=(exp_ur + max_ur) / 2.0,
        multiplier=10.0 / (max_ur - exp_ur) if max_ur > exp_ur else 0.0,
        max_value=0.25 * rhythm_factor ** 3,
    )

    consistency_factor = 1.0  # not exposed by public attributes
    total_difficult_hits = total_hits * consistency_factor

    base_difficulty = 5.0 * max(1.0, star * rhythm_penalty / 0.110) - 4.0
    difficulty_value = min(base_difficulty ** 3 / 69052.51, base_difficulty ** 2.25 / 1250.0)
    difficulty_value *= 1.0 + 0.10 * max(0.0, star - 10.0)
    difficulty_value *= 1.0 + 0.25 * total_difficult_hits / (total_difficult_hits + 4000.0)
    if "HD" in mods:
        difficulty_value *= 1.0 + 0.1 * 0.2  # non-convert, non-classic hidden bonus
    mono_exponent = 2.0 + mono_stamina_factor
    mono_shift = 500.0 - 100.0 * (mono_stamina_factor * 3.0)
    difficulty_value *= math.erf(mono_shift / (math.sqrt(2) * ur)) ** mono_exponent

    accuracy_value = 470.0 * (0.9885 ** ur)
    accuracy_value *= 1.0 + (50.0 / ur) ** 2 * (star ** 2.8) / 600.0
    if "HD" in mods:
        accuracy_value *= 1.075
    accuracy_value *= 1.0 + 0.3 * total_difficult_hits / (total_difficult_hits + 4000.0)

    return difficulty_value * 1.08 + accuracy_value * 1.1


# ---------------------------------------------------------------------------
# Dataset assembly
# ---------------------------------------------------------------------------

def smoothed_pass_rate(passes: int, plays: int, prior_rate: float, prior_plays: int) -> float:
    """Beta-binomial style shrinkage of passcount/playcount toward pool rate."""
    if plays <= 0:
        return _clamp(prior_rate, 0.01, 0.99)
    rate = (passes + prior_plays * prior_rate) / (plays + prior_plays)
    return round(_clamp(rate, 0.01, 0.99), 2)


def beatmap_title(beatmap: dict) -> str:
    """Build a display title from the nested beatmapset and difficulty name."""
    beatmapset = beatmap.get("beatmapset") or {}
    title = beatmapset.get("title") or beatmap.get("title") or ""
    artist = beatmapset.get("artist") or ""
    version = beatmap.get("version") or ""
    name = f"{artist} - {title}" if artist and title else (title or artist)
    if version:
        name = f"{name} [{version}]" if name else version
    return name or f"Beatmap {beatmap.get('id')}"


def estimate(beatmap: dict, mods_label: list, mods_api: list, attributes: dict,
             pass_rate: float, reference_accuracy: float = 0.97) -> dict:
    """Build one public recommendation item from public beatmap/attribute data."""
    star = float(attributes.get("star_rating", beatmap.get("difficulty_rating", 0)))
    total_hits = int(beatmap.get("count_circles") or 0)
    if total_hits <= 0:
        total_hits = int(attributes.get("max_combo") or beatmap.get("max_combo") or 1)
    od = float(beatmap.get("accuracy", 5.0))
    mono_stamina = float(attributes.get("mono_stamina_factor") or 0.0)
    pp = taiko_pp(
        star,
        attributes.get("rhythm_difficulty"),
        od,
        mods_api,
        total_hits,
        reference_accuracy,
        mono_stamina,
    )

    length_sec = int(beatmap.get("hit_length") or beatmap.get("total_length") or 0)
    play_sec = max(1.0, length_sec / (1.5 if "DT" in mods_api else 1.0))
    pp_per_hour = round(pp * 3600.0 / max(60.0, play_sec), 1)
    plays = int(beatmap.get("playcount") or 0)
    return {
        "id": beatmap["id"],
        "title": beatmap_title(beatmap),
        "star": round(star, 2),
        "mods": mods_label,
        "lengthSec": length_sec,
        "gameMode": int(beatmap.get("mode_int", 1)),
        "passRate": pass_rate,
        "netPP": round(pp, 1),
        "ppPerHour": pp_per_hour,
        "note": f"社区样本 {plays} 次游玩 · 全连 {round(reference_accuracy * 100)}% 准确率基准（估算）",
        "url": f"https://osu.ppy.sh/beatmaps/{beatmap['id']}",
        # Inputs of taiko_pp, kept so local personal analysis can re-estimate PP
        # at the player's own accuracy instead of the fixed reference value.
        "od": round(od, 2),
        "totalHits": total_hits,
        "monoStamina": round(mono_stamina, 5),
    }


def build(access: str, args) -> dict:
    ids = search_ranked_taiko(access, args.limit, args.sort)
    known = set(ids)
    hard_limit = int(getattr(args, "hard_limit", 0) or 0)
    if hard_limit > 0:
        hard_ids = search_hard_taiko(access, hard_limit, args.min_plays)
        added = [bid for bid in hard_ids if bid not in known]
        ids.extend(added)
        print(
            f"高星分层补充：候选 {len(hard_ids)} 张，新增 {len(added)} 张（池子共 {len(ids)} 张）",
            file=sys.stderr,
        )
    print(f"找到 {len(ids)} 张 ranked taiko 谱面，开始获取详情…", file=sys.stderr)
    if not ids:
        raise RuntimeError("未找到 ranked taiko 谱面，请检查 osu! API 返回或 --sort 参数")

    beatmaps_by_id = fetch_beatmaps(access, ids)
    beatmaps = []
    for bid in ids:
        bm = beatmaps_by_id.get(bid)
        if not bm:
            continue
        # Reject std converts and maps without enough public play statistics.
        mode_ok = bm.get("mode_int") == 1 or bm.get("mode") == "taiko"
        if not mode_ok:
            continue
        if int(bm.get("playcount") or 0) < args.min_plays:
            continue
        beatmaps.append(bm)
    if not beatmaps:
        raise RuntimeError(f"没有满足 --min-plays {args.min_plays} 的 taiko 谱面，无法生成可信统计")

    total_passes = sum(int(bm.get("passcount") or 0) for bm in beatmaps)
    total_plays = sum(int(bm.get("playcount") or 0) for bm in beatmaps)
    prior_rate = total_passes / total_plays if total_plays else 0.5
    print(
        f"保留 {len(beatmaps)} 张谱面；社区整体通过率 {prior_rate:.1%}"
        f"（{total_passes}/{total_plays} 次游玩）",
        file=sys.stderr,
    )

    existing = {}
    partial_path = args.output + ".partial"
    if getattr(args, "reuse_existing", False):
        existing.update(_load_existing_items(args.output))
        existing.update(_load_existing_items(partial_path))
    items = []
    reused = 0
    fetched = 0
    for index, bm in enumerate(beatmaps):
        passes = int(bm.get("passcount") or 0)
        plays = int(bm.get("playcount") or 0)
        pass_rate = smoothed_pass_rate(passes, plays, prior_rate, args.prior_plays)
        for mods_label, mods_api in MOD_VARIANTS:
            cached = existing.get((bm["id"], tuple(mods_label)))
            if cached is not None:
                item = dict(cached)
                item["passRate"] = pass_rate
                items.append(item)
                reused += 1
                continue
            try:
                attrs = fetch_attributes(access, bm["id"], mods_api)
            except RuntimeError as exc:
                print(f"跳过 beatmap {bm['id']} {mods_label}: {exc}", file=sys.stderr)
                continue
            fetched += 1
            if not attrs or not attrs.get("star_rating"):
                continue
            items.append(estimate(bm, mods_label, mods_api, attrs, pass_rate, args.reference_accuracy))
        if (index + 1) % 10 == 0 or index == len(beatmaps) - 1:
            print(
                f"进度 {index + 1}/{len(beatmaps)} 张谱面，已生成 {len(items)} 条"
                f"（复用 {reused}，新请求 {fetched}）",
                file=sys.stderr,
            )
            if getattr(args, "reuse_existing", False):
                # Crash-safe checkpoint: an interrupted incremental run resumes
                # from this file instead of re-fetching every new map's mods.
                with open(partial_path, "w", encoding="utf-8") as fd:
                    json.dump({"generatedAt": datetime.date.today().isoformat(), "notice": "", "items": items}, fd, ensure_ascii=False)

    if not items:
        raise RuntimeError("没有任何条目生成成功")
    notice = (
        "公开社区数据：存活率为 osu! API passcount/playcount 聚合值（全 Mod 综合，已做小样本平滑）；"
        f"预计 PP 基于 osu!lazer 公开 taiko 算法按全连 {round(args.reference_accuracy * 100)}% 准确率基准估算，"
        "非个性化预测。"
    )
    return {
        "generatedAt": datetime.date.today().isoformat(),
        "notice": notice,
        "items": items,
    }


def main():
    parser = argparse.ArgumentParser(description="Generate public taiko recommendation dataset from osu! API v2.")
    parser.add_argument("--client-id", default=os.environ.get("OSU_CLIENT_ID"))
    parser.add_argument("--client-secret", default=os.environ.get("OSU_CLIENT_SECRET"))
    parser.add_argument("--limit", type=int, default=200, help="最多拉取多少张 ranked taiko 谱面")
    parser.add_argument(
        "--hard-limit", type=int, default=120,
        help="按难度分层补充的高星谱面数量（7.2-8.2★ 与 >8.2★ 两个区间，0 关闭）",
    )
    parser.add_argument(
        "--reuse-existing", action="store_true",
        help="复用 --output 文件中已有的谱面 × Mod 条目（仅补新谱面，本地增量重建用）",
    )
    parser.add_argument("--sort", default="plays_desc", help="beatmapsets/search 排序，如 plays_desc / ranked_desc")
    parser.add_argument("--min-plays", type=int, default=50, help="低于该游玩次数的谱面不纳入")
    parser.add_argument("--prior-plays", type=int, default=50, help="存活率平滑的先验游玩次数")
    parser.add_argument("--reference-accuracy", type=float, default=0.97, help="PP 估算基准准确率（0.5~1.0）")
    parser.add_argument("--pace", type=float, default=1.05, help="两次 API 请求的最小间隔秒数（官方建议 ≤60 次/分钟）")
    parser.add_argument("--output", default=DEFAULT_OUT)
    args = parser.parse_args()

    if not args.client_id or not args.client_secret:
        parser.error("provide --client-id / --client-secret or OSU_CLIENT_ID / OSU_CLIENT_SECRET env vars")
    if not (0.5 < args.reference_accuracy <= 1.0):
        parser.error("--reference-accuracy must be in (0.5, 1.0]")
    _PACE["seconds"] = max(0.0, args.pace)

    access = token(args.client_id, args.client_secret)
    payload = build(access, args)
    os.makedirs(os.path.dirname(os.path.abspath(args.output)), exist_ok=True)
    with open(args.output, "w", encoding="utf-8") as fd:
        json.dump(payload, fd, ensure_ascii=False, indent=2)
        fd.write("\n")
    partial_path = args.output + ".partial"
    if os.path.isfile(partial_path):
        try:
            os.remove(partial_path)
        except OSError:
            pass
    print(f"Wrote {len(payload['items'])} items to {args.output}", file=sys.stderr)


if __name__ == "__main__":
    main()
