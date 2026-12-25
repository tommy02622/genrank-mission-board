"""어댑터(app.adapter) 단위 테스트: MockAdapter, LiveAdapter 캐시/ETag/폴백/키 보호."""

from __future__ import annotations

import io
import json
import os
import tempfile
import unittest
import urllib.error
import urllib.parse
from pathlib import Path
from unittest import mock

from app.adapter import (
    DEFAULT_TTL_SECONDS,
    RUNS_TTL_SECONDS,
    GenRankAuthError,
    GenRankNotFoundError,
    GenRankRateLimitError,
    GenRankUnavailableError,
    LiveAdapter,
    MockAdapter,
    get_adapter,
)
from app.mock_data import MOCK_CATEGORY_KEY


class FakeResponse:
    """urllib.request.urlopen 반환 객체를 흉내내는 컨텍스트 매니저."""

    def __init__(
        self,
        payload: dict,
        status: int = 200,
        headers: dict[str, str] | None = None,
    ) -> None:
        self._body = json.dumps(payload, ensure_ascii=False).encode("utf-8")
        self.status = status
        self.headers = headers or {}

    def read(self) -> bytes:
        return self._body

    def getcode(self) -> int:
        return self.status

    def __enter__(self) -> FakeResponse:
        return self

    def __exit__(self, exc_type, exc, tb) -> None:
        return None


def _headers_lower(req) -> dict[str, str]:
    return {k.lower(): v for k, v in req.header_items()}


class TestMockAdapterAndFactory(unittest.TestCase):
    def test_mock_search_partial_and_empty(self) -> None:
        adapter = MockAdapter()

        res_haetsal = adapter.search_entities("햇살")
        self.assertEqual(len(res_haetsal["entities"]), 1)
        self.assertEqual(res_haetsal["entities"][0]["name"], "햇살치킨")

        res_both = adapter.search_entities("치킨")
        # 햇살·달빛 + 추천 경쟁사용 구름·바람 = 4개
        self.assertEqual(len(res_both["entities"]), 4)

        res_alias = adapter.search_entities("Dalbit")
        self.assertEqual(len(res_alias["entities"]), 1)
        self.assertEqual(res_alias["entities"][0]["id"], "ent_example_dalbit")

        self.assertEqual(adapter.search_entities("존재하지않는브랜드"), {"entities": []})
        self.assertEqual(adapter.search_entities("   "), {"entities": []})

    def test_mock_endpoints_and_not_found(self) -> None:
        adapter = MockAdapter()
        ov = adapter.get_overview("ent_example_haetsal")
        self.assertEqual(ov["entity"]["name"], "햇살치킨")

        mat = adapter.get_matrix(MOCK_CATEGORY_KEY, pin_ids=["ent_example_haetsal"])
        pinned = [r["entity_id"] for r in mat["rows"] if r.get("pinned")]
        self.assertEqual(pinned, ["ent_example_haetsal"])

        cit = adapter.get_citations(MOCK_CATEGORY_KEY)
        self.assertIn("types", cit)
        self.assertIn("domains", cit)

        runs = adapter.get_runs()
        self.assertGreaterEqual(len(runs["runs"]), 1)

        with self.assertRaises(GenRankNotFoundError):
            adapter.get_overview("ent_unknown")
        with self.assertRaises(GenRankNotFoundError):
            adapter.get_matrix("unknown-cat")
        with self.assertRaises(GenRankNotFoundError):
            adapter.get_citations("unknown-cat")

    def test_get_adapter_switches_by_env(self) -> None:
        with mock.patch.dict(os.environ, {}, clear=True):
            adapter, mode = get_adapter()
            self.assertIsInstance(adapter, MockAdapter)
            self.assertEqual(mode, "mock")

        with mock.patch.dict(os.environ, {"GENRANK_API_KEY": "grk_dummy_key_for_factory"}, clear=True):
            adapter, mode = get_adapter()
            self.assertIsInstance(adapter, LiveAdapter)
            self.assertEqual(mode, "live")


