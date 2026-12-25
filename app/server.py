"""표준 라이브러리 http.server 기반 주간 미션 보드 웹 서버.

실행:
    python3 -m app.server
환경변수:
    PORT: 수신 포트 (기본 8000)
    HOST: 바인딩 호스트 (기본 0.0.0.0)
    GENRANK_API_KEY: 설정 시 실데이터(live) 모드, 미설정 시 예시(mock) 모드
    LLM_PROVIDER / LLM_API_KEY / LLM_MODEL / LLM_FALLBACK_MODEL / LLM_BASE_URL: LLM 판단·생성 백엔드 설정
    LLM_CACHE_TTL_HOURS / LLM_CACHE_MAX_ENTRIES: LLM 인메모리 LRU 캐시 설정
    LLM_RATE_LIMIT_PER_MIN / LLM_RATE_LIMIT_PER_DAY / LLM_DAILY_LIMIT: 호출 제한 설정
    TRUST_PROXY: 1 설정 시 리버스 프록시 X-Forwarded-For 헤더 신뢰 (TRUST_PROXY_HOPS 기준 오른쪽에서 역산)
    TRUST_PROXY_HOPS: 신뢰할 리버스 프록시 홉 수 (기본 1)
"""

from __future__ import annotations

import copy
import json
import mimetypes
import os
import urllib.parse
from http import HTTPStatus
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from typing import Any, Callable, Mapping

from app import mock_data
from app.adapter import (
    GenRankAdapter,
    GenRankAuthError,
    GenRankError,
    GenRankNotFoundError,
    GenRankValidationError,
    get_adapter,
)
from app.diagnosis import attach_question_histories, diagnose
from app.llm import (
    VALID_ASSET_TYPES,
    LLMClient,
    LLMError,
    LLMNotConfiguredError,
    LLMRateLimiter,
    LLMResponseCache,
    LLMValidationError,
    analyze_source_with_llm,
    analyze_with_llm,
    build_llm_cache_key,
    check_source_url_allowed,
    extract_client_ip,
    fetch_source_page,
    find_target_mission,
    generate_asset_with_llm,
    get_llm_status,
    get_trust_proxy_hops,
    is_trust_proxy_enabled,
)

PROJECT_ROOT = Path(__file__).resolve().parent.parent
STATIC_DIR = PROJECT_ROOT / "static"
SOURCE_ATTRIBUTION = "출처: GenRank.com"
MAX_POST_BODY_BYTES = 64 * 1024  # 64 KiB

LIVE_EXAMPLE_PAIRS: tuple[dict[str, Any], ...] = (
    {
        "label": "교촌치킨 vs BBQ",
        "badge": "치킨 프랜차이즈",
        "me": {"id": "교촌치킨", "name": "교촌치킨"},
        "rival": {"id": "BBQ", "name": "BBQ"},
        "category": "",
    },
    {
        "label": "올리브영 vs 다이소",
        "badge": "뷰티·리테일",
        "me": {"id": "올리브영", "name": "올리브영"},
        "rival": {"id": "다이소", "name": "다이소"},
        "category": "",
    },
    {
        "label": "스타벅스 vs 메가커피",
        "badge": "카페 프랜차이즈",
        "me": {"id": "스타벅스", "name": "스타벅스"},
        "rival": {"id": "메가커피", "name": "메가커피"},
        "category": "",
    },
)

MIME_OVERRIDES: dict[str, str] = {
    ".html": "text/html; charset=utf-8",
    ".css": "text/css; charset=utf-8",
    ".js": "application/javascript; charset=utf-8",
    ".json": "application/json; charset=utf-8",
    ".svg": "image/svg+xml",
    ".png": "image/png",
    ".ico": "image/x-icon",
}


class _RequestError(Exception):
    """요청 파라미터·본문 검증 실패용 내부 예외."""

    def __init__(
        self,
        message: str,
        code: str,
        status: int,
        extra: dict[str, Any] | None = None,
    ) -> None:
        super().__init__(message)
        self.message = message
        self.code = code
        self.status = status
        self.extra = extra


def _extract_run_info(
    runs_payload: dict[str, Any] | None,
    fallback_overviews: list[dict[str, Any]] | None = None,
) -> tuple[str | None, str | None]:
    runs: list[dict[str, Any]] = []
    if isinstance(runs_payload, dict) and isinstance(runs_payload.get("runs"), list):
        runs = [r for r in runs_payload["runs"] if isinstance(r, dict)]
    if not runs and fallback_overviews:
        for ov in fallback_overviews:
            if isinstance(ov, dict) and isinstance(ov.get("runs"), list):
                runs = [r for r in ov["runs"] if isinstance(r, dict)]
                if runs:
                    break
    for run in runs:
        if run.get("status") == "completed" and run.get("week_start"):
            return str(run["week_start"]), "completed"
    if runs and runs[0].get("week_start"):
        return str(runs[0]["week_start"]), str(runs[0].get("status") or "unknown")
    return None, None


def _pick_category_key(
    me_overview: dict[str, Any],
    rival_overview: dict[str, Any],
    requested_key: str | None,
) -> str | None:
    if requested_key and requested_key.strip():
        return requested_key.strip()

    def _keys(overview: dict[str, Any]) -> list[str]:
        cats = overview.get("categories")
        if not isinstance(cats, list):
            return []
        result: list[str] = []
        for c in cats:
            if isinstance(c, dict):
                k = c.get("key") or c.get("category_key")
                if k:
                    result.append(str(k))
            elif isinstance(c, str) and c.strip():
                result.append(c.strip())
        return result

    me_keys = _keys(me_overview)
    rival_keys = _keys(rival_overview)
    rival_set = set(rival_keys)
    for k in me_keys:
        if k in rival_set:
            return k
    if me_keys:
        return me_keys[0]
    if rival_keys:
        return rival_keys[0]
    return None


def _get_runs_safe(adapter: GenRankAdapter) -> tuple[dict[str, Any] | None, bool]:
    try:
        runs = adapter.get_runs()
        return runs, bool(runs.get("_stale"))
    except GenRankAuthError:
        raise
    except GenRankError:
        return None, False


def _validate_brand_pair(me_id: str, rival_id: str) -> None:
    if not me_id or not rival_id:
        raise _RequestError(
            "내 브랜드(me)와 경쟁사(rival)를 모두 선택해 주세요.",
            "VALIDATION_ERROR",
            HTTPStatus.BAD_REQUEST,
        )
    if me_id == rival_id:
        raise _RequestError(
            "내 브랜드와 경쟁사는 서로 다른 브랜드를 선택해 주세요.",
            "SAME_ENTITY",
            HTTPStatus.BAD_REQUEST,
        )


