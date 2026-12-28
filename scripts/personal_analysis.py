#!/usr/bin/env python3
"""Personalized PP analysis for local deployment.

Pure functions only (no network, stdlib + build_dataset.taiko_pp). The local
server (serve.py) fetches a player's public taiko profile and top-100 scores
from the osu! API v2 and feeds them here together with the candidate items
from data/recommend.json.

Method (documented approximation, not a real score prediction):

* Profile fit: median accuracy / median star rating of the player's top-100
  plays that do not use a speed-changing mod (DT/NC/HT) -> "comfort point".
* Predicted accuracy: comfort accuracy minus 2.2% per star above the comfort
  point, plus mod penalties that stack (DT/NC 1.2%, HD 0.8%, HR 1.5%), clamped
  to [80%, 99.5%].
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
* Reach gate: modded star <= comfort star + 1.15 and passRate >= 0.25.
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
DECAY = 0.95
MAX_TOP = 100
RATE_MODS = ("DT", "NC", "HT")
DEFAULT_PLAIN_ACC = 0.97
DEFAULT_PLAIN_STAR = 2.0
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


def predict_accuracy(star_mod, mods, plain_acc, plain_star):
    """Extrapolate hit accuracy from the player's top-100 comfort point.

    Penalties stack across mods (DT/NC 1.2%, HD 0.8%, HR 1.5%).
    """
    penalty = STAR_STEP_PENALTY * max(0.0, float(star_mod) - float(plain_star))
    if any(m in mods for m in ("DT", "NC")):
        penalty += DT_PENALTY
    if "HD" in mods:
        penalty += HD_PENALTY
    if "HR" in mods:
        penalty += HR_PENALTY
    return round(_clamp(float(plain_acc) - penalty, MIN_ACC, MAX_ACC), 4)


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
        rows.append({
            "star": float(beatmap.get("difficulty_rating") or 0.0),
            "pp": float(score.get("pp") or 0.0),
            "acc": float(score.get("accuracy") or 0.0),
            "mods": mods,
            "rate": any(m in RATE_MODS for m in mods),
        })
    plain = [r for r in rows if not r["rate"]]
    rate_rows = [r for r in rows if r["rate"]]
    if plain:
        plain_acc = statistics.median(r["acc"] for r in plain)
        plain_star = statistics.median(r["star"] for r in plain)
    elif rows:
        plain_acc = statistics.median(r["acc"] for r in rows)
        plain_star = statistics.median(r["star"] for r in rows)
    else:
        plain_acc, plain_star = DEFAULT_PLAIN_ACC, DEFAULT_PLAIN_STAR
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
                f"涉及 {len(missing_inputs)} 个条目。请先运行 python scripts/build_dataset.py --limit 50 重新生成数据。"
            ),
        }

    star_cap = round(profile["plainStar"] + REACH_STAR_BUFFER, 2)
    recommendations = []
    for item in items:
        star_mod = float(item["star"])
        mods = list(item.get("mods") or [])
        mods_api = [m for m in mods if m != "NM"]
        acc_pred = predict_accuracy(star_mod, mods_api, profile["plainAcc"], profile["plainStar"])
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
        reachable = star_mod <= star_cap and pass_rate >= REACH_MIN_PASS_RATE
        extrapolated = acc_pred <= MIN_ACC + 1e-6 or star_mod > profile["plainStar"] + EXTRAPOLATION_STAR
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

    public_profile = {k: v for k, v in profile.items() if k != "topPps"}
    public_profile.update({
        "starCap": star_cap,
        "minPassRate": REACH_MIN_PASS_RATE,
        "candidateCount": len(recommendations),
        "reachableCount": sum(1 for r in recommendations if r["reachable"]),
        "playedCount": len(played_ids),
    })
    return {
        "ok": True,
        "profile": public_profile,
        "recommendations": recommendations,
        "dataset": dataset_meta or {},
    }
