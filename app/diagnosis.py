"""GenRank 데이터 기반 AI 추천 누락 진단 엔진 (순수 함수).

규칙 기반으로 누락 유형을 분류하고, 분모가 명시된 근거 수치와
관찰된 격차에 연결된 이번 주 점검 처방(최대 3개)을 생성합니다.
"""

from __future__ import annotations

import re
import urllib.parse
from typing import Any

SOURCE_TYPE_LABELS_KO: dict[str, str] = {
    "directory": "지도·디렉토리",
    "community": "커뮤니티",
    "media": "언론·미디어",
    "portal": "포털·블로그",
    "social": "소셜미디어",
    "shopping": "쇼핑·커머스",
    "reference": "백과·레퍼런스",
    "public": "공공·기관",
    "other": "공식 사이트·기타",
}

SOURCE_TYPE_ORDER: tuple[str, ...] = (
    "directory",
    "community",
    "media",
    "portal",
    "social",
    "shopping",
    "reference",
    "public",
    "other",
)

INTENT_LABELS_KO: dict[str, str] = {
    "best": "추천",
    "compare": "비교",
    "choose": "선택",
    "transactional": "구매·이용",
    "other": "기타",
}

STEAL_GRADE_LABELS_KO: dict[str, str] = {
    "critical": "완전 뺏김",
    "high": "심각 열세",
    "medium": "추격 가능",
}

STEAL_GRADE_ORDER: dict[str, int] = {
    "critical": 0,
    "high": 1,
    "medium": 2,
}

PRESENCE_STATUS_LABELS_KO: dict[str, str] = {
    "rival_only": "경쟁사만 인용된 도메인",
    "behind": "경쟁사 우위 도메인",
    "weak_type": "취약 출처 유형",
    "shared": "카테고리 주요 도메인",
}

PRESENCE_STATUS_ORDER: dict[str, int] = {
    "rival_only": 0,
    "behind": 1,
    "weak_type": 2,
    "shared": 3,
}

REGION_BADGE_LABELS_KO: dict[str, str] = {
    "local_win": "지역 역전",
    "local_strong": "거점 강세",
    "local_missing": "지역 사각지대",
    "local_weak": "지역 열세",
}

REGION_BADGE_ORDER: dict[str, int] = {
    "local_win": 0,
    "local_strong": 1,
    "local_missing": 2,
    "local_weak": 3,
}

DEFAULT_NOTICES: list[str] = [
    "AI 추천 순위는 브랜드의 품질이나 실제 판매 순위가 아닙니다.",
    "처방 항목은 인과 관계가 아니라 데이터에서 함께 관찰된 차이를 바탕으로 정리한 점검 사항입니다.",
]


def _topic_particle(name: str) -> str:
    """이름 끝 글자의 받침 유무에 따라 은/는 조사를 고른다."""
    text = (name or "").strip()
    if not text:
        return "는"
    last = text[-1]
    if "가" <= last <= "힣":
        return "은" if (ord(last) - 0xAC00) % 28 else "는"
    return "는"


def _as_dict(value: Any) -> dict[str, Any]:
    return value if isinstance(value, dict) else {}


def _as_list(value: Any) -> list[Any]:
    return value if isinstance(value, list) else []


def _to_float(value: Any) -> float | None:
    if value is None or isinstance(value, bool):
        return None
    try:
        return float(value)
    except (TypeError, ValueError):
        return None


def _to_int(value: Any) -> int | None:
    if value is None or isinstance(value, bool):
        return None
    try:
        return int(value)
    except (TypeError, ValueError):
        return None


def _safe_rate(mentions: int | None, trials: int | None) -> float | None:
    if mentions is None or trials is None or trials <= 0:
        return None
    return round(mentions / trials, 4)


def _fmt_pct(rate: float | None) -> str:
    if rate is None:
        return "-"
    return f"{round(rate * 100, 1)}%"


def _sanitize_http_url(url: Any) -> str | None:
    """http:// 또는 https:// 스킴과 호스트가 유효한 URL만 허용한다."""
    if not isinstance(url, str):
        return None
    cleaned = url.strip()
    if not cleaned:
        return None
    try:
        parsed = urllib.parse.urlsplit(cleaned)
    except ValueError:
        return None
    if parsed.scheme.lower() not in ("http", "https") or not parsed.netloc:
        return None
    return cleaned


def _normalize_domain(domain: Any) -> str:
    """도메인 대소문자·선행 www.를 정규화한다."""
    text = str(domain or "").strip().lower()
    if text.startswith("www."):
        text = text[4:]
    return text


def _infer_intent_from_text(text: str) -> str:
    """실 API overview.questions[]에 intent가 없을 때 한국어 질문 텍스트에서 의도를 추론한다."""
    lowered = str(text or "").strip().lower()
    if not lowered:
        return "other"
    if (
        any(kw in lowered for kw in ("비교", "장단점", "어디가 더"))
        or re.search(r"(?<![a-z0-9])vs(?![a-z0-9])", lowered)
        or re.search(r"(?<!프랜)차이(?!즈)", lowered)
    ):
        return "compare"
    if any(kw in lowered for kw in ("주문", "배달", "예약", "구매", "창업", "가격", "비용", "할인")):
        return "transactional"
    if any(kw in lowered for kw in ("고를 때", "선택", "어디가 나을", "좋은", "가족", "야식")):
        return "choose"
    if (
        any(kw in lowered for kw in ("추천", "인기", "베스트", "유명", "맛집"))
        or re.search(r"(?<![a-z])top(?![a-z])", lowered)
    ):
        return "best"
    return "other"


def _build_category_question_intent_map(
    category_questions: dict[str, Any] | None,
) -> dict[str, str]:
    """GET /categories/{key}/questions 응답에서 slug/id -> intent 매핑을 생성한다."""
    mapping: dict[str, str] = {}
    cq = _as_dict(category_questions)
    for raw_q in _as_list(cq.get("questions")):
        q = _as_dict(raw_q)
        raw_intent = str(q.get("intent") or "").strip().lower()
        if not raw_intent or raw_intent == "other":
            continue
        for key in (q.get("slug"), q.get("id")):
            if key:
                mapping[str(key)] = raw_intent
    return mapping


def _extract_question_models(q: dict[str, Any]) -> dict[str, int]:
    """질문 항목의 models[]에서 model_id -> mentions 맵을 추출한다."""
    result: dict[str, int] = {}
    for raw_m in _as_list(q.get("models")):
        m = _as_dict(raw_m)
        mid = m.get("model_id")
        if not mid:
            continue
        result[str(mid)] = max(0, _to_int(m.get("mentions")) or 0)
    return result


def _resolve_question_intent(
    slug: str,
    text: str,
    rq: dict[str, Any],
    mq: dict[str, Any],
    cat_q_map: dict[str, str],
) -> tuple[str, bool]:
    """질문 의도를 (1) 카테고리 질문 API -> (2) overview 필드 -> (3) 텍스트 휴리스틱 순으로 결정."""
    from_cat = cat_q_map.get(slug) or cat_q_map.get(str(rq.get("id") or ""))
    if from_cat and from_cat != "other":
        return from_cat, False

    raw_ov_intent = str(rq.get("intent") or mq.get("intent") or "").strip().lower()
    if raw_ov_intent and raw_ov_intent != "other":
        return raw_ov_intent, False

    inferred = _infer_intent_from_text(text)
    if inferred != "other":
        return inferred, True
    return "other", False


def _category_key_of(cat: dict[str, Any]) -> str | None:
    key = cat.get("key") or cat.get("category_key")
    return str(key) if key else None


def _category_name_of(cat: dict[str, Any]) -> str | None:
    name = cat.get("name_ko") or cat.get("category_name_ko") or cat.get("name")
    return str(name) if name else _category_key_of(cat)


def _select_category(
    me_overview: dict[str, Any],
    rival_overview: dict[str, Any],
    matrix: dict[str, Any],
    preferred_key: str | None = None,
) -> tuple[str | None, str | None]:
    me_cats = [_as_dict(c) for c in _as_list(me_overview.get("categories"))]
    rival_cats = [_as_dict(c) for c in _as_list(rival_overview.get("categories"))]

    all_cats = me_cats + rival_cats
    if preferred_key:
        for cat in all_cats:
            if _category_key_of(cat) == preferred_key:
                return preferred_key, _category_name_of(cat)
        return preferred_key, preferred_key

    me_keys = {_category_key_of(c): _category_name_of(c) for c in me_cats if _category_key_of(c)}
    for cat in rival_cats:
        key = _category_key_of(cat)
        if key and key in me_keys:
            return key, me_keys[key] or _category_name_of(cat)

    if matrix.get("category_key"):
        mkey = str(matrix["category_key"])
        for cat in all_cats:
            if _category_key_of(cat) == mkey:
                return mkey, _category_name_of(cat)
        return mkey, mkey

    for cat in all_cats:
        key = _category_key_of(cat)
        if key:
            return key, _category_name_of(cat)
    return None, None


def _find_category_entry(
    overview: dict[str, Any],
    category_key: str | None,
) -> dict[str, Any]:
    cats = [_as_dict(c) for c in _as_list(overview.get("categories"))]
    if category_key:
        for cat in cats:
            if _category_key_of(cat) == category_key:
                return cat
    return cats[0] if cats else {}


def _find_matrix_row(
    matrix: dict[str, Any],
    entity: dict[str, Any],
) -> dict[str, Any] | None:
    ent_id = entity.get("id")
    ent_slug = entity.get("slug")
    ent_name = entity.get("name")
    for raw_row in _as_list(matrix.get("rows")):
        row = _as_dict(raw_row)
        row_id = row.get("entity_id") or row.get("id")
        if ent_id and row_id == ent_id:
            return row
        if ent_slug and row.get("slug") == ent_slug:
            return row
        if ent_name and row.get("name") == ent_name:
            return row
    return None


def _matrix_row_totals(row: dict[str, Any] | None) -> tuple[int | None, int | None]:
    if not row:
        return None, None
    total = row.get("total")
    if isinstance(total, dict):
        m = _to_int(total.get("mentions"))
        t = _to_int(total.get("trials"))
        if m is not None and t is not None:
            return m, t
    cells = [_as_dict(c) for c in _as_list(row.get("cells"))]
    if cells:
        m_sum = sum(_to_int(c.get("mentions")) or 0 for c in cells)
        t_sum = sum(_to_int(c.get("trials")) or 0 for c in cells)
        return m_sum, t_sum
    return None, None


def _extract_inclusion_metrics(
    overview: dict[str, Any],
    cat_entry: dict[str, Any],
    matrix_row: dict[str, Any] | None,
) -> tuple[float | None, int | None, int | None]:
    entity = _as_dict(overview.get("entity"))
    summary = _as_dict(entity.get("score_summary"))

    mentions = _to_int(summary.get("mentions_4w"))
    trials = _to_int(summary.get("trials_4w"))
    rate = _to_float(summary.get("inclusion_rate_4w"))

    if mentions is None:
        mentions = _to_int(cat_entry.get("mentions_4w"))
    if trials is None:
        trials = _to_int(cat_entry.get("trials_4w"))

    m_row_mentions, m_row_trials = _matrix_row_totals(matrix_row)
    if mentions is None and m_row_mentions is not None:
        mentions = m_row_mentions
    if trials is None and m_row_trials is not None:
        trials = m_row_trials

    if rate is None and mentions is not None and trials is not None and trials > 0:
        rate = _safe_rate(mentions, trials)

    return rate, mentions, trials


