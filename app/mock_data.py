"""가상 브랜드 기반의 GenRank API v2 예시(mock) 데이터.

실존 브랜드가 아닌 가상 외식 프랜차이즈 브랜드(햇살치킨, 달빛치킨)와
예시용 수치로 구성되어 있으며, GenRank API v2 응답 스키마를 그대로 따릅니다.
"""

from __future__ import annotations

MOCK_CATEGORY_KEY = "food-franchise-chicken"
MOCK_CATEGORY_NAME = "외식 프랜차이즈 · 치킨 (예시)"
MOCK_WEEK_START = "2026-12-13"
MOCK_NEXT_WEEK_START = "2026-12-20"

# 공통 주간 런 상태 (GET /runs)
MOCK_RUNS: dict = {
    "runs": [
        {
            "week_start": "2026-12-13",
            "scope": "ko",
            "status": "completed",
            "questions_total": 120,
            "questions_completed": 120,
            "started_at": "2026-12-13T00:05:00+09:00",
            "completed_at": "2026-12-13T03:40:00+09:00",
            "routes": ["categories", "entities", "questions", "sources"],
        },
        {
            "week_start": "2026-12-06",
            "scope": "ko",
            "status": "completed",
            "questions_total": 120,
            "questions_completed": 120,
            "started_at": "2026-12-06T00:05:00+09:00",
            "completed_at": "2026-12-06T03:35:00+09:00",
            "routes": ["categories", "entities", "questions", "sources"],
        },
        {
            "week_start": "2026-11-29",
            "scope": "ko",
            "status": "completed",
            "questions_total": 120,
            "questions_completed": 120,
            "started_at": "2026-11-29T00:05:00+09:00",
            "completed_at": "2026-11-29T03:30:00+09:00",
            "routes": ["categories", "entities", "questions", "sources"],
        },
        {
            "week_start": "2026-11-22",
            "scope": "ko",
            "status": "completed",
            "questions_total": 120,
            "questions_completed": 120,
            "started_at": "2026-11-22T00:05:00+09:00",
            "completed_at": "2026-11-22T03:28:00+09:00",
            "routes": ["categories", "entities", "questions", "sources"],
        },
    ]
}

# 검색 후보 엔터티 목록 (GET /entities/search)
MOCK_ENTITIES: list[dict] = [
    {
        "id": "ent_example_haetsal",
        "slug": "haetsal-chicken-example",
        "name": "햇살치킨",
        "type": "brand",
        "aliases": ["햇살치킨(예시)", "햇살 후라이드", "Haetsal Chicken"],
        "website": "https://haetsal-chicken.example",
        "region_id": None,
        "parent_entity_id": None,
        "categories": [
            {
                "key": MOCK_CATEGORY_KEY,
                "name_ko": MOCK_CATEGORY_NAME,
            }
        ],
        "score_summary": {
            "inclusion_rate_4w": 0.20,
            "trials_4w": 60,
            "mentions_4w": 12,
            "questions": 10,
        },
        "match": {
            "kind": "name",
            "score": 0.96,
        },
    },
    {
        "id": "ent_example_dalbit",
        "slug": "dalbit-chicken-example",
        "name": "달빛치킨",
        "type": "brand",
        "aliases": ["달빛치킨(예시)", "달빛 로스트", "Dalbit Chicken"],
        "website": "https://dalbit-chicken.example",
        "region_id": None,
        "parent_entity_id": None,
        "categories": [
            {
                "key": MOCK_CATEGORY_KEY,
                "name_ko": MOCK_CATEGORY_NAME,
            }
        ],
        "score_summary": {
            "inclusion_rate_4w": 0.60,
            "trials_4w": 60,
            "mentions_4w": 36,
            "questions": 10,
        },
        "match": {
            "kind": "name",
            "score": 0.96,
        },
    },
]