def _normalize_entity_label(value: Any) -> str:
    """엔터티 이름/slug 비교를 위해 대소문자와 연속 공백을 정규화한다."""
    return " ".join(str(value or "").strip().split()).casefold()


def _compact_entity_label(value: Any) -> str:
    """엔터티 이름/slug 비교를 위해 대소문자와 모든 공백을 제거한다."""
    return "".join(str(value or "").split()).casefold()


def _format_candidate_summary(entity: dict[str, Any]) -> dict[str, Any]:
    """에러 응답에 안전하게 포함할 브랜드 후보 요약."""
    return {
        "id": entity.get("id"),
        "slug": entity.get("slug"),
        "name": entity.get("name"),
    }


def _dedupe_entities(entities: list[dict[str, Any]]) -> list[dict[str, Any]]:
    """동일한 엔터티(id 또는 slug 기준) 중복 항목을 제거한다."""
    seen: set[str] = set()
    unique: list[dict[str, Any]] = []
    for ent in entities:
        if not isinstance(ent, dict):
            continue
        ent_id = str(ent.get("id") or "").strip()
        ent_slug = str(ent.get("slug") or "").strip()
        if not ent_id and not ent_slug:
            continue
        dedupe_key = ent_id or ent_slug
        if dedupe_key in seen:
            continue
        seen.add(dedupe_key)
        unique.append(ent)
    return unique


def _select_entity_from_candidates(
    raw_input: str,
    entities: list[dict[str, Any]],
    role: str,
) -> tuple[dict[str, Any], str]:
    """검색 결과에서 입력과 정확히 일치하는 단일 엔터티를 선택한다.

    우선순위:
    1. 이름 정확 일치 (대소문자 무시, 공백 정규화)
    2. slug 또는 id 정확 일치 (대소문자 무시, 공백 정규화)
    3. 별칭(aliases) 정확 일치 (대소문자 무시, 공백 정규화)
    4. 공백 제거 정확 일치 (name / slug / id / aliases)
    5. 검색 응답의 match.kind == "exact"

    동일 우선순위에서 2건 이상 일치하거나, 정확 일치 없이 여러 후보가 반환되면
    첫 결과를 임의로 고르지 않고 AMBIGUOUS_ENTITY 오류(후보 목록 포함)를 반환한다.
    """
    candidates = _dedupe_entities(entities)
    if not candidates:
        raise GenRankNotFoundError(
            f"'{raw_input}'에 해당하는 브랜드를 찾을 수 없습니다. 정확한 브랜드명 또는 slug를 확인해 주세요."
        )

    q_norm = _normalize_entity_label(raw_input)
    q_compact = _compact_entity_label(raw_input)

    def _aliases(ent: dict[str, Any]) -> list[str]:
        raw_aliases = ent.get("aliases")
        if not isinstance(raw_aliases, list):
            return []
        return [str(a) for a in raw_aliases if isinstance(a, str) and a.strip()]

    tiers: list[tuple[str, list[dict[str, Any]]]] = [
        (
            "name",
            [e for e in candidates if _normalize_entity_label(e.get("name")) == q_norm],
        ),
        (
            "slug_or_id",
            [
                e
                for e in candidates
                if _normalize_entity_label(e.get("slug")) == q_norm
                or _normalize_entity_label(e.get("id")) == q_norm
            ],
        ),
        (
            "alias",
            [
                e
                for e in candidates
                if any(_normalize_entity_label(a) == q_norm for a in _aliases(e))
            ],
        ),
        (
            "compact",
            [
                e
                for e in candidates
                if _compact_entity_label(e.get("name")) == q_compact
                or _compact_entity_label(e.get("slug")) == q_compact
                or _compact_entity_label(e.get("id")) == q_compact
                or any(_compact_entity_label(a) == q_compact for a in _aliases(e))
            ],
        ),
        (
            "exact_match",
            [
                e
                for e in candidates
                if isinstance(e.get("match"), dict)
                and str(e["match"].get("kind") or "").strip().lower() == "exact"
            ],
        ),
    ]

    for matched_by, matched in tiers:
        if len(matched) == 1:
            if matched_by == "slug_or_id":
                matched_by = (
                    "slug"
                    if _normalize_entity_label(matched[0].get("slug")) == q_norm
                    else "id"
                )
            return matched[0], matched_by
        if len(matched) > 1:
            summaries = [_format_candidate_summary(e) for e in matched[:5]]
            labels = ", ".join(
                str(s.get("name") or s.get("slug") or s.get("id")) for s in summaries
            )
            raise _RequestError(
                f"'{raw_input}'와(과) 일치하는 브랜드가 여러 개({len(matched)}건) 검색되어 하나로 특정할 수 없습니다. "
                f"후보({labels}) 중 정확한 slug 또는 id를 지정해 주세요.",
                "AMBIGUOUS_ENTITY",
                HTTPStatus.BAD_REQUEST,
                extra={
                    "role": role,
                    "input": raw_input,
                    "candidates": summaries,
                },
            )

    summaries = [_format_candidate_summary(e) for e in candidates[:5]]
    labels = ", ".join(
        str(s.get("name") or s.get("slug") or s.get("id")) for s in summaries
    )
    if len(candidates) > 1:
        raise _RequestError(
            f"'{raw_input}'와(과) 정확히 일치하는 브랜드가 없고 여러 후보({labels})가 검색되었습니다. "
            "검색 결과에서 정확한 브랜드명 또는 slug를 지정해 주세요.",
            "AMBIGUOUS_ENTITY",
            HTTPStatus.BAD_REQUEST,
            extra={
                "role": role,
                "input": raw_input,
                "candidates": summaries,
            },
        )

    raise _RequestError(
        f"'{raw_input}'와(과) 정확히 일치하는 브랜드를 찾을 수 없습니다. "
        f"유사 후보({labels})의 정확한 브랜드명 또는 slug를 사용해 주세요.",
        "NOT_FOUND",
        HTTPStatus.NOT_FOUND,
        extra={
            "role": role,
            "input": raw_input,
            "candidates": summaries,
        },
    )