def _extract_mean_rank(overview: dict[str, Any]) -> float | None:
    entity = _as_dict(overview.get("entity"))
    summary = _as_dict(entity.get("score_summary"))
    direct = _to_float(summary.get("mean_rank"))
    if direct is not None:
        return round(direct, 2)

    weighted_sum = 0.0
    weight_total = 0.0
    simple_ranks: list[float] = []
    for raw_q in _as_list(overview.get("questions")):
        q = _as_dict(raw_q)
        mr = _to_float(q.get("mean_rank"))
        if mr is None:
            continue
        simple_ranks.append(mr)
        w = _to_int(q.get("mentions_4w"))
        if w is not None and w > 0:
            weighted_sum += mr * w
            weight_total += w

    if weight_total > 0:
        return round(weighted_sum / weight_total, 2)
    if simple_ranks:
        return round(sum(simple_ranks) / len(simple_ranks), 2)
    return None


def _parse_major_version(version: Any) -> int | None:
    if version is None:
        return None
    text = str(version).strip()
    if not text:
        return None
    head = text.split(".", 1)[0]
    try:
        return int(head)
    except ValueError:
        return None


def _is_methodology_continuous(v1: Any, v2: Any) -> bool:
    m1 = _parse_major_version(v1)
    m2 = _parse_major_version(v2)
    if m1 is None or m2 is None or m1 == m2:
        return True
    # API_NOTES.md: 4.x/5.x/6.x -> 7.x는 연속으로 취급
    if m1 in (4, 5, 6) and m2 == 7:
        return True
    return False


def _extract_trend_points(
    overview: dict[str, Any],
    category_key: str | None,
) -> list[dict[str, Any]]:
    raw_trend = overview.get("trend")
    points: list[dict[str, Any]] = []

    if isinstance(raw_trend, list):
        selected: dict[str, Any] | None = None
        for item in raw_trend:
            entry = _as_dict(item)
            ckey = entry.get("category_key") or entry.get("key") or _as_dict(entry.get("category")).get("key")
            if category_key and ckey == category_key:
                selected = entry
                break
        if selected is None and raw_trend:
            selected = _as_dict(raw_trend[0])
        if selected is not None:
            points = [_as_dict(p) for p in _as_list(selected.get("points"))]
    elif isinstance(raw_trend, dict):
        if category_key and isinstance(raw_trend.get(category_key), list):
            points = [_as_dict(p) for p in raw_trend[category_key]]
        elif isinstance(raw_trend.get("points"), list):
            points = [_as_dict(p) for p in raw_trend["points"]]

    cleaned: list[dict[str, Any]] = []
    for p in points:
        week = p.get("week_start")
        if not week:
            continue
        cleaned.append(
            {
                "week_start": str(week),
                "rank": _to_int(p.get("rank")),
                "score": _to_float(p.get("score")),
                "total": _to_int(p.get("total")),
                "methodology_version": (
                    str(p["methodology_version"])
                    if p.get("methodology_version") is not None
                    else None
                ),
            }
        )
    cleaned.sort(key=lambda x: x["week_start"])
    return cleaned


def _detect_methodology_breaks(points: list[dict[str, Any]]) -> list[dict[str, Any]]:
    breaks: list[dict[str, Any]] = []
    for idx in range(1, len(points)):
        prev_v = points[idx - 1].get("methodology_version")
        curr_v = points[idx].get("methodology_version")
        if not _is_methodology_continuous(prev_v, curr_v):
            breaks.append(
                {
                    "week_start": points[idx]["week_start"],
                    "from_version": prev_v,
                    "to_version": curr_v,
                }
            )
    return breaks


def _evaluate_trend_direction(
    points: list[dict[str, Any]],
    rank: int | None,
    previous_rank: int | None,
) -> tuple[str, int | None, int | None]:
    # 방법론 단절이 있으면 마지막 연속 구간만 비교
    segment: list[dict[str, Any]] = []
    for p in points:
        if segment and not _is_methodology_continuous(
            segment[-1].get("methodology_version"),
            p.get("methodology_version"),
        ):
            segment = [p]
        else:
            segment.append(p)

    ranked = [p for p in segment if p.get("rank") is not None]
    if len(ranked) >= 2:
        first_rank = ranked[0]["rank"]
        last_rank = ranked[-1]["rank"]
        if last_rank > first_rank:
            return "down", first_rank, last_rank
        if last_rank < first_rank:
            return "up", first_rank, last_rank
        return "flat", first_rank, last_rank

    if rank is not None and previous_rank is not None:
        if rank > previous_rank:
            return "down", previous_rank, rank
        if rank < previous_rank:
            return "up", previous_rank, rank
        return "flat", previous_rank, rank

    return "unknown", None, None


def _build_surfaces_evidence(
    matrix: dict[str, Any],
    me_row: dict[str, Any] | None,
    rival_row: dict[str, Any] | None,
) -> list[dict[str, Any]]:
    surfaces = [_as_dict(s) for s in _as_list(matrix.get("surfaces"))]
    me_cells = {
        str(_as_dict(c).get("model_id")): _as_dict(c)
        for c in _as_list((me_row or {}).get("cells"))
        if _as_dict(c).get("model_id")
    }
    rival_cells = {
        str(_as_dict(c).get("model_id")): _as_dict(c)
        for c in _as_list((rival_row or {}).get("cells"))
        if _as_dict(c).get("model_id")
    }

    if not surfaces and (me_cells or rival_cells):
        seen_ids = list(dict.fromkeys(list(me_cells.keys()) + list(rival_cells.keys())))
        surfaces = [{"model_id": mid, "name": mid, "role": "scored", "weight": None} for mid in seen_ids]

    rows: list[dict[str, Any]] = []
    has_any_me_mention = any(
        (_to_int(c.get("mentions")) or 0) > 0 for c in me_cells.values()
    )

    for surf in surfaces:
        mid = str(surf.get("model_id") or "")
        if not mid:
            continue
        mc = me_cells.get(mid, {})
        rc = rival_cells.get(mid, {})
        me_m = _to_int(mc.get("mentions"))
        me_t = _to_int(mc.get("trials"))
        rival_m = _to_int(rc.get("mentions"))
        rival_t = _to_int(rc.get("trials"))
        # 소표본(1~4회)에서 0회 언급은 우연일 수 있어 최소 5회 이상 측정된 AI만 사각지대로 판정
        is_blind = bool(
            has_any_me_mention
            and me_t is not None
            and me_t >= 5
            and me_m == 0
        )
        rows.append(
            {
                "model_id": mid,
                "name": str(surf.get("name") or mid),
                "role": str(surf.get("role") or "scored"),
                "weight": (lambda w: round(w / 100, 4) if w is not None and w > 1 else w)(_to_float(surf.get("weight"))),  # 실데이터는 퍼센트 정수(25), mock은 0~1
                "me_mentions": me_m,
                "me_trials": me_t,
                "me_rate": _safe_rate(me_m, me_t),
                "rival_mentions": rival_m,
                "rival_trials": rival_t,
                "rival_rate": _safe_rate(rival_m, rival_t),
                "is_blind_spot": is_blind,
            }
        )
    return rows


def _question_counts(q: dict[str, Any]) -> tuple[int | None, int | None, float | None]:
    """질문별 trials/mentions/포함률. 실데이터 overview.questions[]에는
    trials_4w 등이 없고 models[]에만 있어 합산한다."""
    trials = _to_int(q.get("trials_4w"))
    mentions = _to_int(q.get("mentions_4w"))
    if trials is None or mentions is None:
        models = [_as_dict(m) for m in _as_list(q.get("models"))]
        if models:
            if trials is None:
                trials = sum(max(0, _to_int(m.get("trials")) or 0) for m in models)
            if mentions is None:
                mentions = sum(max(0, _to_int(m.get("mentions")) or 0) for m in models)
    rate = _to_float(q.get("inclusion_rate_4w"))
    if rate is None:
        rate = _safe_rate(mentions, trials)
    return trials, mentions, rate


def _build_missing_questions(
    me_overview: dict[str, Any],
    rival_overview: dict[str, Any],
    cat_q_map: dict[str, str] | None = None,
    surface_name_map: dict[str, str] | None = None,
) -> list[dict[str, Any]]:
    me_by_key: dict[str, dict[str, Any]] = {}
    for raw_q in _as_list(me_overview.get("questions")):
        q = _as_dict(raw_q)
        key = str(q.get("slug") or q.get("id") or q.get("text") or "")
        if key:
            me_by_key[key] = q

    intent_map = cat_q_map or {}
    name_map = surface_name_map or {}

    missing: list[dict[str, Any]] = []
    for raw_rq in _as_list(rival_overview.get("questions")):
        rq = _as_dict(raw_rq)
        key = str(rq.get("slug") or rq.get("id") or rq.get("text") or "")
        if not key:
            continue
        mq = me_by_key.get(key, {})
        me_in_top10 = bool(mq)

        r_trials, r_mentions, r_rate = _question_counts(rq)
        if mq:
            m_trials, m_mentions, m_rate = _question_counts(mq)
            if m_trials is None:
                m_trials = r_trials
            if m_mentions is None:
                m_mentions = 0
            if m_rate is None:
                m_rate = 0.0
        else:
            m_trials, m_mentions, m_rate = r_trials, 0, 0.0

        if r_rate is None or r_rate <= 0:
            continue

        gap = round(r_rate - m_rate, 4)
        # 경쟁사 1회 우연 언급을 누락 질문으로 오탐하지 않도록 포함률 0 경로는 경쟁사 2회 이상 언급 시에만 인정
        zero_omission = m_rate == 0.0 and (r_mentions or 0) >= 2
        gap_omission = gap >= 0.15 and (r_mentions is None or r_mentions >= 2)
        if zero_omission or gap_omission:
            slug = str(rq.get("slug") or key)
            text = str(rq.get("text") or mq.get("text") or key)
            intent, intent_inferred = _resolve_question_intent(slug, text, rq, mq, intent_map)

            r_models = _extract_question_models(rq)
            m_models = _extract_question_models(mq) if mq else {}
            rival_only_ids: list[str] = []
            if r_models and (not mq or (m_mentions or 0) == 0 or bool(m_models)):
                rival_only_ids = [
                    mid
                    for mid, r_cnt in r_models.items()
                    if r_cnt > 0 and m_models.get(mid, 0) == 0
                ]
            rival_only_models = [name_map.get(mid, mid) for mid in rival_only_ids]

            missing.append(
                {
                    "slug": slug,
                    "text": text,
                    "intent": intent,
                    "intent_label": INTENT_LABELS_KO.get(intent, intent),
                    "intent_inferred": intent_inferred,
                    "me_mentions": m_mentions,
                    "me_trials": m_trials,
                    "me_rate": round(m_rate, 4),
                    "me_in_top10": me_in_top10,
                    "rival_mentions": r_mentions,
                    "rival_trials": r_trials,
                    "rival_rate": round(r_rate, 4),
                    "gap": gap,
                    "rival_only_models": rival_only_models,
                    "rival_only_model_ids": rival_only_ids,
                }
            )

    missing.sort(key=lambda item: (item["me_rate"] == 0.0, item["gap"]), reverse=True)
    return missing