# 엔터티별 overview (GET /entities/{id}/overview)
MOCK_OVERVIEWS: dict[str, dict] = {
    "ent_example_haetsal": {
        "entity": {
            "id": "ent_example_haetsal",
            "slug": "haetsal-chicken-example",
            "name": "햇살치킨",
            "type": "brand",
            "aliases": ["햇살치킨(예시)", "햇살 후라이드", "Haetsal Chicken"],
            "website": "https://haetsal-chicken.example",
            "description": "예시용 가상 외식 프랜차이즈 브랜드(햇살치킨)입니다.",
            "region": None,
            "parent": None,
            "score_summary": {
                "inclusion_rate_4w": 0.20,
                "trials_4w": 60,
                "mentions_4w": 12,
                "questions": 10,
                "mean_rank": 5.2,
            },
        },
        "categories": [
            {
                "key": MOCK_CATEGORY_KEY,
                "name_ko": MOCK_CATEGORY_NAME,
                "rank": 11,
                "previous_rank": 9,
                "total": 40,
                "score": 18.4,
                "mentions_4w": 12,
                "trials_4w": 60,
                "questions": 10,
            }
        ],
        "questions": [
            {
                "id": "q_ex_01",
                "slug": "chicken-franchise-best-crispy",
                "text": "바삭한 후라이드 치킨 프랜차이즈 추천해줘",
                "intent": "best",
                "inclusion_rate_4w": 0.50,
                "trials_4w": 10,
                "mentions_4w": 5,
                "mean_rank": 4.4,
                "models": [
                    {"model_id": "chatgpt", "trials": 2, "mentions": 2, "mean_rank": 4.0, "cited": True},
                    {"model_id": "gemini", "trials": 2, "mentions": 0, "mean_rank": None, "cited": False},
                    {"model_id": "perplexity", "trials": 2, "mentions": 0, "mean_rank": None, "cited": False},
                    {"model_id": "claude", "trials": 2, "mentions": 2, "mean_rank": 4.5, "cited": False},
                    {"model_id": "naver-cue", "trials": 1, "mentions": 1, "mean_rank": 5.0, "cited": True},
                    {"model_id": "grok", "trials": 1, "mentions": 0, "mean_rank": None, "cited": False},
                ],
            },
            {
                "id": "q_ex_02",
                "slug": "chicken-franchise-family-delivery",
                "text": "가족과 주말에 시켜 먹기 좋은 치킨 브랜드는?",
                "intent": "choose",
                "inclusion_rate_4w": 0.40,
                "trials_4w": 10,
                "mentions_4w": 4,
                "mean_rank": 5.5,
                "models": [
                    {"model_id": "chatgpt", "trials": 2, "mentions": 2, "mean_rank": 5.0, "cited": True},
                    {"model_id": "gemini", "trials": 2, "mentions": 0, "mean_rank": None, "cited": False},
                    {"model_id": "perplexity", "trials": 2, "mentions": 0, "mean_rank": None, "cited": False},
                    {"model_id": "claude", "trials": 2, "mentions": 1, "mean_rank": 6.0, "cited": False},
                    {"model_id": "naver-cue", "trials": 1, "mentions": 1, "mean_rank": 5.5, "cited": False},
                    {"model_id": "grok", "trials": 1, "mentions": 0, "mean_rank": None, "cited": False},
                ],
            },
            {
                "id": "q_ex_03",
                "slug": "chicken-franchise-startup-compare",
                "text": "소자본 치킨 프랜차이즈 창업 브랜드 비교해줘",
                "intent": "compare",
                "inclusion_rate_4w": 0.00,
                "trials_4w": 10,
                "mentions_4w": 0,
                "mean_rank": None,
                "models": [
                    {"model_id": "chatgpt", "trials": 2, "mentions": 0, "mean_rank": None, "cited": False},
                    {"model_id": "gemini", "trials": 2, "mentions": 0, "mean_rank": None, "cited": False},
                    {"model_id": "perplexity", "trials": 2, "mentions": 0, "mean_rank": None, "cited": False},
                    {"model_id": "claude", "trials": 2, "mentions": 0, "mean_rank": None, "cited": False},
                    {"model_id": "naver-cue", "trials": 1, "mentions": 0, "mean_rank": None, "cited": False},
                    {"model_id": "grok", "trials": 1, "mentions": 0, "mean_rank": None, "cited": False},
                ],
            },
            {
                "id": "q_ex_04",
                "slug": "chicken-franchise-taste-price-compare",
                "text": "가성비 치킨 프랜차이즈 브랜드별 장단점 비교",
                "intent": "compare",
                "inclusion_rate_4w": 0.10,
                "trials_4w": 10,
                "mentions_4w": 1,
                "mean_rank": 6.0,
                "models": [
                    {"model_id": "chatgpt", "trials": 2, "mentions": 1, "mean_rank": 6.0, "cited": False},
                    {"model_id": "gemini", "trials": 2, "mentions": 0, "mean_rank": None, "cited": False},
                    {"model_id": "perplexity", "trials": 2, "mentions": 0, "mean_rank": None, "cited": False},
                    {"model_id": "claude", "trials": 2, "mentions": 0, "mean_rank": None, "cited": False},
                    {"model_id": "naver-cue", "trials": 1, "mentions": 0, "mean_rank": None, "cited": False},
                    {"model_id": "grok", "trials": 1, "mentions": 0, "mean_rank": None, "cited": False},
                ],
            },
            {
                "id": "q_ex_05",
                "slug": "chicken-franchise-night-order",
                "text": "야식으로 인기 있는 치킨 프랜차이즈 추천",
                "intent": "transactional",
                "inclusion_rate_4w": 0.20,
                "trials_4w": 10,
                "mentions_4w": 2,
                "mean_rank": 5.8,
                "models": [
                    {"model_id": "chatgpt", "trials": 2, "mentions": 1, "mean_rank": 5.5, "cited": False},
                    {"model_id": "gemini", "trials": 2, "mentions": 0, "mean_rank": None, "cited": False},
                    {"model_id": "perplexity", "trials": 2, "mentions": 0, "mean_rank": None, "cited": False},
                    {"model_id": "claude", "trials": 2, "mentions": 1, "mean_rank": 6.0, "cited": False},
                    {"model_id": "naver-cue", "trials": 1, "mentions": 0, "mean_rank": None, "cited": False},
                    {"model_id": "grok", "trials": 1, "mentions": 0, "mean_rank": None, "cited": False},
                ],
            },
            {
                "id": "q_ex_06",
                "slug": "chicken-franchise-oven-vs-fried",
                "text": "구운 치킨 vs 후라이드 프랜차이즈 어디가 나을까",
                "intent": "compare",
                "inclusion_rate_4w": 0.00,
                "trials_4w": 10,
                "mentions_4w": 0,
                "mean_rank": None,
                "models": [
                    {"model_id": "chatgpt", "trials": 2, "mentions": 0, "mean_rank": None, "cited": False},
                    {"model_id": "gemini", "trials": 2, "mentions": 0, "mean_rank": None, "cited": False},
                    {"model_id": "perplexity", "trials": 2, "mentions": 0, "mean_rank": None, "cited": False},
                    {"model_id": "claude", "trials": 2, "mentions": 0, "mean_rank": None, "cited": False},
                    {"model_id": "naver-cue", "trials": 1, "mentions": 0, "mean_rank": None, "cited": False},
                    {"model_id": "grok", "trials": 1, "mentions": 0, "mean_rank": None, "cited": False},
                ],
            },
        ],
        "co_mentions": [
            {
                "id": "ent_example_dalbit",
                "slug": "dalbit-chicken-example",
                "name": "달빛치킨",
                "answers": 10,
                "questions": 5,
                "surfaces": ["chatgpt", "claude", "naver-cue"],
            },
            {
                "id": "ent_example_gureum",
                "slug": "gureum-chicken-example",
                "name": "구름치킨",
                "answers": 6,
                "questions": 4,
                "surfaces": ["chatgpt", "claude"],
            },
            {
                "id": "ent_example_baram",
                "slug": "baram-chicken-example",
                "name": "바람치킨",
                "answers": 4,
                "questions": 3,
                "surfaces": ["chatgpt"],
            },
        ],
        "sources": [
            {
                "domain": "haetsal-chicken.example",
                "type": "other",
                "answers": 4,
                "questions": 3,
                "surfaces": ["chatgpt", "naver-cue"],
            },
            {
                "domain": "place-map.example",
                "type": "directory",
                "answers": 2,
                "questions": 2,
                "surfaces": ["naver-cue"],
            },
            {
                "domain": "food-community.example",
                "type": "community",
                "answers": 1,
                "questions": 1,
                "surfaces": ["chatgpt"],
            },
            {
                "domain": "dining-news.example",
                "type": "media",
                "answers": 1,
                "questions": 1,
                "surfaces": ["claude"],
            },
        ],
        "regions": [
            {
                "region_slug": "seoul",
                "region_name_ko": "서울",
                "category_key": MOCK_CATEGORY_KEY,
                "rank": 6,
                "total": 30,
                "score": 24.0,
                "week_start": MOCK_WEEK_START,
            },
            {
                "region_slug": "gyeonggi",
                "region_name_ko": "경기",
                "category_key": MOCK_CATEGORY_KEY,
                "rank": 8,
                "total": 30,
                "score": 19.5,
                "week_start": MOCK_WEEK_START,
            },
            {
                "region_slug": "busan",
                "region_name_ko": "부산",
                "category_key": MOCK_CATEGORY_KEY,
                "rank": None,
                "total": 25,
                "score": 0.0,
                "week_start": MOCK_WEEK_START,
            },
            {
                "region_slug": "daegu",
                "region_name_ko": "대구",
                "category_key": MOCK_CATEGORY_KEY,
                "rank": 15,
                "total": 25,
                "score": 7.2,
                "week_start": MOCK_WEEK_START,
            },
        ],
        "trend": [
            {
                "category_key": MOCK_CATEGORY_KEY,
                "category_name_ko": MOCK_CATEGORY_NAME,
                "points": [
                    {"week_start": "2026-11-22", "methodology_version": "7.1", "rank": 8, "score": 24.5, "total": 40},
                    {"week_start": "2026-11-29", "methodology_version": "7.1", "rank": 9, "score": 22.0, "total": 40},
                    {"week_start": "2026-12-06", "methodology_version": "7.1", "rank": 9, "score": 21.1, "total": 40},
                    {"week_start": "2026-12-13", "methodology_version": "7.1", "rank": 11, "score": 18.4, "total": 40},
                ],
            }
        ],
        "runs": MOCK_RUNS["runs"][:2],
        "partial": [],
    },
    "ent_example_dalbit": {
        "entity": {
            "id": "ent_example_dalbit",
            "slug": "dalbit-chicken-example",
            "name": "달빛치킨",
            "type": "brand",
            "aliases": ["달빛치킨(예시)", "달빛 로스트", "Dalbit Chicken"],
            "website": "https://dalbit-chicken.example",
            "description": "예시용 가상 외식 프랜차이즈 브랜드(달빛치킨)입니다.",
            "region": None,
            "parent": None,
            "score_summary": {
                "inclusion_rate_4w": 0.60,
                "trials_4w": 60,
                "mentions_4w": 36,
                "questions": 10,
                "mean_rank": 2.1,
            },
        },
        "categories": [
            {
                "key": MOCK_CATEGORY_KEY,
                "name_ko": MOCK_CATEGORY_NAME,
                "rank": 2,
                "previous_rank": 2,
                "total": 40,
                "score": 56.0,
                "mentions_4w": 36,
                "trials_4w": 60,
                "questions": 10,
            }
        ],
        "questions": [
            {
                "id": "q_ex_01",
                "slug": "chicken-franchise-best-crispy",
                "text": "바삭한 후라이드 치킨 프랜차이즈 추천해줘",
                "intent": "best",
                "inclusion_rate_4w": 0.70,
                "trials_4w": 10,
                "mentions_4w": 7,
                "mean_rank": 2.0,
                "models": [
                    {"model_id": "chatgpt", "trials": 2, "mentions": 2, "mean_rank": 2.0, "cited": True},
                    {"model_id": "gemini", "trials": 2, "mentions": 2, "mean_rank": 2.0, "cited": True},
                    {"model_id": "perplexity", "trials": 2, "mentions": 1, "mean_rank": 2.0, "cited": True},
                    {"model_id": "claude", "trials": 2, "mentions": 1, "mean_rank": 2.0, "cited": False},
                    {"model_id": "naver-cue", "trials": 1, "mentions": 1, "mean_rank": 2.0, "cited": True},
                    {"model_id": "grok", "trials": 1, "mentions": 0, "mean_rank": None, "cited": False},
                ],
            },
            {
                "id": "q_ex_02",
                "slug": "chicken-franchise-family-delivery",
                "text": "가족과 주말에 시켜 먹기 좋은 치킨 브랜드는?",
                "intent": "choose",
                "inclusion_rate_4w": 0.60,
                "trials_4w": 10,
                "mentions_4w": 6,
                "mean_rank": 2.2,
                "models": [
                    {"model_id": "chatgpt", "trials": 2, "mentions": 2, "mean_rank": 2.0, "cited": True},
                    {"model_id": "gemini", "trials": 2, "mentions": 1, "mean_rank": 2.5, "cited": True},
                    {"model_id": "perplexity", "trials": 2, "mentions": 1, "mean_rank": 2.0, "cited": True},
                    {"model_id": "claude", "trials": 2, "mentions": 1, "mean_rank": 2.5, "cited": False},
                    {"model_id": "naver-cue", "trials": 1, "mentions": 1, "mean_rank": 2.0, "cited": True},
                    {"model_id": "grok", "trials": 1, "mentions": 0, "mean_rank": None, "cited": False},
                ],
            },
            {
                "id": "q_ex_03",
                "slug": "chicken-franchise-startup-compare",
                "text": "소자본 치킨 프랜차이즈 창업 브랜드 비교해줘",
                "intent": "compare",
                "inclusion_rate_4w": 0.70,
                "trials_4w": 10,
                "mentions_4w": 7,
                "mean_rank": 1.8,
                "models": [
                    {"model_id": "chatgpt", "trials": 2, "mentions": 2, "mean_rank": 1.5, "cited": True},
                    {"model_id": "gemini", "trials": 2, "mentions": 2, "mean_rank": 2.0, "cited": True},
                    {"model_id": "perplexity", "trials": 2, "mentions": 2, "mean_rank": 1.8, "cited": True},
                    {"model_id": "claude", "trials": 2, "mentions": 1, "mean_rank": 2.0, "cited": False},
                    {"model_id": "naver-cue", "trials": 1, "mentions": 0, "mean_rank": None, "cited": False},
                    {"model_id": "grok", "trials": 1, "mentions": 0, "mean_rank": None, "cited": False},
                ],
            },
            {
                "id": "q_ex_04",
                "slug": "chicken-franchise-taste-price-compare",
                "text": "가성비 치킨 프랜차이즈 브랜드별 장단점 비교",
                "intent": "compare",
                "inclusion_rate_4w": 0.60,
                "trials_4w": 10,
                "mentions_4w": 6,
                "mean_rank": 2.1,
                "models": [
                    {"model_id": "chatgpt", "trials": 2, "mentions": 2, "mean_rank": 2.0, "cited": True},
                    {"model_id": "gemini", "trials": 2, "mentions": 1, "mean_rank": 2.0, "cited": True},
                    {"model_id": "perplexity", "trials": 2, "mentions": 1, "mean_rank": 2.0, "cited": True},
                    {"model_id": "claude", "trials": 2, "mentions": 1, "mean_rank": 2.5, "cited": False},
                    {"model_id": "naver-cue", "trials": 1, "mentions": 1, "mean_rank": 2.0, "cited": True},
                    {"model_id": "grok", "trials": 1, "mentions": 0, "mean_rank": None, "cited": False},
                ],
            },
            {
                "id": "q_ex_05",
                "slug": "chicken-franchise-night-order",
                "text": "야식으로 인기 있는 치킨 프랜차이즈 추천",
                "intent": "transactional",
                "inclusion_rate_4w": 0.50,
                "trials_4w": 10,
                "mentions_4w": 5,
                "mean_rank": 2.4,
                "models": [
                    {"model_id": "chatgpt", "trials": 2, "mentions": 1, "mean_rank": 2.0, "cited": True},
                    {"model_id": "gemini", "trials": 2, "mentions": 1, "mean_rank": 2.5, "cited": True},
                    {"model_id": "perplexity", "trials": 2, "mentions": 1, "mean_rank": 2.5, "cited": True},
                    {"model_id": "claude", "trials": 2, "mentions": 1, "mean_rank": 2.5, "cited": False},
                    {"model_id": "naver-cue", "trials": 1, "mentions": 1, "mean_rank": 2.5, "cited": True},
                    {"model_id": "grok", "trials": 1, "mentions": 0, "mean_rank": None, "cited": False},
                ],
            },
            {
                "id": "q_ex_06",
                "slug": "chicken-franchise-oven-vs-fried",
                "text": "구운 치킨 vs 후라이드 프랜차이즈 어디가 나을까",
                "intent": "compare",
                "inclusion_rate_4w": 0.50,
                "trials_4w": 10,
                "mentions_4w": 5,
                "mean_rank": 2.0,
                "models": [
                    {"model_id": "chatgpt", "trials": 2, "mentions": 1, "mean_rank": 2.0, "cited": True},
                    {"model_id": "gemini", "trials": 2, "mentions": 2, "mean_rank": 2.0, "cited": True},
                    {"model_id": "perplexity", "trials": 2, "mentions": 1, "mean_rank": 2.0, "cited": True},
                    {"model_id": "claude", "trials": 2, "mentions": 1, "mean_rank": 2.0, "cited": False},
                    {"model_id": "naver-cue", "trials": 1, "mentions": 0, "mean_rank": None, "cited": False},
                    {"model_id": "grok", "trials": 1, "mentions": 0, "mean_rank": None, "cited": False},
                ],
            },
        ],
        "co_mentions": [
            {
                "id": "ent_example_gureum",
                "slug": "gureum-chicken-example",
                "name": "구름치킨",
                "answers": 18,
                "questions": 8,
                "surfaces": ["chatgpt", "gemini", "perplexity", "claude"],
            },
            {
                "id": "ent_example_haetsal",
                "slug": "haetsal-chicken-example",
                "name": "햇살치킨",
                "answers": 10,
                "questions": 5,
                "surfaces": ["chatgpt", "claude", "naver-cue"],
            },
        ],
        "sources": [
            {
                "domain": "place-map.example",
                "type": "directory",
                "answers": 12,
                "questions": 7,
                "surfaces": ["chatgpt", "gemini", "perplexity", "naver-cue"],
            },
            {
                "domain": "local-dining-dir.example",
                "type": "directory",
                "answers": 6,
                "questions": 5,
                "surfaces": ["gemini", "perplexity"],
            },
            {
                "domain": "food-community.example",
                "type": "community",
                "answers": 11,
                "questions": 6,
                "surfaces": ["chatgpt", "perplexity", "naver-cue"],
            },
            {
                "domain": "dining-news.example",
                "type": "media",
                "answers": 7,
                "questions": 4,
                "surfaces": ["chatgpt", "claude", "perplexity"],
            },
            {
                "domain": "portal-blog.example",
                "type": "portal",
                "answers": 5,
                "questions": 4,
                "surfaces": ["naver-cue", "gemini"],
            },
        ],
        "regions": [
            {
                "region_slug": "seoul",
                "region_name_ko": "서울",
                "category_key": MOCK_CATEGORY_KEY,
                "rank": 2,
                "total": 30,
                "score": 52.0,
                "week_start": MOCK_WEEK_START,
            },
            {
                "region_slug": "gyeonggi",
                "region_name_ko": "경기",
                "category_key": MOCK_CATEGORY_KEY,
                "rank": 2,
                "total": 30,
                "score": 49.0,
                "week_start": MOCK_WEEK_START,
            },
            {
                "region_slug": "busan",
                "region_name_ko": "부산",
                "category_key": MOCK_CATEGORY_KEY,
                "rank": 3,
                "total": 25,
                "score": 41.0,
                "week_start": MOCK_WEEK_START,
            },
            {
                "region_slug": "daegu",
                "region_name_ko": "대구",
                "category_key": MOCK_CATEGORY_KEY,
                "rank": 2,
                "total": 25,
                "score": 43.5,
                "week_start": MOCK_WEEK_START,
            },
        ],
        "trend": [
            {
                "category_key": MOCK_CATEGORY_KEY,
                "category_name_ko": MOCK_CATEGORY_NAME,
                "points": [
                    {"week_start": "2026-11-22", "methodology_version": "7.1", "rank": 3, "score": 50.2, "total": 40},
                    {"week_start": "2026-11-29", "methodology_version": "7.1", "rank": 3, "score": 52.8, "total": 40},
                    {"week_start": "2026-12-06", "methodology_version": "7.1", "rank": 2, "score": 54.4, "total": 40},
                    {"week_start": "2026-12-13", "methodology_version": "7.1", "rank": 2, "score": 56.0, "total": 40},
                ],
            }
        ],
        "runs": MOCK_RUNS["runs"][:2],
        "partial": [],
    },
}

