"""웹 서버(app.server) HTTP API 통합 테스트.

- /api/diagnose 신규 미션 보드 키 응답 검증
- simulate_next=1의 mock 전용 동작 및 live 모드 무시 검증
- category_questions 실패 시 partial 기록 및 200 정상 응답(graceful degradation) 검증
"""

from __future__ import annotations

import copy
import json
import threading
import unittest
import urllib.error
import urllib.parse
import urllib.request
from typing import Any

from app import mock_data
from app.adapter import (
    GenRankAuthError,
    GenRankNotFoundError,
    GenRankUnavailableError,
    MockAdapter,
)
from app.server import DiagnosisHTTPServer, create_server


class _BaseServerTestCase(unittest.TestCase):
    def _start_server(
        self,
        adapter: Any,
        mode: str,
    ) -> tuple[DiagnosisHTTPServer, threading.Thread, str]:
        server = create_server(host="127.0.0.1", port=0, adapter=adapter, mode=mode)
        thread = threading.Thread(target=server.serve_forever, daemon=True)
        thread.start()
        host, port = server.server_address[:2]
        base_url = f"http://{host}:{port}"
        self.addCleanup(self._stop_server, server, thread)
        return server, thread, base_url

    @staticmethod
    def _stop_server(server: DiagnosisHTTPServer, thread: threading.Thread) -> None:
        server.shutdown()
        server.server_close()
        thread.join(timeout=2.0)

    @staticmethod
    def _get_json(url: str) -> tuple[int, dict[str, Any]]:
        try:
            with urllib.request.urlopen(url, timeout=5.0) as resp:
                return int(resp.status), json.loads(resp.read().decode("utf-8"))
        except urllib.error.HTTPError as exc:
            body = exc.read().decode("utf-8")
            return int(exc.code), json.loads(body)


class _SpyLiveLikeAdapter(MockAdapter):
    """live 모드 서버 테스트용 스파이 어댑터(외부 네트워크 미사용)."""

    mode = "live"

    def __init__(self) -> None:
        self.calls: list[tuple[str, dict[str, Any]]] = []
        self.fail_category_questions: Exception | None = None

    def get_overview(self, entity_id: str, region_id: str | None = None) -> dict[str, Any]:
        self.calls.append(("get_overview", {"entity_id": entity_id}))
        return super().get_overview(entity_id, region_id=region_id)

    def get_citations(
        self,
        category_key: str,
        week: str | None = None,
        limit: int = 20,
        urls: int | None = 3,
    ) -> dict[str, Any]:
        self.calls.append(
            ("get_citations", {"category_key": category_key, "limit": limit, "urls": urls})
        )
        return super().get_citations(category_key, week=week, limit=limit, urls=urls)

    def get_category_questions(
        self,
        category_key: str,
        limit: int = 50,
    ) -> dict[str, Any]:
        self.calls.append(
            ("get_category_questions", {"category_key": category_key, "limit": limit})
        )
        if self.fail_category_questions is not None:
            raise self.fail_category_questions
        return super().get_category_questions(category_key, limit=limit)


