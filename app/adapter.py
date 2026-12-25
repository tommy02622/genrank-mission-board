"""GenRank API 어댑터(Mock / Live) 및 파일 캐시·ETag·오류 폴백 구현."""

from __future__ import annotations

import copy
import hashlib
import json
import os
import tempfile
import threading
import time
import urllib.error
import urllib.parse
import urllib.request
from abc import ABC, abstractmethod
from pathlib import Path
from typing import Any, Callable

from app import mock_data

BASE_URL = "https://www.genrank.com/api/v2"
DEFAULT_TTL_SECONDS = 6 * 60 * 60  # 6시간
RUNS_TTL_SECONDS = 60  # /runs는 60초
DEFAULT_TIMEOUT_SECONDS = 12.0
DEFAULT_CACHE_DIR = Path(__file__).resolve().parent.parent / ".cache"
DEFAULT_MAX_CACHE_FILES = 500
MAX_ENTITY_MERGE_REDIRECTS = 2


class GenRankError(Exception):
    """GenRank API 호출 관련 기본 예외."""

    def __init__(
        self,
        message: str,
        code: str = "GENRANK_ERROR",
        status_code: int = 502,
        retry_after: str | None = None,
    ) -> None:
        super().__init__(message)
        self.message = message
        self.code = code
        self.status_code = status_code
        self.retry_after = retry_after


class GenRankAuthError(GenRankError):
    """인증 또는 권한 오류(401/403, 키 누락)."""

    def __init__(
        self,
        message: str = "GenRank API 인증에 실패했습니다. API 키 설정을 확인해 주세요.",
        code: str = "UNAUTHORIZED",
        status_code: int = 401,
    ) -> None:
        super().__init__(message, code=code, status_code=status_code)


class GenRankNotFoundError(GenRankError):
    """요청한 브랜드·카테고리를 찾을 수 없음(404/410)."""

    def __init__(
        self,
        message: str = "요청한 브랜드 또는 카테고리 데이터를 찾을 수 없습니다.",
        code: str = "NOT_FOUND",
        status_code: int = 404,
    ) -> None:
        super().__init__(message, code=code, status_code=status_code)


class GenRankValidationError(GenRankError):
    """잘못된 요청 파라미터(400)."""

    def __init__(
        self,
        message: str = "요청 파라미터가 올바르지 않습니다.",
        code: str = "VALIDATION_ERROR",
        status_code: int = 400,
    ) -> None:
        super().__init__(message, code=code, status_code=status_code)


class GenRankRateLimitError(GenRankError):
    """호출 한도 초과(429)."""

    def __init__(
        self,
        message: str = "GenRank API 호출 한도에 도달했습니다. 잠시 후 다시 시도해 주세요.",
        code: str = "RATE_LIMITED",
        status_code: int = 429,
        retry_after: str | None = None,
    ) -> None:
        super().__init__(
            message,
            code=code,
            status_code=status_code,
            retry_after=retry_after,
        )


class GenRankUnavailableError(GenRankError):
    """일시적 장애 또는 네트워크 오류(503 등)."""

    def __init__(
        self,
        message: str = "GenRank API에 일시적으로 연결할 수 없습니다. 잠시 후 다시 시도해 주세요.",
        code: str = "UNAVAILABLE",
        status_code: int = 503,
        retry_after: str | None = None,
    ) -> None:
        super().__init__(
            message,
            code=code,
            status_code=status_code,
            retry_after=retry_after,
        )


def _sanitize_text(text: str, secret: str | None) -> str:
    """예외·로그 문자열에서 API 키가 절대 노출되지 않도록 마스킹."""
    cleaned = str(text or "")
    if secret:
        cleaned = cleaned.replace(secret, "[REDACTED]")
    return cleaned


def _get_header_ci(headers: Any, name: str) -> str | None:
    """대소문자를 구분하지 않고 응답 헤더 값을 조회."""
    if headers is None:
        return None
    target = name.lower()
    if hasattr(headers, "items"):
        for k, v in headers.items():
            if str(k).lower() == target:
                return str(v)
    if hasattr(headers, "get"):
        val = headers.get(name) or headers.get(target)
        if val is not None:
            return str(val)
    return None