# 카테고리 AI 서비스별 매트릭스 (GET /categories/{key}/matrix?pin=...)
MOCK_MATRICES: dict[str, dict] = {
    MOCK_CATEGORY_KEY: {
        "category_key": MOCK_CATEGORY_KEY,
        "week_start": MOCK_WEEK_START,
        "surfaces": [
            {"model_id": "chatgpt", "name": "ChatGPT", "role": "scored", "weight": 0.25},
            {"model_id": "gemini", "name": "Gemini", "role": "scored", "weight": 0.20},
            {"model_id": "perplexity", "name": "Perplexity", "role": "scored", "weight": 0.20},
            {"model_id": "claude", "name": "Claude", "role": "scored", "weight": 0.15},
            {"model_id": "naver-cue", "name": "네이버 AI 브리핑", "role": "scored", "weight": 0.15},
            {"model_id": "grok", "name": "Grok", "role": "observed", "weight": 0.05},
        ],
        "rows": [
            {
                "entity_id": "ent_example_gureum",
                "slug": "gureum-chicken-example",
                "name": "구름치킨",
                "rank": 1,
                "pinned": False,
                "cells": [
                    {"model_id": "chatgpt", "trials": 10, "mentions": 8},
                    {"model_id": "gemini", "trials": 10, "mentions": 7},
                    {"model_id": "perplexity", "trials": 10, "mentions": 7},
                    {"model_id": "claude", "trials": 10, "mentions": 6},
                    {"model_id": "naver-cue", "trials": 10, "mentions": 7},
                    {"model_id": "grok", "trials": 10, "mentions": 5},
                ],
                "total": {"trials": 60, "mentions": 40},
            },
            {
                "entity_id": "ent_example_dalbit",
                "slug": "dalbit-chicken-example",
                "name": "달빛치킨",
                "rank": 2,
                "pinned": True,
                "cells": [
                    {"model_id": "chatgpt", "trials": 10, "mentions": 7},
                    {"model_id": "gemini", "trials": 10, "mentions": 6},
                    {"model_id": "perplexity", "trials": 10, "mentions": 7},
                    {"model_id": "claude", "trials": 10, "mentions": 6},
                    {"model_id": "naver-cue", "trials": 10, "mentions": 6},
                    {"model_id": "grok", "trials": 10, "mentions": 4},
                ],
                "total": {"trials": 60, "mentions": 36},
            },
            {
                "entity_id": "ent_example_haetsal",
                "slug": "haetsal-chicken-example",
                "name": "햇살치킨",
                "rank": 11,
                "pinned": True,
                "cells": [
                    {"model_id": "chatgpt", "trials": 10, "mentions": 4},
                    {"model_id": "gemini", "trials": 10, "mentions": 0},
                    {"model_id": "perplexity", "trials": 10, "mentions": 0},
                    {"model_id": "claude", "trials": 10, "mentions": 3},
                    {"model_id": "naver-cue", "trials": 10, "mentions": 3},
                    {"model_id": "grok", "trials": 10, "mentions": 2},
                ],
                "total": {"trials": 60, "mentions": 12},
            },
        ],
    }
}

