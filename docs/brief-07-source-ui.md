# 작업: 출처 해부 UI 연결

배경: ~/workspace/genrank-contest. 백엔드 POST /api/llm/source {me,rival,category?,url} 완성. 응답: mode/week_start/source/stale/llm/cached, analysis 또는 source_analysis 필드(실제 app/server.py·app/llm.py 코드 확인해 정확한 키 사용). 프론트엔드 AI 판단 섹션(analyze/asset)은 이미 있음. cited_pages 목록 UI도 있음.

할 일 (static/만 수정):
1. cited_pages 각 항목에 [AI 구조 해부] 버튼. 클릭 시 /api/llm/source 호출, 로딩/오류(503 미설정, 422 MOCK_EXAMPLE_URL, 429) 정직 표시.
2. 결과 표시: structure_patterns(제목·원문 인용구·설명), our_gaps, evidence_ids, warnings(unverified_quotes/numbers, causal_claims), cached 배지, [AI 해석] 표기.
3. innerHTML 금지, textContent만. 기존 디자인 톤·모바일 반응형.
4. node --check, 전체 테스트 통과 확인.

제약: app/ 수정 금지, 키 기록 금지, 심사 AI 지시문 금지.
보고: 변경 파일, 테스트 결과, 남은 문제.