class TestMissionBoardServer(_BaseServerTestCase):
    def test_diagnose_includes_mission_board_keys_in_mock_mode(self) -> None:
        _, _, base_url = self._start_server(MockAdapter(), mode="mock")

        status, body = self._get_json(
            f"{base_url}/api/diagnose?me=ent_example_haetsal&rival=ent_example_dalbit"
        )
        self.assertEqual(status, 200)
        self.assertEqual(body["mode"], "mock")
        self.assertEqual(body["week_start"], mock_data.MOCK_WEEK_START)
        self.assertFalse(body["simulated_next_week"])
        self.assertEqual(body["source"], "출처: GenRank.com")

        diag = body["diagnosis"]
        for key in (
            "missions",
            "cited_pages",
            "region_badges",
            "defense_info",
            "question_snapshots",
            "methodology_version",
        ):
            self.assertIn(key, diag)

        self.assertEqual(len(diag["missions"]), 5)
        self.assertGreaterEqual(len(diag["cited_pages"]), 1)
        self.assertGreaterEqual(len(diag["region_badges"]), 1)
        self.assertEqual(diag["methodology_version"], "7.1")
        self.assertIn("chicken-franchise-startup-compare", diag["question_snapshots"])
        self.assertFalse(diag["is_partial"])

    def test_simulate_next_works_only_in_mock_mode_and_ignored_in_live(self) -> None:
        # 1) mock 모드: simulate_next=1 활성화 -> 2026-12-20 차주 시나리오 반환
        _, _, mock_url = self._start_server(MockAdapter(), mode="mock")
        status, mock_body = self._get_json(
            f"{mock_url}/api/diagnose?me=ent_example_haetsal&rival=ent_example_dalbit&simulate_next=1"
        )
        self.assertEqual(status, 200)
        self.assertTrue(mock_body["simulated_next_week"])
        self.assertEqual(mock_body["week_start"], mock_data.MOCK_NEXT_WEEK_START)
        self.assertEqual(mock_body["run_status"], "completed")

        snaps = mock_body["diagnosis"]["question_snapshots"]
        # 탈환 시나리오: startup-compare 0/10 -> 6/10 (경쟁사 7/10 -> 5/10)
        self.assertEqual(snaps["chicken-franchise-startup-compare"]["me_mentions"], 6)
        self.assertEqual(snaps["chicken-franchise-startup-compare"]["rival_mentions"], 5)
        # 추격 시나리오: taste-price-compare 1/10 -> 3/10
        self.assertEqual(snaps["chicken-franchise-taste-price-compare"]["me_mentions"], 3)
        # 제자리 시나리오: oven-vs-fried 0/10 -> 0/10
        self.assertEqual(snaps["chicken-franchise-oven-vs-fried"]["me_mentions"], 0)

        # 2) live 모드: simulate_next=1 무시 -> 실 어댑터 데이터 + simulated_next_week=False
        spy = _SpyLiveLikeAdapter()
        _, _, live_url = self._start_server(spy, mode="live")
        status_live, live_body = self._get_json(
            f"{live_url}/api/diagnose?me=ent_example_haetsal&rival=ent_example_dalbit&simulate_next=1"
        )
        self.assertEqual(status_live, 200)
        self.assertEqual(live_body["mode"], "live")
        self.assertFalse(live_body["simulated_next_week"])
        self.assertEqual(live_body["week_start"], mock_data.MOCK_WEEK_START)
        self.assertEqual(
            live_body["diagnosis"]["question_snapshots"]["chicken-franchise-startup-compare"]["me_mentions"],
            0,
        )

        # get_citations에 urls=3이 전달되고 get_category_questions가 호출됨을 확인
        cit_calls = [args for name, args in spy.calls if name == "get_citations"]
        self.assertEqual(len(cit_calls), 1)
        self.assertEqual(cit_calls[0]["urls"], 3)
        cq_calls = [args for name, args in spy.calls if name == "get_category_questions"]
        self.assertEqual(len(cq_calls), 1)

    def test_category_questions_failure_records_partial_and_returns_200(self) -> None:
        spy = _SpyLiveLikeAdapter()
        spy.fail_category_questions = GenRankUnavailableError("temporary upstream error")
        _, _, base_url = self._start_server(spy, mode="live")

        status, body = self._get_json(
            f"{base_url}/api/diagnose?me=ent_example_haetsal&rival=ent_example_dalbit"
        )
        self.assertEqual(status, 200)
        diag = body["diagnosis"]
        self.assertTrue(diag["is_partial"])
        self.assertIn("category_questions_fetch_failed", diag["partial"])
        self.assertEqual(len(diag["missions"]), 5)

    def test_category_questions_auth_error_not_swallowed(self) -> None:
        spy = _SpyLiveLikeAdapter()
        spy.fail_category_questions = GenRankAuthError("invalid api key")
        _, _, base_url = self._start_server(spy, mode="live")

        status, body = self._get_json(
            f"{base_url}/api/diagnose?me=ent_example_haetsal&rival=ent_example_dalbit"
        )
        self.assertEqual(status, 401)
        self.assertEqual(body["code"], "UNAUTHORIZED")

    def test_mock_suggested_rivals_are_diagnosable(self) -> None:
        # 회귀: 방어 모드 추천 경쟁사(구름치킨)를 클릭하면 overview가 없어 404였다.
        # co_mentions에 등장하는 모든 mock 브랜드는 진단 가능해야 한다.
        _, _, base_url = self._start_server(MockAdapter(), mode="mock")
        co_ids = {
            c["id"]
            for ov in mock_data.MOCK_OVERVIEWS.values()
            for c in ov.get("co_mentions", [])
        }
        self.assertIn("ent_example_gureum", co_ids)
        for rival_id in sorted(co_ids - {"ent_example_dalbit"}):
            status, body = self._get_json(
                f"{base_url}/api/diagnose?me=ent_example_dalbit&rival={rival_id}"
            )
            self.assertEqual(status, 200, rival_id)
            self.assertIn("missions", body["diagnosis"])


