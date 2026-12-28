#!/usr/bin/env python3
"""Generate public data/recommend.json from osu! API v2.

Usage:
    python scripts/build_dataset.py --client-id ID --client-secret SECRET

Only uses client-credentials (public) endpoints. Never commit credentials.
The script fetches ranked taiko beatmaps and computes a simple public
difficulty-efficiency estimate; replace estimate() with your own model later.
"""

import argparse
import datetime
import json
import os
import urllib.parse
import urllib.request

API = "https://osu.ppy.sh/api/v2"
OUT = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "data", "recommend.json")


def token(client_id: str, client_secret: str) -> str:
    data = urllib.parse.urlencode({
        "client_id": client_id,
        "client_secret": client_secret,
        "grant_type": "client_credentials",
        "scope": "public",
    }).encode()
    req = urllib.request.Request(
        "https://osu.ppy.sh/oauth/token", data=data, method="POST"
    )
    with urllib.request.urlopen(req, timeout=30) as res:
        return json.load(res)["access_token"]


def get(path: str, access_token: str, params=None):
    url = API + path
    if params:
        url += "?" + urllib.parse.urlencode(params)
    req = urllib.request.Request(url, headers={"Authorization": f"Bearer {access_token}"})
    with urllib.request.urlopen(req, timeout=30) as res:
        return json.load(res)


def estimate(beatmap: dict, mods: list) -> dict:
    """Placeholder public estimate.

    In a public site without personal scores, passRate / netPP must come from
    aggregate public statistics (for example community score distributions),
    not from any single player's data. Replace this function before publishing
    real numbers.
    """
    star = float(beatmap.get("difficulty_rating", 0))
    length = int(beatmap.get("total_length", 0))
    mod_factor = 1.0 + 0.08 * len(mods)
    eff_star = star * mod_factor
    pass_rate = max(0.3, min(0.98, 1.05 - 0.09 * eff_star))
    net_pp = max(0.0, round((eff_star - 2.0) * 4.2, 1))
    pp_per_hour = round(net_pp * 3600 / max(60, length), 1)
    return {
        "id": beatmap["id"],
        "title": beatmap.get("title", ""),
        "star": round(star, 2),
        "mods": mods,
        "lengthSec": length,
        "gameMode": beatmap.get("mode_int", 1),
        "passRate": round(pass_rate, 2),
        "netPP": net_pp,
        "ppPerHour": pp_per_hour,
        "note": "公开估算，非个性化预测",
        "url": f"https://osu.ppy.sh/beatmaps/{beatmap['id']}",
    }


def main():
    p = argparse.ArgumentParser()
    p.add_argument("--client-id", default=os.environ.get("OSU_CLIENT_ID"))
    p.add_argument("--client-secret", default=os.environ.get("OSU_CLIENT_SECRET"))
    p.add_argument("--limit", type=int, default=200)
    args = p.parse_args()
    if not args.client_id or not args.client_secret:
        p.error("provide --client-id / --client-secret or OSU_CLIENT_ID / OSU_CLIENT_SECRET env vars")

    access = token(args.client_id, args.client_secret)
    beatmaps = get("/beatmaps", access, {"mode": "taiko", "status": "ranked", "limit": args.limit})
    items = []
    for bm in beatmaps:
        for mods in ([], ["HD"], ["HR"], ["DT"]):
            items.append(estimate(bm, mods))

    payload = {
        "generatedAt": datetime.date.today().isoformat(),
        "notice": "公开数据估算，非个性化预测；由 scripts/build_dataset.py 自动生成。",
        "items": items,
    }
    os.makedirs(os.path.dirname(OUT), exist_ok=True)
    with open(OUT, "w", encoding="utf-8") as fd:
        json.dump(payload, fd, ensure_ascii=False, indent=2)
    print(f"Wrote {len(items)} items to {OUT}")


if __name__ == "__main__":
    main()