def _resolve_and_fetch_overview(
    adapter: GenRankAdapter,
    raw_input: str,
    role: str,
    simulate_next: bool,
) -> tuple[str, dict[str, Any], bool, bool, dict[str, Any] | None]:
    """엔터티 입력값으로 overview를 조회하고, NOT_FOUND 시 search_entities로 해석한다."""
    if simulate_next and raw_input in mock_data.MOCK_NEXT_WEEK_OVERVIEWS:
        return (
            raw_input,
            copy.deepcopy(mock_data.MOCK_NEXT_WEEK_OVERVIEWS[raw_input]),
            False,
            True,
            None,
        )

    try:
        overview = adapter.get_overview(raw_input)
        return raw_input, overview, bool(overview.get("_stale")), False, None
    except GenRankNotFoundError as original_not_found:
        search_query = " ".join(raw_input.split())
        try:
            search_res = adapter.search_entities(q=search_query, limit=10)
        except (GenRankNotFoundError, GenRankValidationError):
            raise original_not_found from None

        stale = bool(search_res.get("_stale"))
        raw_entities = search_res.get("entities")
        entities = raw_entities if isinstance(raw_entities, list) else []

        compact_query = "".join(raw_input.split())
        if not entities and compact_query and compact_query != search_query:
            try:
                compact_res = adapter.search_entities(q=compact_query, limit=10)
                stale = stale or bool(compact_res.get("_stale"))
                compact_entities = compact_res.get("entities")
                if isinstance(compact_entities, list):
                    entities = compact_entities
            except (GenRankNotFoundError, GenRankValidationError):
                pass

        matched_entity, matched_by = _select_entity_from_candidates(
            raw_input=raw_input,
            entities=entities,
            role=role,
        )

        candidate_keys: list[str] = []
        for candidate_val in (matched_entity.get("id"), matched_entity.get("slug")):
            key_str = str(candidate_val or "").strip()
            if key_str and key_str != raw_input and key_str not in candidate_keys:
                candidate_keys.append(key_str)

        if not candidate_keys:
            raise original_not_found from None

        overview = None
        resolved_key = None
        simulated = False
        last_not_found: GenRankNotFoundError | None = None

        for key_str in candidate_keys:
            if simulate_next and key_str in mock_data.MOCK_NEXT_WEEK_OVERVIEWS:
                overview = copy.deepcopy(mock_data.MOCK_NEXT_WEEK_OVERVIEWS[key_str])
                resolved_key = key_str
                simulated = True
                break
            try:
                overview = adapter.get_overview(key_str)
                resolved_key = key_str
                stale = stale or bool(overview.get("_stale"))
                break
            except GenRankNotFoundError as exc:
                last_not_found = exc

        if overview is None or resolved_key is None:
            raise (last_not_found or original_not_found) from None

        ent_meta = (
            overview.get("entity")
            if isinstance(overview.get("entity"), dict)
            else {}
        )
        resolved_info = {
            "input": raw_input,
            "resolved_id": resolved_key,
            "id": ent_meta.get("id") or matched_entity.get("id") or resolved_key,
            "slug": ent_meta.get("slug") or matched_entity.get("slug"),
            "name": ent_meta.get("name") or matched_entity.get("name"),
            "matched_by": matched_by,
        }
        return resolved_key, overview, stale, simulated, resolved_info


def _extract_canonical_entity_keys(
    resolved_key: str,
    overview: dict[str, Any],
) -> set[str]:
    keys: set[str] = set()
    if resolved_key:
        keys.add(resolved_key)
    ent = overview.get("entity")
    if isinstance(ent, dict):
        for field in ("id", "slug"):
            val = str(ent.get(field) or "").strip()
            if val:
                keys.add(val)
    return keys


def run_diagnosis_pipeline(
    adapter: GenRankAdapter,
    mode: str,
    me_id: str,
    rival_id: str,
    requested_category: str | None = None,
    simulate_next_requested: bool = False,
) -> dict[str, Any]:
    """기존 /api/diagnose 및 /api/llm/* 가 공유하는 진단 파이프라인."""
    me_id = str(me_id or "").strip()
    rival_id = str(rival_id or "").strip()
    _validate_brand_pair(me_id, rival_id)

    simulate_next = mode == "mock" and simulate_next_requested
    stale = False
    extra_partial: list[str] = []

    (
        resolved_me_id,
        me_overview,
        me_stale,
        me_simulated,
        me_resolved_info,
    ) = _resolve_and_fetch_overview(adapter, me_id, "me", simulate_next)

    (
        resolved_rival_id,
        rival_overview,
        rival_stale,
        rival_simulated,
        rival_resolved_info,
    ) = _resolve_and_fetch_overview(adapter, rival_id, "rival", simulate_next)

    stale = stale or me_stale or rival_stale
    simulated_next_week = me_simulated or rival_simulated

    if _extract_canonical_entity_keys(resolved_me_id, me_overview) & _extract_canonical_entity_keys(
        resolved_rival_id, rival_overview
    ):
        raise _RequestError(
            "내 브랜드와 경쟁사는 서로 다른 브랜드를 선택해 주세요.",
            "SAME_ENTITY",
            HTTPStatus.BAD_REQUEST,
        )

    category_key = _pick_category_key(me_overview, rival_overview, requested_category)

    matrix: dict[str, Any] | None = None
    citations: dict[str, Any] | None = None
    category_questions: dict[str, Any] | None = None
    if category_key:
        try:
            matrix = adapter.get_matrix(
                category_key, pin_ids=[resolved_me_id, resolved_rival_id]
            )
            stale = stale or bool(matrix.get("_stale"))
        except GenRankAuthError:
            raise
        except GenRankError:
            extra_partial.append("matrix_fetch_failed")

        try:
            citations = adapter.get_citations(category_key, urls=3)
            stale = stale or bool(citations.get("_stale"))
        except GenRankAuthError:
            raise
        except GenRankError:
            extra_partial.append("citations_fetch_failed")

        try:
            category_questions = adapter.get_category_questions(category_key)
            stale = stale or bool(category_questions.get("_stale"))
        except GenRankAuthError:
            raise
        except GenRankError:
            extra_partial.append("category_questions_fetch_failed")

    if simulated_next_week:
        week_start = mock_data.MOCK_NEXT_WEEK_START
        run_status = "completed"
    else:
        runs, runs_stale = _get_runs_safe(adapter)
        stale = stale or runs_stale
        week_start, run_status = _extract_run_info(
            runs, fallback_overviews=[me_overview, rival_overview]
        )

    report = diagnose(
        me_overview=me_overview,
        rival_overview=rival_overview,
        matrix=matrix,
        citations=citations,
        category_key=category_key,
        category_questions=category_questions,
    )

    # 상위 뺏긴 질문 최대 3건의 주간 이력(GET /questions/{slug}/history) best-effort 조회
    missing_qs = (report.get("evidence") or {}).get("missing_questions") or []
    top_history_slugs = [
        str(q.get("slug")).strip()
        for q in missing_qs[:3]
        if isinstance(q, dict) and str(q.get("slug") or "").strip()
    ]
    if top_history_slugs:
        fetched_histories: dict[str, dict[str, Any]] = {}
        for q_slug in top_history_slugs:
            try:
                hist = adapter.get_question_history(q_slug, weeks=4)
                if isinstance(hist, dict):
                    stale = stale or bool(hist.get("_stale"))
                    if hist.get("points"):
                        fetched_histories[q_slug] = hist
            except GenRankAuthError:
                raise
            except GenRankError:
                continue
        if fetched_histories:
            attach_question_histories(report, fetched_histories)

    if extra_partial:
        merged_partial = list(dict.fromkeys(report["partial"] + extra_partial))
        report["partial"] = merged_partial
        report["is_partial"] = True

    resolved_inputs: dict[str, dict[str, Any]] = {}
    if me_resolved_info is not None:
        resolved_inputs["me"] = me_resolved_info
    if rival_resolved_info is not None:
        resolved_inputs["rival"] = rival_resolved_info

    payload: dict[str, Any] = {
        "mode": mode,
        "week_start": week_start,
        "run_status": run_status,
        "source": SOURCE_ATTRIBUTION,
        "stale": stale,
        "simulated_next_week": simulated_next_week,
        "diagnosis": report,
    }
    if resolved_inputs:
        payload["resolved_inputs"] = resolved_inputs
    return payload