class _SlugAndNameLiveLikeAdapter(MockAdapter):
    """이름→slug 자동 해석 검증용 스파이 어댑터(외부 네트워크 미사용).

    실제 USAGE_LOG 시나리오(교촌치킨 vs BBQ -> bbq) 및 모호한 검색 결과를 재현한다.
    """

    mode = "live"

    def __init__(
        self,
        *,
        search_overrides: dict[str, list[dict[str, Any]]] | None = None,
        fail_search_error: Exception | None = None,
    ) -> None:
        self.calls: list[tuple[str, dict[str, Any]]] = []
        self.search_overrides = search_overrides or {}
        self.fail_search_error = fail_search_error

        kyochon_ov = copy.deepcopy(mock_data.MOCK_OVERVIEWS["ent_example_haetsal"])
        kyochon_ov["entity"].update(
            {
                "id": "교촌치킨",
                "slug": "교촌치킨",
                "name": "교촌치킨",
                "aliases": ["교촌", "Kyochon"],
            }
        )
        bbq_ov = copy.deepcopy(mock_data.MOCK_OVERVIEWS["ent_example_dalbit"])
        bbq_ov["entity"].update(
            {
                "id": "bbq",
                "slug": "bbq",
                "name": "BBQ",
                "aliases": ["비비큐", "BBQ치킨"],
            }
        )
        self._overviews: dict[str, dict[str, Any]] = {
            "교촌치킨": kyochon_ov,
            "bbq": bbq_ov,
        }
        self._entities: list[dict[str, Any]] = [
            {
                "id": "bbq-chicken",
                "slug": "bbq-chicken",
                "name": "BBQ치킨",
                "aliases": ["비비큐치킨"],
                "match": {"kind": "name", "score": 0.99},
            },
            {
                "id": "bbq",
                "slug": "bbq",
                "name": "BBQ",
                "aliases": ["비비큐"],
                "match": {"kind": "exact", "score": 1.0},
            },
            {
                "id": "교촌치킨",
                "slug": "교촌치킨",
                "name": "교촌치킨",
                "aliases": ["교촌", "Kyochon"],
                "match": {"kind": "exact", "score": 1.0},
            },
        ]

    def search_entities(
        self,
        q: str,
        limit: int = 10,
        region_id: str | None = None,
    ) -> dict[str, Any]:
        self.calls.append(("search_entities", {"q": q, "limit": limit}))
        if self.fail_search_error is not None:
            raise self.fail_search_error
        if q in self.search_overrides:
            return {"entities": copy.deepcopy(self.search_overrides[q])[:limit]}
        query = (q or "").strip().lower()
        if not query:
            return {"entities": []}
        matched = []
        for ent in self._entities:
            name = str(ent.get("name", "")).lower()
            slug = str(ent.get("slug", "")).lower()
            aliases = [str(a).lower() for a in ent.get("aliases", [])]
            if query in name or query in slug or any(query in a for a in aliases):
                matched.append(copy.deepcopy(ent))
        return {"entities": matched[:limit]}

    def get_overview(
        self,
        entity_id: str,
        region_id: str | None = None,
    ) -> dict[str, Any]:
        self.calls.append(("get_overview", {"entity_id": entity_id}))
        ov = self._overviews.get(entity_id)
        if ov is None:
            raise GenRankNotFoundError(
                f"브랜드({entity_id})를 찾을 수 없습니다."
            )
        return copy.deepcopy(ov)

    def get_matrix(
        self,
        category_key: str,
        pin_ids: list[str] | None = None,
        limit: int = 20,
    ) -> dict[str, Any]:
        self.calls.append(
            ("get_matrix", {"category_key": category_key, "pin_ids": list(pin_ids or [])})
        )
        return super().get_matrix(category_key, pin_ids=pin_ids, limit=limit)


