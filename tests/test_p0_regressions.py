"""적대적 검수 P0-1 ~ P0-9 수정 사항 회귀 테스트 모음.

실제 외부 API나 네트워크를 호출하지 않고 가짜 어댑터·소켓·opener를 주입해 검증합니다.
"""

from __future__ import annotations

import copy
import io
import json
import shutil
import socket
import ssl
import subprocess
import threading
import unittest
import urllib.error
import urllib.request
from pathlib import Path
from typing import Any
from unittest import mock

from app.adapter import MockAdapter
from app.diagnosis import diagnose
from app.llm import (
    LLMClient,
    LLMRateLimiter,
    LLMUpstreamError,
    SourceFetchBlockedError,
    _build_pinned_source_opener,
    analyze_with_llm,
    build_evidence_pack,
    detect_causal_claims,
    detect_unverified_numbers,
    extract_client_ip,
    fetch_source_page,
    get_trust_proxy_hops,
    resolve_llm_config,
    validate_public_http_url,
)
from app.server import DiagnosisHTTPServer, create_server

PROJECT_ROOT = Path(__file__).resolve().parent.parent


class _FakeHTTPResponse:
    def __init__(self, body_bytes: bytes, status: int = 200, headers: dict[str, str] | None = None) -> None:
        self._buf = io.BytesIO(body_bytes)
        self.status = status
        self.headers = headers or {"Content-Type": "application/json"}

    def read(self, amt: int = -1) -> bytes:
        return self._buf.read(amt)

    def __enter__(self) -> _FakeHTTPResponse:
        return self

    def __exit__(self, exc_type: Any, exc: Any, tb: Any) -> None:
        return None


def _chat_completion_bytes(content_obj: Any) -> bytes:
    content_str = (
        content_obj
        if isinstance(content_obj, str)
        else json.dumps(content_obj, ensure_ascii=False)
    )
    payload = {
        "id": "chatcmpl-p0-test",
        "object": "chat.completion",
        "choices": [
            {
                "index": 0,
                "message": {"role": "assistant", "content": content_str},
                "finish_reason": "stop",
            }
        ],
    }
    return json.dumps(payload, ensure_ascii=False).encode("utf-8")


def _build_mock_diagnosis() -> dict[str, Any]:
    adapter = MockAdapter()
    return diagnose(
        me_overview=adapter.get_overview("ent_example_haetsal"),
        rival_overview=adapter.get_overview("ent_example_dalbit"),
        matrix=adapter.get_matrix(
            "food-franchise-chicken",
            pin_ids=["ent_example_haetsal", "ent_example_dalbit"],
        ),
        citations=adapter.get_citations("food-franchise-chicken", urls=3),
        category_key="food-franchise-chicken",
        category_questions=adapter.get_category_questions("food-franchise-chicken"),
    )


class _FakeStreamSocket:
    """HTTP/HTTPS 고정 IP 소켓 연결 단위 테스트용 가짜 소켓."""

    def __init__(self, raw_response: bytes, connect_log: list[tuple[str, int]], sent_log: list[bytes]) -> None:
        self._raw_response = raw_response
        self._connect_log = connect_log
        self._sent_log = sent_log
        self._timeout: float | None = None
        self._closed = False

    def settimeout(self, timeout: float | None) -> None:
        self._timeout = timeout

    def connect(self, addr: tuple[str, int]) -> None:
        self._connect_log.append(addr)

    def sendall(self, data: bytes) -> None:
        self._sent_log.append(bytes(data))

    def makefile(self, mode: str = "rb", buffering: int = -1) -> io.BytesIO:
        return io.BytesIO(self._raw_response)

    def close(self) -> None:
        self._closed = True


