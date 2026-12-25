# GenRank 적대적 검수 보고서 (2026-12-25)

- 대상: `/home/hatch/workspace/genrank-contest/` (`app/`, `static/`, `tests/`, `docs/`, `video/`, `README.md`, `Dockerfile`, `railway.toml`)
- 심사 기준: AI 60 + 대표 40 / 배점 독창성 25 · 데이터 활용 20 · 확산 20 · 완성도 20 · 문제와 사용자 15
- 원칙: 칭찬·덕담 배제, 감점·실격 요인과 코드 결함만 적출. 근거가 직접 확인되지 않은 추정에는 `[추측]` 표기.

---

## 1. 심사위원 입장에서 배점별 감점 포인트

### 1-1. 독창성 (25점 — '하' 구간: "브랜드 진단, 순위 대시보드, 챗봇처럼 흔한 형식")

1. **`[P0]` 저장소·코드·로그에 구 컨셉("왜 우리만 빠졌지? — 진단서") 잔존**
   - 근거: `README.md:1` 제목이 `# 왜 우리만 빠졌지? — AI 추천 누락 진단 & 미션 보드`로 구 진단서 명칭을 유지. `README.md:35, 98`, `app/__init__.py:1`, `app/diagnosis.py:1966`, `app/server.py:934, 1276`, `static/style.css:626`에 `진단서`·`왜 우리만 빠졌지?`가 그대로 남아 있음.
   - 감점 논리: AI 심사위원은 README와 코드를 직접 파싱한다. 작품명만 바꾼 기존 진단형(개발0024, 개발0051과 동일 계열)으로 판정되어 독창성 최하위 구간(0~9점)에 갇힐 위험이 크다.
2. **`[P1]` 보드 결과 화면의 시각적 첫인상이 미션 보드가 아니라 'KPI 진단 대시보드 + AI 보고서'**
   - 근거: `static/index.html:128-219` 구조상 보드가 열리면 ① 헤더 KPI 3종 → ② `AI 전략 코치` 패널(`#ai-coach-section`, `index.html:160`)이 **가장 먼저** 노출되고, 정작 차별화 핵심인 ③ `이번 주 공략 미션 보드`(`#mission-board-section`, `index.html:196`)와 ④ `AI가 실제로 읽은 페이지 역추적`(`#cited-pages-section`, `index.html:222`)은 아래로 밀린다.
   - 감점 논리: 심사위원이 첫 10초에 보는 화면은 브랜드 비교 KPI와 AI 분석 대기 박스다. "진단서 위에 미션 보드 이름만 얹었다"는 인상을 준다.
3. **`[P1]` 라이브 모드에서 주간 미션 승패 루프를 심사 중 직접 체험할 수 없음**
   - 근거: `app/server.py:394` 및 `static/app.js:2728`에서 `simulate_next` 토글은 `mode == "mock"`일 때만 활성화된다. 라이브 배포(`mode=live`)에서는 미션을 담고 완료 체크를 해도 스코어보드에 `"기준 주와 같은 측정 데이터입니다. 다음 주 일요일 00:00 KST 갱신 후 다시 열어 판정하세요"`(`static/app.js:704-707`)만 출력된다.
   - 감점 논리: "완료 체크 → 다음 주 판정"이라는 핵심 게임 루프가 라이브 URL에서는 정적 안내 문구로만 존재해 작동 증거가 없다.
4. **`[P1]` `missing_questions`가 0개인 실데이터 쌍에서 미션 보드가 구 진단서 처방 목록으로 퇴행**
   - 근거: `app/diagnosis.py:1734-1823`에서 `missing_questions`가 없으면 `prescriptions`를 복사한 `supplement` 카드를 생성한다(`question_slug: None`, 분모 없음). 이 카드는 다음 주에도 `static/app.js:750-760`에서 `판정 불가 · 보완 항목`으로 영구 고정된다.
   - `[추측]` `docs/USAGE_LOG.md`에 기록된 3쌍(스타벅스-메가커피, 올리브영-다이소, 교촌-BBQ)은 모두 진단 헤드라인만 기록됐고 뺏긴 질문 미션 건수가 기록되지 않았는데, 대형 브랜드 쌍에서는 `supplement`나 방어 모드만 떠서 "뺏긴 질문 1개 = 미션 1장" 차별화가 드러나지 않을 가능성이 높다.

### 1-2. 데이터 활용 (20점)

1. **`[P0]` `me_in_top10 = False`를 `0회(0.0%) 완전 뺏김`으로 단정하고, 공유 카드·LLM 근거 팩에서 추정 경고를 누락**
   - 근거: `docs/API_NOTES.md:53`상 GenRank `overview.questions`는 엔터티당 **상위 10개 질문만** 반환한다. `app/diagnosis.py:678-680`은 경쟁사 상위 10개에 있고 내 브랜드 상위 10개에 없는 질문을 무조건 `m_mentions = 0, m_rate = 0.0`으로 계산해 `critical`("완전 뺏김") 미션으로 승격한다.
   - 결함 확산: UI 미션 카드에는 작은 각주(`※ 상위 10개 질문 목록에 없어 0회 기준`)를 붙이지만(`static/app.js:4436`), **VS 공유 카드(`static/app.js:1808-1812`)와 LLM `evidence_pack`(`app/llm.py:1141-1168`)에는 `me_in_top10` 플래그·경고가 아예 전달되지 않는다.** 실제로는 11위권으로 언급됐을 수 있는 브랜드를 LLM과 공유 카드가 "실측 0회"로 단정하게 된다.