class TestDiagnoseNameResolution(_BaseServerTestCase):
    def test_uppercase_brand_name_bbq_resolves_to_slug_and_succeeds(self) -> None:
        spy = _SlugAndNameLiveLikeAdapter()
        _, _, base_url = self._start_server(spy, mode="live")

        qs = urllib.parse.urlencode({"me": "교촌치킨", "rival": "BBQ"})
        status, body = self._get_json(f"{base_url}/api/diagnose?{qs}")
        self.assertEqual(status, 200)
        self.assertEqual(body["diagnosis"]["me"]["name"], "교촌치킨")
        self.assertEqual(body["diagnosis"]["rival"]["name"], "BBQ")
        self.assertEqual(body["diagnosis"]["rival"]["slug"], "bbq")

        # 해석된 경쟁사 입력 메타데이터 기록 확인 (직접 성공한 me는 제외)
        self.assertIn("resolved_inputs", body)
        self.assertNotIn("me", body["resolved_inputs"])
        self.assertEqual(body["resolved_inputs"]["rival"]["input"], "BBQ")
        self.assertEqual(body["resolved_inputs"]["rival"]["resolved_id"], "bbq")
        self.assertEqual(body["resolved_inputs"]["rival"]["slug"], "bbq")
        self.assertEqual(body["resolved_inputs"]["rival"]["name"], "BBQ")
        self.assertEqual(body["resolved_inputs"]["rival"]["matched_by"], "name")

        # 직접 성공한 교촌치킨은 search_entities를 호출하지 않고, BBQ만 검색 폴백
        search_calls = [args["q"] for name, args in spy.calls if name == "search_entities"]
        self.assertEqual(search_calls, ["BBQ"])

        # get_matrix에 해석된 slug가 pin_ids로 전달됨
        matrix_calls = [args for name, args in spy.calls if name == "get_matrix"]
        self.assertEqual(len(matrix_calls), 1)
        self.assertEqual(matrix_calls[0]["pin_ids"], ["교촌치킨", "bbq"])

    def test_slug_input_preserves_existing_behavior_without_search(self) -> None:
        spy = _SlugAndNameLiveLikeAdapter()
        _, _, base_url = self._start_server(spy, mode="live")

        qs = urllib.parse.urlencode({"me": "교촌치킨", "rival": "bbq"})
        status, body = self._get_json(f"{base_url}/api/diagnose?{qs}")
        self.assertEqual(status, 200)
        self.assertEqual(body["diagnosis"]["rival"]["slug"], "bbq")
        self.assertNotIn("resolved_inputs", body)

        search_calls = [args for name, args in spy.calls if name == "search_entities"]
        self.assertEqual(search_calls, [])

    def test_korean_brand_names_and_whitespace_normalization_succeed_in_mock_mode(self) -> None:
        _, _, base_url = self._start_server(MockAdapter(), mode="mock")

        qs = urllib.parse.urlencode({"me": "햇살치킨", "rival": "달빛치킨"})
        status, body = self._get_json(f"{base_url}/api/diagnose?{qs}")
        self.assertEqual(status, 200)
        self.assertEqual(body["diagnosis"]["me"]["id"], "ent_example_haetsal")
        self.assertEqual(body["diagnosis"]["rival"]["id"], "ent_example_dalbit")
        self.assertEqual(body["resolved_inputs"]["me"]["input"], "햇살치킨")
        self.assertEqual(body["resolved_inputs"]["me"]["resolved_id"], "ent_example_haetsal")
        self.assertEqual(body["resolved_inputs"]["me"]["matched_by"], "name")
        self.assertEqual(body["resolved_inputs"]["rival"]["input"], "달빛치킨")
        self.assertEqual(body["resolved_inputs"]["rival"]["resolved_id"], "ent_example_dalbit")

        # 공백 변형 및 영문 별칭 대소문자/공백 정규화
        qs_ws = urllib.parse.urlencode({"me": "햇살  치킨", "rival": "dalbit   chicken"})
        status_ws, body_ws = self._get_json(f"{base_url}/api/diagnose?{qs_ws}")
        self.assertEqual(status_ws, 200)
        self.assertEqual(body_ws["diagnosis"]["me"]["id"], "ent_example_haetsal")
        self.assertEqual(body_ws["diagnosis"]["rival"]["id"], "ent_example_dalbit")
        self.assertEqual(body_ws["resolved_inputs"]["me"]["matched_by"], "compact")
        self.assertEqual(body_ws["resolved_inputs"]["rival"]["matched_by"], "alias")

        # mock 모드 simulate_next=1 도 한글 브랜드명으로 정상 동작
        qs_sim = urllib.parse.urlencode(
            {"me": "햇살치킨", "rival": "달빛치킨", "simulate_next": "1"}
        )
        status_sim, body_sim = self._get_json(f"{base_url}/api/diagnose?{qs_sim}")
        self.assertEqual(status_sim, 200)
        self.assertTrue(body_sim["simulated_next_week"])
        self.assertEqual(body_sim["week_start"], mock_data.MOCK_NEXT_WEEK_START)

    def test_unknown_brand_name_returns_clear_not_found(self) -> None:
        _, _, base_url = self._start_server(MockAdapter(), mode="mock")

        qs = urllib.parse.urlencode({"me": "햇살치킨", "rival": "존재하지않는브랜드XYZ"})
        status, body = self._get_json(f"{base_url}/api/diagnose?{qs}")
        self.assertEqual(status, 404)
        self.assertEqual(body["code"], "NOT_FOUND")
        self.assertIn("존재하지않는브랜드XYZ", body["error"])

        # 정확 일치 없이 부분 후보 1건만 있어도 임의로 진단하지 않고 NOT_FOUND + 후보 안내
        qs_partial = urllib.parse.urlencode({"me": "ent_example_dalbit", "rival": "햇살"})
        status_p, body_p = self._get_json(f"{base_url}/api/diagnose?{qs_partial}")
        self.assertEqual(status_p, 404)
        self.assertEqual(body_p["code"], "NOT_FOUND")
        self.assertEqual(len(body_p.get("candidates", [])), 1)
        self.assertEqual(body_p["candidates"][0]["name"], "햇살치킨")

    def test_ambiguous_brand_name_returns_clear_error_with_candidates(self) -> None:
        # 1) 정확 일치 없이 여러 부분 후보 반환 (MockAdapter의 "치킨" -> 4개 브랜드)
        _, _, mock_url = self._start_server(MockAdapter(), mode="mock")
        qs_multi = urllib.parse.urlencode({"me": "ent_example_haetsal", "rival": "치킨"})
        status, body = self._get_json(f"{mock_url}/api/diagnose?{qs_multi}")
        self.assertEqual(status, 400)
        self.assertEqual(body["code"], "AMBIGUOUS_ENTITY")
        self.assertEqual(body["role"], "rival")
        self.assertEqual(body["input"], "치킨")
        self.assertGreaterEqual(len(body.get("candidates", [])), 2)

        # 2) 동일 이름 정확 일치 후보가 2건 이상일 때도 첫 결과를 임의 선택하지 않고 에러 반환
        ambiguous_spy = _SlugAndNameLiveLikeAdapter(
            search_overrides={
                "BBQ": [
                    {"id": "bbq-chicken", "slug": "bbq-chicken", "name": "BBQ"},
                    {"id": "bbq-house", "slug": "bbq-house", "name": "BBQ"},
                ]
            }
        )
        _, _, live_url = self._start_server(ambiguous_spy, mode="live")
        qs_dup = urllib.parse.urlencode({"me": "교촌치킨", "rival": "BBQ"})
        status_dup, body_dup = self._get_json(f"{live_url}/api/diagnose?{qs_dup}")
        self.assertEqual(status_dup, 400)
        self.assertEqual(body_dup["code"], "AMBIGUOUS_ENTITY")
        self.assertEqual(
            {c["slug"] for c in body_dup.get("candidates", [])},
            {"bbq-chicken", "bbq-house"},
        )

    def test_same_entity_after_resolution_returns_same_entity_error(self) -> None:
        spy = _SlugAndNameLiveLikeAdapter()
        _, _, base_url = self._start_server(spy, mode="live")

        qs = urllib.parse.urlencode({"me": "BBQ", "rival": "bbq"})
        status, body = self._get_json(f"{base_url}/api/diagnose?{qs}")
        self.assertEqual(status, 400)
        self.assertEqual(body["code"], "SAME_ENTITY")

    def test_id_to_slug_overview_fallback_and_auth_error_propagation(self) -> None:
        # id가 overview에서 404일 때 slug로 폴백 조회
        slug_fallback_spy = _SlugAndNameLiveLikeAdapter(
            search_overrides={
                "BBQ": [
                    {"id": "ent_uuid_bbq_not_overview_key", "slug": "bbq", "name": "BBQ"}
                ]
            }
        )
        _, _, live_url = self._start_server(slug_fallback_spy, mode="live")
        qs = urllib.parse.urlencode({"me": "교촌치킨", "rival": "BBQ"})
        status, body = self._get_json(f"{live_url}/api/diagnose?{qs}")
        self.assertEqual(status, 200)
        self.assertEqual(body["resolved_inputs"]["rival"]["resolved_id"], "bbq")

        # 검색 폴백 중 인증 오류는 삼키지 않고 401 반환
        auth_spy = _SlugAndNameLiveLikeAdapter(
            fail_search_error=GenRankAuthError("invalid api key")
        )
        _, _, auth_url = self._start_server(auth_spy, mode="live")
        status_auth, body_auth = self._get_json(f"{auth_url}/api/diagnose?{qs}")
        self.assertEqual(status_auth, 401)
        self.assertEqual(body_auth["code"], "UNAUTHORIZED")


class HealthzTestCase(_BaseServerTestCase):
    def test_healthz_ok_without_external_calls(self) -> None:
        _, _, base_url = self._start_server(MockAdapter(), mode="mock")
        status, body = self._get_json(f"{base_url}/healthz")
        self.assertEqual(status, 200)
        self.assertEqual(body, {"status": "ok", "mode": "mock"})


if __name__ == "__main__":
    unittest.main()
