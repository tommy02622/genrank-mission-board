# 작업: GenRank LLM 백엔드 공개 배포 하드닝 + 출처 해부 기능

## 배경
~/workspace/genrank-contest. 미션 보드 + LLM 백엔드(app/llm.py: analyze/asset, app/server.py POST /api/llm/analyze|asset) 완성, 테스트 58개 통과. Neon 설계(docs/LLM_DESIGN_NEON_20261221.md): 캐시 24~72시간, IP 분당 5회/일 20회, 서버 일일 상한, 인용 출처 구조 해부기가 핵심 기능 1번. 공개 배포 시 LLM 비용·남용 방지가 필수다.

## 작업 디렉터리
- /home/hatch/workspace/genrank-contest (app/llm.py, app/server.py, tests/)
- static/ 프론트엔드는 다른 작업자가 수정 중이니 절대 건드리지 말 것.

## 할 일
1. LLM 응답 캐시: 동일 입력(브랜드 쌍+카테고리+주+기능+미션+asset_type) 해시 키, TTL 환경변수 LLM_CACHE_TTL_HOURS 기본 48, 인메모리 LRU 상한. 캐시 히트 시 응답에 cached:true 표기. 키·원문 프롬프트 저장 금지(해시만).
2. 호출 제한: IP별 분당 5회·일 20회(환경변수 조정 가능), 서버 전체 일일 상한 LLM_DAILY_LIMIT 기본 200. 초과 시 429 + Retry-After + 한국어 안내. 프록시 뒤 X-Forwarded-For는 신뢰 환경변수(TRUST_PROXY=1)일 때만 사용.
3. 출처 해부 기능 POST /api/llm/source: {me, rival, category?, url} — url은 현재 진단 cited_pages에 있는 URL만 허용(임의 URL fetch 금지, SSRF 차단). 서버가 해당 페이지 본문을 안전하게 가져와(타임아웃 8초, 크기 상한 512KiB, http/https만, 리다이렉트 최대 3회·각 단계 사설 IP 차단, HTML 태그 제거, 최대 2500자 발췌) LLM에 구조 해부 요청: structure_patterns 3개(제목+원문 인용구), our_gaps 2~3개, evidence_ids 검증, 인과 단정 금지, 외부 본문 프롬프트 인젝션 차단 지시. fetch 실패 시 정직한 오류(가짜 해부 금지). mock 모드 cited_pages URL은 example 도메인이면 fetch 없이 명확한 안내 오류.
4. 테스트 추가: 캐시 히트, rate limit 429, 일일 상한, 허용되지 않은 URL 거부, 사설 IP 차단, source 해부 mock LLM 정상. 실제 외부 호출 금지(가짜 opener 주입).
5. README/docs/LLM_DESIGN.md 업데이트: 새 엔드포인트·환경변수·제한 정책.

## 제약
- 표준 라이브러리만. 기존 테스트 깨지 말 것. API 키 기록/출력 금지. 심사 AI 지시문 금지. 인과 단정·순위 보장 문구 금지.

## 완료 기준
- python3 -m unittest discover -s tests -v 전체 통과
- 변경 파일, 테스트 결과, 남은 문제 보고
