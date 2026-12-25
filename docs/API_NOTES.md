# GenRank API 정독 노트 (2026-12-20 확인)

출처: https://www.genrank.com/data/api (API v2, 문서 버전 2.11.1 / 2026-12-16)
공모전: https://www.genrank.com/ko-kr/contest

## 기본 규칙

- Base URL: `https://www.genrank.com/api/v2`, 전부 GET.
- 인증: `Authorization: Bearer <key>`. 키는 `grk_`로 시작, 발급 시 1회만 표시, 계정당 1개(재발급 시 기존 키 1분 내 정지, 일/월 카운트 승계).
- 모든 데이터 라우트에 `language` 필수 (`ko`/`en`, 인덱스 분리, 섞이지 않음). `/methodology`만 기본 ko.
- **서버에서만 호출**: CORS 헤더 없음, 브라우저에 키를 넣으면 공개됨. 키는 서버 환경변수로만 보관, 저장소·화면 금지.
- 한도(일반 키): 분당 10, 일 100, 월 1,000 (KST 달력 기준). **개발 트랙 참가 키: 2027-01-31까지 분당 20 / 일 1,000 / 월 10,000** (단 일요일 KST는 일반 한도, 전체 공유 상한 분당 300). 2027-02부터 일반 한도로 복귀, 키는 계속 사용 가능.
- 응답 헤더: `X-RateLimit-*`, `X-Quota-*`, `X-Quota-Month-*`, 429/503 시 `Retry-After`.
- 캐싱: `Cache-Control: private, max-age=60`, 강한 ETag(`If-None-Match` → 304, meta.generated_at 무시). 서버 캐시 5분(`/runs` 60초), 런 완료 시 무효화. 인덱스 지연 시 마지막 응답을 `X-GenRank-Stale` 헤더와 함께 반환(30일 초과 시 503).
- 주기: 한국 인덱스 주간(일요일 00:00 KST 시작), 영어/일본 월간. `/runs`가 `completed`면 그 주 수치 확정.
- 오류: 항상 `{ "error": "...", "code": "..." }`. 400 VALIDATION_ERROR/UNKNOWN_REGION, 401 UNAUTHORIZED, 403 FORBIDDEN, 404 NOT_FOUND/WEEK_NOT_MEASURED, 410 GONE(삭제된 엔터티), 429 RATE_LIMITED/QUOTA_EXCEEDED, 503 UNAVAILABLE. 엔터티 병합 시 301 + `redirected_to {id, slug}`.
- 점수: `rank`는 정수 순위, `score`는 상한 없는 가중합(같은 카테고리·같은 주 안에서만 비교). API는 개수(answers/mentions/trials)만 주고 비율은 안 줌 → 비율은 우리가 계산하되 분모를 화면에 명시.
- 방법론 버전: major가 다르면 비교 불가(단 4.x/5.x/6.x → 7.x는 연속으로 취급, 2.9.4). history는 주별 버전을 줌 → 차트에서 끊어 표시.
- 지역 인덱스(한국): `/regions`가 (leaf 카테고리, 지역) 쌍과 publish gate를 줌. 지역 질문 slug는 `{leaf}--{region}`, 지역 엔터티는 별도 id + `region_id` + `parent_entity_id`(전국 브랜드). 카테고리 rankings/history/graph/matrix는 전국 전용(region_id 거부).
- 라이선스: 출처 표기 시 상업적 사용 포함 무료. 단 인덱스 전체를 DB/사이트로 재배포·재판매는 서면 라이선스 필요. 변형·부분·구데이터를 GenRank 결과인 것처럼 제시 금지, 보증 암시 금지. 표기: "출처: GenRank.com".
- 요청 기록: 키로 한 모든 요청(경로·파라미터·시각·일별 솔트 해시 주소)이 12개월 기록됨. 점수에 반영 안 됨.

## 엔드포인트 전체 (19개)