class TestP01LiveLandingExperience(unittest.TestCase):
    """P0-1: 라이브 첫 화면 실존 브랜드 빠른 체험 및 placeholder."""

    def _start_server(self, mode: str) -> tuple[DiagnosisHTTPServer, threading.Thread, str]:
        adapter = MockAdapter()
        server = create_server(host="127.0.0.1", port=0, adapter=adapter, mode=mode)
        thread = threading.Thread(target=server.serve_forever, daemon=True)
        thread.start()
        host, port = server.server_address[:2]
        self.addCleanup(lambda: (server.shutdown(), server.server_close(), thread.join(timeout=2.0)))
        return server, thread, f"http://{host}:{port}"

    def test_p0_1_live_status_provides_real_brand_pairs_and_mock_preserved(self) -> None:
        _, _, live_url = self._start_server(mode="live")
        with urllib.request.urlopen(f"{live_url}/api/status", timeout=5.0) as resp:
            live_status = json.loads(resp.read().decode("utf-8"))

        self.assertEqual(live_status["mode"], "live")
        self.assertNotIn("example_pair", live_status)
        pairs = live_status.get("live_example_pairs")
        self.assertIsInstance(pairs, list)
        self.assertGreaterEqual(len(pairs), 2)
        pair_labels = [p["label"] for p in pairs]
        self.assertIn("교촌치킨 vs BBQ", pair_labels)
        for p in pairs:
            self.assertNotIn("햇살치킨", p["label"])
            self.assertNotIn("달빛치킨", p["label"])

        # mock 모드 기존 example_pair 유지
        _, _, mock_url = self._start_server(mode="mock")
        with urllib.request.urlopen(f"{mock_url}/api/status", timeout=5.0) as resp:
            mock_status = json.loads(resp.read().decode("utf-8"))
        self.assertEqual(mock_status["mode"], "mock")
        self.assertEqual(mock_status["example_pair"]["me"]["name"], "햇살치킨")
        self.assertEqual(mock_status["example_pair"]["rival"]["name"], "달빛치킨")

    def test_p0_1_html_and_js_have_real_placeholders_and_live_quick_box(self) -> None:
        html = (PROJECT_ROOT / "static" / "index.html").read_text(encoding="utf-8")
        js = (PROJECT_ROOT / "static" / "app.js").read_text(encoding="utf-8")

        self.assertIn('id="live-quick-box"', html)
        self.assertIn('data-live-me="교촌치킨"', html)
        self.assertIn('data-live-rival="BBQ"', html)
        self.assertIn('placeholder="예: 교촌치킨"', html)
        self.assertIn('placeholder="예: BBQ"', html)
        self.assertNotIn('placeholder="예: 햇살치킨"', html)
        self.assertNotIn('placeholder="예: 달빛치킨"', html)

        # mock/live 모드별 placeholder 전환 로직 확인
        self.assertIn('el.inputMe.placeholder = "예: 교촌치킨"', js)
        self.assertIn('el.inputRival.placeholder = "예: BBQ"', js)
        self.assertIn('el.inputMe.placeholder = "예: 햇살치킨"', js)
        self.assertIn("renderLiveQuickBox()", js)


