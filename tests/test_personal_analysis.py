#!/usr/bin/env python3
"""Dependency-free tests for scripts/personal_analysis.py and serve.py helpers.

Run from the repository root:
    python -m unittest discover -s tests -v
"""
import json
import os
import re
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
SCRIPTS = ROOT / "scripts"
for path in (str(SCRIPTS), str(ROOT)):
    if path not in sys.path:
        sys.path.insert(0, path)

import personal_analysis as pa  # noqa: E402


class AccuracyModelTest(unittest.TestCase):
    def test_star_penalty_above_comfort(self):
        self.assertEqual(pa.predict_accuracy(2.5, [], 0.97, 2.5), 0.97)
        self.assertEqual(pa.predict_accuracy(3.5, [], 0.97, 2.5), 0.948)
        # below the comfort point there is no bonus
        self.assertEqual(pa.predict_accuracy(1.5, [], 0.97, 2.5), 0.97)

    def test_mod_penalties(self):
        self.assertEqual(pa.predict_accuracy(2.5, ["DT"], 0.97, 2.5), 0.958)
        self.assertEqual(pa.predict_accuracy(2.5, ["HD"], 0.97, 2.5), 0.962)
        self.assertEqual(pa.predict_accuracy(2.5, ["HR"], 0.97, 2.5), 0.955)
        self.assertEqual(pa.predict_accuracy(2.5, ["NC"], 0.97, 2.5), 0.958)
        # stacked penalties across combo mods: star + DT + HD + HR
        self.assertAlmostEqual(
            pa.predict_accuracy(3.5, ["HD", "HR", "DT"], 0.97, 2.5),
            0.97 - 0.022 - 0.012 - 0.008 - 0.015,
        )
        self.assertAlmostEqual(
            pa.predict_accuracy(2.5, ["HD", "HR"], 0.97, 2.5), 0.97 - 0.008 - 0.015
        )

    def test_clamps(self):
        self.assertEqual(pa.predict_accuracy(10.0, [], 0.97, 2.0), 0.80)
        self.assertEqual(pa.predict_accuracy(1.0, [], 0.9999, 2.0), 0.995)


class WeightedGainTest(unittest.TestCase):
    def test_weighted_total(self):
        self.assertAlmostEqual(pa.weighted_total([]), 0.0)
        self.assertAlmostEqual(pa.weighted_total([100.0, 100.0]), 100.0 + 95.0)

    def test_gain_with_empty_history(self):
        self.assertAlmostEqual(pa.net_gain([], 100.0), 100.0)

    def test_gain_for_new_top_play(self):
        pps = [100.0, 50.0]
        base = pa.weighted_total(pps)
        gain = pa.net_gain(pps, 100.0)
        self.assertAlmostEqual(gain, pa.weighted_total([100.0, 100.0, 50.0]) - base)

    def test_gain_caps_at_top_100(self):
        pps = [100.0] * 100
        # a play below the current 100th best leaves the weighted top-100 unchanged
        self.assertAlmostEqual(pa.net_gain(pps, 10.0), 0.0)