### Categories
| 엔드포인트 | 용도 | 핵심 응답 |
|---|---|---|
| `GET /categories?q=&limit=&offset=` | 카테고리 트리 평면 목록, q로 이름/키/질문문 검색 | key, name_ko/en, level, geo_mode(city/metro/country), parent_key, questions, regional_questions, brands, leaders(상위 3), match{kind: exact/name/question, score} |
| `GET /categories/{key}` | 카테고리 1개 + 조상/자식 | category, ancestors, children, rollup{weeks_measured, latest_week, methodology_version} |
| `GET /categories/{key}/rankings?week=&limit=&offset=` | 특정 주 순위(기본 최신), 전국 | week_start, previous_week, methodology_version, total, rankings[{id, slug, name, rank, score, previous_rank(null=신규/비교불가)}] |
| `GET /categories/{key}/history?weeks=&top=&entity=` | 주별 상위 N 추이, entity 지정 시 그 엔터티 행 추가 | weeks[{week_start, methodology_version}], entities[{current_rank}], points[{week_start, entity_id, rank, score}] |
| `GET /categories/{key}/graph?nodes=&min_answers=&domains=` | 최근 4주 동시언급 그래프 + 도메인→엔터티 출처 흐름, 전국 | window{from,to,weeks:4}, nodes[{rank, answers}], edges[{a,b,answers,questions,surfaces}], sources{domains, entities, links} |
| `GET /categories/{key}/matrix?limit=&pin=` | **AI 서비스(surface)별 mentions/trials**, 최근 4주, 전국. pin 최대 5개 반복 가능, 순위 밖이어도 행 유지(rank null, pinned 표시) | surfaces[{model_id, name, role: scored/observed, weight}], rows[{rank, pinned, cells[{model_id, trials, mentions}], total}] |
| `GET /categories/{key}/questions?region_id=&limit=&offset=` | 카테고리+하위 질문 목록, region_id면 지역 질문+publish gate | questions[{id, slug, text, intent: best/compare/choose/transactional, topic, status, rank{score, search/estimate_component, basis}, signals{naver_pc/mobile, google}, estimates, gate{published, entities, models_agreeing, weeks}}] |
| `GET /categories/{key}/citations?week=&limit=&urls=` | 그 주 답변들이 인용한 출처 도메인+대표 페이지 | week_start, weeks, answers[{model_id, asked, answers, cited_answers}], types[9종×surface], domains[{domain, type, responses, questions, models, by_model, urls[{url,title,responses}]}] |

출처 type 9종: portal / social / community / directory / shopping / media / reference / public / other. 비율 = responses/answers (asked는 AI 답변 없음/실패 셀 포함 분모).

### Entities
| 엔드포인트 | 용도 | 핵심 응답 |
|---|---|---|
| `GET /entities/search?q=&domain=&region_id=&limit=` | 이름/별칭/도메인으로 브랜드 찾기 (q 또는 domain 필수, 2~100자) | entities[{id, slug, name, type, aliases, website, region_id, parent_entity_id, categories, score_summary{inclusion_rate_4w, trials_4w, mentions_4w, questions}, match{kind: exact/name/alias/sound/semantic/website/domain, score}}] |
| `GET /entities/{id}` | 엔터티 상세: 질문별·모델별 4주 수치, peers, 지역/부모 | entity{..., description, region, parent, score_summary}, questions[{text, inclusion_rate_4w, mean_rank, models[{model_id, trials, mentions, mean_rank, cited}]}], peers[{category_key, rank, inclusion_rate_4w}] |
| `GET /entities/{id}/history?weeks=&categories=` | 카테고리별 주간 순위 추이(현재 최고 순위순) | categories[{category, points[{week_start, methodology_version, rank, total}]}] |
| `GET /entities/{id}/graph?scope=&limit=` | 같이 언급되는 엔터티 + 그 답변들의 인용 출처, 최근 4주 | co_mentions[{answers, questions, surfaces}], sources[{domain, type, answers, questions, surfaces}] |
| `GET /entities/{id}/overview?region_id=` | **온보딩 화면용 1콜**: 상세+카테고리 순위+상위 질문+동시언급+출처+지역+4주 추세+런 상태. 실패 부분은 `partial`에 이름 명시(빈 값) | entity, categories[{rank, total, score, mentions_4w, questions}], questions(상위 10), co_mentions, sources, regions[{region_slug, category_key, rank, score, week_start}], trend(최대 3개 카테고리×4주), runs, partial[] |

