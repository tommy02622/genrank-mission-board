# 「뺏긴 질문 되찾기 — 이번 주 미션 보드」 설계 문서

- 작성일: 2026-12-21
- 대상 저장소: `genrank-contest` (Python 3 표준 라이브러리 서버 + 순수 HTML/CSS/JS 프론트엔드)
- 목적: 2026-12-21 심사 기준 변경(독창성 25 / 데이터 활용 20 / 확산 20 / 완성도 20 / 문제와 사용자 15, 시연 영상 필수)에 대응하여 기존 「AI 추천 누락 진단서」를 **주간 행동·재측정 루프 기반 미션 보드**로 전환하기 위한 상세 설계서.
- 핵심 원칙:
  - 기존 진단 엔진(`app/diagnosis.py`의 누락 판정·근거·가드 규칙)은 하위 호환을 유지한 채 확장한다.
  - **인과 단정 금지**: 모든 미션 행동은 "관찰된 격차에 연결된 이번 주 점검 행동"으로 제시하며, 실제 변화는 다음 주 재측정으로 확인한다.
  - **분모 병기 원칙**: 모든 포함률·인용률에는 반드시 분모(`mentions/trials`, `responses/answers`)를 병기한다.
  - **데이터 정직성**: GenRank API v2에 없는 필드를 있다고 가정하지 않으며, mock 데이터·시뮬레이션은 화면과 공유 카드 모두에 명확히 표기한다.

---

## 1. 컨셉 한 문장 + 왜 진단서가 아닌가

### 컨셉 한 문장

> **「뺏긴 질문 되찾기 — 이번 주 미션 보드」**: 프랜차이즈·중소 브랜드 1인 마케팅 담당자가 경쟁사에게 뺏긴 AI 질문을 주간 미션 카드로 골라, AI가 실제로 읽은 출처 페이지를 역추적해 이번 주 점검 행동을 실행하고, 다음 주 GenRank 재측정으로 되찾기 승패를 판정하는 주간 행동 루프 서비스.

### 왜 '진단서·대시보드·챗봇'이 아닌가 (냉정한 차별성 분석)

| 비교 축 | 흔한 브랜드 진단서 / 순위 대시보드 | 뺏긴 질문 되찾기 — 이번 주 미션 보드 |
|---|---|---|
| **형식 (Format)** | 전체 점수·순위·누락 유형을 한 번에 요약해 읽고 닫는 **정적 보고서(Read-only)** | 경쟁사에게 밀리는 **구체적 질문 1개 = 공략 미션 1장**으로 분해한 **주간 작업 보드(Action Board)** |
| **상호작용 (Interaction)** | 브랜드 입력 → 결과 열람 → 종료 (상태 변화 없음) | 뺏긴 질문 선택(수락) → AI가 인용한 대표 URL 직접 점검 → 완료 체크·1줄 메모 저장 → VS 확산 카드 이미지 생성 |
| **시간 축 (Time Axis)** | 1회성 스냅샷 조회 (다음 주에 다시 올 구조적 이유 약함) | GenRank 한국 인덱스의 **주간 갱신 주기(매주 일요일 00:00 KST)**에 맞춘 **주간 턴제 루프** (W주 미션 수락·기준선 저장 → W+1주 재측정 승패 판정) |
| **데이터 깊이 (Depth)** | 순위·포함률·출처 유형 막대그래프에서 멈춤 | 카테고리 `citations.domains[].urls`까지 내려가 **"AI가 실제로 읽은 대표 페이지"**를 역추적하고, 경쟁사만 인용된 도메인·취약 출처 유형을 미션 타깃으로 직결 |

### 냉정한 약점 및 리스크 (자기 진단과 방어 설계)

1. **약점 ① — "껍데기 게임(Empty Gamification)" 위험**
   - 문제: 서버 계정이나 외부 사이트 크롤링이 없으므로, 사용자가 실제로 지도·커뮤니티·FAQ를 고쳤는지 시스템이 검증할 수 없다. 또한 GenRank 포함률은 **4주 롤링 윈도우(`inclusion_rate_4w`)** 기준이라 1주 만에 드라마틱하게 움직이지 않을 수 있다. 체크만 누르고 끝나는 장난감으로 보이면 독창성·완성도가 동시에 흔들린다.
   - 설계적 대응:
     - 완료 체크 시 선택형 1줄 기록(예: "네이버 플레이스 메뉴·링크 수정 완료")을 함께 남겨 실제 업무 체크리스트로 기능하게 한다.
     - 4주 누적 창 특성을 숨기지 않고 판정 카드에 `"4주 누적 지표 기준 — 1주 변화는 초기 신호이며 2~4주 추적 권장"`을 명시한다.
     - 1회 방문 사용자가 주간 재측정 루프를 바로 확인할 수 있도록 **mock 모드에 한해 '다음 주 재측정 시뮬레이션' 보기**를 제공하되, `시뮬레이션 예시` 배지를 강하게 붙여 실데이터와 혼동되지 않게 한다.
2. **약점 ② — "진단서에 스킨만 씌운 것"으로 보일 위험**
   - 문제: 기존 화면 최상단의 `진단 판정` 도장 스탬프와 누락 유형 5종 카드를 그대로 두고 미션 카드만 덧붙이면, 첫인상은 여전히 브랜드 진단서다.
   - 설계적 대응: **정보 위계를 전면 교체**한다. 상단 1스크린은 `뺏긴 질문 N개 + 지역 역전 배지 + 이번 주 미션 보드`, 바로 아래는 `AI가 실제로 읽은 페이지 역추적`과 `VS 확산 카드`가 차지한다. 기존 진단서의 누락 유형·4주 추세 차트·AI 서비스 표·출처 차트는 하단 **접이식/탭 상세 근거 패널**로 재배치해 "근거를 깊게 파고 싶을 때 여는 도구"로 역할을 전환한다.
3. **약점 ③ — 질문-출처 간 API 매핑 한계**
   - 문제: `GET /categories/{key}/citations`는 **카테고리 단위** 출처이며, 특정 질문 1개에 1:1로 대응하는 URL 목록은 아니다(질문별 인용은 `GET /questions/{slug}/results`에만 있으나, 호출 시 질문당 쿼터 차감 및 원본 답변 `response_text` 미사용 원칙과 충돌).
   - 설계적 대응: 대표 페이지 목록에 **"이 카테고리 AI 답변이 실제로 인용한 대표 페이지"**라고 정직하게 표기하고, `overview.sources`의 도메인별 인용 유무(`경쟁사만 인용된 도메인`)와 `source_comparison.by_type` 격차, 질문 `intent`를 결합해 가장 연관성 높은 타깃 출처를 추천하는 규칙 기반 구조로 투명하게 운영한다.

---

## 2. 핵심 루프 (5단계 + 저장 구조 + 다음 주 판정 로직)

```
[1. 입력] 내 브랜드 vs 경쟁사 확정
    ↓ (저장된 이전 주 미션이 있으면 최상단에 재측정 결과 자동 노출)
[2. 발견] 뺏긴 질문 N개 + 지역 역전 배지 확인
    ↓
[3. 선택] 이번 주 공략할 미션 카드 1~3장 선택 (기준선 스냅샷 저장)
    ↓
[4. 실행] AI가 실제로 읽은 대표 출처 페이지 역추적·점검 → 실행 완료 체크 + VS 카드 공유
    ↓ (다음 주 일요일 00:00 KST GenRank 주간 측정 완료 후 재방문)
[5. 판정] 새 측정 주 데이터와 기준선 자동 대조 → 탈환 / 추격 / 제자리 / 후퇴 / 판정 보류
```

### 단계별 사용자 화면과 행동

| 단계 | 사용자가 보는 것 | 사용자가 하는 것 |
|---|---|---|
| **1. 입력** | 내 브랜드·경쟁사 검색창, 카테고리 자동 제안, mock 빠른 체험 버튼, (재방문자) "지난 주 진행 중인 미션 N건" 알림 배지 | 브랜드 2개 확정 후 `[미션 보드 열기]` 클릭 (또는 공유 URL `?me=&rival=&category=`로 바로 진입) |
| **2. 뺏긴 질문 발견** | 보드 헤더(`뺏긴 질문 N개`, `4주 포함률 격차(분모 병기)`, `지역 역전 배지`), 등급별 미션 카드 목록 | `완전 뺏김`·`심각 열세`·`추격 가능` 순으로 정렬된 뺏긴 질문 목록 스캔 |
| **3. 미션 카드 선택** | 질문 원문, 우리 vs 경쟁사 `mentions/trials(%)` 막대, 근거 출처 유형·도메인, 이번 주 행동 1개, 난이도/예상 시간 | 이번 주 실행할 카드 1~3장의 `[이번 주 미션 담기]` 클릭 → 현재 주의 수치 스냅샷이 브라우저에 저장됨 |
| **4. 이번 주 행동** | 미션과 연결된 `AI가 실제로 읽은 페이지` 목록(외부 링크), 실행 완료 체크박스, 선택 1줄 메모, VS 확산 카드 미리보기 | 대표 페이지를 열어 우리 브랜드 누락/오류 여부 확인·정비 후 `[실행 완료 체크]` + `[VS 카드 PNG 저장]`으로 팀/SNS 공유 |
| **5. 다음 주 재측정 판정** | 상단 주간 스코어보드(미션별 `지난주 → 이번주` 분모 병기 변화, 승패 배지, 방법론 연속 여부) | 변화 확인 후 `탈환` 미션은 완료 보관, `제자리/후퇴` 미션은 유지 또는 새 미션 선택으로 다음 주 루프 시작 |