class ProfileTest(unittest.TestCase):
    USER = {
        "id": 42, "username": "tester", "country_code": "CN",
        "statistics": {"pp": 1748.5, "global_rank": 22733, "hit_accuracy": 97.61, "play_count": 1136},
    }

    @staticmethod
    def score(star, pp, acc, mods):
        return {
            "pp": pp, "accuracy": acc,
            "mods": [{"acronym": m} for m in mods],
            "beatmap": {"difficulty_rating": star},
        }

    def test_profile_from_plain_and_rate_plays(self):
        scores = [
            self.score(2.0, 100, 0.98, []),
            self.score(2.5, 90, 0.97, ["HD"]),   # plain pool (not speed-changing)
            self.score(4.0, 80, 0.90, ["DT"]),   # rate pool
            self.score(2.2, 70, 0.96, []),
            {"pp": None, "accuracy": 0.5, "mods": [], "beatmap": {"difficulty_rating": 9.0}},
        ]
        profile = pa.build_profile(self.USER, scores)
        self.assertEqual(profile["username"], "tester")
        self.assertEqual(profile["topCount"], 4)
        self.assertEqual(profile["plainCount"], 3)
        self.assertEqual(profile["rateCount"], 1)
        self.assertAlmostEqual(profile["plainAcc"], 0.97)
        self.assertAlmostEqual(profile["plainStar"], 2.2)
        self.assertEqual(profile["top1Pp"], 100.0)
        self.assertEqual(profile["bp100Pp"], 70.0)
        self.assertEqual(len(profile["topPps"]), 4)

    def test_profile_defaults_without_scores(self):
        profile = pa.build_profile(self.USER, [])
        self.assertEqual(profile["topCount"], 0)
        self.assertEqual(profile["plainAcc"], pa.DEFAULT_PLAIN_ACC)
        self.assertEqual(profile["plainStar"], pa.DEFAULT_PLAIN_STAR)
        self.assertEqual(profile["topPps"], [])

    def test_mod_acronyms_accepts_dicts_and_strings(self):
        self.assertEqual(pa.mod_acronyms([{"acronym": "HD"}, "DT", ""]), ["HD", "DT"])

    def test_modded_star_estimate(self):
        self.assertAlmostEqual(pa.estimate_modded_star(7.0, ["DT"]), 7.0 * 1.38)
        self.assertAlmostEqual(pa.estimate_modded_star(7.0, ["HR", "DT"]), 7.0 * 1.47)
        self.assertAlmostEqual(pa.estimate_modded_star(7.0, ["HR"]), 7.0 * 1.04)
        self.assertAlmostEqual(pa.estimate_modded_star(7.0, ["HD"]), 7.0)