2. **`[P1]` 주간 루프 실증 데이터 부재 & `GET /questions/{slug}/history` 미활용**
   - 근거: `docs/USAGE_LOG.md`는 `2026-12-20` 1개 주차만 존재한다. 또한 `docs/API_NOTES.md:59`에 질문별 주간 이력 API(`GET /questions/{slug}/history?entity=&weeks=`)가 존재함에도 `app/adapter.py`에 구현조차 되어 있지 않다.
   - 감점 논리: 4주간 질문 단위 실제 변화 이력을 API로 가져올 수 있는데 안 쓰고, 1주 차 심사 시점에 "다음 주에 다시 오세요"로만 넘긴다.
3. **`[P1]` 출처 역추적 `경쟁사만 인용`(`rival_only`) 판정의 단위 불일치 (URL 단위 표기 vs 도메인 단위 계산)**
   - 근거: `app/diagnosis.py:926-969`는 개별 URL(`cited_pages`)에 `경쟁사만 인용` 배지를 붙이지만, 실제 비교 기준은 `overview.sources`의 **도메인 전체 합계**(`rival_dom_ans > 0 and me_dom_ans == 0`)다.
   - 감점 논리: 대형 포털/커뮤니티/유튜브 도메인의 특정 URL에 대해 "그 페이지에 경쟁사만 인용됐다"는 오해를 유발한다.
4. **`[P1]` 지역 데이터 없는 정상 카테고리에 오류성 `partial` 경고 배너 노출**
   - 근거: `app/diagnosis.py:2038-2039`의 `if not regions: partial.append("regions")` 때문에 원래 전국 전용으로 설계된 카테고리에서도 `is_partial = True`가 되어 보드 헤더에 `"일부 데이터 항목(regions)이 비어 있어..."` 경고 배너(`static/app.js:5641-5648`)가 뜬다.
5. **`[P2]` 일부 지표 분모·기간(4주 누적 vs 단일 주) 표기 불일치**
   - 근거: `static/app.js:1810, 2100` VS 카드는 상단에 `2026-12-20 주`만 표기하고 `뺏긴 질문`·`대표 질문` 수치가 **최근 4주 누적(`_4w`)** 기준임을 명시하지 않는다. `static/index.html:346` 출처 유형 표의 `내 브랜드 인용`/`경쟁사 인용`은 건수(`N건`)만 표시하고 분모(해당 브랜드 전체 인용 답변 수)를 병기하지 않는다.

### 1-3. 확산 (20점)

1. **`[P0]` VS 확산 카드 이미지 안에 서비스 URL/접속 경로 부재 + 하단 고지 문구 잘림 위험**
   - 근거: `static/app.js:1877-2474`의 1080×1080 SVG/Canvas 카드 어디에도 배포 URL이나 도메인이 없다. 이미지가 메신저·SNS에 퍼져도 본 사람이 서비스에 유입될 경로가 없다.
   - 추가 결함: `static/app.js:1836-1841, 2196, 2441`에서 `footerNotice`를 한 줄 `21px`에 배치해 mock/시뮬레이션 태그가 붙으면 Canvas에서는 `fitCanvasText(..., 940)`로 **`AI 추천 순위는 품질·판매 순위가 아닙니다` 문구가 말줄임표(`…`)로 잘릴 수 있고**, SVG에서는 좌우 경계를 넘친다.
   - 추가 결함: SVG 미리보기는 `truncateLabel(model.meName, 11)`(`static/app.js:1966, 2001`)로 고정 글자수 절단을 하고 Canvas는 `fitCanvasText(..., 374)`(`static/app.js:2383, 2407`)를 써서, 한글 긴 브랜드명은 SVG 미리보기에서 430px 박스를 넘치며 PNG와 미리보기가 불일치한다.
2. **`[P1]` Open Graph / Twitter Card 메타태그 및 `favicon` 전무**
   - 근거: `static/index.html:1-9`에 `og:title`, `og:description`, `og:image`, `twitter:card`, `meta description`, `favicon`이 전혀 없다. `[대결 링크 복사]`로 카카오톡·슬랙·X에 공유해도 썸네일·설명이 전혀 뜨지 않는다.
3. **`[P1]` 모바일 Web Share API 미지원 & 외부 확산 게시물 0건**
   - 근거: `static/app.js:2447-2473`은 파일 다운로드와 클립보드 복사만 제공하며 `navigator.share({ files })`가 없다. `docs/DIFFUSION_DRAFT.md`도 링크 공란 상태의 미게시 초안뿐이다.

### 1-4. 완성도 (20점)

1. **`[P0]` 라이브 모드 첫 화면 치명적 결함 — 실존하지 않는 가상 브랜드 placeholder + 빠른 체험 버튼 부재**
   - 근거: `static/index.html:76, 93`에 `placeholder="예: 햇살치킨"`, `placeholder="예: 달빛치킨"`이 하드코딩되어 있고, `static/app.js:5768`에서 `mode === "live"`이면 `#mock-quick-box`를 숨긴다.
   - 감점 논리: 심사위원이 라이브 URL에 접속해 placeholder대로 `햇살치킨`을 검색하면 `"찾지 못했습니다"`가 뜬다. 원클릭 체험 경로도 없다.
