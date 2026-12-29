#!/usr/bin/env python3
"""Dependency-free tests for scripts/build_dataset.py and the public dataset.

Run from the repository root:
    python -m unittest discover -s tests -v
"""
import copy
import json
import re
import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
SCRIPTS = ROOT / "scripts"
if str(SCRIPTS) not in sys.path:
    sys.path.insert(0, str(SCRIPTS))

import build_dataset as bd  # noqa: E402
import validate_dataset as vd  # noqa: E402


class TaikoPPTest(unittest.TestCase):
    def test_invalid_inputs_return_zero(self):
        self.assertEqual(bd.taiko_pp(0, None, 5.0, [], 500, 0.97), 0.0)
        self.assertEqual(bd.taiko_pp(5.0, None, 5.0, [], 0, 0.97), 0.0)
        self.assertEqual(bd.taiko_pp(5.0, None, 5.0, [], 500, 1.5), 0.0)
        self.assertEqual(bd.taiko_pp(5.0, None, 5.0, [], 500, 0.2), 0.0)

    def test_pp_increases_with_star_and_accuracy(self):
        low = bd.taiko_pp(4.0, 0.6, 5.0, [], 600, 0.97, 0.1)
        mid = bd.taiko_pp(5.0, 0.6, 5.0, [], 600, 0.97, 0.1)
        high = bd.taiko_pp(6.5, 0.6, 5.0, [], 600, 0.97, 0.1)
        self.assertGreater(low, 0)
        self.assertGreater(mid, low)
        self.assertGreater(high, mid)
        self.assertGreater(
            bd.taiko_pp(5.0, 0.6, 5.0, [], 600, 1.0, 0.1),
            bd.taiko_pp(5.0, 0.6, 5.0, [], 600, 0.97, 0.1),
        )

    def test_hidden_bonus(self):
        nm = bd.taiko_pp(5.0, 0.6, 5.0, [], 600, 0.97, 0.1)
        hd = bd.taiko_pp(5.0, 0.6, 5.0, ["HD"], 600, 0.97, 0.1)
        self.assertGreater(hd, nm)

    def test_deviation_upper_bound_decreases_with_great_fraction(self):
        wide = bd.deviation_upper_bound(0.8, 500, 80.0)
        narrow = bd.deviation_upper_bound(0.95, 500, 80.0)
        self.assertGreater(narrow, 0)
        self.assertGreater(wide, narrow)


class PassRateTest(unittest.TestCase):
    def test_smoothing_towards_pool_prior(self):
        # (0 + 50*0.8) / (10 + 50) = 0.667
        self.assertEqual(bd.smoothed_pass_rate(0, 10, 0.8, 50), 0.67)
        # (50 + 50*0.8) / (100 + 50) = 0.6
        self.assertEqual(bd.smoothed_pass_rate(50, 100, 0.8, 50), 0.6)
        # large sample approaches the raw ratio: (950 + 50*0.2) / 1050 = 0.914
        self.assertEqual(bd.smoothed_pass_rate(950, 1000, 0.2, 50), 0.91)

    def test_bounds(self):
        self.assertEqual(bd.smoothed_pass_rate(0, 0, 1.5, 50), 0.99)
        self.assertEqual(bd.smoothed_pass_rate(0, 0, -1.0, 50), 0.01)
        # shrinkage towards the pool prior keeps an all-pass map below 1.0: (1000 + 10) / 1050
        self.assertEqual(bd.smoothed_pass_rate(1000, 1000, 0.2, 50), 0.96)
        self.assertEqual(bd.smoothed_pass_rate(0, 1000, 0.2, 50), 0.01)
        self.assertEqual(bd.smoothed_pass_rate(0, 200, 0.2, 50), 0.04)