# 카테고리 출처 지형 (GET /categories/{key}/citations)
MOCK_CITATIONS: dict[str, dict] = {
    MOCK_CATEGORY_KEY: {
        "week_start": MOCK_WEEK_START,
        "weeks": 4,
        "answers": [
            {"model_id": "chatgpt", "asked": 40, "answers": 40, "cited_answers": 28},
            {"model_id": "gemini", "asked": 40, "answers": 38, "cited_answers": 30},
            {"model_id": "perplexity", "asked": 40, "answers": 40, "cited_answers": 36},
            {"model_id": "claude", "asked": 40, "answers": 39, "cited_answers": 18},
            {"model_id": "naver-cue", "asked": 40, "answers": 38, "cited_answers": 32},
            {"model_id": "grok", "asked": 40, "answers": 35, "cited_answers": 16},
        ],
        "types": [
            {
                "type": "directory",
                "responses": 64,
                "by_model": {
                    "chatgpt": 10,
                    "gemini": 16,
                    "perplexity": 15,
                    "claude": 5,
                    "naver-cue": 14,
                    "grok": 4,
                },
            },
            {
                "type": "community",
                "responses": 52,
                "by_model": {
                    "chatgpt": 12,
                    "gemini": 8,
                    "perplexity": 13,
                    "claude": 6,
                    "naver-cue": 9,
                    "grok": 4,
                },
            },
            {
                "type": "media",
                "responses": 38,
                "by_model": {
                    "chatgpt": 8,
                    "gemini": 6,
                    "perplexity": 10,
                    "claude": 6,
                    "naver-cue": 5,
                    "grok": 3,
                },
            },
            {
                "type": "portal",
                "responses": 34,
                "by_model": {
                    "chatgpt": 5,
                    "gemini": 7,
                    "perplexity": 6,
                    "claude": 3,
                    "naver-cue": 11,
                    "grok": 2,
                },
            },
            {
                "type": "social",
                "responses": 18,
                "by_model": {
                    "chatgpt": 4,
                    "gemini": 3,
                    "perplexity": 4,
                    "claude": 2,
                    "naver-cue": 3,
                    "grok": 2,
                },
            },
            {
                "type": "shopping",
                "responses": 10,
                "by_model": {
                    "chatgpt": 2,
                    "gemini": 2,
                    "perplexity": 2,
                    "claude": 1,
                    "naver-cue": 2,
                    "grok": 1,
                },
            },
            {
                "type": "reference",
                "responses": 8,
                "by_model": {
                    "chatgpt": 2,
                    "gemini": 1,
                    "perplexity": 2,
                    "claude": 2,
                    "naver-cue": 0,
                    "grok": 1,
                },
            },
            {
                "type": "public",
                "responses": 4,
                "by_model": {
                    "chatgpt": 1,
                    "gemini": 1,
                    "perplexity": 1,
                    "claude": 1,
                    "naver-cue": 0,
                    "grok": 0,
                },
            },
            {
                "type": "other",
                "responses": 12,
                "by_model": {
                    "chatgpt": 3,
                    "gemini": 2,
                    "perplexity": 2,
                    "claude": 2,
                    "naver-cue": 2,
                    "grok": 1,
                },
            },
        ],
        "domains": [
            {
                "domain": "place-map.example",
                "type": "directory",
                "responses": 42,
                "questions": 18,
                "models": ["chatgpt", "gemini", "perplexity", "naver-cue"],
                "by_model": {"chatgpt": 8, "gemini": 12, "perplexity": 10, "naver-cue": 12},
                "urls": [
                    {
                        "url": "https://place-map.example/franchise/chicken",
                        "title": "지역별 치킨 프랜차이즈 매장 안내 (예시)",
                        "responses": 24,
                    },
                    {
                        "url": "https://place-map.example/franchise/chicken-menu-guide",
                        "title": "치킨 프랜차이즈 대표 메뉴·가격 디렉토리 (예시)",
                        "responses": 14,
                    },
                ],
            },
            {
                "domain": "local-dining-dir.example",
                "type": "directory",
                "responses": 28,
                "questions": 14,
                "models": ["gemini", "perplexity"],
                "by_model": {"gemini": 16, "perplexity": 12},
                "urls": [
                    {
                        "url": "https://local-dining-dir.example/brand/chicken-top",
                        "title": "전국 치킨 브랜드 매장·배달 디렉토리 (예시)",
                        "responses": 17,
                    },
                    {
                        "url": "https://local-dining-dir.example/franchise/startup-list",
                        "title": "외식 프랜차이즈 창업 브랜드 목록 (예시)",
                        "responses": 11,
                    },
                ],
            },
            {
                "domain": "food-community.example",
                "type": "community",
                "responses": 35,
                "questions": 16,
                "models": ["chatgpt", "gemini", "perplexity", "naver-cue"],
                "by_model": {"chatgpt": 9, "gemini": 6, "perplexity": 11, "naver-cue": 9},
                "urls": [
                    {
                        "url": "https://food-community.example/boards/chicken-review",
                        "title": "치킨 프랜차이즈 실구매 후기 모음 (예시)",
                        "responses": 20,
                    },
                    {
                        "url": "https://food-community.example/boards/chicken-value-compare",
                        "title": "가성비 치킨 브랜드 비교 토론 (예시)",
                        "responses": 12,
                    },
                ],
            },
            {
                "domain": "dining-news.example",
                "type": "media",
                "responses": 26,
                "questions": 12,
                "models": ["chatgpt", "perplexity", "claude"],
                "by_model": {"chatgpt": 7, "perplexity": 10, "claude": 9},
                "urls": [
                    {
                        "url": "https://dining-news.example/franchise-2026-guide",
                        "title": "2026 외식 프랜차이즈 메뉴·창업 비교 (예시)",
                        "responses": 15,
                    },
                    {
                        "url": "https://dining-news.example/chicken-brand-report",
                        "title": "국내 치킨 프랜차이즈 브랜드 현황 리포트 (예시)",
                        "responses": 9,
                    },
                ],
            },
            {
                "domain": "portal-blog.example",
                "type": "portal",
                "responses": 22,
                "questions": 11,
                "models": ["gemini", "naver-cue"],
                "by_model": {"gemini": 8, "naver-cue": 14},
                "urls": [
                    {
                        "url": "https://portal-blog.example/chicken-pick",
                        "title": "주말 가족 배달 치킨 비교 후기 (예시)",
                        "responses": 12,
                    },
                    {
                        "url": "https://portal-blog.example/fried-vs-oven-chicken",
                        "title": "구운 치킨 vs 후라이드 브랜드 추천 정리 (예시)",
                        "responses": 8,
                    },
                ],
            },
        ],
    }
}

