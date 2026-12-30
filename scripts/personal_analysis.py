#!/usr/bin/env python3
"""Personalized PP analysis for local deployment.

Pure functions only (no network, stdlib + build_dataset.taiko_pp). The local
server (serve.py) fetches a player's public taiko profile and top-100 scores
from the osu! API v2 and feeds them here together with the candidate items
from data/recommend.json.

Method (documented approximation, not a real score prediction):

* Profile fit: two separate comfort curves — non-rate plays (no DT/NC/HT)
  and rate plays — measured in estimated "modded star" space so they compare
  directly with candidate items (which carry real modded star ratings). When
  the player has fewer than MIN_PLAIN_SAMPLES non-rate Top100 plays (e.g. a
  top player whose Top100 is almost entirely DT), the overall Top100 median
  accuracy and 75th-percentile star are used as the comfort point instead.
* Predicted accuracy: the comfort accuracy minus 2.2% per star above the
  matching comfort point, plus mod penalties that stack (DT/NC 1.2%, HD 0.8%,
  HR 1.5%), clamped to [80%, 99.5%]. When the rate curve is used, the
  candidate is compared against the player's own rate plays, so no extra DT
  penalty is applied.
* Predicted PP: osu!lazer taiko formula (build_dataset.taiko_pp, full combo)
  at the predicted accuracy, using per-item od / totalHits / monoStamina.
* Net gain (`gain`): re-weight the player's top-100 pp list with 0.95**i
  before and after inserting the predicted play; the difference is the gain.
* AlphaOSU-style fields for already-played maps:
  - `currentPP`: best existing score pp for that beatmap (any mod; its mods
    are reported in `currentMods`).
  - `breakProb`: P(predicted pp > currentPP) under a normal approximation with
    std = BREAK_STD_RATIO * ppPred (1.0 for unplayed maps, as in AlphaOSU).
  - `gainBreak`: weighted top-100 change when replacing the old score.
  - `gainExpect`: gainBreak * breakProb * passRate (Pass probability uses the
    community pass rate as an approximation, not a personal pass model).
  - `accurate`: False when the prediction is extrapolated far above the
    player's comfort zone or hits the accuracy floor (warning icon).
* Reach gate: modded star <= comfort star + 1.15 and passRate >= a dynamic
  minimum. The pass-rate floor is 25% for players at or below 5★ comfort and
  relaxes linearly to 5% from 9★ upward (top players can pass low-rate maps).
"""
import math
import statistics

import build_dataset as bd

STAR_STEP_PENALTY = 0.022
DT_PENALTY = 0.012
HD_PENALTY = 0.008
HR_PENALTY = 0.015
MIN_ACC = 0.80
MAX_ACC = 0.995
REACH_STAR_BUFFER = 1.15
REACH_MIN_PASS_RATE = 0.25
MIN_PASS_RATE_FLOOR = 0.05
PASS_RATE_RELAX_START_STAR = 5.0
PASS_RATE_RELAX_STEP = 0.04
DECAY = 0.95
MAX_TOP = 100
RATE_MODS = ("DT", "NC", "HT")
DEFAULT_PLAIN_ACC = 0.97
DEFAULT_PLAIN_STAR = 2.0
# Fewer non-rate Top100 plays than this -> fall back to overall Top100 stats.
MIN_PLAIN_SAMPLES = 5
# Fewer rate plays than this -> do not fit a separate rate curve.
MIN_RATE_SAMPLES = 3
FALLBACK_STAR_PERCENTILE = 75
# Single-play variability assumption used for the break-record probability.
BREAK_STD_RATIO = 0.15
# Beyond comfort point + this many stars a prediction is marked less accurate.
EXTRAPOLATION_STAR = 0.8


def _clamp(value, low, high):
    return max(low, min(high, value))


def mod_acronyms(mods):
    """Normalize osu! API score mods (list of dicts or strings) to acronyms."""
    out = []
    for mod in mods or []:
        if isinstance(mod, dict):
            out.append(str(mod.get("acronym") or ""))
        else:
            out.append(str(mod))
    return [x for x in out if x]


def estimate_modded_star(base_star, mods):
    """Rough modded-star multiplier for a player's public scores.

    osu! API score objects expose only the base beatmap star rating, while
    candidate items carry real modded star ratings. These factors come from
    the median star ratios of the public dataset per mod combination, so a
    player's comfort point can be compared with candidate items directly.
    """
    mods = set(mods or [])
    base = float(base_star or 0.0)
    if any(m in mods for m in ("DT", "NC")):
        factor = 1.47 if "HR" in mods else 1.38
    elif "HT" in mods:
        factor = 0.65
    elif "HR" in mods:
        factor = 1.04
    else:
        factor = 1.0
    return base * factor