def _build_question_snapshots(
    me_overview: dict[str, Any],
    rival_overview: dict[str, Any],
) -> dict[str, dict[str, Any]]:
    """양쪽 overview.questions 합집합의 질문별 수치 스냅샷 맵 (재측정 탈환 판정용)."""
    me_by_key: dict[str, dict[str, Any]] = {}
    for raw_q in _as_list(me_overview.get("questions")):
        q = _as_dict(raw_q)
        key = str(q.get("slug") or q.get("id") or q.get("text") or "")
        if key:
            me_by_key[key] = q

    rival_by_key: dict[str, dict[str, Any]] = {}
    for raw_q in _as_list(rival_overview.get("questions")):
        q = _as_dict(raw_q)
        key = str(q.get("slug") or q.get("id") or q.get("text") or "")
        if key:
            rival_by_key[key] = q

    all_keys = list(dict.fromkeys(list(me_by_key.keys()) + list(rival_by_key.keys())))
    snapshots: dict[str, dict[str, Any]] = {}
    for key in all_keys:
        mq = me_by_key.get(key)
        rq = rival_by_key.get(key)
        me_in_top10 = mq is not None

        if mq is not None and rq is not None:
            m_t, m_m, m_r = _question_counts(mq)
            r_t, r_m, r_r = _question_counts(rq)
            if m_t is None:
                m_t = r_t
            if r_t is None:
                r_t = m_t
            if m_m is None:
                m_m = 0
            if r_m is None:
                r_m = 0
            if m_r is None:
                m_r = _safe_rate(m_m, m_t)
            if r_r is None:
                r_r = _safe_rate(r_m, r_t)
        elif mq is not None:
            m_t, m_m, m_r = _question_counts(mq)
            if m_m is None:
                m_m = 0
            if m_r is None:
                m_r = _safe_rate(m_m, m_t)
            r_t, r_m, r_r = m_t, 0, (0.0 if (m_t or 0) > 0 else None)
        else:
            r_t, r_m, r_r = _question_counts(rq or {})
            if r_m is None:
                r_m = 0
            if r_r is None:
                r_r = _safe_rate(r_m, r_t)
            m_t, m_m, m_r = r_t, 0, (0.0 if (r_t or 0) > 0 else None)

        src = rq or mq or {}
        slug = str(src.get("slug") or key)
        text = str((rq or {}).get("text") or (mq or {}).get("text") or slug)
        snapshots[slug] = {
            "slug": slug,
            "text": text,
            "me_mentions": m_m,
            "me_trials": m_t,
            "me_rate": round(m_r, 4) if m_r is not None else None,
            "rival_mentions": r_m,
            "rival_trials": r_t,
            "rival_rate": round(r_r, 4) if r_r is not None else None,
            "me_in_top10": me_in_top10,
        }
    return snapshots


def _aggregate_entity_sources(overview: dict[str, Any]) -> dict[str, int]:
    counts: dict[str, int] = {}
    for raw_src in _as_list(overview.get("sources")):
        src = _as_dict(raw_src)
        stype = str(src.get("type") or "other").lower()
        ans = _to_int(src.get("answers"))
        if ans is None:
            ans = _to_int(src.get("responses")) or 0
        counts[stype] = counts.get(stype, 0) + max(0, ans)
    return counts


def _aggregate_entity_source_domains(overview: dict[str, Any]) -> dict[str, int]:
    """overview.sources[]에서 정규화된 도메인별 인용 건수를 집계한다."""
    counts: dict[str, int] = {}
    for raw_src in _as_list(overview.get("sources")):
        src = _as_dict(raw_src)
        norm_domain = _normalize_domain(src.get("domain"))
        if not norm_domain:
            continue
        ans = _to_int(src.get("answers"))
        if ans is None:
            ans = _to_int(src.get("responses")) or 0
        counts[norm_domain] = counts.get(norm_domain, 0) + max(0, ans)
    return counts


def _parse_category_citations(
    citations: dict[str, Any],
) -> tuple[dict[str, int], dict[str, dict[str, int]], int, list[dict[str, Any]]]:
    # 전체 응답 분모(answers 합계)
    total_answers = 0
    for raw_a in _as_list(citations.get("answers")):
        a = _as_dict(raw_a)
        total_answers += max(0, _to_int(a.get("answers")) or 0)

    cat_by_type: dict[str, int] = {}
    by_model_type: dict[str, dict[str, int]] = {}  # model_id -> {type: count}

    raw_types = citations.get("types")
    if isinstance(raw_types, list):
        for raw_t in raw_types:
            t = _as_dict(raw_t)
            stype = str(t.get("type") or "").lower()
            if not stype:
                continue
            resp_cnt = max(0, _to_int(t.get("responses")) or 0)
            cat_by_type[stype] = cat_by_type.get(stype, 0) + resp_cnt

            # 형태 1: {type, responses, by_model: {model_id: count}}
            by_model = t.get("by_model")
            if isinstance(by_model, dict):
                for mid, cnt in by_model.items():
                    c_int = max(0, _to_int(cnt) or 0)
                    by_model_type.setdefault(str(mid), {})
                    by_model_type[str(mid)][stype] = (
                        by_model_type[str(mid)].get(stype, 0) + c_int
                    )
            # 형태 1b (실 API): {type, by_model: [{model_id, responses, ...}]}
            elif isinstance(by_model, list):
                for raw_bm in by_model:
                    bm = _as_dict(raw_bm)
                    mid = bm.get("model_id")
                    if not mid:
                        continue
                    c_int = max(0, _to_int(bm.get("responses")) or 0)
                    cat_by_type[stype] = cat_by_type.get(stype, 0) + c_int
                    by_model_type.setdefault(str(mid), {})
                    by_model_type[str(mid)][stype] = (
                        by_model_type[str(mid)].get(stype, 0) + c_int
                    )
            # 형태 2: {type, model_id, responses}
            elif t.get("model_id"):
                mid = str(t["model_id"])
                by_model_type.setdefault(mid, {})
                by_model_type[mid][stype] = by_model_type[mid].get(stype, 0) + resp_cnt
    elif isinstance(raw_types, dict):
        for stype, val in raw_types.items():
            key = str(stype).lower()
            if isinstance(val, dict):
                cat_by_type[key] = max(0, _to_int(val.get("responses")) or 0)
            else:
                cat_by_type[key] = max(0, _to_int(val) or 0)

    top_domains: list[dict[str, Any]] = []
    for raw_d in _as_list(citations.get("domains"))[:12]:
        d = _as_dict(raw_d)
        if not d.get("domain"):
            continue
        stype = str(d.get("type") or "other").lower()
        resp_cnt = max(0, _to_int(d.get("responses")) or 0)

        cleaned_urls: list[dict[str, Any]] = []
        for raw_u in _as_list(d.get("urls")):
            u = _as_dict(raw_u)
            safe_url = _sanitize_http_url(u.get("url"))
            if not safe_url:
                continue
            u_resp = max(0, _to_int(u.get("responses")) or 0)
            u_title = str(u.get("title") or "").strip() or safe_url
            cleaned_urls.append(
                {
                    "url": safe_url,
                    "title": u_title,
                    "responses": u_resp,
                    "rate": _safe_rate(u_resp, total_answers) if total_answers > 0 else None,
                }
            )
            if len(cleaned_urls) >= 3:
                break

        models = [str(m) for m in _as_list(d.get("models")) if m]

        top_domains.append(
            {
                "domain": str(d["domain"]),
                "type": stype,
                "type_label": SOURCE_TYPE_LABELS_KO.get(stype, stype),
                "responses": resp_cnt,
                "rate": _safe_rate(resp_cnt, total_answers) if total_answers > 0 else None,
                "questions": _to_int(d.get("questions")),
                "models": models,
                "urls": cleaned_urls,
            }
        )

    return cat_by_type, by_model_type, total_answers, top_domains


def _build_source_comparison(
    me_overview: dict[str, Any],
    rival_overview: dict[str, Any],
    citations: dict[str, Any],
) -> tuple[dict[str, Any], dict[str, dict[str, int]], list[dict[str, Any]]]:
    me_counts = _aggregate_entity_sources(me_overview)
    rival_counts = _aggregate_entity_sources(rival_overview)
    me_domains = _aggregate_entity_source_domains(me_overview)
    rival_domains = _aggregate_entity_source_domains(rival_overview)
    cat_by_type, by_model_type, total_answers, top_domains = _parse_category_citations(citations)

    all_types = list(SOURCE_TYPE_ORDER)
    for k in list(me_counts.keys()) + list(rival_counts.keys()) + list(cat_by_type.keys()):
        if k not in all_types:
            all_types.append(k)

    rows: list[dict[str, Any]] = []
    for stype in all_types:
        me_a = me_counts.get(stype, 0)
        rival_a = rival_counts.get(stype, 0)
        cat_r = cat_by_type.get(stype, 0)
        if me_a == 0 and rival_a == 0 and cat_r == 0:
            continue
        rows.append(
            {
                "type": stype,
                "label_ko": SOURCE_TYPE_LABELS_KO.get(stype, stype),
                "me_answers": me_a,
                "rival_answers": rival_a,
                "gap": rival_a - me_a,
                "category_responses": cat_r,
                "category_answers_denom": total_answers if total_answers > 0 else None,
                "category_rate": _safe_rate(cat_r, total_answers) if total_answers > 0 else None,
            }
        )

    rows.sort(key=lambda r: (r["gap"], r["category_responses"]), reverse=True)
    type_row_map = {r["type"]: r for r in rows}

    # 도메인별 우리/경쟁사 인용 대조(presence_status) 및 대표 페이지(cited_pages) 평탄화
    raw_pages: list[dict[str, Any]] = []
    for dom in top_domains:
        norm_dom = _normalize_domain(dom["domain"])
        me_dom_ans = me_domains.get(norm_dom, 0)
        rival_dom_ans = rival_domains.get(norm_dom, 0)
        type_row = type_row_map.get(dom["type"])

        if rival_dom_ans > 0 and me_dom_ans == 0:
            presence_status = "rival_only"
        elif rival_dom_ans > me_dom_ans > 0:
            presence_status = "behind"
        elif (
            me_dom_ans == 0
            and rival_dom_ans == 0
            and type_row is not None
            and (type_row["me_answers"] == 0 or type_row["gap"] >= 3)
            and (type_row["rival_answers"] > 0 or type_row["category_responses"] > 0)
        ):
            presence_status = "weak_type"
        else:
            presence_status = "shared"

        dom["me_answers"] = me_dom_ans
        dom["rival_answers"] = rival_dom_ans
        dom["presence_status"] = presence_status
        dom["presence_label"] = PRESENCE_STATUS_LABELS_KO[presence_status]

        for u in dom.get("urls", []):
            raw_pages.append(
                {
                    "url": u["url"],
                    "title": u["title"],
                    "domain": dom["domain"],
                    "type": dom["type"],
                    "type_label": dom["type_label"],
                    "responses": u["responses"],
                    "total_answers": total_answers if total_answers > 0 else None,
                    "rate": u["rate"],
                    "me_domain_answers": me_dom_ans,
                    "rival_domain_answers": rival_dom_ans,
                    "presence_status": presence_status,
                    "presence_label": dom["presence_label"],
                    "models": list(dom.get("models", [])),
                }
            )

    raw_pages.sort(
        key=lambda p: (
            PRESENCE_STATUS_ORDER.get(p["presence_status"], 9),
            -p["responses"],
            p["domain"],
            p["url"],
        )
    )
    cited_pages: list[dict[str, Any]] = []
    seen_urls: set[str] = set()
    for page in raw_pages:
        if page["url"] in seen_urls:
            continue
        seen_urls.add(page["url"])
        cited_pages.append(page)
        if len(cited_pages) >= 10:
            break

    comparison = {
        "by_type": rows,
        "category_top_domains": top_domains,
        "category_answers_total": total_answers if total_answers > 0 else None,
        "denominator_note": (
            f"카테고리 인용 비율은 유효 답변 총 {total_answers}건(answers)을 분모로 계산했습니다."
            if total_answers > 0
            else "브랜드별 출처 수치는 최근 4주 언급 답변 기준 인용 건수입니다."
        ),
    }
    return comparison, by_model_type, cited_pages