2. **`[P0]` 라이브 LLM `503 UNAVAILABLE` 무방비 노출 (재시도·백오프 부재)**
   - 근거: `docs/USAGE_LOG.md:27`에서 실제 `gemini-3.5-flash-lite`가 `HTTP 503 UNAVAILABLE`을 반환했다. 그러나 `app/llm.py:880-917`은 `400/401/403`에만 폴백하고 `503/429` 일시 장애에 대한 짧은 재시도(예: 1~2초 후 1회 재시도)나 대체 모델 폴백이 전혀 없다.
   - 감점 논리: 심사위원이 버튼을 눌렀을 때 첫 호출이 503이면 그대로 빨간 에러 화면을 맞는다.
3. **`[P0]` Git 커밋 이력 0건 · GitHub 공개 저장소 부재 · 제출용 시연 영상 부재**
   - 근거: `git status` 확인 결과 `No commits yet`(로컬 스테이징만 존재, 커밋 0개, 원격 저장소 없음). `video/dev-demo-draft-v1.mp4`는 `"실제 화면 아님"` 표기 초안뿐(`docs/NEON_AUDIT_20261225.md`).
4. **`[P1]` 백엔드 이름 자동 해석 패치와 프론트엔드 입력 흐름 불일치**
   - 근거: `app/server.py:293-373`에 이름→slug 해석을 추가했지만, `static/app.js:5854-5857`은 검색 후보 클릭으로 `state.selected.me`·`rival`이 채워질 때만 `#btn-diagnose`를 활성화한다. 자동검색(debounce)도 없어 브랜드명을 타이핑해도 실행 버튼이 비활성 상태로 잠겨 있다.
   - 또한 `app/server.py:254-289`가 `AMBIGUOUS_ENTITY` 에러에 `candidates` 배열을 반환하지만 `static/app.js:5811`은 `data.error` 문자열만 출력하고 후보 선택 UI를 렌더링하지 않는다.
5. **`[P1]` 검색어 1글자 입력 시 오안내 & `cited-pages` LLM 버튼 상태 불일치**
   - 근거: `app/adapter.py:372`는 `len(query) < 2`이면 무조건 빈 배열을 반환하지만, `static/app.js:5926`은 `"아직 측정 대상이 아닐 수 있습니다"`라고 잘못 안내한다(최소 2글자 입력 안내 누락).
   - 근거: `static/app.js:5160`의 `[AI 구조 해부]` 버튼은 `state.llmStatus.configured === false`여도 비활성화되지 않아(AI 코치·실행 초안 버튼은 비활성화), 클릭 후 503을 맞고서야 미설정 안내를 띄운다.
6. **`[P2]` CSS 데드 코드 및 모바일 레이아웃 비대화**
   - 근거: `static/style.css:3833`의 `.mission-asset-select`는 실제 HTML/JS에 존재하지 않는 클래스다(현재는 `.asset-type-radiogroup`). 모바일(360~420px)에서 미션 카드당 라디오 칩 4개 + 버튼 + 메모 + 출처 칩이 세로로 길게 쌓인다.

### 1-5. 문제와 사용자 (15점)

1. **`[P1]` 타깃(소상공인·중소 브랜드 1인 마케터) vs 실데이터 사례(스타벅스·올리브영·교촌·BBQ) 괴리 및 미등재 브랜드 대안 동선 미구현**
   - 근거: `docs/CONCEPT.md`, `README.md`, `docs/DIFFUSION_DRAFT.md`는 "우리 가게", "소상공인·중소 브랜드"를 전면에 내세우지만, `docs/USAGE_LOG.md`와 `docs/DIFFUSION_DRAFT.md`의 실데이터 사례는 모두 대기업이다.
   - 결정적 구멍: `docs/CONCEPT.md:65`에 약속한 "브랜드를 못 찾으면 카테고리 1위와 비교하는 대안 흐름"과 `region_id` 지역 엔터티 검색(`app/server.py:871`에는 파라미터 존재)이 프론트엔드(`static/app.js:5924-5936`)에 **구현되어 있지 않다.** 동네 가게 이름을 넣은 사용자는 막다른 텍스트만 보고 이탈한다.

---

## 2. 설계·보안·하이브리드 아키텍처 결함

### 2-1. 보안 / SSRF / 프록시 / 레이트리밋

1. **`[P0]` SSRF DNS Rebinding (TOCTOU) 및 비표준 포트 허용 (`app/llm.py:2486-2585, 2709-2735`)**
   - 결함: `validate_public_http_url()`에서 `socket.getaddrinfo()`로 공인 IP 여부를 검사한 뒤, `fetch_source_page()`가 `open_fn(req)`로 **호스트명 URL을 다시 요청**한다. TTL 0 DNS Rebinding으로 1차 조회는 공인 IP, 2차 소켓 연결은 `127.0.0.1`·`169.254.169.254`를 반환하면 SSRF 방어가 우회된다.
   - 추가 결함: `validate_public_http_url()`은 `port`가 숫자 범위인지만 보고 80/443 외 비표준 포트(예: `:6379`, `:8080`)를 차단하지 않는다.
2. **`[P0]` Railway 리버스 프록시 환경에서 `TRUST_PROXY` 기본값 `0` → 전 사용자 IP 한도 공유 + 선두 XFF 스푸핑 (`app/llm.py:2190-2237`, `Dockerfile`, `railway.toml`)**
   - 결함 1: `TRUST_PROXY` 기본값이 `0`이고 `Dockerfile`·`railway.toml`에도 미설정이다. Railway 리버스 프록시 뒤에서는 모든 요청의 `client_address[0]`가 프록시 내부 IP로 동일하게 찍혀, **모든 방문자와 심사위원이 분당 5회·일 20회 IP 한도를 공동 소진**한다.
   - 결함 2: `TRUST_PROXY=1`을 켜도 `extract_client_ip()` (`app/llm.py:2220`)는 `X-Forwarded-For`의 **첫 번째(선두) IP**를 신뢰한다. 프록시가 실제 IP를 뒤에 추가하는 환경에서는 악의적 클라이언트가 `X-Forwarded-For: <임의 IP>` 헤더를 위조해 IP 레이트리밋을 무한 우회할 수 있다.