### 완료 체크 및 기준선 저장 방식 (`localStorage`, 서버 계정 없음 전제)

- **저장 키**: `genrank_mission_board_v1`
- **격리 원칙**: `mode` (`"live"` vs `"mock"`)를 쌍 키에 포함하여 mock 테스트 기록이 live 실데이터와 절대 섞이지 않게 한다.
- **오류 안전 가드**: 프라이빗 브라우징이나 `QuotaExceededError` 시 예외를 삼키고 인메모리 폴백 + 상단 경고 배너(`"브라우저 저장소를 사용할 수 없어 새로고침 시 체크 상태가 초기화됩니다"`) 표시. 이력은 최대 50개 미션(오래된 항목 FIFO 정리)으로 용량 제한.
- **데이터 스키마**:

```json
{
  "version": 1,
  "pairs": {
    "live:ent_me::ent_rival::food-franchise-chicken": {
      "me": { "id": "ent_me", "name": "교촌치킨" },
      "rival": { "id": "ent_rival", "name": "BBQ" },
      "category_key": "food-franchise-chicken",
      "missions": [
        {
          "mission_id": "2026-12-13::chicken-franchise-startup-compare",
          "question_slug": "chicken-franchise-startup-compare",
          "question_text": "소자본 치킨 프랜차이즈 창업 브랜드 비교해줘",
          "intent": "compare",
          "action_title": "비교형 질문 대응 기준표·FAQ 정리",
          "target_source_type": "directory",
          "status": "done",
          "selected_at": "2026-12-14T09:10:00+09:00",
          "done_at": "2026-12-16T14:20:00+09:00",
          "user_note": "공식 사이트 FAQ에 창업 비용 비교표 추가",
          "baseline": {
            "week_start": "2026-12-13",
            "methodology_version": "7.1",
            "me_mentions": 0,
            "me_trials": 10,
            "me_rate": 0.0,
            "rival_mentions": 7,
            "rival_trials": 10,
            "rival_rate": 0.7,
            "gap": 0.7,
            "me_estimated_zero": false
          },
          "last_judgment": null
        }
      ]
    }
  }
}
```

- **기기 이동/공유 보조**: 로그인 없이 다른 기기에서 보드를 이어보려면 대결 링크(`?me=&rival=&category=`)를 복사하거나, 미션 보드 하단의 `[기록 JSON 내보내기 / 불러오기]`로 백업·복원할 수 있게 설계한다(선택 UI, 1차 구현에서는 URL 링크 복사 필수 + JSON 내보내기 선택).

### 다음 주 재측정 승패 판정 로직 (엄밀한 규칙)

저장된 미션(`status`가 `"selected"` 또는 `"done"`, 단 승패 스코어보드 강조는 `"done"` 기준이며 `"selected"` 미완료 미션은 `"미완료 관찰"`로 구분)에 대해 현재 `/api/diagnose` 응답을 대조한다.

1. **측정 주 비교 (같은 주 여부)**
   - 현재 `week_start`가 없거나 `current_week_start <= baseline.week_start`이면:
   - 판정: **`waiting` ("다음 주 판정 대기")**
   - 안내: `"기준 주({baseline.week_start})와 같은 측정 데이터입니다. 다음 주 일요일 00:00 KST 갱신 후 다시 열어 판정하세요."`

2. **방법론 버전 불연속 검사 (최우선 가드)**
   - `app/diagnosis.py`의 `_is_methodology_continuous(v1, v2)` 규칙을 프론트엔드에도 동일하게 구현한다:
     - `v1` 또는 `v2`의 major 정수가 같으면 연속.
     - `major(v1) in {4, 5, 6}`이고 `major(v2) == 7`이면 연속 (GenRank API v2.9.4 정책, `docs/API_NOTES.md` 확인).
     - 그 외 major 버전 변경(예: `7.x → 8.0`, `3.x → 4.0`)이면 **불연속**.
   - **불연속 시 처리**: 승패 판정 금지!
     - 판정: **`paused_methodology` ("판정 보류 · 방법론 변경")**
     - 표시: `"방법론 버전이 {base_v} → {curr_v}로 변경되어 이전 주와 직접 승패 비교가 불가합니다."` + `[현재 주를 새 기준선으로 재설정]` 버튼 제공.
   - `methodology_version`이 한쪽이라도 `null`인 경우: 판정은 수행하되 `"방법론 버전 정보 일부 누락으로 참고 판정"` 주석 병기.

3. **질문 집계 누락 / 분모 0 가드**
   - 현재 응답에서 해당 `question_slug`의 수치를 찾는 순서:
     1. `diagnosis.evidence.missing_questions`에서 `slug` 일치 항목 조회
     2. 없으면 `diagnosis.defense_info.recovered_questions` (또는 `diagnosis`에 포함되는 `tracked_question_metrics` 맵 — 아래 섹션 7·10 참조: `me_overview.questions`와 `rival_overview.questions`의 모든 질문 수치를 `slug -> {me_mentions, me_trials, me_rate, rival_mentions, rival_trials, rival_rate, me_in_top10}`로 노출!)에서 조회.
        - **중요**: 만약 미션에 성공해 경쟁사를 역전했다면 그 질문은 더 이상 `missing_questions`에 나오지 않는다! 따라서 `diagnose()`가 `question_snapshots` (양쪽 overview의 합집합 질문 수치 맵)를 함께 반환해야만 **완전 탈환(`missing_questions`에서 사라진 경우)**을 정확히 판정할 수 있다.
     3. `question_snapshots`에도 해당 `slug`가 없거나 `curr_me_trials`가 `null` / `0`이면:
        - 판정: **`unmeasurable` ("판정 불가 · 질문 미집계")** — 임의로 0점이나 패배로 처리하지 않는다.

4. **승패 판정 임계값 (비율 + 분모 절대 변화 동시 검증)**
   - 계산:
     - `delta_me_pp = round((curr_me_rate - base_me_rate) * 100, 1)`
     - `curr_gap = curr_rival_rate - curr_me_rate`
     - `delta_gap_pp = round((base_gap - curr_gap) * 100, 1)` (양수면 격차 축소)
   - 판정 규칙 (위에서부터 순차 적용):
     - **`reclaimed` (탈환 성공 · 승)**: `curr_me_rate >= curr_rival_rate` AND `curr_me_mentions > base_me_mentions`
     - **`gained` (추격 성공 · 우세)**:
       - `(base_me_mentions == 0 and curr_me_mentions >= 1)` (0회 → 첫 언급 진입) OR
       - `(delta_me_pp >= 5.0 and curr_me_mentions > base_me_mentions)` (분모 축소로 인한 가짜 상승 방지)
     - **`slipped` (후퇴 · 열세)**:
       - `(delta_me_pp <= -5.0 and curr_me_mentions < base_me_mentions)` OR
       - `(curr_me_rate < base_me_rate and delta_gap_pp <= -5.0)`
     - **`unchanged` (제자리 · 무승부)**: 위 조건에 해당하지 않는 경우 (`|delta_me_pp| < 5.0%p` 등)
   - **표기 형식 (분모 필수 병기)**:
     - 예: `탈환 성공 · 우리 0/10(0.0%) → 6/10(60.0%) (+60.0%p) · 경쟁사 7/10(70.0%) → 5/10(50.0%)`
     - 만약 `baseline.me_estimated_zero == true`였으면 하단에 `"※ 기준 주에 우리 브랜드가 상위 10개 질문 밖이어서 0회 추정치 기준으로 비교했습니다."` 각주 병기.
   - **인과 단정 회피**: 판정 문구에도 `"점검 활동과 같은 기간에 포함률 변화가 관찰되었습니다"`를 유지하고 `"활동 덕분에 올랐습니다"`라고 단정하지 않는다.

---

## 3. 미션 카드 설계

### 카드 1장의 전체 필드 정의