class GenRankAdapter(ABC):
    """GenRank API 데이터 조회 공통 인터페이스."""

    mode: str = "mock"

    @abstractmethod
    def search_entities(
        self,
        q: str,
        limit: int = 10,
        region_id: str | None = None,
    ) -> dict[str, Any]:
        """이름/별칭으로 브랜드 후보를 검색."""

    @abstractmethod
    def get_overview(
        self,
        entity_id: str,
        region_id: str | None = None,
    ) -> dict[str, Any]:
        """엔터티 1건의 종합 overview 조회."""

    @abstractmethod
    def get_matrix(
        self,
        category_key: str,
        pin_ids: list[str] | None = None,
        limit: int = 20,
    ) -> dict[str, Any]:
        """카테고리의 AI 서비스별 mentions/trials 매트릭스 조회."""

    @abstractmethod
    def get_citations(
        self,
        category_key: str,
        week: str | None = None,
        limit: int = 20,
        urls: int | None = 3,
    ) -> dict[str, Any]:
        """카테고리의 출처 유형·도메인 지형 조회."""

    @abstractmethod
    def get_category_questions(
        self,
        category_key: str,
        limit: int = 50,
    ) -> dict[str, Any]:
        """카테고리의 질문 목록(intent 포함) 조회."""

    @abstractmethod
    def get_runs(
        self,
        scope: str = "national",
        weeks: int = 4,
    ) -> dict[str, Any]:
        """주간 측정 런 상태 조회."""

    def get_question_history(
        self,
        question_slug: str,
        entity_id: str | None = None,
        weeks: int = 4,
    ) -> dict[str, Any]:
        """질문 1개의 주간 이력 조회 (선택적 기능, 기본 빈 결과)."""
        return {"points": []}

    def search_categories(
        self,
        q: str = "",
        limit: int = 8,
    ) -> dict[str, Any]:
        """카테고리 목록·검색 조회 (선택적 기능, 기본 빈 결과)."""
        return {"categories": []}