class TestP02TrustProxyAndXffAntiSpoofing(unittest.TestCase):
    """P0-2: Railway 리버스 프록시 IP 분리 및 XFF 선두 스푸핑 방어."""

    def test_p0_2_xff_right_to_left_blocks_client_spoofing(self) -> None:
        # 공격자가 선두에 임의 IP를 위조해도 프록시가 뒤에 붙인 실제 클라이언트 IP가 선택됨
        self.assertEqual(
            extract_client_ip(
                "10.0.0.2",
                {"X-Forwarded-For": "1.2.3.4, 203.0.113.55"},
                trust_proxy=True,
                trust_proxy_hops=1,
            ),
            "203.0.113.55",
        )
        # 프록시 뒤에 내부망 홉(10.0.0.1)이 추가돼도 선두 위조 IP(1.2.3.4)는 무시되고 실제 외부 IP가 선택됨
        self.assertEqual(
            extract_client_ip(
                "10.0.0.2",
                {"X-Forwarded-For": "1.2.3.4, 203.0.113.55, 10.0.0.1"},
                trust_proxy=True,
                trust_proxy_hops=1,
            ),
            "203.0.113.55",
        )
        # 신뢰 프록시 2홉 설정 시 오른쪽에서 2번째 IP 선택
        self.assertEqual(
            extract_client_ip(
                "10.0.0.2",
                {"X-Forwarded-For": "9.9.9.9, 198.51.100.7, 203.0.113.2"},
                trust_proxy=True,
                trust_proxy_hops=2,
            ),
            "198.51.100.7",
        )
        # 선두에 쓰레기 문자열이 섞여도 오른쪽 유효 IP 체인에서 추출
        self.assertEqual(
            extract_client_ip(
                "10.0.0.2",
                {"X-Forwarded-For": "spoofed-junk, 203.0.113.77"},
                trust_proxy=True,
                trust_proxy_hops=1,
            ),
            "203.0.113.77",
        )
        self.assertEqual(get_trust_proxy_hops(env={}), 1)
        self.assertEqual(get_trust_proxy_hops(env={"TRUST_PROXY_HOPS": "2"}), 2)
        self.assertEqual(get_trust_proxy_hops(env={"TRUST_PROXY_HOPS": "0"}), 1)

    def test_p0_2_server_rate_limit_blocks_xff_spoofing_and_separates_real_users(self) -> None:
        def fake_opener(req: urllib.request.Request, timeout: float = 30.0) -> _FakeHTTPResponse:
            return _FakeHTTPResponse(
                _chat_completion_bytes(
                    {
                        "executive_summary": "요약입니다.",
                        "root_cause_hypotheses": [
                            {
                                "title": "가설 1: 출처 격차",
                                "confidence": "high",
                                "evidence_ids": ["E1"],
                                "reasoning": "관찰된 차이입니다.",
                                "counterpoint": "표본 시점 차이일 수 있습니다.",
                            }
                        ],
                        "mission_priorities": [
                            {
                                "question_slug": "chicken-franchise-startup-compare",
                                "llm_rank": 1,
                                "rationale": "우선 점검 대상입니다.",
                                "expected_effort": "약 1시간",
                            }
                        ],
                        "weekly_plan": [{"day": "월", "action": "점검", "owner_hint": "1인 마케터"}],
                        "risks": ["순위 상승을 보장하지 않습니다."],
                    }
                )
            )

        client = LLMClient(
            env={"LLM_PROVIDER": "gemini", "LLM_API_KEY": "fake-key"},
            opener=fake_opener,
        )
        server = create_server(
            host="127.0.0.1",
            port=0,
            adapter=MockAdapter(),
            mode="mock",
            llm_client=client,
            rate_limiter=LLMRateLimiter(per_minute=2, per_day=20, server_daily_limit=100),
            trust_proxy=True,
            trust_proxy_hops=1,
        )
        thread = threading.Thread(target=server.serve_forever, daemon=True)
        thread.start()
        self.addCleanup(lambda: (server.shutdown(), server.server_close(), thread.join(timeout=2.0)))
        host, port = server.server_address[:2]
        url = f"http://{host}:{port}/api/llm/analyze"
        body = json.dumps({"me": "ent_example_haetsal", "rival": "ent_example_dalbit"}).encode("utf-8")

        def _post(xff: str) -> int:
            req = urllib.request.Request(
                url,
                data=body,
                headers={"Content-Type": "application/json", "X-Forwarded-For": xff},
                method="POST",
            )
            try:
                with urllib.request.urlopen(req, timeout=5.0) as resp:
                    return int(resp.status)
            except urllib.error.HTTPError as exc:
                return int(exc.code)

        # 동일 실제 IP(203.0.113.55)가 선두 위조 IP를 바꿔도 3회째는 429 차단
        self.assertEqual(_post("1.1.1.1, 203.0.113.55"), 200)
        self.assertEqual(_post("2.2.2.2, 203.0.113.55"), 200)
        self.assertEqual(_post("3.3.3.3, 203.0.113.55"), 429)

        # 다른 실제 IP(203.0.113.66)는 독립 한도로 정상 200 통과
        self.assertEqual(_post("203.0.113.66"), 200)

    def test_p0_2_deploy_files_and_readme_reflect_trust_proxy(self) -> None:
        dockerfile = (PROJECT_ROOT / "Dockerfile").read_text(encoding="utf-8")
        railway = (PROJECT_ROOT / "railway.toml").read_text(encoding="utf-8")
        readme = (PROJECT_ROOT / "README.md").read_text(encoding="utf-8")
        self.assertIn("TRUST_PROXY=1", dockerfile)
        self.assertIn("TRUST_PROXY_HOPS=1", dockerfile)
        self.assertIn("TRUST_PROXY", railway)
        self.assertIn("TRUST_PROXY_HOPS", readme)