| # | 필드명 (JSON) | 화면 표시 내용 | 예시 |
|---|---|---|---|
| 1 | `id` | 미션 식별자 (`mission_{slug}`) | `"mission_chicken-franchise-startup-compare"` |
| 2 | `card_kind` | 카드 유형 (`"question"` \| `"supplement"`) | `"question"` |
| 3 | `question_slug` / `question_text` | 뺏긴 질문 원문 | `"소자본 치킨 프랜차이즈 창업 브랜드 비교해줘"` |
| 4 | `intent` / `intent_label` / `intent_inferred` | 질문 의도 배지 (+ 휴리스틱 추정 여부) | `"compare"` / `"비교"` / `false` |
| 5 | `me_mentions`, `me_trials`, `me_rate`, `me_in_top10` | 내 브랜드 언급/측정 및 포함률 (분모 병기) | `0 / 10회 (0.0%)` |
| 6 | `rival_mentions`, `rival_trials`, `rival_rate`, `gap` | 경쟁사 언급/측정, 포함률, 격차(%p) | `7 / 10회 (70.0%) · -70.0%p` |
| 7 | `rival_only_models` | (있을 때만) 이 질문에서 경쟁사만 언급된 AI 목록 | `["Gemini", "Perplexity"]` |
| 8 | `steal_grade` / `steal_grade_label` | 뺏긴 정도 등급 3단계 | `"critical"` / `"완전 뺏김"` |
| 9 | `target_source_type` / `target_source_label` / `target_source_gap` | 근거 출처 유형 및 격차 수치 | `"directory"` / `"지도·디렉토리"` / `경쟁사 18건 vs 우리 2건` |
| 10 | `target_domains` | 해당 유형/도메인 대표 도메인 및 대표 페이지 연결 목록 (최대 2개) | `[{domain: "place-map.example", responses: 42, presence_status: "behind", urls: [...]}]` |
| 11 | `action_title` / `action_detail` | **이번 주 행동 1개** (제목 + 구체적 실행 안내 1~2문장) | `"비교형 질문 대응 기준표·FAQ 정리"` |
| 12 | `observation_basis` | 인과 단정 없는 관찰 근거 1문장 | `"경쟁사 7/10회 대비 우리 0/10회이며, 지도·디렉토리 인용 격차(18건 vs 2건)가 함께 관찰되었습니다."` |
| 13 | `difficulty` / `estimated_time` | 난이도(`쉬움`/`보통`/`높음`) + 권장 예상 시간 | `"보통"` / `"약 1~2시간"` |
| 14 | *(클라이언트 상태)* `check_state`, `user_note`, `judgment` | 미선택 / 선택됨 / 완료됨 토글, 1줄 메모, 다음 주 승패 배지 | `"done"` / `"FAQ 업데이트"` / `"gained"` |

### 미션 생성 규칙 (`_build_missions()`)

#### 1) 선정 및 정렬 규칙
- **원천**: `_build_missing_questions()`의 결과(이미 `rival_mentions >= 2` 소표본 가드 및 `zero_omission` 또는 `gap >= 0.15` 필터를 통과한 질문 목록).
- **뺏긴 정도 등급(`steal_grade`) 분류**:
  - **`critical` ("완전 뺏김")**: `me_rate == 0.0` AND (`rival_rate >= 0.40` OR `(rival_mentions or 0) >= 4`)
  - **`high` ("심각 열세")**: (`me_rate == 0.0` AND `rival_rate < 0.40`) OR `gap >= 0.35`
  - **`medium` ("추격 가능")**: `me_rate > 0.0` AND `0.15 <= gap < 0.35`
- **정렬 우선순위**:
  1. 등급 순: `critical` (0) → `high` (1) → `medium` (2)
  2. 격차 `gap` 내림차순
  3. `rival_mentions` 내림차순
  4. `question_slug` 오름차순 (결정적 순서 보장)
- **개수 제한**: 최대 **5개** 생성 (UI에서는 상위 3장을 기본 펼침, 나머지는 `[미션 N개 더 보기]`).
- **보완 미션 규칙 (`missing_questions`가 0개인데 누락 유형은 존재할 때)**:
  - 예: 질문 포함률은 비슷하지만 `surface_blind_spot`(특정 AI 0회) 또는 `regional_gap`(특정 지역 미집계)이 감지된 경우, 기존 `_build_prescriptions()` 상위 1~2개를 `card_kind: "supplement"` 보완 미션 카드로 변환해 제공한다.

#### 2) 질문 `intent` 보강 규칙 (실데이터 대응)
- `docs/API_NOTES.md` 실데이터 검증에서 확인된 사실: 실 API `overview.questions[]`에는 `intent` 필드가 없다.
- 대응 2단계:
  1. **1순위 (API 정식 필드)**: `app/adapter.py`에 `get_category_questions(category_key, limit=50)`(`GET /categories/{key}/questions`)를 추가하여 `slug -> intent` 매핑을 우선 적용 (`intent_inferred = False`).
  2. **2순위 (텍스트 휴리스틱 폴백)**: 위 호출이 실패하거나 해당 질문이 목록에 없어 `intent == "other"`인 경우, 한국어 질문 텍스트에서 규칙 매칭 (`intent_inferred = True`):
     - `compare`: `"비교"`, `"vs"`, `"차이"`, `"장단점"`, `"어디가 더"`
     - `transactional`: `"주문"`, `"배달"`, `"예약"`, `"구매"`, `"창업"`, `"가격"`, `"비용"`, `"할인"`
     - `choose`: `"고를 때"`, `"선택"`, `"어디가 나을"`, `"좋은"`, `"가족"`, `"야식"`
     - `best`: `"추천"`, `"인기"`, `"베스트"`, `"유명"`, `"맛집"`, `"TOP"`
     - 미매칭 시 `"other"` 유지.

#### 3) 행동 문구 생성 규칙 (출처 격차 × 질문 `intent` × 사각지대 AI 연동)
여러 미션 카드에 똑같은 행동 문구가 복붙되는 것을 막기 위해, 카드 순번별로 **격차 상위 출처 유형(`by_type`에서 `gap >= 3`)과 질문 `intent`를 조합**해 1개 행동을 배정한다.

| 조건 (우선순위) | 타깃 출처 유형 | 이번 주 행동 1개 템플릿 | 난이도 / 예상 시간 |
|---|---|---|---|
| 질문 내 `rival_only_models`에 사각지대 AI(`is_blind_spot`) 포함 | 해당 AI 최다 인용 출처 유형 (`by_model_type[mid]`) | `{AI명}에서 우리 브랜드가 0회로 관찰되었습니다. 해당 AI가 자주 인용하는 {출처유형} 대표 페이지에 브랜드 공식 정보·링크가 있는지 점검하세요.` | 쉬움 / 약 30분 |
| `intent == "compare"` (아직 compare 행동 미배정 시) | 격차 최대 유형 또는 `portal`/`other` | `가격·구성·이용 조건처럼 고객이 {경쟁사}와 나란히 비교할 때 묻는 항목을 공식 사이트 FAQ·기준표 페이지로 정리하세요.` | 보통 / 약 1~2시간 |
| 출처 격차 `directory` (`gap >= 3`) | `directory` | `지도·플레이스·업종 디렉토리의 브랜드 공식명, 대표 메뉴·서비스, 지역 매장, 공식 링크가 일관되게 등록되어 있는지 점검하세요.` | 쉬움 / 약 30분 |
| 출처 격차 `community` (`gap >= 3`) | `community` | `주요 카페·커뮤니티에서 언급되는 브랜드 키워드와 고객 질문을 확인하고, 자주 묻는 메뉴·이용 정보를 공식 안내에 반영하세요.` | 보통 / 약 1~2시간 |
| 출처 격차 `media` (`gap >= 3`) | `media` | `브랜드 소개·대표 제품·매장 현황 등 객관 사실 자료를 공식 뉴스룸 및 외부 미디어 소개 페이지에 최신 상태로 정리하세요.` | 높음 / 반나절 |
| 출처 격차 `portal` (`gap >= 3`) | `portal` | `포털·블로그 검색 시 상위에 노출되는 브랜드 소개·메뉴·후기 관련 기본 정보가 누락이나 구버전 없이 정리되어 있는지 점검하세요.` | 보통 / 약 1~2시간 |
| 그 외 (`shopping`/`social`/`reference`/`public`/`other` 또는 뚜렷한 출처 격차 없음) | 카테고리 최다 인용 출처 유형 | 질문 의도(`best`→대표 강점·핵심 메뉴 요약 / `choose`→상황별 선택 가이드 / `transactional`→주문·예약·매장 안내)에 맞는 공식 안내 페이지를 점검하고 카테고리 주요 인용 도메인 등재 여부를 확인하세요. | 쉬움~보통 / 약 1시간 |

- **중복 회피 규칙**: 이미 이전 카드에 사용한 `source_type` 행동은 다음 순위의 격차 출처 유형(`gap >= 3`)으로 순환 배정하고, 모든 격차 유형을 소진한 뒤에만 질문 `intent` 기반 변형 문구를 사용한다.

#### 4) 인과 단정 금지 문구 원칙
- 금지 표현(단위 테스트로 자동 검사): `"원인입니다"`, `"때문입니다"`, `"올라갑니다"`, `"보장합니다"`, `"확실히"`, `"반드시 상승"`, `"1위가 됩니다"`.
- 필수 어조:
  - 근거 문구에는 반드시 `"함께 관찰되었습니다"` 또는 `"격차가 관찰되었습니다"` 사용.
  - 행동 문구에는 `"점검해 보세요"`, `"정리한 뒤 다음 주 측정에서 변화를 확인하세요"` 사용.

### 미션이 0개일 때 (건강한 브랜드 — 「방어 모드」 화면 설계)

경쟁사 대비 뚜렷한 누락이 없는 건강한 브랜드(`status == "ok"`이고 `missions == []`)에게는 없는 문제를 지어내지 않고 **「방어 모드 (Defense Board)」**를 보여준다.