def _build_regions_evidence(
    me_overview: dict[str, Any],
    rival_overview: dict[str, Any],
    category_key: str | None,
) -> list[dict[str, Any]]:
    def _filter_regions(overview: dict[str, Any]) -> dict[str, dict[str, Any]]:
        raw = [_as_dict(r) for r in _as_list(overview.get("regions"))]
        if category_key:
            matched = [r for r in raw if not r.get("category_key") or r.get("category_key") == category_key]
            if matched:
                raw = matched
        mapped: dict[str, dict[str, Any]] = {}
        for r in raw:
            slug = str(r.get("region_slug") or r.get("slug") or "")
            if slug:
                mapped[slug] = r
        return mapped

    me_map = _filter_regions(me_overview)
    rival_map = _filter_regions(rival_overview)
    slugs = list(dict.fromkeys(list(me_map.keys()) + list(rival_map.keys())))

    result: list[dict[str, Any]] = []
    for slug in slugs:
        mr = me_map.get(slug, {})
        rr = rival_map.get(slug, {})
        me_rank = _to_int(mr.get("rank"))
        rival_rank = _to_int(rr.get("rank"))
        name = str(
            mr.get("region_name_ko")
            or rr.get("region_name_ko")
            or mr.get("name_ko")
            or rr.get("name_ko")
            or slug
        )
        total = _to_int(mr.get("total")) or _to_int(rr.get("total"))
        week_start = mr.get("week_start") or rr.get("week_start")

        if me_rank is None and rival_rank is not None:
            status = "missing"
        elif me_rank is None and rival_rank is None:
            status = "unranked"
        elif rival_rank is None:
            status = "ahead"
        elif me_rank > rival_rank:
            status = "behind"
        elif me_rank < rival_rank:
            status = "ahead"
        else:
            status = "even"

        result.append(
            {
                "region_slug": slug,
                "region_name": name,
                "me_rank": me_rank,
                "rival_rank": rival_rank,
                "total": total,
                "week_start": str(week_start) if week_start else None,
                "status": status,
            }
        )
    return result


def _find_rival_co_mention(
    me_overview: dict[str, Any],
    rival_entity: dict[str, Any],
) -> tuple[int | None, dict[str, Any] | None]:
    co_list = [_as_dict(c) for c in _as_list(me_overview.get("co_mentions"))]
    co_list.sort(key=lambda c: _to_int(c.get("answers")) or 0, reverse=True)

    r_id = rival_entity.get("id")
    r_slug = rival_entity.get("slug")
    r_name = rival_entity.get("name")

    for idx, item in enumerate(co_list, start=1):
        c_id = item.get("id") or item.get("entity_id")
        if r_id and c_id == r_id:
            return idx, item
        if r_slug and item.get("slug") == r_slug:
            return idx, item
        if r_name and item.get("name") == r_name:
            return idx, item
    return None, None


def _build_prescriptions(
    omission_types: list[dict[str, Any]],
    surfaces: list[dict[str, Any]],
    missing_questions: list[dict[str, Any]],
    source_comparison: dict[str, Any],
    by_model_type: dict[str, dict[str, int]],
    trend_direction: str,
    trend_from: int | None,
    trend_to: int | None,
) -> list[dict[str, Any]]:
    candidates: list[dict[str, Any]] = []
    source_by_type = {row["type"]: row for row in source_comparison.get("by_type", [])}

    # 1. 사각지대 AI가 인용하는 출처 유형 우선 점검
    blind_surfaces = [s for s in surfaces if s.get("is_blind_spot")]
    if blind_surfaces:
        agg_types: dict[str, int] = {}
        for bs in blind_surfaces:
            model_counts = by_model_type.get(bs["model_id"], {})
            for stype, cnt in model_counts.items():
                agg_types[stype] = agg_types.get(stype, 0) + cnt

        top_types = sorted(agg_types.items(), key=lambda kv: kv[1], reverse=True)[:2]
        surf_names = ", ".join(s["name"] for s in blind_surfaces)
        if top_types:
            type_labels = ", ".join(
                SOURCE_TYPE_LABELS_KO.get(t, t) for t, _ in top_types
            )
            action = (
                f"{surf_names}에서 언급이 0건인 상태입니다. "
                f"해당 AI 답변에서 비중이 높게 나타난 {type_labels} 출처의 브랜드 등록 정보와 최신성을 우선 점검해 보세요."
            )
            observation = (
                f"{surf_names} 미언급과 함께 해당 AI 답변의 {type_labels} 인용 비중이 높게 관찰되었습니다."
            )
        else:
            action = (
                f"{surf_names}에서 언급이 0건인 상태입니다. "
                "해당 AI 서비스가 주로 참고하는 외부 디렉토리·공식 사이트의 크롤링 허용 및 기본 정보를 점검해 보세요."
            )
            observation = (
                f"다른 AI 서비스에서는 언급되지만 {surf_names}에서는 0건으로 관찰되었습니다."
            )

        candidates.append(
            {
                "id": "rx_blind_spot_surface",
                "priority": 1,
                "trigger": "surface_blind_spot",
                "title": f"사각지대 AI({surf_names}) 선호 출처 우선 점검",
                "action": action,
                "observation": observation,
                "evidence": {
                    "surfaces": [s["name"] for s in blind_surfaces],
                    "top_source_types": [
                        {
                            "type": t,
                            "label_ko": SOURCE_TYPE_LABELS_KO.get(t, t),
                            "responses": cnt,
                        }
                        for t, cnt in top_types
                    ],
                },
            }
        )

    # 2. directory 출처 격차 (1~2건 미세 차이 오탐을 막기 위해 최소 3건 격차 가드 적용)
    dir_row = source_by_type.get("directory")
    if dir_row and dir_row["gap"] >= 3:
        candidates.append(
            {
                "id": "rx_directory_gap",
                "priority": 2,
                "trigger": "directory_source_gap",
                "title": "지도·플레이스·디렉토리 기본 정보 정비",
                "action": (
                    "주요 지도·플레이스·업종 디렉토리에 브랜드 공식명, 대표 메뉴·서비스, "
                    "지역 매장 정보, 공식 웹사이트 링크가 누락 없이 일관되게 등록되어 있는지 점검해 보세요."
                ),
                "observation": (
                    f"경쟁사 언급 답변의 지도·디렉토리 출처({dir_row['rival_answers']}건)와 "
                    f"우리 브랜드({dir_row['me_answers']}건) 사이의 격차가 함께 관찰되었습니다."
                ),
                "evidence": {
                    "source_type": "directory",
                    "me_answers": dir_row["me_answers"],
                    "rival_answers": dir_row["rival_answers"],
                    "gap": dir_row["gap"],
                },
            }
        )

    # 3. compare 의도 질문 누락
    compare_missing = [q for q in missing_questions if q.get("intent") == "compare"]
    if compare_missing:
        sample_q = compare_missing[0]["text"]
        candidates.append(
            {
                "id": "rx_compare_content",
                "priority": 3,
                "trigger": "compare_question_gap",
                "title": "비교형 질문 대응 기준표·FAQ 정리",
                "action": (
                    "가격, 메뉴·서비스 구성, 이용 조건 등 고객이 브랜드끼리 비교할 때 묻는 항목을 "
                    "공식 웹사이트에 명확한 기준표와 FAQ 형태로 정리해 보세요."
                ),
                "observation": (
                    f"비교 의도 질문 {len(compare_missing)}건(예: \"{sample_q}\")에서 "
                    "경쟁사 대비 낮은 포함률이 함께 관찰되었습니다."
                ),
                "evidence": {
                    "compare_missing_count": len(compare_missing),
                    "sample_questions": [q["text"] for q in compare_missing[:3]],
                },
            }
        )

    # 4. community 출처 격차 (1~2건 미세 차이 오탐을 막기 위해 최소 3건 격차 가드 적용)
    comm_row = source_by_type.get("community")
    if comm_row and comm_row["gap"] >= 3:
        candidates.append(
            {
                "id": "rx_community_gap",
                "priority": 4,
                "trigger": "community_source_gap",
                "title": "커뮤니티 후기·언급 자산 점검",
                "action": (
                    "주요 카페·커뮤니티에서 우리 브랜드가 어떤 키워드로 언급되고 있는지 확인하고, "
                    "실제 고객이 자주 묻는 정보(메뉴 특징, 이용 팁, 매장 안내)를 알기 쉽게 정리해 보세요."
                ),
                "observation": (
                    f"경쟁사 언급 답변의 커뮤니티 출처({comm_row['rival_answers']}건)와 "
                    f"우리 브랜드({comm_row['me_answers']}건) 사이의 차이가 함께 관찰되었습니다."
                ),
                "evidence": {
                    "source_type": "community",
                    "me_answers": comm_row["me_answers"],
                    "rival_answers": comm_row["rival_answers"],
                    "gap": comm_row["gap"],
                },
            }
        )

    # 5. 순위 하락 추세
    if trend_direction == "down" and trend_from is not None and trend_to is not None:
        if missing_questions:
            decline_obs = (
                f"최근 측정 구간에서 순위 변화({trend_from}위 → {trend_to}위)와 "
                f"일부 질문의 낮은 포함률({len(missing_questions)}건)이 함께 관찰되었습니다."
            )
        else:
            decline_obs = (
                f"최근 측정 구간에서 카테고리 순위 변화({trend_from}위 → {trend_to}위)가 함께 관찰되었습니다."
            )
        candidates.append(
            {
                "id": "rx_rank_decline",
                "priority": 5,
                "trigger": "rank_decline_trend",
                "title": "최근 순위 하락 구간과 빠진 질문 점검",
                "action": (
                    "최근 순위가 낮아진 기간 전후로 경쟁사 대비 포함률이 낮은 질문 목록을 우선 확인하고, "
                    "해당 주제에 대한 공식 안내 페이지가 최신 상태인지 점검해 보세요."
                ),
                "observation": decline_obs,
                "evidence": {
                    "from_rank": trend_from,
                    "to_rank": trend_to,
                    "missing_question_count": len(missing_questions),
                },
            }
        )

    # 6. media 출처 격차 (directory·community와 동일하게 최소 3건 격차 가드 적용)
    media_row = source_by_type.get("media")
    if media_row and media_row["gap"] >= 3:
        candidates.append(
            {
                "id": "rx_media_gap",
                "priority": 6,
                "trigger": "media_source_gap",
                "title": "언론·미디어 소개 자료 점검",
                "action": (
                    "브랜드 소개, 대표 제품·서비스, 매장 현황 등 객관적인 사실 정보를 정리한 "
                    "보도·소개 자료가 외부 미디어와 공식 뉴스룸에 잘 정리되어 있는지 확인해 보세요."
                ),
                "observation": (
                    f"경쟁사 언급 답변의 언론·미디어 출처({media_row['rival_answers']}건)와 "
                    f"우리 브랜드({media_row['me_answers']}건) 사이의 차이가 함께 관찰되었습니다."
                ),
                "evidence": {
                    "source_type": "media",
                    "me_answers": media_row["me_answers"],
                    "rival_answers": media_row["rival_answers"],
                    "gap": media_row["gap"],
                },
            }
        )

    # 건강한 상태라면 불필요한 문제 처방을 지어내지 않음
    if len(omission_types) == 1 and omission_types[0].get("code") == "healthy":
        return []

    candidates.sort(key=lambda c: c["priority"])
    return candidates[:3]


def _extract_latest_methodology_version(
    me_trend: list[dict[str, Any]],
    rival_trend: list[dict[str, Any]],
) -> str | None:
    """추세 포인트에서 가장 최근 측정 주의 방법론 버전을 추출한다."""
    for trend in (me_trend, rival_trend):
        for point in reversed(trend):
            ver = point.get("methodology_version")
            if ver:
                return str(ver)
    return None