class TestP03SsrfDnsRebindingAndPorts(unittest.TestCase):
    """P0-3: SSRF 비표준 포트 차단, DNS Rebinding TOCTOU 차단, 리다이렉트 재검증."""

    def test_p0_3_non_80_443_ports_blocked_and_standard_ports_allowed(self) -> None:
        pub_resolver = lambda h, p: ["93.184.216.34"]

        for bad_url in (
            "http://dining-guide.kr:8080/page",
            "https://dining-guide.kr:8443/page",
            "http://dining-guide.kr:6379/",
            "http://dining-guide.kr:8000/healthz",
            "http://dining-guide.kr:22/",
        ):
            with self.assertRaises(SourceFetchBlockedError) as ctx:
                validate_public_http_url(bad_url, resolver=pub_resolver)
            self.assertEqual(ctx.exception.code, "SOURCE_SSRF_BLOCKED")

        # 80, 443 포트는 정상 허용
        _, ips_http = validate_public_http_url("http://dining-guide.kr:80/page", resolver=pub_resolver)
        _, ips_https = validate_public_http_url("https://dining-guide.kr:443/page", resolver=pub_resolver)
        self.assertEqual(ips_http, ["93.184.216.34"])
        self.assertEqual(ips_https, ["93.184.216.34"])

    def test_p0_3_pinned_ip_blocks_dns_rebinding_and_preserves_host_and_sni(self) -> None:
        # 1) HTTP: DNS가 재조회되면 127.0.0.1로 바뀌는 상황에서도 검증된 93.184.216.34로 직접 연결 + Host 헤더 유지
        http_connects: list[tuple[str, int]] = []
        http_sent: list[bytes] = []
        raw_http_resp = (
            b"HTTP/1.1 200 OK\r\n"
            b"Content-Type: text/html; charset=utf-8\r\n"
            b"Connection: close\r\n\r\n"
            b"<html><head><title>Pin Test</title></head><body><p>"
            + "검증된 공인 IP로 직접 연결된 본문 텍스트입니다. ".encode("utf-8") * 3
            + b"</p></body></html>"
        )

        def fake_http_sock_factory(af: int, sock_type: int) -> _FakeStreamSocket:
            return _FakeStreamSocket(raw_http_resp, http_connects, http_sent)

        pinned_http = _build_pinned_source_opener(
            "dining-guide.kr",
            ["93.184.216.34"],
            socket_factory=fake_http_sock_factory,
        )

        def fail_if_dns_requeried(*args: Any, **kwargs: Any) -> Any:
            raise AssertionError("DNS 재조회(TOCTOU)가 발생하면 안 됩니다!")

        with mock.patch("socket.getaddrinfo", side_effect=fail_if_dns_requeried):
            req = urllib.request.Request("http://dining-guide.kr/brand/chicken-top")
            with pinned_http.open(req, timeout=5.0) as resp:
                body = resp.read()

        self.assertEqual(http_connects, [("93.184.216.34", 80)])
        joined_req = b"".join(http_sent).decode("latin-1")
        self.assertIn("Host: dining-guide.kr", joined_req)
        self.assertIn(b"Pin Test", body)

        # 2) HTTPS: 검증된 IP로 TCP 연결하면서 TLS SNI(server_hostname)에 원본 호스트명 전달
        https_connects: list[tuple[str, int]] = []
        https_sent: list[bytes] = []
        sni_seen: list[str | None] = []

        class _FakeSSLContext:
            def wrap_socket(self, sock: Any, server_hostname: str | None = None) -> Any:
                sni_seen.append(server_hostname)
                return sock

        def fake_https_sock_factory(af: int, sock_type: int) -> _FakeStreamSocket:
            return _FakeStreamSocket(raw_http_resp, https_connects, https_sent)

        pinned_https = _build_pinned_source_opener(
            "dining-guide.kr",
            ["93.184.216.34"],
            ssl_context=_FakeSSLContext(),  # type: ignore[arg-type]
            socket_factory=fake_https_sock_factory,
        )

        with mock.patch("socket.getaddrinfo", side_effect=fail_if_dns_requeried):
            req_tls = urllib.request.Request("https://dining-guide.kr/brand/chicken-top")
            with pinned_https.open(req_tls, timeout=5.0) as resp_tls:
                body_tls = resp_tls.read()

        self.assertEqual(https_connects, [("93.184.216.34", 443)])
        self.assertEqual(sni_seen, ["dining-guide.kr"])
        self.assertIn("Host: dining-guide.kr", b"".join(https_sent).decode("latin-1"))
        self.assertIn(b"Pin Test", body_tls)

    def test_p0_3_redirect_revalidates_port_and_private_ip(self) -> None:
        # 302 리다이렉트로 비표준 포트(:8080) 이동 시도 시 차단
        def redirect_to_bad_port(req: urllib.request.Request, timeout: float = 8.0) -> _FakeHTTPResponse:
            return _FakeHTTPResponse(
                b"",
                status=302,
                headers={"Location": "http://dining-guide.kr:8080/internal"},
            )

        with self.assertRaises(SourceFetchBlockedError):
            fetch_source_page(
                "https://dining-guide.kr/start",
                opener=redirect_to_bad_port,
                resolver=lambda h, p: ["93.184.216.34"],
            )