3. **`[P1]` IP 레이트리밋이 캐시 조회 및 입력 유효성(422/404) 전에 선차감됨 + 캐시 키 정규화 누락 + 실패 시 서버 일일 쿼터 미환불 (`app/server.py:953-990, 1045-1095, 1147-1195`)**
   - 결함 1: `_handle_llm_analyze`, `_handle_llm_asset`, `_handle_llm_source` 모두 `rate_limiter.check_and_record_ip()`를 **캐시 히트 검사보다 먼저** 실행한다. 캐시된 응답을 재조회하거나 mock `.example` URL(`422`)·없는 미션(`404`)·업스트림 `503`이 떠도 IP 분당/일일 횟수가 깎인다.
   - 결함 2: `build_llm_cache_key()`에 해석된 canonical ID(`resolved_me_id`/`report["me"]["id"]`)가 아니라 요청 원문 `me_id`/`rival_id`를 그대로 넘긴다(`app/server.py:972-973`). `"BBQ"`, `"bbq"`, `"ent_..."`가 서로 다른 캐시 키로 분산되어 중복 LLM 호출이 발생한다.
   - 결함 3: `consume_server_daily()`를 LLM 호출 직전에 차감하고 예외 발생 시 복구하지 않는다. Gemini 503 장애가 반복되면 실제 성공 응답 없이 서버 일일 한도(200회)가 소진된다.
4. **`[P1]` `ThreadingHTTPServer` 환경에서 `LiveAdapter._write_cache` 파일 경쟁 상태 (`app/adapter.py:456-472`)**
   - 결함: 동일 캐시 키에 대해 모든 스레드가 고정 임시 파일명 `cache_file.with_suffix(".json.tmp")`를 락 없이 동시에 기록·치환한다. 동시 요청 시 JSON 손상 또는 `FileNotFoundError`가 발생할 수 있으며, `.cache/` 디렉터리 크기·개수 상한이 없어 무제한 누적된다.
   - 추가 결함: `LiveAdapter._request()`는 `docs/API_NOTES.md:14`의 엔터티 병합 응답(`HTTP 301 + redirected_to`)을 처리하지 않고 일반 오류로 떨어뜨린다.

### 2-2. LLM 환각 가드 우회 & 프롬프트 인젝션 구멍

1. **`[P0]` `detect_unverified_numbers`가 `evidence_pack`의 ID 번호(`E1~E25`)와 날짜(`2026-12-20`)를 근거 숫자로 등록해 환각 숫자 탐지가 사실상 무력화됨 (`app/llm.py:1333-1435`)**
   - 근거: `_collect_grounded_numbers()`의 `_walk(evidence_pack)`가 모든 문자열 필드(`item["id"]`의 `"E1"`~`"E25"`, `week_start`의 `2026`, `12`, `20` 등)에서 `_NUMBER_EXTRACT_RE`로 숫자를 추출해 단일 `set[float]`에 합친다.
   - 우회 예시: 근거 팩 항목이 20개면 `1, 2, ..., 20`이 전부 grounded에 들어가므로, LLM이 `"매장 15곳 증가"`, `"18% 상승"`, `"12위 달성"` 같은 **완전한 허위 수치**를 출력해도 `unverified_numbers == []`로 통과한다.
   - 추가 우회: `_METRIC_NUMBER_PATTERNS`(`app/llm.py:1289-1295`)는 `배`(예: "3배"), `개`, `명`, `점`, `주/개월/일`, 영문 단위를 아예 검사하지 않는다.
2. **`[P0]` `detect_causal_claims`의 정규식 공백 및 부정 문맥(`_NEGATION_CONTEXT_RE`) 우회 (`app/llm.py:1299-1315, 1438-1456`)**
   - 우회 1(부정 문맥 오판): `_NEGATION_CONTEXT_RE`에 `"가설"`, `"없"`, `"아니"`가 포함되어 있어, 매칭 주변(-10~+18자)에 이 단어가 있으면 무조건 면책 문맥으로 스킵한다. 예: `"이 가설대로 고치면 순위가 반드시 오릅니다"`, `"추가 비용 없이 상위 노출이 보장됩니다"` → **탐지 0건**.
   - 우회 2(패턴 누락): `"~하면 순위 반등으로 이어집니다"`, `"~가 누락의 직접 원인입니다"`, `"ChatGPT 추천에 들어가게 됩니다"`, `"순위 상승에 직결됩니다"` 등 전형적 인과 단정·성과 암시 문구를 전혀 탐지하지 못한다.
3. **`[P1]` URL 환각 가드 전무 (`app/llm.py`, `static/app.js:3839`)**
   - 결함: LLM이 `markdown`이나 `reasoning`에 존재하지 않는 URL(가짜 공식 페이지, 임의 외부 링크)을 생성해도 서버가 검증·제거하지 않으며, 프론트엔드의 `appendInlineMarkdown()`이 이를 클릭 가능한 외부 링크(`<a target="_blank">`)로 그대로 렌더링한다.