def _percentile(values, pct):
    """Linear-interpolated percentile (pct in 0..100) of non-empty values."""
    vals = sorted(float(v) for v in values)
    if not vals:
        return 0.0
    if len(vals) == 1:
        return vals[0]
    pos = (len(vals) - 1) * (float(pct) / 100.0)
    low = int(math.floor(pos))
    high = min(low + 1, len(vals) - 1)
    frac = pos - low
    return vals[low] + (vals[high] - vals[low]) * frac


def dynamic_min_pass_rate(comfort_star):
    """Pass-rate floor for the reach gate, relaxed for high-skill players.

    25% at <= 5★ comfort, linearly down to the 5% floor from 9★ upward.
    """
    if comfort_star is None:
        return REACH_MIN_PASS_RATE
    star = float(comfort_star)
    if star <= PASS_RATE_RELAX_START_STAR:
        return REACH_MIN_PASS_RATE
    relaxed = REACH_MIN_PASS_RATE - PASS_RATE_RELAX_STEP * (star - PASS_RATE_RELAX_START_STAR)
    return round(max(MIN_PASS_RATE_FLOOR, relaxed), 2)


def _predict_accuracy(star_mod, mods, base_acc, base_star, skip_dt_penalty=False):
    penalty = STAR_STEP_PENALTY * max(0.0, float(star_mod) - float(base_star))
    if not skip_dt_penalty and any(m in mods for m in ("DT", "NC")):
        penalty += DT_PENALTY
    if "HD" in mods:
        penalty += HD_PENALTY
    if "HR" in mods:
        penalty += HR_PENALTY
    return round(_clamp(float(base_acc) - penalty, MIN_ACC, MAX_ACC), 4)


def predict_accuracy(star_mod, mods, plain_acc, plain_star):
    """Extrapolate hit accuracy from the player's top-100 comfort point.

    Penalties stack across mods (DT/NC 1.2%, HD 0.8%, HR 1.5%).
    """
    return _predict_accuracy(star_mod, mods, plain_acc, plain_star, skip_dt_penalty=False)


def predict_accuracy_curve(star_mod, mods, base_acc, base_star, skip_dt_penalty=False):
    """Accuracy extrapolation that can skip the DT penalty when the rate
    comfort curve already comes from the player's own DT/NC plays."""
    return _predict_accuracy(star_mod, mods, base_acc, base_star, skip_dt_penalty=skip_dt_penalty)


def weighted_total(pps):
    """0.95**i decayed sum of a pp list (already sorted descending)."""
    return sum(float(p) * (DECAY ** i) for i, p in enumerate(pps))


def net_gain(pps_sorted, pp_new):
    """Gain in the player's weighted top-100 total after inserting pp_new."""
    base = weighted_total(pps_sorted)
    new_list = sorted(list(pps_sorted) + [float(pp_new)], reverse=True)[:MAX_TOP]
    return weighted_total(new_list) - base


def gain_for_break(pps_sorted, pp_new, current_pp):
    """Weighted top-100 gain from beating current_pp (new map -> net_gain)."""
    if current_pp is None:
        return net_gain(pps_sorted, pp_new)
    if pp_new <= current_pp:
        return 0.0
    updated = list(pps_sorted)
    try:
        updated.remove(float(current_pp))
    except ValueError:
        pass
    updated.append(float(pp_new))
    updated.sort(reverse=True)
    return weighted_total(updated[:MAX_TOP]) - weighted_total(pps_sorted)


def break_probability(pp_pred, current_pp):
    """P(predicted play > current_pp); 1.0 for unplayed maps (like AlphaOSU).

    Approximated with a normal distribution centred on pp_pred and standard
    deviation BREAK_STD_RATIO * pp_pred.
    """
    if current_pp is None:
        return 1.0
    sigma = max(1.0, pp_pred * BREAK_STD_RATIO)
    z = (pp_pred - current_pp) / sigma
    return _clamp(0.5 * (1.0 + math.erf(z / math.sqrt(2.0))), 0.0, 1.0)