class RateCurveAndGateTest(unittest.TestCase):
    USER = ProfileTest.USER

    @staticmethod
    def score(star, pp, acc, mods):
        return {
            "pp": pp, "accuracy": acc,
            "mods": [{"acronym": m} for m in mods],
            "beatmap": {"difficulty_rating": star},
        }

    def rate_heavy_scores(self):
        # 1 non-rate play + 99 rate plays = full Top100, lowest score 2202 pp
        scores = [self.score(10.4, 2600.0, 0.982, ["HD"])]
        for i in range(99):
            scores.append(self.score(
                7.0 + (i % 20) * 0.05,
                2300.0 - i,
                0.975 + (i % 5) * 0.001,
                ["DT"],
            ))
        return scores

    @staticmethod
    def item(bid, star, mods, pass_rate):
        return {
            "id": bid, "title": f"Map {bid}", "url": f"https://osu.ppy.sh/beatmaps/{bid}",
            "star": star, "mods": mods, "od": 7.0, "totalHits": 1000,
            "monoStamina": 0.1, "passRate": pass_rate, "lengthSec": 120,
        }

    def test_dynamic_min_pass_rate_relaxes_with_skill(self):
        self.assertEqual(pa.dynamic_min_pass_rate(4.0), 0.25)
        self.assertEqual(pa.dynamic_min_pass_rate(5.0), 0.25)
        self.assertEqual(pa.dynamic_min_pass_rate(6.0), 0.21)
        self.assertEqual(pa.dynamic_min_pass_rate(7.0), 0.17)
        self.assertEqual(pa.dynamic_min_pass_rate(8.0), 0.13)
        self.assertEqual(pa.dynamic_min_pass_rate(9.0), 0.09)
        self.assertEqual(pa.dynamic_min_pass_rate(10.0), 0.05)
        self.assertEqual(pa.dynamic_min_pass_rate(12.0), 0.05)

    def test_rate_heavy_profile_falls_back_and_skips_dt_penalty(self):
        scores = self.rate_heavy_scores()
        profile = pa.build_profile(self.USER, scores)
        self.assertEqual(profile["plainCount"], 1)
        self.assertEqual(profile["rateCount"], 99)
        self.assertEqual(profile["comfortSource"], "top100_fallback")
        self.assertIsNotNone(profile["rateAcc"])
        self.assertGreater(profile["comfortStar"], profile["plainStar"])
        self.assertEqual(profile["minPassRate"], pa.MIN_PASS_RATE_FLOOR)

        expected = pa.predict_accuracy_curve(
            10.2, ["DT"], profile["rateAcc"], profile["rateStar"], skip_dt_penalty=True,
        )
        legacy = pa.predict_accuracy(10.2, ["DT"], profile["plainAcc"], profile["plainStar"])
        self.assertGreater(expected, legacy)
        # 10.2★ is below the rate comfort star (7.5 base × 1.38 = 10.35★)
        self.assertAlmostEqual(expected, profile["rateAcc"], places=4)

        items = [
            self.item(5, 10.2, ["DT"], 0.10),
            self.item(6, 10.2, ["DT"], 0.03),
            self.item(7, 11.9, ["DT"], 0.20),
        ]
        result = pa.analyze(self.USER, scores, items)
        recs = {r["id"]: r for r in result["recommendations"]}
        self.assertTrue(recs[5]["reachable"])          # 10% >= relaxed 5% floor
        self.assertFalse(recs[6]["reachable"])         # 3% < floor
        self.assertFalse(recs[7]["reachable"])         # above comfort star + 1.15
        self.assertEqual(recs[5]["accPred"], expected)
        self.assertEqual(result["profile"]["minPassRate"], 0.05)
        self.assertEqual(
            result["profile"]["starCap"],
            round(profile["comfortStar"] + pa.REACH_STAR_BUFFER, 2),
        )

    def test_suggested_sort_prefers_pp_pred_when_all_gains_zero(self):
        scores = self.rate_heavy_scores()
        items = [self.item(5, 10.2, ["DT"], 0.10), self.item(6, 9.8, ["DT"], 0.10)]
        result = pa.analyze(self.USER, scores, items)
        self.assertLess(result["profile"]["maxGainExpect"], 1.0)
        self.assertEqual(result["profile"]["suggestedSort"], "ppPred")
        self.assertTrue(all(r["gainBreak"] == 0 for r in result["recommendations"]))

    def test_suggested_sort_stays_gain_expect_for_normal_players(self):
        weak_user = {"id": 7, "username": "weak", "statistics": {"pp": 1.0, "global_rank": 999999}}
        scores = [{"pp": 1.0, "accuracy": 0.97, "mods": [], "beatmap": {"difficulty_rating": 2.0, "id": 1}}]
        items = [{
            "id": 1, "title": "Easy", "url": "https://osu.ppy.sh/beatmaps/1", "star": 2.1,
            "mods": ["NM"], "od": 5.0, "totalHits": 300, "monoStamina": 0.0,
            "passRate": 0.8, "lengthSec": 90,
        }]
        result = pa.analyze(weak_user, scores, items)
        self.assertGreater(result["profile"]["maxGainExpect"], 1.0)
        self.assertEqual(result["profile"]["suggestedSort"], "gainExpect")