def _build_diagnosis_summary(report: dict[str, Any]) -> dict[str, Any]:
    omission_codes = [
        str(item.get("code"))
        for item in report.get("omission_types", [])
        if isinstance(item, dict) and item.get("code")
    ]
    return {
        "me": report.get("me"),
        "rival": report.get("rival"),
        "category": report.get("category"),
        "status": report.get("status"),
        "headline": report.get("headline"),
        "omission_codes": omission_codes,
        "mission_count": len(report.get("missions", [])),
        "is_partial": bool(report.get("is_partial")),
        "partial": list(report.get("partial", [])),
    }


def _parse_bool_flag(value: Any) -> bool:
    if isinstance(value, bool):
        return value
    if isinstance(value, (int, float)):
        return bool(value)
    if isinstance(value, str):
        return value.strip().lower() in ("1", "true", "yes")
    return False


class DiagnosisHTTPServer(ThreadingHTTPServer):
    """어댑터·모드·LLM 클라이언트·캐시·호출 제한기를 보유하는 멀티스레드 HTTP 서버."""

    allow_reuse_address = True

    def __init__(
        self,
        server_address: tuple[str, int],
        adapter: GenRankAdapter,
        mode: str,
        static_dir: Path = STATIC_DIR,
        llm_client: LLMClient | None = None,
        llm_cache: LLMResponseCache | None = None,
        rate_limiter: LLMRateLimiter | None = None,
        trust_proxy: bool | None = None,
        trust_proxy_hops: int | None = None,
        source_page_opener: Callable[..., Any] | None = None,
        source_resolver: Callable[..., Any] | None = None,
        env: Mapping[str, str] | None = None,
    ) -> None:
        self.adapter = adapter
        self.mode = mode
        self.static_dir = static_dir.resolve()
        self.llm_client = llm_client
        self.llm_cache = llm_cache if llm_cache is not None else LLMResponseCache(env=env)
        self.rate_limiter = rate_limiter if rate_limiter is not None else LLMRateLimiter(env=env)
        self.trust_proxy = (
            bool(trust_proxy) if trust_proxy is not None else is_trust_proxy_enabled(env=env)
        )
        self.trust_proxy_hops = (
            max(1, min(10, int(trust_proxy_hops)))
            if trust_proxy_hops is not None
            else get_trust_proxy_hops(env=env)
        )
        self.source_page_opener = source_page_opener
        self.source_resolver = source_resolver
        super().__init__(server_address, DiagnosisRequestHandler)


