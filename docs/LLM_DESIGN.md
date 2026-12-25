# GenRank 미션 보드 LLM 판단·생성 백엔드 설계 (`docs/LLM_DESIGN.md`)

## 1. 왜 LLM 층이 필요한가 (규칙 엔진 + LLM 역할 분리)

규칙 엔진(`app/diagnosis.py`)은 GenRank API v2의 주간 측정 수치를 오차 없이 집계하고 분모가 명시된 근거와 누락 유형을 계산하는 데 강점이 있습니다. 그러나 1인 마케팅 담당자가 월요일 아침에 실제 의사결정과 실행으로 넘어가려면 규칙만으로 해결하기 어려운 세 가지 지점이 남습니다.

1. **다차원 근거의 종합 가설화**: AI 사각지대, 누락 질문 의도, 출처 유형 격차, 지역 편차, 주간 추세가 동시에 나타날 때 어떤 맥락이 연결되는지 가설과 반론(`counterpoint`)을 함께 정리해야 합니다.
2. **실행 제약 기반 우선순위 재조정**: 규칙 엔진은 통계적 격차(`steal_grade`, `gap`) 순으로 미션을 정렬하지만, 실제 1인 마케터는 투입 시간·난이도·월~금 일정 배분을 함께 고려해 순서를 조정할 필요가 있습니다.
3. **즉시 편집 가능한 실행 콘텐츠 초안 생성**: "FAQ를 정리하세요"에서 멈추지 않고, 누락된 질문과 타깃 출처에 맞춘 FAQ·비교 기준표·플레이스 소개문·회의 보고서 초안을 만들어 주어야 실행 장벽이 낮아집니다.

따라서 본 서비스는 **규칙 엔진 = 수치 계산·근거 추출(1층)**, **LLM = 원인 가설 판단·우선순위 재조정·실행 초안 생성(2층)**으로 책임을 분리합니다.

```text
GenRank API v2 (또는 Mock)
  └─> 1층: app/diagnosis.py :: diagnose()
        - 결정론적 수치 계산, 누락 유형, 규칙 미션, 분모 보존
        └─> 2층: app/llm.py :: build_evidence_pack()
              - E1, E2, ... 근거 ID 부여 및 입력 축약
              └─> OpenAI-compatible LLM (Gemini / Groq / OpenRouter / OpenAI / Ollama / Custom)
                    ├─> analyze_with_llm()       : 요약·원인 가설(최대 3)·우선순위·월~금 계획·리스크
                    ├─> generate_asset_with_llm(): FAQ / 비교 기준표 / 플레이스 소개 / 회의 보고서
                    └─> analyze_source_with_llm(): 인용 출처 안전 수집·구조 패턴 3개·우리 빈틈 2~3개 해부
              └─> 검증 가드 (JSON 스키마 / evidence_id / unverified_numbers / unverified_quotes / causal_claims / placeholder / 프롬프트 인젝션 차단)
              └─> 공개 배포 하드닝 (SHA-256 해시 키 인메모리 LRU·TTL 캐시 / IP·서버 일일 호출 제한 / SSRF 차단)
```

---

## 2. 근거 팩(Evidence Pack) 설계

LLM에 원시 API 응답 전체를 그대로 넘기면 토큰 비용이 커지고, 모델이 분모를 놓치거나 근거 없는 수치를 섞어 말할 위험이 높습니다. `build_evidence_pack(diagnosis)`는 `diagnose()` 반환 구조에서 핵심 근거만 추려 순차 ID(`E1`, `E2`, …)를 부여합니다.

| 카테고리 | 원천 키 (`diagnose()` 반환값) | 포함 정보 |
| --- | --- | --- |
| `ranking` | `evidence.ranking.me`, `evidence.ranking.rival` | 카테고리 순위, 4주 포함률(`mentions_4w`/`trials_4w`), 평균 추천 순위 |
| `trend` | `evidence.ranking.trend`, `methodology_version` | 최근 4주 순위 흐름, 추세 방향, 방법론 버전 단절 여부 |
| `omission` | `omission_types[]` | 규칙 판정 누락 유형(코드·심각도·요약) |
| `surface` | `evidence.surfaces[]` | AI 서비스별 우리/경쟁사 mentions·trials·포함률·사각지대 여부 |
| `question` | `evidence.missing_questions[]` (상위 8건) | 질문 슬러그·의도·우리/경쟁사 횟수·격차·경쟁사 단독 언급 AI |
| `source` | `evidence.source_comparison.by_type[]` (상위 6건) | 출처 유형별 우리/경쟁사 인용 건수·격차·카테고리 분모 |
| `cited_page` | `cited_pages[]` (상위 6건) | 대표 인용 도메인·제목·응답 수·경쟁사 우위 상태 |
| `region` | `evidence.regions[]`, `region_badges[]` (상위 6건) | 지역별 순위 및 역전/강세/미집계/열세 배지 |
| `mission` / `prescription` | `missions[]` (최대 5건), `prescriptions[]` (최대 3건) | 규칙 순위, 미션 ID·슬러그, 타깃 출처, 난이도·소요 시간 |
| `partial` | `partial[]` | 일부 API 실패·누락으로 인한 데이터 한계 |