class TestLiveAdapter(unittest.TestCase):
    SECRET_KEY = "grk_test_secret_key_never_leak_98765"

    def setUp(self) -> None:
        self._tmpdir = tempfile.TemporaryDirectory()
        self.cache_dir = Path(self._tmpdir.name)
        self.clock = [1_700_000_000.0]

    def tearDown(self) -> None:
        self._tmpdir.cleanup()

    def _now(self) -> float:
        return self.clock[0]

    def test_headers_language_pin_and_cache_ttl(self) -> None:
        recorded_requests = []

        def fake_opener(req, timeout=None):
            recorded_requests.append(req)
            parsed = urllib.parse.urlsplit(req.full_url)
            if parsed.path.endswith("/runs"):
                return FakeResponse({"runs": [{"week_start": "2026-12-13", "status": "completed"}]})
            return FakeResponse(
                {"category_key": "cat-a", "surfaces": [], "rows": []},
                headers={"ETag": '"mat-v1"'},
            )

        with mock.patch.dict(os.environ, {"GENRANK_API_KEY": self.SECRET_KEY}, clear=True):
            adapter = LiveAdapter(
                cache_dir=self.cache_dir,
                opener=fake_opener,
                now_fn=self._now,
            )

            # 1) matrix 호출: Authorization, language=ko, repeated pin 확인
            res1 = adapter.get_matrix("cat-a", pin_ids=["ent_2", "ent_1"])
            self.assertEqual(res1["category_key"], "cat-a")
            self.assertEqual(len(recorded_requests), 1)

            req0 = recorded_requests[0]
            hdrs = _headers_lower(req0)
            self.assertEqual(hdrs.get("authorization"), f"Bearer {self.SECRET_KEY}")
            qs = urllib.parse.parse_qs(urllib.parse.urlsplit(req0.full_url).query)
            self.assertEqual(qs.get("language"), ["ko"])
            self.assertEqual(qs.get("pin"), ["ent_1", "ent_2"])

            # 2) TTL(6시간) 내 재호출 -> 캐시 히트(네트워크 호출 없음)
            self.clock[0] += DEFAULT_TTL_SECONDS - 10
            res2 = adapter.get_matrix("cat-a", pin_ids=["ent_1", "ent_2"])
            self.assertEqual(res2["category_key"], "cat-a")
            self.assertEqual(len(recorded_requests), 1)

            # 3) /runs는 TTL 60초 적용 확인
            adapter.get_runs()
            self.assertEqual(len(recorded_requests), 2)
            self.clock[0] += RUNS_TTL_SECONDS - 5
            adapter.get_runs()
            self.assertEqual(len(recorded_requests), 2)
            self.clock[0] += 10
            adapter.get_runs()
            self.assertEqual(len(recorded_requests), 3)

    def test_etag_if_none_match_and_304_revalidation(self) -> None:
        calls = []

        def fake_opener(req, timeout=None):
            calls.append(req)
            if len(calls) == 1:
                return FakeResponse(
                    {"entity": {"id": "ent_1", "name": "가상브랜드"}},
                    headers={"ETag": '"etag-abc-1"'},
                )
            # 두 번째 호출: If-None-Match가 전송되었는지 확인 후 304 반환
            hdrs = _headers_lower(req)
            if hdrs.get("if-none-match") == '"etag-abc-1"':
                raise urllib.error.HTTPError(
                    req.full_url, 304, "Not Modified", {"ETag": '"etag-abc-1"'}, None
                )
            return FakeResponse({"entity": {"id": "ent_1", "name": "unexpected"}})

        with mock.patch.dict(os.environ, {"GENRANK_API_KEY": self.SECRET_KEY}, clear=True):
            adapter = LiveAdapter(
                cache_dir=self.cache_dir,
                opener=fake_opener,
                now_fn=self._now,
            )

            first = adapter.get_overview("ent_1")
            self.assertEqual(first["entity"]["name"], "가상브랜드")
            self.assertEqual(len(calls), 1)

            # TTL 만료 후 재요청 -> If-None-Match 전송, 304 응답으로 캐시 유지
            self.clock[0] += DEFAULT_TTL_SECONDS + 5
            second = adapter.get_overview("ent_1")
            self.assertEqual(second["entity"]["name"], "가상브랜드")
            self.assertNotIn("_stale", second)
            self.assertEqual(len(calls), 2)
            self.assertEqual(_headers_lower(calls[1]).get("if-none-match"), '"etag-abc-1"')

            # 304로 TTL이 갱신되었으므로 바로 재호출 시 네트워크 호출 없음
            third = adapter.get_overview("ent_1")
            self.assertEqual(third["entity"]["name"], "가상브랜드")
            self.assertEqual(len(calls), 2)

    def test_fallback_to_stale_cache_on_429_503_and_network_error(self) -> None:
        mode = ["ok"]

        def fake_opener(req, timeout=None):
            if mode[0] == "ok":
                return FakeResponse({"entity": {"id": "ent_1", "name": "캐시브랜드"}})
            if mode[0] == "429":
                raise urllib.error.HTTPError(
                    req.full_url,
                    429,
                    "Too Many Requests",
                    {"Retry-After": "30"},
                    io.BytesIO(b'{"error":"rate limit","code":"RATE_LIMITED"}'),
                )
            if mode[0] == "503":
                raise urllib.error.HTTPError(
                    req.full_url,
                    503,
                    "Service Unavailable",
                    {},
                    io.BytesIO(b'{"error":"maintenance","code":"UNAVAILABLE"}'),
                )
            raise urllib.error.URLError("temporary dns failure")

        with mock.patch.dict(os.environ, {"GENRANK_API_KEY": self.SECRET_KEY}, clear=True):
            adapter = LiveAdapter(
                cache_dir=self.cache_dir,
                opener=fake_opener,
                now_fn=self._now,
            )
            adapter.get_overview("ent_1")

            for err_mode, expected_reason in [
                ("429", "http_429"),
                ("503", "http_503"),
                ("net", "network_error"),
            ]:
                self.clock[0] += DEFAULT_TTL_SECONDS + 10
                mode[0] = err_mode
                stale_res = adapter.get_overview("ent_1")
                self.assertTrue(stale_res.get("_stale"))
                self.assertEqual(stale_res.get("_stale_reason"), expected_reason)
                self.assertEqual(stale_res["entity"]["name"], "캐시브랜드")

    def test_raises_clear_exceptions_without_cache(self) -> None:
        def opener_429(req, timeout=None):
            raise urllib.error.HTTPError(
                req.full_url,
                429,
                "Too Many Requests",
                {"Retry-After": "15"},
                io.BytesIO(b'{"error":"too many requests","code":"RATE_LIMITED"}'),
            )

        def opener_503(req, timeout=None):
            raise urllib.error.HTTPError(
                req.full_url,
                503,
                "Unavailable",
                {},
                io.BytesIO(b'{"error":"unavailable","code":"UNAVAILABLE"}'),
            )

        def opener_net(req, timeout=None):
            raise urllib.error.URLError("connection refused")

        with mock.patch.dict(os.environ, {"GENRANK_API_KEY": self.SECRET_KEY}, clear=True):
            a429 = LiveAdapter(cache_dir=self.cache_dir, opener=opener_429, now_fn=self._now)
            with self.assertRaises(GenRankRateLimitError) as ctx429:
                a429.get_overview("ent_cold_429")
            self.assertEqual(ctx429.exception.retry_after, "15")

            a503 = LiveAdapter(cache_dir=self.cache_dir, opener=opener_503, now_fn=self._now)
            with self.assertRaises(GenRankUnavailableError):
                a503.get_overview("ent_cold_503")

            anet = LiveAdapter(cache_dir=self.cache_dir, opener=opener_net, now_fn=self._now)
            with self.assertRaises(GenRankUnavailableError):
                anet.get_overview("ent_cold_net")

    def test_api_key_never_exposed_anywhere(self) -> None:
        secret = self.SECRET_KEY

        def opener_ok_then_leaky_error(req, timeout=None):
            if "ent_ok" in req.full_url:
                return FakeResponse({"entity": {"id": "ent_ok", "name": "안전브랜드"}})
            # 업스트림 오류 본문에 키가 우연히 에코되더라도 마스킹되는지 검증
            leaky_body = json.dumps(
                {"error": f"invalid key {secret}", "code": "UNAUTHORIZED"}
            ).encode("utf-8")
            raise urllib.error.HTTPError(
                req.full_url, 401, "Unauthorized", {}, io.BytesIO(leaky_body)
            )

        with mock.patch.dict(os.environ, {"GENRANK_API_KEY": secret}, clear=True):
            adapter = LiveAdapter(
                cache_dir=self.cache_dir,
                opener=opener_ok_then_leaky_error,
                now_fn=self._now,
            )

            # 1) repr에 키 미노출
            self.assertNotIn(secret, repr(adapter))

            # 2) 캐시 파일 및 응답에 키 미노출
            res = adapter.get_overview("ent_ok")
            self.assertNotIn(secret, json.dumps(res, ensure_ascii=False))
            cache_files = list(self.cache_dir.glob("*.json"))
            self.assertGreaterEqual(len(cache_files), 1)
            for cf in cache_files:
                self.assertNotIn(secret, cf.read_text(encoding="utf-8"))

            # 3) 예외 메시지에 키 미노출
            with self.assertRaises(GenRankAuthError) as ctx:
                adapter.get_overview("ent_bad")
            self.assertNotIn(secret, str(ctx.exception))
            self.assertNotIn(secret, ctx.exception.message)

    def test_citations_urls_param_and_category_questions_cache_and_errors(self) -> None:
        recorded_requests = []
        mode = ["ok"]

        def fake_opener(req, timeout=None):
            recorded_requests.append(req)
            parsed = urllib.parse.urlsplit(req.full_url)
            if mode[0] == "503":
                raise urllib.error.HTTPError(
                    req.full_url,
                    503,
                    "Unavailable",
                    {},
                    io.BytesIO(b'{"error":"down","code":"UNAVAILABLE"}'),
                )
            if parsed.path.endswith("/citations"):
                return FakeResponse(
                    {
                        "answers": [],
                        "types": [],
                        "domains": [
                            {
                                "domain": "place.example",
                                "type": "directory",
                                "responses": 10,
                                "urls": [{"url": "https://place.example/a", "title": "A", "responses": 5}],
                            }
                        ],
                    }
                )
            if parsed.path.endswith("/questions"):
                return FakeResponse(
                    {
                        "questions": [
                            {"id": "q1", "slug": "q-compare", "text": "비교 질문", "intent": "compare"}
                        ]
                    }
                )
            return FakeResponse({})

        with mock.patch.dict(os.environ, {"GENRANK_API_KEY": self.SECRET_KEY}, clear=True):
            adapter = LiveAdapter(
                cache_dir=self.cache_dir,
                opener=fake_opener,
                now_fn=self._now,
            )

            # 1) get_citations(..., urls=3) -> 쿼리스트링에 urls=3, language=ko 포함
            cit = adapter.get_citations("cat-a", urls=3)
            self.assertEqual(len(cit["domains"]), 1)
            qs0 = urllib.parse.parse_qs(urllib.parse.urlsplit(recorded_requests[0].full_url).query)
            self.assertEqual(qs0.get("urls"), ["3"])
            self.assertEqual(qs0.get("language"), ["ko"])

            # 2) get_citations(..., urls=None) -> 쿼리스트링에 urls 생략
            adapter.get_citations("cat-a", urls=None)
            qs1 = urllib.parse.parse_qs(urllib.parse.urlsplit(recorded_requests[1].full_url).query)
            self.assertNotIn("urls", qs1)

            # 3) get_category_questions -> /categories/{key}/questions?language=ko&limit=50 및 6시간 캐시
            q_res = adapter.get_category_questions("cat-a", limit=50)
            self.assertEqual(q_res["questions"][0]["intent"], "compare")
            req_q = recorded_requests[2]
            parsed_q = urllib.parse.urlsplit(req_q.full_url)
            self.assertTrue(parsed_q.path.endswith("/categories/cat-a/questions"))
            qs_q = urllib.parse.parse_qs(parsed_q.query)
            self.assertEqual(qs_q.get("language"), ["ko"])
            self.assertEqual(qs_q.get("limit"), ["50"])

            # TTL 내 재호출 -> 네트워크 요청 증가 없음
            self.clock[0] += DEFAULT_TTL_SECONDS - 10
            q_cached = adapter.get_category_questions("cat-a", limit=50)
            self.assertEqual(q_cached["questions"][0]["slug"], "q-compare")
            self.assertEqual(len(recorded_requests), 3)

            # TTL 만료 + 503 -> stale 캐시 폴백
            self.clock[0] += 20
            mode[0] = "503"
            q_stale = adapter.get_category_questions("cat-a", limit=50)
            self.assertTrue(q_stale.get("_stale"))
            self.assertEqual(q_stale.get("_stale_reason"), "http_503")

            # 캐시 없는 카테고리의 503 -> GenRankUnavailableError
            with self.assertRaises(GenRankUnavailableError):
                adapter.get_category_questions("cat-cold", limit=50)