class MockAdapter(GenRankAdapter):
    """가상 브랜드 예시 데이터를 반환하는 오프라인 어댑터."""

    mode = "mock"

    def search_entities(
        self,
        q: str,
        limit: int = 10,
        region_id: str | None = None,
    ) -> dict[str, Any]:
        query = (q or "").strip().lower()
        if not query:
            return {"entities": []}

        matched: list[dict[str, Any]] = []
        for ent in mock_data.MOCK_ENTITIES:
            name = str(ent.get("name", "")).lower()
            slug = str(ent.get("slug", "")).lower()
            aliases = [str(a).lower() for a in ent.get("aliases", [])]

            if (
                query in name
                or query in slug
                or any(query in alias for alias in aliases)
            ):
                item = copy.deepcopy(ent)
                if query == name:
                    item["match"] = {"kind": "exact", "score": 1.0}
                elif query in name:
                    item["match"] = {"kind": "name", "score": 0.95}
                else:
                    item["match"] = {"kind": "alias", "score": 0.85}
                matched.append(item)

        return {"entities": matched[: max(1, limit)]}

    def get_overview(
        self,
        entity_id: str,
        region_id: str | None = None,
    ) -> dict[str, Any]:
        overview = mock_data.MOCK_OVERVIEWS.get(entity_id)
        if overview is None:
            raise GenRankNotFoundError(
                f"예시 데이터에서 브랜드({entity_id})를 찾을 수 없습니다."
            )
        return copy.deepcopy(overview)

    def get_matrix(
        self,
        category_key: str,
        pin_ids: list[str] | None = None,
        limit: int = 20,
    ) -> dict[str, Any]:
        matrix = mock_data.MOCK_MATRICES.get(category_key)
        if matrix is None:
            raise GenRankNotFoundError(
                f"예시 데이터에서 카테고리({category_key}) 매트릭스를 찾을 수 없습니다."
            )
        result = copy.deepcopy(matrix)
        pin_set = set(pin_ids or [])
        for row in result.get("rows", []):
            if pin_set:
                row["pinned"] = row.get("entity_id") in pin_set
        if limit > 0:
            rows = result.get("rows", [])
            pinned_rows = [r for r in rows if r.get("pinned")]
            other_rows = [r for r in rows if not r.get("pinned")]
            kept = other_rows[:limit]
            kept_ids = {r.get("entity_id") for r in kept}
            for pr in pinned_rows:
                if pr.get("entity_id") not in kept_ids:
                    kept.append(pr)
            result["rows"] = kept
        return result

    def get_citations(
        self,
        category_key: str,
        week: str | None = None,
        limit: int = 20,
        urls: int | None = 3,
    ) -> dict[str, Any]:
        citations = mock_data.MOCK_CITATIONS.get(category_key)
        if citations is None:
            raise GenRankNotFoundError(
                f"예시 데이터에서 카테고리({category_key}) 출처 데이터를 찾을 수 없습니다."
            )
        result = copy.deepcopy(citations)
        if limit > 0 and isinstance(result.get("domains"), list):
            result["domains"] = result["domains"][:limit]
        if urls is not None and isinstance(result.get("domains"), list):
            max_urls = max(0, int(urls))
            for dom in result["domains"]:
                if isinstance(dom, dict) and isinstance(dom.get("urls"), list):
                    dom["urls"] = dom["urls"][:max_urls]
        return result

    def get_category_questions(
        self,
        category_key: str,
        limit: int = 50,
    ) -> dict[str, Any]:
        raw = mock_data.MOCK_CATEGORY_QUESTIONS.get(category_key, {"questions": []})
        result = copy.deepcopy(raw)
        if limit > 0 and isinstance(result.get("questions"), list):
            result["questions"] = result["questions"][:limit]
        return result

    def get_runs(
        self,
        scope: str = "national",
        weeks: int = 4,
    ) -> dict[str, Any]:
        result = copy.deepcopy(mock_data.MOCK_RUNS)
        runs = result.get("runs", [])
        if scope:
            runs = [r for r in runs if r.get("scope") in (scope, "ko", "national")] if scope in ("ko","national") else [r for r in runs if r.get("scope") == scope]
        result["runs"] = runs[: max(1, weeks)]
        return result

    def get_question_history(
        self,
        question_slug: str,
        entity_id: str | None = None,
        weeks: int = 4,
    ) -> dict[str, Any]:
        raw = mock_data.MOCK_QUESTION_HISTORIES.get(str(question_slug or "").strip())
        if not raw:
            return {"points": []}
        result = copy.deepcopy(raw)
        points = result.get("points", [])
        if entity_id:
            points = [p for p in points if p.get("entity_id") == entity_id]
        if weeks > 0:
            uniq_weeks = sorted({str(p.get("week_start") or "") for p in points if p.get("week_start")})
            allowed_weeks = set(uniq_weeks[-weeks:])
            points = [p for p in points if str(p.get("week_start") or "") in allowed_weeks]
        result["points"] = points
        return result

    def search_categories(
        self,
        q: str = "",
        limit: int = 8,
    ) -> dict[str, Any]:
        query = (q or "").strip().lower()
        items = copy.deepcopy(mock_data.MOCK_CATEGORIES)
        if query:
            filtered = [
                c
                for c in items
                if query in str(c.get("name_ko", "")).lower()
                or query in str(c.get("name_en", "")).lower()
                or query in str(c.get("key", "")).lower()
            ]
            items = filtered or items
        return {"categories": items[: max(1, int(limit))]}