def _build_region_badges(
    me_rank: int | None,
    rival_rank: int | None,
    regions: list[dict[str, Any]],
) -> list[dict[str, Any]]:
    """전국 순위와 지역별 순위 격차를 비교해 지역 역전/강세/미집계/열세 배지를 생성한다."""
    if not regions:
        return []

    nat_me = me_rank
    nat_rival = rival_rank
    nat_behind = nat_me is None or (nat_rival is not None and nat_me > nat_rival)

    badges: list[tuple[int, int, str, dict[str, Any]]] = []
    for reg in regions:
        mr = reg.get("me_rank")
        rr = reg.get("rival_rank")
        slug = str(reg.get("region_slug") or "")
        name = str(reg.get("region_name") or slug)

        code: str | None = None
        tone = "info"
        text = ""
        delta: int | None = None
        magnitude = 0

        # 1) local_win: 전국 열세인데 지역에서는 우세
        if nat_behind and mr is not None and (rr is None or mr < rr):
            code = "local_win"
            tone = "positive"
            nat_part = f" · 전국 {nat_me}위" if nat_me is not None else ""
            if rr is not None:
                delta = rr - mr
                magnitude = delta
                text = f"우리 동네에선 이긴다 · {name} {mr}위 (경쟁사 {rr}위{nat_part})"
            else:
                delta = (nat_me - mr) if nat_me is not None else None
                magnitude = max(1, 100 - mr)
                text = f"우리 동네에선 이긴다 · {name} {mr}위 (경쟁사 미집계{nat_part})"
        # 2) local_strong: 전국 순위 대비 해당 지역 순위가 3계단 이상 높음
        elif nat_me is not None and mr is not None and (nat_me - mr) >= 3:
            code = "local_strong"
            tone = "info"
            delta = nat_me - mr
            magnitude = delta
            text = f"{name} 거점 강세 · 전국 {nat_me}위 → {name} {mr}위 (+{delta}계단)"
        # 3) local_missing: 경쟁사는 지역 순위가 있는데 우리는 미집계
        elif mr is None and rr is not None:
            code = "local_missing"
            tone = "danger"
            delta = None
            magnitude = max(1, 100 - rr)
            text = f"{name} 미집계 · 경쟁사 {rr}위"
        # 4) local_weak: 경쟁사 대비 5계단 이상 열세 또는 전국 대비 5계단 이상 열세
        elif mr is not None and (
            (rr is not None and (mr - rr) >= 5)
            or (nat_me is not None and (mr - nat_me) >= 5)
        ):
            code = "local_weak"
            tone = "warning"
            rival_diff = (mr - rr) if rr is not None else 0
            nat_diff = (mr - nat_me) if nat_me is not None else 0
            magnitude = max(rival_diff, nat_diff)
            delta = -magnitude
            if rr is not None and rival_diff >= 5:
                text = f"{name} 열세 · 우리 {mr}위 vs 경쟁사 {rr}위"
            else:
                text = f"{name} 열세 · 전국 {nat_me}위 → {name} {mr}위"

        if code is not None:
            badge = {
                "code": code,
                "label": REGION_BADGE_LABELS_KO[code],
                "tone": tone,
                "region_slug": slug,
                "region_name": name,
                "text": text,
                "me_rank": mr,
                "rival_rank": rr,
                "national_me_rank": nat_me,
                "national_rival_rank": nat_rival,
                "delta": delta,
            }
            badges.append((REGION_BADGE_ORDER[code], -magnitude, slug, badge))

    badges.sort(key=lambda item: (item[0], item[1], item[2]))
    return [item[3] for item in badges]


def _classify_steal_grade(
    me_rate: float,
    rival_rate: float,
    rival_mentions: int | None,
    gap: float,
) -> str:
    """뺏긴 질문의 심각도 등급(critical / high / medium)을 판정한다."""
    if me_rate == 0.0 and (rival_rate >= 0.40 or (rival_mentions or 0) >= 4):
        return "critical"
    if (me_rate == 0.0 and rival_rate < 0.40) or gap >= 0.35:
        return "high"
    return "medium"


def _pick_target_domains(
    category_top_domains: list[dict[str, Any]],
    target_source_type: str | None,
) -> list[dict[str, Any]]:
    """미션 카드에 연결할 타깃 도메인 최대 2개를 우선순위 순으로 선별한다."""
    if not category_top_domains:
        return []

    def _sort_key(d: dict[str, Any]) -> tuple[int, int, str]:
        return (
            PRESENCE_STATUS_ORDER.get(str(d.get("presence_status") or "shared"), 9),
            -int(d.get("responses") or 0),
            str(d.get("domain") or ""),
        )

    matched = [d for d in category_top_domains if target_source_type and d.get("type") == target_source_type]
    pool = matched if matched else list(category_top_domains)
    pool_sorted = sorted(pool, key=_sort_key)

    selected: list[dict[str, Any]] = []
    for dom in pool_sorted[:2]:
        selected.append(
            {
                "domain": dom["domain"],
                "type": dom["type"],
                "type_label": dom["type_label"],
                "responses": dom["responses"],
                "rate": dom["rate"],
                "me_answers": dom.get("me_answers", 0),
                "rival_answers": dom.get("rival_answers", 0),
                "presence_status": dom.get("presence_status", "shared"),
                "presence_label": dom.get("presence_label", PRESENCE_STATUS_LABELS_KO["shared"]),
                "urls": list(dom.get("urls", []))[:2],
            }
        )
    return selected


def _format_target_source_gap(
    source_by_type: dict[str, dict[str, Any]],
    target_source_type: str | None,
) -> dict[str, Any] | None:
    if not target_source_type or target_source_type not in source_by_type:
        return None
    row = source_by_type[target_source_type]
    return {
        "me_answers": row["me_answers"],
        "rival_answers": row["rival_answers"],
        "gap": row["gap"],
        "text": f"경쟁사 {row['rival_answers']}건 vs 우리 {row['me_answers']}건",
    }