class DiagnosisRequestHandler(BaseHTTPRequestHandler):
    """정적 화면 및 /api/* 엔드포인트 요청 처리기."""

    server: DiagnosisHTTPServer

    def log_message(self, format: str, *args: Any) -> None:  # noqa: A002
        # 요청 경로와 상태 코드만 간결히 출력 (민감 정보 미포함)
        msg = format % args
        print(f"[server] {self.address_string()} {msg}")

    def _send_json(
        self,
        payload: dict[str, Any],
        status: int = HTTPStatus.OK,
        extra_headers: dict[str, str] | None = None,
    ) -> None:
        body = json.dumps(payload, ensure_ascii=False).encode("utf-8")
        self.send_response(status)
        self.send_header("Content-Type", "application/json; charset=utf-8")
        self.send_header("Content-Length", str(len(body)))
        self.send_header("Cache-Control", "no-store")
        self.send_header("X-Content-Type-Options", "nosniff")
        if extra_headers:
            for k, v in extra_headers.items():
                self.send_header(str(k), str(v))
        self.end_headers()
        self.wfile.write(body)

    def _send_error_json(
        self,
        message: str,
        code: str,
        status: int = HTTPStatus.BAD_REQUEST,
        extra: dict[str, Any] | None = None,
        extra_headers: dict[str, str] | None = None,
    ) -> None:
        payload: dict[str, Any] = {"error": message, "code": code}
        if extra:
            payload.update(extra)
        self._send_json(payload, status=status, extra_headers=extra_headers)

    def _send_llm_error(self, exc: LLMError) -> None:
        extra: dict[str, Any] = {}
        extra_headers: dict[str, str] = {}
        if isinstance(exc.details, dict):
            extra.update(exc.details)
        if exc.retry_after:
            extra["retry_after"] = exc.retry_after
            extra_headers["Retry-After"] = str(exc.retry_after)
        self._send_error_json(
            exc.message,
            exc.code,
            exc.status_code,
            extra=extra or None,
            extra_headers=extra_headers or None,
        )

    def _get_client_ip(self) -> str:
        remote_addr = self.client_address[0] if self.client_address else ""
        return extract_client_ip(
            remote_addr,
            self.headers,
            trust_proxy=self.server.trust_proxy,
            trust_proxy_hops=self.server.trust_proxy_hops,
        )

    def _get_llm_status(self) -> dict[str, Any]:
        if self.server.llm_client is not None:
            return self.server.llm_client.status()
        return get_llm_status()

    def _read_json_body(self, max_bytes: int = MAX_POST_BODY_BYTES) -> dict[str, Any]:
        raw_len = self.headers.get("Content-Length")
        if raw_len is None:
            raise _RequestError(
                "요청 본문 길이(Content-Length)가 필요합니다.",
                "LENGTH_REQUIRED",
                HTTPStatus.LENGTH_REQUIRED,
            )
        try:
            content_length = int(raw_len.strip())
        except ValueError:
            raise _RequestError(
                "Content-Length 헤더가 올바르지 않습니다.",
                "VALIDATION_ERROR",
                HTTPStatus.BAD_REQUEST,
            ) from None

        if content_length < 0:
            raise _RequestError(
                "Content-Length 헤더가 올바르지 않습니다.",
                "VALIDATION_ERROR",
                HTTPStatus.BAD_REQUEST,
            )
        if content_length > max_bytes:
            raise _RequestError(
                f"요청 본문이 허용 크기({max_bytes}바이트)를 초과했습니다.",
                "PAYLOAD_TOO_LARGE",
                HTTPStatus.REQUEST_ENTITY_TOO_LARGE,
            )
        if content_length == 0:
            raise _RequestError(
                "JSON 요청 본문이 비어 있습니다.",
                "INVALID_JSON",
                HTTPStatus.BAD_REQUEST,
            )

        raw_bytes = self.rfile.read(content_length)
        if len(raw_bytes) > max_bytes:
            raise _RequestError(
                f"요청 본문이 허용 크기({max_bytes}바이트)를 초과했습니다.",
                "PAYLOAD_TOO_LARGE",
                HTTPStatus.REQUEST_ENTITY_TOO_LARGE,
            )

        try:
            parsed = json.loads(raw_bytes.decode("utf-8"))
        except (UnicodeDecodeError, ValueError):
            raise _RequestError(
                "요청 본문이 올바른 JSON 형식이 아닙니다.",
                "INVALID_JSON",
                HTTPStatus.BAD_REQUEST,
            ) from None

        if not isinstance(parsed, dict):
            raise _RequestError(
                "JSON 요청 본문은 객체 형태여야 합니다.",
                "INVALID_JSON",
                HTTPStatus.BAD_REQUEST,
            )
        return parsed

    def _serve_file(self, file_path: Path) -> None:
        resolved = file_path.resolve()
        try:
            resolved.relative_to(self.server.static_dir)
        except ValueError:
            self._send_error_json("접근할 수 없는 경로입니다.", "FORBIDDEN", HTTPStatus.FORBIDDEN)
            return

        if not resolved.is_file():
            self._send_error_json("요청한 파일을 찾을 수 없습니다.", "NOT_FOUND", HTTPStatus.NOT_FOUND)
            return

        suffix = resolved.suffix.lower()
        content_type = MIME_OVERRIDES.get(suffix)
        if content_type is None:
            guessed, _ = mimetypes.guess_type(str(resolved))
            content_type = guessed or "application/octet-stream"

        try:
            data = resolved.read_bytes()
        except OSError:
            self._send_error_json("파일을 읽을 수 없습니다.", "INTERNAL_ERROR", HTTPStatus.INTERNAL_SERVER_ERROR)
            return

        self.send_response(HTTPStatus.OK)
        self.send_header("Content-Type", content_type)
        self.send_header("Content-Length", str(len(data)))
        self.send_header("X-Content-Type-Options", "nosniff")
        self.end_headers()
        self.wfile.write(data)

    def do_GET(self) -> None:  # noqa: N802
        parsed = urllib.parse.urlsplit(self.path)
        path = parsed.path
        params = urllib.parse.parse_qs(parsed.query, keep_blank_values=False)

        if path == "/" or path == "/index.html":
            self._serve_file(self.server.static_dir / "index.html")
            return

        if path.startswith("/static/"):
            rel = urllib.parse.unquote(path[len("/static/") :])
            self._serve_file(self.server.static_dir / rel)
            return

        if path == "/healthz":
            # 배포 플랫폼 헬스체크용: 외부 API를 호출하지 않는 경량 응답
            self._send_json({"status": "ok", "mode": self.server.mode})
            return

        if path == "/api/status":
            self._handle_status()
            return

        if path == "/api/search":
            self._handle_search(params)
            return

        if path == "/api/categories":
            self._handle_categories(params)
            return

        if path == "/api/diagnose":
            self._handle_diagnose(params)
            return

        self._send_error_json("존재하지 않는 경로입니다.", "NOT_FOUND", HTTPStatus.NOT_FOUND)

    def do_POST(self) -> None:  # noqa: N802
        parsed = urllib.parse.urlsplit(self.path)
        path = parsed.path

        if path == "/api/llm/analyze":
            self._handle_llm_analyze()
            return

        if path == "/api/llm/asset":
            self._handle_llm_asset()
            return

        if path == "/api/llm/source":
            self._handle_llm_source()
            return

        self._send_error_json("존재하지 않는 경로입니다.", "NOT_FOUND", HTTPStatus.NOT_FOUND)

    def _handle_status(self) -> None:
        try:
            runs, stale = _get_runs_safe(self.server.adapter)
            week_start, run_status = _extract_run_info(runs)
            payload: dict[str, Any] = {
                "mode": self.server.mode,
                "week_start": week_start,
                "run_status": run_status,
                "source": SOURCE_ATTRIBUTION,
                "stale": stale,
                "llm": self._get_llm_status(),
            }
            if self.server.mode == "mock":
                payload["example_pair"] = {
                    "me": {"id": "ent_example_haetsal", "name": "햇살치킨"},
                    "rival": {"id": "ent_example_dalbit", "name": "달빛치킨"},
                    "category": "food-franchise-chicken",
                }
            else:
                payload["live_example_pairs"] = copy.deepcopy(list(LIVE_EXAMPLE_PAIRS))
            self._send_json(payload)
        except GenRankError as exc:
            self._send_error_json(exc.message, exc.code, exc.status_code)
        except Exception:
            self._send_error_json(
                "상태 정보를 불러오는 중 오류가 발생했습니다.",
                "INTERNAL_ERROR",
                HTTPStatus.INTERNAL_SERVER_ERROR,
            )

    def _handle_search(self, params: dict[str, list[str]]) -> None:
        q = (params.get("q") or [""])[0].strip()
        region_id = (params.get("region_id") or [None])[0]
        raw_limit = (params.get("limit") or ["10"])[0]
        try:
            limit = max(1, min(20, int(raw_limit)))
        except ValueError:
            limit = 10

        try:
            search_res = self.server.adapter.search_entities(q=q, limit=limit, region_id=region_id)
            runs, runs_stale = _get_runs_safe(self.server.adapter)
            week_start, _ = _extract_run_info(runs)

            entities = search_res.get("entities")
            if not isinstance(entities, list):
                entities = []

            self._send_json(
                {
                    "mode": self.server.mode,
                    "week_start": week_start,
                    "source": SOURCE_ATTRIBUTION,
                    "query": q,
                    "entities": entities,
                    "stale": bool(search_res.get("_stale")) or runs_stale,
                }
            )
        except GenRankError as exc:
            self._send_error_json(exc.message, exc.code, exc.status_code)
        except Exception:
            self._send_error_json(
                "브랜드 검색 중 오류가 발생했습니다.",
                "INTERNAL_ERROR",
                HTTPStatus.INTERNAL_SERVER_ERROR,
            )

    def _handle_categories(self, params: dict[str, list[str]]) -> None:
        q = (params.get("q") or [""])[0].strip()
        raw_limit = (params.get("limit") or ["8"])[0]
        try:
            limit = max(1, min(20, int(raw_limit)))
        except ValueError:
            limit = 8

        try:
            cat_res = self.server.adapter.search_categories(q=q, limit=limit)
            raw_cats = cat_res.get("categories")
            if not isinstance(raw_cats, list):
                raw_cats = []
            self._send_json(
                {
                    "mode": self.server.mode,
                    "source": SOURCE_ATTRIBUTION,
                    "query": q,
                    "categories": raw_cats,
                    "stale": bool(cat_res.get("_stale")),
                }
            )
        except GenRankError as exc:
            self._send_error_json(exc.message, exc.code, exc.status_code)
        except Exception:
            self._send_error_json(
                "카테고리 목록을 불러오는 중 오류가 발생했습니다.",
                "INTERNAL_ERROR",
                HTTPStatus.INTERNAL_SERVER_ERROR,
            )

    @staticmethod
    def _canonical_entity_id(report: dict[str, Any], role: str, fallback: str) -> str:
        ent = report.get(role)
        if isinstance(ent, dict):
            cid = str(ent.get("id") or ent.get("slug") or "").strip()
            if cid:
                return cid
        return str(fallback or "").strip()

    def _handle_diagnose(self, params: dict[str, list[str]]) -> None:
        me_id = (params.get("me") or [""])[0].strip()
        rival_id = (params.get("rival") or [""])[0].strip()
        requested_category = (params.get("category") or [""])[0].strip() or None
        raw_simulate_next = (params.get("simulate_next") or [""])[0].strip().lower()
        simulate_next_requested = raw_simulate_next in ("1", "true", "yes")

        try:
            payload = run_diagnosis_pipeline(
                adapter=self.server.adapter,
                mode=self.server.mode,
                me_id=me_id,
                rival_id=rival_id,
                requested_category=requested_category,
                simulate_next_requested=simulate_next_requested,
            )
            self._send_json(payload)
        except _RequestError as exc:
            self._send_error_json(exc.message, exc.code, exc.status, extra=exc.extra)
        except GenRankError as exc:
            self._send_error_json(exc.message, exc.code, exc.status_code)
        except Exception:
            self._send_error_json(
                "미션 보드를 생성하는 중 서버 오류가 발생했습니다.",
                "INTERNAL_ERROR",
                HTTPStatus.INTERNAL_SERVER_ERROR,
            )

    def _handle_llm_analyze(self) -> None:
        client_ip = self._get_client_ip()
        ip_charged = False
        server_charged = False
        try:
            body = self._read_json_body()
            me_id = str(body.get("me") or "").strip()
            rival_id = str(body.get("rival") or "").strip()
            requested_category = str(body.get("category") or "").strip() or None
            simulate_next_requested = _parse_bool_flag(body.get("simulate_next"))

            _validate_brand_pair(me_id, rival_id)

            llm_status = self._get_llm_status()
            if not llm_status.get("configured"):
                raise LLMNotConfiguredError()

            pipeline = run_diagnosis_pipeline(
                adapter=self.server.adapter,
                mode=self.server.mode,
                me_id=me_id,
                rival_id=rival_id,
                requested_category=requested_category,
                simulate_next_requested=simulate_next_requested,
            )
            report = pipeline["diagnosis"]
            resolved_category = (
                (report.get("category") or {}).get("key")
                if isinstance(report.get("category"), dict)
                else requested_category
            )
            canonical_me = self._canonical_entity_id(report, "me", me_id)
            canonical_rival = self._canonical_entity_id(report, "rival", rival_id)

            cache_key = build_llm_cache_key(
                feature="analyze",
                me=canonical_me,
                rival=canonical_rival,
                category=resolved_category,
                week_start=pipeline["week_start"],
                mode=pipeline["mode"],
                simulated_next_week=pipeline["simulated_next_week"],
                provider=llm_status.get("provider"),
                model=llm_status.get("model"),
            )
            cached = self.server.llm_cache.get(cache_key)
            if cached is not None:
                # 캐시 히트는 일일 IP/서버 한도를 소모하지 않고 경량 분당 속도 제한만 적용
                self.server.rate_limiter.check_and_record_ip_minute_only(client_ip)
                cached["cached"] = True
                self._send_json(cached)
                return

            self.server.rate_limiter.check_and_record_ip(client_ip)
            ip_charged = True
            self.server.rate_limiter.consume_server_daily()
            server_charged = True
            analysis = analyze_with_llm(report, client=self.server.llm_client)

            response_payload = {
                "mode": pipeline["mode"],
                "week_start": pipeline["week_start"],
                "run_status": pipeline["run_status"],
                "source": pipeline["source"],
                "stale": pipeline["stale"],
                "llm": analysis["llm"],
                "analysis": analysis,
                "diagnosis_summary": _build_diagnosis_summary(report),
            }
            self.server.llm_cache.set(cache_key, response_payload)
            self._send_json({**response_payload, "cached": False})
        except _RequestError as exc:
            if server_charged:
                self.server.rate_limiter.refund_server_daily()
            if ip_charged:
                self.server.rate_limiter.refund_ip(client_ip)
            self._send_error_json(exc.message, exc.code, exc.status, extra=exc.extra)
        except LLMError as exc:
            if server_charged:
                self.server.rate_limiter.refund_server_daily()
            if ip_charged:
                self.server.rate_limiter.refund_ip(client_ip)
            self._send_llm_error(exc)
        except GenRankError as exc:
            if server_charged:
                self.server.rate_limiter.refund_server_daily()
            if ip_charged:
                self.server.rate_limiter.refund_ip(client_ip)
            self._send_error_json(exc.message, exc.code, exc.status_code)
        except Exception:
            if server_charged:
                self.server.rate_limiter.refund_server_daily()
            if ip_charged:
                self.server.rate_limiter.refund_ip(client_ip)
            self._send_error_json(
                "LLM 분석을 생성하는 중 서버 오류가 발생했습니다.",
                "INTERNAL_ERROR",
                HTTPStatus.INTERNAL_SERVER_ERROR,
            )

    def _handle_llm_asset(self) -> None:
        client_ip = self._get_client_ip()
        ip_charged = False
        server_charged = False
        try:
            body = self._read_json_body()
            me_id = str(body.get("me") or "").strip()
            rival_id = str(body.get("rival") or "").strip()
            requested_category = str(body.get("category") or "").strip() or None
            mission_id = str(body.get("mission_id") or "").strip() or None
            question_slug = str(body.get("question_slug") or "").strip() or None
            asset_type = str(body.get("asset_type") or "").strip().lower()
            simulate_next_requested = _parse_bool_flag(body.get("simulate_next"))

            _validate_brand_pair(me_id, rival_id)

            if not mission_id and not question_slug:
                raise _RequestError(
                    "콘텐츠를 생성할 미션(mission_id 또는 question_slug)을 지정해 주세요.",
                    "VALIDATION_ERROR",
                    HTTPStatus.BAD_REQUEST,
                )
            if asset_type not in VALID_ASSET_TYPES:
                raise _RequestError(
                    f"지원하지 않는 asset_type입니다. 가능한 값: {', '.join(VALID_ASSET_TYPES)}",
                    "INVALID_ASSET_TYPE",
                    HTTPStatus.BAD_REQUEST,
                )

            llm_status = self._get_llm_status()
            if not llm_status.get("configured"):
                raise LLMNotConfiguredError()

            pipeline = run_diagnosis_pipeline(
                adapter=self.server.adapter,
                mode=self.server.mode,
                me_id=me_id,
                rival_id=rival_id,
                requested_category=requested_category,
                simulate_next_requested=simulate_next_requested,
            )
            report = pipeline["diagnosis"]
            target_mission = find_target_mission(report, mission_id, question_slug)
            if target_mission is None:
                raise LLMValidationError(
                    "지정한 미션을 현재 진단 결과에서 찾을 수 없습니다.",
                    code="MISSION_NOT_FOUND",
                    status_code=404,
                )

            resolved_category = (
                (report.get("category") or {}).get("key")
                if isinstance(report.get("category"), dict)
                else requested_category
            )
            canonical_me = self._canonical_entity_id(report, "me", me_id)
            canonical_rival = self._canonical_entity_id(report, "rival", rival_id)
            canonical_mission_id = str(target_mission.get("id") or mission_id or "").strip() or None
            canonical_slug = str(target_mission.get("question_slug") or question_slug or "").strip() or None

            cache_key = build_llm_cache_key(
                feature="asset",
                me=canonical_me,
                rival=canonical_rival,
                category=resolved_category,
                week_start=pipeline["week_start"],
                mode=pipeline["mode"],
                simulated_next_week=pipeline["simulated_next_week"],
                provider=llm_status.get("provider"),
                model=llm_status.get("model"),
                mission_id=canonical_mission_id,
                question_slug=canonical_slug,
                asset_type=asset_type,
            )
            cached = self.server.llm_cache.get(cache_key)
            if cached is not None:
                self.server.rate_limiter.check_and_record_ip_minute_only(client_ip)
                cached["cached"] = True
                self._send_json(cached)
                return

            self.server.rate_limiter.check_and_record_ip(client_ip)
            ip_charged = True
            self.server.rate_limiter.consume_server_daily()
            server_charged = True
            asset = generate_asset_with_llm(
                report,
                mission_id=canonical_mission_id,
                question_slug=canonical_slug,
                asset_type=asset_type,
                client=self.server.llm_client,
            )

            response_payload = {
                "mode": pipeline["mode"],
                "week_start": pipeline["week_start"],
                "run_status": pipeline["run_status"],
                "source": pipeline["source"],
                "stale": pipeline["stale"],
                "llm": asset["llm"],
                "asset": asset,
                "diagnosis_summary": _build_diagnosis_summary(report),
            }
            self.server.llm_cache.set(cache_key, response_payload)
            self._send_json({**response_payload, "cached": False})
        except _RequestError as exc:
            if server_charged:
                self.server.rate_limiter.refund_server_daily()
            if ip_charged:
                self.server.rate_limiter.refund_ip(client_ip)
            self._send_error_json(exc.message, exc.code, exc.status, extra=exc.extra)
        except LLMError as exc:
            if server_charged:
                self.server.rate_limiter.refund_server_daily()
            if ip_charged:
                self.server.rate_limiter.refund_ip(client_ip)
            self._send_llm_error(exc)
        except GenRankError as exc:
            if server_charged:
                self.server.rate_limiter.refund_server_daily()
            if ip_charged:
                self.server.rate_limiter.refund_ip(client_ip)
            self._send_error_json(exc.message, exc.code, exc.status_code)
        except Exception:
            if server_charged:
                self.server.rate_limiter.refund_server_daily()
            if ip_charged:
                self.server.rate_limiter.refund_ip(client_ip)
            self._send_error_json(
                "실행 콘텐츠 초안을 생성하는 중 서버 오류가 발생했습니다.",
                "INTERNAL_ERROR",
                HTTPStatus.INTERNAL_SERVER_ERROR,
            )

    def _handle_llm_source(self) -> None:
        client_ip = self._get_client_ip()
        ip_charged = False
        server_charged = False
        try:
            body = self._read_json_body()
            me_id = str(body.get("me") or "").strip()
            rival_id = str(body.get("rival") or "").strip()
            requested_category = str(body.get("category") or "").strip() or None
            url = str(body.get("url") or "").strip()
            simulate_next_requested = _parse_bool_flag(body.get("simulate_next"))

            _validate_brand_pair(me_id, rival_id)
            if not url:
                raise _RequestError(
                    "해부할 인용 페이지 URL(url)을 지정해 주세요.",
                    "VALIDATION_ERROR",
                    HTTPStatus.BAD_REQUEST,
                )

            llm_status = self._get_llm_status()
            if not llm_status.get("configured"):
                raise LLMNotConfiguredError()

            pipeline = run_diagnosis_pipeline(
                adapter=self.server.adapter,
                mode=self.server.mode,
                me_id=me_id,
                rival_id=rival_id,
                requested_category=requested_category,
                simulate_next_requested=simulate_next_requested,
            )
            report = pipeline["diagnosis"]
            cited_page = check_source_url_allowed(report, url, mode=pipeline["mode"])
            matched_url = str(cited_page.get("url") or "").strip()

            resolved_category = (
                (report.get("category") or {}).get("key")
                if isinstance(report.get("category"), dict)
                else requested_category
            )
            canonical_me = self._canonical_entity_id(report, "me", me_id)
            canonical_rival = self._canonical_entity_id(report, "rival", rival_id)
            cache_key = build_llm_cache_key(
                feature="source",
                me=canonical_me,
                rival=canonical_rival,
                category=resolved_category,
                week_start=pipeline["week_start"],
                mode=pipeline["mode"],
                simulated_next_week=pipeline["simulated_next_week"],
                provider=llm_status.get("provider"),
                model=llm_status.get("model"),
                url=matched_url,
            )
            cached = self.server.llm_cache.get(cache_key)
            if cached is not None:
                self.server.rate_limiter.check_and_record_ip_minute_only(client_ip)
                cached["cached"] = True
                self._send_json(cached)
                return

            # 서버 일일 한도 초과 시 외부 페이지 수집 자체를 생략
            self.server.rate_limiter.check_server_daily_available()
            self.server.rate_limiter.check_and_record_ip(client_ip)
            ip_charged = True

            fetched_page = fetch_source_page(
                matched_url,
                opener=self.server.source_page_opener,
                resolver=self.server.source_resolver,
            )

            self.server.rate_limiter.consume_server_daily()
            server_charged = True
            source_analysis = analyze_source_with_llm(
                report,
                matched_url,
                mode=pipeline["mode"],
                client=self.server.llm_client,
                fetched_page=fetched_page,
            )

            response_payload = {
                "mode": pipeline["mode"],
                "week_start": pipeline["week_start"],
                "run_status": pipeline["run_status"],
                "source": pipeline["source"],
                "stale": pipeline["stale"],
                "llm": source_analysis["llm"],
                "source_analysis": source_analysis,
                "diagnosis_summary": _build_diagnosis_summary(report),
            }
            self.server.llm_cache.set(cache_key, response_payload)
            self._send_json({**response_payload, "cached": False})
        except _RequestError as exc:
            if server_charged:
                self.server.rate_limiter.refund_server_daily()
            if ip_charged:
                self.server.rate_limiter.refund_ip(client_ip)
            self._send_error_json(exc.message, exc.code, exc.status, extra=exc.extra)
        except LLMError as exc:
            if server_charged:
                self.server.rate_limiter.refund_server_daily()
            if ip_charged:
                self.server.rate_limiter.refund_ip(client_ip)
            self._send_llm_error(exc)
        except GenRankError as exc:
            if server_charged:
                self.server.rate_limiter.refund_server_daily()
            if ip_charged:
                self.server.rate_limiter.refund_ip(client_ip)
            self._send_error_json(exc.message, exc.code, exc.status_code)
        except Exception:
            if server_charged:
                self.server.rate_limiter.refund_server_daily()
            if ip_charged:
                self.server.rate_limiter.refund_ip(client_ip)
            self._send_error_json(
                "인용 출처 페이지를 해부하는 중 서버 오류가 발생했습니다.",
                "INTERNAL_ERROR",
                HTTPStatus.INTERNAL_SERVER_ERROR,
            )


