# 뺏긴 질문 되찾기 — 이번 주 미션 보드 (GenRank)

- **라이브 데모:** https://genrank-production-74298654.up.railway.app/
- **실제 사용 기록:** [docs/USAGE_LOG.md](docs/USAGE_LOG.md) — 실제 진단·LLM 호출의 성공과 실패, 실패를 고쳐 성공까지 돌린 과정을 그대로 공개합니다.

프랜차이즈·중소 브랜드의 1인 마케팅 담당자가 월요일 아침 회의 전에 자기 브랜드와 경쟁사 하나를 입력하면, 경쟁사에게 뺏긴 AI 질문을 **규칙 엔진으로 수치·근거·주간 미션으로 계산하고, 그 위에 LLM이 원인 가설 판단·미션 우선순위 재조정·실행 콘텐츠 초안 생성·인용 출처 구조 해부**까지 정리해 주는 주간 액션 보드 서비스입니다.

## 아키텍처: 규칙 엔진(근거 계산) + LLM(판단·생성)

본 제품은 역할을 두 층으로 명확히 분리합니다.

1. **1층 — 수치 계산·근거 추출 (`app/diagnosis.py`)**: GenRank API v2 데이터(순위·4주 추세, AI 서비스별 mentions/trials, 질문별 포함률, 출처 유형·인용 페이지, 지역 순위)를 결정론적 규칙으로 집계해 누락 유형, 분모가 명시된 근거 수치, 규칙 기반 주간 미션 카드를 생성합니다.
2. **2층 — LLM 판단·생성 (`app/llm.py`)**: 1층이 만든 진단 결과에서 고유 ID(`E1`, `E2`, …)가 붙은 근거 팩(evidence pack)을 추려 OpenAI-compatible LLM에 전달합니다.
   - **원인 가설 판단 (`POST /api/llm/analyze`)**: 핵심 요약, 근거 ID와 반론(`counterpoint`)이 연결된 원인 가설(최대 3개), 1인 마케터 실행 효율을 고려한 미션 우선순위 재조정, 월~금 실행 계획, 데이터 한계·리스크를 구조화 JSON으로 생성합니다.
   - **실행 콘텐츠 초안 생성 (`POST /api/llm/asset`)**: 선택한 미션 1건에 대해 `faq`, `comparison_table`, `place_profile`, `boss_report` 4종 초안을 마크다운으로 작성합니다. 확인되지 않은 브랜드 사실(가격·메뉴·매장 수 등)은 지어내지 않고 `[확인 필요: ...]` 플레이스홀더로 유지합니다.
   - **인용 출처 구조 해부 (`POST /api/llm/source`)**: 현재 미션 보드 결과의 `cited_pages`에 포함된 URL만 허용하여 안전하게 본문을 수집(타임아웃 8초, 최대 512KiB, `http`/`https` 및 80/443 포트 전용, 리다이렉트 최대 3회·각 단계 사설 IP 차단·검증된 공인 IP 직접 연결로 DNS Rebinding 차단, HTML 태그 제거, 최대 2,500자 발췌)한 뒤, 인용 구조 패턴 3개(제목+원문 인용구)와 우리 쪽 정보 빈틈 2~3개를 해부합니다. 외부 본문 프롬프트 인젝션 차단 지시와 `evidence_ids` 검증을 적용하며, 수집 실패나 mock 모드의 `.example` 도메인에서는 가짜 해부 없이 정직한 오류를 반환합니다.
   - **공개 배포 하드닝 (캐시·호출 제한·일시 장애 복원)**: 동일 입력 해시 키 기반 인메모리 LRU/TTL 캐시(기본 48시간, 히트 시 `cached: true`), IP별 분당 5회·일 20회 및 서버 전체 일일 200회 호출 상한(초과 시 `429` + `Retry-After` + 한국어 안내), `TRUST_PROXY=1`일 때 신뢰 프록시 홉 수(`TRUST_PROXY_HOPS`, 기본 1) 기준 오른쪽에서 역산해 XFF 스푸핑을 방지하는 IP 추출, LLM `503/504` 일시 장애 시 짧은 백오프 재시도(최대 2회) 및 대체 모델(`LLM_FALLBACK_MODEL`) 폴백을 적용합니다.
   - **환각·인과 단정 검증 가드**: 근거 팩에 없는 `evidence_id` 제거, 근거 데이터 수치 외 신규 지표 숫자(`unverified_numbers`, `%`/`위`/`건`/`회`/`배`/`개`/`명`/`점`/`주`/`개월`/`일`/`원` 등) 경고 수집, 순위 상승 단정·보장·직접 원인·직결·반등 표현(`causal_claims`) 탐지 경고를 서버에서 자동 수행합니다.
   - **미설정 시 정직한 폴백**: LLM 키가 설정되지 않으면 가짜 AI 응답을 만들어내지 않고 HTTP `503`(`LLM_NOT_CONFIGURED`)과 환경변수 설정 안내를 반환합니다.