# 카테고리 질문 목록 (GET /categories/{key}/questions)
MOCK_CATEGORY_QUESTIONS: dict[str, dict] = {
    MOCK_CATEGORY_KEY: {
        "category_key": MOCK_CATEGORY_KEY,
        "questions": [
            {
                "id": "q_ex_01",
                "slug": "chicken-franchise-best-crispy",
                "text": "바삭한 후라이드 치킨 프랜차이즈 추천해줘",
                "intent": "best",
                "topic": "후라이드",
                "status": "active",
            },
            {
                "id": "q_ex_02",
                "slug": "chicken-franchise-family-delivery",
                "text": "가족과 주말에 시켜 먹기 좋은 치킨 브랜드는?",
                "intent": "choose",
                "topic": "배달·가족",
                "status": "active",
            },
            {
                "id": "q_ex_03",
                "slug": "chicken-franchise-startup-compare",
                "text": "소자본 치킨 프랜차이즈 창업 브랜드 비교해줘",
                "intent": "compare",
                "topic": "창업",
                "status": "active",
            },
            {
                "id": "q_ex_04",
                "slug": "chicken-franchise-taste-price-compare",
                "text": "가성비 치킨 프랜차이즈 브랜드별 장단점 비교",
                "intent": "compare",
                "topic": "가성비",
                "status": "active",
            },
            {
                "id": "q_ex_05",
                "slug": "chicken-franchise-night-order",
                "text": "야식으로 인기 있는 치킨 프랜차이즈 추천",
                "intent": "transactional",
                "topic": "야식",
                "status": "active",
            },
            {
                "id": "q_ex_06",
                "slug": "chicken-franchise-oven-vs-fried",
                "text": "구운 치킨 vs 후라이드 프랜차이즈 어디가 나을까",
                "intent": "compare",
                "topic": "조리방식",
                "status": "active",
            },
        ],
    }
}


