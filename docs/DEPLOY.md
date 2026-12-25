# 공개 배포 가이드 (GenRank 개발 트랙, 마감 2027-01-11)

조사 기준일: 2026-12-21, 각 플랫폼 공식 문서 기준. 무료 티어 조건은 바뀔 수 있으니 가입 화면에서 최종 확인하세요.
**결제 승인 없이 유료 플랜 가입·카드 등록을 하지 않는 것**을 전제로 비교했습니다.

## 결론

**1순위: Railway (Free/Trial)** — 카드 없이 시작, 로컬 디렉터리에서 바로 배포(GitHub repo 불필요),
신규 계정 30일 Trial 기간에는 슬립이 없어 공모전 심사 기간(마감 2027-01-11 전후)에 가장 안정적입니다.
단, GitHub 계정 연결로 **Full Trial 인증**을 받아야 외부 API(GenRank·LLM) 호출이 제한되지 않습니다.
인증이 안 되면(Limited Trial) **2순위 Render**로 전환합니다 (`render.yaml` 준비 완료).

## 옵션 비교

| 항목 | Railway | Render | Fly.io | Hugging Face Spaces | PythonAnywhere |
|---|---|---|---|---|---|
| 무료 조건 | Free $0, 월 $5 사용량, 카드 불필요. 신규 30일 Trial($5 1회, 슬립 없음) | Free 웹서비스 $0, 카드 불필요, 워크스페이스당 월 750시간 | 카드 등록 시 월 $5 사용량. 무카드 $1/7일, 머신 5분 후 정지 | Docker Space 생성에 PRO(유료) 필요 — 무료 계정은 static/ZeroGPU Gradio만 | Beginner $0, 웹앱 1개, 512MB |
| 슬립 | Free: 5~10분 무아웃바운드 시 슬립, 다음 요청에 기동. **Trial: 슬립 없음** | 15분 무트래픽 시 스핀다운, 재기동 약 1분(로딩 페이지 표시) | 슬립 없음(상시 머신), 단 $5 초과 시 그 달 전체 과금 | CPU Basic 48시간 무방문 시 슬립 (단, 생성 자체가 유료) | 슬립 없음. 단 무료 웹앱 1개월 만료, 연장 필요 |
| 스펙 | 서비스당 최대 1 vCPU / 0.5GB RAM (Trial 1GB) | 0.1 CPU / 512MB | 256MB 머신 상시 약 $2.19/월로 $5 내 가능 | CPU Basic 2 vCPU / 16GB (하드웨어는 무료, 생성 권한이 유료) | 웹 워커 1개 |
| 배포 방식 | CLI `railway up` 로컬 업로드 또는 GitHub. Dockerfile 자동 감지 | Git provider repo 필수. Blueprint(`render.yaml`) 지원 | CLI `fly launch/deploy`, Dockerfile | Space git repo push, Dockerfile | WSGI 파일 방식 — 현재 `http.server` 구조와 안 맞아 개조 필요 |
| 환경변수 | 대시보드 Variables | 대시보드 / Blueprint `sync: false` 입력 프롬프트 | `fly secrets` / 대시보드 | Space Settings Secrets | WSGI 파일에 직접 설정 |
| 한국 접속 | 리전: 싱가포르 등 4곳. Trial은 리전 선택 가능, Free는 Railway가 지정. 엣지 anycast | 싱가포르 리전 선택 가능(생성 후 변경 불가) | **도쿄(nrt)** — 한국에서 가장 가까움 | 리전 선택 불가 | 미국/EU |
| 치명적 제약 | GitHub 인증 실패 시 Limited Trial: 아웃바운드 제한 → 실데이터·LLM 호출 불가 가능. Trial 종료 시 서비스 정지, Free 전환+재배포 필요 | 콜드스타트 약 1분 — 심사 첫인상에 불리. GitHub repo 생성·push 필요 | **카드 등록 필수**, $5 초과 시 전액 과금 — 결제 승인 전제와 충돌 | 무료로 Docker 배포 불가 | 아웃바운드 화이트리스트 — `www.genrank.com` 호출 보장 없음. WSGI 개조 필요 |
| 판정 | **1순위** | 2순위(폴백) | 카드 승인 시 성능 최선이나 이번 전제에서 제외 | 제외 | 제외 |

