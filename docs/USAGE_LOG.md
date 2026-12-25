# 실제 사용 기록 (Usage Log)

「뺏긴 질문 되찾기 — 이번 주 미션 보드」를 실제로 호출해 본 기록입니다.
성공만 골라 적지 않고, 실패한 호출도 그대로 남깁니다.

- 라이브 주소: https://genrank-production-74298654.up.railway.app/
- 데이터 모드: live (출처: GenRank.com), 측정 주간 시작일 2026-12-20
- LLM: Gemini (gemini-3.5-flash-lite) 연결 확인

## 2026-12-25 (KST)

| 시각 | 호출 | 결과 |
|---|---|---|
| 13:24 | `GET /api/status` | live, run_status completed, LLM configured |
| 13:25 | 진단 교촌치킨 vs BBQ (이름 그대로 입력) | **실패** — `NOT_FOUND`. 경쟁사는 이름이 아니라 slug(`bbq`)로 넣어야 함을 확인 |
| 13:25 | 진단 스타벅스 vs 메가커피 | 성공 — "안정적으로 불리고 있음" (카테고리 순위 스타벅스 1위, 메가커피 6위) |
| 13:25 | 진단 올리브영 vs 다이소 | 성공 — "특정 AI에서만 빠짐": 6개 AI 중 5곳 언급, Naver AI Tab에서만 0회 |
| 13:26 | 진단 교촌치킨 vs bbq (slug로 재시도) | 성공 — "같이 불리는데 밀림": 동시 언급 3위·21건, 카테고리 순위는 교촌 8위 vs BBQ 5위 |

## 실패 → 수정 → 성공 (2026-12-25)

- 실패: 경쟁사를 이름 `BBQ`로 입력하면 `NOT_FOUND`로 진단이 막혔다 (slug `bbq`만 성공).
- 수정: Neon(Antigravity 상위 모델)에 맡겨 `run_diagnosis_pipeline`에 이름→id/slug 자동 해석 폴백 추가. overview가 NOT_FOUND일 때만 검색으로 해석하고, 이름 정확 일치(대소문자·공백 정규화)를 우선하며, 모호하면 후보와 함께 `AMBIGUOUS_ENTITY` 에러를 반환한다. 해석 결과는 응답 `resolved_inputs`에 남긴다.
- 검증: 전체 테스트 86개 통과 (기존 79 + 신규 7: 대문자 이름, 한글 이름, 없는 이름, 모호한 이름, 해석 후 동일 브랜드 등).
- 재배포: `railway up` 소스 업로드로 라이브 반영.
- 성공 확인 (13:42 KST): 라이브에서 이름 그대로 `교촌치킨 vs BBQ` 진단 호출 성공 — `resolved_inputs.rival: BBQ → slug bbq (matched_by: name)`, 헤드라인 "같이 불리는데 밀림" (교촌 8위 vs BBQ 5위).

## AI 전략 코치 실호출 (2026-12-25)

- 1차 `POST /api/llm/analyze` 교촌치킨 vs BBQ: **실패** — HTTP 503, Gemini 모델 수요 급증(`UNAVAILABLE`). 앱은 가짜 결과를 만들지 않고 오류를 그대로 반환했다.
- 재시도: **성공** — HTTP 200, mode live, gemini-3.5-flash-lite. 핵심 요약("같이 불리는데 밀림", 교촌 8위 vs BBQ 5위), 원인 가설(근거 ID·반론 포함), 미션 우선순위 1건, 월~금 주간 계획, 리스크 2건 반환. 규칙 엔진 판정은 그대로 두고 LLM은 해석·계획만 맡는 구조 확인.
- 프론트엔드에도 AI 전략 코치 패널이 있어 버튼으로 같은 호출을 실행할 수 있다.

## 배운 점

- 이름 입력이 slug와 다르면 진단이 막힌다. 검색으로 고른 항목의 slug를 그대로 넘기는 흐름이 안전하다.
- 같은 "누락"이라도 유형이 갈린다: 잘 불리는 경우(스타벅스), 특정 AI만 사각지대인 경우(올리브영), 같이 불리지만 순위가 밀리는 경우(교촌치킨).

## 다음 기록 예정

- 주간 측정일이 바뀌면 같은 3쌍을 다시 진단해 변화 기록
- 개발 시연 영상에 이 기록 화면 포함

## 2026-12-25 적대적 검수 → 수정 → 재배포
- Neon 적대적 검수: P0 10건 / P1 13건 / P2 3건 (NEON_ADVERSARIAL_20261225.md)
- P0-1~9, P1-1~12 코드 수정 (Neon 위임), 회귀 테스트 35개 추가, 전체 121개 통과
- railway up 재배포, 라이브 /api/status mode=live + live_example_pairs 확인, 교촌치킨 vs BBQ 이름 입력 진단 성공 (8위 vs 5위)
- LLM 분석 실호출 성공 (gemini-3.5-flash-lite, video/live-llm.json)
- 시연 영상: VM 브라우저 차단으로 화면 녹화 실패(검은 화면) → 실데이터 기반 모션그래픽 최종본으로 전환