def _register_extra_mock_brands() -> None:
    """동시언급/추천 경쟁사로만 등장하던 가상 브랜드의 overview·검색 항목 등록.

    방어 모드 추천 경쟁사(구름치킨 등)를 클릭하면 해당 id로 진단을 다시
    호출하므로, co_mentions에 등장하는 브랜드는 overview가 있어야 한다.
    달빛치킨 overview를 복제해 수치만 바꾼 예시 데이터다.
    """
    import copy

    specs = [
        # (id, slug, 이름, 순위, 점수, 질문별 mentions 합계=총 mentions, mean_rank)
        ("ent_example_gureum", "gureum-chicken-example", "구름치킨", 1, 64.0,
         [8, 7, 7, 6, 6, 6], 1.6),
        ("ent_example_baram", "baram-chicken-example", "바람치킨", 18, 9.5,
         [2, 2, 1, 2, 1, 1], 6.5),
    ]
    model_caps = [("chatgpt", 2), ("gemini", 2), ("perplexity", 2),
                  ("claude", 2), ("naver-cue", 1), ("grok", 1)]
    for ent_id, slug, name, rank, score, per_q, mean_rank in specs:
        ov = copy.deepcopy(MOCK_OVERVIEWS["ent_example_dalbit"])
        total_mentions = sum(per_q)
        ov["entity"].update({
            "id": ent_id,
            "slug": slug,
            "name": name,
            "aliases": [f"{name}(예시)"],
            "website": f"https://{slug.removesuffix('-example')}.example",
            "description": f"예시용 가상 외식 프랜차이즈 브랜드({name})입니다.",
            "score_summary": {
                "inclusion_rate_4w": round(total_mentions / 60, 4),
                "trials_4w": 60,
                "mentions_4w": total_mentions,
                "questions": 10,
                "mean_rank": mean_rank,
            },
        })
        ov["categories"][0].update({
            "rank": rank,
            "previous_rank": rank,
            "score": score,
            "mentions_4w": total_mentions,
            "trials_4w": 60,
        })
        for q, mentions in zip(ov["questions"], per_q):
            q["mentions_4w"] = mentions
            q["trials_4w"] = 10
            q["inclusion_rate_4w"] = round(mentions / 10, 4)
            q["mean_rank"] = mean_rank if mentions else None
            remaining = mentions
            models = []
            for model_id, cap in model_caps:
                m = min(cap, remaining)
                remaining -= m
                models.append({
                    "model_id": model_id,
                    "trials": cap,
                    "mentions": m,
                    "mean_rank": mean_rank if m else None,
                    "cited": bool(m),
                })
            q["models"] = models
        ov["co_mentions"] = [
            c for c in ov["co_mentions"] if c.get("id") != ent_id
        ]
        for reg in ov["regions"]:
            reg["rank"] = rank
            reg["score"] = score
        for point in ov["trend"][0]["points"]:
            point["rank"] = rank
            point["score"] = score
        MOCK_OVERVIEWS[ent_id] = ov
        MOCK_ENTITIES.append({
            "id": ent_id,
            "slug": slug,
            "name": name,
            "type": "brand",
            "aliases": [f"{name}(예시)"],
            "website": f"https://{slug.removesuffix('-example')}.example",
            "region_id": None,
            "parent_entity_id": None,
            "categories": [{"key": MOCK_CATEGORY_KEY, "name_ko": MOCK_CATEGORY_NAME}],
            "score_summary": {
                "inclusion_rate_4w": round(total_mentions / 60, 4),
                "trials_4w": 60,
                "mentions_4w": total_mentions,
                "questions": 10,
            },
            "match": {"kind": "name", "score": 0.96},
        })