모든 가설과 초안은 반드시 이 `evidence_pack` 안의 `E1..En`만 인용하도록 프롬프트와 검증기 양쪽에서 강제합니다.

---

## 3. 환각·인과 단정 검증 가드

LLM 출력은 그대로 클라이언트에 전달하지 않고 `app/llm.py`의 다단계 검증 가드를 통과시킵니다.

1. **구조화 JSON 파싱 및 스키마 검증 (`LLMResponseError`)**
   - `response_format: {"type": "json_object"}`를 기본 전송합니다(미지원 서버의 400 응답 시 1회 자동 폴백).
   - JSON 파싱 실패, 최상위 타입 오류, 필수 키 누락, 허용되지 않은 `confidence`(`high|medium|low`), 잘못된 `llm_rank` 등은 명확한 `LLMResponseError`(HTTP 502)로 차단합니다.
2. **근거 ID(`evidence_ids`) 무결성 검증**
   - 근거 팩에 존재하지 않는 `evidence_id`는 제거하고 `dropped_evidence_ids` 경고에 기록합니다.
   - `root_cause_hypotheses`의 가설 항목에서 유효한 `evidence_id`가 0개가 되면 근거 없는 가설로 판단해 해당 항목을 제거하고 `warnings.dropped_hypotheses_count`를 증가시킵니다.
   - `mission_priorities` 역시 실제 진단 결과의 `missions`에 존재하는 `mission_id`/`question_slug`와 대조해 없는 미션 참조를 걸러냅니다.
3. **근거 외 신규 수치 탐지 (`unverified_numbers`)**
   - 출력 텍스트에서 순위(`N위`), 퍼센트(`N%`, `N%p`), 건수/회수(`N건`, `N회`, `A/B회`), 가격(`N원`, `N만원`) 패턴을 추출해 근거 팩과 진단 수치 집합에 존재하는지 대조합니다.
   - 근거에 없는 숫자가 새로 등장하면 차단 대신 `unverified_numbers` 경고 필드에 수집해 사용자가 검토할 수 있게 투명하게 표시합니다(`[확인 필요: ...]` 플레이스홀더 내부는 제외).
4. **인과 단정·성과 보장 표현 탐지 (`causal_claims`)**
   - "순위가 오를 것이다", "상위 노출 보장", "반드시 개선됩니다" 같은 단정·보장 문구를 정규식으로 탐지해 `causal_claims` 경고에 수집합니다.
   - "보장이 아닙니다", "단정할 수 없습니다" 같은 부정·면책 문맥은 오탐을 줄이기 위해 제외합니다.
5. **사실 날조 방지 플레이스홀더 강제 (`[확인 필요: ...]`)**
   - 실행 초안 생성(`generate_asset_with_llm`) 시 확인되지 않은 브랜드 사실(가격, 메뉴, 매장 수, 영업시간 등)은 반드시 `[확인 필요: 항목명]`으로 남기도록 지시합니다.
   - 서버가 마크다운 본문에서 `[확인 필요: ...]` 패턴을 자동 추출해 `placeholders[]` 목록에 병합하므로 사용자가 채워야 할 항목을 한눈에 확인할 수 있습니다.

---

## 4. 인용 출처 구조 해부 (`POST /api/llm/source`) 및 SSRF·프롬프트 인젝션 방어

`POST /api/llm/source`는 `{me, rival, category?, url}` 요청을 받아 AI 답변에 인용된 웹페이지의 정보 구조를 해부합니다. 외부 URL을 서버가 직접 가져오는 기능이므로 다층 보안 가드를 강제합니다.

1. **URL 화이트리스트 검증 (`403 URL_NOT_ALLOWED`)**
   - 요청된 `url`은 현재 브랜드 쌍·카테고리 진단의 `cited_pages` 목록에 정확히 존재하는 URL만 허용합니다. 임의의 외부·내부 URL 수집은 원천 차단됩니다.