class TestP04HallucinatedNumberGuard(unittest.TestCase):
    """P0-4: evidence ID/날짜 오염 제거 및 배/개/명/점/주 등 단위 검사."""

    def test_p0_4_evidence_ids_and_dates_do_not_pollute_grounded_set(self) -> None:
        # 20개 이상의 E1..E25 항목과 날짜(2026-12-20)가 있어도 15/19/23/20 등이 grounded를 오염시키지 않음
        diag = {
            "me": {"id": "m", "name": "내브랜드"},
            "rival": {"id": "r", "name": "경쟁사"},
            "category": {"key": "cat", "name": "테스트"},
            "status": "omission",
            "headline": "테스트",
            "missions": [],
            "omission_types": [],
            "prescriptions": [],
            "cited_pages": [],
            "region_badges": [],
            "evidence": {
                "ranking": {
                    "me": {"rank": 8, "mentions_4w": 2, "trials_4w": 40, "inclusion_rate_4w": 0.05},
                    "rival": {"rank": 5, "mentions_4w": 10, "trials_4w": 40, "inclusion_rate_4w": 0.25},
                },
                "surfaces": [],
                "missing_questions": [],
                "regions": [],
            },
        }
        fake_pack = [
            {
                "id": f"E{i}",
                "category": "trend",
                "summary": f"2026-12-20 주 규칙 미션 #{i} 요약",
                "data": {
                    "week_start": "2026-12-20",
                    "rule_rank": i,
                    "methodology_version": "2.0",
                },
            }
            for i in range(1, 26)
        ]

        unverified = detect_unverified_numbers(
            [
                "매장 15곳 증가 및 19% 상승으로 12위 달성, 23건 인용되었습니다.",
            ],
            fake_pack,
            diag,
        )
        self.assertIn("15곳", unverified)
        self.assertIn("19%", unverified)
        self.assertIn("12위", unverified)
        self.assertIn("23건", unverified)

    def test_p0_4_extended_units_caught_and_korean_normal_phrases_safe(self) -> None:
        diag = _build_mock_diagnosis()
        pack = build_evidence_pack(diag)

        # 근거 없는 배/개/명/점/주/개월/일/x 단위 탐지
        hallucinated = detect_unverified_numbers(
            [
                "경쟁사보다 14.5배 높고 매장 37개, 고객 150명, 평점 95점을 기록했으며 "
                "13주 연속 19개월 동안 45일 이내 6.4x 성장했습니다."
            ],
            pack,
            diag,
        )
        for token in ("14.5배", "37개", "150명", "95점", "13주", "19개월", "45일", "6.4x"):
            self.assertIn(token, hallucinated)

        # 정상 문구(가설 번호+개선/주요/점검, ISO 날짜, API 상위 10개 한계 문구, 4주 윈도우)는 오탐 없음
        clean = detect_unverified_numbers(
            [
                "2026-12-20 주 기준 최근 4주 데이터입니다.",
                "가설 1 개선 방안 및 미션 2 주요 출처와 항목 3 점검을 제안합니다.",
                "우리 브랜드는 상위 10개 질문 기준 0회(추정)로 집계되었습니다.",
            ],
            pack,
            diag,
        )
        self.assertEqual(clean, [])


class TestP05CausalClaimGuard(unittest.TestCase):
    """P0-5: 부정 맥락 스킵 축소 및 직접 원인/반등/직결 등 인과 단정 패턴 강화."""

    def test_p0_5_bypass_attempts_and_causal_patterns_detected(self) -> None:
        bad_sentences = [
            "가설대로 하면 반드시 오른다.",
            "이 가설대로 고치면 순위가 반드시 오릅니다.",
            "추가 비용 없이 상위 노출이 보장됩니다.",
            "공식 FAQ를 보강하면 순위 반등으로 이어집니다.",
            "지도 디렉토리 누락이 추천 탈락의 직접 원인입니다.",
            "출처 구조 보강은 순위 상승에 직결됩니다.",
            "이 페이지를 수정하면 ChatGPT 추천에 들어가게 됩니다.",
        ]
        for sentence in bad_sentences:
            findings = detect_causal_claims([sentence])
            self.assertGreaterEqual(
                len(findings),
                1,
                msg=f"인과 단정 문장을 탐지하지 못했습니다: {sentence}",
            )

    def test_p0_5_valid_hypotheses_and_disclaimers_pass(self) -> None:
        safe_sentences = [
            "가설 1: 지도·디렉토리 정보 부족이 특정 AI 사각지대와 연관되었을 가능성이 있습니다.",
            "비교형 질문에 대응하는 공식 FAQ를 보강해 볼 가설을 우선 점검할 가치가 있습니다.",
            "본 분석과 실행 초안은 순위 상승이나 상위 노출을 보장하지 않으며, 다음 주 재측정으로 확인해야 합니다.",
            "디렉토리 격차가 직접 원인이라고 단정할 수 없으며 다른 외부 요인이 함께 작용했을 수 있습니다.",
            "출처 보강이 순위 상승에 직결되지는 않습니다.",
            "경쟁사는 현재 비교형 질문의 AI 추천에 포함됩니다.",
        ]
        for sentence in safe_sentences:
            findings = detect_causal_claims([sentence])
            self.assertEqual(
                findings,
                [],
                msg=f"정상 가설/면책 문장이 오탐되었습니다: {sentence} -> {findings}",
            )