1. **방어 배너**: 녹색 방패 아이콘 + `"현재 {경쟁사}에게 뺏긴 질문이 0개입니다"` + 4주 포함률 비교(`우리 36/60(60.0%) vs 경쟁사 12/60(20.0%)`).
2. **방어 주시 질문 (최대 2장, 선택 노출)**: `me_overview.questions`와 `rival_overview.questions`를 비교해 **우리가 앞서지만 격차가 가장 좁은 질문**(`0 <= me_rate - rival_rate <= 0.20`인 상위 2개)을 `"경쟁사 추격 주시 질문"` 카드로 표시 (미션 카운트는 `0`으로 유지).
3. **더 강한 상대와 대결하기 CTA (핵심 전환 장치)**:
   - `me_overview.co_mentions`에서 현재 경쟁사가 아닌 상위 동시언급 브랜드(최대 2개, 예: mock 달빛치킨의 경우 `구름치킨`)를 자동 제안하여 **`"[구름치킨]과 뺏긴 질문 찾아보기"`** 원클릭 버튼 제공.
   - 약한 경쟁사를 골라 미션이 0개가 된 사용자가 즉시 상위 경쟁사와의 미션을 탐색하도록 유도한다.

---

## 4. 출처 역추적 ("AI가 실제로 읽은 페이지")

### 현재 코드 검증 결과 (`_parse_category_citations` 및 `_aggregate_entity_sources`)

실제 코드를 확인한 결과, 현재 엔진은 출처 역추적에 필요한 핵심 데이터를 **두 곳에서 버리고 있다**:

1. **`app/diagnosis.py` `_parse_category_citations()` (L545-561)**:
   - `citations.domains[]`를 `[:8]`로 자르고 `domain`, `type`, `type_label`, `responses`, `rate`, `questions`만 추출한다.
   - API 스키마와 `mock_data.py`에 존재하는 **`urls: [{url, title, responses}]`**, **`models`**, **`by_model`** 필드를 **전부 버리고 있다**.
2. **`app/diagnosis.py` `_aggregate_entity_sources()` (L472-480)**:
   - `me_overview.sources[]`와 `rival_overview.sources[]`를 `type`별 합계(`dict[str, int]`)로만 합산하면서 **도메인별 인용 건수(`domain -> answers`)를 버리고 있다**.
3. **`app/adapter.py` `LiveAdapter.get_citations()` (L322-332)**:
   - 현재 `limit`과 `week`만 쿼리 파라미터로 전송하며 `urls` 파라미터를 보내지 않는다. `docs/API_NOTES.md`에 `GET /categories/{key}/citations?week=&limit=&urls=`가 명시되어 있으므로 `urls` 파라미터 지원을 추가해야 한다(※ 실 API가 `urls` 값을 정수 개수 예: `3`으로 받는지 불리언으로 받는지 구현 단계에서 실 API 키로 1회 응답 확인 필요).

### 대표 페이지 목록 구성 및 타깃 지정 로직

#### 1) 도메인별 우리/경쟁사 인용 대조 (`presence_status`)
`citations.domains[]` (최대 12개)와 `me_overview.sources[]` / `rival_overview.sources[]`의 `domain`을 소문자·`www.` 제거 기준으로 정규화해 대조한다.

| `presence_status` | 판정 조건 | 화면 배지 | 미션 타깃 우선순위 |
|---|---|---|---|
| `rival_only` | `rival_domain_answers > 0` AND `me_domain_answers == 0` | `경쟁사만 인용` (적색 강조) | **1순위 (최우선 미션 타깃)** |
| `behind` | `rival_domain_answers > me_domain_answers > 0` | `경쟁사 우위` (황색) | **2순위** |
| `weak_type` | 도메인 직접 매칭은 없으나, 해당 `type`이 `by_type`에서 `me_type_answers == 0` 또는 `type_gap >= 3` | `취약 출처 유형` (청색) | **3순위** |
| `shared` | 그 외 (양쪽 비슷하거나 우리 우위) | `카테고리 주요 출처` (중립) | 4순위 (참고) |

#### 2) "AI가 실제로 읽은 페이지" 목록 표시 규칙
- `domains[].urls[]`를 평탄화해 최대 **10개 대표 페이지**(`cited_pages[]`)로 구성 (도메인당 최대 3개 URL).
- 정렬: `presence_status` 우선순위(`rival_only` → `behind` → `weak_type` → `shared`) → 페이지 `responses` 내림차순.
- 각 페이지 카드 표시 항목:
  - 타깃 상태 배지 (`경쟁사만 인용` / `취약 출처 유형` 등) + 출처 유형 배지 (`지도·디렉토리`, `커뮤니티` 등)
  - 페이지 제목(`title`, 없으면 `url` 축약 표시) + 도메인명
  - 인용 건수 및 분모 병기: `"카테고리 답변 24 / 230건 인용 (10.4%)"` (분모는 `citations.answers` 합계 `total_answers`)
  - 도메인 비교 소주석(도메인 매칭 시): `"이 도메인 인용: 우리 0건 vs 경쟁사 12건"`
  - `[페이지 열어 확인 ↗]` 버튼 (`target="_blank" rel="noopener noreferrer"`, 엔진에서 `http://`·`https://` 스킴 외 URL은 제거하여 XSS 차단)
- **정확성 고지 (섹션 상단 고정)**:
  - `"카테고리 전체 AI 답변에서 실제로 인용된 대표 페이지 목록입니다. 각 페이지 본문에 우리 브랜드 정보가 등재되어 있는지는 링크를 열어 직접 확인하세요."`

### 엔진 최소 수정 범위 (`app/diagnosis.py`, `app/adapter.py`)

| 파일 | 함수 | 최소 수정 내용 |
|---|---|---|
| `app/diagnosis.py` | `_sanitize_http_url(url)` | 신규 헬퍼 (~8줄): `http://` 또는 `https://` URL만 허용, 그 외 `None` |
| `app/diagnosis.py` | `_parse_category_citations()` | `domains[:12]`로 확장, 각 도메인에 정제된 `urls[:3]`(`url, title, responses, rate`)와 `models` 보존 |
| `app/diagnosis.py` | `_aggregate_entity_source_domains()` | 신규 헬퍼 (~12줄): `overview.sources[]`에서 정규화된 `domain -> answers` 딕셔너리 반환 |
| `app/diagnosis.py` | `_build_source_comparison()` | `category_top_domains`에 `me_answers`, `rival_answers`, `presence_status` 추가 + 평탄화된 `cited_pages` 반환 |
| `app/adapter.py` | `GenRankAdapter.get_citations()` (Mock/Live) | `urls: int | None = 3` 선택 파라미터 추가 (LiveAdapter에서 `urls` 설정 시 쿼리스트링 포함; 실 API 형식 확인 후 확정) |

---

## 5. 확산 카드 (공유용 VS 카드 · 확산 20점 대응)

### VS 카드 구성 (1080×1080 정사각형 기본 — SNS·메신저·월요 보고 범용)

```
┌────────────────────────────────────────────────────────┐
│ [뺏긴 질문 되찾기 · 주간 미션 카드]   2026-12-13 주  [예시*] │
├────────────────────────────────────────────────────────┤
│   [내 브랜드]             VS             [경쟁사]        │
│    햇살치킨                             달빛치킨          │
│   12/60회 (20.0%)                     36/60회 (60.0%)   │
│              카테고리: 외식 프랜차이즈 · 치킨              │
├────────────────────────────────────────────────────────┤
│  ┌──────────────────┐   ┌────────────────────────────┐ │
│  │  뺏긴 질문         │   │  대표 뺏긴 질문 (완전 뺏김)   │ │
│  │    5개            │   │  "소자본 치킨 프랜차이즈      │ │
│  │  (완전 뺏김 2개)   │   │   창업 브랜드 비교해줘"       │ │
│  └──────────────────┘   │  우리 0/10 vs 경쟁사 7/10    │ │
│                         └────────────────────────────┘ │
├────────────────────────────────────────────────────────┤
│  ▶ 이번 주 미션 (선택됨) · [지도·디렉토리] · 쉬움 · 30분   │
│  지도·플레이스·업종 디렉토리의 공식명·대표 메뉴·매장 정보 점검  │
├────────────────────────────────────────────────────────┤
│  📍 지역 배지: 서울 +5계단 강세(전국 11위→6위) · 부산 미집계  │  ← 지역 데이터 없으면 영역 자동 생략
├────────────────────────────────────────────────────────┤
│  출처: GenRank.com · AI 추천 순위는 품질·판매 순위가 아닙니다  │
└────────────────────────────────────────────────────────┘
  (* mock 모드일 때만 우상단 주황색 '예시 데이터' 배지 + 하단 예시 문구 표시)
```

- **건강한 브랜드(미션 0개)일 때 카드 변형**: 중앙 임팩트 박스가 `"뺏긴 질문 0개 · 방어 성공"` 녹색 테마로 전환되며, 하단 미션 슬롯은 `"이번 주 목표: 현재 포함률 방어 및 주간 추적"`으로 표시된다.

### 렌더링 방식 (외부 라이브러리 0개 — 순수 SVG + HTML5 Canvas 2D)

1. **화면 미리보기 — 순수 인라인 SVG**:
   - 기존 `static/app.js`의 `createSvgEl()` 패턴을 그대로 재사용해 `viewBox="0 0 1080 1080"` 인라인 SVG를 DOM에 렌더링한다.
   - 사용자가 미션 보드에서 다른 미션을 선택하거나 완료 체크하면 VS 카드 미리보기의 "이번 주 미션" 영역이 **즉시 동기화**된다.