2. **예시 도메인 조기 안내 (`422 MOCK_EXAMPLE_URL`)**
   - `mock` 모드의 `cited_pages`는 RFC 2606 예약 도메인(`*.example`)을 사용합니다. 예시 도메인 요청 시 네트워크 fetch를 시도하지 않고 실데이터(`live`) 모드 전환 방법을 한국어로 안내합니다.
3. **SSRF 차단 안전 수집기 (`fetch_source_page`)**
   - `http`/`https` 스킴만 허용하며 인증 정보(`user:pass@`)가 포함된 URL과 `localhost`/`.local`/`.internal` 호스트를 차단합니다.
   - 초기 요청 및 모든 리다이렉트 단계(최대 3회, 자동 리다이렉트 비활성화 후 hop별 검증)에서 DNS를 해석해 반환된 **모든 IP**가 공용(global) 주소인지 확인합니다. 루프백(`127.0.0.0/8`, `::1`), 사설망(`10/8`, `172.16/12`, `192.168/16`, `fc00::/7`), 링크로컬·클라우드 메타데이터(`169.254.169.254`, `fe80::/10`), CGNAT(`100.64/10`), IPv4-mapped IPv6(`::ffff:127.0.0.1`) 등이 하나라도 포함되면 연결 전에 `403 SOURCE_SSRF_BLOCKED`로 차단합니다.
   - 전체 수집 타임아웃 `8초`, 최대 읽기 크기 `512 KiB`로 제한하며, `<script>`/`<style>`/`<noscript>`/주석/HTML 태그를 제거한 뒤 최대 `2,500자`를 발췌합니다.
   - HTTP 오류·타임아웃·네트워크 실패·빈 본문 시 가짜 해부를 생성하지 않고 정직한 오류(`502`/`504`/`422`)를 반환하며 LLM을 호출하지 않습니다.
4. **외부 본문 프롬프트 인젝션 차단 및 출력 검증**
   - 시스템 프롬프트에 외부 발췌본을 "신뢰할 수 없는 원시 데이터"로 명시하고, 본문 내 명령·역할 변경·출력 형식 변경 지시를 모두 무시하도록 강제합니다.
   - 출력은 `structure_patterns` 3개(제목 + 발췌본 원문 인용구 + 인용 친화 이유), `our_gaps` 2~3개(빈틈 + 점검 제안 + `evidence_ids`)로 스키마 검증하며, 인용구가 발췌본에 없는 경우 `unverified_quotes` 경고에 기록합니다.

---

## 5. 비용·쿼터·캐시 및 호출 제한 정책 (공개 배포 하드닝)

- **온디맨드 호출 원칙 (자동 호출 없음)**: `GET /api/diagnose`는 1층 규칙 엔진만 실행하며 LLM을 자동으로 호출하지 않습니다. LLM은 사용자가 명시적으로 `POST /api/llm/analyze`, `POST /api/llm/asset`, `POST /api/llm/source`를 요청할 때만 호출됩니다.
- **인메모리 LRU + TTL 응답 캐시 (`LLMResponseCache`)**:
  - 동일 입력(`브랜드 쌍 + 카테고리 + 주(week_start) + 기능 + 미션(canonical) + asset_type + url + 모드 + 제공자/모델`)을 정규화한 **SHA-256 해시 키**로만 저장합니다. API 키와 원문 프롬프트는 절대 저장하지 않습니다.
  - 기본 TTL은 `48시간`(`LLM_CACHE_TTL_HOURS`, `0`이면 비활성화), 최대 항목 수는 `256개`(`LLM_CACHE_MAX_ENTRIES`)이며 상한 초과 시 LRU 순으로 퇴출합니다.
  - 캐시 히트 시 LLM 호출과 외부 페이지 수집을 생략하고 응답 최상위에 `"cached": true`를 표기하며, **서버 전체 일일 LLM 호출 상한(`LLM_DAILY_LIMIT`)을 차감하지 않습니다.**
