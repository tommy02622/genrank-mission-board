"""진단 엔진(app.diagnosis) 단위 테스트."""

from __future__ import annotations

import copy
import unittest

from app import mock_data
from app.diagnosis import diagnose


def _make_overview(
    entity_id: str,
    name: str,
    *,
    inclusion_rate: float = 0.5,
    mentions: int = 30,
    trials: int = 60,
    mean_rank: float | None = 3.0,
    category_rank: int | None = 5,
    previous_rank: int | None = 5,
    questions: list[dict] | None = None,
    co_mentions: list[dict] | None = None,
    sources: list[dict] | None = None,
    regions: list[dict] | None = None,
    trend_points: list[dict] | None = None,
) -> dict:
    return {
        "entity": {
            "id": entity_id,
            "slug": f"{entity_id}-slug",
            "name": name,
            "website": f"https://{entity_id}.example",
            "score_summary": {
                "inclusion_rate_4w": inclusion_rate,
                "mentions_4w": mentions,
                "trials_4w": trials,
                "questions": 10,
                "mean_rank": mean_rank,
            },
        },
        "categories": [
            {
                "key": "cat-test",
                "name_ko": "테스트 카테고리",
                "rank": category_rank,
                "previous_rank": previous_rank,
                "total": 40,
                "score": 25.0,
                "mentions_4w": mentions,
                "trials_4w": trials,
                "questions": 10,
            }
        ],
        "questions": questions or [],
        "co_mentions": co_mentions or [],
        "sources": sources or [],
        "regions": regions or [],
        "trend": (
            [{"category_key": "cat-test", "points": trend_points}]
            if trend_points is not None
            else []
        ),
        "partial": [],
    }


def _make_matrix(me_cells: list[dict], rival_cells: list[dict]) -> dict:
    surfaces = [
        {"model_id": c["model_id"], "name": c["model_id"].upper(), "role": "scored", "weight": 0.25}
        for c in me_cells
    ]
    return {
        "category_key": "cat-test",
        "surfaces": surfaces,
        "rows": [
            {
                "entity_id": "ent_me",
                "name": "우리브랜드",
                "rank": 10,
                "pinned": True,
                "cells": me_cells,
                "total": {
                    "trials": sum(c["trials"] for c in me_cells),
                    "mentions": sum(c["mentions"] for c in me_cells),
                },
            },
            {
                "entity_id": "ent_rival",
                "name": "경쟁브랜드",
                "rank": 2,
                "pinned": True,
                "cells": rival_cells,
                "total": {
                    "trials": sum(c["trials"] for c in rival_cells),
                    "mentions": sum(c["mentions"] for c in rival_cells),
                },
            },
        ],
    }