class TitleAndEstimateTest(unittest.TestCase):
    BEATMAP = {
        "id": 123,
        "hit_length": 120,
        "total_length": 130,
        "accuracy": 5.0,
        "count_circles": 400,
        "mode_int": 1,
        "playcount": 1000,
        "version": "Inner Oni",
        "beatmapset": {"artist": "Artist", "title": "Song"},
    }
    ATTRIBUTES = {"star_rating": 5.2, "max_combo": 500, "mono_stamina_factor": 0.1}

    def test_beatmap_title(self):
        self.assertEqual(bd.beatmap_title(self.BEATMAP), "Artist - Song [Inner Oni]")
        self.assertEqual(bd.beatmap_title({"id": 7, "title": "raw"}), "raw")
        self.assertEqual(
            bd.beatmap_title({"id": 7, "beatmapset": {"title": "T"}, "version": "Oni"}), "T [Oni]")

    def test_estimate_fields_and_derived_values(self):
        item = bd.estimate(self.BEATMAP, ["DT"], ["DT"], self.ATTRIBUTES, 0.42, 0.97)
        expected_pp = bd.taiko_pp(5.2, None, 5.0, ["DT"], 400, 0.97, 0.1)
        self.assertEqual(item["id"], 123)
        self.assertEqual(item["title"], "Artist - Song [Inner Oni]")
        self.assertEqual(item["mods"], ["DT"])
        self.assertEqual(item["lengthSec"], 120)
        self.assertEqual(item["gameMode"], 1)
        self.assertEqual(item["passRate"], 0.42)
        self.assertEqual(item["netPP"], round(expected_pp, 1))
        self.assertEqual(item["ppPerHour"], round(expected_pp * 3600.0 / max(60.0, 120 / 1.5), 1))
        self.assertEqual(item["url"], "https://osu.ppy.sh/beatmaps/123")
        self.assertIn("1000", item["note"])
        self.assertEqual(item["od"], 5.0)
        self.assertEqual(item["totalHits"], 400)
        self.assertEqual(item["monoStamina"], 0.1)
        self.assertEqual(set(item.keys()), set(vd.REQUIRED_ITEM_FIELDS))


class MockApiTest(unittest.TestCase):
    def _patch(self, fake):
        original = bd._request_json
        bd._request_json = fake
        self.addCleanup(setattr, bd, "_request_json", original)

    def test_search_ranked_taiko_filters_and_paginates(self):
        pages = [
            {"beatmapsets": [{"beatmaps": [
                {"id": 1, "mode": "taiko", "mode_int": 1, "status": "ranked"},
                {"id": 2, "mode": "osu", "mode_int": 0, "status": "ranked"},
                {"id": 3, "mode": "taiko", "mode_int": 1, "status": "pending"},
                {"id": 4, "mode": "taiko", "mode_int": 1, "status": "ranked"},
                {"id": 1, "mode": "taiko", "mode_int": 1, "status": "ranked"},
            ]}], "cursor_string": "next-cursor"},
            {"beatmapsets": [{"beatmaps": [
                {"id": 5, "mode": "taiko", "mode_int": 1, "status": "ranked"},
            ]}]},
        ]
        calls = []

        def fake(method, url, token=None, payload=None, form=None, retries=4):
            calls.append(url)
            return pages[len(calls) - 1]

        self._patch(fake)
        ids = bd.search_ranked_taiko("token", limit=10)
        self.assertEqual(ids, [1, 4, 5])
        self.assertEqual(len(calls), 2)
        self.assertIn("m=1", calls[0])
        self.assertIn("s=ranked", calls[0])
        self.assertIn("sort=plays_desc", calls[0])
        self.assertIn("cursor_string=next-cursor", calls[1])

    def test_fetch_beatmaps_batches_and_fetch_attributes_unwraps(self):
        calls = []

        def fake(method, url, token=None, payload=None, form=None, retries=4):
            calls.append((method, url, payload))
            if "/attributes" in url:
                return {"attributes": {"star_rating": 5.5, "max_combo": 300}}
            if "ids%5B%5D=" in url or "ids[]=" in url:
                ids = [int(x) for x in re.findall(r"ids(?:%5B%5D|\[\])=(\d+)", url)]
                return {"beatmaps": [{"id": i} for i in ids]}
            return {"beatmaps": []}

        self._patch(fake)
        out = bd.fetch_beatmaps("token", list(range(1, 101)))
        self.assertEqual(len(out), 100)
        self.assertEqual(len(calls), 2)  # 100 ids -> two batches of 50
        self.assertNotIn("ids=50", calls[0][1])

        attrs = bd.fetch_attributes("token", 123, ["HD"])
        self.assertEqual(attrs, {"star_rating": 5.5, "max_combo": 300})
        self.assertEqual(calls[-1][0], "POST")
        self.assertTrue(calls[-1][1].endswith("/beatmaps/123/attributes"))
        self.assertEqual(calls[-1][2], {"mods": ["HD"], "ruleset": "taiko"})


class DatasetTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.payload = json.loads((ROOT / "data" / "recommend.json").read_text(encoding="utf-8"))

    def test_recommend_json_passes_validation(self):
        self.assertEqual(vd.validate_dataset(self.payload), [])

    def test_dataset_shape(self):
        items = self.payload["items"]
        per_map = {}
        for item in items:
            per_map.setdefault(item["id"], set()).add(tuple(sorted(item["mods"])))
        expected = {tuple(sorted(m)) for m in [
            ["NM"], ["HD"], ["HR"], ["DT"],
            ["HD", "HR"], ["HD", "DT"], ["HR", "DT"], ["HD", "HR", "DT"],
        ]}
        for bid, mods in per_map.items():
            self.assertEqual(mods, expected, f"beatmap {bid} variants incomplete: {mods}")
        self.assertEqual(len(items), len(per_map) * 8)
        self.assertGreaterEqual(len(per_map), 50)
        self.assertFalse(any(item["title"].startswith("Example") for item in items),
                         "sample placeholder entries must not be in the public dataset")

    def test_validator_rejects_invalid_mod_combos(self):
        nm_combo = copy.deepcopy(self.payload)
        nm_combo["items"][0]["mods"] = ["NM", "HD"]
        self.assertTrue(vd.validate_dataset(nm_combo))
        dup_combo = copy.deepcopy(self.payload)
        dup_combo["items"][0]["mods"] = ["HD", "HD"]
        self.assertTrue(vd.validate_dataset(dup_combo))
        valid_combo = copy.deepcopy(self.payload)
        # remove the original HD+HR variant (index 4) so there is no duplicate pair
        del valid_combo["items"][4]
        valid_combo["items"][0]["mods"] = ["HD", "HR"]
        problems = vd.validate_dataset(valid_combo)
        self.assertFalse([p for p in problems if "mods" in p])

    def test_validator_detects_broken_items(self):
        broken = copy.deepcopy(self.payload)
        broken["items"][0]["ppPerHour"] += 500
        broken["items"][1]["mods"] = ["XX"]
        broken["items"][2]["url"] = "https://example.com/"
        broken["items"][3]["totalHits"] = 0
        broken["items"][4]["od"] = 42
        broken["items"].append(dict(broken["items"][0]))
        problems = vd.validate_dataset(broken)
        text = "\n".join(problems)
        self.assertIn("ppPerHour", text)
        self.assertIn("unsupported values", text)
        self.assertIn(".url", text)
        self.assertIn(".totalHits", text)
        self.assertIn(".od", text)
        self.assertIn("duplicate", text)

    def test_validator_rejects_wrong_top_level_shape(self):
        self.assertTrue(vd.validate_dataset([]))
        self.assertTrue(vd.validate_dataset({"generatedAt": "bad", "notice": "", "items": []}))


class SiteAssetsTest(unittest.TestCase):
    def test_html_references_local_assets_only(self):
        html = (ROOT / "index.html").read_text(encoding="utf-8")
        for asset in ("styles.css", "app.js", "data/recommend.json"):
            self.assertIn(asset, html.replace("data/recommend.json", "data/recommend.json"))
            self.assertTrue((ROOT / asset).exists(), asset)
        self.assertRegex(html, r'href="styles\.css(?:\?v=[^"]*)?"')
        self.assertIn("app.js", html)
        self.assertNotIn("cdn.", html.lower())
        # only local assets: no remote <script src>/<link href> (the inline SVG
        # favicon uses the XML namespace string http://www.w3.org/2000/svg)
        self.assertIsNone(re.search(r'<(?:script|link)[^>]+(?:src|href)="https?://', html, re.I))
        self.assertRegex(html, r'<script src="app\.js(?:\?v=[^"]*)?"></script>')

    def test_frontend_keeps_expected_hooks(self):
        js = (ROOT / "app.js").read_text(encoding="utf-8")
        self.assertIn("applyStarBounds", js)
        self.assertIn("threshold: 0,", js)
        self.assertIn("data/recommend.json", js)

    def test_index_page_is_bilingual(self):
        html = (ROOT / "index.html").read_text(encoding="utf-8")
        js = (ROOT / "app.js").read_text(encoding="utf-8")
        self.assertIn('data-lang-btn="en"', html)
        self.assertIn('data-i18n-html="heroLede"', html)
        self.assertIn("const I18N = {", js)
        self.assertEqual(js.count("metaTitle:"), 2)
        self.assertIn("function setLang(", js)
        self.assertIn("taikopicks-lang", js)


if __name__ == "__main__":
    unittest.main(verbosity=2)