def build_profile(user, scores):
    """Derive a player profile from public osu! API user + top-100 score data."""
    stats = user.get("statistics") or {}
    rows = []
    for score in scores or []:
        beatmap = score.get("beatmap") or {}
        if score.get("pp") is None:
            continue  # unranked / unranked-ish plays do not count as top plays
        mods = mod_acronyms(score.get("mods"))
        base_star = float(beatmap.get("difficulty_rating") or 0.0)
        rows.append({
            "star": base_star,
            "starEff": estimate_modded_star(base_star, mods),
            "pp": float(score.get("pp") or 0.0),
            "acc": float(score.get("accuracy") or 0.0),
            "mods": mods,
            "rate": any(m in RATE_MODS for m in mods),
        })
    plain = [r for r in rows if not r["rate"]]
    rate_rows = [r for r in rows if r["rate"]]
    if plain:
        plain_acc = statistics.median(r["acc"] for r in plain)
        plain_star = statistics.median(r["starEff"] for r in plain)
    elif rows:
        plain_acc = statistics.median(r["acc"] for r in rows)
        plain_star = statistics.median(r["starEff"] for r in rows)
    else:
        plain_acc, plain_star = DEFAULT_PLAIN_ACC, DEFAULT_PLAIN_STAR
    rate_acc = statistics.median(r["acc"] for r in rate_rows) if rate_rows else None
    rate_star = statistics.median(r["starEff"] for r in rate_rows) if rate_rows else None

    if len(plain) >= MIN_PLAIN_SAMPLES:
        comfort_acc = statistics.median(r["acc"] for r in plain)
        comfort_star = statistics.median(r["starEff"] for r in plain)
        comfort_source = "plain"
    elif rows:
        comfort_acc = statistics.median(r["acc"] for r in rows)
        comfort_star = _percentile([r["starEff"] for r in rows], FALLBACK_STAR_PERCENTILE)
        comfort_source = "top100_fallback"
    else:
        comfort_acc, comfort_star = DEFAULT_PLAIN_ACC, DEFAULT_PLAIN_STAR
        comfort_source = "default"

    pps = sorted((r["pp"] for r in rows), reverse=True)
    return {
        "id": user.get("id"),
        "username": user.get("username"),
        "country": user.get("country_code"),
        "pp": round(float(stats.get("pp") or 0.0), 2),
        "globalRank": stats.get("global_rank"),
        "accuracy": round(float(stats.get("hit_accuracy") or 0.0), 2),
        "playCount": stats.get("play_count"),
        "topCount": len(rows),
        "plainCount": len(plain),
        "rateCount": len(rate_rows),
        "plainAcc": round(plain_acc, 4),
        "plainStar": round(plain_star, 2),
        "rateAcc": round(rate_acc, 4) if rate_acc is not None else None,
        "rateStar": round(rate_star, 2) if rate_star is not None else None,
        "comfortAcc": round(comfort_acc, 4),
        "comfortStar": round(comfort_star, 2),
        "comfortSource": comfort_source,
        "minPassRate": dynamic_min_pass_rate(comfort_star),
        "minStar": round(min(r["star"] for r in rows), 2) if rows else None,
        "maxStar": round(max(r["star"] for r in rows), 2) if rows else None,
        "top1Pp": round(pps[0], 1) if pps else None,
        "bp100Pp": round(pps[-1], 1) if pps else None,
        "baseWeightedPp": round(weighted_total(pps), 1),
        "topPps": pps,
    }