class TestDiagnosisRules(unittest.TestCase):
    def test_not_called_rule(self) -> None:
        me = _make_overview("ent_me", "우리브랜드", inclusion_rate=0.15, mentions=9, trials=60, mean_rank=3.0, category_rank=4)
        rival = _make_overview("ent_rival", "경쟁브랜드", inclusion_rate=0.60, mentions=36, trials=60, mean_rank=2.5, category_rank=3)
        report = diagnose(me, rival, {}, {})

        codes = [o["code"] for o in report["omission_types"]]
        self.assertIn("not_called", codes)
        not_called = next(o for o in report["omission_types"] if o["code"] == "not_called")
        self.assertEqual(not_called["evidence"]["me_trials_4w"], 60)
        self.assertEqual(not_called["evidence"]["me_mentions_4w"], 9)
        self.assertEqual(not_called["evidence"]["rival_trials_4w"], 60)

    def test_surface_blind_spot_rule_and_prescription(self) -> None:
        me = _make_overview("ent_me", "우리브랜드", inclusion_rate=0.5, mentions=20, trials=40, mean_rank=2.5, category_rank=3)
        rival = _make_overview("ent_rival", "경쟁브랜드", inclusion_rate=0.6, mentions=24, trials=40, mean_rank=2.2, category_rank=2)
        matrix = _make_matrix(
            me_cells=[
                {"model_id": "chatgpt", "trials": 10, "mentions": 6},
                {"model_id": "perplexity", "trials": 10, "mentions": 0},
            ],
            rival_cells=[
                {"model_id": "chatgpt", "trials": 10, "mentions": 6},
                {"model_id": "perplexity", "trials": 10, "mentions": 7},
            ],
        )
        citations = {
            "answers": [{"model_id": "perplexity", "asked": 20, "answers": 20, "cited_answers": 18}],
            "types": [
                {"type": "directory", "responses": 12, "by_model": {"perplexity": 12}},
                {"type": "media", "responses": 5, "by_model": {"perplexity": 5}},
            ],
            "domains": [],
        }

        report = diagnose(me, rival, matrix, citations)
        codes = [o["code"] for o in report["omission_types"]]
        self.assertIn("surface_blind_spot", codes)

        bs_item = next(o for o in report["omission_types"] if o["code"] == "surface_blind_spot")
        self.assertEqual(bs_item["evidence"]["blind_spot_surfaces"][0]["model_id"], "perplexity")
        self.assertTrue(any(rx["trigger"] == "surface_blind_spot" for rx in report["prescriptions"]))

    def test_called_late_rule(self) -> None:
        me = _make_overview("ent_me", "우리브랜드", inclusion_rate=0.5, mean_rank=5.5, category_rank=4)
        rival = _make_overview("ent_rival", "경쟁브랜드", inclusion_rate=0.55, mean_rank=2.5, category_rank=3)

        report = diagnose(me, rival, {}, {})
        codes = [o["code"] for o in report["omission_types"]]
        self.assertIn("called_late", codes)
        item = next(o for o in report["omission_types"] if o["code"] == "called_late")
        self.assertAlmostEqual(item["evidence"]["rank_gap"], 3.0)

    def test_overshadowed_rule(self) -> None:
        me = _make_overview(
            "ent_me",
            "우리브랜드",
            inclusion_rate=0.45,
            mean_rank=3.0,
            category_rank=9,
            co_mentions=[{"id": "ent_rival", "name": "경쟁브랜드", "answers": 14, "questions": 6}],
        )
        rival = _make_overview(
            "ent_rival",
            "경쟁브랜드",
            inclusion_rate=0.55,
            mean_rank=2.5,
            category_rank=2,
        )

        report = diagnose(me, rival, {}, {})
        codes = [o["code"] for o in report["omission_types"]]
        self.assertIn("overshadowed", codes)
        item = next(o for o in report["omission_types"] if o["code"] == "overshadowed")
        self.assertEqual(item["evidence"]["co_mention_rank"], 1)
        self.assertEqual(item["evidence"]["rival_category_rank"], 2)

    def test_regional_gap_rule(self) -> None:
        me = _make_overview(
            "ent_me",
            "우리브랜드",
            inclusion_rate=0.5,
            mean_rank=2.5,
            category_rank=3,
            regions=[
                {"region_slug": "seoul", "region_name_ko": "서울", "category_key": "cat-test", "rank": 2},
                {"region_slug": "busan", "region_name_ko": "부산", "category_key": "cat-test", "rank": None},
            ],
        )
        rival = _make_overview(
            "ent_rival",
            "경쟁브랜드",
            inclusion_rate=0.5,
            mean_rank=2.5,
            category_rank=3,
            regions=[
                {"region_slug": "seoul", "region_name_ko": "서울", "category_key": "cat-test", "rank": 3},
                {"region_slug": "busan", "region_name_ko": "부산", "category_key": "cat-test", "rank": 2},
            ],
        )

        report = diagnose(me, rival, {}, {})
        codes = [o["code"] for o in report["omission_types"]]
        self.assertIn("regional_gap", codes)
        item = next(o for o in report["omission_types"] if o["code"] == "regional_gap")
        self.assertEqual(item["evidence"]["weak_regions"][0]["region_slug"], "busan")

    def test_healthy_verdict_when_no_omission(self) -> None:
        me = _make_overview(
            "ent_me",
            "우리브랜드",
            inclusion_rate=0.65,
            mentions=39,
            trials=60,
            mean_rank=1.9,
            category_rank=1,
            previous_rank=2,
            regions=[
                {"region_slug": "seoul", "region_name_ko": "서울", "category_key": "cat-test", "rank": 1},
                {"region_slug": "busan", "region_name_ko": "부산", "category_key": "cat-test", "rank": 2},
            ],
            trend_points=[
                {"week_start": "2026-12-06", "methodology_version": "7.1", "rank": 2},
                {"week_start": "2026-12-13", "methodology_version": "7.1", "rank": 1},
            ],
        )
        rival = _make_overview(
            "ent_rival",
            "경쟁브랜드",
            inclusion_rate=0.40,
            mentions=24,
            trials=60,
            mean_rank=3.4,
            category_rank=5,
            regions=[
                {"region_slug": "seoul", "region_name_ko": "서울", "category_key": "cat-test", "rank": 4},
                {"region_slug": "busan", "region_name_ko": "부산", "category_key": "cat-test", "rank": 5},
            ],
        )
        matrix = _make_matrix(
            me_cells=[
                {"model_id": "chatgpt", "trials": 10, "mentions": 7},
                {"model_id": "gemini", "trials": 10, "mentions": 6},
            ],
            rival_cells=[
                {"model_id": "chatgpt", "trials": 10, "mentions": 4},
                {"model_id": "gemini", "trials": 10, "mentions": 4},
            ],
        )

        report = diagnose(me, rival, matrix, {})
        self.assertEqual(report["status"], "ok")
        self.assertEqual([o["code"] for o in report["omission_types"]], ["healthy"])
        self.assertEqual(report["prescriptions"], [])

    def test_prescriptions_capped_at_three_and_non_causal(self) -> None:
        me = copy.deepcopy(mock_data.MOCK_OVERVIEWS["ent_example_haetsal"])
        rival = copy.deepcopy(mock_data.MOCK_OVERVIEWS["ent_example_dalbit"])
        matrix = copy.deepcopy(mock_data.MOCK_MATRICES[mock_data.MOCK_CATEGORY_KEY])
        citations = copy.deepcopy(mock_data.MOCK_CITATIONS[mock_data.MOCK_CATEGORY_KEY])

        report = diagnose(me, rival, matrix, citations)
        self.assertEqual(report["status"], "omission_detected")
        self.assertLessEqual(len(report["prescriptions"]), 3)
        self.assertEqual(len(report["prescriptions"]), 3)

        forbidden_causal = ("원인입니다", "때문입니다", "올라갑니다", "보장합니다")
        for rx in report["prescriptions"]:
            combined = f"{rx['title']} {rx['action']} {rx['observation']}"
            for bad in forbidden_causal:
                self.assertNotIn(bad, combined)
            self.assertIn("관찰", rx["observation"])

    def test_community_and_rank_decline_prescriptions(self) -> None:
        me = _make_overview(
            "ent_me",
            "우리브랜드",
            inclusion_rate=0.20,
            mentions=12,
            trials=60,
            mean_rank=3.0,
            category_rank=10,
            previous_rank=7,
            sources=[{"domain": "comm.example", "type": "community", "answers": 1}],
            trend_points=[
                {"week_start": "2026-11-29", "methodology_version": "7.1", "rank": 6},
                {"week_start": "2026-12-06", "methodology_version": "7.1", "rank": 8},
                {"week_start": "2026-12-13", "methodology_version": "7.1", "rank": 10},
            ],
        )
        rival = _make_overview(
            "ent_rival",
            "경쟁브랜드",
            inclusion_rate=0.60,
            mentions=36,
            trials=60,
            mean_rank=2.5,
            category_rank=2,
            sources=[{"domain": "comm.example", "type": "community", "answers": 10}],
        )

        report = diagnose(me, rival, {}, {})
        triggers = [rx["trigger"] for rx in report["prescriptions"]]
        self.assertIn("community_source_gap", triggers)
        self.assertIn("rank_decline_trend", triggers)

    def test_empty_and_none_inputs_graceful_partial(self) -> None:
        for args in [(None, None, None, None), ({}, {}, {}, {})]:
            report = diagnose(*args)
            self.assertTrue(report["is_partial"])
            self.assertEqual(report["status"], "partial_only")
            self.assertIn("me_overview", report["partial"])
            self.assertIn("rival_overview", report["partial"])
            self.assertIn("matrix", report["partial"])
            self.assertIn("citations", report["partial"])
            self.assertEqual(report["omission_types"], [])
            self.assertEqual(report["prescriptions"], [])

    def test_methodology_version_continuity_and_breaks(self) -> None:
        me_continuous = _make_overview(
            "ent_me",
            "우리브랜드",
            trend_points=[
                {"week_start": "2026-12-06", "methodology_version": "6.4", "rank": 4},
                {"week_start": "2026-12-13", "methodology_version": "7.0", "rank": 5},
            ],
        )
        rival = _make_overview("ent_rival", "경쟁브랜드")
        report_cont = diagnose(me_continuous, rival, {}, {})
        self.assertEqual(report_cont["evidence"]["ranking"]["trend"]["methodology_breaks"], [])

        me_break = _make_overview(
            "ent_me",
            "우리브랜드",
            trend_points=[
                {"week_start": "2026-12-06", "methodology_version": "3.2", "rank": 4},
                {"week_start": "2026-12-13", "methodology_version": "4.0", "rank": 5},
            ],
        )
        report_break = diagnose(me_break, rival, {}, {})
        self.assertEqual(len(report_break["evidence"]["ranking"]["trend"]["methodology_breaks"]), 1)

    def test_mock_data_bidirectional(self) -> None:
        haetsal = mock_data.MOCK_OVERVIEWS["ent_example_haetsal"]
        dalbit = mock_data.MOCK_OVERVIEWS["ent_example_dalbit"]
        matrix = mock_data.MOCK_MATRICES[mock_data.MOCK_CATEGORY_KEY]
        citations = mock_data.MOCK_CITATIONS[mock_data.MOCK_CATEGORY_KEY]

        # 햇살치킨 vs 달빛치킨: 5개 누락 유형 모두 감지
        res_bad = diagnose(haetsal, dalbit, matrix, citations)
        bad_codes = [o["code"] for o in res_bad["omission_types"]]
        self.assertEqual(
            bad_codes,
            ["not_called", "surface_blind_spot", "called_late", "overshadowed", "regional_gap"],
        )
        self.assertFalse(res_bad["is_partial"])

        # 달빛치킨 vs 햇살치킨: healthy 판정
        res_good = diagnose(dalbit, haetsal, matrix, citations)
        self.assertEqual([o["code"] for o in res_good["omission_types"]], ["healthy"])
        self.assertEqual(res_good["status"], "ok")
        # 조사 표기: 받침 있는 이름은 '은', '은(는)' 병기 금지
        self.assertIn("햇살치킨은 달빛치킨 대비", res_bad["headline"])
        self.assertNotIn("은(는)", res_bad["headline"] + res_good["headline"])

    def test_regional_gap_seoul_case_classified_as_neutral(self) -> None:
        me = _make_overview(
            "ent_me",
            "우리브랜드",
            inclusion_rate=0.5,
            mean_rank=2.5,
            category_rank=3,
            regions=[
                {"region_slug": "seoul", "region_name_ko": "서울", "category_key": "cat-test", "rank": 6},
                {"region_slug": "busan", "region_name_ko": "부산", "category_key": "cat-test", "rank": None},
            ],
        )
        rival = _make_overview(
            "ent_rival",
            "경쟁브랜드",
            inclusion_rate=0.5,
            mean_rank=2.5,
            category_rank=3,
            regions=[
                {"region_slug": "seoul", "region_name_ko": "서울", "category_key": "cat-test", "rank": 2},
                {"region_slug": "busan", "region_name_ko": "부산", "category_key": "cat-test", "rank": 3},
            ],
        )

        report = diagnose(me, rival, {}, {})
        codes = [o["code"] for o in report["omission_types"]]
        self.assertIn("regional_gap", codes)
        ev = next(o for o in report["omission_types"] if o["code"] == "regional_gap")["evidence"]
        self.assertEqual([r["region_slug"] for r in ev["weak_regions"]], ["busan"])
        self.assertEqual([r["region_slug"] for r in ev["neutral_regions"]], ["seoul"])
        self.assertEqual(ev["strong_regions"], [])
        self.assertEqual(
            ev["neutral_regions"][0],
            {"region_slug": "seoul", "region_name": "서울", "me_rank": 6, "rival_rank": 2},
        )

    def test_regional_gap_strong_and_non_top5_neutral_classification(self) -> None:
        # 상위권(<=5)이면서 경쟁사 대비 우위인 지역은 strong
        me_strong = _make_overview(
            "ent_me",
            "우리브랜드",
            inclusion_rate=0.5,
            mean_rank=2.5,
            category_rank=3,
            regions=[
                {"region_slug": "seoul", "region_name_ko": "서울", "category_key": "cat-test", "rank": 2},
                {"region_slug": "jeju", "region_name_ko": "제주", "category_key": "cat-test", "rank": 3},
                {"region_slug": "busan", "region_name_ko": "부산", "category_key": "cat-test", "rank": None},
            ],
        )
        rival_strong = _make_overview(
            "ent_rival",
            "경쟁브랜드",
            inclusion_rate=0.5,
            mean_rank=2.5,
            category_rank=3,
            regions=[
                {"region_slug": "seoul", "region_name_ko": "서울", "category_key": "cat-test", "rank": 5},
                {"region_slug": "jeju", "region_name_ko": "제주", "category_key": "cat-test", "rank": None},
                {"region_slug": "busan", "region_name_ko": "부산", "category_key": "cat-test", "rank": 3},
            ],
        )
        report_strong = diagnose(me_strong, rival_strong, {}, {})
        ev_strong = next(o for o in report_strong["omission_types"] if o["code"] == "regional_gap")["evidence"]
        self.assertEqual([r["region_slug"] for r in ev_strong["strong_regions"]], ["seoul", "jeju"])
        self.assertEqual(ev_strong["neutral_regions"], [])
        self.assertEqual([r["region_slug"] for r in ev_strong["weak_regions"]], ["busan"])

        # 경쟁사보다 앞이지만 상위권(<=5)이 아닌 지역(8위 vs 9위)은 neutral
        me_mid = _make_overview(
            "ent_me",
            "우리브랜드",
            inclusion_rate=0.5,
            mean_rank=2.5,
            category_rank=3,
            regions=[
                {"region_slug": "incheon", "region_name_ko": "인천", "category_key": "cat-test", "rank": 8},
                {"region_slug": "busan", "region_name_ko": "부산", "category_key": "cat-test", "rank": None},
            ],
        )
        rival_mid = _make_overview(
            "ent_rival",
            "경쟁브랜드",
            inclusion_rate=0.5,
            mean_rank=2.5,
            category_rank=3,
            regions=[
                {"region_slug": "incheon", "region_name_ko": "인천", "category_key": "cat-test", "rank": 9},
                {"region_slug": "busan", "region_name_ko": "부산", "category_key": "cat-test", "rank": 3},
            ],
        )
        report_mid = diagnose(me_mid, rival_mid, {}, {})
        ev_mid = next(o for o in report_mid["omission_types"] if o["code"] == "regional_gap")["evidence"]
        self.assertEqual(ev_mid["strong_regions"], [])
        self.assertEqual([r["region_slug"] for r in ev_mid["neutral_regions"]], ["incheon"])
        self.assertEqual([r["region_slug"] for r in ev_mid["weak_regions"]], ["busan"])

    def test_not_called_materiality_guard_blocks_tiny_rate_gap(self) -> None:
        me_low = _make_overview(
            "ent_me", "우리브랜드", inclusion_rate=0.015, mentions=3, trials=200, mean_rank=3.0, category_rank=5
        )
        rival_low = _make_overview(
            "ent_rival", "경쟁브랜드", inclusion_rate=0.04, mentions=8, trials=200, mean_rank=2.5, category_rank=4
        )
        report_low = diagnose(me_low, rival_low, {}, {})
        self.assertNotIn("not_called", [o["code"] for o in report_low["omission_types"]])

        me_mat = _make_overview(
            "ent_me", "우리브랜드", inclusion_rate=0.20, mentions=12, trials=60, mean_rank=3.0, category_rank=5
        )
        rival_mat = _make_overview(
            "ent_rival", "경쟁브랜드", inclusion_rate=0.60, mentions=36, trials=60, mean_rank=2.5, category_rank=4
        )
        report_mat = diagnose(me_mat, rival_mat, {}, {})
        self.assertIn("not_called", [o["code"] for o in report_mat["omission_types"]])

    def test_surface_blind_spot_small_sample_guard(self) -> None:
        me = _make_overview("ent_me", "우리브랜드", inclusion_rate=0.5, mentions=6, trials=12, mean_rank=2.5, category_rank=3)
        rival = _make_overview("ent_rival", "경쟁브랜드", inclusion_rate=0.6, mentions=8, trials=12, mean_rank=2.2, category_rank=2)
        matrix = _make_matrix(
            me_cells=[
                {"model_id": "chatgpt", "trials": 10, "mentions": 6},
                {"model_id": "perplexity", "trials": 2, "mentions": 0},
            ],
            rival_cells=[
                {"model_id": "chatgpt", "trials": 10, "mentions": 6},
                {"model_id": "perplexity", "trials": 2, "mentions": 2},
            ],
        )

        report = diagnose(me, rival, matrix, {})
        self.assertNotIn("surface_blind_spot", [o["code"] for o in report["omission_types"]])
        perplexity = next(s for s in report["evidence"]["surfaces"] if s["model_id"] == "perplexity")
        self.assertFalse(perplexity["is_blind_spot"])

    def test_overshadowed_small_sample_guard(self) -> None:
        me = _make_overview(
            "ent_me",
            "우리브랜드",
            inclusion_rate=0.45,
            mean_rank=3.0,
            category_rank=9,
            co_mentions=[{"id": "ent_rival", "name": "경쟁브랜드", "answers": 2, "questions": 2}],
        )
        rival = _make_overview(
            "ent_rival",
            "경쟁브랜드",
            inclusion_rate=0.55,
            mean_rank=2.5,
            category_rank=2,
        )

        report = diagnose(me, rival, {}, {})
        self.assertNotIn("overshadowed", [o["code"] for o in report["omission_types"]])

    def test_missing_questions_small_sample_guard_and_gap_path(self) -> None:
        me = _make_overview(
            "ent_me",
            "우리브랜드",
            inclusion_rate=0.4,
            questions=[
                {"slug": "q-single-10", "text": "단건10", "intent": "best", "trials_4w": 10, "mentions_4w": 0, "inclusion_rate_4w": 0.0},
                {"slug": "q-single-5", "text": "단건5", "intent": "best", "trials_4w": 5, "mentions_4w": 0, "inclusion_rate_4w": 0.0},
                {"slug": "q-zero-ok", "text": "2건누락", "intent": "compare", "trials_4w": 20, "mentions_4w": 0, "inclusion_rate_4w": 0.0},
                {"slug": "q-gap-ok", "text": "격차경로", "intent": "best", "trials_4w": 10, "mentions_4w": 2, "inclusion_rate_4w": 0.2},
            ],
        )
        rival = _make_overview(
            "ent_rival",
            "경쟁브랜드",
            inclusion_rate=0.5,
            questions=[
                {"slug": "q-single-10", "text": "단건10", "intent": "best", "trials_4w": 10, "mentions_4w": 1, "inclusion_rate_4w": 0.1},
                {"slug": "q-single-5", "text": "단건5", "intent": "best", "trials_4w": 5, "mentions_4w": 1, "inclusion_rate_4w": 0.2},
                {"slug": "q-zero-ok", "text": "2건누락", "intent": "compare", "trials_4w": 20, "mentions_4w": 2, "inclusion_rate_4w": 0.1},
                {"slug": "q-gap-ok", "text": "격차경로", "intent": "best", "trials_4w": 10, "mentions_4w": 4, "inclusion_rate_4w": 0.4},
            ],
        )

        report = diagnose(me, rival, {}, {})
        slugs = [q["slug"] for q in report["evidence"]["missing_questions"]]
        self.assertNotIn("q-single-10", slugs)
        self.assertNotIn("q-single-5", slugs)
        self.assertIn("q-zero-ok", slugs)
        self.assertIn("q-gap-ok", slugs)


    def test_missing_questions_live_shape_models_only(self) -> None:
        # 실데이터 overview.questions[]: intent/trials_4w 없이 models[]만 있음
        me = _make_overview("ent_me", "우리브랜드", inclusion_rate=0.4, questions=[
            {"slug": "q-live", "text": "실데이터질문", "models": [
                {"model_id": "a", "trials": 10, "mentions": 0},
                {"model_id": "b", "trials": 10, "mentions": 0}]}])
        rival = _make_overview("ent_rival", "경쟁브랜드", inclusion_rate=0.5, questions=[
            {"slug": "q-live", "text": "실데이터질문", "models": [
                {"model_id": "a", "trials": 10, "mentions": 4},
                {"model_id": "b", "trials": 10, "mentions": 2}]}])
        report = diagnose(me, rival, {}, {})
        qs = report["evidence"]["missing_questions"]
        self.assertEqual([q["slug"] for q in qs], ["q-live"])
        self.assertEqual(qs[0]["rival_mentions"], 6)
        self.assertEqual(qs[0]["rival_trials"], 20)
        self.assertEqual(qs[0]["me_rate"], 0.0)

    def test_source_gap_prescriptions_require_material_gap(self) -> None:
        # 누락 유형(called_late)은 존재하지만 출처 격차가 3 미만이면 출처 처방 후보에서 제외
        me_small = _make_overview(
            "ent_me",
            "우리브랜드",
            inclusion_rate=0.5,
            mean_rank=5.5,
            category_rank=4,
            sources=[
                {"domain": "dir.example", "type": "directory", "answers": 2},
                {"domain": "comm.example", "type": "community", "answers": 2},
                {"domain": "news.example", "type": "media", "answers": 2},
            ],
        )
        rival_small = _make_overview(
            "ent_rival",
            "경쟁브랜드",
            inclusion_rate=0.55,
            mean_rank=2.5,
            category_rank=3,
            sources=[
                {"domain": "dir.example", "type": "directory", "answers": 3},
                {"domain": "comm.example", "type": "community", "answers": 4},
                {"domain": "news.example", "type": "media", "answers": 4},
            ],
        )
        report_small = diagnose(me_small, rival_small, {}, {})
        rx_ids_small = [rx["id"] for rx in report_small["prescriptions"]]
        self.assertNotIn("rx_directory_gap", rx_ids_small)
        self.assertNotIn("rx_community_gap", rx_ids_small)
        self.assertNotIn("rx_media_gap", rx_ids_small)

        # 격차가 3 이상이면 세 출처 처방 모두 생성
        rival_mat = _make_overview(
            "ent_rival",
            "경쟁브랜드",
            inclusion_rate=0.55,
            mean_rank=2.5,
            category_rank=3,
            sources=[
                {"domain": "dir.example", "type": "directory", "answers": 5},
                {"domain": "comm.example", "type": "community", "answers": 5},
                {"domain": "news.example", "type": "media", "answers": 5},
            ],
        )
        report_mat = diagnose(me_small, rival_mat, {}, {})
        rx_ids_mat = [rx["id"] for rx in report_mat["prescriptions"]]
        self.assertEqual(rx_ids_mat, ["rx_directory_gap", "rx_community_gap", "rx_media_gap"])