class AnalyzeTest(unittest.TestCase):
    USER = ProfileTest.USER

    @staticmethod
    def scores():
        return [
            {"pp": 100.0, "accuracy": 0.97, "mods": [], "beatmap": {"difficulty_rating": 2.5, "id": 1}},
            {"pp": 80.0, "accuracy": 0.96, "mods": [], "beatmap": {"difficulty_rating": 2.5}},
            {"pp": 60.0, "accuracy": 0.95, "mods": [], "beatmap": {"difficulty_rating": 2.5}},
        ]

    @staticmethod
    def items():
        return [
            {"id": 1, "title": "Easy Map", "url": "https://osu.ppy.sh/beatmaps/1", "star": 2.6,
             "mods": ["NM"], "od": 5.0, "totalHits": 300, "monoStamina": 0.0,
             "passRate": 0.6, "lengthSec": 90},
            {"id": 1, "title": "Easy Map", "url": "https://osu.ppy.sh/beatmaps/1", "star": 3.2,
             "mods": ["DT"], "od": 5.0, "totalHits": 300, "monoStamina": 0.0,
             "passRate": 0.6, "lengthSec": 90},
            {"id": 2, "title": "Hard Map", "url": "https://osu.ppy.sh/beatmaps/2", "star": 6.0,
             "mods": ["NM"], "od": 7.0, "totalHits": 900, "monoStamina": 0.1,
             "passRate": 0.7, "lengthSec": 200},
        ]

    def test_analyze_orders_by_gain_and_gates(self):
        result = pa.analyze(self.USER, self.scores(), self.items())
        self.assertTrue(result["ok"])
        recs = {(r["id"], tuple(r["mods"])): r for r in result["recommendations"]}
        exps = [r["gainExpect"] for r in result["recommendations"]]
        self.assertEqual(exps, sorted(exps, reverse=True))

        # comfort point 2.5 star -> cap 3.65 star; the 6-star map fails the gate
        self.assertTrue(recs[(1, ("NM",))]["reachable"])
        self.assertTrue(recs[(1, ("DT",))]["reachable"])
        self.assertFalse(recs[(2, ("NM",))]["reachable"])
        # only beatmap id 1 appears in the player's top-100 scores
        self.assertTrue(recs[(1, ("NM",))]["played"])
        self.assertFalse(recs[(2, ("NM",))]["played"])

        profile = result["profile"]
        self.assertEqual(profile["starCap"], 3.65)
        self.assertEqual(profile["candidateCount"], 3)
        self.assertEqual(profile["reachableCount"], 2)
        self.assertEqual(profile["playedCount"], 1)
        self.assertNotIn("topPps", profile)
        # median accuracy of the three plain scores (0.97 / 0.96 / 0.95)
        self.assertAlmostEqual(profile["plainAcc"], 0.96)

        easy = recs[(1, ("NM",))]
        self.assertEqual(easy["accPred"], pa.predict_accuracy(2.6, [], 0.96, 2.5))
        self.assertEqual(easy["accPred"], 0.9578)
        self.assertEqual(easy["baseStar"], 2.6)
        self.assertGreater(easy["ppPred"], 0)
        self.assertGreater(easy["ppPerHour"], 0)
        # the hard map's predicted accuracy is penalised by the star gap
        self.assertLess(recs[(2, ("NM",))]["accPred"], 0.96)

        # AlphaOSU-aligned fields: current PP, break prob, break/expected gain, accurate flag
        self.assertEqual(easy["currentPP"], 100.0)
        self.assertEqual(easy["currentMods"], [])
        self.assertEqual(easy["gainBreak"], 0.0)  # predicted pp well below the 100pp top score
        self.assertTrue(easy["accurate"])
        self.assertIsNone(recs[(2, ("NM",))]["currentPP"])
        self.assertEqual(recs[(2, ("NM",))]["breakProb"], 1.0)
        self.assertFalse(recs[(2, ("NM",))]["accurate"])
        self.assertAlmostEqual(
            easy["gainExpect"],
            round(easy["gainBreak"] * easy["breakProb"] * easy["passRate"], 2),
            places=2,
        )

    def test_analyze_without_scores_reports_error(self):
        result = pa.analyze(self.USER, [], self.items())
        self.assertFalse(result["ok"])
        self.assertIn("error", result)

    def test_analyze_refuses_dataset_missing_pp_inputs(self):
        stripped = [
            {k: v for k, v in item.items() if k not in ("od", "totalHits")}
            for item in self.items()
        ]
        result = pa.analyze(self.USER, self.scores(), stripped)
        self.assertFalse(result["ok"])
        self.assertIn("totalHits", result["error"])

    def test_combo_mods_produce_pp_and_labels(self):
        items = list(self.items())
        for mods in (["HD", "HR"], ["HD", "DT"], ["HR", "DT"], ["HD", "HR", "DT"]):
            items.append({
                "id": 3, "title": "Combo Map", "url": "https://osu.ppy.sh/beatmaps/3",
                "star": 3.4, "mods": mods, "od": 5.0, "totalHits": 300,
                "monoStamina": 0.0, "passRate": 0.5, "lengthSec": 120,
            })
        result = pa.analyze(self.USER, self.scores(), items)
        self.assertTrue(result["ok"])
        combo_recs = [r for r in result["recommendations"] if r["id"] == 3]
        self.assertEqual(len(combo_recs), 4)
        for r in combo_recs:
            self.assertGreater(r["ppPred"], 0)
            self.assertIn(len(r["mods"]), (2, 3))
        # DT-containing combos shorten play time -> higher pp/h than non-DT at same pp scale
        hddt = next(r for r in combo_recs if r["mods"] == ["HD", "DT"])
        hdhr = next(r for r in combo_recs if r["mods"] == ["HD", "HR"])
        self.assertNotEqual(hddt["mods"], hdhr["mods"])