4. **`[P1]` `analyze_source_with_llm` 프롬프트 인젝션 경계 탈출 및 `fetched_page_title` 무보호 노출 (`app/llm.py:3035-3041`)**
   - 결함 1: 외부 웹페이지 `<title>`에서 추출된 `page.title`이 신뢰 불가 구분자(`<<<EXTERNAL_PAGE_CONTENT_START>>>`) **바깥**의 `fetched_page_title` 필드에 그대로 전달된다. 악의적 페이지의 `<title>`에 지시문을 넣으면 인젝션 경계를 우회한다.
   - 결함 2: `page.excerpt` 내부에 `<<<EXTERNAL_PAGE_CONTENT_END>>>` 문자열 자체가 포함돼 있어도 이스케이프/치환하지 않아 경계 탈출이 가능하다.
   - 결함 3: `unverified_quotes`가 3건 전부 원문 불일치여도(완전 조작 인용구) 실패·재시도 없이 200 OK로 반환하고 48시간 캐시에 박아 넣는다.
5. **`[P1]` 하이브리드 설계 단절 — LLM 우선순위 재조정이 미션 보드 정렬에 미반영 & 최악 120초 블로킹**
   - 결함 1: `static/app.js:4330-4375`에서 LLM이 `mission_priorities`를 재조정해도 미션 카드의 실제 순서는 규칙 엔진 순서 그대로다. 4~5번 미션이 `LLM 우선 #1`을 받아도 `visibleLimit = 3`에 가려 보이지 않는다.
   - 결함 2: `app/llm.py:890-916`에서 Gemini OpenAI 호환 → `response_format` 제거 재시도 → native → Vertex Express로 최대 4회 연쇄 호출이 가능해, 타임아웃 시 **최악 120초** 동안 프론트엔드 스피너가 멈춘다(`static/app.js:3083` `fetch`에 `AbortController` 타임아웃 없음).
   - 결함 3: `app/llm.py:1680-1695`에서 모든 가설이 `evidence_id` 검증 탈락해도 빈 리스트 `root_cause_hypotheses: []`를 정상 200으로 반환·캐시한다.
   - 결함 4: `static/app.js:5967`에서 재진단 실패 시 기존 보드를 먼저 `hidden` 처리해 버리고 에러 박스에 재시도 버튼도 없다.

---

## 3. UX 결함 (3초 인지 · 미션 루프 완결성 · 접근성)

1. **`[P0]` 첫 화면 3초 테스트 실패 (라이브 진입 시 빈 폼 + 가짜 브랜드 placeholder)**
   - 라이브 접속 시 화면 절반이 빈 검색 폼이고, placeholder는 실존하지 않는 `햇살치킨`/`달빛치킨`이며, 원클릭 실데이터 체험 버튼이나 완성 보드 미리보기가 없다. 최소 6~8회 클릭 없이는 제품 정체를 볼 수 없다.
2. **`[P0]` 미션 담기/체크 루프가 `localStorage`에만 갇혀 있고, 다음 주 질문 미집계 시 판정 붕괴**
   - `static/app.js:338-573`: 브라우저 `localStorage` 단독 저장이라 기기 변경·시크릿 모드·팀원 대결 링크 공유 시 모든 미션 선택·완료·메모·기준선이 증발한다.
   - 또한 다음 주 측정에서 해당 질문이 경쟁사·내 브랜드 양쪽 상위 10개(`overview.questions`) 밖으로 밀리면 `judgeMission()`이 `unmeasurable`("판정 불가 · 질문 미집계")를 반환해 승패 루프가 끊긴다(`static/app.js:763-773`).
3. **`[P1]` 미션/초안/출처 상호작용 시 전체 DOM 재생성으로 키보드 포커스 소실**
   - `static/app.js:4499, 4512, 4123, 4809`: 미션 담기·체크·필터·초안 서식 토글·출처 접기 버튼 클릭 시 `clearNode()`로 부모 컨테이너 전체를 다시 그려 현재 포커스가 `<body>`로 초기화된다.
4. **`[P1]` 접근성 미흡 (ARIA Tabs 키보드 조작, 모션 감소, 검색 리스트박스, 스킵 링크)**
   - `static/index.html:289` / `static/app.js:6256`: `role="tablist"`에 좌/우 화살표 키·`Home`/`End` 이동이 없다.
   - `static/style.css`: `@media (prefers-reduced-motion: reduce)` 미지원(`.spinner` 애니메이션, `behavior: "smooth"` 스크롤 강제).
   - `static/index.html:70-100`: 검색 결과 목록에 `role="listbox"`/`aria-controls` 없음, 스킵 링크(`본문 바로가기`) 없음.
   - `static/app.js:79`: 프론트엔드 폴백 설정 가이드에 구 모델명 `gemini-2.5-flash`가 남아 `app/llm.py:80`의 `gemini-3.5-flash-lite`와 불일치.

---

## 4. 개발 시연 영상(`video/DEV_DEMO_SCRIPT.md`) 적대적 검수