자세한 설계는 [docs/LLM_DESIGN.md](docs/LLM_DESIGN.md)를 참고하세요.

## 지금은 어떻게 하고, 무엇이 나아지나요?

- **지금은:** 마케팅 담당자가 ChatGPT, Gemini, Perplexity, 네이버 등에 질문을 하나씩 직접 입력해 보며 "요즘 우리 브랜드가 덜 나오는 것 같다"는 감에 의존해 확인합니다. AI 서비스별 차이, 어떤 질문·지역에서 빠지는지, 경쟁사가 인용되는 출처 유형이 무엇인지 파악하고 실행 문서로 옮기기 어렵습니다.
- **무엇이 나아지나요:** GenRank의 주간 측정 데이터를 한 번에 모아 **규칙 기반 근거 집계·미션 도출 → LLM 원인 가설·우선순위 재조정 → 바로 편집해 쓰는 실행 초안 생성**까지 한 흐름으로 연결합니다. 한국 인덱스가 매주 갱신되므로 월요일마다 전주 대비 변화를 점검할 수 있습니다.

## 실행 방법

외부 패키지 의존성이 없으며 Python 3 표준 라이브러리(`http.server`, `urllib`)만으로 바로 실행됩니다.

### 1) 예시 데이터(Mock) 모드 (기본, API 키 불필요)

```bash
python3 -m app.server
```

브라우저에서 `http://localhost:8000` 을 열면 가상 브랜드(**햇살치킨 vs 달빛치킨**, 외식 프랜차이즈 예시 데이터)로 주간 미션 보드 흐름을 바로 체험할 수 있습니다. 화면 상단과 미션 보드에 **예시 데이터** 배지가 표시됩니다.

### 2) 실데이터(Live) 모드 + LLM 백엔드 연결

`GENRANK_API_KEY`를 설정하면 GenRank API v2 실데이터 모드로 전환되며, `LLM_PROVIDER`와 `LLM_API_KEY`(또는 로컬 Ollama)를 설정하면 LLM 판단·생성 API가 활성화됩니다. 모든 키는 서버 측 환경변수로만 읽으며 브라우저·저장소·캐시·로그에 노출되지 않습니다.

#### 무료 티어 / 로컬 LLM 빠른 시작 예시

**옵션 A — Google Gemini AI Studio (무료 티어)**
```bash
export LLM_PROVIDER="gemini"
export LLM_API_KEY="AIza..."
export LLM_MODEL="gemini-3.5-flash-lite"
python3 -m app.server
```

**옵션 B — Groq Cloud (무료 티어)**
```bash
export LLM_PROVIDER="groq"
export LLM_API_KEY="gsk_..."
export LLM_MODEL="llama-3.3-70b-versatile"
python3 -m app.server
```

**옵션 C — Ollama 로컬 실행 (무료, API 키 불필요)**
```bash
export LLM_PROVIDER="ollama"
export LLM_MODEL="llama3.1:8b"
# 원격/커스텀 포트일 때만 LLM_BASE_URL 지정 (기본값: http://localhost:11434/v1)
python3 -m app.server
```

### 환경변수 표