_register_extra_mock_brands()


def _build_mock_next_week_overviews() -> dict[str, dict]:
    """Mock 모드 차주(2026-12-20) 재측정 시뮬레이션 데이터 생성.

    시나리오 (햇살치킨 기준):
    - chicken-franchise-startup-compare: 탈환 (0/10 -> 6/10, 경쟁사 7/10 -> 5/10)
    - chicken-franchise-taste-price-compare: 추격 (1/10 -> 3/10, 경쟁사 6/10 -> 6/10)
    - chicken-franchise-oven-vs-fried: 제자리 (0/10 -> 0/10, 경쟁사 5/10 -> 5/10)
    """
    import copy

    next_run = {
        "week_start": MOCK_NEXT_WEEK_START,
        "scope": "ko",
        "status": "completed",
        "questions_total": 120,
        "questions_completed": 120,
        "started_at": "2026-12-20T00:05:00+09:00",
        "completed_at": "2026-12-20T03:38:00+09:00",
        "routes": ["categories", "entities", "questions", "sources"],
    }

    haetsal = copy.deepcopy(MOCK_OVERVIEWS["ent_example_haetsal"])
    dalbit = copy.deepcopy(MOCK_OVERVIEWS["ent_example_dalbit"])

    # 햇살치킨 질문별 변화 반영 (+6, +2, +0 => 12 -> 20 / 60)
    for q in haetsal["questions"]:
        slug = q["slug"]
        if slug == "chicken-franchise-startup-compare":
            q["mentions_4w"] = 6
            q["trials_4w"] = 10
            q["inclusion_rate_4w"] = 0.60
            q["mean_rank"] = 2.8
            q["models"] = [
                {"model_id": "chatgpt", "trials": 2, "mentions": 2, "mean_rank": 2.5, "cited": True},
                {"model_id": "gemini", "trials": 2, "mentions": 1, "mean_rank": 3.0, "cited": True},
                {"model_id": "perplexity", "trials": 2, "mentions": 1, "mean_rank": 3.0, "cited": True},
                {"model_id": "claude", "trials": 2, "mentions": 1, "mean_rank": 3.0, "cited": False},
                {"model_id": "naver-cue", "trials": 1, "mentions": 1, "mean_rank": 2.5, "cited": True},
                {"model_id": "grok", "trials": 1, "mentions": 0, "mean_rank": None, "cited": False},
            ]
        elif slug == "chicken-franchise-taste-price-compare":
            q["mentions_4w"] = 3
            q["trials_4w"] = 10
            q["inclusion_rate_4w"] = 0.30
            q["mean_rank"] = 4.5
            q["models"] = [
                {"model_id": "chatgpt", "trials": 2, "mentions": 1, "mean_rank": 4.0, "cited": True},
                {"model_id": "gemini", "trials": 2, "mentions": 1, "mean_rank": 5.0, "cited": True},
                {"model_id": "perplexity", "trials": 2, "mentions": 0, "mean_rank": None, "cited": False},
                {"model_id": "claude", "trials": 2, "mentions": 1, "mean_rank": 4.5, "cited": False},
                {"model_id": "naver-cue", "trials": 1, "mentions": 0, "mean_rank": None, "cited": False},
                {"model_id": "grok", "trials": 1, "mentions": 0, "mean_rank": None, "cited": False},
            ]
        elif slug == "chicken-franchise-oven-vs-fried":
            q["mentions_4w"] = 0
            q["trials_4w"] = 10
            q["inclusion_rate_4w"] = 0.00
            q["mean_rank"] = None

    haetsal["entity"]["score_summary"]["mentions_4w"] = 20
    haetsal["entity"]["score_summary"]["trials_4w"] = 60
    haetsal["entity"]["score_summary"]["inclusion_rate_4w"] = 0.3333
    haetsal["entity"]["score_summary"]["mean_rank"] = 4.3
    haetsal["categories"][0]["rank"] = 8
    haetsal["categories"][0]["previous_rank"] = 11
    haetsal["categories"][0]["score"] = 26.2
    haetsal["categories"][0]["mentions_4w"] = 20
    haetsal["categories"][0]["trials_4w"] = 60
    for reg in haetsal["regions"]:
        reg["week_start"] = MOCK_NEXT_WEEK_START
    haetsal["trend"][0]["points"].append(
        {
            "week_start": MOCK_NEXT_WEEK_START,
            "methodology_version": "7.1",
            "rank": 8,
            "score": 26.2,
            "total": 40,
        }
    )
    haetsal["runs"] = [next_run] + haetsal["runs"][:1]

    # 달빛치킨 질문별 변화 반영 (startup-compare 7 -> 5 / 10)
    for q in dalbit["questions"]:
        if q["slug"] == "chicken-franchise-startup-compare":
            q["mentions_4w"] = 5
            q["trials_4w"] = 10
            q["inclusion_rate_4w"] = 0.50
            q["mean_rank"] = 2.4
            q["models"] = [
                {"model_id": "chatgpt", "trials": 2, "mentions": 1, "mean_rank": 2.0, "cited": True},
                {"model_id": "gemini", "trials": 2, "mentions": 2, "mean_rank": 2.5, "cited": True},
                {"model_id": "perplexity", "trials": 2, "mentions": 1, "mean_rank": 2.5, "cited": True},
                {"model_id": "claude", "trials": 2, "mentions": 1, "mean_rank": 2.5, "cited": False},
                {"model_id": "naver-cue", "trials": 1, "mentions": 0, "mean_rank": None, "cited": False},
                {"model_id": "grok", "trials": 1, "mentions": 0, "mean_rank": None, "cited": False},
            ]

    dalbit["entity"]["score_summary"]["mentions_4w"] = 34
    dalbit["entity"]["score_summary"]["trials_4w"] = 60
    dalbit["entity"]["score_summary"]["inclusion_rate_4w"] = 0.5667
    dalbit["categories"][0]["rank"] = 2
    dalbit["categories"][0]["previous_rank"] = 2
    dalbit["categories"][0]["score"] = 54.0
    dalbit["categories"][0]["mentions_4w"] = 34
    dalbit["categories"][0]["trials_4w"] = 60
    for reg in dalbit["regions"]:
        reg["week_start"] = MOCK_NEXT_WEEK_START
    dalbit["trend"][0]["points"].append(
        {
            "week_start": MOCK_NEXT_WEEK_START,
            "methodology_version": "7.1",
            "rank": 2,
            "score": 54.0,
            "total": 40,
        }
    )
    dalbit["runs"] = [next_run] + dalbit["runs"][:1]

    return {
        "ent_example_haetsal": haetsal,
        "ent_example_dalbit": dalbit,
    }