def create_server(
    host: str = "0.0.0.0",
    port: int = 8000,
    adapter: GenRankAdapter | None = None,
    mode: str | None = None,
    llm_client: LLMClient | None = None,
    llm_cache: LLMResponseCache | None = None,
    rate_limiter: LLMRateLimiter | None = None,
    trust_proxy: bool | None = None,
    trust_proxy_hops: int | None = None,
    source_page_opener: Callable[..., Any] | None = None,
    source_resolver: Callable[..., Any] | None = None,
    env: Mapping[str, str] | None = None,
) -> DiagnosisHTTPServer:
    """HTTP 서버 인스턴스를 생성."""
    if adapter is None:
        adapter, detected_mode = get_adapter()
        mode = mode or detected_mode
    else:
        mode = mode or getattr(adapter, "mode", "mock")
    return DiagnosisHTTPServer(
        (host, port),
        adapter=adapter,
        mode=mode,
        llm_client=llm_client,
        llm_cache=llm_cache,
        rate_limiter=rate_limiter,
        trust_proxy=trust_proxy,
        trust_proxy_hops=trust_proxy_hops,
        source_page_opener=source_page_opener,
        source_resolver=source_resolver,
        env=env,
    )


def main() -> None:
    host = os.environ.get("HOST", "0.0.0.0")
    raw_port = os.environ.get("PORT", "8000")
    try:
        port = int(raw_port)
    except ValueError:
        port = 8000

    httpd = create_server(host=host, port=port)
    llm_info = get_llm_status()
    llm_summary = (
        f"{llm_info['provider']}/{llm_info['model']}"
        if llm_info["configured"]
        else "unconfigured"
    )
    print(
        f"뺏긴 질문 되찾기(GenRank 미션 보드) 서버 시작: http://{host}:{port} "
        f"(mode={httpd.mode}, llm={llm_summary})"
    )
    try:
        httpd.serve_forever()
    except KeyboardInterrupt:
        print("\n서버를 종료합니다.")
    finally:
        httpd.server_close()


if __name__ == "__main__":
    main()