| 환경변수 | 필수 여부 | 기본값 | 설명 |
| --- | --- | --- | --- |
| `GENRANK_API_KEY` | 선택 | 없음 (Mock 모드) | 설정 시 GenRank API v2 실데이터(`live`) 모드 활성화 |
| `LLM_PROVIDER` | 선택 | 없음 | `gemini` \| `groq` \| `openrouter` \| `openai` \| `ollama` \| `custom` 프리셋 |
| `LLM_API_KEY` | 선택* | 없음 | 선택한 LLM 제공자 API 키 (`ollama` 로컬 실행 시 생략 가능) |
| `LLM_MODEL` | 선택* | 제공자 기본 모델 | 사용할 모델명 (`custom` 프리셋 사용 시 필수) |
| `LLM_FALLBACK_MODEL` | 선택 | `gemini`는 `gemini-2.5-flash` | 503/504 일시 장애 재시도 후에도 실패할 때 시도할 대체 모델 (`none`으로 비활성화 가능) |
| `LLM_BASE_URL` | 선택* | 제공자 프리셋 URL | OpenAI-compatible 베이스 URL (설정 시 프리셋보다 우선, `custom`은 필수) |
| `LLM_TIMEOUT_SECONDS` | 선택 | `30` | LLM HTTP 응답 대기 제한(초, 5~120 범위) |
| `LLM_CACHE_TTL_HOURS` | 선택 | `48` | LLM 응답 인메모리 캐시 TTL(시간, `0`이면 비활성화) |
| `LLM_CACHE_MAX_ENTRIES` | 선택 | `256` | LLM 인메모리 LRU 캐시 최대 항목 수 |
| `LLM_RATE_LIMIT_PER_MIN` | 선택 | `5` | IP별 분당 LLM 엔드포인트 호출 상한 |
| `LLM_RATE_LIMIT_PER_DAY` | 선택 | `20` | IP별 일일(UTC) LLM 엔드포인트 호출 상한 |
| `LLM_DAILY_LIMIT` | 선택 | `200` | 서버 전체 일일(UTC) 실제 LLM 호출 상한 (캐시 히트는 미차감) |
| `TRUST_PROXY` | 선택 | `0` (Docker 배포 `1`) | 리버스 프록시 뒤 배포 시 `1`로 설정해야 프록시 경유 클라이언트 IP를 분리 (Railway/Docker 이미지 기본 `1`) |
| `TRUST_PROXY_HOPS` | 선택 | `1` | `TRUST_PROXY=1`일 때 신뢰할 리버스 프록시 홉 수 (X-Forwarded-For 오른쪽에서 역산해 선두 헤더 위조 차단) |
| `HOST` | 선택 | `0.0.0.0` | 웹 서버 바인딩 호스트 |
| `PORT` | 선택 | `8000` | 웹 서버 수신 포트 |

### 3) 단위 테스트 실행

테스트는 가짜 HTTP opener와 mock 어댑터를 주입하므로 외부 API를 호출하지 않습니다.

```bash
python3 -m unittest discover -s tests -v
```

## 주요 API 엔드포인트

- `GET /api/status` — 데이터 모드(`mock`/`live`), 주간 측정일, LLM 설정 상태(`llm: {configured, provider, model}`, 키 제외)
- `GET /api/search?q=...` — 브랜드 검색
- `GET /api/diagnose?me=...&rival=...&category=...` — 1층 규칙 엔진 주간 미션 보드 및 근거 JSON
- `POST /api/llm/analyze` — `{me, rival, category?}` 입력으로 1층 진단을 수행한 뒤 2층 LLM 원인 가설·우선순위·주간 계획 반환 (미설정 시 `503`, 캐시 히트 시 `cached: true`)
- `POST /api/llm/asset` — `{me, rival, category?, mission_id | question_slug, asset_type}` 입력으로 실행 초안(`faq` | `comparison_table` | `place_profile` | `boss_report`) 생성 (미설정 시 `503`, 캐시 히트 시 `cached: true`)
- `POST /api/llm/source` — `{me, rival, category?, url}` 입력으로 현재 진단의 `cited_pages`에 포함된 인용 페이지 본문을 안전하게 수집·발췌해 구조 패턴 3개와 우리 쪽 빈틈 2~3개를 해부 (비허용 URL/사설 IP는 `403`, mock `.example` URL은 `422`, 미설정 시 `503`, 제한 초과 시 `429` + `Retry-After`)