class TestP06Top10EstimatedZeroWarning(unittest.TestCase):
    """P0-6: me_in_top10=False 추정 0회 경고의 근거 팩·UI·VS 카드 전달."""

    def test_p0_6_evidence_pack_carries_me_in_top10_false_warning(self) -> None:
        diag = _build_mock_diagnosis()
        # 첫 번째 누락 질문은 me_in_top10=False, 두 번째는 me_in_top10=True로 설정해 양쪽 검증
        missing_qs = diag["evidence"]["missing_questions"]
        self.assertGreaterEqual(len(missing_qs), 2)
        missing_qs[0]["me_in_top10"] = False
        missing_qs[1]["me_in_top10"] = True
        diag["missions"][0]["me_in_top10"] = False

        pack = build_evidence_pack(diag)
        q_items = [item for item in pack if item["category"] == "question"]
        m_items = [item for item in pack if item["category"] == "mission"]

        self.assertGreaterEqual(len(q_items), 2)
        # me_in_top10=False -> 경고 문구 및 플래그 포함
        self.assertFalse(q_items[0]["data"]["me_in_top10"])
        self.assertTrue(q_items[0]["data"]["me_estimated_zero"])
        self.assertIn("상위 10개 질문 기준 0회(추정", q_items[0]["summary"])

        # me_in_top10=True -> 실측 표기 유지
        self.assertTrue(q_items[1]["data"]["me_in_top10"])
        self.assertFalse(q_items[1]["data"]["me_estimated_zero"])
        self.assertNotIn("0회(추정", q_items[1]["summary"])

        # 미션 항목에도 경고 전달
        self.assertFalse(m_items[0]["data"]["me_in_top10"])
        self.assertTrue(m_items[0]["data"]["me_estimated_zero"])
        self.assertIn("0회(추정)", m_items[0]["summary"])

    def test_p0_6_frontend_marks_estimated_zero_accurately(self) -> None:
        js = (PROJECT_ROOT / "static" / "app.js").read_text(encoding="utf-8")
        self.assertIn("상위 10개 질문 기준 0회(추정)", js)
        self.assertIn("우리 상위 10개 질문 기준 0회(추정)", js)
        self.assertIn("meEstimatedZero", js)


class TestP07LegacyConceptCleanup(unittest.TestCase):
    """P0-7: 코드·README·화면에서 구 컨셉('왜 우리만 빠졌지'/'진단서') 제거 확인."""

    def test_p0_7_no_legacy_concept_terms_outside_docs(self) -> None:
        targets = [
            PROJECT_ROOT / "README.md",
            PROJECT_ROOT / "Dockerfile",
            PROJECT_ROOT / "railway.toml",
            PROJECT_ROOT / "render.yaml",
            *(PROJECT_ROOT / "app").glob("*.py"),
            *(PROJECT_ROOT / "static").glob("*"),
        ]
        legacy_terms = ("왜 우리만 빠졌지", "진단서")
        hits: list[str] = []
        for path in targets:
            if not path.is_file():
                continue
            text = path.read_text(encoding="utf-8")
            for term in legacy_terms:
                if term in text:
                    hits.append(f"{path.relative_to(PROJECT_ROOT)}: {term}")
        self.assertEqual(hits, [], msg=f"구 컨셉 잔존 발견: {hits}")


