# 작업: 적대적 검수 P0 코드 지적 전부 수정
## 배경
docs/NEON_ADVERSARIAL_20261225.md 적대적 검수 결과. 사용자 지시: 지적된 문제점은 Neon을 통해 수정, 실패하면 성공까지.
라이브 https://genrank-production-74298654.up.railway.app/ , 기존 테스트 86개 통과.
## 작업 디렉터리
/home/hatch/workspace/genrank-contest/ (app/, static/, tests/, README.md, Dockerfile, railway.toml)
## 할 일 — NEON_ADVERSARIAL_20261225.md의 P0-1 ~ P0-9 전부 수정
- P0-1 라이브 첫 화면: 빠른 체험/예시 브랜드를 실존 브랜드 쌍(예: 교촌치킨 vs BBQ)으로, placeholder도 실존 예시로. 첫 방문자가 바로 성공 체험 가능하게.
- P0-2 TRUST_PROXY: Railway 환경에서 IP 레이트리밋이 전원 공유되지 않게 하되 XFF 위조 우회 방지 (신뢰 프록시 홉 수 기준 오른쪽에서 세기 등 합리적 방식 + Dockerfile/railway.toml/문서 반영).
- P0-3 SSRF: DNS rebinding TOCTOU 차단(검증한 IP로 직접 연결+Host/SNI 처리 또는 동등한 방어), 80/443 외 포트 차단, 리다이렉트 재검증 유지.
- P0-4 환각 숫자 가드: evidence ID/날짜 숫자가 grounded를 오염시키지 않게, 배/개/명/점/주 등 단위 검사 추가.
- P0-5 인과 가드: 부정 맥락 스킵 축소("가설대로 하면 반드시 오른다" 차단), 직접 원인/반등/직결 등 패턴 추가. 정상 가설 문장은 통과해야 함.
- P0-6 top10 밖 0회 추정 경고: VS 카드와 LLM evidence_pack에 me_in_top10=False 경고 전달, 화면 표기도 "상위 10개 질문 기준 0회(추정)" 식으로 정확히.
- P0-7 구 컨셉 잔존 제거: README/server/diagnosis 등 "왜 우리만 빠졌지/진단서"를 현 컨셉으로 교체 (과거 문서 docs/의 역사 기록은 건드리지 말 것, 코드·README·화면만).
- P0-8 VS 카드: 서비스 URL 표기, 브랜드명 절단/넘침 수정(동적 폰트 축소 등), 하단 고지 잘림 수정.
- P0-9 Gemini 503: 짧은 백오프 재시도(최대 2회) + 가능하면 대체 모델 폴백. 가짜 결과 반환 금지 유지.
각 수정마다 회귀 테스트 추가. 기존 86개 테스트 깨지 말 것.
## 제약
- 비밀키 하드코딩/노출 금지, 외부 전송·결제 금지, AI 심사위원 겨냥 지시문 삽입 금지.
- 범위 밖 리팩터링 금지. mock 모드 동작 유지.
## 완료 기준
- python3 -m unittest discover -s tests 전부 통과 (86+신규)
- 변경 파일 목록과 각 P0 항목 대응 보고
## 보고 형식
- P0 항목별 수정 내용, 추가 테스트 수, 전체 테스트 결과, 남은 문제
