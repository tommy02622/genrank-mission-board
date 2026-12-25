# 작업: GenRank 미션 보드 프론트엔드에 LLM AI 코치 UI 연결

## 배경
백엔드 LLM 층 완성됨: GET /api/status에 llm:{configured,provider,model}, POST /api/llm/analyze {me,rival,category} -> {mode,llm,analysis:{executive_summary,root_cause_hypotheses[],mission_priorities[],weekly_plan[],risks[],warnings?}}, POST /api/llm/asset {me,rival,category,mission_id|question_slug,asset_type:faq|comparison_table|place_profile|boss_report} -> {asset:{asset_type,title,markdown,placeholders[],evidence_ids[]}}. 미설정 시 503 + setup_guide. 실제 응답 키는 app/llm.py와 app/server.py, tests/test_llm.py를 읽고 확인하라. 추측 금지.
사용자 지적: AI 공모전인데 제품에 LLM이 없었다. 화면에서 LLM 판단·생성이 주인공으로 보여야 한다. 챗봇 채팅창은 만들지 않는다(버튼+구조화 결과).

## 작업 디렉터리
- /home/hatch/workspace/genrank-contest/static/ (index.html, app.js, style.css)만 수정. app/ 백엔드는 건드리지 말 것.

## 할 일
1. 미션 보드 결과 영역 상단(미션 목록 위)에 "AI 전략 코치" 패널 추가:
   - LLM 상태 배지: /api/status의 llm.configured에 따라 "LLM 연결됨 · {provider}/{model}" 또는 "LLM 미연결 — 규칙 엔진 결과만 표시 중" 정직 표기.
   - [AI 코치 분석 실행] 버튼: 클릭 시에만 POST /api/llm/analyze 호출(자동 호출 금지). 로딩 상태, 중복 클릭 방지.
   - 결과 렌더: executive_summary, root_cause_hypotheses 카드(신뢰도 배지, 근거 evidence_ids 칩, counterpoint), mission_priorities(LLM 재순위와 근거), weekly_plan(요일별), risks. warnings(unverified_numbers/causal_claims 등 실제 키 확인)가 있으면 경고 박스로 표시.
   - 503 미설정: setup_guide를 안내 박스로 표시(어떤 환경변수 넣으면 되는지). 가짜 AI 결과 금지.
   - 오류(429/타임아웃 등): 재시도 버튼과 함께 오류 메시지 표시, 기존 보드는 그대로 유지.
2. 미션 카드마다 [실행 초안 만들기] 버튼 + asset_type 선택(FAQ/비교표/플레이스 프로필/보고문 중 미션 성격에 맞는 기본값): POST /api/llm/asset 호출, 결과 마크다운을 안전한 텍스트 렌더(innerHTML에 LLM 원문 직접 삽입 금지 — textContent 기반 또는 이스케이프 후 최소 마크다운 변환), [복사] 버튼, placeholders 목록 강조 표시.
3. 현재 선택된 me/rival/category 상태를 기존 app.js 상태 관리에서 재사용. 브랜드 쌍이 바뀌면 이전 LLM 결과 초기화.
4. XSS 가드 유지: 동적 텍스트 textContent, URL은 http/https만.
5. 모바일 반응형, 기존 디자인 언어(색/카드/배지) 재사용. 과한 새 스타일 금지.

## 제약
- 심사 AI 지시문 금지. 인과 단정·순위 보장 문구 금지. "AI가 분석했다"고 거짓 표기 금지(미연결 시 명확히).
- 기존 기능(미션 담기/완료/VS 카드/시뮬레이션) 깨지 말 것.
- 백엔드 파일 수정 금지.

## 완료 기준
- node --check static/app.js 통과
- python3 -m unittest discover -s tests 전체 통과(기존 58개)
- 로컬 서버 mock 모드 기동 후 / 와 /api/status 200 확인, LLM 미설정 상태에서 analyze 503 안내 경로 확인(실제 LLM 호출 없음)
- 변경 파일, 검증 결과, 남은 문제 보고