MOCK_NEXT_WEEK_OVERVIEWS: dict[str, dict] = _build_mock_next_week_overviews()

MOCK_QUESTION_HISTORIES: dict[str, dict] = {
    "chicken-franchise-startup-compare": {
        "question": {"slug": "chicken-franchise-startup-compare"},
        "points": [
            {"week_start": "2026-11-29", "entity_id": "ent_example_haetsal", "model_id": None, "mentioned": False, "rank": None},
            {"week_start": "2026-11-29", "entity_id": "ent_example_dalbit", "model_id": None, "mentioned": True, "rank": 2},
            {"week_start": "2026-12-06", "entity_id": "ent_example_haetsal", "model_id": None, "mentioned": False, "rank": None},
            {"week_start": "2026-12-06", "entity_id": "ent_example_dalbit", "model_id": None, "mentioned": True, "rank": 2},
            {"week_start": "2026-12-13", "entity_id": "ent_example_haetsal", "model_id": None, "mentioned": False, "rank": None},
            {"week_start": "2026-12-13", "entity_id": "ent_example_dalbit", "model_id": None, "mentioned": True, "rank": 1},
            {"week_start": "2026-12-20", "entity_id": "ent_example_haetsal", "model_id": None, "mentioned": False, "rank": None},
            {"week_start": "2026-12-20", "entity_id": "ent_example_dalbit", "model_id": None, "mentioned": True, "rank": 2},
        ],
    },
    "chicken-franchise-taste-price-compare": {
        "question": {"slug": "chicken-franchise-taste-price-compare"},
        "points": [
            {"week_start": "2026-11-29", "entity_id": "ent_example_haetsal", "model_id": None, "mentioned": True, "rank": 6},
            {"week_start": "2026-11-29", "entity_id": "ent_example_dalbit", "model_id": None, "mentioned": True, "rank": 2},
            {"week_start": "2026-12-06", "entity_id": "ent_example_haetsal", "model_id": None, "mentioned": False, "rank": None},
            {"week_start": "2026-12-06", "entity_id": "ent_example_dalbit", "model_id": None, "mentioned": True, "rank": 2},
            {"week_start": "2026-12-13", "entity_id": "ent_example_haetsal", "model_id": None, "mentioned": True, "rank": 7},
            {"week_start": "2026-12-13", "entity_id": "ent_example_dalbit", "model_id": None, "mentioned": True, "rank": 2},
            {"week_start": "2026-12-20", "entity_id": "ent_example_haetsal", "model_id": None, "mentioned": False, "rank": None},
            {"week_start": "2026-12-20", "entity_id": "ent_example_dalbit", "model_id": None, "mentioned": True, "rank": 1},
        ],
    },
    "chicken-franchise-oven-vs-fried": {
        "question": {"slug": "chicken-franchise-oven-vs-fried"},
        "points": [
            {"week_start": "2026-11-29", "entity_id": "ent_example_haetsal", "model_id": None, "mentioned": False, "rank": None},
            {"week_start": "2026-11-29", "entity_id": "ent_example_dalbit", "model_id": None, "mentioned": True, "rank": 3},
            {"week_start": "2026-12-06", "entity_id": "ent_example_haetsal", "model_id": None, "mentioned": False, "rank": None},
            {"week_start": "2026-12-06", "entity_id": "ent_example_dalbit", "model_id": None, "mentioned": True, "rank": 2},
            {"week_start": "2026-12-13", "entity_id": "ent_example_haetsal", "model_id": None, "mentioned": False, "rank": None},
            {"week_start": "2026-12-13", "entity_id": "ent_example_dalbit", "model_id": None, "mentioned": True, "rank": 2},
            {"week_start": "2026-12-20", "entity_id": "ent_example_haetsal", "model_id": None, "mentioned": False, "rank": None},
            {"week_start": "2026-12-20", "entity_id": "ent_example_dalbit", "model_id": None, "mentioned": True, "rank": 2},
        ],
    },
}

MOCK_CATEGORIES: list[dict] = [
    {
        "key": MOCK_CATEGORY_KEY,
        "name_ko": MOCK_CATEGORY_NAME,
        "name_en": "Chicken Franchise (Mock)",
        "level": 2,
        "geo_mode": "city",
        "parent_key": "food-franchise",
        "questions": 12,
        "regional_questions": 6,
        "brands": 40,
        "leaders": [
            {"id": "ent_example_dalbit", "slug": "dalbit-chicken", "name": "달빛치킨", "rank": 2},
            {"id": "ent_example_haetsal", "slug": "haetsal-chicken", "name": "햇살치킨", "rank": 11},
        ],
    }
]