2. **이미지 저장 — HTML5 Canvas 2D 직접 드로잉 → PNG 다운로드**:
   - **왜 SVG-to-Image 변환이 아닌 Canvas 2D 직접 드로잉인가?**
     - SVG 문자열을 `Blob` → `Image` → `Canvas`로 변환하는 방식은 Safari/모바일 브라우저에서 한글 시스템 폰트 렌더링 누락이나 `<foreignObject>` 보안 taint 오류(`SecurityError`)가 잦다.
     - 카드 데이터 객체(`buildShareCardModel(payload, selectedMission)`)를 SVG 미리보기와 Canvas 2D 렌더러가 **공유**하고, `[PNG 이미지 저장]` 클릭 시 오프스크린 `<canvas width="1080" height="1080">`에 순수 `ctx.fillRect` / `roundRect` / `fillText`(자동 줄바꿈 헬퍼 포함)로 직접 그려 `canvas.toBlob("image/png")` → `<a download="genrank-mission-{me}-vs-{rival}-{week}.png">`로 저장한다.
   - 외부 폰트·외부 이미지를 전혀 로드하지 않으므로 CORS taint 발생 확률이 0%이며, 모든 브라우저에서 오프라인으로도 동작한다.
3. **공유 액션 4종**:
   - `[PNG 이미지 저장]`: 파일 다운로드
   - `[이미지 복사]`: `navigator.clipboard.write([new ClipboardItem({"image/png": blob})])` (미지원 브라우저에서는 버튼 자동 숨김 또는 안내)
   - `[대결 링크 복사]`: `?me={me_id}&rival={rival_id}&category={cat_key}` URL 복사
   - `[텍스트 요약 복사]`: 기존 `copySummary()`를 미션 보드 형식(뺏긴 질문 수 + 이번 주 미션 + 분모 + 출처 + 고지)으로 업그레이드

### 확산 20점 심사 기준 대응 논리

1. **공유할 이유(Intrinsic Shareability)**: "우리 회사 AI 점수 20점" 같은 진단 결과는 외부 공유 동기가 낮다. 반면 **"우리 vs 경쟁사 VS 카드 + 이번 주 반격 미션 1개"**는 (a) 1인 마케터가 월요일 팀 슬랙·카톡방에 "이번 주에 이 질문 되찾습니다" 업무 공유 카드로 바로 쓸 수 있고, (b) 업종 커뮤니티·SNS에서 "우리 동네에선 우리가 앞서는데 AI에선 뺏기고 있네"라는 대화 소재가 된다.
2. **원클릭 재현(Viral Loop)**: 공유 링크(`?me=...&rival=...&category=...`)로 들어온 사람이 즉시 같은 대결 보드를 보고 자기 브랜드로 바꿔볼 수 있다.
3. **자체 완결적 출처·정확성 보호**: 이미지가 메신저·SNS로 2차 확산되더라도 이미지 안에 `출처: GenRank.com`, 측정 주, 분모(`mentions/trials`), 비품질 고지, 예시 배지(mock 시)가 모두 포함되어 라이선스·정확성 조건을 깨지 않는다.
4. **영상 트랙 시너지**: 30초 숏폼 영상 트랙의 핵심 시각 장면에 동일한 VS 카드 포맷을 연결해 두 트랙이 서로를 알리는 구조를 만든다.

---

## 6. 지역 역전 배지 (Regional Reversal Badge)

### 전국 vs 지역 순위 격차 표시 규칙 (`_build_region_badges()`)

원재료: 전국 순위 `evidence.ranking.me.rank` (`nat_me`), `evidence.ranking.rival.rank` (`nat_rival`) 및 지역별 목록 `evidence.regions[]` (`me_rank`, `rival_rank`, `region_name`, `region_slug`, `status`). 추가 API 호출 없이 계산한다.

| 배지 코드 | 판정 조건 | 배지 문구 예시 | 시각 톤 |
|---|---|---|---|
| `local_win` (**지역 역전**) | 전국에서는 우리가 경쟁사보다 뒤(`nat_me is None` OR (`nat_rival is not None` AND `nat_me > nat_rival`))인데, 해당 지역에서는 우리가 앞설 때(`me_rank is not None` AND (`rival_rank is None` OR `me_rank < rival_rank`)) | `우리 동네에선 이긴다 · 부산 2위 (경쟁사 5위 · 전국 11위)` | 녹색 강조 (최우선) |
| `local_strong` (**거점 강세**) | `local_win`은 아니지만, 전국 순위 대비 해당 지역 순위가 **3계단 이상 높을 때**(`nat_me is not None` AND `me_rank is not None` AND `(nat_me - me_rank) >= 3`) | `서울 거점 강세 · 전국 11위 → 서울 6위 (+5계단)` | 청색 |
| `local_missing` (**지역 사각지대**) | 경쟁사는 해당 지역 순위가 있는데 우리는 미집계(`me_rank is None` AND `rival_rank is not None`) | `부산 미집계 · 경쟁사 3위` | 적색 |
| `local_weak` (**지역 열세**) | 해당 지역에서 경쟁사보다 5계단 이상 뒤처지거나(`me_rank - rival_rank >= 5`), 전국보다 5계단 이상 뒤처질 때(`me_rank - nat_me >= 5`) | `대구 열세 · 우리 15위 vs 경쟁사 2위` | 황색 |

- **대표 배지 노출 규칙**:
  - 보드 상단 스트립: 최대 **3개** 노출 (우선순위: `local_win` → `local_strong` → `local_missing` → `local_weak`, 같은 등급 내에서는 격차가 큰 순).
  - 공유용 VS 카드: 공간 효율을 위해 가장 대비가 선명한 최대 **2개**(`local_win` 또는 `local_strong` 1개 + `local_missing` 또는 `local_weak` 1개) 표시.
  - Mock 데이터(`햇살치킨` vs `달빛치킨`) 실제 적용 결과:
    - 전국: 햇살치킨 11위 vs 달빛치킨 2위
    - 서울(6위 vs 2위) → `local_strong` (`서울 거점 강세 · 전국 11위 → 서울 6위`)
    - 경기(8위 vs 2위) → `local_strong` (`경기 거점 강세 · 전국 11위 → 경기 8위`)
    - 부산(없음 vs 3위) → `local_missing` (`부산 미집계 · 경쟁사 3위`)
    - 대구(15위 vs 2위) → `local_weak` (`대구 열세 · 우리 15위 vs 경쟁사 2위`)

### 지역 데이터 없을 때 처리 (`evidence.regions == []`)

- GenRank 지역 인덱스는 지역 측정 대상 leaf 카테고리에만 존재하며, 전국 전용 카테고리에서는 `overview.regions`가 빈 배열이다.
- **처리 원칙**:
  1. 보드 상단의 지역 역전 배지 스트립 컨테이너는 `hidden` 처리한다 (빈 박스나 오류 표시 금지).
  2. 공유용 VS 카드에서도 지역 배지 영역을 생략하고 나머지 블록을 균형 있게 배치한다.
  3. 하단 상세 근거 패널의 `지역별 순위` 영역에만 `"이 카테고리는 전국 단위 측정만 제공되어 지역별 비교 데이터가 없습니다."` 1줄 안내를 표시한다.

---

## 7. 데이터 매핑 표 (코드 검증 기준)

> 아래 표의 기존 필드는 `app/diagnosis.py`, `app/server.py`, `app/adapter.py`, `docs/API_NOTES.md`를 직접 읽어 확인한 실제 키만 기록했다. 현재 코드에 없는 항목은 전부 **"없음 — 추가 호출/엔진 수정 필요"**로 명시한다.