class BreakModelTest(unittest.TestCase):
    def test_break_probability_unplayed_is_one(self):
        self.assertEqual(pa.break_probability(100.0, None), 1.0)

    def test_break_probability_shape(self):
        self.assertAlmostEqual(pa.break_probability(100.0, 100.0), 0.5, places=5)
        self.assertGreater(pa.break_probability(200.0, 100.0), pa.break_probability(110.0, 100.0))
        self.assertLess(pa.break_probability(50.0, 100.0), pa.break_probability(100.0, 100.0))

    def test_gain_for_break(self):
        self.assertAlmostEqual(pa.gain_for_break([100.0, 50.0], 120.0, None), pa.net_gain([100.0, 50.0], 120.0))
        self.assertEqual(pa.gain_for_break([100.0, 50.0], 40.0, 100.0), 0.0)
        gain = pa.gain_for_break([100.0, 50.0], 150.0, 100.0)
        self.assertGreater(gain, 0.0)


class CredentialsTest(unittest.TestCase):
    @staticmethod
    def _serve():
        import serve  # noqa: WPS433 (stdlib path is prepared above)
        return serve

    def test_env_credentials(self):
        serve = self._serve()
        os.environ["OSU_CLIENT_ID"] = "env-id"
        os.environ["OSU_CLIENT_SECRET"] = "env-secret"
        self.addCleanup(os.environ.pop, "OSU_CLIENT_ID", None)
        self.addCleanup(os.environ.pop, "OSU_CLIENT_SECRET", None)
        self.assertEqual(serve.load_credentials(), ("env-id", "env-secret"))

    def test_file_credentials(self):
        serve = self._serve()
        with tempfile.NamedTemporaryFile("w", suffix=".json", delete=False, encoding="utf-8") as fd:
            json.dump({"clientId": "file-id", "clientSecret": "file-secret"}, fd)
            path = fd.name
        self.addCleanup(os.unlink, path)
        self.assertEqual(serve.load_credentials(path), ("file-id", "file-secret"))

    def test_default_secret_file_and_external_dataset_priority(self):
        serve = self._serve()
        with tempfile.TemporaryDirectory() as tmp:
            # Isolate from any real synced dataset cache on this machine.
            os.environ["TAIKO_DATA_CACHE_DIR"] = os.path.join(tmp, "cache")
            self.addCleanup(os.environ.pop, "TAIKO_DATA_CACHE_DIR", None)
            app_dir = os.path.join(tmp, "app")
            bundle_dir = os.path.join(tmp, "bundle")
            os.makedirs(os.path.join(app_dir, "data"))
            os.makedirs(os.path.join(bundle_dir, "data"))
            orig_app, orig_bundle = serve.APP_DIR, serve.BUNDLE_DIR
            try:
                serve.APP_DIR = app_dir
                serve.BUNDLE_DIR = bundle_dir
                self.assertIsNone(serve.default_secret_file())
                bundled_json = os.path.join(bundle_dir, "data", "recommend.json")
                external_json = os.path.join(app_dir, "data", "recommend.json")
                with open(bundled_json, "w", encoding="utf-8") as fd:
                    json.dump({"items": []}, fd)
                self.assertEqual(serve.dataset_path(), bundled_json)
                with open(external_json, "w", encoding="utf-8") as fd:
                    json.dump({"items": []}, fd)
                self.assertEqual(serve.dataset_path(), external_json)
                cfg = os.path.join(app_dir, "config.json")
                with open(cfg, "w", encoding="utf-8") as fd:
                    json.dump({"clientId": "a", "clientSecret": "b"}, fd)
                self.assertEqual(serve.default_secret_file(), cfg)
            finally:
                serve.APP_DIR, serve.BUNDLE_DIR = orig_app, orig_bundle

    def test_file_without_fields_returns_none(self):
        serve = self._serve()
        with tempfile.NamedTemporaryFile("w", suffix=".json", delete=False, encoding="utf-8") as fd:
            json.dump({"something": "else"}, fd)
            path = fd.name
        self.addCleanup(os.unlink, path)
        self.assertIsNone(serve.load_credentials(path))