def _build_missions(
    missing_questions: list[dict[str, Any]],
    omission_types: list[dict[str, Any]],
    prescriptions: list[dict[str, Any]],
    surfaces: list[dict[str, Any]],
    source_comparison: dict[str, Any],
    by_model_type: dict[str, dict[str, int]],
    rival_name: str,
    status: str,
) -> list[dict[str, Any]]:
    """뺏긴 질문 기반 주간 미션 카드(최대 5개) 또는 보완 미션(1~2개)을 생성한다."""
    if status == "partial_only":
        return []
    if status == "ok" and not missing_questions:
        return []

    by_type_rows = list(source_comparison.get("by_type", []))
    source_by_type = {row["type"]: row for row in by_type_rows}
    top_domains = list(source_comparison.get("category_top_domains", []))

    # 격차 >= 3 인 출처 유형 우선순위 목록 (directory -> community -> media -> portal -> 기타)
    preferred_gap_order = ("directory", "community", "media", "portal")
    gap_rows_all = [row for row in by_type_rows if row.get("gap", 0) >= 3]
    gap_source_types: list[dict[str, Any]] = []
    seen_gap_types: set[str] = set()
    for pref in preferred_gap_order:
        if pref in source_by_type and source_by_type[pref].get("gap", 0) >= 3:
            gap_source_types.append(source_by_type[pref])
            seen_gap_types.add(pref)
    for row in gap_rows_all:
        if row["type"] not in seen_gap_types:
            gap_source_types.append(row)
            seen_gap_types.add(row["type"])

    # 카테고리 최다 인용 출처 유형 (폴백용)
    top_cat_row = max(
        by_type_rows,
        key=lambda r: (r.get("category_responses", 0), r.get("rival_answers", 0)),
        default=None,
    )
    fallback_source_type = top_cat_row["type"] if top_cat_row else "other"

    surface_name_map = {s["model_id"]: s["name"] for s in surfaces}
    blind_spot_ids = {s["model_id"] for s in surfaces if s.get("is_blind_spot")}

    # 1) 뺏긴 질문이 있을 때: 질문 미션 카드 생성 (최대 5개)
    if missing_questions:
        graded_questions: list[tuple[int, float, int, str, str, dict[str, Any]]] = []
        for q in missing_questions:
            grade = _classify_steal_grade(
                me_rate=float(q.get("me_rate") or 0.0),
                rival_rate=float(q.get("rival_rate") or 0.0),
                rival_mentions=_to_int(q.get("rival_mentions")),
                gap=float(q.get("gap") or 0.0),
            )
            graded_questions.append(
                (
                    STEAL_GRADE_ORDER[grade],
                    -float(q.get("gap") or 0.0),
                    -(_to_int(q.get("rival_mentions")) or 0),
                    str(q.get("slug") or ""),
                    grade,
                    q,
                )
            )
        graded_questions.sort(key=lambda item: (item[0], item[1], item[2], item[3]))

        missions: list[dict[str, Any]] = []
        used_blind_spot = False
        used_compare = False
        used_source_types: set[str] = set()

        for _, _, _, _, grade, q in graded_questions[:5]:
            slug = str(q["slug"])
            text = str(q["text"])
            intent = str(q.get("intent") or "other")
            intent_label = str(q.get("intent_label") or INTENT_LABELS_KO.get(intent, intent))
            intent_inferred = bool(q.get("intent_inferred", False))

            m_m = _to_int(q.get("me_mentions"))
            m_t = _to_int(q.get("me_trials"))
            m_r = float(q.get("me_rate") or 0.0)
            r_m = _to_int(q.get("rival_mentions"))
            r_t = _to_int(q.get("rival_trials"))
            r_r = float(q.get("rival_rate") or 0.0)
            gap_val = float(q.get("gap") or 0.0)

            rival_cnt_str = (
                f"{rival_name} {r_m}/{r_t}회({_fmt_pct(r_r)})"
                if r_m is not None and r_t
                else f"{rival_name} {_fmt_pct(r_r)}"
            )
            me_cnt_str = (
                f"우리 {m_m}/{m_t}회({_fmt_pct(m_r)})"
                if m_m is not None and m_t
                else f"우리 {_fmt_pct(m_r)}"
            )
            q_obs = f"{rival_cnt_str} 대비 {me_cnt_str}"

            rival_only_ids = list(q.get("rival_only_model_ids") or [])
            overlap_blind_ids = [mid for mid in rival_only_ids if mid in blind_spot_ids]

            target_source_type: str = fallback_source_type
            action_title = ""
            action_detail = ""
            observation_basis = ""
            difficulty = "보통"
            estimated_time = "약 1시간"

            # 우선순위 1: 질문 내 사각지대 AI 포함 (최초 1회 배정)
            if overlap_blind_ids and not used_blind_spot:
                blind_names = ", ".join(surface_name_map.get(mid, mid) for mid in overlap_blind_ids)
                agg_blind_types: dict[str, int] = {}
                for mid in overlap_blind_ids:
                    for stype, cnt in by_model_type.get(mid, {}).items():
                        agg_blind_types[stype] = agg_blind_types.get(stype, 0) + cnt
                if agg_blind_types:
                    target_source_type = max(agg_blind_types.items(), key=lambda kv: kv[1])[0]
                elif gap_source_types:
                    target_source_type = gap_source_types[0]["type"]
                else:
                    target_source_type = fallback_source_type

                target_label = SOURCE_TYPE_LABELS_KO.get(target_source_type, target_source_type)
                action_title = f"사각지대 AI({blind_names}) 선호 {target_label} 점검"
                action_detail = (
                    f"{blind_names}에서 우리 브랜드가 0회로 관찰되었습니다. "
                    f"해당 AI가 자주 인용하는 {target_label} 대표 페이지에 브랜드 공식 정보·링크가 있는지 "
                    "점검한 뒤 다음 주 측정에서 변화를 확인하세요."
                )
                observation_basis = (
                    f"{q_obs}이며, {blind_names} 미언급과 {target_label} 인용 비중이 함께 관찰되었습니다."
                )
                difficulty = "쉬움"
                estimated_time = "약 30분"
                used_blind_spot = True
                used_source_types.add(target_source_type)

            # 우선순위 2: compare 의도 질문 (최초 1회 배정)
            elif intent == "compare" and not used_compare:
                unused_gap = next(
                    (row for row in gap_source_types if row["type"] not in used_source_types),
                    None,
                )
                if unused_gap is not None:
                    target_source_type = unused_gap["type"]
                elif gap_source_types:
                    target_source_type = gap_source_types[0]["type"]
                elif "portal" in source_by_type:
                    target_source_type = "portal"
                else:
                    target_source_type = "other"

                target_label = SOURCE_TYPE_LABELS_KO.get(target_source_type, target_source_type)
                action_title = "비교형 질문 대응 기준표·FAQ 정리"
                action_detail = (
                    f"가격·구성·이용 조건처럼 고객이 {rival_name}과 나란히 비교할 때 묻는 항목을 "
                    "공식 사이트 FAQ·기준표 페이지로 정리한 뒤 다음 주 측정에서 변화를 확인하세요."
                )
                if target_source_type in source_by_type and source_by_type[target_source_type].get("gap", 0) >= 3:
                    trow = source_by_type[target_source_type]
                    observation_basis = (
                        f"{q_obs}이며, 비교 의도 질문과 {target_label} 인용 격차"
                        f"(경쟁사 {trow['rival_answers']}건 vs 우리 {trow['me_answers']}건)가 함께 관찰되었습니다."
                    )
                else:
                    observation_basis = (
                        f"{q_obs}로, 비교 의도 질문에서 경쟁사 대비 낮은 포함률 격차가 관찰되었습니다."
                    )
                difficulty = "보통"
                estimated_time = "약 1~2시간"
                used_compare = True

            # 우선순위 3: 미사용 출처 격차 유형 (gap >= 3) 순환 배정
            else:
                next_gap_row = next(
                    (row for row in gap_source_types if row["type"] not in used_source_types),
                    None,
                )
                if next_gap_row is not None:
                    stype = next_gap_row["type"]
                    target_source_type = stype
                    target_label = SOURCE_TYPE_LABELS_KO.get(stype, stype)
                    used_source_types.add(stype)

                    if stype == "directory":
                        action_title = "지도·플레이스·디렉토리 기본 정보 점검"
                        action_detail = (
                            "지도·플레이스·업종 디렉토리의 브랜드 공식명, 대표 메뉴·서비스, 지역 매장, "
                            "공식 링크가 일관되게 등록되어 있는지 점검해 보세요."
                        )
                        difficulty = "쉬움"
                        estimated_time = "약 30분"
                    elif stype == "community":
                        action_title = "커뮤니티 주요 키워드·후기 정보 점검"
                        action_detail = (
                            "주요 카페·커뮤니티에서 언급되는 브랜드 키워드와 고객 질문을 확인하고, "
                            "자주 묻는 메뉴·이용 정보를 공식 안내에 반영한 뒤 다음 주 측정에서 변화를 확인하세요."
                        )
                        difficulty = "보통"
                        estimated_time = "약 1~2시간"
                    elif stype == "media":
                        action_title = "공식 뉴스룸·외부 미디어 사실 자료 정비"
                        action_detail = (
                            "브랜드 소개·대표 제품·매장 현황 등 객관 사실 자료를 공식 뉴스룸 및 "
                            "외부 미디어 소개 페이지에 최신 상태로 정리해 보세요."
                        )
                        difficulty = "높음"
                        estimated_time = "반나절"
                    elif stype == "portal":
                        action_title = "포털·블로그 검색 상위 브랜드 정보 점검"
                        action_detail = (
                            "포털·블로그 검색 시 상위에 노출되는 브랜드 소개·메뉴·후기 관련 기본 정보가 "
                            "누락이나 구버전 없이 정리되어 있는지 점검해 보세요."
                        )
                        difficulty = "보통"
                        estimated_time = "약 1~2시간"
                    else:
                        action_title = f"{target_label} 대표 페이지 브랜드 정보 점검"
                        action_detail = (
                            f"카테고리 답변에서 자주 인용되는 {target_label} 채널의 브랜드 공식 소개·"
                            "대표 상품·링크 정보를 점검한 뒤 다음 주 측정에서 변화를 확인하세요."
                        )
                        difficulty = "보통"
                        estimated_time = "약 1시간"

                    observation_basis = (
                        f"{q_obs}이며, {target_label} 인용 격차"
                        f"(경쟁사 {next_gap_row['rival_answers']}건 vs 우리 {next_gap_row['me_answers']}건)가 함께 관찰되었습니다."
                    )

                # 우선순위 4: 뚜렷한 미사용 출처 격차가 없으면 질문 intent 기반 행동 생성
                else:
                    target_source_type = fallback_source_type
                    target_label = SOURCE_TYPE_LABELS_KO.get(target_source_type, target_source_type)
                    if intent == "best":
                        action_title = "대표 강점·핵심 메뉴 공식 소개 페이지 정비"
                        action_detail = (
                            "추천형 질문에 대응할 수 있도록 브랜드 대표 강점·핵심 메뉴 요약을 공식 안내 페이지에 정리하고, "
                            f"카테고리 주요 인용 출처({target_label}) 등재 여부를 점검해 보세요."
                        )
                        difficulty = "쉬움"
                        estimated_time = "약 1시간"
                    elif intent == "choose":
                        action_title = "상황별 선택 가이드·이용 추천 정보 정리"
                        action_detail = (
                            "고객 상황별 선택 기준과 대표 추천 구성을 공식 페이지에 알기 쉽게 정리하고, "
                            f"카테고리 주요 인용 출처({target_label}) 정보를 점검해 보세요."
                        )
                        difficulty = "보통"
                        estimated_time = "약 1시간"
                    elif intent == "transactional":
                        action_title = "주문·예약·매장 이용 안내 페이지 점검"
                        action_detail = (
                            "주문·배달·예약·창업 등 이용 단계에 필요한 핵심 안내가 최신 상태인지 확인하고, "
                            f"카테고리 주요 인용 출처({target_label}) 링크를 점검해 보세요."
                        )
                        difficulty = "쉬움"
                        estimated_time = "약 1시간"
                    elif intent == "compare":
                        action_title = "비교 항목별 공식 안내·FAQ 보완"
                        action_detail = (
                            "고객이 브랜드 간 차이를 확인할 때 자주 묻는 비교 항목을 공식 FAQ에 보완하고, "
                            f"카테고리 주요 인용 출처({target_label}) 정보를 점검해 보세요."
                        )
                        difficulty = "보통"
                        estimated_time = "약 1~2시간"
                    else:
                        action_title = f"{target_label} 주요 인용 도메인 브랜드 정보 점검"
                        action_detail = (
                            "해당 질문 주제와 관련된 공식 안내 페이지를 최신 상태로 정비하고, "
                            f"카테고리 주요 인용 출처({target_label}) 등재 여부를 점검해 보세요."
                        )
                        difficulty = "보통"
                        estimated_time = "약 1시간"

                    observation_basis = (
                        f"{q_obs}로, 해당 질문에서 경쟁사 대비 포함률 격차가 관찰되었습니다."
                    )

            target_source_label = SOURCE_TYPE_LABELS_KO.get(target_source_type, target_source_type)
            missions.append(
                {
                    "id": f"mission_{slug}",
                    "card_kind": "question",
                    "question_slug": slug,
                    "question_text": text,
                    "intent": intent,
                    "intent_label": intent_label,
                    "intent_inferred": intent_inferred,
                    "me_mentions": m_m,
                    "me_trials": m_t,
                    "me_rate": round(m_r, 4),
                    "me_in_top10": bool(q.get("me_in_top10", False)),
                    "rival_mentions": r_m,
                    "rival_trials": r_t,
                    "rival_rate": round(r_r, 4),
                    "gap": round(gap_val, 4),
                    "rival_only_models": list(q.get("rival_only_models") or []),
                    "steal_grade": grade,
                    "steal_grade_label": STEAL_GRADE_LABELS_KO[grade],
                    "target_source_type": target_source_type,
                    "target_source_label": target_source_label,
                    "target_source_gap": _format_target_source_gap(source_by_type, target_source_type),
                    "target_domains": _pick_target_domains(top_domains, target_source_type),
                    "action_title": action_title,
                    "action_detail": action_detail,
                    "observation_basis": observation_basis,
                    "difficulty": difficulty,
                    "estimated_time": estimated_time,
                }
            )
        return missions

    # 2) missing_questions가 0개이지만 누락 유형이 감지된 경우: 보완 미션 1~2개 생성
    if status == "omission_detected":
        supplements: list[dict[str, Any]] = []
        if prescriptions:
            for rx in prescriptions[:2]:
                rx_ev = _as_dict(rx.get("evidence"))
                t_type = rx_ev.get("source_type")
                if not t_type and isinstance(rx_ev.get("top_source_types"), list) and rx_ev["top_source_types"]:
                    t_type = _as_dict(rx_ev["top_source_types"][0]).get("type")
                if not t_type:
                    t_type = fallback_source_type
                t_type_str = str(t_type)
                supplements.append(
                    {
                        "id": f"mission_supp_{rx['id']}",
                        "card_kind": "supplement",
                        "question_slug": None,
                        "question_text": rx["title"],
                        "intent": "other",
                        "intent_label": "보완 점검",
                        "intent_inferred": False,
                        "me_mentions": None,
                        "me_trials": None,
                        "me_rate": None,
                        "me_in_top10": False,
                        "rival_mentions": None,
                        "rival_trials": None,
                        "rival_rate": None,
                        "gap": None,
                        "rival_only_models": [],
                        "steal_grade": "medium",
                        "steal_grade_label": "보완 점검",
                        "target_source_type": t_type_str,
                        "target_source_label": SOURCE_TYPE_LABELS_KO.get(t_type_str, t_type_str),
                        "target_source_gap": _format_target_source_gap(source_by_type, t_type_str),
                        "target_domains": _pick_target_domains(top_domains, t_type_str),
                        "action_title": rx["title"],
                        "action_detail": rx["action"],
                        "observation_basis": rx["observation"],
                        "difficulty": "쉬움" if t_type_str == "directory" else "보통",
                        "estimated_time": "약 30분" if t_type_str == "directory" else "약 1시간",
                    }
                )
        elif omission_types and omission_types[0].get("code") != "healthy":
            top_om = omission_types[0]
            om_code = str(top_om.get("code") or "omission")
            t_type_str = "directory" if om_code == "regional_gap" else fallback_source_type
            if om_code == "regional_gap":
                action_title = "지역별 매장·플레이스 등록 정보 점검"
                action_detail = (
                    "순위 미집계 또는 열세로 관찰된 지역의 매장 주소, 지역명 표기, "
                    "지도·플레이스 정보를 점검한 뒤 다음 주 측정에서 변화를 확인하세요."
                )
            else:
                action_title = f"{top_om.get('label', '노출 격차')} 보완 점검"
                action_detail = (
                    "공식 사이트의 브랜드 핵심 소개와 카테고리 주요 인용 출처의 등재 정보를 "
                    "점검한 뒤 다음 주 측정에서 변화를 확인하세요."
                )
            supplements.append(
                {
                    "id": f"mission_supp_{om_code}",
                    "card_kind": "supplement",
                    "question_slug": None,
                    "question_text": str(top_om.get("label") or action_title),
                    "intent": "other",
                    "intent_label": "보완 점검",
                    "intent_inferred": False,
                    "me_mentions": None,
                    "me_trials": None,
                    "me_rate": None,
                    "me_in_top10": False,
                    "rival_mentions": None,
                    "rival_trials": None,
                    "rival_rate": None,
                    "gap": None,
                    "rival_only_models": [],
                    "steal_grade": "medium",
                    "steal_grade_label": "보완 점검",
                    "target_source_type": t_type_str,
                    "target_source_label": SOURCE_TYPE_LABELS_KO.get(t_type_str, t_type_str),
                    "target_source_gap": _format_target_source_gap(source_by_type, t_type_str),
                    "target_domains": _pick_target_domains(top_domains, t_type_str),
                    "action_title": action_title,
                    "action_detail": action_detail,
                    "observation_basis": f"{top_om.get('summary', '')} 관련 지표 편차가 함께 관찰되었습니다.",
                    "difficulty": "쉬움" if om_code == "regional_gap" else "보통",
                    "estimated_time": "약 30분" if om_code == "regional_gap" else "약 1시간",
                }
            )
        return supplements

    return []