def analyze(user, scores, items, dataset_meta=None):
    """Build personalized recommendations from candidate items.

    Returns {"ok": True, "profile": ..., "recommendations": [...]} or
    {"ok": False, "error": "..."} when the player has no usable scores.
    """
    profile = build_profile(user, scores)
    pps_sorted = profile["topPps"]
    if not pps_sorted:
        return {
            "ok": False,
            "error": "该玩家暂无 osu!taiko 成绩（Top100 为空或没有 PP 成绩），无法拟合个人画像。",
        }
    played_ids = set()
    best_by_bid = {}
    for score in scores or []:
        beatmap = score.get("beatmap") or {}
        if score.get("pp") is None or beatmap.get("id") is None:
            continue
        bid = int(beatmap["id"])
        played_ids.add(bid)
        pp_val = float(score.get("pp"))
        current = best_by_bid.get(bid)
        if current is None or pp_val > current[0]:
            best_by_bid[bid] = (pp_val, mod_acronyms(score.get("mods")))

    base_star = {}
    for item in items:
        if list(item.get("mods") or []) == ["NM"]:
            base_star[item["id"]] = float(item["star"])

    # Refuse to guess PP inputs: an old dataset without od/totalHits would
    # otherwise produce meaningless ~1 PP estimates from totalHits=1.
    missing_inputs = [
        item.get("id") for item in items
        if "od" not in item or not item.get("totalHits")
    ]
    if missing_inputs:
        return {
            "ok": False,
            "error": (
                "数据集 data/recommend.json 缺少 od / totalHits 字段（旧版数据），无法按个人准确率重算 PP。"
                f"涉及 {len(missing_inputs)} 个条目。请先运行 python scripts/build_dataset.py --limit 200 --hard-limit 120 重新生成数据。"
            ),
        }

    star_cap = round(profile["comfortStar"] + REACH_STAR_BUFFER, 2)
    min_pass_rate = profile["minPassRate"]
    use_rate_curve = profile["rateCount"] >= MIN_RATE_SAMPLES and profile["rateAcc"] is not None
    recommendations = []
    for item in items:
        star_mod = float(item["star"])
        mods = list(item.get("mods") or [])
        mods_api = [m for m in mods if m != "NM"]
        is_rate = any(m in RATE_MODS for m in mods_api)
        if is_rate and use_rate_curve:
            # Compare against the player's own rate plays; DT is already part
            # of that curve, so no extra DT penalty is applied.
            acc_pred = predict_accuracy_curve(
                star_mod, mods_api, profile["rateAcc"], profile["rateStar"], skip_dt_penalty=True,
            )
        else:
            acc_pred = predict_accuracy_curve(
                star_mod, mods_api, profile["comfortAcc"], profile["comfortStar"], skip_dt_penalty=False,
            )
        pp_pred = bd.taiko_pp(
            star_mod,
            None,
            float(item.get("od", 5.0)),
            mods_api,
            int(item.get("totalHits", 1)),
            acc_pred,
            float(item.get("monoStamina", 0.0)),
        )
        gain = net_gain(pps_sorted, pp_pred)
        current = best_by_bid.get(item["id"])
        current_pp = current[0] if current else None
        current_mods = current[1] if current else []
        gain_break = gain_for_break(pps_sorted, pp_pred, current_pp)
        break_prob = break_probability(pp_pred, current_pp)
        pass_rate = float(item.get("passRate") or 0.0)
        # AlphaOSU's "PP 提升潜力 = PP 提升 × 破纪录概率 × Pass 概率";
        # pass_prob is approximated by the community pass rate.
        gain_expect = gain_break * break_prob * pass_rate
        length = int(item.get("lengthSec") or 0)
        play_sec = max(60.0, length / (1.5 if "DT" in mods_api else 1.0))
        reachable = star_mod <= star_cap and pass_rate >= min_pass_rate
        extrapolated = acc_pred <= MIN_ACC + 1e-6 or star_mod > profile["comfortStar"] + EXTRAPOLATION_STAR
        recommendations.append({
            "id": item["id"],
            "title": item.get("title", ""),
            "url": item.get("url", ""),
            "star": round(star_mod, 2),
            "baseStar": round(base_star.get(item["id"], star_mod), 2),
            "mods": mods,
            "accPred": acc_pred,
            "ppPred": round(pp_pred, 1),
            "currentPP": round(current_pp, 1) if current_pp is not None else None,
            "currentMods": current_mods,
            "breakProb": round(break_prob, 3),
            "gainBreak": round(gain_break, 1),
            "gainExpect": round(gain_expect, 2),
            "gain": round(gain, 1),
            "ppPerHour": round(pp_pred * 3600.0 / play_sec, 1),
            "passRate": pass_rate,
            "lengthSec": length,
            "reachable": bool(reachable),
            "played": item["id"] in played_ids,
            "accurate": not extrapolated,
        })
    recommendations.sort(key=lambda r: (-r["gainExpect"], -r["gain"]))

    reachable_recs = [r for r in recommendations if r["reachable"]]
    max_gain_expect = max((r["gainExpect"] for r in reachable_recs), default=0.0)
    # When even the best reachable expected gain is negligible (world-top
    # players under 0.95-weighted Top100), sorting by predicted PP is the
    # useful default instead of a column of zeros.
    suggested_sort = "ppPred" if reachable_recs and max_gain_expect < 1.0 else "gainExpect"

    public_profile = {k: v for k, v in profile.items() if k != "topPps"}
    public_profile.update({
        "starCap": star_cap,
        "minPassRate": min_pass_rate,
        "maxGainExpect": round(max_gain_expect, 2),
        "suggestedSort": suggested_sort,
        "candidateCount": len(recommendations),
        "reachableCount": len(reachable_recs),
        "playedCount": len(played_ids),
    })
    return {
        "ok": True,
        "profile": public_profile,
        "recommendations": recommendations,
        "dataset": dataset_meta or {},
    }
