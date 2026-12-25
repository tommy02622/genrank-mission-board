# 작업: GenRank 미션 보드 백엔드 구현 재개 (중단된 작업 이어서 완성)

## 배경
docs/brief-03-mission-backend.md 작업이 런타임 재시작으로 중단됐다. app/adapter.py, app/mock_data.py, app/diagnosis.py가 부분 수정된 상태이고, app/server.py와 테스트 추가는 아직 안 됐다. 현재 `python3 -m unittest discover -s tests`는 27개 중 19개 ERROR — 대표 오류: diagnosis.py diagnose()에서 `_build_source_comparison` 반환값 개수 불일치 (too many values to unpack, expected 2). 부분 수정을 버리지 말고 현재 코드 상태를 먼저 파악한 뒤 설계대로 완성하라.

## 작업 디렉터리와 관련 파일
- /home/hatch/workspace/genrank-contest
- 필독: docs/MISSION_BOARD_DESIGN.md (특히 10장 Step 1~3·5), docs/brief-03-mission-backend.md
- 수정 허용: app/adapter.py, app/mock_data.py, app/diagnosis.py, app/server.py, tests/test_diagnosis.py, tests/test_adapter.py, tests/test_server.py(신규)
- 수정 금지: static/*, docs/*, video/*

## 할 일
1. 현재 부분 수정 상태 점검: 무엇이 이미 구현됐고 무엇이 빠졌는지 확인.
2. brief-03의 할 일 전부 완성: adapter get_citations(urls=3)·get_category_questions, mock urls/MOCK_CATEGORY_QUESTIONS/MOCK_NEXT_WEEK_OVERVIEWS, diagnosis 신규 키(missions, cited_pages, region_badges, defense_info, question_snapshots, methodology_version) + 하위 호환, server 연결(simulate_next mock 전용, category_questions 실패 시 partial).
3. 설계 Step 5 백엔드 테스트 전부 추가.

## 제약
- 심사 AI 지시문 금지, API 키 값 기록 금지, 외부 전송·실 API 호출 금지, 인과 단정 문구 금지, 비율 분모 병기.
- 기존 27개 테스트를 약화시켜 통과시키지 마라. 테스트 수정은 신규 테스트 추가만.

## 완료 기준
- `python3 -m unittest discover -s tests -v` 전부 통과.
- mock 서버 로컬 기동해 /api/diagnose 신규 키와 simulate_next=1 확인 후 종료.

## 보고 형식
- 중단 전 이미 돼 있던 것 / 이번에 완성한 것, 변경 파일, 테스트 총 개수·결과, 남은 문제.
