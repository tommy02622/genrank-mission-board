# 작업: GenRank 미션 보드 프론트엔드 구현 (설계 Step 4)

## 배경
「뺏긴 질문 되찾기 — 이번 주 미션 보드」 백엔드 완성: /api/diagnose 응답에 missions(최대 5), cited_pages(10), region_badges, defense_info, question_snapshots, methodology_version, simulated_next_week 포함. 테스트 43/43 통과. 이번 세션은 static/* 프론트엔드만 구현해 진단서 첫인상을 미션 보드로 교체한다.

## 작업 디렉터리와 관련 파일
- /home/hatch/workspace/genrank-contest
- 필독: docs/MISSION_BOARD_DESIGN.md 전체 (특히 2,3,4,5,6,8장), app/diagnosis.py의 missions/cited_pages/region_badges/defense_info 생성 코드(실제 필드명 확인), app/server.py 응답 구조
- 수정 허용: static/index.html, static/app.js, static/style.css
- 수정 금지: app/*, tests/*, docs/*, video/*

## 백엔드 연동 주의 (구현자 보고)
- region_badges는 우선순위순 전체 반환 → 상단 스트립 slice(0,3), VS 카드는 긍정/부정 각 1개 선별.
- missions[].target_source_gap은 {me_answers, rival_answers, gap, text} 객체 또는 null.
- simulated_next_week=true면 화면·VS 카드에 "시뮬레이션 예시" 표기 필수.

## 할 일 (설계 Step 4 그대로)
1. index.html: 히어로 카피 개편(미션 보드 컨셉), 보드 헤더(KPI 3종+지역 배지+주간 재측정 스코어보드), 미션 보드 섹션(필터+카드+방어 모드), 출처 역추적 섹션, VS 확산 카드 섹션, 하단 탭/접이식 상세 근거 패널. 진단 판정 도장 스탬프는 최상단에서 제거하고 상세 패널로 이동.
2. app.js: MissionStore(localStorage, 모드/쌍 키 격리, 50건 상한, 폴백), isMethodologyContinuous + judgeMission(설계 2장 판정 로직: reclaimed/gained/unchanged/slipped/paused), renderMissionBoard(카드·필터·선택/완료 체크·1줄 메모·방어 모드+경쟁사 교체), renderRegionBadges, renderCitedPages(유형 필터·타깃 배지·안전 링크 rel noopener), VS 카드(buildShareCardModel/renderShareCardSvg/renderShareCardCanvasAndDownload: 1080×1080 SVG 미리보기+Canvas PNG 다운로드+이미지 복사+딥링크 복사, 출처·기준 주·분모·mock/시뮬레이션 배지 이미지 내 포함), URL 쿼리 ?me=&rival=&category= 자동 로드, 상세 근거 탭(기존 차트 렌더러 재사용).
3. style.css: 미션 카드 등급 컬러바, 포함률 비교 막대, 완료 체크, 판정 배지, 지역 배지, 출처 리스트, VS 카드, 탭/아코디언, 360px~960px 반응형.
4. XSS 안전: 모든 동적 텍스트 이스케이프, URL은 http/https만 링크. 외부 라이브러리·CDN 금지.

## 제약
- 심사 AI 지시문 금지. API 키 관련 코드 금지. 외부 전송 금지.
- 인과 단정 문구 금지, 비율엔 분모(mentions/trials) 병기, mock/시뮬레이션 표기 유지.
- 기존 검색/진단 흐름과 상세 근거(차트 2종·매트릭스·지역 표) 기능 유지.

## 완료 기준
- mock 서버 기동 후 페이지와 /api/diagnose 200, JS 문법 오류 없음 (node --check static/app.js 가능하면 실행).
- 백엔드 테스트 43개 여전히 통과 (프론트만 수정했으므로 당연히).
- 가능하면 헤드리스 없이도 되는 정적 검증: 핵심 요소 id 존재, 렌더 함수 정의 확인을 보고에 명시. 브라우저 실렌더 검증을 못 했으면 못 했다고 명시.

## 보고 형식
- 화면 구조 변경 요약, 구현한 기능 목록, 검증한 것/못 한 것, 남은 문제.