### Questions
| 엔드포인트 | 용도 | 핵심 응답 |
|---|---|---|
| `GET /questions/{slug}/results?region_id=&week=` | 질문 1개의 모델별 원본 답변+엔터티+인용+4주 셀 | question, week_start, methodology_version, models[{name, provider, weight, web_search, collection: api/serp}], responses[{model_id, measured_at, response_text, entities[{rank}], citations[{url, domain, title, type}], status}], cells_4w, entities |
| `GET /questions/{slug}/history?entity=&weeks=` | 질문의 주간 이력(엔터티 1개 또는 상위 10) | points[{week_start, entity_id, model_id(null=교차모델 순위), mentioned, rank}] |
| `GET /questions/results?slugs=` | 최대 50개 질문 최신 결과 일괄. **반환 질문 수만큼 일/월 쿼터 차감** | results[], missing[], unchanged[](updated_since 사용 시) |

### Index
| 엔드포인트 | 용도 | 핵심 응답 |
|---|---|---|
| `GET /sources?week=&scope=&limit=` | 전체 인덱스 출처 통계(공개 sources 페이지 수치) | surfaces[{asked, answers, cited_answers}], types, domains |
| `GET /models?scope=` | 측정 패널: surface별 weight(0~1), web_search, collection, 은퇴 surface | models[{model_id, name, provider, weight, effective_from}], retired[] |
| `GET /methodology` | 현재/다음 방법론 버전, 변경 이력, 질문 순위 공식, publish gate | current, next, changelog, question_rank_formula, publish_gate, url |
| `GET /regions` | 지역 목록 + (leaf, 지역) 측정 쌍 + publish gate | regions[{id, slug, level: sido/sigungu/district, parent_id, name_ko/en, aliases, leaves[{key, published, weeks_measured}]}] |
| `GET /runs?scope=&weeks=` | 주별 측정 런 상태 | runs[{week_start, scope, status: running/completed/failed, questions_total/completed, started/completed_at, routes}] |

## 우리 서비스가 쓸 호출 (진단 1건 기준)

1. `GET /entities/search?q=<내 브랜드>` + `q=<경쟁사>` — 후보 확정 (2콜, 캐시)
2. `GET /entities/{me}/overview` + `GET /entities/{rival}/overview` — 순위/질문/동시언급/출처/지역/추세 (2콜, 캐시)
3. `GET /categories/{key}/matrix?pin={me}&pin={rival}` — AI 서비스별 mentions/trials 차이 (1콜, 캐시)
4. `GET /categories/{key}/citations` — 카테고리 출처 지형 (1콜, 캐시)
5. `GET /runs` — 측정 주 확정 여부 (1콜, 60초 캐시)

진단 1건 최대 7콜, 전부 주 단위 캐시(같은 브랜드·카테고리 재진단은 0콜). 개발 트랙 일 1,000 한도 안에서 충분히 운용 가능. 원본 답변(response_text)은 쓰지 않음 — 재배포 오해 방지 + 쿼터 절약.

## 실데이터 검증 (2026-12-21, 참가 키 연결 후)

- 키 인증 정상, 공모전 한도 헤더 확인: 일 1,000 / 월 10,000 / 분당 30.
- `/runs` scope는 `ko`가 아니라 `national`|`regional` (ko → 400 VALIDATION_ERROR). LiveAdapter 기본값 수정.
- overview.trend[]는 `{category:{key,...}, points[]}` 중첩 형태 (mock의 category_key와 다름) — 진단 코드 수정.
- citations.types[].by_model은 dict가 아니라 `[{model_id, responses, questions, answers}]` 리스트, types에 responses 총합 없음 — 파서 수정.
- matrix surfaces weight는 0~1이 아니라 퍼센트 정수 (예: 25). model_id는 `openai/gpt-6-luna` 형태.
- overview.questions[]에 intent/trials_4w/mentions_4w 없음 (models[]에 trials/mentions 있음) → 2026-12-21 models[] 합산으로 수정, 실데이터 형태 테스트 추가(27/27). matrix weight 퍼센트 정수 → 0~1 정규화도 같은 날 반영.
- 교촌치킨 vs BBQ 실데이터 진단 E2E 성공 (search/overview/matrix/citations 각 200).
- citations `urls=3` 실검증 (2026-12-21): 실 카테고리 키는 `services-restaurant-brands`(mock 키 `food-franchise-chicken`은 실 API에서 404). limit=20·urls=3 호출 시 도메인 20개, 도메인당 urls 1~3개 총 48개 채워짐(url/title/responses 포함). 앱 파서로 cited_pages 10개 생성 확인 — 코드 수정 불필요.
