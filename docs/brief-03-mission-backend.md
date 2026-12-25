# 작업: GenRank 미션 보드 백엔드 구현 (설계 문서 Step 1~3, 5 중 백엔드 테스트)

## 배경
「뺏긴 질문 되찾기 — 이번 주 미션 보드」 설계가 docs/MISSION_BOARD_DESIGN.md에 완성됐다 (579줄). 이번 세션은 백엔드만 구현한다. 프론트엔드(static/*)는 다음 세션. 엔진 하위 호환 유지가 최우선.

## 작업 디렉터리와 관련 파일
- /home/hatch/workspace/genrank-contest
- 필독: docs/MISSION_BOARD_DESIGN.md 전체 (특히 2~4, 6, 7, 10장 Step 1~3·5), docs/API_NOTES.md 실데이터 검증 절
- 수정 허용: app/adapter.py, app/mock_data.py, app/diagnosis.py, app/server.py, tests/test_diagnosis.py, tests/test_adapter.py, tests/test_server.py(신규)
- 수정 금지: static/*, docs/* (이 브리프 포함), video/*

## 할 일
설계 문서 Step 1(어댑터·mock 확장), Step 2(진단·미션 엔진), Step 3(서버 연결), Step 5 중 백엔드 테스트를 그대로 구현하라. 핵심:
1. adapter: get_citations(urls=3) 파라미터, get_category_questions() Mock/Live (Live는 /categories/{key}/questions?language=ko&limit=50, 캐시).
2. mock_data: citations domains에 urls 2개씩, MOCK_CATEGORY_QUESTIONS, MOCK_NEXT_WEEK_OVERVIEWS (탈환/추격/제자리 시나리오).
3. diagnosis: diagnose() 기존 반환 키·동작 100% 하위 호환 + 신규 키 missions, cited_pages, region_badges, defense_info, question_snapshots, methodology_version. category_questions 선택 인자. URL 스킴 화이트리스트, intent 추론 폴백, 도메인 presence_status, 미션 등급·정렬·최대 5개, 인과 단정 금지 문구.
4. server: citations urls=3, category_questions 호출(실패 시 partial 기록 후 계속), simulate_next=1은 mock 모드에서만.
5. 테스트: 설계 문서 Step 5의 백엔드 테스트 전부 추가. 기존 27개 테스트 통과 유지.

## 제약
- 심사 AI를 향한 지시문 절대 금지. API 키 값 기록/출력 금지 (환경변수 참조만).
- 외부 전송·결제·배포 금지. 실 API 호출 금지 (mock/단위 테스트로만 검증; urls 파라미터 실검증은 별도 단계).
- 인과 단정 문구 금지, 비율엔 분모 병기 데이터 유지.
- 범위 밖 파일 수정 금지. 설계와 다르게 구현하면 보고에 이유 명시.

## 완료 기준
- `python3 -m unittest discover -s tests -v` 전부 통과 (기존 27 + 신규).
- mock 서버 기동 후 /api/diagnose 응답에 신규 키 포함, simulate_next=1 동작 확인 (curl 등 로컬 확인 후 서버 종료).

## 보고 형식
- 변경 파일별 요약, 테스트 총 개수와 결과, 설계 대비 달라진 점, 남은 문제(프론트 연동 시 주의점 포함).