class TestP08VsShareCardImprovements(unittest.TestCase):
    """P0-8: VS 카드 서비스 URL 표기, 브랜드명 동적 축소, 하단 2줄 고지 잘림 방지."""

    def test_p0_8_vs_card_contains_service_url_dynamic_fit_and_two_line_footer(self) -> None:
        js = (PROJECT_ROOT / "static" / "app.js").read_text(encoding="utf-8")
        self.assertIn("function getShareServiceUrl()", js)
        self.assertIn("function fitSvgTextDynamic(", js)
        self.assertIn("function fitCanvasTextDynamic(", js)
        self.assertIn('"직접 비교하기: " + model.serviceUrl', js)
        # 기존 고정 11글자 절단이 브랜드명 렌더링에 남아 있지 않아야 함
        self.assertNotIn("truncateLabel(model.meName, 11)", js)
        self.assertNotIn("truncateLabel(model.rivalName, 11)", js)

        # Node.js가 있으면 실제 fitSvgTextDynamic 함수 동작까지 실행 검증
        if shutil.which("node"):
            probe = r"""
const fs = require('fs');
const src = fs.readFileSync(process.argv[1], 'utf8');
const start = src.indexOf('function estimateSvgTextWidth');
const end = src.indexOf('function fitCanvasTextDynamic');
if (start === -1 || end === -1) process.exit(2);
eval(src.slice(start, end));

const longBrand = fitSvgTextDynamic('대한민국프리미엄황금올리브치킨', 374, 40, 20);
const notice = fitSvgTextDynamic(
  '출처: GenRank.com · AI 추천 순위는 품질·판매 순위가 아닙니다 · 시뮬레이션 예시',
  948,
  18,
  14
);
const urlLine = fitSvgTextDynamic(
  '직접 비교하기: https://genrank-production-74298654.up.railway.app',
  948,
  18,
  14
);
console.log(JSON.stringify({
  longBrand,
  longBrandWidth: estimateSvgTextWidth(longBrand.text, longBrand.fontSize),
  notice,
  noticeWidth: estimateSvgTextWidth(notice.text, notice.fontSize),
  urlLine,
  urlWidth: estimateSvgTextWidth(urlLine.text, urlLine.fontSize),
}));
"""
            proc = subprocess.run(
                ["node", "-e", probe, str(PROJECT_ROOT / "static" / "app.js")],
                capture_output=True,
                text=True,
                check=True,
            )
            out = json.loads(proc.stdout)
            # 긴 브랜드명이 40px에서 축소되어 374px 박스 안에 들어감
            self.assertLess(out["longBrand"]["fontSize"], 40)
            self.assertLessEqual(out["longBrandWidth"], 374.0)
            # 하단 고지 전문이 말줄임표 없이 948px 안에 들어감
            self.assertNotIn("…", out["notice"]["text"])
            self.assertIn("AI 추천 순위는 품질·판매 순위가 아닙니다", out["notice"]["text"])
            self.assertLessEqual(out["noticeWidth"], 948.0)
            # 서비스 URL이 말줄임표 없이 948px 안에 들어감
            self.assertNotIn("…", out["urlLine"]["text"])
            self.assertIn("genrank-production-74298654.up.railway.app", out["urlLine"]["text"])
            self.assertLessEqual(out["urlWidth"], 948.0)