| 화면 영역 | 화면 요소 | 대응 필드 (정확한 경로) | 상태 / 비고 |
|---|---|---|---|
| **공통 메타** | 동작 모드 (mock/live), 기준 주, 런 상태, 캐시 여부, 출처 | `/api/diagnose` → `mode`, `week_start`, `run_status`, `stale`, `source` | **있음** (`app/server.py` L352-360) |
| **브랜드 검색** | 후보 목록(이름, 카테고리, 웹사이트, 4주 포함률) | `/api/search` → `entities[]{id, slug, name, website, categories, score_summary{inclusion_rate_4w, mentions_4w, trials_4w}}` | **있음** (`app/server.py` L270-278) |
| **보드 헤더** | 비교 브랜드 쌍 & 카테고리명 | `diagnosis.me{id, name, slug}`, `diagnosis.rival{id, name, slug}`, `diagnosis.category{key, name}` | **있음** (`app/diagnosis.py` L1261-1276) |
| **보드 헤더** | 4주 포함률 격차 (분모 병기) | `diagnosis.evidence.ranking.{me,rival}{inclusion_rate_4w, mentions_4w, trials_4w, rank, total, rank_change}` | **있음** (`app/diagnosis.py` L1281-1308) |
| **보드 헤더** | 뺏긴 질문 총 개수 | `diagnosis.evidence.missing_questions.length` | **있음** (`app/diagnosis.py` L1317) |
| **보드 헤더** | 지역 역전 배지 스트립 | `diagnosis.region_badges[]` *(원재료: `evidence.ranking.{me,rival}.rank` + `evidence.regions[]`)* | **없음 — 엔진 수정 필요** (`_build_region_badges()` 추가, 추가 API 호출 없음) |
| **미션 카드** | 질문 원문, 슬러그, 우리/경쟁사 mentions·trials·rate, gap | `diagnosis.evidence.missing_questions[]{slug, text, me_mentions, me_trials, me_rate, rival_mentions, rival_trials, rival_rate, gap}` | **있음** (`app/diagnosis.py` L450-465) |
| **미션 카드** | 질문 의도(`intent`, `intent_label`) | `diagnosis.evidence.missing_questions[]{intent, intent_label}` | **부분 없음 — 추가 호출/엔진 수정 필요** (실 API `overview.questions[]`에 `intent` 없음 → `GET /categories/{key}/questions` +1 캐시 호출 + 텍스트 휴리스틱 폴백 필요) |
| **미션 카드** | 질문별 우리 상위 10개 포함 여부 (`me_in_top10`) | `diagnosis.missions[].me_in_top10` | **없음 — 엔진 수정 필요** (`_build_missing_questions`가 미존재 시 `0` 대입 중, 추정 여부 플래그 추가) |
| **미션 카드** | 질문별 경쟁사만 언급된 AI 모델 목록 | `diagnosis.missions[].rival_only_models[]` *(원재료: `overview.questions[].models[]`)* | **없음 — 엔진 수정 필요** (`_question_counts`가 합산만 하고 모델 리스트를 버림, 추가 API 호출 없음) |
| **미션 카드** | 뺏긴 정도 등급, 이번 주 행동 1개, 관찰 근거, 난이도/예상시간, 연결 출처 유형·도메인 | `diagnosis.missions[]{id, card_kind, steal_grade, steal_grade_label, target_source_type, target_source_label, target_domains, action_title, action_detail, observation_basis, difficulty, estimated_time}` | **없음 — 엔진 수정 필요** (`_build_missions()` 추가) |
| **미션 카드** | 선택 상태, 완료 체크, 1줄 메모, 기준선 스냅샷 | 브라우저 `localStorage["genrank_mission_board_v1"]` | **없음 — 프론트엔드 저장소 구현 필요** (서버 계정 없음 전제) |
| **주간 재측정 판정** | 현재 측정 주의 전체 질문 수치 맵 (탈환 질문 포함) | `diagnosis.question_snapshots` (`slug -> {me_mentions, me_trials, me_rate, rival_mentions, rival_trials, rival_rate, me_in_top10}`) | **없음 — 엔진 수정 필요** (`missing_questions`에서 사라진 탈환 질문 판정을 위해 양쪽 `overview.questions` 합집합 노출 필요, 추가 API 호출 없음) |
| **주간 재측정 판정** | 현재 측정 주의 방법론 버전 | `diagnosis.methodology_version` *(원재료: `evidence.ranking.trend.me[-1].methodology_version`)* | **부분 있음 — 엔진 수정 필요** (`trend`가 비어 있으면 `null`, 최상위 편의 필드 노출 필요) |
| **주간 재측정 판정** | Mock 모드 차주 시뮬레이션 데이터 | `/api/diagnose?simulate_next=1` (mock 모드 전용) | **없음 — 어댑터/서버 수정 필요** (`app/mock_data.py` + `app/server.py` mock 분기) |
| **방어 모드 (0개)** | 경쟁사 추격 주시 질문 & 상위 동시언급 대결 후보 | `diagnosis.defense_info{watch_questions[], suggested_rivals[]}` *(원재료: 양쪽 `overview.questions[]` + `me_overview.co_mentions[]`)* | **없음 — 엔진 수정 필요** (추가 API 호출 없음) |
| **출처 역추적** | 출처 유형별 우리 vs 경쟁사 인용 격차 & 분모 | `diagnosis.evidence.source_comparison.{by_type[], category_answers_total, denominator_note}` | **있음** (`app/diagnosis.py` L599-609) |
| **출처 역추적** | 도메인별 대표 페이지 URL (`urls[{url, title, responses}]`) 및 `models` | `diagnosis.evidence.source_comparison.category_top_domains[].urls[]` & `diagnosis.cited_pages[]` | **없음 — 엔진 수정 필요** (현재 `_parse_category_citations()`가 `urls`·`models` 버림 + `LiveAdapter.get_citations()` `urls` 파라미터 확인 필요) |
| **출처 역추적** | 도메인별 우리/경쟁사 인용 건수 및 타깃 상태 (`presence_status`) | `diagnosis.evidence.source_comparison.category_top_domains[]{me_answers, rival_answers, presence_status}` *(원재료: `overview.sources[]`)* | **없음 — 엔진 수정 필요** (현재 `_aggregate_entity_sources`가 도메인명을 버림, 추가 API 호출 없음) |
| **출처 역추적** | 특정 URL 페이지 본문 내 우리 브랜드 실제 등재 여부 | API 미제공 | **없음 — API 미제공** (크롤링 불가, 사용자가 외부 링크를 열어 직접 확인) |
| **출처 역추적** | 특정 질문 1개 전용 인용 URL 목록 | `GET /questions/{slug}/results`에만 존재 | **미사용 결정** (질문별 호출 시 쿼터 증가·원본 답변 미사용 원칙 유지, 카테고리 단위 대표 출처로 명시) |
| **상세 근거 패널** | 누락 유형 5종 + healthy 판정 | `diagnosis.omission_types[]{code, label, severity, summary, evidence}` | **있음** (`app/diagnosis.py` L1279) |
| **상세 근거 패널** | 4주 추세 차트·표 & 방법론 단절 경고 | `diagnosis.evidence.ranking.trend{me[], rival[], me_direction, methodology_breaks[]}` | **있음** (`app/diagnosis.py` L1310-1315) |
| **상세 근거 패널** | AI 서비스별 mentions/trials 표 & 사각지대 | `diagnosis.evidence.surfaces[]{model_id, name, role, weight, me_mentions, me_trials, me_rate, rival_mentions, rival_trials, rival_rate, is_blind_spot}` | **있음** (`app/diagnosis.py` L1316) |
| **상세 근거 패널** | 지역별 순위 카드 | `diagnosis.evidence.regions[]{region_slug, region_name, me_rank, rival_rank, total, week_start, status}` | **있음** (`app/diagnosis.py` L1319) |
| **고지/부분데이터** | 부분 누락 안내 & 비품질/비인과 고지 | `diagnosis.is_partial`, `diagnosis.partial[]`, `diagnosis.notices[]` | **있음** (`app/diagnosis.py` L1321-1323) |

---

## 8. 화면 구조 (기존 Static UI 재배치)

### 전체 페이지 와이어프레임 (위 → 아래)

1. **모드 안내 배너** (`#mode-banner`): mock 모드 시 황색 경고 배지, live 모드 시 청색 실데이터 배지.
2. **히어로** (`.hero`):
   - Eyebrow: `주간 AI 노출 액션 보드` + 우측 기준 주 칩 & `출처: GenRank.com` 칩.
   - 타이틀: `뺏긴 질문 되찾기 — 이번 주 미션 보드`
   - 서브카피: 1줄 설명 ("경쟁사에게 뺏긴 AI 질문을 주간 미션으로 고르고, AI가 읽은 출처 페이지를 점검한 뒤 다음 주 측정으로 변화를 확인합니다.")
3. **브랜드 대결 입력 카드** (`.input-card`):
   - 내 브랜드 / 경쟁사 검색 + 카테고리 선택 + 스왑 버튼 유지.
   - 실행 버튼 문구: `[이번 주 미션 보드 열기]`.
   - Mock 빠른 체험 버튼 2개: `[미션 보드 체험 (햇살치킨 vs 달빛치킨)]`, `[방어 모드 체험 (달빛치킨 vs 햇살치킨)]`.
4. **결과 영역 (`#board-section`, 기존 `#report-section` 대체)**:
   - **4-A. 주간 미션 보드 헤더 카드**:
     - 대결 브랜드 칩(`내 브랜드 VS 경쟁사` + 카테고리) + 우측 액션(`[VS 카드 저장]`, `[대결 링크 복사]`).
     - 핵심 지표 3칸 KPI: ① `뺏긴 질문 N개` ② `4주 포함률 격차 (분모 병기)` ③ `이번 주 미션 진행 (완료/선택)`.
     - **지역 역전 배지 스트립** (데이터 있을 때만 표시).
     - **이전 주 미션 재측정 스코어보드** (저장된 이전 주 미션이 있을 때 최상단 강조; mock 모드에서는 `[다음 주 재측정 시뮬레이션 보기]` 토글 버튼 배치).
   - **4-B. 이번 주 미션 보드 (메인 섹션 1)**:
     - 필터 바: `전체` / `완전 뺏김` / `이번 주 선택` / `완료됨`.
     - 미션 카드 그리드 (1열 카드 스택, 기본 3장 + 더 보기).
     - 미션 0개일 때: **방어 모드 화면** + `[더 강한 경쟁사와 대결하기]` 원클릭 버튼.
   - **4-C. 출처 역추적 — "AI가 실제로 읽은 페이지" (메인 섹션 2)**:
     - 출처 유형 필터 칩 + 타깃 우선 정렬된 대표 URL 리스트 + 외부 확인 링크.
     - 미션 카드에서 `"연결된 출처 페이지 보기"` 클릭 시 해당 유형 필터를 자동 적용해 이 섹션으로 부드럽게 스크롤.
   - **4-D. 공유용 VS 확산 카드 (메인 섹션 3)**:
     - 좌측(모바일 상단): 1080×1080 비율 인라인 SVG 미리보기.
     - 우측(모바일 하단): 카드에 넣을 대표 미션 선택 셀렉트 + `[PNG 이미지 저장]`, `[이미지 복사]`, `[대결 링크 복사]`, `[텍스트 요약 복사]`.
   - **4-E. 상세 근거 패널 (접이식/탭 섹션)**:
     - 기본 접힘 상태 헤더: `"상세 근거 데이터 펼치기 (4주 순위 추세 · AI 서비스별 · 출처 그래프 · 지역 · 누락 유형)"` (클릭 시 펼침, 또는 4개 탭 전환).
     - 탭 1 `4주 추세`: 기존 KPI 4칸 + `renderTrendChart()` + 방법론 단절 경고 + 주차 표.
     - 탭 2 `AI 서비스별`: 기존 `#surface-table` (사각지대 하이라이트 유지).
     - 탭 3 `출처·지역 상세`: 기존 `renderSourceChart()` + `#source-table` + `#regions-grid`.
     - 탭 4 `규칙 판정 요약`: 기존 `omission_types` 카드(진단 엔진 판정 근거 보존).
   - **4-F. 고지 및 출처 카드 + 푸터**: `notices[]`, `출처: GenRank.com`, 기준 주, mock 안내.

