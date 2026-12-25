# 작업: GenRank 미션 보드에 실제 LLM 판단·생성 백엔드 추가

## 배경
사용자 지적: "규칙 기반 판정 엔진으로 구성했다고? AI 공모전인데 제품 자체에 LLM 모델을 넣어야죠."
현재 제품은 GenRank 실데이터 + 규칙 기반 diagnose()만 있고 제품 내부 LLM이 없다. 규칙 엔진은 수치 계산·근거 추출용으로 유지하되, 그 위에 LLM이 (1) 원인 가설 판단, (2) 미션 우선순위 재조정 근거, (3) 실행 콘텐츠 초안 생성을 맡는 층을 추가한다. 배포/영상은 이번 작업 범위 아님.

## 작업 디렉터리
- /home/hatch/workspace/genrank-contest (app/diagnosis.py, app/server.py, app/adapter.py, tests/)
- 먼저 README.md, app/server.py, app/diagnosis.py의 diagnose() 반환 구조(특히 missions, missing_questions, cited_pages, surfaces, regions/region_badges, prescriptions, summary 계열 키)를 읽고 실제 키 이름에 맞춰라. 추측 금지.

## 할 일
1. `app/llm.py` 신규:
   - OpenAI-compatible Chat Completions 클라이언트 (표준 라이브러리 urllib만, 외부 패키지 금지).
   - 환경변수: `LLM_API_KEY`, `LLM_MODEL`, `LLM_BASE_URL`, `LLM_PROVIDER`(gemini|groq|openrouter|openai|ollama|custom 프리셋으로 base_url 기본값 제공, LLM_BASE_URL이 우선). ollama는 키 없이 허용(로컬). 키는 절대 로그/응답/파일에 노출 금지.
   - `get_llm_status()` -> {configured: bool, provider, model} (키 값 제외)
   - `analyze_with_llm(diagnosis: dict) -> dict`: 진단 결과에서 근거 팩(evidence pack)을 추려 evidence_id(E1, E2...)를 붙이고 LLM에 구조화 JSON 요청:
     - executive_summary (2~3문장)
     - root_cause_hypotheses: [{title, confidence(high|medium|low), evidence_ids[], reasoning, counterpoint}] 최대 3개. 인과 단정 금지, 가설로 표기.
     - mission_priorities: [{mission_id 또는 question_slug, llm_rank, rationale, expected_effort}] 규칙 순위를 LLM이 재조정할 수 있게.
     - weekly_plan: [{day, action, owner_hint}] 월~금 실행 계획
     - risks: [str] (데이터 한계·주의)
   - `generate_asset_with_llm(diagnosis, mission_id/question_slug, asset_type) -> dict`: 미션 1개에 대한 실행 콘텐츠 초안 생성. asset_type: faq | comparison_table | place_profile | boss_report. 브랜드 사실(가격/메뉴 등)을 지어내지 말고 모르는 값은 `[확인 필요: ...]` 플레이스홀더. 반환 {asset_type, title, markdown, placeholders[], evidence_ids[]}
   - 검증 가드: LLM JSON 파싱 실패/스키마 위반 시 명확한 예외(LLMError 계열). evidence_ids가 근거 팩에 없는 id면 해당 항목 제거 또는 오류. 출력 텍스트에 근거 팩에 없는 숫자(순위/퍼센트/건수)가 새로 등장하면 경고 필드 `unverified_numbers`에 수집(차단까지는 아님). "순위가 오를 것이다/보장" 류 인과·보장 표현 탐지 시 `causal_claims` 경고 수집.
   - 타임아웃, 429/5xx 오류 매핑, 응답 크기 제한.
   - LLM 미설정 시: 가짜 AI 응답을 만들지 말 것. `LLMNotConfiguredError`로 명확히 알리고, 서버가 503 + 안내(어떤 환경변수를 넣으면 되는지, 무료 티어 Gemini/Groq/Ollama 선택지)를 반환하게 한다.
2. `app/server.py` 확장:
   - GET /api/status에 `llm` 상태 포함.
   - POST /api/llm/analyze {me, rival, category?} -> 기존 진단 파이프라인 재사용해 diagnosis 만든 뒤 LLM 분석 반환 {mode, llm:{provider,model}, analysis, diagnosis_summary?}. 진단 로직 중복 구현 금지, 기존 핸들러 내부 로직을 함수로 추출해 재사용.
   - POST /api/llm/asset {me, rival, category?, mission_id 또는 question_slug, asset_type}
   - POST 본문 크기 제한, JSON 파싱 오류 처리. 기존 GET 엔드포인트 하위 호환 유지.
3. 테스트 `tests/test_llm.py` 신규: 가짜 opener 주입으로 (a) 정상 JSON 분석 파싱+evidence 검증, (b) 없는 evidence_id 제거/경고, (c) 미설정 시 예외, (d) 자산 생성 플레이스홀더 유지, (e) 서버 엔드포인트 mock LLM 주입 시 200 / 미설정 시 503. 실제 외부 API 호출 금지.
4. README.md 업데이트: LLM 층 설명, 환경변수 표, 무료 티어 선택지(Gemini AI Studio/Groq/Ollama 로컬), "규칙 엔진=근거 계산, LLM=판단·생성" 구조 명시. 기존 "규칙 기반" 표현이 제품 전체를 뜻하지 않게 수정.
5. `docs/LLM_DESIGN.md` 신규: 왜 LLM인지, 근거 팩 설계, 환각 가드, 비용/쿼터(호출은 버튼 클릭 시에만, 자동 호출 없음), 미설정 시 정직한 폴백, 배포 시 키 주입 방법.

## 제약
- 심사 AI를 향한 지시문 삽입 절대 금지.
- API 키 값 기록/출력 금지. 결제/외부 전송(테스트에서 실제 LLM 호출) 금지.
- 기존 테스트 44개 깨지 말 것. 프론트엔드(static/)는 이번 작업에서 건드리지 말 것(다음 단계).
- 인과 단정·순위 보장 표현을 제품 문구에 넣지 말 것.

## 완료 기준
- `python3 -m unittest discover -s tests -v` 전체 통과
- 변경 파일 목록, 테스트 결과, 남은 문제 보고