### 반드시 보여줘야 할 것 (누락 시 감점 직결)
1. **첫 3초 훅은 빈 입력창이 아니라 완성된 미션 보드 실화면**: 뺏긴 질문 카드가 실제 움직이는 화면으로 시작해 "진단서"가 아닌 "주간 미션 보드"임을 3초 안에 각인.
2. **실제 라이브 URL(`mode=live`) + 실측 데이터 + 측정 주(`YYYY-MM-DD 주`) + `출처: GenRank.com`**: mock(`햇살치킨`) 대신 실데이터에서 `missing_questions >= 3`, `cited_pages`에 `rival_only`, `region_badges`가 모두 실제로 뜨는 중견/프랜차이즈 실존 브랜드 쌍을 사전 선별해 촬영.
3. **미션 담기 → 완료 체크 → 1줄 메모 입력**의 실제 상태 변화.
4. **출처 역추적 `[AI 구조 해부]` 실제 실행 장면**: 현재 `DEV_DEMO_SCRIPT.md` 장면 4에 **`POST /api/llm/source`가 누락되어 있다.** 외부 인용 페이지 본문을 읽어 구조 패턴 3개(원문 인용구 포함)와 우리 빈틈을 뽑는 가장 강한 차별화 포인트이므로 반드시 포함해야 한다.
5. **LLM 2층 근거 연결성**: `[AI 코치 분석]`의 근거 ID(`E1` 등) 칩을 클릭해 GenRank 실측 요약이 펼쳐지는 동작 + `반론` 표시 + `[실행 초안 만들기]`의 `[확인 필요: ...]` 하이라이트.
6. **저장된 1080×1080 VS 카드 PNG 결과물 자체를 화면에 직접 열어 노출** (출처·측정 주·분모·고지·접속 URL 확인 가능하게).
7. **2개 주차 이상 실측 비교(12-27 또는 01-03 런 이후 재측정 변화)** 또는 4주 추세·질문 이력 기반 주간 변화 증거.

### 보여주면 깎이는 것 (절대 금지 함정)
1. **`DEV_DEMO_SCRIPT.md` 장면 1의 mock 예시 버튼(`햇살치킨 vs 달빛치킨`) 촬영**: 라이브에는 없는 버튼이며, mock 촬영은 데이터 활용·완성도 동시 감점.
2. **`DEV_DEMO_SCRIPT.md:38`의 "503 발생 후 재시도 장면 그대로 사용"**: 심사 영상에서 빨간 에러 박스를 노출하면 완성도 급락.
3. **LLM 호출 중 2초 이상 멈춘 스피너 화면**: 사전 캐시 워밍 또는 배속/컷 편집으로 대기 정지 구간 제거 필수.
4. **라이브 스코어보드의 `"다음 주 판정 대기"` 정적 안내만 확대하는 장면**: 루프가 작동하지 않는 미완성품으로 보임.
5. **대기업(스타벅스·올리브영) 화면을 띄우면서 "소상공인 1인 마케터"라고 말하는 내레이션**: 타깃-사례 모순 즉시 노출.
6. **무음·자막 전용 영상**: 60~90초 시연에서 내레이션 음성이 빠지면 대표 심사(40점) 전달력 대폭 하락.
7. **`me_in_top10 = False` 추정 0회를 "AI가 0번 언급했습니다"라고 단정하거나, 인과 단정("고치면 순위 상승") 표현 사용**.

---

## 5. 심각도별 지적 목록 및 구체적 수정 방향