def _build_defense_info(
    me_overview: dict[str, Any],
    rival_overview: dict[str, Any],
    rival_entity: dict[str, Any],
) -> dict[str, Any]:
    """건강한 브랜드(방어 모드)를 위한 추격 주시 질문(최대 2개)과 추천 경쟁사(최대 2개)를 생성한다."""
    me_by_key: dict[str, dict[str, Any]] = {}
    for raw_q in _as_list(me_overview.get("questions")):
        q = _as_dict(raw_q)
        key = str(q.get("slug") or q.get("id") or q.get("text") or "")
        if key:
            me_by_key[key] = q

    rival_by_key: dict[str, dict[str, Any]] = {}
    for raw_q in _as_list(rival_overview.get("questions")):
        q = _as_dict(raw_q)
        key = str(q.get("slug") or q.get("id") or q.get("text") or "")
        if key:
            rival_by_key[key] = q

    watch_candidates: list[tuple[float, float, str, dict[str, Any]]] = []
    for key, mq in me_by_key.items():
        rq = rival_by_key.get(key)
        if not rq:
            continue
        m_t, m_m, m_r = _question_counts(mq)
        r_t, r_m, r_r = _question_counts(rq)
        if m_r is None or r_r is None or m_r <= 0:
            continue
        lead_gap = round(m_r - r_r, 4)
        if 0.0 <= lead_gap <= 0.20:
            slug = str(mq.get("slug") or key)
            text = str(mq.get("text") or rq.get("text") or slug)
            watch_candidates.append(
                (
                    lead_gap,
                    -r_r,
                    slug,
                    {
                        "slug": slug,
                        "text": text,
                        "me_mentions": m_m,
                        "me_trials": m_t,
                        "me_rate": round(m_r, 4),
                        "rival_mentions": r_m,
                        "rival_trials": r_t,
                        "rival_rate": round(r_r, 4),
                        "lead_gap": lead_gap,
                    },
                )
            )
    watch_candidates.sort(key=lambda item: (item[0], item[1], item[2]))
    watch_questions = [item[3] for item in watch_candidates[:2]]

    # 현재 경쟁사 및 자기 자신을 제외한 상위 동시언급 브랜드 추천 (최대 2개)
    me_entity = _as_dict(me_overview.get("entity"))
    excluded_ids = {x for x in (rival_entity.get("id"), me_entity.get("id")) if x}
    excluded_slugs = {x for x in (rival_entity.get("slug"), me_entity.get("slug")) if x}
    excluded_names = {x for x in (rival_entity.get("name"), me_entity.get("name")) if x}

    co_candidates: list[dict[str, Any]] = []
    for raw_c in _as_list(me_overview.get("co_mentions")):
        c = _as_dict(raw_c)
        c_id = c.get("id") or c.get("entity_id")
        c_slug = c.get("slug")
        c_name = c.get("name")
        if not (c_id or c_name):
            continue
        if (
            (c_id and c_id in excluded_ids)
            or (c_slug and c_slug in excluded_slugs)
            or (c_name and c_name in excluded_names)
        ):
            continue
        co_candidates.append(
            {
                "id": str(c_id) if c_id else None,
                "slug": str(c_slug) if c_slug else None,
                "name": str(c_name or c_id),
                "answers": max(0, _to_int(c.get("answers")) or 0),
                "questions": max(0, _to_int(c.get("questions")) or 0),
            }
        )
    co_candidates.sort(key=lambda item: (-item["answers"], -item["questions"], item["name"]))
    suggested_rivals = co_candidates[:2]

    return {
        "watch_questions": watch_questions,
        "suggested_rivals": suggested_rivals,
    }


def _summarize_question_histories(
    question_histories: dict[str, dict[str, Any]] | None,
    me_entity: dict[str, Any],
    rival_entity: dict[str, Any],
) -> dict[str, dict[str, Any]]:
    """GET /questions/{slug}/history 응답(points)에서 내 브랜드·경쟁사의 주간 이력을 요약한다."""
    if not isinstance(question_histories, dict) or not question_histories:
        return {}

    me_keys = {
        str(v).strip()
        for v in (me_entity.get("id"), me_entity.get("slug"))
        if v and str(v).strip()
    }
    rival_keys = {
        str(v).strip()
        for v in (rival_entity.get("id"), rival_entity.get("slug"))
        if v and str(v).strip()
    }
    if not me_keys and not rival_keys:
        return {}

    summaries: dict[str, dict[str, Any]] = {}
    for slug, raw_hist in question_histories.items():
        if not slug or not isinstance(raw_hist, dict):
            continue
        raw_points = _as_list(raw_hist.get("points"))
        if not raw_points:
            continue

        # model_id == None(교차 모델 주간 순위) 포인트를 우선 사용, 없으면 주별 임의 포인트 집계
        cross_points = [
            _as_dict(p)
            for p in raw_points
            if isinstance(p, dict) and p.get("model_id") is None and p.get("week_start")
        ]
        use_points = cross_points if cross_points else [
            _as_dict(p) for p in raw_points if isinstance(p, dict) and p.get("week_start")
        ]
        if not use_points:
            continue

        week_buckets: dict[str, dict[str, Any]] = {}
        for p in use_points:
            wk = str(p.get("week_start") or "").strip()
            ent_id = str(p.get("entity_id") or "").strip()
            if not wk:
                continue
            bucket = week_buckets.setdefault(
                wk,
                {
                    "week_start": wk,
                    "me_mentioned": False,
                    "me_rank": None,
                    "rival_mentioned": False,
                    "rival_rank": None,
                },
            )
            mentioned = bool(p.get("mentioned"))
            rank = _to_int(p.get("rank"))
            if ent_id in me_keys:
                if mentioned:
                    bucket["me_mentioned"] = True
                if rank is not None and (bucket["me_rank"] is None or rank < bucket["me_rank"]):
                    bucket["me_rank"] = rank
            elif ent_id in rival_keys:
                if mentioned:
                    bucket["rival_mentioned"] = True
                if rank is not None and (bucket["rival_rank"] is None or rank < bucket["rival_rank"]):
                    bucket["rival_rank"] = rank

        ordered_weeks = [week_buckets[wk] for wk in sorted(week_buckets.keys())][-4:]
        if not ordered_weeks:
            continue

        me_weeks = sum(1 for w in ordered_weeks if w["me_mentioned"])
        rival_weeks = sum(1 for w in ordered_weeks if w["rival_mentioned"])
        total_weeks = len(ordered_weeks)
        summaries[str(slug)] = {
            "weeks": ordered_weeks,
            "weeks_count": total_weeks,
            "me_mentioned_weeks": me_weeks,
            "rival_mentioned_weeks": rival_weeks,
            "summary_text": (
                f"최근 {total_weeks}주 질문 이력: "
                f"우리 {me_weeks}/{total_weeks}주 언급 vs 경쟁사 {rival_weeks}/{total_weeks}주 언급"
            ),
        }

    return summaries


def attach_question_histories(
    report: dict[str, Any],
    question_histories: dict[str, dict[str, Any]] | None,
) -> dict[str, Any]:
    """기존 diagnose() 결과에 질문별 주간 이력 요약을 결합한다."""
    if not isinstance(report, dict) or not question_histories:
        return report
    me_entity = _as_dict(report.get("me"))
    rival_entity = _as_dict(report.get("rival"))
    summaries = _summarize_question_histories(question_histories, me_entity, rival_entity)
    if not summaries:
        return report

    merged = dict(_as_dict(report.get("question_histories")))
    merged.update(summaries)
    report["question_histories"] = merged
    for m in _as_list(report.get("missions")):
        if isinstance(m, dict):
            m_slug = m.get("question_slug")
            if m_slug and m_slug in merged:
                m["history_summary"] = merged[m_slug]
    return report