class TestMissionBoardEngine(unittest.TestCase):
    FORBIDDEN_CAUSAL = (
        "원인입니다",
        "때문입니다",
        "올라갑니다",
        "보장합니다",
        "확실히",
        "반드시 상승",
        "1위가 됩니다",
    )

    def test_parse_citations_preserves_urls_and_sanitizes_schemes(self) -> None:
        me = _make_overview("ent_me", "우리브랜드")
        rival = _make_overview("ent_rival", "경쟁브랜드")
        citations = {
            "answers": [{"model_id": "chatgpt", "asked": 100, "answers": 100, "cited_answers": 80}],
            "types": [{"type": "directory", "responses": 40}],
            "domains": [
                {
                    "domain": "safe-dir.example",
                    "type": "directory",
                    "responses": 40,
                    "questions": 10,
                    "models": ["chatgpt", "gemini"],
                    "urls": [
                        {"url": "javascript:alert(1)", "title": "악성링크", "responses": 99},
                        {"url": "data:text/html,<h1>x</h1>", "title": "데이터스킴", "responses": 50},
                        {"url": "ftp://safe-dir.example/file", "title": "FTP", "responses": 30},
                        {"url": "https://safe-dir.example/page-1", "title": "정상페이지1", "responses": 25},
                        {"url": "http://safe-dir.example/page-2", "title": "", "responses": 15},
                        {"url": "https://safe-dir.example/page-3", "title": "정상페이지3", "responses": 10},
                        {"url": "https://safe-dir.example/page-4", "title": "초과페이지4", "responses": 5},
                    ],
                }
            ],
        }

        report = diagnose(me, rival, {}, citations)
        top_domains = report["evidence"]["source_comparison"]["category_top_domains"]
        self.assertEqual(len(top_domains), 1)
        dom = top_domains[0]
        self.assertEqual(dom["models"], ["chatgpt", "gemini"])
        # http/https만 허용 + 도메인당 최대 3개 제한
        self.assertEqual(
            [u["url"] for u in dom["urls"]],
            [
                "https://safe-dir.example/page-1",
                "http://safe-dir.example/page-2",
                "https://safe-dir.example/page-3",
            ],
        )
        self.assertEqual(dom["urls"][0]["rate"], 0.25)
        self.assertEqual(dom["urls"][1]["title"], "http://safe-dir.example/page-2")
        for page in report["cited_pages"]:
            self.assertTrue(
                page["url"].startswith("https://") or page["url"].startswith("http://")
            )

    def test_source_comparison_domain_presence_status(self) -> None:
        me = _make_overview(
            "ent_me",
            "우리브랜드",
            sources=[
                {"domain": "www.Behind-Dir.example", "type": "directory", "answers": 2},
                {"domain": "shared-news.example", "type": "media", "answers": 6},
            ],
        )
        rival = _make_overview(
            "ent_rival",
            "경쟁브랜드",
            sources=[
                {"domain": "rival-only.example", "type": "directory", "answers": 10},
                {"domain": "behind-dir.example", "type": "directory", "answers": 8},
                {"domain": "other-comm.example", "type": "community", "answers": 5},
                {"domain": "shared-news.example", "type": "media", "answers": 4},
            ],
        )
        citations = {
            "answers": [{"model_id": "chatgpt", "asked": 100, "answers": 100, "cited_answers": 70}],
            "types": [
                {"type": "directory", "responses": 30},
                {"type": "community", "responses": 25},
                {"type": "media", "responses": 20},
            ],
            "domains": [
                {
                    "domain": "shared-news.example",
                    "type": "media",
                    "responses": 50,
                    "urls": [{"url": "https://shared-news.example/a", "title": "공유", "responses": 50}],
                },
                {
                    "domain": "unmatched-comm.example",
                    "type": "community",
                    "responses": 40,
                    "urls": [{"url": "https://unmatched-comm.example/b", "title": "취약유형", "responses": 40}],
                },
                {
                    "domain": "behind-dir.example",
                    "type": "directory",
                    "responses": 30,
                    "urls": [{"url": "https://behind-dir.example/c", "title": "우위", "responses": 30}],
                },
                {
                    "domain": "WWW.RIVAL-ONLY.example",
                    "type": "directory",
                    "responses": 15,
                    "urls": [{"url": "https://rival-only.example/d", "title": "경쟁사만", "responses": 15}],
                },
            ],
        }

        report = diagnose(me, rival, {}, citations)
        dom_map = {
            d["domain"].lower().replace("www.", ""): d
            for d in report["evidence"]["source_comparison"]["category_top_domains"]
        }
        self.assertEqual(dom_map["rival-only.example"]["presence_status"], "rival_only")
        self.assertEqual(dom_map["behind-dir.example"]["presence_status"], "behind")
        self.assertEqual(dom_map["behind-dir.example"]["me_answers"], 2)
        self.assertEqual(dom_map["behind-dir.example"]["rival_answers"], 8)
        self.assertEqual(dom_map["unmatched-comm.example"]["presence_status"], "weak_type")
        self.assertEqual(dom_map["shared-news.example"]["presence_status"], "shared")

        # cited_pages는 presence_status 우선순위 순으로 정렬
        self.assertEqual(
            [p["presence_status"] for p in report["cited_pages"]],
            ["rival_only", "behind", "weak_type", "shared"],
        )

    def test_missions_generation_grades_and_sorting(self) -> None:
        # 7개 뺏긴 질문: critical 2, high 2, medium 3 -> 등급/격차순 정렬 및 최대 5개 상한 검증
        me_qs = [
            {"slug": "q-med-1", "text": "중간1", "intent": "best", "trials_4w": 10, "mentions_4w": 3, "inclusion_rate_4w": 0.3},
            {"slug": "q-med-2", "text": "중간2", "intent": "best", "trials_4w": 10, "mentions_4w": 4, "inclusion_rate_4w": 0.4},
            {"slug": "q-med-3", "text": "중간3", "intent": "best", "trials_4w": 10, "mentions_4w": 2, "inclusion_rate_4w": 0.2},
            {"slug": "q-high-gap", "text": "높음격차", "intent": "choose", "trials_4w": 10, "mentions_4w": 2, "inclusion_rate_4w": 0.2},
            {"slug": "q-high-zero", "text": "높음제로", "intent": "choose", "trials_4w": 10, "mentions_4w": 0, "inclusion_rate_4w": 0.0},
            {"slug": "q-crit-low", "text": "완전1", "intent": "compare", "trials_4w": 10, "mentions_4w": 0, "inclusion_rate_4w": 0.0},
            {"slug": "q-crit-top", "text": "완전2", "intent": "compare", "trials_4w": 10, "mentions_4w": 0, "inclusion_rate_4w": 0.0},
        ]
        rival_qs = [
            {"slug": "q-med-1", "text": "중간1", "intent": "best", "trials_4w": 10, "mentions_4w": 5, "inclusion_rate_4w": 0.5},      # gap 0.2 -> medium
            {"slug": "q-med-2", "text": "중간2", "intent": "best", "trials_4w": 10, "mentions_4w": 6, "inclusion_rate_4w": 0.6},      # gap 0.2 -> medium
            {"slug": "q-med-3", "text": "중간3", "intent": "best", "trials_4w": 10, "mentions_4w": 5, "inclusion_rate_4w": 0.5},      # gap 0.3 -> medium
            {"slug": "q-high-gap", "text": "높음격차", "intent": "choose", "trials_4w": 10, "mentions_4w": 6, "inclusion_rate_4w": 0.6}, # gap 0.4 -> high
            {"slug": "q-high-zero", "text": "높음제로", "intent": "choose", "trials_4w": 10, "mentions_4w": 3, "inclusion_rate_4w": 0.3}, # me=0, r<0.4 -> high
            {"slug": "q-crit-low", "text": "완전1", "intent": "compare", "trials_4w": 10, "mentions_4w": 5, "inclusion_rate_4w": 0.5},  # critical, gap 0.5
            {"slug": "q-crit-top", "text": "완전2", "intent": "compare", "trials_4w": 10, "mentions_4w": 8, "inclusion_rate_4w": 0.8},  # critical, gap 0.8
        ]
        me = _make_overview("ent_me", "우리브랜드", inclusion_rate=0.2, mentions=12, trials=60, questions=me_qs)
        rival = _make_overview("ent_rival", "경쟁브랜드", inclusion_rate=0.6, mentions=36, trials=60, questions=rival_qs)

        report = diagnose(me, rival, {}, {})
        missions = report["missions"]
        self.assertEqual(len(missions), 5)
        self.assertEqual(
            [(m["question_slug"], m["steal_grade"]) for m in missions],
            [
                ("q-crit-top", "critical"),
                ("q-crit-low", "critical"),
                ("q-high-gap", "high"),
                ("q-high-zero", "high"),
                ("q-med-3", "medium"),
            ],
        )

    def test_missions_action_diversity_and_non_causal_guard(self) -> None:
        me = copy.deepcopy(mock_data.MOCK_OVERVIEWS["ent_example_haetsal"])
        rival = copy.deepcopy(mock_data.MOCK_OVERVIEWS["ent_example_dalbit"])
        matrix = copy.deepcopy(mock_data.MOCK_MATRICES[mock_data.MOCK_CATEGORY_KEY])
        citations = copy.deepcopy(mock_data.MOCK_CITATIONS[mock_data.MOCK_CATEGORY_KEY])
        cat_qs = copy.deepcopy(mock_data.MOCK_CATEGORY_QUESTIONS[mock_data.MOCK_CATEGORY_KEY])

        report = diagnose(me, rival, matrix, citations, category_questions=cat_qs)
        missions = report["missions"]
        self.assertEqual(len(missions), 5)

        action_titles = [m["action_title"] for m in missions]
        self.assertEqual(len(set(action_titles)), 5)

        for m in missions:
            combined = f"{m['action_title']} {m['action_detail']} {m['observation_basis']}"
            for bad in self.FORBIDDEN_CAUSAL:
                self.assertNotIn(bad, combined)
            self.assertIn("관찰", m["observation_basis"])
            # 분모 병기 확인
            self.assertIn(f"{m['rival_mentions']}/{m['rival_trials']}", m["observation_basis"])
            self.assertIn(f"{m['me_mentions']}/{m['me_trials']}", m["observation_basis"])

    def test_missions_live_shape_intent_inference_and_category_questions(self) -> None:
        # 실데이터 형태: overview.questions[]에 intent/trials_4w/mentions_4w 없음, models[]만 존재
        me = _make_overview("ent_me", "우리브랜드", inclusion_rate=0.2, mentions=12, trials=60, questions=[])
        rival = _make_overview(
            "ent_rival",
            "경쟁브랜드",
            inclusion_rate=0.6,
            mentions=36,
            trials=60,
            questions=[
                {
                    "slug": "q-from-api",
                    "text": "일반 질문 텍스트",
                    "models": [
                        {"model_id": "chatgpt", "trials": 5, "mentions": 4},
                        {"model_id": "gemini", "trials": 5, "mentions": 3},
                    ],
                },
                {
                    "slug": "q-infer-compare",
                    "text": "브랜드 A vs B 장단점 비교",
                    "models": [{"model_id": "chatgpt", "trials": 10, "mentions": 6}],
                },
                {
                    "slug": "q-infer-tx",
                    "text": "치킨 프랜차이즈 창업 비용 문의",
                    "models": [{"model_id": "chatgpt", "trials": 10, "mentions": 5}],
                },
                {
                    "slug": "q-infer-best",
                    "text": "인기 있는 치킨 맛집 추천",
                    "models": [{"model_id": "chatgpt", "trials": 10, "mentions": 4}],
                },
            ],
        )
        matrix = _make_matrix(
            me_cells=[
                {"model_id": "chatgpt", "trials": 10, "mentions": 3},
                {"model_id": "gemini", "trials": 10, "mentions": 0},
            ],
            rival_cells=[
                {"model_id": "chatgpt", "trials": 10, "mentions": 7},
                {"model_id": "gemini", "trials": 10, "mentions": 6},
            ],
        )
        cat_qs = {
            "questions": [
                {"slug": "q-from-api", "text": "일반 질문 텍스트", "intent": "choose"},
            ]
        }

        report = diagnose(me, rival, matrix, {}, category_questions=cat_qs)
        by_slug = {m["question_slug"]: m for m in report["missions"]}

        # 1) category_questions에서 정식 intent 매칭 -> intent_inferred=False
        self.assertEqual(by_slug["q-from-api"]["intent"], "choose")
        self.assertFalse(by_slug["q-from-api"]["intent_inferred"])
        self.assertFalse(by_slug["q-from-api"]["me_in_top10"])
        self.assertEqual(by_slug["q-from-api"]["rival_only_models"], ["CHATGPT", "GEMINI"])

        # 2) category_questions에 없는 질문 -> 한국어 키워드 추론 폴백 (intent_inferred=True)
        self.assertEqual(by_slug["q-infer-compare"]["intent"], "compare")
        self.assertTrue(by_slug["q-infer-compare"]["intent_inferred"])
        self.assertEqual(by_slug["q-infer-tx"]["intent"], "transactional")
        self.assertTrue(by_slug["q-infer-tx"]["intent_inferred"])
        self.assertEqual(by_slug["q-infer-best"]["intent"], "best")
        self.assertTrue(by_slug["q-infer-best"]["intent_inferred"])

    def test_missions_empty_for_healthy_and_defense_info_populated(self) -> None:
        dalbit = copy.deepcopy(mock_data.MOCK_OVERVIEWS["ent_example_dalbit"])
        haetsal = copy.deepcopy(mock_data.MOCK_OVERVIEWS["ent_example_haetsal"])
        matrix = copy.deepcopy(mock_data.MOCK_MATRICES[mock_data.MOCK_CATEGORY_KEY])
        citations = copy.deepcopy(mock_data.MOCK_CITATIONS[mock_data.MOCK_CATEGORY_KEY])

        report = diagnose(dalbit, haetsal, matrix, citations)
        self.assertEqual(report["status"], "ok")
        self.assertEqual(report["missions"], [])

        defense = report["defense_info"]
        # 달빛치킨 co_mentions 중 현재 경쟁사(햇살치킨)를 제외한 구름치킨이 추천됨
        self.assertEqual([r["name"] for r in defense["suggested_rivals"]], ["구름치킨"])
        # 격차가 0.20 이내인 주시 질문 최대 2개
        self.assertEqual(len(defense["watch_questions"]), 2)
        for wq in defense["watch_questions"]:
            self.assertGreaterEqual(wq["lead_gap"], 0.0)
            self.assertLessEqual(wq["lead_gap"], 0.20)

    def test_missions_supplement_when_no_missing_questions_but_omission_exists(self) -> None:
        me = _make_overview(
            "ent_me",
            "우리브랜드",
            inclusion_rate=0.5,
            mentions=20,
            trials=40,
            mean_rank=2.5,
            category_rank=3,
            questions=[],
        )
        rival = _make_overview(
            "ent_rival",
            "경쟁브랜드",
            inclusion_rate=0.55,
            mentions=22,
            trials=40,
            mean_rank=2.2,
            category_rank=2,
            questions=[],
        )
        matrix = _make_matrix(
            me_cells=[
                {"model_id": "chatgpt", "trials": 10, "mentions": 6},
                {"model_id": "perplexity", "trials": 10, "mentions": 0},
            ],
            rival_cells=[
                {"model_id": "chatgpt", "trials": 10, "mentions": 6},
                {"model_id": "perplexity", "trials": 10, "mentions": 7},
            ],
        )

        report = diagnose(me, rival, matrix, {})
        self.assertEqual(report["status"], "omission_detected")
        self.assertEqual(report["evidence"]["missing_questions"], [])
        self.assertGreaterEqual(len(report["missions"]), 1)
        self.assertLessEqual(len(report["missions"]), 2)
        self.assertEqual(report["missions"][0]["card_kind"], "supplement")

    def test_region_badges_win_strong_missing_weak_and_empty(self) -> None:
        me = _make_overview(
            "ent_me",
            "우리브랜드",
            category_rank=11,
            regions=[
                {"region_slug": "busan", "region_name_ko": "부산", "category_key": "cat-test", "rank": 2},
                {"region_slug": "seoul", "region_name_ko": "서울", "category_key": "cat-test", "rank": 6},
                {"region_slug": "incheon", "region_name_ko": "인천", "category_key": "cat-test", "rank": None},
                {"region_slug": "daegu", "region_name_ko": "대구", "category_key": "cat-test", "rank": 15},
            ],
        )
        rival = _make_overview(
            "ent_rival",
            "경쟁브랜드",
            category_rank=2,
            regions=[
                {"region_slug": "busan", "region_name_ko": "부산", "category_key": "cat-test", "rank": 5},
                {"region_slug": "seoul", "region_name_ko": "서울", "category_key": "cat-test", "rank": 2},
                {"region_slug": "incheon", "region_name_ko": "인천", "category_key": "cat-test", "rank": 3},
                {"region_slug": "daegu", "region_name_ko": "대구", "category_key": "cat-test", "rank": 2},
            ],
        )

        report = diagnose(me, rival, {}, {})
        badges = report["region_badges"]
        self.assertEqual(
            [(b["region_slug"], b["code"]) for b in badges],
            [
                ("busan", "local_win"),
                ("seoul", "local_strong"),
                ("incheon", "local_missing"),
                ("daegu", "local_weak"),
            ],
        )

        # 빈 지역 데이터 -> 빈 리스트
        me_empty = _make_overview("ent_me", "우리브랜드", category_rank=11, regions=[])
        rival_empty = _make_overview("ent_rival", "경쟁브랜드", category_rank=2, regions=[])
        report_empty = diagnose(me_empty, rival_empty, {}, {})
        self.assertEqual(report_empty["region_badges"], [])

    def test_question_snapshots_includes_recovered_questions(self) -> None:
        # 차주 시뮬레이션: startup-compare는 우리 6/10 vs 경쟁사 5/10으로 역전(탈환)되어
        # missing_questions에는 없지만 question_snapshots에는 포함되어 재측정 판정 가능해야 함
        me_next = copy.deepcopy(mock_data.MOCK_NEXT_WEEK_OVERVIEWS["ent_example_haetsal"])
        rival_next = copy.deepcopy(mock_data.MOCK_NEXT_WEEK_OVERVIEWS["ent_example_dalbit"])
        matrix = copy.deepcopy(mock_data.MOCK_MATRICES[mock_data.MOCK_CATEGORY_KEY])
        citations = copy.deepcopy(mock_data.MOCK_CITATIONS[mock_data.MOCK_CATEGORY_KEY])

        report = diagnose(me_next, rival_next, matrix, citations)
        missing_slugs = [q["slug"] for q in report["evidence"]["missing_questions"]]
        self.assertNotIn("chicken-franchise-startup-compare", missing_slugs)

        snapshots = report["question_snapshots"]
        self.assertIn("chicken-franchise-startup-compare", snapshots)
        snap = snapshots["chicken-franchise-startup-compare"]
        self.assertEqual(snap["me_mentions"], 6)
        self.assertEqual(snap["me_trials"], 10)
        self.assertEqual(snap["me_rate"], 0.6)
        self.assertEqual(snap["rival_mentions"], 5)
        self.assertEqual(snap["rival_trials"], 10)
        self.assertEqual(snap["rival_rate"], 0.5)
        self.assertTrue(snap["me_in_top10"])

    def test_backward_compatibility_existing_keys_unchanged(self) -> None:
        me = copy.deepcopy(mock_data.MOCK_OVERVIEWS["ent_example_haetsal"])
        rival = copy.deepcopy(mock_data.MOCK_OVERVIEWS["ent_example_dalbit"])
        matrix = copy.deepcopy(mock_data.MOCK_MATRICES[mock_data.MOCK_CATEGORY_KEY])
        citations = copy.deepcopy(mock_data.MOCK_CITATIONS[mock_data.MOCK_CATEGORY_KEY])

        # 기존 4개 인자 호출 그대로 동작
        report = diagnose(me, rival, matrix, citations)
        expected_existing_keys = {
            "me",
            "rival",
            "category",
            "status",
            "headline",
            "omission_types",
            "prescriptions",
            "evidence",
            "partial",
            "is_partial",
            "notices",
        }
        expected_new_keys = {
            "missions",
            "cited_pages",
            "region_badges",
            "defense_info",
            "question_snapshots",
            "methodology_version",
        }
        self.assertTrue(expected_existing_keys.issubset(report.keys()))
        self.assertTrue(expected_new_keys.issubset(report.keys()))
        self.assertEqual(report["methodology_version"], "7.1")
        self.assertEqual(
            set(report["evidence"].keys()),
            {"ranking", "surfaces", "missing_questions", "source_comparison", "regions"},
        )


if __name__ == "__main__":
    unittest.main()