| ID | 심각도 | 분류 | 지적 요약 | 코드 수정 가능 | 구체적 수정 방향 (파일 / 함수) |
|---|---|---|---|---|---|
| **P0-1** | **P0** | 완성도·UX | 라이브 모드 첫 화면에 원클릭 실데이터 체험 없음 + 존재하지 않는 `햇살치킨`/`달빛치킨` placeholder 노출 | 예 | `static/index.html` (`#input-me`, `#input-rival` placeholder를 모드별 동적 설정), `static/app.js` (`updateModeBanner`에서 `mode === "live"`일 때 실데이터 추천 대결 2~3쌍 원클릭 체험 바 노출 + placeholder를 실존 브랜드 예시로 변경) |
| **P0-2** | **P0** | 보안·운영 | Railway 프록시 환경에서 `TRUST_PROXY=0` 기본값으로 전 사용자 IP 한도 공유 + XFF 선두 IP 스푸핑 가능 | 예 | `Dockerfile` 또는 `railway.toml` 및 Railway 환경변수에 `TRUST_PROXY=1` 설정; `app/llm.py` (`extract_client_ip`)에서 XFF 선두 대신 신뢰 프록시 홉 수(`TRUST_PROXY_HOPS`, 기본 1) 기준 오른쪽에서 역산해 실제 클라이언트 IP 추출 |
| **P0-3** | **P0** | 보안·SSRF | `fetch_source_page`의 DNS Rebinding(TOCTOU) 취약점 및 비표준 포트 허용 | 예 | `app/llm.py` (`validate_public_http_url`, `fetch_source_page`): 포트 80/443 화이트리스트 강제 + 검증된 단일 공인 IP에 직접 연결하는 커스텀 `HTTPConnection`/`HTTPSConnection`(Host 헤더·TLS SNI 유지) 적용 |
| **P0-4** | **P0** | 설계·가드 | `detect_unverified_numbers`가 `E1~E25` ID 번호·날짜를 grounded에 등록해 허위 수치 탐지 무력화 | 예 | `app/llm.py` (`_collect_grounded_numbers`, `detect_unverified_numbers`): `_walk` 시 `id`·`week_start`·날짜 문자열 제외하고 `data` 내 실제 지표 수치만 수집; `_METRIC_NUMBER_PATTERNS`에 `배/개/명/점/개월/주` 추가 |
| **P0-5** | **P0** | 설계·가드 | `detect_causal_claims`가 주변 `"가설"`/`"없"` 단어로 쉽게 우회되고 대표적 인과 단정 표현 누락 | 예 | `app/llm.py` (`_CAUSAL_CLAIM_PATTERNS`, `_NEGATION_CONTEXT_RE`, `detect_causal_claims`): `"직접 원인"`, `"이어집니다"`, `"직결"`, `"반등"` 패턴 보강; 부정 문맥 검사를 매칭 절 내부의 실제 부정 어미(`보장이 아니`, `보장하지 않`, `단정하지 않`)로 엄격화 |
| **P0-6** | **P0** | 데이터 정확성 | `me_in_top10 = False` 추정 0회를 VS 카드·LLM 근거 팩이 실측 0회처럼 단정 | 예 | `app/llm.py` (`build_evidence_pack`): `me_in_top10=False`일 때 요약 문구와 `data`에 `"상위 10개 외 미확인(0회 추정)"` 명시; `static/app.js` (`buildShareCardModel`, `renderShareCardSvg`, `renderShareCardCanvasAndDownload`): 추정 0회 시 `상위 10개 외` 표기 병기 |
| **P0-7** | **P0** | 독창성·문서 | `README.md`·`app/server.py` 등에 구 컨셉("왜 우리만 빠졌지? — 진단서") 잔존 | 예 | `README.md`, `app/__init__.py`, `app/diagnosis.py`, `app/server.py:934,1276`, `static/style.css:626`: 제품명과 설명을 「뺏긴 질문 되찾기 — 이번 주 미션 보드」 기준으로 전면 통일 |
| **P0-8** | **P0** | 확산 | VS 확산 카드에 서비스 URL 누락 + 긴 브랜드명 SVG 넘침 + 하단 고지 문구 잘림 위험 | 예 | `static/app.js` (`renderShareCardSvg`, `renderShareCardCanvasAndDownload`): 푸터를 2줄로 분리(1줄 출처·고지 전문, 2줄 서비스 짧은 URL), SVG 브랜드명에도 `measureCharUnits` 기반 폭 축소/줄임 적용해 Canvas와 일치시킴 |
| **P0-9** | **P0** | 완성도 | 라이브 LLM `503 UNAVAILABLE` 시 재시도 없이 즉시 에러 노출 | 예 | `app/llm.py` (`LLMClient._call_completions`, `_call_gemini_native`): `503/504` 일시 오류 시 1~1.5초 대기 후 1회 자동 재시도(총 타임아웃 상한 35초 내로 제한) + 선택적 `LLM_FALLBACK_MODEL` 지원 |
| **P0-10** | **P0** | 제출 필수 | Git 커밋 0건 · GitHub 공개 저장소 없음 · 시연 영상 최종본 없음 | 아니오 (운영·계정) | 로컬 첫 커밋 생성 후 GitHub 공개 저장소 푸시; 실제 라이브 화면 녹화+내레이션으로 시연 영상 60~90초 제작·공개 업로드 |
| **P1-1** | **P1** | 독창성·UX | 보드 결과에서 `AI 전략 코치`가 `미션 보드`보다 위에 위치해 진단서 인상 강화 | 예 | `static/index.html`: `#mission-board-section`(4-B) → `#cited-pages-section`(4-C)을 보드 헤더 직후 최상단에 배치하고, `#ai-coach-section`은 미션 보드 바로 아래(또는 헤더 우측 퀵 버튼 연동)로 재배치 |
| **P1-2** | **P1** | 독창성·데이터 | 라이브 모드에서 주간 승패 루프 체험 불가 + `GET /questions/{slug}/history` 미활용 | 예 | `app/adapter.py` (`get_question_history` 추가), `app/diagnosis.py` (`diagnose`에 상위 뺏긴 질문 1~3개의 지난 4주 실제 변화 요약 포함) → 라이브 1주 차에도 "지난 4주 실제 변화" 실측 증명 + 라이브용 "판정 예시 미리보기(명시적 시뮬레이션 배지)" 제공 여부 검토 |
| **P1-3** | **P1** | 설계·캐시 | 캐시 조회 전 IP 레이트리밋 선차감 + 비정규화 캐시 키 + LLM 실패 시 서버 일일 쿼터 미환불 | 예 | `app/server.py` (`_handle_llm_analyze`, `_handle_llm_asset`, `_handle_llm_source`): 캐시 키에 `report["me"]["id"]`/`report["rival"]["id"]` 사용, 캐시 히트 시 IP 카운트 미차감(또는 별도 완화된 분당 한도만 적용), LLM 호출 실패 시 `refund_server_daily()` 추가 |
| **P1-4** | **P1** | 설계·동시성 | `LiveAdapter._write_cache` 고정 `.json.tmp` 파일명 경쟁 상태 + 캐시 무한 증가 + 301 미처리 | 예 | `app/adapter.py` (`_write_cache`, `_request`): `tempfile.NamedTemporaryFile(dir=..., delete=False)`로 고유 임시 파일 생성 후 `os.replace`, 캐시 최대 파일 수 정리 추가, `301 redirected_to` 처리 |
| **P1-5** | **P1** | 설계·가드 | LLM 출력 URL 환각 미검증 + `analyze_source_with_llm`의 `fetched_page_title` 인젝션 노출·경계 탈출·전면 미검증 인용구 200 캐시 | 예 | `app/llm.py` (`detect_unverified_urls` 신설, `analyze_source_with_llm`): `page.title`을 untrusted 블록 내부로 이동하고 구분자 문자열 제거; 근거 팩/인용 페이지에 없는 URL 경고·제거; `hypotheses == []` 또는 인용구 3건 전부 미검증 시 캐시 저장 금지 및 오류/재시도 처리 |
| **P1-6** | **P1** | 설계·UX | LLM 우선순위 재조정이 미션 보드 실제 정렬에 미반영 + 연쇄 폴백 최대 120초 대기 | 예 | `static/app.js` (`renderMissionBoard`, `postJson`): LLM 분석 완료 시 `AI 우선순위순 정렬` 토글(기본 ON)로 4~5번 미션도 상단 노출; `postJson`에 `AbortController` 45초 타임아웃 적용; `app/llm.py` 연쇄 호출 전체 deadline 공유(최대 40초) |
| **P1-7** | **P1** | 완성도·UX | 이름 직접 입력 후 실행 버튼 비활성 + `AMBIGUOUS_ENTITY` 후보 선택 UI 미구현 + 1글자 검색 오안내 + 출처 해부 버튼 비활성 불일치 | 예 | `static/app.js` (`updateActionButtons`, `handleSearch`, `showError`, `renderCitedPages`): 입력값만 있어도 실행 가능(또는 300ms debounce 자동 검색), `AMBIGUOUS_ENTITY`의 `candidates` 클릭 버튼 렌더링, 1글자 입력 시 `"2글자 이상 입력"` 안내, LLM 미설정 시 `[AI 구조 해부]` 버튼도 비활성+사유 표기 통일 |
| **P1-8** | **P1** | 확산 | Open Graph / Twitter Card 메타태그·favicon 전무 + 모바일 Web Share API 미지원 | 예 | `static/index.html` (`<head>`에 `og:*`, `twitter:*`, `description`, SVG favicon 추가), `static/app.js` (`renderShareCardCanvasAndDownload`에 `navigator.canShare` / `navigator.share({ files })` 버튼 추가) |
| **P1-9** | **P1** | 문제·사용자 | 미등재 소상공인 브랜드 검색 실패 시 대안 흐름(카테고리 1위 비교·`region_id` 지역 검색) 미구현 | 예 | `app/server.py` (카테고리 목록/검색 프록시 추가), `static/app.js` (`renderCandidates` 빈 결과 시 업종 대표 브랜드 1클릭 비교 대안 버튼 제공) + 문서·영상에서 타깃을 "프랜차이즈 본사·중소 브랜드 1인 마케터 / 가맹점주"로 사례와 정합화 |
| **P1-10** | **P1** | 데이터·UX | 지역 데이터 없는 정상 카테고리에 `partial: ["regions"]` 오류 배너 노출 + 재진단 실패 시 기존 보드 삭제 | 예 | `app/diagnosis.py` (`diagnose`): `regions` 빈 배열을 오류성 `partial`에서 분리(`has_regional_data: false`로 구분); `static/app.js` (`runDiagnosis`): 실패 시 기존 보드 유지 + 인라인 재시도 버튼 제공 |
| **P1-11** | **P1** | 데이터 | 출처 역추적 `경쟁사만 인용`이 URL이 아닌 도메인 합계 기준임을 미명시 | 예 | `app/diagnosis.py:926-969`, `static/app.js:5127`: 배지·보조 문구를 `경쟁사만 인용된 도메인`으로 정확히 표기해 URL 단위 오해 방지 |
| **P1-12** | **P1** | UX·접근성 | 미션/초안/출처 상호작용 시 DOM 전체 재생성으로 키보드 포커스 소실 + ARIA Tabs 키보드 미구현 | 예 | `static/app.js` (`renderMissionBoard`, `renderCitedPages`, `bindEvents`): 상호작용 후 트리거 요소 `data-focus-id`로 포커스 복원, `evidenceTabs`에 `ArrowLeft`/`ArrowRight`/`Home`/`End` 키보드 핸들러 추가 |
| **P1-13** | **P1** | 확산·시연 | `video/DEV_DEMO_SCRIPT.md`에 `AI 구조 해부` 누락·mock 촬영 전제·503 재시도 노출 권장 + `DIFFUSION_DRAFT.md` 미게시 | 아니오 (콘텐츠·운영) | `DEV_DEMO_SCRIPT.md` 전면 개정(라이브 실데이터 최적 쌍, 첫 3초 결과 훅, `AI 구조 해부` 포함, 503 장면 금지, 내레이션 확보); GitHub/영상 URL 확정 후 소개 게시물 1~3건 게시 |
| **P2-1** | **P2** | 데이터 | VS 카드 수치의 4주 누적(`_4w`) 기준 미표기 및 출처 유형 표 브랜드별 분모 미표기 | 예 | `static/app.js` (`renderShareCardSvg`, `renderShareCardCanvasAndDownload`, `renderDetailEvidence`): VS 카드에 `최근 4주 누적` 표기, 출처 표에 `전체 N건 중` 분모 추가 |
| **P2-2** | **P2** | UX·접근성 | `prefers-reduced-motion` 미지원, 스킵 링크 부재, 검색 후보 ARIA listbox 미적용, 구 모델명 `gemini-2.5-flash` 잔존, CSS 데드 클래스 `.mission-asset-select` | 예 | `static/style.css` (`@media (prefers-reduced-motion: reduce)` 추가, `.mission-asset-select` 제거), `static/index.html` (스킵 링크 추가), `static/app.js:79` (`gemini-3.5-flash-lite`로 현행화) |
| **P2-3** | **P2** | UX·루프 | `localStorage` 단독 저장으로 기기 간/공유 시 미션 체크 상태 미유지 | 부분 | URL 해시/쿼리 또는 경량 JSON 내보내기·가져오기(또는 공유 링크에 선택 미션 ID 포함)로 최소한의 상태 전달 지원 (`static/app.js` `buildBattleShareUrl`, `init`) |