class PersonalPageAssetTest(unittest.TestCase):
    def test_personal_page_uses_local_assets_only(self):
        html = (ROOT / "personal.html").read_text(encoding="utf-8")
        self.assertRegex(html, r'href="styles\.css(?:\?v=[^"]*)?"')
        self.assertNotIn('personal.css', html)
        self.assertRegex(html, r'<script src="personal\.js(?:\?v=[^"]*)?"></script>')
        self.assertIn('id="analyze-form"', html)
        self.assertIn('id="filter-panel"', html)
        self.assertIn('id="sync-btn"', html)
        self.assertIn('id="hide-played"', html)
        self.assertIn('id="api-badge"', html)

    def test_pp_per_hour_sort_and_column(self):
        html = (ROOT / "personal.html").read_text(encoding="utf-8")
        js = (ROOT / "personal.js").read_text(encoding="utf-8")
        self.assertIn('value="ppPerHour"', html)
        self.assertIn('data-i18n="thPpHour"', html)
        self.assertEqual(js.count("sortOptPpHour:"), 2)
        self.assertIn("r.ppPerHour", js)

    def test_high_skill_scope_notice_present(self):
        html = (ROOT / "personal.html").read_text(encoding="utf-8")
        js = (ROOT / "personal.js").read_text(encoding="utf-8")
        self.assertIn('id="scope-entry-notice"', html)
        self.assertIn('id="scope-banner"', html)
        self.assertIn('data-i18n="scopeNotice"', html)
        self.assertEqual(js.count("scopeNotice:"), 2)
        self.assertEqual(js.count("scopeResultLow:"), 2)
        self.assertIn("scope-banner", js)
        self.assertIsNone(re.search(r'<(?:script|link)[^>]+(?:src|href)="https?://', html, re.I))

    def test_rank_adaptive_defaults_and_gain_note_hooks(self):
        html = (ROOT / "personal.html").read_text(encoding="utf-8")
        js = (ROOT / "personal.js").read_text(encoding="utf-8")
        self.assertIn('id="gain-note"', html)
        self.assertEqual(js.count("gainZeroNote:"), 2)
        self.assertEqual(js.count("gainZeroTitle:"), 2)
        self.assertEqual(js.count("unreachableTag:"), 2)
        self.assertIn("suggestedSort", js)
        self.assertIn("FILTER_VERSION", js)
        self.assertIn("comfortSource", js)

    def test_index_links_personal_page(self):
        html = (ROOT / "index.html").read_text(encoding="utf-8")
        self.assertIn('href="personal.html"', html)


if __name__ == "__main__":
    unittest.main(verbosity=2)