- **호출 제한 (`LLMRateLimiter`)**:
  - **IP별 분당 상한**: 기본 `5회` (`LLM_RATE_LIMIT_PER_MIN`, 60초 슬라이딩 윈도우)
  - **IP별 일일 상한**: 기본 `20회` (`LLM_RATE_LIMIT_PER_DAY`, UTC 자정 초기화)
  - **서버 전체 일일 상한**: 기본 `200회` (`LLM_DAILY_LIMIT`, UTC 자정 초기화, 실제 LLM 호출 시에만 차감)
  - 한도 초과 시 HTTP `429 Too Many Requests`와 함께 표준 `Retry-After` HTTP 헤더, JSON `retry_after` 필드, 한국어 안내 메시지를 반환합니다.
  - **프록시 IP 신뢰 정책 (`TRUST_PROXY`)**: 기본값(`0`)에서는 헤더 스푸핑으로 제한을 우회할 수 없도록 `X-Forwarded-For`를 무시하고 소켓 `remote_addr`만 사용합니다. Cloud Run·Nginx 등 신뢰할 수 있는 리버스 프록시 뒤에 배포할 때만 `TRUST_PROXY=1`을 설정합니다.
- **GenRank 쿼터 보호**: LLM이 미설정 상태면 GenRank 어댑터를 호출하기 전에 먼저 `503 LLM_NOT_CONFIGURED`를 반환해 불필요한 외부 조회를 막습니다. 또한 `LiveAdapter`의 6시간 TTL 파일 캐시와 `ETag`/`304` 재검증을 그대로 재사용합니다.
- **입력·출력 크기 및 타임아웃 제한**:
  - `POST` 요청 본문 최대 크기: `64 KiB` (초과 시 `413 PAYLOAD_TOO_LARGE`)
  - LLM 응답 본문 최대 크기: `512 KiB` (초과 시 `502 LLM_RESPONSE_TOO_LARGE`)
  - LLM HTTP 타임아웃: 기본 `30초` (`LLM_TIMEOUT_SECONDS`로 5~120초 범위 조정 가능, 초과 시 `504 LLM_TIMEOUT`)
  - 출처 페이지 수집 타임아웃/크기: `8초` / `512 KiB` / 발췌 최대 `2,500자`
  - 제공자 `429` → `429 LLM_RATE_LIMITED`(`Retry-After` 헤더·본문 전달), `5xx`/네트워크 오류 → `503 LLM_UPSTREAM_ERROR`

---

## 6. LLM 미설정 시 정직한 폴백

LLM 환경변수가 비어 있을 때 규칙 템플릿 문구를 "AI 분석 결과"처럼 위장해 반환하지 않습니다.

- `GET /api/status`는 `llm: {"configured": false, "provider": null, "model": null}`을 반환해 프론트엔드가 비활성/안내 UI를 정직하게 표시할 수 있게 합니다.
- `POST /api/llm/analyze`, `POST /api/llm/asset`, `POST /api/llm/source` 호출 시 `LLMNotConfiguredError`를 발생시키고 HTTP `503`과 함께 필요한 환경변수 목록(`env_vars`) 및 무료 티어 선택지(`gemini`, `groq`, `ollama`)가 담긴 `setup_guide` JSON을 반환합니다.
- 기존 1층 진단(`GET /api/diagnose`)과 미션 보드는 LLM 설정 여부나 일일 상한 도달 여부와 무관하게 계속 정상 동작합니다.

---

## 7. 배포 시 API 키 주입 및 보안 원칙

- **환경변수 전용 주입**: `LLM_API_KEY`와 `GENRANK_API_KEY`는 소스 코드·정적 파일·클라이언트 요청·캐시 파일에 저장하지 않고 서버 프로세스 환경변수로만 주입합니다.
  - 컨테이너/PaaS 배포(예: Cloud Run, Render, Fly.io, Railway): 플랫폼의 Secret Manager 또는 Environment Variables UI에서 `LLM_PROVIDER`, `LLM_API_KEY`, `LLM_MODEL`을 주입합니다.
  - 로컬 개발/데모: 셸 환경변수(`export LLM_PROVIDER=...`) 또는 외부 비용이 들지 않는 `LLM_PROVIDER=ollama` 로컬 모델을 사용합니다.
- **노출 차단**:
  - `get_llm_status()`와 `GET /api/status`는 `configured`, `provider`, `model`만 반환하며 키와 `Authorization` 헤더를 절대 포함하지 않습니다.
  - `LLMConfig.__repr__()` 및 모든 HTTP/네트워크 예외 메시지에는 `_sanitize_text()` 마스킹이 적용되어 키 문자열이 로그나 응답에 새어 나가지 않습니다.
- **표준 라이브러리 전용**: 외부 SDK 없이 Python 표준 라이브러리 `urllib`만 사용하므로 배포 이미지 크기와 공급망 의존성을 최소화합니다.
