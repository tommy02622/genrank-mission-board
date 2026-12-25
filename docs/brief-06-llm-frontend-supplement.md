# 보충 지시: brief-06-llm-frontend.md와 함께 읽을 것 (충돌 시 이 보충이 우선)

## 실제 API 계약 (app/server.py, app/llm.py 읽어 재확인)
- `GET /api/status` → `{mode, week_start, source, stale, llm:{configured, provider, model}, example_pair?}`
- `POST /api/llm/analyze` body `{me, rival, category?, simulate_next?}` → `{mode, week_start, source, stale, llm:{provider,model}, analysis, diagnosis_summary}`
  - `analysis`: `executive_summary`, `root_cause_hypotheses`[{title, confidence:high|medium|low, evidence_ids[], reasoning, counterpoint}], `mission_priorities`[{mission_id, question_slug, llm_rank, rationale, expected_effort}], `weekly_plan`[{day, action, owner_hint}], `risks`[], `evidence_pack`[{id, category, summary}], `warnings`{dropped_evidence_ids[], dropped_hypotheses_count, unverified_numbers[], causal_claims[]}, `llm`{provider,model}
- `POST /api/llm/asset` body `{me, rival, category?, mission_id 또는 question_slug, asset_type, simulate_next?}` → `{..., llm, asset, diagnosis_summary}`
  - `asset`: `asset_type, mission_id, question_slug, title, markdown, placeholders[], evidence_ids[], warnings{dropped_evidence_ids, unverified_numbers, causal_claims}, evidence_pack, llm`
  - asset_type: `faq`(FAQ) / `comparison_table`(비교 기준표) / `place_profile`(플레이스 소개문) / `boss_report`(회의 보고서)
- 오류: `{error, code, ...}`. 미설정 503 `LLM_NOT_CONFIGURED` + `setup_guide`{env_vars:[{name,description}], free_options:[{provider,name,example_env}]}. 429 시 `retry_after` 가능. 응답에 `cached:true`가 올 수도 있으니 있으면 "캐시된 AI 결과" 배지로 표시(없으면 무시).
- 요청 컨텍스트: `state.lastReportPayload.diagnosis`의 `me.id`, `rival.id`, `category.key`, `missions[]`(id, question_slug, question_text, action_title), payload `simulated_next_week` → body `simulate_next`로 전달.

## 추가/강화 요구
1. **구분 표기**: AI 패널은 [AI 해석·초안], 기존 미션 보드 수치는 [GenRank 실측]임을 화면에서 대비되게 표기. AI 패널 헤더에 "수치는 GenRank 실측, 아래는 AI 해석·초안입니다. 가설이며 인과 단정이 아닙니다" 류 한 줄.
2. **innerHTML 전면 금지** (brief 본문의 "이스케이프 후 변환"보다 엄격): innerHTML/insertAdjacentHTML/outerHTML/document.write 사용 금지. LLM 출력은 신뢰 불가 입력. 마크다운은 textContent 기반 최소 렌더러(제목/목록/표/굵게)를 직접 만들거나 `<pre>` 원문+하이라이트. 깨지는 렌더러보다 안전한 표시 우선, 단 표(comparison_table)는 실제 table로 만들면 좋다.
3. **근거 ID 칩**: evidence_ids 칩에 evidence_pack의 해당 summary를 title 속성 또는 펼침으로 연결.
4. **신뢰도**: high=높음/medium=중간/low=낮음 텍스트 라벨+색상 병기. counterpoint는 "반론·다른 설명" 라벨로 구분.
5. **mission_priorities**: 미션 제목을 현재 missions에서 찾아 표시, 규칙 순위(현재 missions 배열 순서) 대비 변동(▲▼—) 표시 가능하면 표시, expected_effort 표시.
6. **warnings 정직 노출**: unverified_numbers("근거에서 확인되지 않은 수치"), causal_claims("인과·보장 표현 감지"), dropped_*("근거 없는 항목 제외")를 경고 박스로. 숨기지 말 것.
7. **초안**: placeholders 목록 + 본문 내 `[확인 필요: ...]` 하이라이트, 복사 버튼(자체 피드백, share 피드백과 분리), "[AI 초안] 사실 확인 후 사용" 문구, evidence_ids 칩, warnings 박스, 모델 표기. asset_type 선택은 칩/라디오 그룹으로 키보드 접근 가능하게. 미션 카드 버튼 클릭 시 자동 호출 없이 패널로 스크롤+미션/타입 preselect 후 사용자가 생성 버튼을 누르게 하거나, 카드에서 바로 생성까지 이어지게 하되 중복 호출 방지. 판단해 최고 퀄리티로.
8. **미설정 상태**: 패널은 보이되 버튼 비활성+이유 표시, 환경변수 안내(LLM_PROVIDER/LLM_API_KEY/LLM_MODEL 또는 Ollama). 키 입력 UI 금지. 가짜 결과 금지.
9. **초기화**: 새 진단/브랜드 쌍 변경 시 이전 AI 결과·초안 초기화.
10. **접근성**: aria-live 로딩/결과/오류, 결과 렌더 후 포커스 이동, disabled 명확.
11. localStorage에 LLM 결과 저장 금지. 외부 CDN/폰트/이미지 금지. 기존 미션 담기/완료/VS 카드/시뮬레이션 기능 유지.

## 추가 완료 기준
- `grep -n "innerHTML\|insertAdjacentHTML\|document.write\|outerHTML" static/app.js` 결과 없음.
- app/, tests/ 수정 금지 (다른 작업자가 백엔드 하드닝 중일 수 있음 — 건드리지 말 것).