### 기존 UI 요소 유지 / 제거 / 변형 판단표

| 기존 요소 (`static/index.html`, `app.js`) | 판단 | 이유 및 변경 방향 |
|---|---|---|
| 모드 배너 (`#mode-banner`) | **유지** | mock/live 구분은 정확성·라이선스 필수 요건 |
| 브랜드 검색·선택·카테고리·스왑 폼 | **유지 + 소폭 강화** | URL 쿼리 딥링크(`?me=&rival=&category=`) 자동 실행 추가 |
| 진단 판정 도장 스탬프 (`#report-verdict-stamp`, "누락 징후 관찰") | **제거** | 전형적인 '진단서' 첫인상을 만드는 핵심 요소. 대신 `뺏긴 질문 N개` + `미션 진행률` + `지역 역전 배지`로 대체 |
| 누락 유형 판정 카드 (`#omission-cards`) | **하단 재배치 (강등)** | 상단 노출 시 진단서로 보임. 하단 상세 근거 패널의 `규칙 판정 요약` 탭으로 이동해 엔진 가치는 보존 |
| 이번 주 점검 처방 (`#prescription-list`) | **변형 (흡수)** | 정적 텍스트 3개 대신, 질문별 미션 카드의 "이번 주 행동 1개"와 체크리스트로 흡수 (질문 누락 없을 때만 보완 미션으로 활용) |
| 빠지는 질문 목록 (`#missing-questions-box`) | **변형 (승격)** | 단순 리스트에서 서비스의 주인공인 **인터랙티브 미션 카드 보드**로 승격 |
| 4주 순위 추세 SVG 차트 (`renderTrendChart`) | **유지 (재배치)** | 방법론 단절선 포함 완성도 높은 시각화. 상세 근거 패널 `4주 추세` 탭에서 그대로 재사용 |
| 출처 유형 비교 가로 막대 SVG 차트 (`renderSourceChart`) | **유지 (재배치)** | 데이터 활용 20점 증빙 핵심. 상세 근거 패널 `출처·지역 상세` 탭에서 유지하고, 상단에는 신규 `AI가 읽은 대표 페이지` 역추적 패널 배치 |
| AI 서비스별 표 (`#surface-table`) | **유지 (재배치)** | 사각지대 근거 증빙. 상세 근거 패널 `AI 서비스별` 탭 유지 + 미션 카드에 질문별 AI 칩 연동 |
| 지역별 순위 카드 (`#regions-grid`) | **유지 + 상단 요약 신설** | 상세 목록은 하단 유지, 핵심 역전/강세/미집계만 **지역 역전 배지**로 최상단 승격 |
| 진단 요약 복사 (`#btn-copy-summary`) | **변형 (확장)** | VS 확산 카드 섹션의 `[PNG 이미지 저장]`, `[이미지 복사]`, `[대결 링크 복사]`, `[텍스트 요약 복사]` 4종 세트로 확장 |

---

## 9. 시연 영상 흐름 (개발 시연 영상 필수 요건 대응 · 75초)

> **촬영 원칙**: 실제 동작 중인 웹 화면 녹화(16:9 데스크톱 중심 + 모바일 반응형 인서트 1컷), 실제 마우스 클릭·입력·스크롤·다운로드 움직임 포함(정지 슬라이드 이동 금지), API 키·환경변수·터미널 민감 정보 노출 금지, 경쟁 브랜드 비하 표현 금지, 모든 숫자 화면에 `출처: GenRank.com`과 기준 주 노출.

| 구간 | 시간 | 화면 구성 및 실제 동작 | 자막 / 내레이션 핵심 메시지 |
|---|---|---|---|
| **1. 오프닝 & 입력** | 0–10초 | 메인 화면 진입 → 실데이터 모드 배지 및 기준 주 확인 → 내 브랜드·경쟁사 검색 후 후보 클릭 → `[이번 주 미션 보드 열기]` 클릭 | "AI 추천에서 경쟁사에게 뺏긴 질문, 점수만 보고 끝내지 말고 이번 주 미션으로 되찾습니다." |
| **2. 뺏긴 질문 & 지역 배지** | 10–22초 | 미션 보드 로드 → 상단 `뺏긴 질문 N개`·`4주 포함률 격차(분모 병기)`·`지역 역전 배지` 하이라이트 → 스크롤하며 `완전 뺏김`·`추격 가능` 미션 카드 확인 | "경쟁사는 10번 중 7번 불리는데 우리는 0번인 질문이 미션 카드가 됩니다. 전국과 지역 순위 격차도 한눈에 봅니다." |
| **3. 미션 선택 & 출처 역추적** | 22–38초 | 1순위 미션 카드에서 `[이번 주 미션 담기]` 클릭 → `[연결된 출처 페이지 보기]` 클릭해 출처 역추적 패널로 스크롤 → `경쟁사만 인용` 배지가 붙은 대표 URL 확인 → 하단 상세 근거 패널 펼쳐 4주 추세 차트·AI 사각지대 표 3초간 확인 | "AI가 실제로 인용한 대표 페이지까지 역추적해 이번 주 점검할 1가지를 정합니다. 4주 추세·AI별·출처·지역 근거도 바로 확인합니다." |
| **4. 완료 체크 & 다음 주 재측정** | 38–52초 | 미션 카드 `[실행 완료 체크]` 클릭 + 1줄 메모 입력(localStorage 저장) → (mock 예시 배지 명시 화면 전환) `[다음 주 재측정 시뮬레이션 보기]` 클릭 → `탈환 성공 · 0/10 → 6/10` 및 `방법론 변경 시 판정 보류` 배지 시연 | "점검 완료를 체크하면 기준선이 저장되고, 다음 주 GenRank 측정에서 분모와 포함률 변화로 승패를 판정합니다. 방법론이 바뀌면 비교를 자동 보류합니다." |
| **5. VS 확산 카드 저장** | 52–65초 | 공유용 VS 카드 섹션으로 이동 → 대표 미션 변경 시 SVG 카드 즉시 갱신 확인 → `[PNG 이미지 저장]` 클릭 → 저장된 PNG 이미지 뷰어로 열어 선명한 카드·출처 표기 확인 | "결과는 팀 공유·SNS용 VS 카드로 바로 이미지 저장됩니다." |
| **6. 방어 모드 & 클로징** | 65–75초 | 건강한 브랜드(미션 0개) 방어 모드 및 `[더 강한 경쟁사와 대결하기]` 버튼 3초 표시 → 하단 `출처: GenRank.com` + 비품질 고지 강조하며 마무리 | "없는 문제는 지어내지 않고, 매주 월요일 다시 여는 AI 노출 미션 보드. 출처: GenRank.com." |

---

## 10. 구현 계획 (다음 세션 실행 가이드)

다음 세션 구현자는 아래 순서대로 진행하면 기존 테스트를 깨뜨리지 않고 점진적으로 미션 보드를 완성할 수 있다.

### 작업 순서 및 파일별 수정 범위

#### Step 1. 어댑터 및 예시 데이터 확장
1. **`app/adapter.py`** (약 +35줄)
   - `GenRankAdapter.get_citations(category_key, week=None, limit=20, urls: int | None = 3)` 시그니처 통일.
   - `LiveAdapter.get_citations`: `urls`가 `None`이 아니면 쿼리 파라미터에 전달 (※ 구현 직후 실 API 키로 `/categories/{key}/citations` 응답의 `urls` 유무 1회 검증).
   - `GenRankAdapter.get_category_questions(category_key, limit=50)` 추상 메서드 추가:
     - `MockAdapter`: `mock_data.MOCK_CATEGORY_QUESTIONS.get(category_key, {"questions": []})` 반환.
     - `LiveAdapter`: `GET /categories/{safe_key}/questions?language=ko&limit=50` 호출(TTL 6시간 캐시).
