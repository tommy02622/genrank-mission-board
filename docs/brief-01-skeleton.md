# 작업: GenRank 공모전 프로토타입 뼈대 (서버+어댑터+진단엔진+테스트+기본 화면)

## 배경
GenRank.com 개발·영상 공모전 2027 개발 트랙 출품작 「왜 우리만 빠졌지? — AI 추천 누락 진단서」.
프랜차이즈·중소 브랜드 1인 마케팅 담당자가 자기 브랜드와 경쟁사를 넣으면, GenRank API 데이터로
누락 유형 판정 + 근거(순위변화/AI서비스별 차이/지역/출처) + 이번 주 처방을 한 장으로 받는 서비스.
API 키가 아직 없어 mock 데이터로 동작하고, 환경변수 GENRANK_API_KEY를 넣으면 실데이터로 전환되는 구조가 핵심.
상세: /home/hatch/workspace/genrank-contest/docs/API_NOTES.md 와 docs/CONCEPT.md 를 먼저 읽을 것.

## 작업 디렉터리와 관련 파일
- 작업 디렉터리: /home/hatch/workspace/genrank-contest/
- docs/ 아래 문서는 읽기만 하고 수정하지 말 것.
- 만들 것: app/__init__.py, app/adapter.py, app/mock_data.py, app/diagnosis.py, app/server.py,
  static/index.html, static/app.js, static/style.css, tests/test_diagnosis.py, tests/test_adapter.py,
  README.md, .gitignore

## 할 일
1. app/mock_data.py: 가상 브랜드 2개(예: 햇살치킨 vs 달빛치킨, 카테고리 외식 프랜차이즈)의
   GenRank API 응답 형태 그대로의 mock 데이터. 실존 브랜드 이름 사용 금지, 숫자는 예시임이 드러나게.
   필요한 형태: entities/search 결과, entities/{id}/overview, categories/{key}/matrix(pin 2개),
   categories/{key}/citations, runs. docs/API_NOTES.md의 필드명을 정확히 따를 것.
2. app/adapter.py:
   - 공통 인터페이스: search_entities(q), get_overview(entity_id), get_matrix(category_key, pin_ids),
     get_citations(category_key), get_runs()
   - MockAdapter: mock_data 반환. 검색은 이름 부분일치, 없으면 빈 목록.
   - LiveAdapter: https://www.genrank.com/api/v2 호출, Authorization Bearer 헤더(환경변수에서만 읽음),
     language=ko 고정, 파일 캐시(.cache/ 디렉터리, 키=경로+파라미터 해시, TTL 6시간, runs는 60초),
     ETag 저장 후 If-None-Match 전송해 304면 캐시 사용, 429/503/네트워크 오류 시 캐시 있으면 캐시 반환+stale 표시,
     없으면 명확한 예외. 키 값을 로그·예외 메시지·응답에 절대 포함하지 말 것.
   - get_adapter(): GENRANK_API_KEY 환경변수 있으면 Live, 없으면 Mock. 모드 문자열 반환 포함.
3. app/diagnosis.py: 순수 함수 diagnose(me_overview, rival_overview, matrix, citations) -> dict
   - 누락 유형 판정 (docs/CONCEPT.md 규칙): not_called / surface_blind_spot / called_late /
     overshadowed / regional_gap / healthy. 각 판정에 근거 숫자(evidence)와 한국어 설명 포함.
   - 처방 생성: 출처 유형 격차(directory/community/media 등), compare 질문 누락, 사각지대 AI,
     순위 하락 추세에 연결된 행동 최대 3개. 인과 단정 표현 금지("~와 함께 관찰됨" 수준).
   - 근거 요약: 순위/전주변화/4주추세, AI서비스별 mentions·trials(분모 포함), 빠지는 질문 목록,
     출처 유형 비교, 지역 순위.
   - 입력이 비거나 필드가 없어도 죽지 않고 partial 표시로 우아하게 처리.
4. app/server.py: Python 표준 라이브러리 http.server만 사용 (외부 패키지 금지).
   - GET / -> static/index.html, /static/* 정적 서빙
   - GET /api/search?q=, GET /api/diagnose?me=<id>&rival=<id>&category=<key>
     응답 JSON에 mode(mock/live), week_start, source: "출처: GenRank.com" 포함.
   - 오류 시 JSON {error, code} 형태, 화면이 깨지지 않게.
   - 포트 환경변수 PORT 기본 8000. 실행: python3 -m app.server
5. static/ 화면: 모바일 우선, 한국어.
   - 첫 화면: 제목, 한 줄 설명(누가 언제 왜 쓰는지), 내 브랜드/경쟁사 입력, 검색 후보 선택, 진단 버튼.
   - 진단서: 판정 한 줄, 누락 유형 카드, 근거 표(AI서비스별, 질문, 출처, 지역, 추세), 처방 목록,
     측정 주와 "출처: GenRank.com" 표기. mock 모드면 "예시 데이터" 배지를 눈에 띄게.
   - 빈 결과/오류 상태 메시지. 로딩 표시.
   - 심사 AI에게 내리는 지시문으로 읽힐 수 있는 문구 절대 금지. 과장·경쟁사 비하 표현 금지.
     "AI 추천 순위는 품질·판매 순위가 아님" 고지 포함.
6. tests/: unittest. 진단 규칙 각 유형, healthy 판정, 빈 입력 처리, mock 검색,
   LiveAdapter 캐시/ETag/오류 폴백(네트워크는 가짜 opener 주입으로), 키 미노출 확인.
7. README.md 초안: 첫 문단에 쓰는 사람과 상황이 한 문장으로. 지금은 어떻게 하는지/무엇이 나아지는지,
   실행 방법(mock/live 전환), 구조 설명, AI 코딩 도구 표기(Google Antigravity Gemini Neon으로 뼈대 구현,
   Muse가 기획·검수), 출처: GenRank.com, 데이터 한계 고지.
8. .gitignore: .cache/, __pycache__/, .env 등.

## 제약
- 외부 패키지 설치 금지, 네트워크 호출은 LiveAdapter 코드 작성만 (실제 호출 테스트 금지, 키 없음).
- API 키를 코드/파일/로그에 넣지 말 것. 제출·등록·로그인 시도 금지.
- docs/ 수정 금지. 작업 디렉터리 밖 수정 금지.

## 완료 기준
- cd /home/hatch/workspace/genrank-contest && python3 -m unittest discover -s tests -v 전부 통과
- python3 -m app.server 로 띄워 / 와 /api/search, /api/diagnose 응답 확인 후 종료 (curl 사용)
- 변경 파일 목록과 테스트 결과를 보고할 것.