class TestP09Gemini503RetryAndFallback(unittest.TestCase):
    """P0-9: Gemini 503 짧은 백오프 최대 2회 재시도 + 대체 모델 폴백 + 가짜 결과 금지."""

    def test_p0_9_503_retries_up_to_2_times_with_short_backoff_and_succeeds(self) -> None:
        attempts: list[str] = []
        sleeps: list[float] = []

        def flaky_503_opener(req: urllib.request.Request, timeout: float = 30.0) -> _FakeHTTPResponse:
            payload = json.loads(req.data.decode("utf-8"))
            attempts.append(payload["model"])
            if len(attempts) <= 2:
                raise urllib.error.HTTPError(
                    req.full_url,
                    503,
                    "Service Unavailable",
                    {},
                    io.BytesIO(
                        json.dumps(
                            {"error": {"message": "High demand", "status": "UNAVAILABLE"}}
                        ).encode("utf-8")
                    ),
                )
            return _FakeHTTPResponse(_chat_completion_bytes({"ok": True, "recovered": True}))

        client = LLMClient(
            env={"LLM_PROVIDER": "gemini", "LLM_API_KEY": "fake-key"},
            opener=flaky_503_opener,
            sleep_fn=sleeps.append,
        )
        res = client.chat_json("sys", "user")

        self.assertEqual(res, {"ok": True, "recovered": True})
        # 초기 1회 + 재시도 2회 = 총 3회 동일 주 모델 호출
        self.assertEqual(attempts, ["gemini-3.5-flash-lite"] * 3)
        self.assertEqual(sleeps, [0.5, 1.0])
        self.assertEqual(client.last_used_model, "gemini-3.5-flash-lite")

    def test_p0_9_503_falls_back_to_alternate_model_when_primary_exhausted(self) -> None:
        models_called: list[str] = []
        sleeps: list[float] = []
        diag = _build_mock_diagnosis()

        valid_analysis = {
            "executive_summary": "대체 모델 폴백으로 정상 생성된 분석 요약입니다.",
            "root_cause_hypotheses": [
                {
                    "title": "가설 1: 출처 정보 격차",
                    "confidence": "medium",
                    "evidence_ids": ["E1"],
                    "reasoning": "관찰된 출처 차이와 연관되었을 가능성이 있습니다.",
                    "counterpoint": "표본 시점 차이일 수 있습니다.",
                }
            ],
            "mission_priorities": [
                {
                    "mission_id": diag["missions"][0]["id"],
                    "question_slug": diag["missions"][0]["question_slug"],
                    "llm_rank": 1,
                    "rationale": "격차가 커 우선 확인 대상입니다.",
                    "expected_effort": "약 1시간",
                }
            ],
            "weekly_plan": [{"day": "월", "action": "공식 FAQ 점검", "owner_hint": "1인 마케터"}],
            "risks": ["본 분석은 순위 상승을 보장하지 않습니다."],
        }

        def primary_503_fallback_ok_opener(
            req: urllib.request.Request, timeout: float = 30.0
        ) -> _FakeHTTPResponse:
            payload = json.loads(req.data.decode("utf-8"))
            model = payload["model"]
            models_called.append(model)
            if model == "gemini-3.5-flash-lite":
                raise urllib.error.HTTPError(
                    req.full_url,
                    503,
                    "Service Unavailable",
                    {},
                    io.BytesIO(b'{"error":{"message":"Overloaded","status":"UNAVAILABLE"}}'),
                )
            return _FakeHTTPResponse(_chat_completion_bytes(valid_analysis))

        cfg = resolve_llm_config(env={"LLM_PROVIDER": "gemini", "LLM_API_KEY": "fake-key"})
        self.assertEqual(cfg.model, "gemini-3.5-flash-lite")
        self.assertEqual(cfg.fallback_model, "gemini-2.5-flash")

        client = LLMClient(
            config=cfg,
            opener=primary_503_fallback_ok_opener,
            sleep_fn=sleeps.append,
        )
        result = analyze_with_llm(diag, client=client)

        # 주 모델 3회(1 + 2재시도) 실패 후 대체 모델 1회 성공
        self.assertEqual(
            models_called,
            [
                "gemini-3.5-flash-lite",
                "gemini-3.5-flash-lite",
                "gemini-3.5-flash-lite",
                "gemini-2.5-flash",
            ],
        )
        self.assertEqual(result["llm"], {"provider": "gemini", "model": "gemini-2.5-flash"})
        self.assertEqual(sleeps, [0.5, 1.0])

    def test_p0_9_503_never_fabricates_fake_result_when_all_models_fail(self) -> None:
        models_called: list[str] = []
        sleeps: list[float] = []
        diag = _build_mock_diagnosis()

        def always_503_opener(req: urllib.request.Request, timeout: float = 30.0) -> Any:
            payload = json.loads(req.data.decode("utf-8"))
            models_called.append(payload["model"])
            raise urllib.error.HTTPError(
                req.full_url,
                503,
                "Service Unavailable",
                {},
                io.BytesIO(b'{"error":{"message":"Still unavailable","status":"UNAVAILABLE"}}'),
            )

        client = LLMClient(
            env={
                "LLM_PROVIDER": "gemini",
                "LLM_API_KEY": "fake-key",
                "LLM_FALLBACK_MODEL": "gemini-2.5-flash",
            },
            opener=always_503_opener,
            sleep_fn=sleeps.append,
        )
        with self.assertRaises(LLMUpstreamError) as ctx:
            analyze_with_llm(diag, client=client)

        self.assertEqual(ctx.exception.status_code, 503)
        self.assertEqual(ctx.exception.code, "LLM_HTTP_503")
        # 주 모델(3회) + 대체 모델(2회) 모두 실패 후 가짜 결과 없이 예외 발생
        self.assertEqual(models_called.count("gemini-3.5-flash-lite"), 3)
        self.assertEqual(models_called.count("gemini-2.5-flash"), 2)


if __name__ == "__main__":
    unittest.main()