## 프로젝트 구조

```text
.
├── app/
│   ├── __init__.py
│   ├── mock_data.py    # 가상 브랜드(햇살치킨 vs 달빛치킨) 기반 GenRank API v2 예시 응답
│   ├── adapter.py      # MockAdapter / LiveAdapter (Bearer 인증, language=ko, .cache/ TTL·ETag·304·오류 폴백)
│   ├── diagnosis.py    # 1층 근거 계산 엔진 diagnose() — 누락 유형 판정, 근거 요약, 규칙 미션 생성
│   ├── llm.py          # 2층 LLM 판단·생성 백엔드 — OpenAI-compatible 클라이언트, 근거 팩, 환각 가드
│   └── server.py       # Python 표준 라이브러리 http.server 기반 정적 서빙 및 /api/* 엔드포인트
├── static/
│   ├── index.html      # 모바일 우선 주간 미션 보드 화면
│   ├── style.css
│   └── app.js
├── tests/
│   ├── test_diagnosis.py
│   ├── test_adapter.py
│   ├── test_server.py
│   └── test_llm.py
├── docs/               # API 정독 노트, 컨셉·미션 보드·LLM 설계 문서
├── .gitignore
└── README.md
```

## 1층 근거 계산 규칙 요약 (투명 공개)

아래 6개 규칙은 데이터에서 관찰된 수치를 결정론적으로 분류해 2층 LLM의 근거 팩으로 넘깁니다.

1. **아예 안 불림 (`not_called`)**: 최근 4주 포함률(`inclusion_rate_4w`)이 경쟁사의 절반 미만 (최소 10%p 격차 가드)
2. **특정 AI에서만 빠짐 (`surface_blind_spot`)**: 다른 AI에서는 언급되지만 최소 5회 이상 측정된 특정 AI에서 `mentions == 0`
3. **불리긴 하는데 뒤에 불림 (`called_late`)**: 평균 추천 순위(`mean_rank`)가 경쟁사보다 2 이상 뒤
4. **같이 불리는데 밀림 (`overshadowed`)**: 동시언급(`co_mentions`) 상위에 경쟁사가 있으나 카테고리 순위가 뒤처짐
5. **지역 편차 (`regional_gap`)**: 특정 지역에서 순위 미집계 또는 상대적 하위권 편차
6. **지금은 잘 불리고 있음 (`healthy`)**: 위 누락 유형에 해당하지 않을 때 (없는 문제를 지어내지 않음)

## 데이터 출처 및 한계 고지

- **출처: GenRank.com** (GenRank API v2, 한국어 인덱스 기준 `language=ko`)
- **AI 추천 순위는 브랜드의 품질이나 실제 판매 순위가 아닙니다.**
- **진단 항목과 LLM 가설·초안은 인과 단정이 아닙니다.** 본 서비스의 가설과 실행 초안은 순위 상승이나 상위 노출을 보장하지 않으며, 데이터에서 함께 관찰된 출처·질문·추세 차이를 바탕으로 우선 점검해 볼 대상을 정리한 것입니다.
- 비율 수치는 GenRank API가 제공하는 횟수(`mentions`, `trials`, `responses`, `answers`)로부터 계산하며 분모를 함께 표기합니다.
- 방법론 버전의 메이저 버전이 비연속적으로 바뀐 주간 구간은 추세 비교 시 별도 안내합니다.
- API 키가 없을 때 표시되는 `햇살치킨`·`달빛치킨` 수치는 실존 브랜드가 아닌 예시용 가상 데이터입니다.

## 제작 및 AI 도구 표기

- Google Antigravity Gemini Neon으로 구현, Muse가 기획·검수