2. **`app/mock_data.py`** (약 +90줄)
   - `MOCK_CITATIONS[MOCK_CATEGORY_KEY]["domains"]` 각 도메인에 대표 `urls` 2개씩 보강(출처 역추적 화면 검증용).
   - `MOCK_CATEGORY_QUESTIONS`: mock 질문 6개의 `slug`/`intent` 정의 추가.
   - `MOCK_NEXT_WEEK_OVERVIEWS`: mock 모드 전용 차주 시뮬레이션(`week_start: "2026-12-20"`) 예시 데이터 추가 — 1개 질문은 탈환(`0/10 → 6/10`), 1개 질문은 추격(`1/10 → 3/10`), 1개 질문은 제자리(`0/10 → 0/10`) 시나리오 포함.

#### Step 2. 진단·미션 엔진 확장
3. **`app/diagnosis.py`** (약 +280줄)
   - 기존 `diagnose()`의 모든 반환 키와 동작을 **100% 하위 호환 유지**.
   - `diagnose()` 시그니처에 선택 인자 `category_questions: dict[str, Any] | None = None` 추가 (기본 `None`이므로 기존 호출부·테스트 무수정 통과).
   - 신규/수정 내부 함수:
     - `_sanitize_http_url(url)`: `http://`·`https://` 화이트리스트 검증.
     - `_infer_intent_from_text(text)`: 한국어 키워드 기반 `intent` 추론 폴백.
     - `_extract_question_models(q)`: 질문별 모델 언급 맵 추출 (`rival_only_models` 산출용).
     - `_build_missing_questions(me_ov, rival_ov, cat_q_map=None)`: `me_in_top10`, `intent_inferred`, `rival_only_models` 필드 추가.
     - `_build_question_snapshots(me_ov, rival_ov)`: 양쪽 `overview.questions` 합집합 `slug -> {me_mentions, me_trials, me_rate, rival_mentions, rival_trials, rival_rate, me_in_top10}` 딕셔너리 생성 (재측정 탈환 판정용).
     - `_parse_category_citations(citations)`: `domains[:12]`, `urls[:3]`(정제 + `rate`), `models` 보존.
     - `_aggregate_entity_source_domains(overview)`: 도메인 정규화(`lower`, `www.` 제거) 후 `domain -> answers` 집계.
     - `_build_source_comparison(...)`: `category_top_domains`에 `me_answers`, `rival_answers`, `presence_status` 추가 + 평탄화·정렬된 `cited_pages[:10]` 반환.
     - `_build_region_badges(me_rank, rival_rank, regions)`: 전국 대비 지역 역전/강세/미집계/열세 배지 리스트 생성.
     - `_build_missions(...)`: `missing_questions` → 최대 5개 미션 카드(등급·출처 타깃·행동 1개·난이도·관찰 근거) 생성. 질문 누락 없으나 누락 유형 있을 시 보완 미션 1~2개 생성.
     - `_build_defense_info(me_ov, rival_ov, rival_entity)`: 건강한 브랜드용 방어 주시 질문(`watch_questions[:2]`) 및 상위 동시언급 추천 경쟁사(`suggested_rivals[:2]`) 생성.
   - `diagnose()` 반환 딕셔너리에 최상위 키 5개 추가:
     - `missions`, `cited_pages`, `region_badges`, `defense_info`, `question_snapshots`, `methodology_version` (총 6개 신규 키).

#### Step 3. 웹 서버 연결
4. **`app/server.py`** (약 +35줄)
   - `_handle_diagnose()`에서:
     - `get_citations(category_key, urls=3)` 호출.
     - `get_category_questions(category_key)` 호출 (`GenRankAuthError` 외 오류는 `extra_partial.append("category_questions_fetch_failed")` 후 계속 진행).
     - `simulate_next=1` 쿼리 파라미터 처리: **`self.server.mode == "mock"`일 때만** `MOCK_NEXT_WEEK_OVERVIEWS`를 사용하고 응답 JSON에 `"simulated_next_week": True`, `"week_start": "2026-12-20"` 반환 (live 모드에서는 무시).
     - `diagnose(..., category_questions=category_questions)` 전달.

#### Step 4. 프론트엔드 미션 보드 UI 구현
5. **`static/index.html`** (약 +110줄 / 구조 재배치)
   - 히어로 카피 개편, 보드 헤더(KPI 3종 + 지역 역전 배지 + 주간 재측정 스코어보드), 미션 보드 섹션(필터 + 카드 리스트 + 방어 모드), 출처 역추적 섹션, VS 확산 카드 섹션, 하단 탭/접이식 상세 근거 패널 마크업 구성.
6. **`static/app.js`** (약 +650줄 추가, 기존 렌더링 일부 재배치)
   - `MissionStore`: `localStorage` CRUD, 모드/쌍 키 격리, 50건 상한, 폴백 처리.
   - `isMethodologyContinuous(v1, v2)` & `judgeMission(saved, payload)`: 섹션 2의 다음 주 승패 판정 로직 구현.
   - `renderMissionBoard()`: 미션 카드, 필터, 선택/완료 체크, 1줄 메모, 방어 모드 + 경쟁사 교체 버튼.
   - `renderRegionBadges()`: 지역 역전 배지 스트립 (빈 배열 시 자동 숨김).
   - `renderCitedPages()`: AI가 읽은 대표 페이지 목록, 출처 유형 필터, 타깃 배지, 안전 링크.
   - `buildShareCardModel()` + `renderShareCardSvg()` + `renderShareCardCanvasAndDownload()`: 1080×1080 순수 SVG 미리보기 + Canvas 2D PNG 다운로드 + 이미지 복사 + 딥링크 URL 복사.
   - URL 쿼리(`?me=&rival=&category=`) 초기 자동 로드 및 상세 근거 탭 전환(기존 `renderTrendChart`, `renderSourceChart` 그대로 호출).
7. **`static/style.css`** (약 +320줄 추가)
   - 미션 카드(등급별 컬러바 `critical`/`high`/`medium`, 우리 vs 경쟁사 포함률 비교 막대, 완료 체크 스타일), 주간 판정 배지(`reclaimed`/`gained`/`unchanged`/`slipped`/`paused`), 지역 역전 배지, 출처 역추적 리스트, VS 카드 프리뷰 레이아웃, 상세 근거 탭/아코디언 반응형 스타일(360px 모바일 ~ 960px 데스크톱).

#### Step 5. 테스트 추가 및 검증
8. **`tests/test_diagnosis.py`** (약 +180줄, 신규 단위 테스트 10개 이상)
   - `test_parse_citations_preserves_urls_and_sanitizes_schemes`: `urls` 보존 및 `javascript:` URL 제거 검증.
   - `test_source_comparison_domain_presence_status`: `rival_only`, `behind`, `weak_type`, `shared` 분류 및 `cited_pages` 우선 정렬 검증.
   - `test_missions_generation_grades_and_sorting`: `critical` > `high` > `medium` 등급 분류, 정렬, 최대 5개 상한 검증.
   - `test_missions_action_diversity_and_non_causal_guard`: 금지 인과 표현(`원인입니다`, `올라갑니다`, `보장합니다` 등) 미포함 + 관찰 문구 포함 검증.
   - `test_missions_live_shape_intent_inference_and_category_questions`: 실데이터(`intent` 없음)에서 `category_questions` 매칭 및 한국어 키워드 폴백 검증.
   - `test_missions_empty_for_healthy_and_defense_info_populated`: 건강한 브랜드는 `missions == []`, `defense_info.suggested_rivals` 정상 생성 검증.
   - `test_region_badges_win_strong_missing_weak_and_empty`: 전국 vs 지역 역전(`local_win`), 강세(`local_strong`), 미집계(`local_missing`), 열세(`local_weak`), 빈 지역(`[]`) 검증.
   - `test_question_snapshots_includes_recovered_questions`: `missing_questions`에 없는 질문도 `question_snapshots`에 포함되어 재측정 탈환 판정 가능함을 검증.
   - `test_backward_compatibility_existing_keys_unchanged`: 기존 `diagnose()` 반환 스키마 호환 검증.
9. **`tests/test_adapter.py`** (약 +40줄)
   - `get_citations(..., urls=3)` 쿼리스트링 전송 검증.
   - `get_category_questions()` Mock/Live 캐시 및 오류 처리 검증.
10. **`tests/test_server.py`** (신규, 약 +110줄)
    - `/api/diagnose` 응답에 `missions`, `cited_pages`, `region_badges`, `question_snapshots` 포함 검증.
    - `simulate_next=1`이 mock 모드에서만 `simulated_next_week: True`로 동작하고 live 모드에서는 무시됨을 검증.
    - `category_questions` 호출 실패 시 `partial`에 기록되고 200 정상 응답(graceful degradation) 검증.

### 구현 규모 총괄 추정

| 구분 | 수정/신규 파일 수 | 예상 변경 규모 (대략 라인) |
|---|---|---|
| 백엔드 (`adapter.py`, `mock_data.py`, `diagnosis.py`, `server.py`) | 4개 수정 | 약 +440줄 |
| 프론트엔드 (`index.html`, `app.js`, `style.css`) | 3개 수정 | 약 +1,080줄 |
| 테스트 (`test_diagnosis.py`, `test_adapter.py`, `test_server.py`) | 2개 수정 + 1개 신규 | 약 +330줄 |
| **합계** | **10개 파일 (9 수정, 1 신규)** | **약 1,850줄 내외** |