class TestMockMissionAdapterExtensions(unittest.TestCase):
    def test_mock_citations_urls_and_category_questions(self) -> None:
        adapter = MockAdapter()

        # 기본 urls=3: mock 도메인당 2개 URL 보존
        cit_default = adapter.get_citations(MOCK_CATEGORY_KEY)
        self.assertGreaterEqual(len(cit_default["domains"]), 5)
        for dom in cit_default["domains"]:
            self.assertEqual(len(dom["urls"]), 2)

        # urls=1 지정 시 도메인당 1개로 제한
        cit_one = adapter.get_citations(MOCK_CATEGORY_KEY, urls=1)
        for dom in cit_one["domains"]:
            self.assertEqual(len(dom["urls"]), 1)

        # get_category_questions
        cat_qs = adapter.get_category_questions(MOCK_CATEGORY_KEY)
        self.assertEqual(len(cat_qs["questions"]), 6)
        self.assertTrue(all(q.get("intent") for q in cat_qs["questions"]))

        cat_qs_limited = adapter.get_category_questions(MOCK_CATEGORY_KEY, limit=2)
        self.assertEqual(len(cat_qs_limited["questions"]), 2)

        unknown_qs = adapter.get_category_questions("unknown-category")
        self.assertEqual(unknown_qs, {"questions": []})


if __name__ == "__main__":
    unittest.main()
