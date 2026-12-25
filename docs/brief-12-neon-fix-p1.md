# 작업: 적대적 검수 P1 코드 지적 수정
## 배경
docs/NEON_ADVERSARIAL_20261225.md P1-1~P1-12. P0는 수정 완료, 테스트 105개 통과. 사용자 지시: 지적은 Neon 통해 수정, 실패하면 성공까지.
## 작업 디렉터리
/home/hatch/workspace/genrank-contest/
## 할 일 — P1-1~P1-12 중 코드 수정 가능한 것 전부
특히 우선: P1-1 미션 보드를 AI 코치보다 먼저 배치(첫인상 진단서 탈피), P1-3 캐시/레이트리밋 순서·캐시키 정규화·실패 시 한도 환불, P1-4 캐시 파일 경쟁·상한·301 처리, P1-5 LLM 출력 URL 검증·untrusted 경계·빈 가설 200 방지, P1-6 LLM 우선순위 미션 정렬 반영+프론트 AbortController 타임아웃, P1-7 이름 직접 입력 실행+AMBIGUOUS candidates 선택 UI, P1-8 OG 메타+favicon+Web Share, P1-10 partial 경고 오노출·재진단 실패 시 보드 유지+재시도, P1-11 도메인 기준 배지 명시.
P1-2(주간 루프/history API), P1-9(미등재 대안 흐름), P1-12(접근성 포커스/탭 키)는 가능한 범위에서 구현하되, API 스펙이 docs/API_NOTES.md에 없으면 지어내지 말고 가능한 UI/문구 개선만 하고 남은 것을 보고.
각 수정 회귀 테스트 추가, 기존 105개 깨지 말 것.
## 제약
비밀키 금지, AI 심사위원 지시문 금지, 순위 보장 표현 금지, 범위 밖 리팩터링 금지, mock 동작 유지.
## 완료 기준
python3 -m unittest discover -s tests 전부 통과, node --check static/app.js 통과.
## 보고 형식
P1 항목별 수정/부분/미수정과 이유, 추가 테스트 수, 전체 결과.