def diagnose(
    me_overview: dict[str, Any] | None,
    rival_overview: dict[str, Any] | None,
    matrix: dict[str, Any] | None,
    citations: dict[str, Any] | None,
    category_key: str | None = None,
    category_questions: dict[str, Any] | None = None,
    question_histories: dict[str, dict[str, Any]] | None = None,
) -> dict[str, Any]:
    """내 브랜드와 경쟁사의 GenRank 데이터를 비교해 주간 미션 보드와 근거 데이터를 생성하는 순수 함수."""
    me_ov = _as_dict(me_overview)
    rival_ov = _as_dict(rival_overview)
    mat = _as_dict(matrix)
    cit = _as_dict(citations)

    partial: list[str] = []
    if not me_ov:
        partial.append("me_overview")
    if not rival_ov:
        partial.append("rival_overview")
    if not mat or (not _as_list(mat.get("rows")) and not _as_list(mat.get("surfaces"))):
        partial.append("matrix")
    if not cit or (not _as_list(cit.get("types")) and not _as_list(cit.get("domains"))):
        partial.append("citations")

    for p in _as_list(me_ov.get("partial")):
        partial.append(f"me:{p}")
    for p in _as_list(rival_ov.get("partial")):
        partial.append(f"rival:{p}")

    me_entity = _as_dict(me_ov.get("entity"))
    rival_entity = _as_dict(rival_ov.get("entity"))
    me_name = str(me_entity.get("name") or "내 브랜드")
    rival_name = str(rival_entity.get("name") or "경쟁사")

    cat_key, cat_name = _select_category(me_ov, rival_ov, mat, preferred_key=category_key)
    me_cat = _find_category_entry(me_ov, cat_key)
    rival_cat = _find_category_entry(rival_ov, cat_key)

    me_row = _find_matrix_row(mat, me_entity)
    rival_row = _find_matrix_row(mat, rival_entity)

    me_rate, me_mentions, me_trials = _extract_inclusion_metrics(me_ov, me_cat, me_row)
    rival_rate, rival_mentions, rival_trials = _extract_inclusion_metrics(rival_ov, rival_cat, rival_row)

    me_mean_rank = _extract_mean_rank(me_ov)
    rival_mean_rank = _extract_mean_rank(rival_ov)

    me_rank = _to_int(me_cat.get("rank"))
    me_prev_rank = _to_int(me_cat.get("previous_rank"))
    rival_rank = _to_int(rival_cat.get("rank"))
    rival_prev_rank = _to_int(rival_cat.get("previous_rank"))

    me_rank_change = (
        me_prev_rank - me_rank
        if (me_rank is not None and me_prev_rank is not None)
        else None
    )
    rival_rank_change = (
        rival_prev_rank - rival_rank
        if (rival_rank is not None and rival_prev_rank is not None)
        else None
    )

    me_trend = _extract_trend_points(me_ov, cat_key)
    rival_trend = _extract_trend_points(rival_ov, cat_key)
    if not me_trend:
        partial.append("trend")

    trend_breaks = _detect_methodology_breaks(me_trend)
    trend_direction, trend_from, trend_to = _evaluate_trend_direction(
        me_trend, me_rank, me_prev_rank
    )

    surfaces = _build_surfaces_evidence(mat, me_row, rival_row)
    surface_name_map = {s["model_id"]: s["name"] for s in surfaces}
    cat_q_map = _build_category_question_intent_map(category_questions)
    missing_questions = _build_missing_questions(
        me_ov,
        rival_ov,
        cat_q_map=cat_q_map,
        surface_name_map=surface_name_map,
    )
    question_snapshots = _build_question_snapshots(me_ov, rival_ov)
    source_comparison, by_model_type, cited_pages = _build_source_comparison(
        me_ov, rival_ov, cit
    )
    regions = _build_regions_evidence(me_ov, rival_ov, cat_key)
    region_badges = _build_region_badges(me_rank, rival_rank, regions)
    methodology_version = _extract_latest_methodology_version(me_trend, rival_trend)
    has_regional_data = bool(regions)

    # 중복 제거된 partial 목록 (지역 데이터 부재는 전국 전용 카테고리의 정상 상태이므로 오류성 partial에서 제외)
    partial_unique = list(dict.fromkeys(partial))

    # --- 누락 유형 판정 (심각도순) ---
    omission_types: list[dict[str, Any]] = []

    # 1) not_called: inclusion_rate_4w가 경쟁사의 절반 미만
    # 저빈도 구간의 미세 격차(예: 4% vs 1.5%) 오탐을 막기 위해 최소 10%p 절대 격차 가드 적용
    if (
        rival_rate is not None
        and rival_rate > 0
        and me_rate is not None
        and me_rate < (rival_rate * 0.5)
        and round(rival_rate - me_rate, 6) >= 0.10
    ):
        ratio = round(me_rate / rival_rate, 3)
        omission_types.append(
            {
                "code": "not_called",
                "label": "아예 안 불림",
                "severity": "high",
                "summary": (
                    f"최근 4주 AI 답변 포함률이 {_fmt_pct(me_rate)}"
                    + (f"({me_mentions}/{me_trials}회)" if me_mentions is not None and me_trials else "")
                    + f"로, {rival_name}의 {_fmt_pct(rival_rate)}"
                    + (f"({rival_mentions}/{rival_trials}회)" if rival_mentions is not None and rival_trials else "")
                    + " 대비 절반 미만으로 나타났습니다."
                ),
                "evidence": {
                    "me_inclusion_rate_4w": me_rate,
                    "me_mentions_4w": me_mentions,
                    "me_trials_4w": me_trials,
                    "rival_inclusion_rate_4w": rival_rate,
                    "rival_mentions_4w": rival_mentions,
                    "rival_trials_4w": rival_trials,
                    "ratio_to_rival": ratio,
                },
            }
        )

    # 2) surface_blind_spot: 일부 AI에서는 언급되지만 특정 AI에서는 mentions 0
    blind_spots = [s for s in surfaces if s.get("is_blind_spot")]
    active_surfaces = [s for s in surfaces if (s.get("me_mentions") or 0) > 0]
    if blind_spots and active_surfaces:
        names = ", ".join(s["name"] for s in blind_spots)
        omission_types.append(
            {
                "code": "surface_blind_spot",
                "label": "특정 AI에서만 빠짐",
                "severity": "high",
                "summary": (
                    f"전체 {len(surfaces)}개 AI 서비스 중 {len(active_surfaces)}곳에서는 언급되었으나, "
                    f"{names}에서는 0회 언급으로 사각지대가 관찰되었습니다."
                ),
                "evidence": {
                    "blind_spot_surfaces": [
                        {
                            "model_id": s["model_id"],
                            "name": s["name"],
                            "me_mentions": s["me_mentions"],
                            "me_trials": s["me_trials"],
                            "rival_mentions": s["rival_mentions"],
                            "rival_trials": s["rival_trials"],
                        }
                        for s in blind_spots
                    ],
                    "active_surface_count": len(active_surfaces),
                    "total_surface_count": len(surfaces),
                },
            }
        )

    # 3) called_late: 평균 추천 순위(mean_rank)가 경쟁사보다 2 이상 뒤
    if (
        me_mean_rank is not None
        and rival_mean_rank is not None
        and (me_mean_rank - rival_mean_rank) >= 2.0
    ):
        rank_gap = round(me_mean_rank - rival_mean_rank, 2)
        omission_types.append(
            {
                "code": "called_late",
                "label": "불리긴 하는데 뒤에 불림",
                "severity": "medium",
                "summary": (
                    f"AI 답변 내 평균 추천 순위가 {me_mean_rank}위로, "
                    f"{rival_name}({rival_mean_rank}위)보다 평균 {rank_gap}단계 뒤에서 언급되었습니다."
                ),
                "evidence": {
                    "me_mean_rank": me_mean_rank,
                    "rival_mean_rank": rival_mean_rank,
                    "rank_gap": rank_gap,
                },
            }
        )

    # 4) overshadowed: co_mentions 상위에 경쟁사가 있고 카테고리 순위는 경쟁사가 위
    co_rank, co_item = _find_rival_co_mention(me_ov, rival_entity)
    co_answers = _to_int((co_item or {}).get("answers")) or 0
    # 1~2건의 우발적 동시 언급으로 밀림 판정하는 오탐을 막기 위해 최소 3건 동시 언급 가드 적용
    if (
        co_rank is not None
        and co_rank <= 5
        and co_answers >= 3
        and rival_rank is not None
        and (me_rank is None or rival_rank < me_rank)
    ):
        co_questions = _to_int((co_item or {}).get("questions")) or 0
        omission_types.append(
            {
                "code": "overshadowed",
                "label": "같이 불리는데 밀림",
                "severity": "medium",
                "summary": (
                    f"AI 답변에서 {rival_name}과 함께 언급되는 빈도가 상위({co_rank}위, {co_answers}건)이지만, "
                    f"카테고리 순위는 {rival_name} {rival_rank}위 대비 {me_name} "
                    + (f"{me_rank}위" if me_rank is not None else "순위권 밖")
                    + "로 뒤처져 있습니다."
                ),
                "evidence": {
                    "co_mention_rank": co_rank,
                    "co_mention_answers": co_answers,
                    "co_mention_questions": co_questions,
                    "me_category_rank": me_rank,
                    "rival_category_rank": rival_rank,
                },
            }
        )

    # 5) regional_gap: 특정 지역에서만 순위 없음/하위 또는 지역 간 큰 편차
    # 약세가 아닌 지역을 곧바로 강세로 분류하지 않고 weak/neutral/strong 3단계로 구분
    weak_regions: list[dict[str, Any]] = []
    neutral_regions: list[dict[str, Any]] = []
    strong_regions: list[dict[str, Any]] = []
    me_ranked_values = [r["me_rank"] for r in regions if r["me_rank"] is not None]
    min_me_region_rank = min(me_ranked_values) if me_ranked_values else None

    for reg in regions:
        mr = reg["me_rank"]
        rr = reg["rival_rank"]
        is_weak = False
        if mr is None and (rr is not None or min_me_region_rank is not None):
            is_weak = True
        elif mr is not None and rr is not None and (mr - rr) >= 5:
            is_weak = True
        elif mr is not None and min_me_region_rank is not None and (mr - min_me_region_rank) >= 5:
            is_weak = True

        region_entry = {
            "region_slug": reg["region_slug"],
            "region_name": reg["region_name"],
            "me_rank": mr,
            "rival_rank": rr,
        }
        if is_weak:
            weak_regions.append(region_entry)
        elif mr is not None and mr <= 5 and (rr is None or mr <= rr):
            strong_regions.append(region_entry)
        else:
            neutral_regions.append(region_entry)

    if weak_regions:
        weak_names = ", ".join(r["region_name"] for r in weak_regions)
        omission_types.append(
            {
                "code": "regional_gap",
                "label": "지역 편차",
                "severity": "medium",
                "summary": (
                    f"비교 대상 {len(regions)}개 지역 중 {weak_names} 지역에서 "
                    "순위 미집계 또는 상대적 하위권 편차가 관찰되었습니다."
                ),
                "evidence": {
                    "weak_regions": weak_regions,
                    "neutral_regions": neutral_regions,
                    "strong_regions": strong_regions,
                    "total_regions_compared": len(regions),
                },
            }
        )

    # 비교 가능한 핵심 데이터가 존재하는지 확인
    has_core_data = any(
        [
            me_rate is not None,
            rival_rate is not None,
            me_rank is not None,
            rival_rank is not None,
            bool(surfaces),
            bool(regions),
        ]
    )

    # 6) healthy: 위 누락 유형이 없고 비교 데이터가 있을 때
    if not omission_types and has_core_data:
        omission_types.append(
            {
                "code": "healthy",
                "label": "지금은 잘 불리고 있음",
                "severity": "ok",
                "summary": (
                    f"최근 4주 기준 {me_name}{_topic_particle(me_name)} {rival_name} 대비 뚜렷한 누락 징후가 관찰되지 않았습니다. "
                    "현재 노출 흐름을 유지하며 주간 변화를 추적해 보세요."
                ),
                "evidence": {
                    "me_inclusion_rate_4w": me_rate,
                    "me_mentions_4w": me_mentions,
                    "me_trials_4w": me_trials,
                    "rival_inclusion_rate_4w": rival_rate,
                    "rival_mentions_4w": rival_mentions,
                    "rival_trials_4w": rival_trials,
                    "me_category_rank": me_rank,
                    "rival_category_rank": rival_rank,
                    "me_mean_rank": me_mean_rank,
                    "rival_mean_rank": rival_mean_rank,
                },
            }
        )

    # 처방 생성 (최대 3개)
    prescriptions = _build_prescriptions(
        omission_types=omission_types,
        surfaces=surfaces,
        missing_questions=missing_questions,
        source_comparison=source_comparison,
        by_model_type=by_model_type,
        trend_direction=trend_direction,
        trend_from=trend_from,
        trend_to=trend_to,
    )

    # 판정 한 줄(headline) 및 전체 상태
    if not has_core_data:
        status = "partial_only"
        headline = "비교할 데이터가 충분하지 않아 일부 항목만 확인되었습니다."
    elif len(omission_types) == 1 and omission_types[0]["code"] == "healthy":
        status = "ok"
        headline = f"{me_name}{_topic_particle(me_name)} {rival_name} 대비 현재 AI 답변에서 안정적으로 불리고 있습니다."
    else:
        status = "omission_detected"
        top_labels = ", ".join(item["label"] for item in omission_types[:2])
        extra = f" 외 {len(omission_types) - 2}건" if len(omission_types) > 2 else ""
        headline = f"{me_name}{_topic_particle(me_name)} {rival_name} 대비 '{top_labels}'{extra} 징후가 관찰되었습니다."

    missions = _build_missions(
        missing_questions=missing_questions,
        omission_types=omission_types,
        prescriptions=prescriptions,
        surfaces=surfaces,
        source_comparison=source_comparison,
        by_model_type=by_model_type,
        rival_name=rival_name,
        status=status,
    )
    history_summaries = _summarize_question_histories(
        question_histories, me_entity, rival_entity
    )
    if history_summaries:
        for m in missions:
            m_slug = m.get("question_slug")
            if m_slug and m_slug in history_summaries:
                m["history_summary"] = history_summaries[m_slug]
    defense_info = _build_defense_info(me_ov, rival_ov, rival_entity)

    return {
        "me": {
            "id": me_entity.get("id"),
            "name": me_name,
            "slug": me_entity.get("slug"),
            "website": me_entity.get("website"),
        },
        "rival": {
            "id": rival_entity.get("id"),
            "name": rival_name,
            "slug": rival_entity.get("slug"),
            "website": rival_entity.get("website"),
        },
        "category": {
            "key": cat_key,
            "name": cat_name or cat_key or "미지정 카테고리",
        },
        "status": status,
        "headline": headline,
        "omission_types": omission_types,
        "prescriptions": prescriptions,
        "missions": missions,
        "cited_pages": cited_pages,
        "region_badges": region_badges,
        "has_regional_data": has_regional_data,
        "defense_info": defense_info,
        "question_snapshots": question_snapshots,
        "question_histories": history_summaries,
        "methodology_version": methodology_version,
        "evidence": {
            "ranking": {
                "category_key": cat_key,
                "category_name": cat_name,
                "me": {
                    "rank": me_rank,
                    "previous_rank": me_prev_rank,
                    "rank_change": me_rank_change,
                    "total": _to_int(me_cat.get("total")),
                    "score": _to_float(me_cat.get("score")),
                    "inclusion_rate_4w": me_rate,
                    "mentions_4w": me_mentions,
                    "trials_4w": me_trials,
                    "mean_rank": me_mean_rank,
                },
                "rival": {
                    "rank": rival_rank,
                    "previous_rank": rival_prev_rank,
                    "rank_change": rival_rank_change,
                    "total": _to_int(rival_cat.get("total")),
                    "score": _to_float(rival_cat.get("score")),
                    "inclusion_rate_4w": rival_rate,
                    "mentions_4w": rival_mentions,
                    "trials_4w": rival_trials,
                    "mean_rank": rival_mean_rank,
                },
                "trend": {
                    "me": me_trend,
                    "rival": rival_trend,
                    "me_direction": trend_direction,
                    "methodology_breaks": trend_breaks,
                },
            },
            "surfaces": surfaces,
            "missing_questions": missing_questions,
            "source_comparison": source_comparison,
            "regions": regions,
        },
        "partial": partial_unique,
        "is_partial": bool(partial_unique),
        "notices": list(DEFAULT_NOTICES),
    }