공식 문서: [Railway Free Plan](https://docs.railway.com/pricing/free-plan) ·
[Railway CLI 배포](https://docs.railway.com/cli/deploying) ·
[Render 첫 배포](https://render.com/docs/your-first-deploy) ·
[Render 리전](https://render.com/docs/regions) ·
[Fly.io Free Plan](https://docs.fly.io/about/free-plan) ·
[HF Spaces 개요](https://huggingface.co/docs/hub/spaces-overview) ·
[PythonAnywhere 요금](https://www.pythonanywhere.com/pricing/)

## 준비된 파일

- `Dockerfile` — `python:3.12-slim`, 비루트 실행, `app/`+`static/`만 복사, `PORT` 환경변수 헬스체크 내장. Railway/Render/Fly 공통.
- `.dockerignore` — `.env*`, `.cache`, `__pycache__`, docs/tests/video 제외.
- `render.yaml` — Render 폴백용 Blueprint (free, singapore, `/healthz`, 키는 `sync: false`로 대시보드 입력).
- `GET /healthz` — 외부 API를 호출하지 않는 경량 헬스체크 (`{"status":"ok","mode":...}`). `/api/status`는 실데이터 모드에서 GenRank API를 호출하므로 헬스체크로 쓰지 않습니다.
- `.gitignore` — `.env*`, `.cache/`, `.railway/` 등 비밀·캐시 제외 확인 완료.

로컬 검증 완료(2026-12-21): 단위 테스트 59개 통과, `PORT=18099` mock 기동 시 `0.0.0.0` 바인딩,
`/healthz`·`/`·`/api/status`·`/api/diagnose` 200 응답. (이 환경에 Docker가 없어 이미지 빌드 자체는 미검증 — 첫 배포 로그에서 확인 필요)

## GitHub repo 필요 여부

현재 `genrank-contest`는 git 저장소가 아닙니다.

- **Railway 1순위: repo 불필요.** CLI가 로컬 디렉터리를 업로드합니다(`.gitignore` 존중).
  단, Full Trial 인증을 위해 **GitHub 계정 연결**은 필요합니다(repo 생성과는 별개).
- Render 폴백: GitHub/GitLab/Bitbucket repo가 필요하므로, 전환 시점에 repo를 만들어 push해야 합니다.

## 사용자가 해야 할 최소 단계 (Railway)

키 값은 Secure Vault에만 있어 Muse가 서버로 넘길 수 없으므로, 환경변수는 사용자가 대시보드에 직접 입력합니다.

1. **Railway 로그인 + GitHub 연결** — railway.com에서 GitHub 계정으로 로그인합니다. 카드 등록은 하지 않습니다.
   로그인 후 Trial이 **Full Trial**인지 확인합니다(Limited면 Render 폴백으로 전환).
2. **환경변수 4개 입력** — 배포 후 대시보드 서비스 → Variables 탭에 직접 입력하고 Deploy로 적용합니다.
   - `GENRANK_API_KEY` — GenRank API 키
   - `LLM_PROVIDER` — 예: `gemini` / `groq` (README의 프리셋 참고)
   - `LLM_API_KEY` — 선택한 LLM 제공자 키
   - `LLM_MODEL` — 예: `gemini-3.5-flash-lite`
   - `PORT`/`HOST`는 입력하지 않습니다(Railway가 PORT 주입, HOST 기본값 `0.0.0.0`).
     `LLM_BASE_URL`은 custom 제공자일 때만 추가합니다.
3. **Trial 만료일 메모** — 가입일 +30일이 Trial 종료일입니다. 종료되면 서비스가 정지하므로,
   그 전에 Plans 페이지에서 Free로 전환하고 재배포해야 URL이 유지됩니다. 마감(2027-01-11)과 심사 기간을 덮는지 확인하세요.

Muse가 맡는 나머지: Railway CLI 설치, `railway up` 배포, 공개 도메인 생성(`*.up.railway.app`),
헬스체크 경로 `/healthz` 설정, 리전 싱가포르 선택(Trial), 배포 후 `/healthz`·`/api/status`에서
`mode: live`, `llm.configured: true` 검증과 실진단 1회 확인.

## Render 폴백 절차 (Railway 인증 실패 시)

1. GitHub에 repo를 만들고 이 디렉터리를 push합니다(키·`.cache`는 `.gitignore`로 제외됨).
2. Render 로그인 → New → Blueprint → repo 선택. `render.yaml`이 free/singapore/`/healthz`로 구성합니다.
3. 첫 동기화 때 `sync: false` 4개 변수 값을 대시보드 프롬프트에 직접 입력합니다.
4. 주의: 15분 무트래픽 후 약 1분 콜드스타트. 심사 제출 직전·영상 촬영 전에 미리 한 번 접속해 깨워 두세요.

## 운영 주의

- `.cache/`(GenRank 응답 캐시)는 컨테이너 파일시스템이라 재배포·슬립 시 사라집니다. 정상 동작이며, 첫 요청만 느려집니다.
- Railway Free 전환 후에는 5~10분 무아웃바운드 시 슬립합니다. $5 월 사용량을 다 쓰면 다음 사이클까지 서비스가 정지합니다.
  이 앱은 표준 라이브러리만 써서 메모리 사용이 작으므로 통상 사용량으로는 $5 안에 들어갑니다.
- 공개 URL에서는 누구나 진단·LLM 생성을 호출할 수 있어 GenRank/LLM 쿼터가 소모됩니다. 공모전 기간 외에는 변수 제거 또는 서비스 중지를 검토하세요.