class LiveAdapter(GenRankAdapter):
    """GenRank API v2를 서버 측에서 호출하는 실데이터 어댑터.

    - Authorization Bearer 키는 GENRANK_API_KEY 환경변수에서만 읽습니다.
    - language=ko 를 고정으로 전송합니다.
    - .cache/ 디렉터리에 응답과 ETag를 저장하고 If-None-Match/304를 활용합니다.
    - 429/503/네트워크 오류 시 기존 캐시가 있으면 stale 표시와 함께 반환합니다.
    """

    mode = "live"

    def __init__(
        self,
        cache_dir: str | Path | None = None,
        opener: Callable[..., Any] | None = None,
        now_fn: Callable[[], float] | None = None,
        timeout: float = DEFAULT_TIMEOUT_SECONDS,
        base_url: str = BASE_URL,
        max_cache_files: int = DEFAULT_MAX_CACHE_FILES,
    ) -> None:
        api_key = os.environ.get("GENRANK_API_KEY", "").strip()
        if not api_key:
            raise GenRankAuthError(
                "GENRANK_API_KEY 환경변수가 설정되지 않았습니다.",
                code="MISSING_API_KEY",
                status_code=401,
            )
        self._api_key = api_key
        self._base_url = base_url.rstrip("/")
        self._cache_dir = Path(cache_dir) if cache_dir is not None else DEFAULT_CACHE_DIR
        self._opener = opener if opener is not None else urllib.request.urlopen
        self._now_fn = now_fn if now_fn is not None else time.time
        self._timeout = timeout
        self._max_cache_files = max(1, int(max_cache_files))
        self._cache_prune_lock = threading.Lock()

    def __repr__(self) -> str:
        return f"LiveAdapter(base_url={self._base_url!r}, cache_dir={str(self._cache_dir)!r})"

    def search_entities(
        self,
        q: str,
        limit: int = 10,
        region_id: str | None = None,
    ) -> dict[str, Any]:
        query = (q or "").strip()
        if len(query) < 2:
            return {"entities": []}
        params: list[tuple[str, str]] = [
            ("q", query[:100]),
            ("limit", str(limit)),
        ]
        if region_id:
            params.append(("region_id", region_id))
        return self._request("/entities/search", params, ttl=DEFAULT_TTL_SECONDS)

    def get_overview(
        self,
        entity_id: str,
        region_id: str | None = None,
    ) -> dict[str, Any]:
        safe_id = urllib.parse.quote(str(entity_id), safe="")
        params: list[tuple[str, str]] = []
        if region_id:
            params.append(("region_id", region_id))
        return self._request(f"/entities/{safe_id}/overview", params, ttl=DEFAULT_TTL_SECONDS)

    def get_matrix(
        self,
        category_key: str,
        pin_ids: list[str] | None = None,
        limit: int = 20,
    ) -> dict[str, Any]:
        safe_key = urllib.parse.quote(str(category_key), safe="")
        params: list[tuple[str, str]] = [("limit", str(limit))]
        if pin_ids:
            # 최대 5개 pin 허용, 캐시 키 안정화를 위해 중복 제거 후 정렬
            unique_pins = sorted({str(pid).strip() for pid in pin_ids if str(pid).strip()})[:5]
            for pid in unique_pins:
                params.append(("pin", pid))
        return self._request(f"/categories/{safe_key}/matrix", params, ttl=DEFAULT_TTL_SECONDS)

    def get_citations(
        self,
        category_key: str,
        week: str | None = None,
        limit: int = 20,
        urls: int | None = 3,
    ) -> dict[str, Any]:
        safe_key = urllib.parse.quote(str(category_key), safe="")
        params: list[tuple[str, str]] = [("limit", str(limit))]
        if week:
            params.append(("week", week))
        if urls is not None:
            params.append(("urls", str(max(0, int(urls)))))
        return self._request(f"/categories/{safe_key}/citations", params, ttl=DEFAULT_TTL_SECONDS)

    def get_category_questions(
        self,
        category_key: str,
        limit: int = 50,
    ) -> dict[str, Any]:
        safe_key = urllib.parse.quote(str(category_key), safe="")
        params: list[tuple[str, str]] = [("limit", str(limit))]
        return self._request(f"/categories/{safe_key}/questions", params, ttl=DEFAULT_TTL_SECONDS)

    def get_runs(
        self,
        scope: str = "national",
        weeks: int = 4,
    ) -> dict[str, Any]:
        params: list[tuple[str, str]] = [
            ("scope", scope),
            ("weeks", str(weeks)),
        ]
        return self._request("/runs", params, ttl=RUNS_TTL_SECONDS)

    def get_question_history(
        self,
        question_slug: str,
        entity_id: str | None = None,
        weeks: int = 4,
    ) -> dict[str, Any]:
        slug = str(question_slug or "").strip()
        if not slug:
            return {"points": []}
        safe_slug = urllib.parse.quote(slug, safe="")
        params: list[tuple[str, str]] = [("weeks", str(max(1, min(12, int(weeks)))))]
        if entity_id:
            params.append(("entity", str(entity_id).strip()))
        return self._request(f"/questions/{safe_slug}/history", params, ttl=DEFAULT_TTL_SECONDS)

    def search_categories(
        self,
        q: str = "",
        limit: int = 8,
    ) -> dict[str, Any]:
        params: list[tuple[str, str]] = [("limit", str(max(1, min(30, int(limit)))))]
        cleaned = (q or "").strip()
        if cleaned:
            params.append(("q", cleaned[:100]))
        return self._request("/categories", params, ttl=DEFAULT_TTL_SECONDS)

    def _cache_path(self, path: str, query_string: str) -> Path:
        raw_key = f"{path}?{query_string}".encode("utf-8")
        digest = hashlib.sha256(raw_key).hexdigest()
        return self._cache_dir / f"{digest}.json"

    def _read_cache(self, cache_file: Path) -> dict[str, Any] | None:
        if not cache_file.exists():
            return None
        try:
            with cache_file.open("r", encoding="utf-8") as f:
                entry = json.load(f)
            if isinstance(entry, dict) and isinstance(entry.get("data"), dict):
                return entry
        except (OSError, ValueError, TypeError):
            return None
        return None

    def _prune_cache_if_needed(self) -> None:
        """캐시 디렉터리의 .json 파일 수가 상한을 넘으면 오래된 파일부터 정리한다."""
        if not self._cache_prune_lock.acquire(blocking=False):
            return
        try:
            entries: list[tuple[float, Path]] = []
            for p in self._cache_dir.iterdir():
                if not p.name.endswith(".json"):
                    continue
                try:
                    st = p.stat()
                    entries.append((st.st_mtime, p))
                except OSError:
                    continue
            overflow = len(entries) - self._max_cache_files
            if overflow <= 0:
                return
            entries.sort(key=lambda item: item[0])
            for _, victim in entries[:overflow]:
                try:
                    victim.unlink(missing_ok=True)
                except OSError:
                    continue
        except OSError:
            pass
        finally:
            self._cache_prune_lock.release()

    def _write_cache(
        self,
        cache_file: Path,
        data: dict[str, Any],
        etag: str | None,
        stored_at: float,
    ) -> None:
        tmp_path: Path | None = None
        try:
            self._cache_dir.mkdir(parents=True, exist_ok=True)
            payload = {
                "stored_at": stored_at,
                "etag": etag,
                "data": data,
            }
            # 멀티스레드 동시 쓰기 경쟁 방지를 위해 고유 임시 파일 생성 후 원자적 치환
            with tempfile.NamedTemporaryFile(
                mode="w",
                encoding="utf-8",
                dir=str(self._cache_dir),
                prefix=f".{cache_file.stem}.",
                suffix=".tmp",
                delete=False,
            ) as tmp_f:
                tmp_path = Path(tmp_f.name)
                json.dump(payload, tmp_f, ensure_ascii=False)
                tmp_f.flush()
            os.replace(tmp_path, cache_file)
            tmp_path = None
            self._prune_cache_if_needed()
        except OSError:
            # 캐시 저장 실패는 요청 자체를 중단시키지 않음
            pass
        finally:
            if tmp_path is not None:
                try:
                    tmp_path.unlink(missing_ok=True)
                except OSError:
                    pass

    def _return_stale(
        self,
        cached_entry: dict[str, Any],
        reason: str,
    ) -> dict[str, Any]:
        data = copy.deepcopy(cached_entry["data"])
        data["_stale"] = True
        data["_stale_reason"] = reason
        return data

    def _parse_error_payload(self, body_bytes: bytes | None) -> tuple[str | None, str | None]:
        if not body_bytes:
            return None, None
        try:
            parsed = json.loads(body_bytes.decode("utf-8", errors="replace"))
            if isinstance(parsed, dict):
                err_msg = parsed.get("error")
                err_code = parsed.get("code")
                return (
                    _sanitize_text(str(err_msg), self._api_key) if err_msg else None,
                    str(err_code) if err_code else None,
                )
        except ValueError:
            pass
        return None, None

    def _extract_entity_merge_redirect_path(
        self,
        current_path: str,
        body_bytes: bytes | None,
        resp_headers: Any,
    ) -> str | None:
        """HTTP 301 엔터티 병합 응답(redirected_to {id, slug} 또는 Location)에서 새 API 경로를 계산한다."""
        new_entity_key: str | None = None
        if body_bytes:
            try:
                parsed = json.loads(body_bytes.decode("utf-8", errors="replace"))
                if isinstance(parsed, dict) and isinstance(parsed.get("redirected_to"), dict):
                    redir = parsed["redirected_to"]
                    cand = redir.get("id") or redir.get("slug")
                    if cand and str(cand).strip():
                        new_entity_key = str(cand).strip()
            except ValueError:
                pass

        if new_entity_key and current_path.startswith("/entities/"):
            rest = current_path[len("/entities/") :]
            parts = rest.split("/", 1)
            suffix = f"/{parts[1]}" if len(parts) > 1 else ""
            safe_new = urllib.parse.quote(new_entity_key, safe="")
            new_path = f"/entities/{safe_new}{suffix}"
            if new_path != current_path:
                return new_path

        location = _get_header_ci(resp_headers, "Location")
        if location and location.strip():
            loc = location.strip()
            loc_parsed = urllib.parse.urlsplit(loc)
            base_parsed = urllib.parse.urlsplit(self._base_url)
            # 동일 출처 또는 상대 경로만 허용
            if not loc_parsed.scheme or (
                loc_parsed.scheme == base_parsed.scheme
                and loc_parsed.netloc == base_parsed.netloc
            ):
                base_prefix = base_parsed.path.rstrip("/")
                loc_path = loc_parsed.path or ""
                if base_prefix and loc_path.startswith(base_prefix + "/"):
                    rel_path = loc_path[len(base_prefix) :]
                    if rel_path != current_path:
                        return rel_path
                elif loc_path.startswith("/") and loc_path != current_path:
                    return loc_path
        return None

    def _request(
        self,
        path: str,
        params: list[tuple[str, str]],
        ttl: int,
        _redirect_depth: int = 0,
    ) -> dict[str, Any]:
        # 모든 데이터 호출에 language=ko 고정
        full_params = [("language", "ko")] + [
            (k, v) for k, v in params if k != "language"
        ]
        # 캐시 키 일관성을 위해 (key, value) 기준 정렬
        canonical_params = sorted(full_params, key=lambda kv: (kv[0], kv[1]))
        query_string = urllib.parse.urlencode(canonical_params, doseq=True)
        url = f"{self._base_url}{path}?{query_string}"

        cache_file = self._cache_path(path, query_string)
        cached = self._read_cache(cache_file)
        now = float(self._now_fn())

        # TTL 내 유효한 캐시가 있으면 즉시 반환
        if cached is not None:
            stored_at = float(cached.get("stored_at", 0.0))
            if (now - stored_at) < ttl:
                return copy.deepcopy(cached["data"])

        headers = {
            "Authorization": f"Bearer {self._api_key}",
            "Accept": "application/json",
            "User-Agent": "genrank-omission-diagnosis/0.1",
        }
        if cached is not None and cached.get("etag"):
            headers["If-None-Match"] = str(cached["etag"])

        req = urllib.request.Request(url, headers=headers, method="GET")

        try:
            with self._opener(req, timeout=self._timeout) as resp:
                status = getattr(resp, "status", None)
                if status is None and hasattr(resp, "getcode"):
                    status = resp.getcode()
                resp_headers = getattr(resp, "headers", None)

                # 일부 커스텀 opener가 304를 예외 없이 반환하는 경우 처리
                if status == 304 and cached is not None:
                    new_etag = _get_header_ci(resp_headers, "ETag") or cached.get("etag")
                    self._write_cache(cache_file, cached["data"], new_etag, now)
                    return copy.deepcopy(cached["data"])

                raw_body = resp.read()

                # 엔터티 병합 301 응답(redirected_to) 처리 (예외 없이 301을 반환하는 opener 대응)
                if status == 301 and _redirect_depth < MAX_ENTITY_MERGE_REDIRECTS:
                    merged_path = self._extract_entity_merge_redirect_path(
                        path, raw_body, resp_headers
                    )
                    if merged_path:
                        return self._request(
                            merged_path,
                            params,
                            ttl=ttl,
                            _redirect_depth=_redirect_depth + 1,
                        )

                try:
                    data = json.loads(raw_body.decode("utf-8"))
                except (UnicodeDecodeError, ValueError) as exc:
                    if cached is not None:
                        return self._return_stale(cached, "invalid_json")
                    raise GenRankUnavailableError(
                        "GenRank API 응답 형식을 해석할 수 없습니다.",
                        code="INVALID_RESPONSE",
                    ) from exc

                if not isinstance(data, dict):
                    data = {"data": data}

                etag = _get_header_ci(resp_headers, "ETag")
                self._write_cache(cache_file, data, etag, now)

                result = copy.deepcopy(data)
                if _get_header_ci(resp_headers, "X-GenRank-Stale"):
                    result["_stale"] = True
                    result["_stale_reason"] = "upstream_stale"
                return result

        except urllib.error.HTTPError as exc:
            status = int(exc.code)
            resp_headers = getattr(exc, "headers", None)

            # 304 Not Modified: 기존 캐시 갱신 후 반환
            if status == 304 and cached is not None:
                new_etag = _get_header_ci(resp_headers, "ETag") or cached.get("etag")
                self._write_cache(cache_file, cached["data"], new_etag, now)
                return copy.deepcopy(cached["data"])

            body_bytes: bytes | None = None
            if status == 301 and _redirect_depth < MAX_ENTITY_MERGE_REDIRECTS:
                try:
                    body_bytes = exc.read()
                except Exception:
                    body_bytes = None
                merged_path = self._extract_entity_merge_redirect_path(
                    path, body_bytes, resp_headers
                )
                if merged_path:
                    return self._request(
                        merged_path,
                        params,
                        ttl=ttl,
                        _redirect_depth=_redirect_depth + 1,
                    )

            # 일시적 제한/장애(429, 503, 5xx)는 캐시 폴백 우선
            if status in (429, 500, 502, 503, 504) and cached is not None:
                return self._return_stale(cached, f"http_{status}")

            if body_bytes is None:
                try:
                    body_bytes = exc.read()
                except Exception:
                    body_bytes = None
            err_msg, err_code = self._parse_error_payload(body_bytes)
            retry_after = _get_header_ci(resp_headers, "Retry-After")

            if status in (401, 403):
                raise GenRankAuthError(
                    err_msg or "GenRank API 인증 또는 접근 권한이 유효하지 않습니다.",
                    code=err_code or ("UNAUTHORIZED" if status == 401 else "FORBIDDEN"),
                    status_code=status,
                ) from None
            if status in (404, 410):
                raise GenRankNotFoundError(
                    err_msg or "요청한 브랜드 또는 카테고리를 찾을 수 없습니다.",
                    code=err_code or ("GONE" if status == 410 else "NOT_FOUND"),
                    status_code=status,
                ) from None
            if status == 400:
                raise GenRankValidationError(
                    err_msg or "요청 파라미터를 확인해 주세요.",
                    code=err_code or "VALIDATION_ERROR",
                    status_code=400,
                ) from None
            if status == 429:
                raise GenRankRateLimitError(
                    err_msg or "GenRank API 호출 한도를 초과했습니다. 잠시 후 다시 시도해 주세요.",
                    code=err_code or "RATE_LIMITED",
                    status_code=429,
                    retry_after=retry_after,
                ) from None
            if status in (500, 502, 503, 504):
                raise GenRankUnavailableError(
                    err_msg or "GenRank API가 일시적으로 응답할 수 없습니다.",
                    code=err_code or "UNAVAILABLE",
                    status_code=503,
                    retry_after=retry_after,
                ) from None

            safe_reason = _sanitize_text(str(getattr(exc, "reason", "")), self._api_key)
            raise GenRankError(
                err_msg or f"GenRank API 요청이 실패했습니다 (HTTP {status}: {safe_reason}).",
                code=err_code or f"HTTP_{status}",
                status_code=status,
            ) from None

        except (urllib.error.URLError, TimeoutError, OSError) as exc:
            if cached is not None:
                return self._return_stale(cached, "network_error")
            safe_detail = _sanitize_text(str(exc), self._api_key)
            raise GenRankUnavailableError(
                f"GenRank API 네트워크 연결에 실패했습니다 ({safe_detail}).",
                code="NETWORK_ERROR",
                status_code=503,
            ) from None


def get_adapter(
    cache_dir: str | Path | None = None,
    opener: Callable[..., Any] | None = None,
    now_fn: Callable[[], float] | None = None,
) -> tuple[GenRankAdapter, str]:
    """GENRANK_API_KEY 환경변수 유무에 따라 Live 또는 Mock 어댑터와 모드 문자열을 반환."""
    if os.environ.get("GENRANK_API_KEY", "").strip():
        adapter = LiveAdapter(cache_dir=cache_dir, opener=opener, now_fn=now_fn)
        return adapter, "live"
    return MockAdapter(), "mock"
