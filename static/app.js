(function () {
  "use strict";

  const STORAGE_KEY = "genrank_mission_board_v1";
  const MAX_SAVED_MISSIONS = 50;
  const SVG_NS = "http://www.w3.org/2000/svg";

  const state = {
    mode: "mock",
    weekStart: null,
    examplePair: null,
    liveExamplePairs: null,
    selected: {
      me: null,
      rival: null,
    },
    lastReportPayload: null,
    missionFilter: "all",
    showAllMissions: false,
    sortMissionsByLlm: true,
    citedTypeFilter: "all",
    shareMissionId: "",
    activeEvidenceTab: "trend",
    evidenceExpanded: false,
    pendingFocusId: "",
    searchTimers: { me: null, rival: null },
    searchSeq: { me: 0, rival: 0 },
    llmStatus: {
      loaded: false,
      configured: false,
      provider: null,
      model: null,
    },
    llm: {
      pairSignature: "",
      pairEpoch: 0,
      analyzing: false,
      analysis: null,
      analysisLlm: null,
      analysisCached: false,
      setupGuide: null,
      setupMessage: "",
      error: null,
      assets: {},
      pendingFocusAssetKey: "",
      sources: {},
      pendingFocusSourceKey: "",
    },
  };

  const DEFAULT_LIVE_EXAMPLE_PAIRS = [
    {
      label: "교촌치킨 vs BBQ",
      badge: "치킨 프랜차이즈",
      me: { id: "교촌치킨", name: "교촌치킨" },
      rival: { id: "BBQ", name: "BBQ" },
      category: "",
    },
    {
      label: "올리브영 vs 다이소",
      badge: "뷰티·리테일",
      me: { id: "올리브영", name: "올리브영" },
      rival: { id: "다이소", name: "다이소" },
      category: "",
    },
    {
      label: "스타벅스 vs 메가커피",
      badge: "카페 프랜차이즈",
      me: { id: "스타벅스", name: "스타벅스" },
      rival: { id: "메가커피", name: "메가커피" },
      category: "",
    },
  ];

  const DEFAULT_SERVICE_URL = "https://genrank-production-74298654.up.railway.app";

  const ASSET_TYPE_OPTIONS = [
    { value: "faq", shortLabel: "FAQ", label: "공식 FAQ 초안" },
    { value: "comparison_table", shortLabel: "비교 기준표", label: "비교 기준표 초안" },
    { value: "place_profile", shortLabel: "플레이스 소개문", label: "플레이스 소개문 초안" },
    { value: "boss_report", shortLabel: "회의 보고서", label: "회의용 1페이지 보고서" },
  ];

  const DEFAULT_LLM_SETUP_GUIDE = {
    env_vars: [
      {
        name: "LLM_PROVIDER",
        description: "gemini | groq | openrouter | openai | ollama | custom 중 선택",
      },
      {
        name: "LLM_API_KEY",
        description: "선택한 제공자의 API 키 (ollama 로컬은 생략 가능)",
      },
      {
        name: "LLM_MODEL",
        description: "사용할 모델명 (미지정 시 제공자 기본값 사용, custom은 필수)",
      },
      {
        name: "LLM_BASE_URL",
        description: "선택 사항. 설정 시 제공자 기본 엔드포인트보다 우선 적용",
      },
    ],
    free_options: [
      {
        provider: "gemini",
        name: "Google Gemini AI Studio (무료 티어)",
        example_env: {
          LLM_PROVIDER: "gemini",
          LLM_API_KEY: "<YOUR_GEMINI_API_KEY>",
          LLM_MODEL: "gemini-3.5-flash-lite",
        },
      },
      {
        provider: "groq",
        name: "Groq Cloud (무료 티어)",
        example_env: {
          LLM_PROVIDER: "groq",
          LLM_API_KEY: "<YOUR_GROQ_API_KEY>",
          LLM_MODEL: "llama-3.3-70b-versatile",
        },
      },
      {
        provider: "ollama",
        name: "Ollama 로컬 모델 (무료, API 키 불필요)",
        example_env: {
          LLM_PROVIDER: "ollama",
          LLM_MODEL: "llama3.1:8b",
          LLM_BASE_URL: "http://localhost:11434/v1",
        },
      },
    ],
  };

  const el = {
    modeBanner: document.getElementById("mode-banner"),
    storageBanner: document.getElementById("storage-banner"),
    metaWeek: document.getElementById("meta-week"),
    revisitBanner: document.getElementById("revisit-banner"),
    mockQuickBox: document.getElementById("mock-quick-box"),
    btnDemoOmission: document.getElementById("btn-demo-omission"),
    btnDemoHealthy: document.getElementById("btn-demo-healthy"),
    liveQuickBox: document.getElementById("live-quick-box"),
    liveQuickActions: document.getElementById("live-quick-actions"),
    inputMe: document.getElementById("input-me"),
    btnSearchMe: document.getElementById("btn-search-me"),
    selectedMe: document.getElementById("selected-me"),
    resultsMe: document.getElementById("results-me"),
    inputRival: document.getElementById("input-rival"),
    btnSearchRival: document.getElementById("btn-search-rival"),
    selectedRival: document.getElementById("selected-rival"),
    resultsRival: document.getElementById("results-rival"),
    selectCategory: document.getElementById("select-category"),
    btnDiagnose: document.getElementById("btn-diagnose"),
    btnSwap: document.getElementById("btn-swap"),
    loadingBox: document.getElementById("loading-box"),
    loadingText: document.getElementById("loading-text"),
    errorBox: document.getElementById("error-box"),
    errorText: document.getElementById("error-text"),
    errorActions: document.getElementById("error-actions"),

    boardSection: document.getElementById("board-section"),
    boardHeaderCard: document.getElementById("board-header-card"),
    reportBadges: document.getElementById("report-badges"),
    btnScrollCoach: document.getElementById("btn-scroll-coach"),
    btnScrollShare: document.getElementById("btn-scroll-share"),
    btnCopyLinkTop: document.getElementById("btn-copy-link-top"),
    simBanner: document.getElementById("sim-banner"),
    reportPair: document.getElementById("report-pair"),
    boardKpis: document.getElementById("board-kpis"),
    regionBadgesStrip: document.getElementById("region-badges-strip"),
    weeklyScoreboard: document.getElementById("weekly-scoreboard"),
    reportMeta: document.getElementById("report-meta"),
    reportPartialBanner: document.getElementById("report-partial-banner"),

    aiCoachSection: document.getElementById("ai-coach-section"),
    llmStatusBadge: document.getElementById("llm-status-badge"),
    btnLlmAnalyze: document.getElementById("btn-llm-analyze"),
    aiCoachBtnReason: document.getElementById("ai-coach-btn-reason"),
    aiCoachIdle: document.getElementById("ai-coach-idle"),
    aiCoachIdleText: document.getElementById("ai-coach-idle-text"),
    aiCoachLoading: document.getElementById("ai-coach-loading"),
    aiCoachSetup: document.getElementById("ai-coach-setup"),
    aiCoachError: document.getElementById("ai-coach-error"),
    aiCoachResult: document.getElementById("ai-coach-result"),

    missionBoardSection: document.getElementById("mission-board-section"),
    missionFilters: document.getElementById("mission-filters"),
    missionList: document.getElementById("mission-list"),
    missionMoreWrap: document.getElementById("mission-more-wrap"),
    btnMissionMore: document.getElementById("btn-mission-more"),
    defenseModeBox: document.getElementById("defense-mode-box"),

    citedPagesSection: document.getElementById("cited-pages-section"),
    citedTypeFilters: document.getElementById("cited-type-filters"),
    citedPagesList: document.getElementById("cited-pages-list"),

    shareCardSection: document.getElementById("share-card-section"),
    shareCardPreview: document.getElementById("share-card-preview"),
    shareMissionSelect: document.getElementById("share-mission-select"),
    btnDownloadPng: document.getElementById("btn-download-png"),
    btnShareNative: document.getElementById("btn-share-native"),
    btnCopyImage: document.getElementById("btn-copy-image"),
    btnCopyLink: document.getElementById("btn-copy-link"),
    btnCopySummary: document.getElementById("btn-copy-summary"),
    shareFeedback: document.getElementById("share-feedback"),

    btnEvidenceToggle: document.getElementById("btn-evidence-toggle"),
    evidenceToggleChevron: document.getElementById("evidence-toggle-chevron"),
    evidencePanelBody: document.getElementById("evidence-panel-body"),
    evidenceTabs: document.getElementById("evidence-tabs"),
    rankingSummary: document.getElementById("ranking-summary"),
    trendChartBox: document.getElementById("trend-chart-box"),
    trendBreakNote: document.getElementById("trend-break-note"),
    trendTableBody: document.querySelector("#trend-table tbody"),
    surfaceTableBody: document.querySelector("#surface-table tbody"),
    sourceDenomNote: document.getElementById("source-denom-note"),
    sourceChartBox: document.getElementById("source-chart-box"),
    sourceTableBody: document.querySelector("#source-table tbody"),
    regionsGrid: document.getElementById("regions-grid"),
    reportVerdictStamp: document.getElementById("report-verdict-stamp"),
    reportHeadline: document.getElementById("report-headline"),
    reportVerdictKpis: document.getElementById("report-verdict-kpis"),
    omissionCards: document.getElementById("omission-cards"),
    prescriptionList: document.getElementById("prescription-list"),

    reportNotices: document.getElementById("report-notices"),
    reportAttribution: document.getElementById("report-attribution"),
  };

  /* ============================================================
     DOM / 포맷 / 안전성 유틸리티
     ============================================================ */

  function clearNode(node) {
    if (!node) return;
    while (node.firstChild) {
      node.removeChild(node.firstChild);
    }
  }

  function prefersReducedMotion() {
    return Boolean(
      window.matchMedia && window.matchMedia("(prefers-reduced-motion: reduce)").matches
    );
  }

  function scrollToSection(node) {
    if (!node || typeof node.scrollIntoView !== "function") return;
    node.scrollIntoView({
      behavior: prefersReducedMotion() ? "auto" : "smooth",
      block: "start",
    });
  }

  function restoreFocusById(root, focusId) {
    if (!root || !focusId) return false;
    const nodes = root.querySelectorAll("[data-focus-id]");
    for (const node of nodes) {
      if (node.dataset.focusId === focusId && typeof node.focus === "function") {
        node.focus({ preventScroll: true });
        return true;
      }
    }
    return false;
  }

  function createEl(tag, className, text) {
    const node = document.createElement(tag);
    if (className) node.className = className;
    if (text !== undefined && text !== null) node.textContent = String(text);
    return node;
  }

  function createSvgEl(tag, attrs, text) {
    const node = document.createElementNS(SVG_NS, tag);
    if (attrs) {
      for (const [key, val] of Object.entries(attrs)) {
        if (val !== undefined && val !== null) {
          node.setAttribute(key, String(val));
        }
      }
    }
    if (text !== undefined && text !== null) {
      node.textContent = String(text);
    }
    return node;
  }

  function sanitizeHttpUrl(url) {
    if (typeof url !== "string") return null;
    const trimmed = url.trim();
    if (!trimmed) return null;
    try {
      const parsed = new URL(trimmed);
      if (parsed.protocol !== "http:" && parsed.protocol !== "https:") {
        return null;
      }
      if (!parsed.hostname) return null;
      return parsed.href;
    } catch (_err) {
      return null;
    }
  }

  function toValidRank(val) {
    if (val === null || val === undefined || val === "") return null;
    const num = Number(val);
    if (!Number.isFinite(num) || num <= 0) return null;
    return num;
  }

  function toFiniteNumber(val) {
    if (val === null || val === undefined || val === "") return null;
    const num = Number(val);
    return Number.isFinite(num) ? num : null;
  }

  function formatShortWeek(weekStr) {
    if (!weekStr) return "";
    const s = String(weekStr).trim();
    const m = s.match(/^\d{4}-(\d{2}-\d{2})$/);
    if (m) return m[1];
    return s.length > 10 ? s.slice(0, 10) : s;
  }

  function truncateLabel(text, maxChars) {
    const s = String(text || "");
    if (s.length <= maxChars) return s;
    return s.slice(0, Math.max(1, maxChars - 1)) + "…";
  }

  function formatPct(rate) {
    if (rate === null || rate === undefined || Number.isNaN(Number(rate))) {
      return "-";
    }
    return (Number(rate) * 100).toFixed(1) + "%";
  }

  function formatMentionsRate(mentions, trials, rate) {
    const m = toFiniteNumber(mentions);
    const t = toFiniteNumber(trials);
    const r = toFiniteNumber(rate);
    if (m !== null && t !== null && t > 0) {
      const pct = r !== null ? formatPct(r) : formatPct(m / t);
      return m + "/" + t + "회 (" + pct + ")";
    }
    if (r !== null) return formatPct(r);
    return "-";
  }

  function formatRank(rank, total) {
    if (rank === null || rank === undefined) return "순위 없음";
    if (total) return rank + "위 / " + total;
    return rank + "위";
  }

  function formatRankChange(change) {
    if (change === null || change === undefined) return "전주 비교 없음";
    if (change > 0) return "전주 대비 +" + change + "계단 상승";
    if (change < 0) return "전주 대비 " + change + "계단 하락";
    return "전주와 동일";
  }

  function sanitizeFilenamePart(str) {
    const cleaned = String(str || "brand")
      .trim()
      .replace(/[^\w가-힣-]+/g, "-")
      .replace(/-+/g, "-")
      .replace(/^-|-$/g, "");
    return cleaned.slice(0, 24) || "brand";
  }

  function showStorageFallbackWarning() {
    if (!el.storageBanner) return;
    el.storageBanner.textContent =
      "브라우저 저장소를 사용할 수 없어 새로고침 시 체크 상태가 초기화됩니다.";
    el.storageBanner.classList.remove("hidden");
  }

  /* ============================================================
     MissionStore (localStorage + 모드/쌍 키 격리 + 50건 상한 + 폴백)
     ============================================================ */

  const MissionStore = (function () {
    let memoryDb = { version: 1, pairs: {} };
    let usingMemoryFallback = false;

    function emptyDb() {
      return { version: 1, pairs: {} };
    }

    function normalizeDb(raw) {
      if (!raw || typeof raw !== "object" || typeof raw.pairs !== "object" || !raw.pairs) {
        return emptyDb();
      }
      return { version: 1, pairs: raw.pairs };
    }

    function readDb() {
      if (usingMemoryFallback) return memoryDb;
      try {
        const text = window.localStorage.getItem(STORAGE_KEY);
        if (!text) return emptyDb();
        return normalizeDb(JSON.parse(text));
      } catch (_err) {
        usingMemoryFallback = true;
        showStorageFallbackWarning();
        return memoryDb;
      }
    }

    function enforceLimit(db) {
      const entries = [];
      for (const [pairKey, pairObj] of Object.entries(db.pairs)) {
        if (!pairObj || !Array.isArray(pairObj.missions)) continue;
        pairObj.missions.forEach(function (m, idx) {
          entries.push({
            pairKey: pairKey,
            missionId: m.mission_id,
            selectedAt: String(m.selected_at || ""),
            order: idx,
          });
        });
      }
      if (entries.length <= MAX_SAVED_MISSIONS) return;

      entries.sort(function (a, b) {
        if (a.selectedAt !== b.selectedAt) {
          return a.selectedAt < b.selectedAt ? -1 : 1;
        }
        return a.order - b.order;
      });
      const dropCount = entries.length - MAX_SAVED_MISSIONS;
      const toDrop = new Set();
      for (let i = 0; i < dropCount; i++) {
        toDrop.add(entries[i].pairKey + "::" + entries[i].missionId);
      }

      for (const [pairKey, pairObj] of Object.entries(db.pairs)) {
        if (!pairObj || !Array.isArray(pairObj.missions)) continue;
        pairObj.missions = pairObj.missions.filter(function (m) {
          return !toDrop.has(pairKey + "::" + m.mission_id);
        });
        if (pairObj.missions.length === 0) {
          delete db.pairs[pairKey];
        }
      }
    }

    function writeDb(db) {
      enforceLimit(db);
      memoryDb = db;
      if (usingMemoryFallback) return;
      try {
        window.localStorage.setItem(STORAGE_KEY, JSON.stringify(db));
      } catch (_err) {
        usingMemoryFallback = true;
        showStorageFallbackWarning();
      }
    }

    function makePairKey(mode, meId, rivalId, categoryKey) {
      const m = mode === "live" ? "live" : "mock";
      return m + ":" + String(meId || "") + "::" + String(rivalId || "") + "::" + String(categoryKey || "");
    }

    function makeMissionRecord(mission, payload, status) {
      const week = payload.week_start || "unknown";
      const slugOrId = mission.question_slug || mission.id;
      const nowIso = new Date().toISOString();
      const d = payload.diagnosis || {};
      return {
        mission_id: week + "::" + slugOrId,
        card_id: mission.id,
        card_kind: mission.card_kind || "question",
        question_slug: mission.question_slug || null,
        question_text: mission.question_text || mission.action_title || "",
        intent: mission.intent || "other",
        action_title: mission.action_title || "",
        target_source_type: mission.target_source_type || "other",
        status: status || "selected",
        selected_at: nowIso,
        done_at: status === "done" ? nowIso : null,
        user_note: "",
        baseline: {
          week_start: payload.week_start || null,
          methodology_version: d.methodology_version || null,
          me_mentions: mission.me_mentions !== undefined ? mission.me_mentions : null,
          me_trials: mission.me_trials !== undefined ? mission.me_trials : null,
          me_rate: mission.me_rate !== undefined ? mission.me_rate : null,
          rival_mentions: mission.rival_mentions !== undefined ? mission.rival_mentions : null,
          rival_trials: mission.rival_trials !== undefined ? mission.rival_trials : null,
          rival_rate: mission.rival_rate !== undefined ? mission.rival_rate : null,
          gap: mission.gap !== undefined ? mission.gap : null,
          me_estimated_zero: mission.card_kind === "question" ? !mission.me_in_top10 : false,
        },
        last_judgment: null,
      };
    }

    function matchMission(saved, mission) {
      if (!saved || !mission) return false;
      if (mission.question_slug && saved.question_slug) {
        return saved.question_slug === mission.question_slug;
      }
      return saved.card_id === mission.id;
    }

    function getPairMissions(pairKey) {
      const db = readDb();
      const pair = db.pairs[pairKey];
      if (!pair || !Array.isArray(pair.missions)) return [];
      return pair.missions;
    }

    function findSavedMission(pairKey, mission) {
      const list = getPairMissions(pairKey);
      // 최신 선택 순으로 검색
      for (let i = list.length - 1; i >= 0; i--) {
        if (matchMission(list[i], mission)) return list[i];
      }
      return null;
    }

    function ensurePair(db, pairKey, payload) {
      const d = payload.diagnosis || {};
      if (!db.pairs[pairKey]) {
        db.pairs[pairKey] = {
          mode: payload.mode === "live" ? "live" : "mock",
          me: {
            id: d.me && d.me.id ? d.me.id : "",
            name: d.me && d.me.name ? d.me.name : "내 브랜드",
          },
          rival: {
            id: d.rival && d.rival.id ? d.rival.id : "",
            name: d.rival && d.rival.name ? d.rival.name : "경쟁사",
          },
          category_key: d.category && d.category.key ? d.category.key : "",
          category_name: d.category && d.category.name ? d.category.name : "",
          missions: [],
        };
      }
      return db.pairs[pairKey];
    }

    function selectOrRemoveMission(pairKey, mission, payload) {
      const db = readDb();
      const pair = ensurePair(db, pairKey, payload);
      const idx = pair.missions.findIndex(function (s) {
        return matchMission(s, mission);
      });
      if (idx >= 0) {
        pair.missions.splice(idx, 1);
        if (pair.missions.length === 0) delete db.pairs[pairKey];
        writeDb(db);
        return null;
      }
      const record = makeMissionRecord(mission, payload, "selected");
      pair.missions.push(record);
      writeDb(db);
      return record;
    }

    function toggleDoneMission(pairKey, mission, payload) {
      const db = readDb();
      const pair = ensurePair(db, pairKey, payload);
      const idx = pair.missions.findIndex(function (s) {
        return matchMission(s, mission);
      });
      if (idx >= 0) {
        const target = pair.missions[idx];
        if (target.status === "done") {
          target.status = "selected";
          target.done_at = null;
        } else {
          target.status = "done";
          target.done_at = new Date().toISOString();
        }
        writeDb(db);
        return target;
      }
      const record = makeMissionRecord(mission, payload, "done");
      pair.missions.push(record);
      writeDb(db);
      return record;
    }

    function updateNote(pairKey, missionId, noteText) {
      const db = readDb();
      const pair = db.pairs[pairKey];
      if (!pair || !Array.isArray(pair.missions)) return;
      const target = pair.missions.find(function (m) {
        return m.mission_id === missionId;
      });
      if (!target) return;
      target.user_note = String(noteText || "").trim().slice(0, 140);
      writeDb(db);
    }

    function removeById(pairKey, missionId) {
      const db = readDb();
      const pair = db.pairs[pairKey];
      if (!pair || !Array.isArray(pair.missions)) return;
      pair.missions = pair.missions.filter(function (m) {
        return m.mission_id !== missionId;
      });
      if (pair.missions.length === 0) delete db.pairs[pairKey];
      writeDb(db);
    }

    function resetBaseline(pairKey, missionId, payload) {
      const db = readDb();
      const pair = db.pairs[pairKey];
      if (!pair || !Array.isArray(pair.missions)) return;
      const target = pair.missions.find(function (m) {
        return m.mission_id === missionId;
      });
      if (!target) return;
      const d = payload.diagnosis || {};
      const snap =
        target.question_slug && d.question_snapshots
          ? d.question_snapshots[target.question_slug]
          : null;
      const currMeRate = snap ? toFiniteNumber(snap.me_rate) : null;
      const currRivalRate = snap ? toFiniteNumber(snap.rival_rate) : null;
      target.baseline = {
        week_start: payload.week_start || null,
        methodology_version: d.methodology_version || null,
        me_mentions: snap ? snap.me_mentions : null,
        me_trials: snap ? snap.me_trials : null,
        me_rate: currMeRate,
        rival_mentions: snap ? snap.rival_mentions : null,
        rival_trials: snap ? snap.rival_trials : null,
        rival_rate: currRivalRate,
        gap:
          currMeRate !== null && currRivalRate !== null
            ? Number((currRivalRate - currMeRate).toFixed(4))
            : null,
        me_estimated_zero: snap ? !snap.me_in_top10 : false,
      };
      writeDb(db);
    }

    function getPairsForMode(mode) {
      const db = readDb();
      const prefix = (mode === "live" ? "live" : "mock") + ":";
      const list = [];
      for (const [key, pair] of Object.entries(db.pairs)) {
        if (!key.startsWith(prefix)) continue;
        if (!pair || !Array.isArray(pair.missions) || pair.missions.length === 0) continue;
        list.push({
          pairKey: key,
          me: pair.me || {},
          rival: pair.rival || {},
          category_key: pair.category_key || "",
          category_name: pair.category_name || "",
          count: pair.missions.length,
          doneCount: pair.missions.filter(function (m) {
            return m.status === "done";
          }).length,
        });
      }
      return list;
    }

    return {
      makePairKey: makePairKey,
      getPairMissions: getPairMissions,
      findSavedMission: findSavedMission,
      selectOrRemoveMission: selectOrRemoveMission,
      toggleDoneMission: toggleDoneMission,
      updateNote: updateNote,
      removeById: removeById,
      resetBaseline: resetBaseline,
      getPairsForMode: getPairsForMode,
    };
  })();

  /* ============================================================
     다음 주 재측정 승패 판정 로직 (설계 2장)
     ============================================================ */

  function parseMajorVersion(version) {
    if (version === null || version === undefined) return null;
    const text = String(version).trim();
    if (!text) return null;
    const head = text.split(".", 1)[0];
    if (!/^\d+$/.test(head)) return null;
    const num = parseInt(head, 10);
    return Number.isFinite(num) ? num : null;
  }

  function isMethodologyContinuous(v1, v2) {
    const m1 = parseMajorVersion(v1);
    const m2 = parseMajorVersion(v2);
    if (m1 === null || m2 === null || m1 === m2) return true;
    // GenRank API v2.9.4 정책: 4.x/5.x/6.x -> 7.x 연속
    if ((m1 === 4 || m1 === 5 || m1 === 6) && m2 === 7) return true;
    return false;
  }

  function lookupCurrentQuestionMetric(slug, diagnosis) {
    if (!slug || !diagnosis) return null;
    const ev = diagnosis.evidence || {};
    const missing = Array.isArray(ev.missing_questions) ? ev.missing_questions : [];
    for (const q of missing) {
      if (q && q.slug === slug) return q;
    }
    const snaps = diagnosis.question_snapshots;
    if (snaps && typeof snaps === "object" && snaps[slug]) {
      return snaps[slug];
    }
    return null;
  }

  function judgeMission(saved, payload) {
    const d = (payload && payload.diagnosis) || {};
    const currWeek = payload ? payload.week_start : null;
    const base = (saved && saved.baseline) || {};
    const baseWeek = base.week_start || null;
    const isUnfinished = saved.status !== "done";

    // 1. 측정 주 비교 (같은 주 여부)
    if (!currWeek || !baseWeek || String(currWeek) <= String(baseWeek)) {
      return {
        code: "waiting",
        label: "다음 주 판정 대기",
        tone: "waiting",
        isUnfinished: isUnfinished,
        summaryLine:
          "기준 주(" +
          (baseWeek || "-") +
          ")와 같은 측정 데이터입니다. 다음 주 일요일 00:00 KST 갱신 후 다시 열어 판정하세요.",
        comparisonText:
          base.me_trials
            ? "기준선: 우리 " +
              formatMentionsRate(base.me_mentions, base.me_trials, base.me_rate) +
              " vs 경쟁사 " +
              formatMentionsRate(base.rival_mentions, base.rival_trials, base.rival_rate)
            : "",
        notes: [],
        canResetBaseline: false,
      };
    }

    // 2. 방법론 버전 불연속 검사 (최우선 가드)
    const baseV = base.methodology_version || null;
    const currV = d.methodology_version || null;
    if (!isMethodologyContinuous(baseV, currV)) {
      return {
        code: "paused_methodology",
        label: "판정 보류 · 방법론 변경",
        tone: "paused",
        isUnfinished: isUnfinished,
        summaryLine:
          "방법론 버전이 " +
          String(baseV) +
          " → " +
          String(currV) +
          "로 변경되어 이전 주와 직접 승패 비교가 불가합니다.",
        comparisonText: "",
        notes: [],
        canResetBaseline: true,
      };
    }

    const notes = [];
    if (!baseV || !currV) {
      notes.push("방법론 버전 정보 일부 누락으로 참고 판정입니다.");
    }

    // 3. 질문 집계 누락 / 분모 0 가드
    if (!saved.question_slug) {
      return {
        code: "unmeasurable",
        label: "판정 불가 · 보완 항목",
        tone: "neutral",
        isUnfinished: isUnfinished,
        summaryLine: "질문 단위 분모가 없는 보완 점검 항목으로, 전체 포함률 추세에서 변화를 확인하세요.",
        comparisonText: "",
        notes: notes,
        canResetBaseline: false,
      };
    }

    const curr = lookupCurrentQuestionMetric(saved.question_slug, d);
    const currMeTrials = curr ? toFiniteNumber(curr.me_trials) : null;
    if (!curr || currMeTrials === null || currMeTrials <= 0) {
      return {
        code: "unmeasurable",
        label: "판정 불가 · 질문 미집계",
        tone: "neutral",
        isUnfinished: isUnfinished,
        summaryLine:
          "현재 측정 주(" + currWeek + ")에서 해당 질문의 집계 수치(분모)가 확인되지 않아 승패 판정을 보류했습니다.",
        comparisonText: "",
        notes: notes,
        canResetBaseline: false,
      };
    }

    // 4. 비율 + 분모 절대 변화 동시 검증
    const baseMeMentions = toFiniteNumber(base.me_mentions) || 0;
    const baseMeTrials = toFiniteNumber(base.me_trials) || 0;
    const baseMeRate =
      toFiniteNumber(base.me_rate) !== null
        ? Number(base.me_rate)
        : baseMeTrials > 0
        ? baseMeMentions / baseMeTrials
        : 0;
    const baseRivalMentions = toFiniteNumber(base.rival_mentions) || 0;
    const baseRivalTrials = toFiniteNumber(base.rival_trials) || baseMeTrials;
    const baseRivalRate =
      toFiniteNumber(base.rival_rate) !== null
        ? Number(base.rival_rate)
        : baseRivalTrials > 0
        ? baseRivalMentions / baseRivalTrials
        : 0;
    const baseGap =
      toFiniteNumber(base.gap) !== null ? Number(base.gap) : baseRivalRate - baseMeRate;

    const currMeMentions = toFiniteNumber(curr.me_mentions) || 0;
    const currMeRate =
      toFiniteNumber(curr.me_rate) !== null
        ? Number(curr.me_rate)
        : currMeMentions / currMeTrials;
    const currRivalTrials = toFiniteNumber(curr.rival_trials) || currMeTrials;
    const currRivalMentions = toFiniteNumber(curr.rival_mentions) || 0;
    const currRivalRate =
      toFiniteNumber(curr.rival_rate) !== null
        ? Number(curr.rival_rate)
        : currRivalTrials > 0
        ? currRivalMentions / currRivalTrials
        : 0;

    const deltaMePp = Number(((currMeRate - baseMeRate) * 100).toFixed(1));
    const currGap = currRivalRate - currMeRate;
    const deltaGapPp = Number(((baseGap - currGap) * 100).toFixed(1));

    let code = "unchanged";
    let label = "제자리 · 무승부";
    let tone = "unchanged";

    if (currMeRate >= currRivalRate && currMeMentions > baseMeMentions) {
      code = "reclaimed";
      label = "탈환 성공 · 승";
      tone = "reclaimed";
    } else if (
      (baseMeMentions === 0 && currMeMentions >= 1) ||
      (deltaMePp >= 5.0 && currMeMentions > baseMeMentions)
    ) {
      code = "gained";
      label = "추격 성공 · 우세";
      tone = "gained";
    } else if (
      (deltaMePp <= -5.0 && currMeMentions < baseMeMentions) ||
      (currMeRate < baseMeRate && deltaGapPp <= -5.0)
    ) {
      code = "slipped";
      label = "후퇴 · 열세";
      tone = "slipped";
    }

    const deltaStr =
      deltaMePp > 0
        ? "+" + deltaMePp.toFixed(1) + "%p"
        : deltaMePp < 0
        ? deltaMePp.toFixed(1) + "%p"
        : "0.0%p";

    const comparisonText =
      "우리 " +
      baseMeMentions +
      "/" +
      baseMeTrials +
      "(" +
      formatPct(baseMeRate) +
      ") → " +
      currMeMentions +
      "/" +
      currMeTrials +
      "(" +
      formatPct(currMeRate) +
      ") (" +
      deltaStr +
      ") · 경쟁사 " +
      baseRivalMentions +
      "/" +
      baseRivalTrials +
      "(" +
      formatPct(baseRivalRate) +
      ") → " +
      currRivalMentions +
      "/" +
      currRivalTrials +
      "(" +
      formatPct(currRivalRate) +
      ")";

    if (base.me_estimated_zero) {
      notes.push(
        "※ 기준 주에 우리 브랜드가 상위 10개 질문 밖이어서 0회 추정치 기준으로 비교했습니다."
      );
    }
    notes.push(
      "점검 활동과 같은 기간에 포함률 변화가 관찰되었습니다. (4주 누적 지표 기준 — 1주 변화는 초기 신호이며 2~4주 추적 권장)"
    );

    return {
      code: code,
      label: label,
      tone: tone,
      isUnfinished: isUnfinished,
      summaryLine: label + " (" + baseWeek + " → " + currWeek + ")",
      comparisonText: comparisonText,
      notes: notes,
      canResetBaseline: false,
    };
  }

  /* ============================================================
     기존 SVG 차트 렌더러 (상세 근거 탭에서 그대로 재사용)
     ============================================================ */

  function computeRankScale(ranks) {
    const minRank = Math.min.apply(null, ranks);
    const maxRank = Math.max.apply(null, ranks);
    const yMin = minRank <= 3 ? 1 : Math.max(1, minRank - 1);
    let targetMax = maxRank === minRank ? maxRank + 2 : maxRank + 1;
    if (targetMax - yMin < 2) targetMax = yMin + 2;

    const span = targetMax - yMin;
    const steps = [1, 2, 3, 5, 10, 20, 25, 50, 100];
    let step = steps.find(function (s) {
      return Math.ceil(span / s) <= 5;
    });
    if (!step) {
      step = Math.ceil(span / 5 / 10) * 10;
    }

    const ticks = [];
    let v = yMin;
    while (v < targetMax) {
      ticks.push(v);
      v += step;
    }
    ticks.push(v);

    return { yMin: ticks[0], yMax: ticks[ticks.length - 1], ticks: ticks };
  }

  function computeCountScale(maxVal) {
    if (maxVal <= 0) {
      return { xMax: 4, ticks: [0, 1, 2, 3, 4] };
    }
    const steps = [1, 2, 5, 10, 20, 25, 50, 100, 200, 500];
    let step = steps.find(function (s) {
      return Math.ceil(maxVal / s) <= 5;
    });
    if (!step) {
      step = Math.ceil(maxVal / 5 / 100) * 100;
    }
    const xMax = Math.ceil(maxVal / step) * step;
    const ticks = [];
    for (let v = 0; v <= xMax; v += step) {
      ticks.push(v);
    }
    return { xMax: xMax, ticks: ticks };
  }

  function makeLineLegendItem(label, variant) {
    const item = createEl("span", "chart-legend-item");
    const svg = createSvgEl("svg", {
      class: "chart-legend-swatch",
      width: 26,
      height: 12,
      viewBox: "0 0 26 12",
      "aria-hidden": "true",
    });

    if (variant === "me") {
      svg.appendChild(
        createSvgEl("line", {
          x1: 1,
          y1: 6,
          x2: 25,
          y2: 6,
          stroke: "var(--chart-me, #1d4ed8)",
          "stroke-width": 2.6,
          "stroke-linecap": "round",
        })
      );
      svg.appendChild(
        createSvgEl("circle", {
          cx: 13,
          cy: 6,
          r: 4,
          fill: "var(--chart-me, #1d4ed8)",
          stroke: "#ffffff",
          "stroke-width": 1.4,
        })
      );
    } else if (variant === "rival") {
      svg.appendChild(
        createSvgEl("line", {
          x1: 1,
          y1: 6,
          x2: 25,
          y2: 6,
          stroke: "var(--chart-rival, #ea580c)",
          "stroke-width": 2.4,
          "stroke-dasharray": "4 3",
          "stroke-linecap": "round",
        })
      );
      svg.appendChild(
        createSvgEl("polygon", {
          points: "13,1.5 17.5,6 13,10.5 8.5,6",
          fill: "#ffffff",
          stroke: "var(--chart-rival, #ea580c)",
          "stroke-width": 2,
        })
      );
    } else {
      svg.appendChild(
        createSvgEl("line", {
          x1: 13,
          y1: 1,
          x2: 13,
          y2: 11,
          stroke: "var(--chart-break, #dc2626)",
          "stroke-width": 1.8,
          "stroke-dasharray": "3 2",
        })
      );
    }

    item.appendChild(svg);
    item.appendChild(createEl("span", "", label));
    return item;
  }

  function makeBarLegendItem(label, variant) {
    const item = createEl("span", "chart-legend-item");
    const svg = createSvgEl("svg", {
      class: "chart-legend-swatch",
      width: 16,
      height: 12,
      viewBox: "0 0 16 12",
      "aria-hidden": "true",
    });

    if (variant === "me") {
      svg.appendChild(
        createSvgEl("rect", {
          x: 0.5,
          y: 1,
          width: 15,
          height: 10,
          rx: 2.5,
          fill: "var(--chart-me, #1d4ed8)",
        })
      );
    } else {
      const defs = createSvgEl("defs");
      const clip = createSvgEl("clipPath", { id: "legend-rival-clip" });
      clip.appendChild(createSvgEl("rect", { x: 0.5, y: 1, width: 15, height: 10, rx: 2.5 }));
      defs.appendChild(clip);
      svg.appendChild(defs);

      svg.appendChild(
        createSvgEl("rect", {
          x: 0.5,
          y: 1,
          width: 15,
          height: 10,
          rx: 2.5,
          fill: "var(--chart-rival, #ea580c)",
          stroke: "var(--chart-rival-ink, #c2410c)",
          "stroke-width": 0.7,
        })
      );
      const stripeGroup = createSvgEl("g", { "clip-path": "url(#legend-rival-clip)" });
      for (let x = -4; x <= 18; x += 5) {
        stripeGroup.appendChild(
          createSvgEl("line", {
            x1: x,
            y1: 12,
            x2: x + 8,
            y2: 0,
            stroke: "rgba(255, 255, 255, 0.38)",
            "stroke-width": 1.8,
          })
        );
      }
      svg.appendChild(stripeGroup);
    }

    item.appendChild(svg);
    item.appendChild(createEl("span", "", label));
    return item;
  }

  function describeTrendClause(name, validPoints, isFirst) {
    const ending = isFirst ? "고" : "습니다";
    if (validPoints.length === 0) return name + " 순위는 기록이 없었" + ending;
    if (validPoints.length === 1) return name + " 순위는 " + validPoints[0].rank + "위(1주 기록)였" + ending;
    const first = validPoints[0].rank;
    const last = validPoints[validPoints.length - 1].rank;
    if (last > first) return name + " 순위는 " + first + "위→" + last + "위로 낮아졌" + ending;
    if (last < first) return name + " 순위는 " + first + "위→" + last + "위로 올랐" + ending;
    return name + " 순위는 " + last + "위를 유지했" + ending;
  }

  function summarizeTrendForAria(name, validPoints) {
    if (validPoints.length === 0) return name + " 순위 없음";
    if (validPoints.length === 1) return name + " " + validPoints[0].rank + "위";
    const first = validPoints[0].rank;
    const last = validPoints[validPoints.length - 1].rank;
    if (first === last) return name + " " + last + "위 유지";
    return name + " " + first + "위에서 " + last + "위";
  }

  function buildSegmentedPath(points, xAt, yAt) {
    const cmds = [];
    let hasLine = false;
    let penDown = false;
    for (const p of points) {
      if (p.rank === null) {
        penDown = false;
        continue;
      }
      const x = xAt(p.idx).toFixed(1);
      const y = yAt(p.rank).toFixed(1);
      if (!penDown) {
        cmds.push("M " + x + " " + y);
        penDown = true;
      } else {
        cmds.push("L " + x + " " + y);
        hasLine = true;
      }
    }
    return hasLine ? cmds.join(" ") : "";
  }

  function renderTrendChart(container, allWeeks, meTrendMap, rivalTrendMap, breaks, meName, rivalName) {
    clearNode(container);

    const head = createEl("div", "chart-head");
    const titleText =
      allWeeks.length >= 2 ? allWeeks.length + "주간 카테고리 순위 추세" : "카테고리 순위 추세";
    head.appendChild(createEl("h4", "chart-title", titleText));

    if (allWeeks.length < 2) {
      container.appendChild(head);
      container.appendChild(
        createEl("p", "chart-empty", "측정 데이터가 2주 미만이어서 추세 차트 대신 아래 표로 제공합니다.")
      );
      return;
    }

    const meSeries = allWeeks.map(function (wk, idx) {
      const pt = meTrendMap.get(wk) || {};
      return { idx: idx, week_start: wk, rank: toValidRank(pt.rank) };
    });
    const rivalSeries = allWeeks.map(function (wk, idx) {
      const pt = rivalTrendMap.get(wk) || {};
      return { idx: idx, week_start: wk, rank: toValidRank(pt.rank) };
    });

    const meValid = meSeries.filter(function (p) { return p.rank !== null; });
    const rivalValid = rivalSeries.filter(function (p) { return p.rank !== null; });
    const allRanks = meValid.concat(rivalValid).map(function (p) { return p.rank; });

    if (allRanks.length === 0) {
      container.appendChild(head);
      container.appendChild(
        createEl("p", "chart-empty", "유효한 순위 수치가 부족해 추세 차트 대신 아래 표로 제공합니다.")
      );
      return;
    }

    const weekIndexMap = new Map();
    allWeeks.forEach(function (wk, idx) { weekIndexMap.set(wk, idx); });
    const matchedBreaks = (Array.isArray(breaks) ? breaks : []).filter(function (b) {
      return b && b.week_start && weekIndexMap.has(b.week_start);
    });

    const legend = createEl("div", "chart-legend");
    legend.appendChild(makeLineLegendItem(meName + " (내 브랜드)", "me"));
    legend.appendChild(makeLineLegendItem(rivalName + " (경쟁사)", "rival"));
    if (matchedBreaks.length > 0) {
      legend.appendChild(makeLineLegendItem("방법론 변경", "break"));
    }
    head.appendChild(legend);
    container.appendChild(head);

    const scale = computeRankScale(allRanks);
    const W = 600;
    const H = 270;
    const padLeft = 58;
    const padRight = 34;
    const padTop = 48;
    const padBottom = 38;
    const plotW = W - padLeft - padRight;
    const plotH = H - padTop - padBottom;
    const xInset = allWeeks.length <= 2 ? 72 : 28;

    function xAt(idx) {
      return padLeft + xInset + (idx / (allWeeks.length - 1)) * (plotW - 2 * xInset);
    }
    function yAt(rank) {
      return padTop + ((rank - scale.yMin) / (scale.yMax - scale.yMin)) * plotH;
    }

    const ariaParts = [
      "주차별 순위 추세: " +
        summarizeTrendForAria(meName, meValid) +
        ", " +
        summarizeTrendForAria(rivalName, rivalValid),
    ];
    if (matchedBreaks.length > 0) ariaParts.push("방법론 버전 변경 포함");
    const ariaLabel = ariaParts.join(", ");

    const canvas = createEl("div", "chart-canvas");
    const svg = createSvgEl("svg", {
      class: "chart-svg",
      viewBox: "0 0 " + W + " " + H,
      role: "img",
      "aria-label": ariaLabel,
    });
    svg.appendChild(createSvgEl("title", null, ariaLabel));

    for (const tick of scale.ticks) {
      const y = yAt(tick);
      svg.appendChild(
        createSvgEl("line", {
          x1: padLeft,
          y1: y.toFixed(1),
          x2: W - padRight,
          y2: y.toFixed(1),
          stroke: "var(--chart-grid, #e2e8f0)",
          "stroke-width": 1,
        })
      );
      svg.appendChild(
        createSvgEl(
          "text",
          {
            x: padLeft - 10,
            y: (y + 4).toFixed(1),
            "text-anchor": "end",
            "font-size": 12,
            fill: "#64748b",
          },
          tick + "위"
        )
      );
    }

    const axisY = padTop + plotH;
    svg.appendChild(
      createSvgEl("line", {
        x1: padLeft,
        y1: axisY.toFixed(1),
        x2: W - padRight,
        y2: axisY.toFixed(1),
        stroke: "var(--chart-axis, #cbd5e1)",
        "stroke-width": 1.2,
      })
    );

    const xLabelStep = allWeeks.length > 8 ? Math.ceil(allWeeks.length / 6) : 1;
    allWeeks.forEach(function (wk, idx) {
      const x = xAt(idx);
      svg.appendChild(
        createSvgEl("line", {
          x1: x.toFixed(1),
          y1: axisY.toFixed(1),
          x2: x.toFixed(1),
          y2: (axisY + 5).toFixed(1),
          stroke: "var(--chart-axis, #cbd5e1)",
          "stroke-width": 1,
        })
      );
      if (idx % xLabelStep === 0 || idx === allWeeks.length - 1) {
        svg.appendChild(
          createSvgEl(
            "text",
            {
              x: x.toFixed(1),
              y: (axisY + 22).toFixed(1),
              "text-anchor": "middle",
              "font-size": 12,
              fill: "#475569",
            },
            formatShortWeek(wk)
          )
        );
      }
    });

    matchedBreaks.forEach(function (b, bIdx) {
      const idx = weekIndexMap.get(b.week_start);
      const x = xAt(idx);
      svg.appendChild(
        createSvgEl("line", {
          x1: x.toFixed(1),
          y1: (padTop - 8).toFixed(1),
          x2: x.toFixed(1),
          y2: axisY.toFixed(1),
          stroke: "var(--chart-break, #dc2626)",
          "stroke-width": 1.6,
          "stroke-dasharray": "4 3",
        })
      );
      const noteText =
        b.from_version && b.to_version
          ? "방법론 " + b.from_version + "→" + b.to_version
          : "방법론 변경";
      let anchor = "middle";
      let labelX = x;
      if (x > W - padRight - 70) {
        anchor = "end";
        labelX = x - 4;
      } else if (x < padLeft + 70) {
        anchor = "start";
        labelX = x + 4;
      }
      const labelY = bIdx % 2 === 0 ? padTop - 22 : padTop - 34;
      svg.appendChild(
        createSvgEl(
          "text",
          {
            x: labelX.toFixed(1),
            y: labelY.toFixed(1),
            "text-anchor": anchor,
            "font-size": 11,
            "font-weight": 700,
            fill: "#b91c1c",
          },
          noteText
        )
      );
    });

    const rivalPathD = buildSegmentedPath(rivalSeries, xAt, yAt);
    if (rivalPathD) {
      svg.appendChild(
        createSvgEl("path", {
          d: rivalPathD,
          fill: "none",
          stroke: "var(--chart-rival, #ea580c)",
          "stroke-width": 2.5,
          "stroke-dasharray": "6 4",
          "stroke-linecap": "round",
          "stroke-linejoin": "round",
        })
      );
    }

    const mePathD = buildSegmentedPath(meSeries, xAt, yAt);
    if (mePathD) {
      svg.appendChild(
        createSvgEl("path", {
          d: mePathD,
          fill: "none",
          stroke: "var(--chart-me, #1d4ed8)",
          "stroke-width": 3,
          "stroke-linecap": "round",
          "stroke-linejoin": "round",
        })
      );
    }

    for (const rp of rivalValid) {
      const x = xAt(rp.idx);
      const y = yAt(rp.rank);
      const r = 5.4;
      const pts = [
        x.toFixed(1) + "," + (y - r).toFixed(1),
        (x + r).toFixed(1) + "," + y.toFixed(1),
        x.toFixed(1) + "," + (y + r).toFixed(1),
        (x - r).toFixed(1) + "," + y.toFixed(1),
      ].join(" ");
      svg.appendChild(
        createSvgEl("polygon", {
          points: pts,
          fill: "#ffffff",
          stroke: "var(--chart-rival, #ea580c)",
          "stroke-width": 2.3,
        })
      );
    }

    for (const mp of meValid) {
      const x = xAt(mp.idx);
      const y = yAt(mp.rank);
      svg.appendChild(
        createSvgEl("circle", {
          cx: x.toFixed(1),
          cy: y.toFixed(1),
          r: 4.8,
          fill: "var(--chart-me, #1d4ed8)",
          stroke: "#ffffff",
          "stroke-width": 1.8,
        })
      );
    }

    for (let i = 0; i < allWeeks.length; i++) {
      const mp = meSeries[i];
      const rp = rivalSeries[i];
      const x = xAt(i);
      let meX = x;
      let rivalX = x;
      let meOffset = -11;
      let rivalOffset = -11;

      if (mp.rank !== null && rp.rank !== null) {
        const yMe = yAt(mp.rank);
        const yRival = yAt(rp.rank);
        if (Math.abs(yMe - yRival) < 24) {
          const lowerY = Math.max(yMe, yRival);
          if (lowerY + 20 > axisY - 4) {
            meX = x - 16;
            rivalX = x + 16;
          } else if (yMe <= yRival) {
            meOffset = -12;
            rivalOffset = 20;
          } else {
            rivalOffset = -12;
            meOffset = 20;
          }
        }
      }

      if (rp.rank !== null) {
        const yRival = yAt(rp.rank);
        let labelY = yRival + rivalOffset;
        if (mp.rank === null) {
          if (labelY < padTop - 2) labelY = yRival + 19;
          else if (labelY > axisY - 2) labelY = yRival - 11;
        }
        svg.appendChild(
          createSvgEl(
            "text",
            {
              class: "chart-point-label",
              x: rivalX.toFixed(1),
              y: labelY.toFixed(1),
              "text-anchor": "middle",
              "font-size": 12,
              "font-weight": 700,
              fill: "var(--chart-rival-ink, #c2410c)",
            },
            rp.rank + "위"
          )
        );
      }

      if (mp.rank !== null) {
        const yMe = yAt(mp.rank);
        let labelY = yMe + meOffset;
        if (rp.rank === null) {
          if (labelY < padTop - 2) labelY = yMe + 19;
          else if (labelY > axisY - 2) labelY = yMe - 11;
        }
        svg.appendChild(
          createSvgEl(
            "text",
            {
              class: "chart-point-label",
              x: meX.toFixed(1),
              y: labelY.toFixed(1),
              "text-anchor": "middle",
              "font-size": 12.5,
              "font-weight": 700,
              fill: "var(--chart-me, #1d4ed8)",
            },
            mp.rank + "위"
          )
        );
      }
    }

    canvas.appendChild(svg);
    container.appendChild(canvas);

    let captionText =
      allWeeks.length +
      "주간 " +
      describeTrendClause(meName, meValid, true) +
      ", " +
      describeTrendClause(rivalName, rivalValid, false) +
      ".";
    if (matchedBreaks.length > 0) {
      captionText += " (중간에 방법론 버전 변경 구간이 포함되어 있습니다.)";
    }
    container.appendChild(createEl("figcaption", "chart-caption", captionText));
  }

  function renderSourceChart(container, byType, meName, rivalName) {
    clearNode(container);

    const head = createEl("div", "chart-head");
    head.appendChild(createEl("h4", "chart-title", "출처 유형별 인용 건수 비교"));

    if (!Array.isArray(byType) || byType.length === 0) {
      container.appendChild(head);
      container.appendChild(createEl("p", "chart-empty", "표시할 출처 비교 데이터가 없습니다."));
      return;
    }

    const legend = createEl("div", "chart-legend");
    legend.appendChild(makeBarLegendItem(meName + " (내 브랜드)", "me"));
    legend.appendChild(makeBarLegendItem(rivalName + " (경쟁사)", "rival"));
    head.appendChild(legend);
    container.appendChild(head);

    let maxVal = 0;
    let meTotal = 0;
    let rivalTotal = 0;
    let maxRivalLead = null;
    let maxMeLead = null;

    const rows = byType.map(function (row) {
      const meAnswers = Math.max(0, Number(row.me_answers) || 0);
      const rivalAnswers = Math.max(0, Number(row.rival_answers) || 0);
      const gap =
        row.gap !== undefined && row.gap !== null && !Number.isNaN(Number(row.gap))
          ? Number(row.gap)
          : rivalAnswers - meAnswers;
      const label = String(row.label_ko || row.type || "-");
      if (meAnswers > maxVal) maxVal = meAnswers;
      if (rivalAnswers > maxVal) maxVal = rivalAnswers;
      meTotal += meAnswers;
      rivalTotal += rivalAnswers;

      const item = { label: label, meAnswers: meAnswers, rivalAnswers: rivalAnswers, gap: gap };
      if (gap > 0 && (!maxRivalLead || gap > maxRivalLead.gap)) maxRivalLead = item;
      if (gap < 0 && (!maxMeLead || gap < maxMeLead.gap)) maxMeLead = item;
      return item;
    });

    const scale = computeCountScale(maxVal);
    const W = 600;
    const padLeft = 128;
    const padRight = 54;
    const padTop = 12;
    const padBottom = 32;
    const rowHeight = 42;
    const barH = 12;
    const barGap = 4;
    const plotW = W - padLeft - padRight;
    const plotH = rows.length * rowHeight;
    const H = padTop + plotH + padBottom;

    function xForCount(val) {
      return padLeft + (val / scale.xMax) * plotW;
    }
    function widthForCount(val) {
      return val <= 0 ? 0 : (val / scale.xMax) * plotW;
    }

    const summarySamples = rows
      .filter(function (r) { return r.meAnswers > 0 || r.rivalAnswers > 0; })
      .slice(0, 3);
    const ariaSamples = (summarySamples.length > 0 ? summarySamples : rows.slice(0, 2)).map(function (r) {
      return r.label + " " + meName + " " + r.meAnswers + "건 대 " + rivalName + " " + r.rivalAnswers + "건";
    });
    const ariaLabel = "출처 유형별 인용 건수 비교: " + ariaSamples.join(", ") + " 등 총 " + rows.length + "개 유형";

    const canvas = createEl("div", "chart-canvas");
    const svg = createSvgEl("svg", {
      class: "chart-svg",
      viewBox: "0 0 " + W + " " + H,
      role: "img",
      "aria-label": ariaLabel,
    });
    svg.appendChild(createSvgEl("title", null, ariaLabel));

    const defs = createSvgEl("defs");
    const pattern = createSvgEl("pattern", {
      id: "source-rival-pattern",
      width: 6,
      height: 6,
      patternUnits: "userSpaceOnUse",
      patternTransform: "rotate(45)",
    });
    pattern.appendChild(createSvgEl("rect", { width: 6, height: 6, fill: "var(--chart-rival, #ea580c)" }));
    pattern.appendChild(
      createSvgEl("line", { x1: 0, y1: 0, x2: 0, y2: 6, stroke: "rgba(255, 255, 255, 0.34)", "stroke-width": 2.2 })
    );
    defs.appendChild(pattern);
    svg.appendChild(defs);

    rows.forEach(function (_r, idx) {
      if (idx % 2 === 1) {
        svg.appendChild(
          createSvgEl("rect", {
            x: 4,
            y: (padTop + idx * rowHeight).toFixed(1),
            width: W - 8,
            height: rowHeight,
            rx: 4,
            fill: "#f8fafc",
          })
        );
      }
    });

    for (const tick of scale.ticks) {
      const x = xForCount(tick);
      svg.appendChild(
        createSvgEl("line", {
          x1: x.toFixed(1),
          y1: padTop,
          x2: x.toFixed(1),
          y2: (padTop + plotH).toFixed(1),
          stroke: tick === 0 ? "var(--chart-axis, #cbd5e1)" : "var(--chart-grid, #e2e8f0)",
          "stroke-width": tick === 0 ? 1.2 : 1,
        })
      );
      svg.appendChild(
        createSvgEl(
          "text",
          {
            x: x.toFixed(1),
            y: (padTop + plotH + 20).toFixed(1),
            "text-anchor": "middle",
            "font-size": 11.5,
            fill: "#64748b",
          },
          tick + "건"
        )
      );
    }

    rows.forEach(function (r, idx) {
      const rowTop = padTop + idx * rowHeight;
      const yMe = rowTop + 7;
      const yRival = yMe + barH + barGap;

      const labelNode = createSvgEl(
        "text",
        {
          x: padLeft - 12,
          y: (rowTop + rowHeight / 2 + 4).toFixed(1),
          "text-anchor": "end",
          "font-size": 12.5,
          "font-weight": 600,
          fill: "#334155",
        },
        truncateLabel(r.label, 12)
      );
      labelNode.appendChild(createSvgEl("title", null, r.label));
      svg.appendChild(labelNode);

      const wMe = widthForCount(r.meAnswers);
      svg.appendChild(
        createSvgEl("rect", {
          x: padLeft,
          y: yMe.toFixed(1),
          width: wMe.toFixed(1),
          height: barH,
          rx: wMe > 0 ? 3 : 0,
          fill: "var(--chart-me, #1d4ed8)",
        })
      );
      svg.appendChild(
        createSvgEl(
          "text",
          {
            x: (padLeft + wMe + 6).toFixed(1),
            y: (yMe + barH - 1.5).toFixed(1),
            "text-anchor": "start",
            "font-size": 11.5,
            "font-weight": r.meAnswers > 0 ? 700 : 500,
            fill: r.meAnswers > 0 ? "var(--chart-me, #1d4ed8)" : "#64748b",
          },
          r.meAnswers + "건"
        )
      );

      const wRival = widthForCount(r.rivalAnswers);
      svg.appendChild(
        createSvgEl("rect", {
          x: padLeft,
          y: yRival.toFixed(1),
          width: wRival.toFixed(1),
          height: barH,
          rx: wRival > 0 ? 3 : 0,
          fill: "url(#source-rival-pattern)",
          stroke: wRival > 0 ? "var(--chart-rival-ink, #c2410c)" : "none",
          "stroke-width": 0.6,
        })
      );
      svg.appendChild(
        createSvgEl(
          "text",
          {
            x: (padLeft + wRival + 6).toFixed(1),
            y: (yRival + barH - 1.5).toFixed(1),
            "text-anchor": "start",
            "font-size": 11.5,
            "font-weight": r.rivalAnswers > 0 ? 700 : 500,
            fill: r.rivalAnswers > 0 ? "var(--chart-rival-ink, #c2410c)" : "#64748b",
          },
          r.rivalAnswers + "건"
        )
      );
    });

    canvas.appendChild(svg);
    container.appendChild(canvas);

    let captionText;
    if (meTotal === 0 && rivalTotal === 0) {
      captionText = "두 브랜드 모두 출처 유형별 인용 기록이 0건으로 관찰되었습니다.";
    } else if (maxRivalLead && (!maxMeLead || maxRivalLead.gap >= Math.abs(maxMeLead.gap))) {
      captionText =
        "전체 인용 합계는 " +
        meName +
        " " +
        meTotal +
        "건, " +
        rivalName +
        " " +
        rivalTotal +
        "건이며, 경쟁사 우위 격차가 가장 큰 유형은 " +
        maxRivalLead.label +
        "(" +
        maxRivalLead.meAnswers +
        "건 vs " +
        maxRivalLead.rivalAnswers +
        "건)입니다.";
    } else if (maxMeLead) {
      captionText =
        "전체 인용 합계는 " +
        meName +
        " " +
        meTotal +
        "건, " +
        rivalName +
        " " +
        rivalTotal +
        "건이며, " +
        meName +
        " 인용이 가장 많이 앞선 유형은 " +
        maxMeLead.label +
        "(" +
        maxMeLead.meAnswers +
        "건 vs " +
        maxMeLead.rivalAnswers +
        "건)입니다.";
    } else {
      captionText =
        "전체 인용 합계는 두 브랜드 모두 " + meTotal + "건으로 유형별 차이가 관찰되지 않았습니다.";
    }
    container.appendChild(createEl("figcaption", "chart-caption", captionText));
  }

  /* ============================================================
     VS 확산 카드 (1080×1080 SVG 미리보기 + Canvas 2D PNG 다운로드)
     ============================================================ */

  function pickShareRegionBadges(regionBadges) {
    if (!Array.isArray(regionBadges) || regionBadges.length === 0) return [];
    const pos = regionBadges.find(function (b) {
      return b && (b.code === "local_win" || b.code === "local_strong");
    });
    const neg = regionBadges.find(function (b) {
      return b && (b.code === "local_missing" || b.code === "local_weak");
    });
    const picked = [];
    if (pos) picked.push(pos);
    if (neg) picked.push(neg);
    return picked;
  }

  function currentPairKey(payload) {
    if (!payload || !payload.diagnosis) return "";
    const d = payload.diagnosis;
    return MissionStore.makePairKey(
      payload.mode,
      d.me && d.me.id,
      d.rival && d.rival.id,
      d.category && d.category.key
    );
  }

  function buildShareCardModel(payload, selectedMission) {
    const d = (payload && payload.diagnosis) || {};
    const ev = d.evidence || {};
    const ranking = ev.ranking || {};
    const meRank = ranking.me || {};
    const rivalRank = ranking.rival || {};
    const missions = Array.isArray(d.missions) ? d.missions : [];
    const missingQs = Array.isArray(ev.missing_questions) ? ev.missing_questions : [];

    const meName = (d.me && d.me.name) || "내 브랜드";
    const rivalName = (d.rival && d.rival.name) || "경쟁사";
    const categoryName = (d.category && d.category.name) || "카테고리 미지정";
    const weekStart = payload.week_start || "최신 주";
    const source = payload.source || "출처: GenRank.com";
    const isMock = payload.mode === "mock";
    const isSimulated = Boolean(payload.simulated_next_week);
    const isDefenseMode = missions.length === 0 && d.status === "ok";

    const criticalCount = missions.filter(function (m) {
      return m.card_kind === "question" && m.steal_grade === "critical";
    }).length;

    const chosen = selectedMission || missions[0] || null;
    const pairKey = currentPairKey(payload);
    const saved = chosen && pairKey ? MissionStore.findSavedMission(pairKey, chosen) : null;

    let checkStateLabel = "추천 미션";
    if (saved) {
      checkStateLabel = saved.status === "done" ? "실행 완료" : "이번 주 선택됨";
    }

    let featuredMission = null;
    if (chosen) {
      const isQuestionCard = (chosen.card_kind || "question") === "question";
      const meInTop10 = isQuestionCard ? Boolean(chosen.me_in_top10) : true;
      const meEstimatedZero = isQuestionCard && !meInTop10;
      featuredMission = {
        id: chosen.id,
        cardKind: chosen.card_kind || "question",
        questionText: chosen.question_text || chosen.action_title || "",
        stealGrade: chosen.steal_grade || "medium",
        stealGradeLabel: chosen.steal_grade_label || "추격 가능",
        meInTop10: meInTop10,
        meEstimatedZero: meEstimatedZero,
        meStat: meEstimatedZero
          ? "우리 상위 10개 질문 기준 0회(추정)"
          : chosen.me_trials
            ? "우리 " + formatMentionsRate(chosen.me_mentions, chosen.me_trials, chosen.me_rate)
            : "",
        rivalStat:
          chosen.rival_trials
            ? "경쟁사 " + formatMentionsRate(chosen.rival_mentions, chosen.rival_trials, chosen.rival_rate)
            : "",
        actionTitle: chosen.action_title || "",
        actionDetail: chosen.action_detail || "",
        targetSourceLabel: chosen.target_source_label || "주요 출처",
        difficulty: chosen.difficulty || "보통",
        estimatedTime: chosen.estimated_time || "약 1시간",
        checkStateLabel: checkStateLabel,
      };
    }

    const regionBadges = pickShareRegionBadges(d.region_badges || []);
    const badgeTag = isSimulated ? "시뮬레이션 예시" : isMock ? "예시 데이터" : "";

    let footerNotice = source + " · AI 추천 순위는 품질·판매 순위가 아닙니다";
    if (isSimulated) {
      footerNotice += " · 시뮬레이션 예시";
    } else if (isMock) {
      footerNotice += " · 가상 브랜드 예시";
    }

    const serviceUrl = getShareServiceUrl();

    return {
      meName: meName,
      rivalName: rivalName,
      categoryName: categoryName,
      weekStart: weekStart,
      source: source,
      isMock: isMock,
      isSimulated: isSimulated,
      badgeTag: badgeTag,
      isDefenseMode: isDefenseMode,
      meRateText: formatMentionsRate(meRank.mentions_4w, meRank.trials_4w, meRank.inclusion_rate_4w),
      rivalRateText: formatMentionsRate(rivalRank.mentions_4w, rivalRank.trials_4w, rivalRank.inclusion_rate_4w),
      meRankText: formatRank(meRank.rank, meRank.total),
      rivalRankText: formatRank(rivalRank.rank, rivalRank.total),
      stolenCount: missingQs.length,
      criticalCount: criticalCount,
      featuredMission: featuredMission,
      regionBadges: regionBadges,
      footerNotice: footerNotice,
      serviceUrl: serviceUrl,
    };
  }

  function getShareServiceUrl() {
    try {
      const proto = window.location && window.location.protocol;
      const origin = window.location && window.location.origin;
      if ((proto === "http:" || proto === "https:") && origin && origin !== "null") {
        return origin.replace(/\/+$/, "");
      }
    } catch (_err) {
      // ignore
    }
    return DEFAULT_SERVICE_URL;
  }

  function measureCharUnits(ch) {
    const code = ch.charCodeAt(0);
    // 한글/한자/전각 문자
    if (code >= 0x1100) return 1.85;
    if (ch === " ") return 0.55;
    return 1.0;
  }

  function estimateSvgTextWidth(text, fontSize) {
    const str = String(text || "");
    let total = 0;
    for (let i = 0; i < str.length; i++) {
      const ch = str[i];
      const code = ch.charCodeAt(0);
      if (code >= 0x1100) {
        total += fontSize * 0.98;
      } else if (ch === " ") {
        total += fontSize * 0.3;
      } else if (ch >= "A" && ch <= "Z") {
        total += fontSize * 0.68;
      } else {
        total += fontSize * 0.58;
      }
    }
    return total;
  }

  function fitSvgTextDynamic(text, maxWidthPx, maxFontSize, minFontSize) {
    const clean = String(text || "").replace(/\s+/g, " ").trim();
    const maxFs = Number(maxFontSize) || 24;
    const minFs = Number(minFontSize) || 14;
    if (!clean) return { text: "", fontSize: maxFs };

    for (let fs = maxFs; fs >= minFs; fs -= 2) {
      if (estimateSvgTextWidth(clean, fs) <= maxWidthPx) {
        return { text: clean, fontSize: fs };
      }
    }

    let clipped = clean;
    while (clipped.length > 1 && estimateSvgTextWidth(clipped + "…", minFs) > maxWidthPx) {
      clipped = clipped.slice(0, -1);
    }
    return { text: clipped + "…", fontSize: minFs };
  }

  function fitCanvasTextDynamic(ctx, text, maxWidthPx, maxFontSize, minFontSize, weight, fontStack) {
    const clean = String(text || "").replace(/\s+/g, " ").trim();
    const maxFs = Number(maxFontSize) || 24;
    const minFs = Number(minFontSize) || 14;
    if (!clean) return { text: "", fontSize: maxFs };

    for (let fs = maxFs; fs >= minFs; fs -= 2) {
      ctx.font = weight + " " + fs + "px " + fontStack;
      if (ctx.measureText(clean).width <= maxWidthPx) {
        return { text: clean, fontSize: fs };
      }
    }

    ctx.font = weight + " " + minFs + "px " + fontStack;
    return { text: fitCanvasText(ctx, clean, maxWidthPx), fontSize: minFs };
  }

  function wrapTextByUnits(text, maxUnits, maxLines) {
    const clean = String(text || "").replace(/\s+/g, " ").trim();
    if (!clean) return [];
    const lines = [];
    let current = "";
    let units = 0;

    for (let i = 0; i < clean.length; i++) {
      const ch = clean[i];
      const u = measureCharUnits(ch);
      if (units + u > maxUnits && current.length > 0) {
        if (lines.length + 1 >= maxLines) {
          lines.push(current.trim().slice(0, Math.max(1, current.trim().length - 1)) + "…");
          return lines;
        }
        lines.push(current.trim());
        current = ch === " " ? "" : ch;
        units = ch === " " ? 0 : u;
      } else {
        current += ch;
        units += u;
      }
    }
    if (current.trim()) lines.push(current.trim());
    return lines;
  }

  function renderShareCardSvg(container, model) {
    clearNode(container);
    if (!model) return;

    const hasRegion = model.regionBadges.length > 0;
    const svg = createSvgEl("svg", {
      class: "share-svg",
      viewBox: "0 0 1080 1080",
      role: "img",
      "aria-label":
        model.meName +
        " vs " +
        model.rivalName +
        " 주간 미션 VS 카드 (" +
        model.weekStart +
        ", " +
        model.source +
        ")",
    });

    const defs = createSvgEl("defs");
    const bgGrad = createSvgEl("linearGradient", {
      id: "vs-card-bg",
      x1: "0%",
      y1: "0%",
      x2: "100%",
      y2: "100%",
    });
    bgGrad.appendChild(createSvgEl("stop", { offset: "0%", "stop-color": "#0f172a" }));
    bgGrad.appendChild(createSvgEl("stop", { offset: "55%", "stop-color": "#1e293b" }));
    bgGrad.appendChild(createSvgEl("stop", { offset: "100%", "stop-color": "#172554" }));
    defs.appendChild(bgGrad);
    svg.appendChild(defs);

    // 배경
    svg.appendChild(createSvgEl("rect", { x: 0, y: 0, width: 1080, height: 1080, rx: 32, fill: "url(#vs-card-bg)" }));
    svg.appendChild(
      createSvgEl("rect", {
        x: 28,
        y: 28,
        width: 1024,
        height: 1024,
        rx: 24,
        fill: "#ffffff",
      })
    );

    // 상단 헤더 바
    const topBarColor = model.isDefenseMode ? "#065f46" : "#0f172a";
    svg.appendChild(createSvgEl("rect", { x: 28, y: 28, width: 1024, height: 96, rx: 24, fill: topBarColor }));
    svg.appendChild(createSvgEl("rect", { x: 28, y: 90, width: 1024, height: 34, fill: topBarColor }));

    svg.appendChild(
      createSvgEl(
        "text",
        { x: 64, y: 86, fill: "#ffffff", "font-size": 28, "font-weight": 800 },
        "뺏긴 질문 되찾기 · 주간 미션 카드"
      )
    );

    const weekX = model.badgeTag ? 806 : 1016;
    svg.appendChild(
      createSvgEl(
        "text",
        { x: weekX, y: 85, fill: "#cbd5e1", "font-size": 24, "font-weight": 700, "text-anchor": "end" },
        model.weekStart + " 주"
      )
    );

    if (model.badgeTag) {
      svg.appendChild(
        createSvgEl("rect", {
          x: 822,
          y: 52,
          width: 198,
          height: 48,
          rx: 24,
          fill: model.isSimulated ? "#dc2626" : "#f59e0b",
        })
      );
      svg.appendChild(
        createSvgEl(
          "text",
          {
            x: 921,
            y: 84,
            fill: "#ffffff",
            "font-size": 21,
            "font-weight": 800,
            "text-anchor": "middle",
          },
          model.badgeTag
        )
      );
    }

    // VS 대결 영역 (y: 152 ~ 330)
    const meNameFit = fitSvgTextDynamic(model.meName, 374, 40, 20);
    const meRateFit = fitSvgTextDynamic(model.meRateText, 374, 25, 19);
    const rivalNameFit = fitSvgTextDynamic(model.rivalName, 374, 40, 20);
    const rivalRateFit = fitSvgTextDynamic(model.rivalRateText, 374, 25, 19);

    svg.appendChild(
      createSvgEl("rect", {
        x: 64,
        y: 154,
        width: 430,
        height: 176,
        rx: 20,
        fill: "#eff6ff",
        stroke: "#bfdbfe",
        "stroke-width": 2,
      })
    );
    svg.appendChild(
      createSvgEl("text", { x: 92, y: 196, fill: "#1d4ed8", "font-size": 21, "font-weight": 800 }, "내 브랜드")
    );
    svg.appendChild(
      createSvgEl(
        "text",
        {
          x: 92,
          y: 252 - Math.round((40 - meNameFit.fontSize) * 0.25),
          fill: "#0f172a",
          "font-size": meNameFit.fontSize,
          "font-weight": 900,
        },
        meNameFit.text
      )
    );
    svg.appendChild(
      createSvgEl(
        "text",
        { x: 92, y: 298, fill: "#1e3a8a", "font-size": meRateFit.fontSize, "font-weight": 800 },
        meRateFit.text
      )
    );

    // VS 원형 배지
    svg.appendChild(createSvgEl("circle", { cx: 540, cy: 242, r: 34, fill: "#0f172a" }));
    svg.appendChild(
      createSvgEl(
        "text",
        { x: 540, y: 253, fill: "#ffffff", "font-size": 26, "font-weight": 900, "text-anchor": "middle" },
        "VS"
      )
    );

    // 경쟁사 박스
    svg.appendChild(
      createSvgEl("rect", {
        x: 586,
        y: 154,
        width: 430,
        height: 176,
        rx: 20,
        fill: "#fff7ed",
        stroke: "#fed7aa",
        "stroke-width": 2,
      })
    );
    svg.appendChild(
      createSvgEl("text", { x: 614, y: 196, fill: "#c2410c", "font-size": 21, "font-weight": 800 }, "경쟁사")
    );
    svg.appendChild(
      createSvgEl(
        "text",
        {
          x: 614,
          y: 252 - Math.round((40 - rivalNameFit.fontSize) * 0.25),
          fill: "#0f172a",
          "font-size": rivalNameFit.fontSize,
          "font-weight": 900,
        },
        rivalNameFit.text
      )
    );
    svg.appendChild(
      createSvgEl(
        "text",
        { x: 614, y: 298, fill: "#9a3412", "font-size": rivalRateFit.fontSize, "font-weight": 800 },
        rivalRateFit.text
      )
    );

    // 카테고리 태그
    svg.appendChild(
      createSvgEl(
        "text",
        { x: 540, y: 368, fill: "#475569", "font-size": 22, "font-weight": 700, "text-anchor": "middle" },
        "카테고리: " + truncateLabel(model.categoryName, 32)
      )
    );

    // 중앙 임팩트 영역 (y: 396 ~ 616)
    if (model.isDefenseMode) {
      svg.appendChild(
        createSvgEl("rect", {
          x: 64,
          y: 396,
          width: 952,
          height: 210,
          rx: 22,
          fill: "#ecfdf5",
          stroke: "#6ee7b7",
          "stroke-width": 2.5,
        })
      );
      svg.appendChild(
        createSvgEl(
          "text",
          { x: 540, y: 472, fill: "#065f46", "font-size": 46, "font-weight": 900, "text-anchor": "middle" },
          "뺏긴 질문 0개 · 방어 성공"
        )
      );
      svg.appendChild(
        createSvgEl(
          "text",
          { x: 540, y: 526, fill: "#047857", "font-size": 25, "font-weight": 700, "text-anchor": "middle" },
          model.rivalName + " 대비 뚜렷한 누락 질문이 관찰되지 않았습니다"
        )
      );
      svg.appendChild(
        createSvgEl(
          "text",
          { x: 540, y: 572, fill: "#065f46", "font-size": 22, "font-weight": 600, "text-anchor": "middle" },
          "카테고리 순위: 내 " + model.meRankText + " · 경쟁 " + model.rivalRankText
        )
      );
    } else {
      // 좌측 뺏긴 질문 카운트 박스
      svg.appendChild(
        createSvgEl("rect", {
          x: 64,
          y: 396,
          width: 280,
          height: 214,
          rx: 22,
          fill: "#fef2f2",
          stroke: "#fca5a5",
          "stroke-width": 2.5,
        })
      );
      svg.appendChild(
        createSvgEl(
          "text",
          { x: 204, y: 446, fill: "#991b1b", "font-size": 24, "font-weight": 800, "text-anchor": "middle" },
          "뺏긴 질문"
        )
      );
      svg.appendChild(
        createSvgEl(
          "text",
          { x: 204, y: 532, fill: "#dc2626", "font-size": 76, "font-weight": 900, "text-anchor": "middle" },
          model.stolenCount + "개"
        )
      );
      svg.appendChild(
        createSvgEl(
          "text",
          { x: 204, y: 582, fill: "#b91c1c", "font-size": 21, "font-weight": 700, "text-anchor": "middle" },
          "완전 뺏김 " + model.criticalCount + "개"
        )
      );

      // 우측 대표 뺏긴 질문 박스
      svg.appendChild(
        createSvgEl("rect", {
          x: 364,
          y: 396,
          width: 652,
          height: 214,
          rx: 22,
          fill: "#f8fafc",
          stroke: "#cbd5e1",
          "stroke-width": 2,
        })
      );
      const fm = model.featuredMission;
      const gradeTag = fm ? "대표 뺏긴 질문 · " + fm.stealGradeLabel : "대표 뺏긴 질문";
      svg.appendChild(
        createSvgEl("text", { x: 396, y: 440, fill: "#dc2626", "font-size": 21, "font-weight": 800 }, gradeTag)
      );

      const qText = fm ? '"' + fm.questionText + '"' : "표시할 질문 데이터가 부족합니다.";
      const qLines = wrapTextByUnits(qText, 38, 2);
      qLines.forEach(function (line, i) {
        svg.appendChild(
          createSvgEl(
            "text",
            { x: 396, y: 492 + i * 40, fill: "#0f172a", "font-size": 28, "font-weight": 800 },
            line
          )
        );
      });

      const statLine =
        fm && fm.meStat && fm.rivalStat
          ? fm.meStat + "  vs  " + fm.rivalStat
          : "4주 포함률 기준: 내 " + model.meRateText + " vs 경쟁 " + model.rivalRateText;
      const statFit = fitSvgTextDynamic(statLine, 588, 21, 15);
      svg.appendChild(
        createSvgEl(
          "text",
          { x: 396, y: fm && fm.meEstimatedZero ? 568 : 584, fill: "#334155", "font-size": statFit.fontSize, "font-weight": 700 },
          statFit.text
        )
      );
      if (fm && fm.meEstimatedZero) {
        svg.appendChild(
          createSvgEl(
            "text",
            { x: 396, y: 594, fill: "#b45309", "font-size": 16, "font-weight": 700 },
            "※ 우리 브랜드 상위 10개 질문 목록 외 미확인(실측 0회 단정 아님)"
          )
        );
      }
    }

    // 이번 주 미션 영역
    const missionY = hasRegion ? 630 : 642;
    const missionH = hasRegion ? 186 : 254;
    svg.appendChild(
      createSvgEl("rect", {
        x: 64,
        y: missionY,
        width: 952,
        height: missionH,
        rx: 22,
        fill: "#f8fbff",
        stroke: "#93c5fd",
        "stroke-width": 2.5,
      })
    );

    if (model.isDefenseMode || !model.featuredMission) {
      svg.appendChild(
        createSvgEl(
          "text",
          { x: 96, y: missionY + 52, fill: "#1d4ed8", "font-size": 23, "font-weight": 800 },
          "▶ 이번 주 목표 · 방어 모드"
        )
      );
      svg.appendChild(
        createSvgEl(
          "text",
          { x: 96, y: missionY + 106, fill: "#0f172a", "font-size": 30, "font-weight": 800 },
          "현재 포함률 방어 및 주간 추세 지속 추적"
        )
      );
      svg.appendChild(
        createSvgEl(
          "text",
          { x: 96, y: missionY + 152, fill: "#475569", "font-size": 22, "font-weight": 600 },
          "상위 동시언급 경쟁사와 대결해 새로운 공략 질문을 탐색해 보세요."
        )
      );
    } else {
      const fm = model.featuredMission;
      const kicker =
        "▶ 이번 주 미션 (" +
        fm.checkStateLabel +
        ") · " +
        fm.targetSourceLabel +
        " · " +
        fm.difficulty +
        " · " +
        fm.estimatedTime;
      svg.appendChild(
        createSvgEl(
          "text",
          { x: 96, y: missionY + 44, fill: "#1d4ed8", "font-size": 21, "font-weight": 800 },
          truncateLabel(kicker, 56)
        )
      );
      svg.appendChild(
        createSvgEl(
          "text",
          { x: 96, y: missionY + 90, fill: "#0f172a", "font-size": 28, "font-weight": 900 },
          truncateLabel(fm.actionTitle, 36)
        )
      );
      const detailLines = wrapTextByUnits(fm.actionDetail, 66, 2);
      detailLines.forEach(function (line, i) {
        svg.appendChild(
          createSvgEl(
            "text",
            { x: 96, y: missionY + 130 + i * 32, fill: "#334155", "font-size": 21, "font-weight": 600 },
            line
          )
        );
      });
    }

    // 지역 역전 배지 영역 (있을 때만 표시)
    if (hasRegion) {
      svg.appendChild(
        createSvgEl("rect", {
          x: 64,
          y: 836,
          width: 952,
          height: 78,
          rx: 16,
          fill: "#f1f5f9",
          stroke: "#cbd5e1",
          "stroke-width": 1.5,
        })
      );
      const regSummary = model.regionBadges
        .map(function (b) { return b.text; })
        .join("  |  ");
      svg.appendChild(
        createSvgEl(
          "text",
          { x: 96, y: 883, fill: "#1e293b", "font-size": 20, "font-weight": 700 },
          "지역 배지: " + truncateLabel(regSummary, 56)
        )
      );
    }

    // 하단 푸터 (2줄: 출처·고지 전문 + 서비스 접속 URL)
    svg.appendChild(
      createSvgEl("line", {
        x1: 64,
        y1: 938,
        x2: 1016,
        y2: 938,
        stroke: "#e2e8f0",
        "stroke-width": 2,
      })
    );
    const noticeFit = fitSvgTextDynamic(model.footerNotice, 948, 18, 14);
    svg.appendChild(
      createSvgEl(
        "text",
        { x: 540, y: 978, fill: "#475569", "font-size": noticeFit.fontSize, "font-weight": 700, "text-anchor": "middle" },
        noticeFit.text
      )
    );
    const urlLineText = "직접 비교하기: " + model.serviceUrl;
    const urlFit = fitSvgTextDynamic(urlLineText, 948, 18, 14);
    svg.appendChild(
      createSvgEl(
        "text",
        { x: 540, y: 1016, fill: "#1d4ed8", "font-size": urlFit.fontSize, "font-weight": 800, "text-anchor": "middle" },
        urlFit.text
      )
    );

    container.appendChild(svg);
  }

  function drawRoundRect(ctx, x, y, w, h, r) {
    const radius = Math.min(r, w / 2, h / 2);
    ctx.beginPath();
    ctx.moveTo(x + radius, y);
    ctx.arcTo(x + w, y, x + w, y + h, radius);
    ctx.arcTo(x + w, y + h, x, y + h, radius);
    ctx.arcTo(x, y + h, x, y, radius);
    ctx.arcTo(x, y, x + w, y, radius);
    ctx.closePath();
  }

  function wrapCanvasLines(ctx, text, maxWidth, maxLines) {
    const clean = String(text || "").replace(/\s+/g, " ").trim();
    if (!clean) return [];
    const lines = [];
    let current = "";
    for (let i = 0; i < clean.length; i++) {
      const ch = clean[i];
      const next = current + ch;
      if (ctx.measureText(next).width > maxWidth && current.length > 0) {
        if (lines.length + 1 >= maxLines) {
          let clipped = current.trim();
          while (clipped.length > 1 && ctx.measureText(clipped + "…").width > maxWidth) {
            clipped = clipped.slice(0, -1);
          }
          lines.push(clipped + "…");
          return lines;
        }
        lines.push(current.trim());
        current = ch === " " ? "" : ch;
      } else {
        current = next;
      }
    }
    if (current.trim()) lines.push(current.trim());
    return lines;
  }

  function fitCanvasText(ctx, text, maxWidth) {
    const str = String(text || "");
    if (ctx.measureText(str).width <= maxWidth) return str;
    let clipped = str;
    while (clipped.length > 1 && ctx.measureText(clipped + "…").width > maxWidth) {
      clipped = clipped.slice(0, -1);
    }
    return clipped + "…";
  }

  function renderShareCardCanvasAndDownload(model, action) {
    if (!model) return;
    const canvas = document.createElement("canvas");
    canvas.width = 1080;
    canvas.height = 1080;
    const ctx = canvas.getContext("2d");
    if (!ctx) {
      setShareFeedback("이 브라우저에서는 Canvas 이미지 생성을 지원하지 않습니다.");
      return;
    }

    const fontStack =
      '-apple-system, BlinkMacSystemFont, "Apple SD Gothic Neo", "Pretendard", "Noto Sans KR", "Malgun Gothic", sans-serif';
    const hasRegion = model.regionBadges.length > 0;

    // 배경 그라데이션
    const grad = ctx.createLinearGradient(0, 0, 1080, 1080);
    grad.addColorStop(0, "#0f172a");
    grad.addColorStop(0.55, "#1e293b");
    grad.addColorStop(1, "#172554");
    ctx.fillStyle = grad;
    ctx.fillRect(0, 0, 1080, 1080);

    // 내부 화이트 카드
    drawRoundRect(ctx, 28, 28, 1024, 1024, 24);
    ctx.fillStyle = "#ffffff";
    ctx.fill();

    // 상단 바
    const topBarColor = model.isDefenseMode ? "#065f46" : "#0f172a";
    drawRoundRect(ctx, 28, 28, 1024, 96, 24);
    ctx.fillStyle = topBarColor;
    ctx.fill();
    ctx.fillRect(28, 90, 1024, 34);

    ctx.textBaseline = "alphabetic";
    ctx.textAlign = "left";
    ctx.fillStyle = "#ffffff";
    ctx.font = "800 28px " + fontStack;
    ctx.fillText("뺏긴 질문 되찾기 · 주간 미션 카드", 64, 86);

    ctx.textAlign = "right";
    ctx.fillStyle = "#cbd5e1";
    ctx.font = "700 24px " + fontStack;
    ctx.fillText(model.weekStart + " 주", model.badgeTag ? 806 : 1016, 85);

    if (model.badgeTag) {
      drawRoundRect(ctx, 822, 52, 198, 48, 24);
      ctx.fillStyle = model.isSimulated ? "#dc2626" : "#f59e0b";
      ctx.fill();
      ctx.textAlign = "center";
      ctx.fillStyle = "#ffffff";
      ctx.font = "800 21px " + fontStack;
      ctx.fillText(model.badgeTag, 921, 84);
    }

    // 내 브랜드 박스
    drawRoundRect(ctx, 64, 154, 430, 176, 20);
    ctx.fillStyle = "#eff6ff";
    ctx.fill();
    ctx.lineWidth = 2;
    ctx.strokeStyle = "#bfdbfe";
    ctx.stroke();

    ctx.textAlign = "left";
    ctx.fillStyle = "#1d4ed8";
    ctx.font = "800 21px " + fontStack;
    ctx.fillText("내 브랜드", 92, 196);
    const meCanvasName = fitCanvasTextDynamic(ctx, model.meName, 374, 40, 20, "900", fontStack);
    ctx.fillStyle = "#0f172a";
    ctx.font = "900 " + meCanvasName.fontSize + "px " + fontStack;
    ctx.fillText(meCanvasName.text, 92, 252 - Math.round((40 - meCanvasName.fontSize) * 0.25));
    const meCanvasRate = fitCanvasTextDynamic(ctx, model.meRateText, 374, 25, 19, "800", fontStack);
    ctx.fillStyle = "#1e3a8a";
    ctx.font = "800 " + meCanvasRate.fontSize + "px " + fontStack;
    ctx.fillText(meCanvasRate.text, 92, 298);

    // VS 원형 배지
    ctx.beginPath();
    ctx.arc(540, 242, 34, 0, Math.PI * 2);
    ctx.fillStyle = "#0f172a";
    ctx.fill();
    ctx.textAlign = "center";
    ctx.fillStyle = "#ffffff";
    ctx.font = "900 26px " + fontStack;
    ctx.fillText("VS", 540, 253);

    // 경쟁사 박스
    drawRoundRect(ctx, 586, 154, 430, 176, 20);
    ctx.fillStyle = "#fff7ed";
    ctx.fill();
    ctx.strokeStyle = "#fed7aa";
    ctx.stroke();

    ctx.textAlign = "left";
    ctx.fillStyle = "#c2410c";
    ctx.font = "800 21px " + fontStack;
    ctx.fillText("경쟁사", 614, 196);
    const rivalCanvasName = fitCanvasTextDynamic(ctx, model.rivalName, 374, 40, 20, "900", fontStack);
    ctx.fillStyle = "#0f172a";
    ctx.font = "900 " + rivalCanvasName.fontSize + "px " + fontStack;
    ctx.fillText(rivalCanvasName.text, 614, 252 - Math.round((40 - rivalCanvasName.fontSize) * 0.25));
    const rivalCanvasRate = fitCanvasTextDynamic(ctx, model.rivalRateText, 374, 25, 19, "800", fontStack);
    ctx.fillStyle = "#9a3412";
    ctx.font = "800 " + rivalCanvasRate.fontSize + "px " + fontStack;
    ctx.fillText(rivalCanvasRate.text, 614, 298);

    // 카테고리
    ctx.textAlign = "center";
    ctx.fillStyle = "#475569";
    ctx.font = "700 22px " + fontStack;
    ctx.fillText(fitCanvasText(ctx, "카테고리: " + model.categoryName, 920), 540, 368);

    // 중앙 임팩트 영역
    if (model.isDefenseMode) {
      drawRoundRect(ctx, 64, 396, 952, 210, 22);
      ctx.fillStyle = "#ecfdf5";
      ctx.fill();
      ctx.lineWidth = 2.5;
      ctx.strokeStyle = "#6ee7b7";
      ctx.stroke();

      ctx.textAlign = "center";
      ctx.fillStyle = "#065f46";
      ctx.font = "900 46px " + fontStack;
      ctx.fillText("뺏긴 질문 0개 · 방어 성공", 540, 472);
      ctx.fillStyle = "#047857";
      ctx.font = "700 25px " + fontStack;
      ctx.fillText(fitCanvasText(ctx, model.rivalName + " 대비 뚜렷한 누락 질문이 관찰되지 않았습니다", 890), 540, 526);
      ctx.fillStyle = "#065f46";
      ctx.font = "600 22px " + fontStack;
      ctx.fillText("카테고리 순위: 내 " + model.meRankText + " · 경쟁 " + model.rivalRankText, 540, 572);
    } else {
      drawRoundRect(ctx, 64, 396, 280, 214, 22);
      ctx.fillStyle = "#fef2f2";
      ctx.fill();
      ctx.lineWidth = 2.5;
      ctx.strokeStyle = "#fca5a5";
      ctx.stroke();

      ctx.textAlign = "center";
      ctx.fillStyle = "#991b1b";
      ctx.font = "800 24px " + fontStack;
      ctx.fillText("뺏긴 질문", 204, 446);
      ctx.fillStyle = "#dc2626";
      ctx.font = "900 76px " + fontStack;
      ctx.fillText(model.stolenCount + "개", 204, 532);
      ctx.fillStyle = "#b91c1c";
      ctx.font = "700 21px " + fontStack;
      ctx.fillText("완전 뺏김 " + model.criticalCount + "개", 204, 582);

      drawRoundRect(ctx, 364, 396, 652, 214, 22);
      ctx.fillStyle = "#f8fafc";
      ctx.fill();
      ctx.lineWidth = 2;
      ctx.strokeStyle = "#cbd5e1";
      ctx.stroke();

      const fm = model.featuredMission;
      ctx.textAlign = "left";
      ctx.fillStyle = "#dc2626";
      ctx.font = "800 21px " + fontStack;
      ctx.fillText(fm ? "대표 뺏긴 질문 · " + fm.stealGradeLabel : "대표 뺏긴 질문", 396, 440);

      ctx.fillStyle = "#0f172a";
      ctx.font = "800 28px " + fontStack;
      const qLines = wrapCanvasLines(ctx, fm ? '"' + fm.questionText + '"' : "질문 데이터 부족", 588, 2);
      qLines.forEach(function (line, i) {
        ctx.fillText(line, 396, 492 + i * 40);
      });

      const statLine =
        fm && fm.meStat && fm.rivalStat
          ? fm.meStat + "  vs  " + fm.rivalStat
          : "4주 포함률 기준: 내 " + model.meRateText + " vs 경쟁 " + model.rivalRateText;
      const statCanvasFit = fitCanvasTextDynamic(ctx, statLine, 588, 21, 15, "700", fontStack);
      ctx.fillStyle = "#334155";
      ctx.font = "700 " + statCanvasFit.fontSize + "px " + fontStack;
      ctx.fillText(statCanvasFit.text, 396, fm && fm.meEstimatedZero ? 568 : 584);
      if (fm && fm.meEstimatedZero) {
        ctx.fillStyle = "#b45309";
        ctx.font = "700 16px " + fontStack;
        ctx.fillText(
          fitCanvasText(ctx, "※ 우리 브랜드 상위 10개 질문 목록 외 미확인(실측 0회 단정 아님)", 588),
          396,
          594
        );
      }
    }

    // 이번 주 미션 영역
    const missionY = hasRegion ? 630 : 642;
    const missionH = hasRegion ? 186 : 254;
    drawRoundRect(ctx, 64, missionY, 952, missionH, 22);
    ctx.fillStyle = "#f8fbff";
    ctx.fill();
    ctx.lineWidth = 2.5;
    ctx.strokeStyle = "#93c5fd";
    ctx.stroke();

    ctx.textAlign = "left";
    if (model.isDefenseMode || !model.featuredMission) {
      ctx.fillStyle = "#1d4ed8";
      ctx.font = "800 23px " + fontStack;
      ctx.fillText("▶ 이번 주 목표 · 방어 모드", 96, missionY + 52);
      ctx.fillStyle = "#0f172a";
      ctx.font = "800 30px " + fontStack;
      ctx.fillText("현재 포함률 방어 및 주간 추세 지속 추적", 96, missionY + 106);
      ctx.fillStyle = "#475569";
      ctx.font = "600 22px " + fontStack;
      ctx.fillText("상위 동시언급 경쟁사와 대결해 새로운 공략 질문을 탐색해 보세요.", 96, missionY + 152);
    } else {
      const fm = model.featuredMission;
      const kicker =
        "▶ 이번 주 미션 (" +
        fm.checkStateLabel +
        ") · " +
        fm.targetSourceLabel +
        " · " +
        fm.difficulty +
        " · " +
        fm.estimatedTime;
      ctx.fillStyle = "#1d4ed8";
      ctx.font = "800 21px " + fontStack;
      ctx.fillText(fitCanvasText(ctx, kicker, 888), 96, missionY + 44);
      ctx.fillStyle = "#0f172a";
      ctx.font = "900 28px " + fontStack;
      ctx.fillText(fitCanvasText(ctx, fm.actionTitle, 888), 96, missionY + 90);
      ctx.fillStyle = "#334155";
      ctx.font = "600 21px " + fontStack;
      const detailLines = wrapCanvasLines(ctx, fm.actionDetail, 888, 2);
      detailLines.forEach(function (line, i) {
        ctx.fillText(line, 96, missionY + 130 + i * 32);
      });
    }

    // 지역 배지 영역
    if (hasRegion) {
      drawRoundRect(ctx, 64, 836, 952, 78, 16);
      ctx.fillStyle = "#f1f5f9";
      ctx.fill();
      ctx.lineWidth = 1.5;
      ctx.strokeStyle = "#cbd5e1";
      ctx.stroke();

      const regSummary = model.regionBadges
        .map(function (b) { return b.text; })
        .join("  |  ");
      ctx.textAlign = "left";
      ctx.fillStyle = "#1e293b";
      ctx.font = "700 20px " + fontStack;
      ctx.fillText(fitCanvasText(ctx, "지역 배지: " + regSummary, 888), 96, 883);
    }

    // 하단 출처·고지 + 서비스 URL (2줄 분리, 잘림 방지)
    ctx.beginPath();
    ctx.moveTo(64, 938);
    ctx.lineTo(1016, 938);
    ctx.lineWidth = 2;
    ctx.strokeStyle = "#e2e8f0";
    ctx.stroke();

    ctx.textAlign = "center";
    const noticeCanvasFit = fitCanvasTextDynamic(ctx, model.footerNotice, 948, 18, 14, "700", fontStack);
    ctx.fillStyle = "#475569";
    ctx.font = "700 " + noticeCanvasFit.fontSize + "px " + fontStack;
    ctx.fillText(noticeCanvasFit.text, 540, 978);

    const urlLineCanvasFit = fitCanvasTextDynamic(
      ctx,
      "직접 비교하기: " + model.serviceUrl,
      948,
      18,
      14,
      "800",
      fontStack
    );
    ctx.fillStyle = "#1d4ed8";
    ctx.font = "800 " + urlLineCanvasFit.fontSize + "px " + fontStack;
    ctx.fillText(urlLineCanvasFit.text, 540, 1016);

    canvas.toBlob(async function (blob) {
      if (!blob) {
        setShareFeedback("PNG 이미지를 생성하지 못했습니다.");
        return;
      }

      if (action === "share") {
        const shareFilename =
          "genrank-mission-" +
          sanitizeFilenamePart(model.meName) +
          "-vs-" +
          sanitizeFilenamePart(model.rivalName) +
          "-" +
          sanitizeFilenamePart(model.weekStart) +
          ".png";
        const shareUrl = state.lastReportPayload
          ? buildBattleShareUrl(state.lastReportPayload)
          : model.serviceUrl;
        const shareTitle = "[뺏긴 질문 되찾기] " + model.meName + " vs " + model.rivalName;
        const shareText =
          model.meName +
          " vs " +
          model.rivalName +
          " · 뺏긴 질문 " +
          model.stolenCount +
          "개 (" +
          model.weekStart +
          ", 출처: GenRank.com)";
        try {
          if (typeof navigator.share === "function") {
            let sharedWithFile = false;
            if (typeof window.File === "function" && typeof navigator.canShare === "function") {
              const pngFile = new window.File([blob], shareFilename, { type: "image/png" });
              if (navigator.canShare({ files: [pngFile] })) {
                await navigator.share({
                  title: shareTitle,
                  text: shareText,
                  url: shareUrl,
                  files: [pngFile],
                });
                sharedWithFile = true;
              }
            }
            if (!sharedWithFile) {
              await navigator.share({
                title: shareTitle,
                text: shareText,
                url: shareUrl,
              });
            }
            setShareFeedback("공유 시트를 열었습니다.");
          } else {
            setShareFeedback("이 브라우저는 기본 공유를 지원하지 않아 PNG 저장을 이용해 주세요.");
          }
        } catch (err) {
          if (err && err.name === "AbortError") {
            setShareFeedback("공유가 취소되었습니다.");
          } else {
            setShareFeedback("모바일 공유에 실패했습니다. 대신 PNG 저장이나 링크 복사를 이용해 주세요.");
          }
        }
        return;
      }

      if (action === "copy") {
        try {
          if (navigator.clipboard && navigator.clipboard.write && typeof window.ClipboardItem === "function") {
            const item = new window.ClipboardItem({ "image/png": blob });
            await navigator.clipboard.write([item]);
            setShareFeedback("VS 카드 이미지를 클립보드에 복사했습니다.");
          } else {
            setShareFeedback("이 브라우저는 이미지 클립보드 복사를 지원하지 않아 PNG 저장을 이용해 주세요.");
          }
        } catch (_err) {
          setShareFeedback("이미지 복사에 실패했습니다. 대신 PNG 이미지 저장을 이용해 주세요.");
        }
        return;
      }

      const filename =
        "genrank-mission-" +
        sanitizeFilenamePart(model.meName) +
        "-vs-" +
        sanitizeFilenamePart(model.rivalName) +
        "-" +
        sanitizeFilenamePart(model.weekStart) +
        ".png";
      const objUrl = URL.createObjectURL(blob);
      const a = document.createElement("a");
      a.href = objUrl;
      a.download = filename;
      document.body.appendChild(a);
      a.click();
      document.body.removeChild(a);
      setTimeout(function () {
        URL.revokeObjectURL(objUrl);
      }, 1000);
      setShareFeedback("PNG 이미지를 저장했습니다 (" + filename + ").");
    }, "image/png");
  }

  function setShareFeedback(message) {
    if (!el.shareFeedback) return;
    el.shareFeedback.textContent = message;
    el.shareFeedback.classList.remove("hidden");
  }

  function syncShareCardSection(payload) {
    if (!payload || !payload.diagnosis) return;
    const d = payload.diagnosis;
    const missions = Array.isArray(d.missions) ? d.missions : [];
    const pairKey = currentPairKey(payload);
    const savedList = pairKey ? MissionStore.getPairMissions(pairKey) : [];

    clearNode(el.shareMissionSelect);
    if (missions.length === 0) {
      const opt = createEl("option", "", d.status === "ok" ? "방어 모드 (뺏긴 질문 0개)" : "선택할 미션 없음");
      opt.value = "";
      el.shareMissionSelect.appendChild(opt);
      el.shareMissionSelect.disabled = true;
      state.shareMissionId = "";
    } else {
      el.shareMissionSelect.disabled = false;
      // 선택/완료된 미션을 기본 선택으로 우선 추천
      let preferredId = state.shareMissionId;
      const validIds = new Set(missions.map(function (m) { return m.id; }));
      if (!preferredId || !validIds.has(preferredId)) {
        const savedMatched = missions.find(function (m) {
          return savedList.some(function (s) {
            return (m.question_slug && s.question_slug === m.question_slug) || s.card_id === m.id;
          });
        });
        preferredId = savedMatched ? savedMatched.id : missions[0].id;
      }
      state.shareMissionId = preferredId;

      for (const m of missions) {
        const saved = pairKey ? MissionStore.findSavedMission(pairKey, m) : null;
        const prefix = saved ? (saved.status === "done" ? "[완료] " : "[선택] ") : "";
        const opt = createEl(
          "option",
          "",
          prefix + "[" + (m.steal_grade_label || "미션") + "] " + truncateLabel(m.question_text, 44)
        );
        opt.value = m.id;
        el.shareMissionSelect.appendChild(opt);
      }
      el.shareMissionSelect.value = state.shareMissionId;
    }

    const selectedMission =
      missions.find(function (m) { return m.id === state.shareMissionId; }) || missions[0] || null;
    const model = buildShareCardModel(payload, selectedMission);
    renderShareCardSvg(el.shareCardPreview, model);
  }

  /* ============================================================
     미션 보드 / 지역 배지 / 주간 스코어보드 / 출처 역추적 렌더러
     ============================================================ */

  function renderRegionBadges(regionBadges) {
    clearNode(el.regionBadgesStrip);
    if (!Array.isArray(regionBadges) || regionBadges.length === 0) {
      el.regionBadgesStrip.classList.add("hidden");
      return;
    }

    const top3 = regionBadges.slice(0, 3);
    el.regionBadgesStrip.classList.remove("hidden");

    const title = createEl("span", "region-strip-label", "지역 순위 배지");
    el.regionBadgesStrip.appendChild(title);

    const list = createEl("div", "region-badges-list");
    for (const badge of top3) {
      const tone = badge.tone || "info";
      const chip = createEl("span", "region-badge tone-" + tone);
      chip.appendChild(createEl("span", "region-badge-tag", badge.label || badge.code));
      chip.appendChild(createEl("span", "region-badge-text", badge.text || ""));
      list.appendChild(chip);
    }
    el.regionBadgesStrip.appendChild(list);
  }

  function renderBoardKpis(payload) {
    clearNode(el.boardKpis);
    const d = payload.diagnosis || {};
    const ev = d.evidence || {};
    const ranking = ev.ranking || {};
    const meRank = ranking.me || {};
    const rivalRank = ranking.rival || {};
    const missions = Array.isArray(d.missions) ? d.missions : [];
    const missingQs = Array.isArray(ev.missing_questions) ? ev.missing_questions : [];
    const pairKey = currentPairKey(payload);
    const savedList = pairKey ? MissionStore.getPairMissions(pairKey) : [];

    // KPI 1: 뺏긴 질문 N개
    const criticalCount = missions.filter(function (m) {
      return m.card_kind === "question" && m.steal_grade === "critical";
    }).length;
    const highCount = missions.filter(function (m) {
      return m.card_kind === "question" && m.steal_grade === "high";
    }).length;
    const stolenCard = createEl(
      "div",
      "board-kpi " + (missingQs.length > 0 ? "kpi-tone-danger" : "kpi-tone-ok")
    );
    stolenCard.appendChild(createEl("p", "board-kpi-label", "뺏긴 질문"));
    stolenCard.appendChild(createEl("p", "board-kpi-value", missingQs.length + "개"));
    stolenCard.appendChild(
      createEl(
        "p",
        "board-kpi-sub",
        missingQs.length > 0
          ? "완전 뺏김 " + criticalCount + "개 · 심각 열세 " + highCount + "개"
          : d.status === "ok"
          ? "방어 모드 · 경쟁사 대비 누락 질문 없음"
          : "확인된 뺏긴 질문 없음"
      )
    );
    el.boardKpis.appendChild(stolenCard);

    // KPI 2: 4주 포함률 격차 (분모 병기)
    const meRate = toFiniteNumber(meRank.inclusion_rate_4w);
    const rivalRate = toFiniteNumber(rivalRank.inclusion_rate_4w);
    let gapValue = "-";
    let gapTone = "kpi-tone-neutral";
    if (meRate !== null && rivalRate !== null) {
      const diffPp = Number(((meRate - rivalRate) * 100).toFixed(1));
      gapValue = diffPp > 0 ? "+" + diffPp.toFixed(1) + "%p" : diffPp.toFixed(1) + "%p";
      gapTone = diffPp < -0.05 ? "kpi-tone-danger" : diffPp > 0.05 ? "kpi-tone-ok" : "kpi-tone-neutral";
    }
    const gapCard = createEl("div", "board-kpi " + gapTone);
    gapCard.appendChild(createEl("p", "board-kpi-label", "4주 포함률 격차"));
    gapCard.appendChild(createEl("p", "board-kpi-value", gapValue));
    gapCard.appendChild(
      createEl(
        "p",
        "board-kpi-sub",
        "내 " +
          formatMentionsRate(meRank.mentions_4w, meRank.trials_4w, meRank.inclusion_rate_4w) +
          " · 경쟁 " +
          formatMentionsRate(rivalRank.mentions_4w, rivalRank.trials_4w, rivalRank.inclusion_rate_4w)
      )
    );
    el.boardKpis.appendChild(gapCard);

    // KPI 3: 이번 주 미션 진행 (완료 / 선택)
    const selectedCount = savedList.length;
    const doneCount = savedList.filter(function (m) {
      return m.status === "done";
    }).length;
    const progressTone =
      doneCount > 0 ? "kpi-tone-ok" : selectedCount > 0 ? "kpi-tone-info" : "kpi-tone-neutral";
    const progressCard = createEl("div", "board-kpi " + progressTone);
    progressCard.appendChild(createEl("p", "board-kpi-label", "이번 주 미션 진행"));
    progressCard.appendChild(createEl("p", "board-kpi-value", doneCount + " / " + selectedCount + " 완료"));
    progressCard.appendChild(
      createEl(
        "p",
        "board-kpi-sub",
        selectedCount > 0
          ? "선택된 미션 " + selectedCount + "건 저장됨 (브라우저)"
          : missions.length > 0
          ? "아래 카드에서 이번 주 미션 1~3장을 담아보세요"
          : "진행 중인 공략 미션 없음"
      )
    );
    el.boardKpis.appendChild(progressCard);
  }

  function renderWeeklyScoreboard(payload) {
    clearNode(el.weeklyScoreboard);
    const d = payload.diagnosis || {};
    const pairKey = currentPairKey(payload);
    const savedMissions = pairKey ? MissionStore.getPairMissions(pairKey) : [];
    const isMock = payload.mode === "mock";
    const isSim = Boolean(payload.simulated_next_week);

    if (savedMissions.length === 0 && !isMock) {
      el.weeklyScoreboard.classList.add("hidden");
      return;
    }

    el.weeklyScoreboard.classList.remove("hidden");

    const head = createEl("div", "scoreboard-head");
    const titleWrap = createEl("div", "scoreboard-title-wrap");
    titleWrap.appendChild(createEl("h3", "scoreboard-title", "주간 재측정 스코어보드"));
    if (isSim) {
      titleWrap.appendChild(createEl("span", "badge badge-sim", "시뮬레이션 예시"));
    }
    head.appendChild(titleWrap);

    if (isMock && d.me && d.rival) {
      const simBtn = createEl(
        "button",
        isSim ? "btn btn-outline btn-sm" : "btn btn-secondary btn-sm",
        isSim ? "현재 주(기준) 데이터로 돌아가기" : "다음 주 재측정 시뮬레이션 보기"
      );
      simBtn.type = "button";
      simBtn.id = "btn-simulate-next";
      simBtn.addEventListener("click", function () {
        runDiagnosis(d.me.id, d.rival.id, (d.category && d.category.key) || "", !isSim);
      });
      head.appendChild(simBtn);
    }
    el.weeklyScoreboard.appendChild(head);

    if (savedMissions.length === 0) {
      const hint = createEl(
        "p",
        "scoreboard-empty",
        isSim
          ? "시뮬레이션 예시 주(" +
              (payload.week_start || "-") +
              ") 화면입니다. 현재 주 데이터로 돌아가 미션 1~3장을 담고 완료 체크한 뒤 다시 시뮬레이션을 열면 탈환/추격 승패 판정을 확인할 수 있습니다."
          : "아래 미션 카드에서 [이번 주 미션 담기] 또는 [실행 완료 체크]를 누르면 기준선이 저장됩니다. 예시 모드에서는 우측 버튼으로 다음 주 재측정 판정 흐름을 바로 체험할 수 있습니다."
      );
      el.weeklyScoreboard.appendChild(hint);
      return;
    }

    const list = createEl("div", "scoreboard-list");
    for (const saved of savedMissions) {
      const j = judgeMission(saved, payload);
      const row = createEl("div", "scoreboard-item judge-" + j.tone);

      const top = createEl("div", "scoreboard-item-top");
      const badgeWrap = createEl("div", "badge-group");
      badgeWrap.appendChild(createEl("span", "judge-badge judge-badge-" + j.tone, j.label));
      if (j.isUnfinished) {
        badgeWrap.appendChild(createEl("span", "badge badge-neutral", "미완료 관찰"));
      } else {
        badgeWrap.appendChild(createEl("span", "badge badge-ok", "실행 완료"));
      }
      top.appendChild(badgeWrap);

      const removeBtn = createEl("button", "btn-link-muted", "기록 삭제");
      removeBtn.type = "button";
      removeBtn.addEventListener("click", function () {
        MissionStore.removeById(pairKey, saved.mission_id);
        refreshMissionViews();
      });
      top.appendChild(removeBtn);
      row.appendChild(top);

      row.appendChild(createEl("p", "scoreboard-question", saved.question_text || saved.action_title));
      if (saved.user_note) {
        row.appendChild(createEl("p", "scoreboard-note", "내 메모: " + saved.user_note));
      }
      if (j.comparisonText) {
        row.appendChild(createEl("p", "scoreboard-metrics", j.comparisonText));
      }
      row.appendChild(createEl("p", "scoreboard-summary", j.summaryLine));

      const histMap = d.question_histories && typeof d.question_histories === "object" ? d.question_histories : {};
      const histItem = saved.question_slug ? histMap[saved.question_slug] : null;
      if (histItem && histItem.summary_text) {
        row.appendChild(createEl("p", "scoreboard-footnote", histItem.summary_text));
      }

      for (const noteText of j.notes) {
        row.appendChild(createEl("p", "scoreboard-footnote", noteText));
      }

      if (j.canResetBaseline) {
        const resetBtn = createEl("button", "btn btn-outline btn-sm", "현재 주를 새 기준선으로 재설정");
        resetBtn.type = "button";
        resetBtn.addEventListener("click", function () {
          MissionStore.resetBaseline(pairKey, saved.mission_id, payload);
          refreshMissionViews();
        });
        row.appendChild(resetBtn);
      }

      list.appendChild(row);
    }
    el.weeklyScoreboard.appendChild(list);
  }

  function renderDefenseMode(payload) {
    clearNode(el.defenseModeBox);
    const d = payload.diagnosis || {};
    const ev = d.evidence || {};
    const ranking = ev.ranking || {};
    const meRank = ranking.me || {};
    const rivalRank = ranking.rival || {};
    const meName = (d.me && d.me.name) || "내 브랜드";
    const rivalName = (d.rival && d.rival.name) || "경쟁사";
    const defense = d.defense_info || {};
    const watchQs = Array.isArray(defense.watch_questions) ? defense.watch_questions : [];
    const suggested = Array.isArray(defense.suggested_rivals) ? defense.suggested_rivals : [];

    // 1. 녹색 방어 배너
    const banner = createEl("div", "defense-banner");
    const shield = createEl("span", "defense-shield", "✓");
    shield.setAttribute("aria-hidden", "true");
    const bannerBody = createEl("div", "defense-banner-body");
    bannerBody.appendChild(
      createEl("h3", "defense-title", "현재 " + rivalName + "에게 뺏긴 질문이 0개입니다")
    );
    bannerBody.appendChild(
      createEl(
        "p",
        "defense-desc",
        "4주 포함률 비교: " +
          meName +
          " " +
          formatMentionsRate(meRank.mentions_4w, meRank.trials_4w, meRank.inclusion_rate_4w) +
          " vs " +
          rivalName +
          " " +
          formatMentionsRate(rivalRank.mentions_4w, rivalRank.trials_4w, rivalRank.inclusion_rate_4w) +
          " · 없는 문제를 지어내지 않고 현재 우위를 방어하는 모드로 전환했습니다."
      )
    );
    banner.appendChild(shield);
    banner.appendChild(bannerBody);
    el.defenseModeBox.appendChild(banner);

    // 2. 경쟁사 추격 주시 질문 (최대 2장)
    if (watchQs.length > 0) {
      el.defenseModeBox.appendChild(createEl("h4", "subsection-title", "경쟁사 추격 주시 질문"));
      const watchWrap = createEl("div", "watch-list");
      for (const wq of watchQs) {
        const card = createEl("div", "watch-card");
        const head = createEl("div", "watch-card-head");
        head.appendChild(createEl("span", "badge badge-ok", "방어 주시"));
        const leadPp = wq.lead_gap !== null && wq.lead_gap !== undefined ? (Number(wq.lead_gap) * 100).toFixed(1) + "%p 우위" : "";
        if (leadPp) head.appendChild(createEl("span", "watch-lead", leadPp));
        card.appendChild(head);
        card.appendChild(createEl("p", "watch-question", wq.text || wq.slug));
        card.appendChild(
          createEl(
            "p",
            "watch-stats",
            meName +
              " " +
              formatMentionsRate(wq.me_mentions, wq.me_trials, wq.me_rate) +
              " vs " +
              rivalName +
              " " +
              formatMentionsRate(wq.rival_mentions, wq.rival_trials, wq.rival_rate)
          )
        );
        watchWrap.appendChild(card);
      }
      el.defenseModeBox.appendChild(watchWrap);
    }

    // 3. 더 강한 상대와 대결하기 CTA
    if (suggested.length > 0) {
      const ctaBox = createEl("div", "defense-cta-box");
      ctaBox.appendChild(createEl("h4", "defense-cta-title", "더 강한 경쟁사와 뺏긴 질문 찾아보기"));
      ctaBox.appendChild(
        createEl(
          "p",
          "defense-cta-sub",
          meName + "과 AI 답변에서 자주 함께 언급되는 다른 브랜드와 대결해 새로운 공략 질문을 탐색하세요."
        )
      );
      const btnRow = createEl("div", "defense-cta-actions");
      for (const r of suggested) {
        const btn = createEl(
          "button",
          "btn btn-outline btn-sm",
          "[" + r.name + "]과 뺏긴 질문 찾아보기"
        );
        btn.type = "button";
        btn.addEventListener("click", function () {
          switchRivalAndDiagnose(r, d);
        });
        btnRow.appendChild(btn);
      }
      ctaBox.appendChild(btnRow);
      el.defenseModeBox.appendChild(ctaBox);
    }
  }

  async function switchRivalAndDiagnose(suggestedRival, diagnosis) {
    if (!diagnosis || !diagnosis.me || !diagnosis.me.id) return;
    const catKey = (diagnosis.category && diagnosis.category.key) || "";
    const meEntity = {
      id: diagnosis.me.id,
      name: diagnosis.me.name,
      categories: catKey ? [{ key: catKey, name_ko: diagnosis.category.name || catKey }] : [],
    };

    if (suggestedRival.id) {
      selectEntity("me", meEntity);
      selectEntity("rival", {
        id: suggestedRival.id,
        name: suggestedRival.name,
        categories: catKey ? [{ key: catKey, name_ko: diagnosis.category.name || catKey }] : [],
      });
      if (catKey) el.selectCategory.value = catKey;
      await runDiagnosis(diagnosis.me.id, suggestedRival.id, catKey, false);
    } else {
      el.inputRival.value = suggestedRival.name || "";
      el.inputRival.scrollIntoView({ behavior: "smooth", block: "center" });
      await handleSearch("rival");
    }
  }

  /* ============================================================
     LLM AI 전략 코치 & 미션별 실행 초안 UI
     ============================================================ */

  function makeLlmPairSignature(payload) {
    if (!payload || !payload.diagnosis) return "";
    const d = payload.diagnosis;
    return [
      payload.mode === "live" ? "live" : "mock",
      (d.me && d.me.id) || "",
      (d.rival && d.rival.id) || "",
      (d.category && d.category.key) || "",
      payload.simulated_next_week ? "sim" : "curr",
    ].join("::");
  }

  function resetLlmState(newSignature) {
    state.llm.pairSignature = newSignature || "";
    state.llm.pairEpoch += 1;
    state.llm.analyzing = false;
    state.llm.analysis = null;
    state.llm.analysisLlm = null;
    state.llm.analysisCached = false;
    state.llm.setupGuide = null;
    state.llm.setupMessage = "";
    state.llm.error = null;
    state.llm.assets = {};
    state.llm.pendingFocusAssetKey = "";
    state.llm.sources = {};
    state.llm.pendingFocusSourceKey = "";
  }

  function formatProviderModel(llmObj) {
    if (!llmObj || typeof llmObj !== "object") return "";
    return [llmObj.provider, llmObj.model].filter(Boolean).join("/");
  }

  function updateLlmStatus(llmInfo) {
    const configured = Boolean(llmInfo && llmInfo.configured);
    state.llmStatus = {
      loaded: true,
      configured: configured,
      provider: (llmInfo && llmInfo.provider) || null,
      model: (llmInfo && llmInfo.model) || null,
    };

    if (el.llmStatusBadge) {
      const pm = formatProviderModel(state.llmStatus);
      if (configured) {
        el.llmStatusBadge.className = "badge badge-llm-on";
        el.llmStatusBadge.textContent = "LLM 연결됨 · " + (pm || "설정됨");
      } else {
        el.llmStatusBadge.className = "badge badge-llm-off";
        el.llmStatusBadge.textContent = "LLM 미연결 — 규칙 엔진 결과만 표시 중";
      }
    }

    if (el.aiCoachIdleText) {
      const pm = formatProviderModel(state.llmStatus);
      if (configured) {
        el.aiCoachIdleText.textContent =
          "[AI 코치 분석 실행] 버튼을 누르면 연결된 LLM(" +
          (pm || "설정됨") +
          ")이 현재 진단 근거 팩을 분석해 원인 가설·우선순위·월~금 실행 계획을 제안합니다. (자동 호출하지 않습니다.)";
      } else {
        el.aiCoachIdleText.textContent =
          "현재 서버에 LLM이 연결되지 않아 규칙 엔진 실측 결과만 표시 중입니다. 아래 환경변수 설정 후 이용할 수 있습니다.";
      }
    }

    if (state.lastReportPayload) {
      renderAiCoachPanel();
      renderMissionBoard(state.lastReportPayload);
      renderCitedPages(state.lastReportPayload);
    }
  }

  const LLM_REQUEST_TIMEOUT_MS = 45000;
  const API_REQUEST_TIMEOUT_MS = 25000;

  async function postJson(url, bodyObj, timeoutMs) {
    const limitMs = Number(timeoutMs) > 0 ? Number(timeoutMs) : LLM_REQUEST_TIMEOUT_MS;
    const controller = typeof AbortController === "function" ? new AbortController() : null;
    const timer = controller
      ? setTimeout(function () {
          controller.abort();
        }, limitMs)
      : null;

    let resp;
    try {
      const fetchOpts = {
        method: "POST",
        headers: {
          "Content-Type": "application/json",
          Accept: "application/json",
        },
        body: JSON.stringify(bodyObj),
      };
      if (controller) fetchOpts.signal = controller.signal;
      resp = await fetch(url, fetchOpts);
    } catch (err) {
      if (err && err.name === "AbortError") {
        return {
          ok: false,
          status: 504,
          data: {
            error:
              "AI 응답 대기 시간(" +
              Math.round(limitMs / 1000) +
              "초)을 초과했습니다. 잠시 후 다시 시도해 주세요.",
            code: "CLIENT_TIMEOUT",
          },
        };
      }
      return {
        ok: false,
        status: 0,
        data: { error: "서버와 연결할 수 없습니다. 네트워크 상태를 확인해 주세요.", code: "NETWORK_ERROR" },
      };
    } finally {
      if (timer) clearTimeout(timer);
    }

    let data = null;
    try {
      data = await resp.json();
    } catch (_err) {
      data = null;
    }

    if (!resp.ok) {
      const fallbackMsg = "요청 처리에 실패했습니다 (HTTP " + resp.status + ").";
      const errData =
        data && typeof data === "object"
          ? Object.assign({}, data)
          : { error: fallbackMsg, code: "HTTP_" + resp.status };
      const retryHeader = resp.headers && resp.headers.get ? resp.headers.get("Retry-After") : null;
      if (retryHeader && !errData.retry_after) {
        errData.retry_after = retryHeader;
      }
      return {
        ok: false,
        status: resp.status,
        data: errData,
      };
    }
    return { ok: true, status: resp.status, data: data || {} };
  }

  function buildLlmBaseRequest(payload) {
    const d = (payload && payload.diagnosis) || {};
    const meId = (d.me && d.me.id) || (state.selected.me && state.selected.me.id) || "";
    const rivalId = (d.rival && d.rival.id) || (state.selected.rival && state.selected.rival.id) || "";
    const categoryKey = (d.category && d.category.key) || (el.selectCategory && el.selectCategory.value) || "";
    const req = {
      me: meId,
      rival: rivalId,
      simulate_next: Boolean(payload && payload.simulated_next_week),
    };
    if (categoryKey) req.category = categoryKey;
    return req;
  }

  function renderLlmSetupGuide(container, message, setupGuide) {
    clearNode(container);
    container.appendChild(createEl("h3", "llm-setup-title", "LLM 미연결 — 설정 안내"));
    container.appendChild(
      createEl(
        "p",
        "llm-setup-desc",
        message ||
          "LLM 환경변수가 설정되지 않아 AI 분석·초안 생성을 실행할 수 없습니다. 아래 규칙 엔진 미션 보드는 그대로 이용할 수 있습니다."
      )
    );

    const guide = setupGuide && typeof setupGuide === "object" ? setupGuide : null;
    if (guide && Array.isArray(guide.env_vars) && guide.env_vars.length > 0) {
      container.appendChild(createEl("p", "llm-setup-subhead", "필요한 환경변수"));
      const ul = createEl("ul", "llm-env-list");
      for (const item of guide.env_vars) {
        if (!item || !item.name) continue;
        const li = document.createElement("li");
        li.appendChild(createEl("code", "llm-env-code", item.name));
        li.appendChild(document.createTextNode(" — " + (item.description || "")));
        ul.appendChild(li);
      }
      container.appendChild(ul);
    }

    if (guide && Array.isArray(guide.free_options) && guide.free_options.length > 0) {
      container.appendChild(createEl("p", "llm-setup-subhead", "무료 티어 · 로컬 모델 설정 예시"));
      const grid = createEl("div", "llm-options-grid");
      for (const opt of guide.free_options) {
        if (!opt) continue;
        const card = createEl("div", "llm-option-card");
        card.appendChild(createEl("p", "llm-option-name", opt.name || opt.provider || "옵션"));
        if (opt.example_env && typeof opt.example_env === "object") {
          const lines = Object.entries(opt.example_env).map(function (entry) {
            return entry[0] + "=" + entry[1];
          });
          card.appendChild(createEl("pre", "llm-option-pre", lines.join("\n")));
        }
        grid.appendChild(card);
      }
      container.appendChild(grid);
    }
  }

  function buildLlmWarningsBox(warningsObj, topObj) {
    const w = warningsObj && typeof warningsObj === "object" ? warningsObj : {};
    const top = topObj && typeof topObj === "object" ? topObj : {};

    const unverifiedQuotes = Array.isArray(w.unverified_quotes)
      ? w.unverified_quotes
      : Array.isArray(top.unverified_quotes)
      ? top.unverified_quotes
      : [];
    const unverified = Array.isArray(w.unverified_numbers)
      ? w.unverified_numbers
      : Array.isArray(top.unverified_numbers)
      ? top.unverified_numbers
      : [];
    const unverifiedUrls = Array.isArray(w.unverified_urls)
      ? w.unverified_urls
      : Array.isArray(top.unverified_urls)
      ? top.unverified_urls
      : [];
    const causal = Array.isArray(w.causal_claims)
      ? w.causal_claims
      : Array.isArray(top.causal_claims)
      ? top.causal_claims
      : [];
    const droppedEids = Array.isArray(w.dropped_evidence_ids)
      ? w.dropped_evidence_ids
      : Array.isArray(top.dropped_evidence_ids)
      ? top.dropped_evidence_ids
      : [];
    const droppedHypCount = Number(w.dropped_hypotheses_count) || 0;

    const messages = [];
    if (unverifiedQuotes.length > 0) {
      messages.push(
        "원문 발췌본에서 일치 확인되지 않은 인용구: " +
          unverifiedQuotes
            .map(function (q) {
              return "“" + q + "”";
            })
            .join(", ") +
          " (실제 페이지 원문과 대조 확인 필요)"
      );
    }
    if (unverified.length > 0) {
      messages.push(
        "근거에서 확인되지 않은 수치: " +
          unverified.join(", ") +
          " (GenRank 실측 데이터와 대조 확인 필요)"
      );
    }
    if (unverifiedUrls.length > 0) {
      messages.push(
        "근거에 없는 외부 URL 자동 제거: " +
          unverifiedUrls.join(", ") +
          " (실제 공식 페이지 주소 확인 필요)"
      );
    }
    if (causal.length > 0) {
      messages.push(
        "인과·보장 표현 감지: " +
          causal.join(", ") +
          " (가설이며 순위 상승을 보장하지 않습니다)"
      );
    }
    if (droppedEids.length > 0 || droppedHypCount > 0) {
      const dropParts = [];
      if (droppedEids.length > 0) dropParts.push("유효하지 않은 근거 ID " + droppedEids.join(", "));
      if (droppedHypCount > 0) dropParts.push("근거 미연결 가설 " + droppedHypCount + "건");
      messages.push("근거 없는 항목 제외: " + dropParts.join(" · "));
    }

    if (messages.length === 0) return null;

    const box = createEl("div", "ai-warnings-box");
    box.setAttribute("role", "status");
    box.appendChild(createEl("p", "ai-warnings-title", "AI 출력 자동 검증 경고 (숨기지 않고 표시)"));
    const list = createEl("ul", "ai-warnings-list");
    for (const msg of messages) {
      list.appendChild(createEl("li", "", msg));
    }
    box.appendChild(list);
    return box;
  }

  function confidenceMeta(conf) {
    const c = String(conf || "").toLowerCase();
    if (c === "high") return { label: "신뢰도: 높음", cls: "badge badge-conf-high" };
    if (c === "medium") return { label: "신뢰도: 중간", cls: "badge badge-conf-medium" };
    return { label: "신뢰도: 낮음", cls: "badge badge-conf-low" };
  }

  function renderEvidenceIdChips(evidenceIds, evidencePack) {
    if (!Array.isArray(evidenceIds) || evidenceIds.length === 0) return null;
    const packMap = new Map();
    if (Array.isArray(evidencePack)) {
      for (const item of evidencePack) {
        if (item && item.id) {
          packMap.set(String(item.id), {
            category: String(item.category || ""),
            summary: String(item.summary || ""),
          });
        }
      }
    }

    const wrap = createEl("div", "ai-ev-wrap");
    const row = createEl("div", "ai-ev-row");
    row.appendChild(createEl("span", "mission-meta-kicker", "근거 ID"));
    const detailBox = createEl("div", "ai-ev-detail hidden");
    detailBox.setAttribute("role", "status");
    detailBox.setAttribute("aria-live", "polite");

    let activeKey = "";
    const chipButtons = [];

    for (const eid of evidenceIds) {
      const key = String(eid || "").trim();
      if (!key) continue;
      const info = packMap.get(key);
      const summary = info ? info.summary : "";
      const chip = createEl("button", "ai-ev-chip", key);
      chip.type = "button";
      chip.setAttribute("aria-expanded", "false");
      if (summary) {
        chip.title = key + ": " + summary;
        chip.setAttribute("aria-label", key + " 근거 보기: " + summary);
      } else {
        chip.title = key;
        chip.setAttribute("aria-label", key + " 근거 ID");
      }

      chip.addEventListener("click", function () {
        if (activeKey === key) {
          activeKey = "";
          detailBox.classList.add("hidden");
          clearNode(detailBox);
          for (const b of chipButtons) {
            b.classList.remove("is-active");
            b.setAttribute("aria-expanded", "false");
          }
          return;
        }
        activeKey = key;
        for (const b of chipButtons) {
          const isCurrent = b === chip;
          b.classList.toggle("is-active", isCurrent);
          b.setAttribute("aria-expanded", isCurrent ? "true" : "false");
        }
        clearNode(detailBox);
        detailBox.appendChild(createEl("span", "ai-ev-detail-id", key));
        detailBox.appendChild(
          document.createTextNode(
            " " + (summary || "해당 근거 ID의 요약 설명이 응답에 포함되지 않았습니다.")
          )
        );
        detailBox.classList.remove("hidden");
      });

      chipButtons.push(chip);
      row.appendChild(chip);
    }

    wrap.appendChild(row);
    wrap.appendChild(detailBox);
    return wrap;
  }

  function getLlmPriorityMap() {
    const map = new Map();
    const analysis = state.llm.analysis;
    if (!analysis || !Array.isArray(analysis.mission_priorities)) return map;
    for (const mp of analysis.mission_priorities) {
      if (!mp) continue;
      if (mp.mission_id) map.set(String(mp.mission_id), mp);
      if (mp.question_slug) map.set("slug:" + String(mp.question_slug), mp);
    }
    return map;
  }

  function renderAiCoachPanel() {
    if (!el.aiCoachSection) return;

    const hasReport = Boolean(state.lastReportPayload && state.lastReportPayload.diagnosis);
    const isConfigured = Boolean(state.llmStatus.configured);
    const statusLoaded = Boolean(state.llmStatus.loaded);

    if (el.btnLlmAnalyze) {
      const disabled = !hasReport || !isConfigured || state.llm.analyzing;
      el.btnLlmAnalyze.disabled = disabled;
      el.btnLlmAnalyze.setAttribute("aria-busy", state.llm.analyzing ? "true" : "false");
      el.btnLlmAnalyze.textContent = state.llm.analyzing
        ? "AI 코치 분석 중..."
        : state.llm.analysis
        ? "AI 코치 다시 분석"
        : "AI 코치 분석 실행";
    }

    if (el.aiCoachBtnReason) {
      if (statusLoaded && !isConfigured) {
        el.aiCoachBtnReason.textContent = "LLM 미연결로 비활성화됨 (아래 환경변수 안내 확인)";
        el.aiCoachBtnReason.classList.remove("hidden");
      } else {
        el.aiCoachBtnReason.textContent = "";
        el.aiCoachBtnReason.classList.add("hidden");
      }
    }

    el.aiCoachIdle.classList.add("hidden");
    el.aiCoachLoading.classList.add("hidden");
    el.aiCoachSetup.classList.add("hidden");
    el.aiCoachError.classList.add("hidden");
    el.aiCoachResult.classList.add("hidden");

    if (state.llm.analyzing) {
      el.aiCoachLoading.classList.remove("hidden");
      return;
    }

    if (state.llm.setupGuide || state.llm.setupMessage || (statusLoaded && !isConfigured)) {
      renderLlmSetupGuide(
        el.aiCoachSetup,
        state.llm.setupMessage ||
          "서버에 LLM 환경변수가 설정되지 않아 AI 코치 분석·초안 생성 버튼이 비활성화되었습니다. 아래 규칙 엔진 실측 미션 보드는 그대로 이용할 수 있습니다.",
        state.llm.setupGuide || DEFAULT_LLM_SETUP_GUIDE
      );
      el.aiCoachSetup.classList.remove("hidden");
      return;
    }

    if (state.llm.error) {
      clearNode(el.aiCoachError);
      const retryNote = state.llm.error.retryAfter
        ? " (약 " + state.llm.error.retryAfter + "초 후 재시도 권장)"
        : "";
      el.aiCoachError.appendChild(
        createEl("p", "llm-error-text", (state.llm.error.message || "AI 분석 중 오류가 발생했습니다.") + retryNote)
      );
      const retryBtn = createEl("button", "btn btn-outline btn-sm", "다시 시도");
      retryBtn.type = "button";
      retryBtn.addEventListener("click", runLlmAnalyze);
      el.aiCoachError.appendChild(retryBtn);
      el.aiCoachError.classList.remove("hidden");
      return;
    }

    if (!state.llm.analysis) {
      el.aiCoachIdle.classList.remove("hidden");
      return;
    }

    const analysis = state.llm.analysis;
    const llmInfo = state.llm.analysisLlm || analysis.llm || {};
    const evidencePack = Array.isArray(analysis.evidence_pack) ? analysis.evidence_pack : [];
    const d = (state.lastReportPayload && state.lastReportPayload.diagnosis) || {};
    const missions = Array.isArray(d.missions) ? d.missions : [];
    const missionLookup = new Map();
    missions.forEach(function (m, idx) {
      const entry = { mission: m, ruleRank: idx + 1 };
      if (m.id) missionLookup.set(String(m.id), entry);
      if (m.question_slug) missionLookup.set("slug:" + String(m.question_slug), entry);
    });

    clearNode(el.aiCoachResult);

    // 메타 줄
    const metaRow = createEl("div", "ai-result-meta");
    const metaBadges = createEl("div", "badge-group");
    const pm = formatProviderModel(llmInfo);
    metaBadges.appendChild(
      createEl("span", "badge badge-llm-on", "AI 해석 결과 · " + (pm || "연결된 모델"))
    );
    if (state.llm.analysisCached) {
      metaBadges.appendChild(createEl("span", "badge badge-cached", "캐시된 AI 결과"));
    }
    metaRow.appendChild(metaBadges);
    metaRow.appendChild(
      createEl(
        "span",
        "",
        "※ 수치는 GenRank 실측이며, 아래는 근거 팩 기반 가설·우선순위 제안입니다. 순위 상승을 보장하지 않습니다."
      )
    );
    el.aiCoachResult.appendChild(metaRow);

    // 자동 검증 경고 박스 (있을 때만 표시)
    const warningsBox = buildLlmWarningsBox(analysis.warnings, analysis);
    if (warningsBox) {
      el.aiCoachResult.appendChild(warningsBox);
    }

    // 핵심 요약 (executive_summary)
    if (analysis.executive_summary) {
      const summaryBox = createEl("div", "ai-summary-box");
      summaryBox.appendChild(createEl("p", "ai-summary-kicker", "AI 코치 핵심 요약"));
      summaryBox.appendChild(createEl("p", "ai-summary-text", analysis.executive_summary));
      el.aiCoachResult.appendChild(summaryBox);
    }

    // 원인 가설 카드 (root_cause_hypotheses)
    const hyps = Array.isArray(analysis.root_cause_hypotheses) ? analysis.root_cause_hypotheses : [];
    if (hyps.length > 0) {
      const hypBlock = createEl("div", "ai-section-block");
      hypBlock.appendChild(createEl("h3", "ai-block-title", "원인 가설 (근거 팩 연결)"));
      const grid = createEl("div", "ai-hyp-grid");

      for (const h of hyps) {
        if (!h || typeof h !== "object") continue;
        const card = createEl("div", "ai-hyp-card");
        const head = createEl("div", "ai-hyp-head");
        head.appendChild(createEl("h4", "ai-hyp-title", h.title || "원인 가설"));
        const conf = confidenceMeta(h.confidence);
        head.appendChild(createEl("span", conf.cls, conf.label));
        card.appendChild(head);

        const evRow = renderEvidenceIdChips(h.evidence_ids, evidencePack);
        if (evRow) card.appendChild(evRow);

        if (h.reasoning) {
          card.appendChild(createEl("p", "ai-hyp-reasoning", h.reasoning));
        }
        if (h.counterpoint) {
          const cp = createEl("p", "ai-hyp-counterpoint");
          cp.appendChild(createEl("span", "ai-counterpoint-tag", "반론·다른 설명"));
          cp.appendChild(document.createTextNode(h.counterpoint));
          card.appendChild(cp);
        }
        grid.appendChild(card);
      }

      hypBlock.appendChild(grid);
      el.aiCoachResult.appendChild(hypBlock);
    }

    // LLM 미션 재순위 (mission_priorities)
    const priorities = Array.isArray(analysis.mission_priorities) ? analysis.mission_priorities : [];
    if (priorities.length > 0) {
      const prBlock = createEl("div", "ai-section-block");
      prBlock.appendChild(createEl("h3", "ai-block-title", "AI 미션 우선순위 재조정"));
      const prList = createEl("div", "ai-priority-list");

      for (const mp of priorities) {
        if (!mp || typeof mp !== "object") continue;
        const matched =
          (mp.mission_id && missionLookup.get(String(mp.mission_id))) ||
          (mp.question_slug && missionLookup.get("slug:" + String(mp.question_slug))) ||
          null;
        const item = createEl("div", "ai-priority-item");
        item.appendChild(createEl("span", "ai-priority-rank", "AI #" + (mp.llm_rank || "-")));

        const body = createEl("div", "ai-priority-body");
        const top = createEl("div", "ai-priority-top");
        const titleText = matched
          ? matched.mission.question_text || matched.mission.action_title
          : mp.question_slug || mp.mission_id || "미션";
        top.appendChild(createEl("h4", "ai-priority-title", titleText));

        if (matched && Number.isFinite(Number(mp.llm_rank))) {
          const delta = matched.ruleRank - Number(mp.llm_rank);
          let deltaLabel = "— 동일 (규칙 #" + matched.ruleRank + ")";
          let deltaCls = "badge badge-neutral";
          if (delta > 0) {
            deltaLabel = "▲ +" + delta + " (규칙 #" + matched.ruleRank + " → AI #" + mp.llm_rank + ")";
            deltaCls = "badge badge-rank-up";
          } else if (delta < 0) {
            deltaLabel = "▼ " + delta + " (규칙 #" + matched.ruleRank + " → AI #" + mp.llm_rank + ")";
            deltaCls = "badge badge-rank-down";
          }
          top.appendChild(createEl("span", deltaCls, deltaLabel));
        }
        if (mp.expected_effort) {
          top.appendChild(createEl("span", "badge badge-meta", "예상 소요: " + mp.expected_effort));
        }
        body.appendChild(top);
        if (mp.rationale) {
          body.appendChild(createEl("p", "ai-priority-rationale", mp.rationale));
        }
        item.appendChild(body);
        prList.appendChild(item);
      }

      prBlock.appendChild(prList);
      el.aiCoachResult.appendChild(prBlock);
    }

    // 요일별 실행 계획 (weekly_plan)
    const plan = Array.isArray(analysis.weekly_plan) ? analysis.weekly_plan : [];
    if (plan.length > 0) {
      const planBlock = createEl("div", "ai-section-block");
      planBlock.appendChild(createEl("h3", "ai-block-title", "요일별 실행 계획"));
      const planList = createEl("div", "ai-plan-list");

      for (const step of plan) {
        if (!step || typeof step !== "object") continue;
        const row = createEl("div", "ai-plan-item");
        row.appendChild(createEl("span", "ai-plan-day", step.day || "-"));
        const content = createEl("div", "ai-plan-content");
        content.appendChild(createEl("p", "ai-plan-action", step.action || ""));
        if (step.owner_hint) {
          content.appendChild(createEl("p", "ai-plan-owner", "담당 제안: " + step.owner_hint));
        }
        row.appendChild(content);
        planList.appendChild(row);
      }

      planBlock.appendChild(planList);
      el.aiCoachResult.appendChild(planBlock);
    }

    // 리스크 및 해석 주의사항 (risks)
    const risks = Array.isArray(analysis.risks) ? analysis.risks : [];
    if (risks.length > 0) {
      const riskBlock = createEl("div", "ai-section-block");
      riskBlock.appendChild(createEl("h3", "ai-block-title", "해석 주의사항 및 리스크"));
      const ul = createEl("ul", "ai-risks-list");
      for (const r of risks) {
        ul.appendChild(createEl("li", "", r));
      }
      riskBlock.appendChild(ul);
      el.aiCoachResult.appendChild(riskBlock);
    }

    el.aiCoachResult.classList.remove("hidden");
  }

  async function runLlmAnalyze() {
    const payload = state.lastReportPayload;
    if (!payload || !payload.diagnosis || state.llm.analyzing || !state.llmStatus.configured) return;

    const epoch = state.llm.pairEpoch;
    state.llm.analyzing = true;
    state.llm.setupGuide = null;
    state.llm.setupMessage = "";
    state.llm.error = null;
    renderAiCoachPanel();

    const res = await postJson("/api/llm/analyze", buildLlmBaseRequest(payload));
    if (epoch !== state.llm.pairEpoch) return;

    state.llm.analyzing = false;

    if (res.ok && res.data && res.data.analysis) {
      state.llm.analysis = res.data.analysis;
      state.llm.analysisLlm = res.data.llm || res.data.analysis.llm || null;
      state.llm.analysisCached = Boolean(res.data.cached || res.data.analysis.cached);
      state.sortMissionsByLlm = true;
      if (state.llm.analysisLlm) {
        updateLlmStatus({
          configured: true,
          provider: state.llm.analysisLlm.provider,
          model: state.llm.analysisLlm.model,
        });
      } else {
        renderAiCoachPanel();
        if (state.lastReportPayload) renderMissionBoard(state.lastReportPayload);
      }
      if (el.aiCoachResult && !el.aiCoachResult.classList.contains("hidden")) {
        el.aiCoachResult.focus({ preventScroll: true });
      }
      return;
    }

    if (res.status === 503 && res.data && res.data.code === "LLM_NOT_CONFIGURED") {
      state.llm.analysis = null;
      state.llm.analysisCached = false;
      state.llm.setupGuide = res.data.setup_guide || DEFAULT_LLM_SETUP_GUIDE;
      state.llm.setupMessage = res.data.error || "";
      updateLlmStatus({ configured: false, provider: null, model: null });
      return;
    }

    state.llm.error = {
      message: (res.data && res.data.error) || "AI 코치 분석에 실패했습니다. 잠시 후 다시 시도해 주세요.",
      code: (res.data && res.data.code) || "LLM_ERROR",
      retryAfter: (res.data && res.data.retry_after) || null,
    };
    renderAiCoachPanel();
  }

  function getDefaultAssetType(mission) {
    if (!mission || typeof mission !== "object") return "faq";
    const srcType = String(mission.target_source_type || "").toLowerCase();
    const srcLabel = String(mission.target_source_label || "");
    const intent = String(mission.intent || "").toLowerCase();
    if (srcType === "directory" || srcType === "map" || srcType === "local" || srcLabel.indexOf("지도") >= 0 || srcLabel.indexOf("플레이스") >= 0) {
      return "place_profile";
    }
    if (intent === "compare" || intent === "comparison") return "comparison_table";
    if (mission.card_kind && mission.card_kind !== "question") return "boss_report";
    return "faq";
  }

  function getAssetTypeLabel(assetType) {
    const found = ASSET_TYPE_OPTIONS.find(function (opt) { return opt.value === assetType; });
    return found ? found.label : assetType || "실행 초안";
  }

  function getMissionAssetKey(mission) {
    return String((mission && (mission.id || mission.question_slug)) || "");
  }

  function getMissionAssetState(mission) {
    const key = getMissionAssetKey(mission);
    if (!state.llm.assets[key]) {
      state.llm.assets[key] = {
        assetType: getDefaultAssetType(mission),
        loading: false,
        data: null,
        llm: null,
        cached: false,
        setupGuide: null,
        setupMessage: "",
        error: null,
        collapsed: false,
        viewMode: "formatted",
        copyFeedback: "",
      };
    }
    return state.llm.assets[key];
  }

  function appendPlaceholderHighlighted(parent, text) {
    const str = String(text || "");
    const phRe = /(\[확인\s*필요\s*:[^\]]+\])/g;
    let last = 0;
    let m;
    while ((m = phRe.exec(str)) !== null) {
      if (m.index > last) {
        parent.appendChild(document.createTextNode(str.slice(last, m.index)));
      }
      parent.appendChild(createEl("mark", "md-placeholder-mark", m[0]));
      last = phRe.lastIndex;
    }
    if (last < str.length) {
      parent.appendChild(document.createTextNode(str.slice(last)));
    }
  }

  function collectAllowedMarkdownHosts(payload) {
    const hosts = new Set(["genrank.com"]);
    function addHost(raw) {
      if (!raw || typeof raw !== "string") return;
      const trimmed = raw.trim();
      if (!trimmed) return;
      try {
        const u = new URL(trimmed.includes("://") ? trimmed : "https://" + trimmed);
        const h = (u.hostname || "").toLowerCase().replace(/^www\./, "");
        if (h) hosts.add(h);
      } catch (_err) {
        // ignore invalid host
      }
    }
    const d = (payload && payload.diagnosis) || {};
    if (d.me) addHost(d.me.website);
    if (d.rival) addHost(d.rival.website);
    for (const p of Array.isArray(d.cited_pages) ? d.cited_pages : []) {
      if (p) {
        addHost(p.url);
        addHost(p.domain);
      }
    }
    for (const m of Array.isArray(d.missions) ? d.missions : []) {
      for (const dom of Array.isArray(m && m.target_domains) ? m.target_domains : []) {
        if (dom) addHost(dom.domain);
      }
    }
    return hosts;
  }

  function isAllowedMarkdownUrl(url, payload) {
    const safeHref = sanitizeHttpUrl(url);
    if (!safeHref) return false;
    try {
      const host = (new URL(safeHref).hostname || "").toLowerCase().replace(/^www\./, "");
      if (!host) return false;
      const allowed = collectAllowedMarkdownHosts(payload);
      if (allowed.has(host)) return true;
      for (const a of allowed) {
        if (host.endsWith("." + a)) return true;
      }
      return false;
    } catch (_err) {
      return false;
    }
  }

  function appendInlineMarkdown(parent, text) {
    const str = String(text || "");
    const tokenRe = /(\[확인\s*필요\s*:[^\]]+\]|\*\*[^*]+\*\*|`[^`]+`|\[[^\]]+\]\([^)]+\))/g;
    let lastIndex = 0;
    let match;

    while ((match = tokenRe.exec(str)) !== null) {
      if (match.index > lastIndex) {
        parent.appendChild(document.createTextNode(str.slice(lastIndex, match.index)));
      }
      const token = match[0];
      if (/^\[확인\s*필요\s*:/.test(token)) {
        parent.appendChild(createEl("mark", "md-placeholder-mark", token));
      } else if (token.startsWith("**") && token.endsWith("**") && token.length > 4) {
        const strong = document.createElement("strong");
        appendPlaceholderHighlighted(strong, token.slice(2, -2));
        parent.appendChild(strong);
      } else if (token.startsWith("`") && token.endsWith("`") && token.length > 2) {
        parent.appendChild(createEl("code", "md-inline-code", token.slice(1, -1)));
      } else if (token.startsWith("[")) {
        const linkMatch = token.match(/^\[([^\]]+)\]\(([^)]+)\)$/);
        if (linkMatch) {
          const safeHref = sanitizeHttpUrl(linkMatch[2]);
          if (safeHref && isAllowedMarkdownUrl(safeHref, state.lastReportPayload)) {
            const a = createEl("a", "md-link", linkMatch[1]);
            a.href = safeHref;
            a.target = "_blank";
            a.rel = "noopener noreferrer";
            parent.appendChild(a);
          } else {
            parent.appendChild(document.createTextNode(linkMatch[1]));
          }
        } else {
          parent.appendChild(document.createTextNode(token));
        }
      } else {
        parent.appendChild(document.createTextNode(token));
      }
      lastIndex = tokenRe.lastIndex;
    }

    if (lastIndex < str.length) {
      parent.appendChild(document.createTextNode(str.slice(lastIndex)));
    }
  }

  function parseTableRowCells(line) {
    const trimmed = line.trim().replace(/^\|/, "").replace(/\|$/, "");
    return trimmed.split("|").map(function (c) { return c.trim(); });
  }

  function isMarkdownTableSeparator(line) {
    const trimmed = String(line || "").trim();
    if (!trimmed.includes("-")) return false;
    return /^\|?(\s*:?-{2,}:?\s*\|)+\s*:?-{2,}:?\s*\|?$/.test(trimmed);
  }

  function renderSafeMarkdown(container, markdownText, viewMode) {
    clearNode(container);
    const normalized = String(markdownText || "").replace(/\r\n/g, "\n");
    if (viewMode === "raw") {
      const pre = createEl("pre", "md-raw-pre");
      appendPlaceholderHighlighted(pre, normalized);
      container.appendChild(pre);
      return;
    }

    const lines = normalized.split("\n");
    let i = 0;

    while (i < lines.length) {
      const rawLine = lines[i];
      const trimmed = rawLine.trim();

      if (!trimmed) {
        i += 1;
        continue;
      }

      // 코드 블록 (```)
      if (trimmed.startsWith("```")) {
        const codeLines = [];
        i += 1;
        while (i < lines.length && !lines[i].trim().startsWith("```")) {
          codeLines.push(lines[i]);
          i += 1;
        }
        if (i < lines.length) i += 1;
        const pre = createEl("pre", "md-code-block");
        const code = document.createElement("code");
        code.textContent = codeLines.join("\n");
        pre.appendChild(code);
        container.appendChild(pre);
        continue;
      }

      // 구분선 (--- / ***)
      if (/^([-*_])\1{2,}$/.test(trimmed)) {
        container.appendChild(createEl("hr", "md-hr"));
        i += 1;
        continue;
      }

      // 인용문 (> )
      if (/^>\s?/.test(trimmed)) {
        const quoteLines = [];
        while (i < lines.length && /^>\s?/.test(lines[i].trim())) {
          quoteLines.push(lines[i].trim().replace(/^>\s?/, ""));
          i += 1;
        }
        const bq = createEl("blockquote", "md-quote");
        appendInlineMarkdown(bq, quoteLines.join(" "));
        container.appendChild(bq);
        continue;
      }

      // 헤딩 (#, ##, ###, ####)
      if (/^####\s+/.test(trimmed)) {
        const h = createEl("h6", "md-h3");
        appendInlineMarkdown(h, trimmed.replace(/^####\s+/, ""));
        container.appendChild(h);
        i += 1;
        continue;
      }
      if (/^###\s+/.test(trimmed)) {
        const h = createEl("h5", "md-h3");
        appendInlineMarkdown(h, trimmed.replace(/^###\s+/, ""));
        container.appendChild(h);
        i += 1;
        continue;
      }
      if (/^##\s+/.test(trimmed)) {
        const h = createEl("h4", "md-h2");
        appendInlineMarkdown(h, trimmed.replace(/^##\s+/, ""));
        container.appendChild(h);
        i += 1;
        continue;
      }
      if (/^#\s+/.test(trimmed)) {
        const h = createEl("h3", "md-h1");
        appendInlineMarkdown(h, trimmed.replace(/^#\s+/, ""));
        container.appendChild(h);
        i += 1;
        continue;
      }

      // 마크다운 표
      if (
        trimmed.includes("|") &&
        i + 1 < lines.length &&
        isMarkdownTableSeparator(lines[i + 1])
      ) {
        const headerCells = parseTableRowCells(trimmed);
        const wrap = createEl("div", "md-table-wrap");
        const table = createEl("table", "md-table");
        const thead = document.createElement("thead");
        const trHead = document.createElement("tr");
        for (const cell of headerCells) {
          const th = document.createElement("th");
          appendInlineMarkdown(th, cell);
          trHead.appendChild(th);
        }
        thead.appendChild(trHead);
        table.appendChild(thead);

        const tbody = document.createElement("tbody");
        i += 2;
        while (i < lines.length && lines[i].trim() && lines[i].includes("|")) {
          const rowCells = parseTableRowCells(lines[i]);
          const tr = document.createElement("tr");
          for (let c = 0; c < Math.max(headerCells.length, rowCells.length); c++) {
            const td = document.createElement("td");
            appendInlineMarkdown(td, rowCells[c] || "");
            tr.appendChild(td);
          }
          tbody.appendChild(tr);
          i += 1;
        }
        table.appendChild(tbody);
        wrap.appendChild(table);
        container.appendChild(wrap);
        continue;
      }

      // 순서 없는 목록 (- / * / •)
      if (/^[-*•]\s+/.test(trimmed)) {
        const ul = createEl("ul", "md-list");
        while (i < lines.length && /^[-*•]\s+/.test(lines[i].trim())) {
          const li = document.createElement("li");
          appendInlineMarkdown(li, lines[i].trim().replace(/^[-*•]\s+/, ""));
          ul.appendChild(li);
          i += 1;
        }
        container.appendChild(ul);
        continue;
      }

      // 순서 있는 목록 (1. )
      if (/^\d+\.\s+/.test(trimmed)) {
        const ol = createEl("ol", "md-list");
        while (i < lines.length && /^\d+\.\s+/.test(lines[i].trim())) {
          const li = document.createElement("li");
          appendInlineMarkdown(li, lines[i].trim().replace(/^\d+\.\s+/, ""));
          ol.appendChild(li);
          i += 1;
        }
        container.appendChild(ol);
        continue;
      }

      // 일반 문단
      const p = createEl("p", "md-p");
      appendInlineMarkdown(p, trimmed);
      container.appendChild(p);
      i += 1;
    }
  }

  async function copyDraftToClipboard(text, triggerBtn, feedbackEl, assetState) {
    function setLocalFeedback(msg, isError) {
      if (assetState) assetState.copyFeedback = msg;
      if (!feedbackEl) return;
      feedbackEl.textContent = msg;
      feedbackEl.classList.remove("hidden", "is-error");
      if (isError) feedbackEl.classList.add("is-error");
    }

    function flashBtn(label) {
      if (!triggerBtn) return;
      const orig = triggerBtn.dataset.origLabel || triggerBtn.textContent;
      triggerBtn.dataset.origLabel = orig;
      triggerBtn.textContent = label;
      setTimeout(function () {
        triggerBtn.textContent = orig;
      }, 1600);
    }

    try {
      if (navigator.clipboard && navigator.clipboard.writeText) {
        await navigator.clipboard.writeText(String(text || ""));
        flashBtn("복사됨!");
        setLocalFeedback("AI 초안 마크다운을 클립보드에 복사했습니다.", false);
        return;
      }
      const ta = document.createElement("textarea");
      ta.value = String(text || "");
      ta.setAttribute("readonly", "");
      ta.style.position = "fixed";
      ta.style.opacity = "0";
      document.body.appendChild(ta);
      ta.select();
      const ok = document.execCommand && document.execCommand("copy");
      document.body.removeChild(ta);
      if (ok) {
        flashBtn("복사됨!");
        setLocalFeedback("AI 초안 마크다운을 클립보드에 복사했습니다.", false);
        return;
      }
      flashBtn("복사 불가");
      setLocalFeedback("이 브라우저는 클립보드 복사를 지원하지 않습니다.", true);
    } catch (_err) {
      flashBtn("복사 실패");
      setLocalFeedback("클립보드 복사에 실패했습니다.", true);
    }
  }

  function renderMissionAssetPanel(mission, assetState) {
    const assetKey = getMissionAssetKey(mission);
    const panel = createEl("div", "mission-asset-panel");
    panel.tabIndex = -1;
    panel.dataset.assetKey = assetKey;
    panel.setAttribute("aria-live", "polite");

    if (assetState.loading) {
      const row = createEl("div", "asset-loading-row");
      row.setAttribute("role", "status");
      const sp = createEl("span", "spinner-inline");
      sp.setAttribute("aria-hidden", "true");
      row.appendChild(sp);
      row.appendChild(
        createEl(
          "span",
          "",
          getAssetTypeLabel(assetState.assetType) + " 초안을 LLM으로 작성하는 중입니다..."
        )
      );
      panel.appendChild(row);
      return panel;
    }

    if (assetState.setupGuide || assetState.setupMessage) {
      const setupWrap = createEl("div", "llm-setup-box");
      renderLlmSetupGuide(setupWrap, assetState.setupMessage, assetState.setupGuide);
      panel.appendChild(setupWrap);
      return panel;
    }

    if (assetState.error) {
      const errWrap = createEl("div", "llm-error-box");
      errWrap.setAttribute("role", "alert");
      const retryNote = assetState.error.retryAfter
        ? " (약 " + assetState.error.retryAfter + "초 후 재시도 권장)"
        : "";
      errWrap.appendChild(
        createEl(
          "p",
          "llm-error-text",
          (assetState.error.message || "실행 초안 생성에 실패했습니다.") + retryNote
        )
      );
      const retryBtn = createEl("button", "btn btn-outline btn-sm", "다시 시도");
      retryBtn.type = "button";
      retryBtn.addEventListener("click", function () {
        runLlmAsset(mission);
      });
      errWrap.appendChild(retryBtn);
      panel.appendChild(errWrap);
      return panel;
    }

    const asset = assetState.data;
    if (!asset) return null;

    const head = createEl("div", "asset-panel-head");
    const titleWrap = createEl("div", "asset-panel-title-wrap");
    const badgeRow = createEl("div", "badge-group");
    badgeRow.appendChild(createEl("span", "badge badge-ai-draft-notice", "[AI 초안] 사실 확인 후 사용"));
    badgeRow.appendChild(createEl("span", "badge badge-ai", getAssetTypeLabel(asset.asset_type)));
    const pm = formatProviderModel(assetState.llm || asset.llm);
    if (pm) {
      badgeRow.appendChild(createEl("span", "badge badge-llm-on", "모델: " + pm));
    }
    if (assetState.cached) {
      badgeRow.appendChild(createEl("span", "badge badge-cached", "캐시된 AI 결과"));
    }
    titleWrap.appendChild(badgeRow);
    titleWrap.appendChild(createEl("h5", "asset-panel-title", asset.title || "실행 초안"));
    head.appendChild(titleWrap);

    const copyFeedback = createEl(
      "p",
      "ai-copy-feedback" + (assetState.copyFeedback ? "" : " hidden"),
      assetState.copyFeedback || ""
    );
    copyFeedback.setAttribute("role", "status");
    copyFeedback.setAttribute("aria-live", "polite");

    const actions = createEl("div", "asset-panel-actions");
    const viewToggleBtn = createEl(
      "button",
      "btn btn-ghost btn-sm",
      assetState.viewMode === "raw" ? "서식 보기" : "원문 보기"
    );
    viewToggleBtn.type = "button";
    viewToggleBtn.dataset.focusId = "asset-view:" + assetKey;
    viewToggleBtn.addEventListener("click", function () {
      state.pendingFocusId = "asset-view:" + assetKey;
      assetState.viewMode = assetState.viewMode === "raw" ? "formatted" : "raw";
      if (state.lastReportPayload) renderMissionBoard(state.lastReportPayload);
    });

    const copyBtn = createEl("button", "btn btn-outline btn-sm", "초안 복사");
    copyBtn.type = "button";
    copyBtn.addEventListener("click", function () {
      copyDraftToClipboard(asset.markdown || "", copyBtn, copyFeedback, assetState);
    });

    const toggleBtn = createEl(
      "button",
      "btn btn-ghost btn-sm",
      assetState.collapsed ? "초안 펼치기" : "접기"
    );
    toggleBtn.type = "button";
    toggleBtn.dataset.focusId = "asset-collapse:" + assetKey;
    toggleBtn.addEventListener("click", function () {
      state.pendingFocusId = "asset-collapse:" + assetKey;
      assetState.collapsed = !assetState.collapsed;
      if (state.lastReportPayload) renderMissionBoard(state.lastReportPayload);
    });

    actions.appendChild(viewToggleBtn);
    actions.appendChild(copyBtn);
    actions.appendChild(toggleBtn);
    head.appendChild(actions);
    panel.appendChild(head);
    panel.appendChild(copyFeedback);

    if (assetState.collapsed) return panel;

    const evRow = renderEvidenceIdChips(asset.evidence_ids, asset.evidence_pack);
    if (evRow) panel.appendChild(evRow);

    const placeholders = Array.isArray(asset.placeholders) ? asset.placeholders : [];
    if (placeholders.length > 0) {
      const phBox = createEl("div", "asset-placeholders-box");
      phBox.appendChild(
        createEl(
          "p",
          "asset-placeholders-title",
          "발행 전 직접 확인·입력해야 할 항목 (" + placeholders.length + "개)"
        )
      );
      const chips = createEl("div", "asset-placeholders-chips");
      for (const ph of placeholders) {
        chips.appendChild(createEl("span", "placeholder-chip", ph));
      }
      phBox.appendChild(chips);
      panel.appendChild(phBox);
    }

    const warningsBox = buildLlmWarningsBox(asset.warnings, asset);
    if (warningsBox) panel.appendChild(warningsBox);

    const mdBody = createEl("div", "asset-markdown-body");
    renderSafeMarkdown(mdBody, asset.markdown || "", assetState.viewMode || "formatted");
    panel.appendChild(mdBody);

    return panel;
  }

  async function runLlmAsset(mission) {
    const payload = state.lastReportPayload;
    if (!payload || !payload.diagnosis || !mission || !state.llmStatus.configured) return;

    const assetState = getMissionAssetState(mission);
    if (assetState.loading) return;

    const epoch = state.llm.pairEpoch;
    const assetKey = getMissionAssetKey(mission);
    assetState.loading = true;
    assetState.setupGuide = null;
    assetState.setupMessage = "";
    assetState.error = null;
    assetState.copyFeedback = "";
    assetState.collapsed = false;
    renderMissionBoard(payload);

    const reqBody = buildLlmBaseRequest(payload);
    if (mission.id) reqBody.mission_id = mission.id;
    if (mission.question_slug) reqBody.question_slug = mission.question_slug;
    reqBody.asset_type = assetState.assetType || getDefaultAssetType(mission);

    const res = await postJson("/api/llm/asset", reqBody);
    if (epoch !== state.llm.pairEpoch) return;

    assetState.loading = false;

    if (res.ok && res.data && res.data.asset) {
      assetState.data = res.data.asset;
      assetState.llm = res.data.llm || res.data.asset.llm || null;
      assetState.cached = Boolean(res.data.cached || res.data.asset.cached);
      state.llm.pendingFocusAssetKey = assetKey;
      if (assetState.llm) {
        updateLlmStatus({
          configured: true,
          provider: assetState.llm.provider,
          model: assetState.llm.model,
        });
      } else if (state.lastReportPayload) {
        renderMissionBoard(state.lastReportPayload);
      }
      return;
    }

    if (res.status === 503 && res.data && res.data.code === "LLM_NOT_CONFIGURED") {
      assetState.data = null;
      assetState.cached = false;
      assetState.setupGuide = res.data.setup_guide || DEFAULT_LLM_SETUP_GUIDE;
      assetState.setupMessage = res.data.error || "";
      updateLlmStatus({ configured: false, provider: null, model: null });
      return;
    }

    assetState.error = {
      message: (res.data && res.data.error) || "실행 초안 생성 중 오류가 발생했습니다.",
      code: (res.data && res.data.code) || "LLM_ERROR",
      retryAfter: (res.data && res.data.retry_after) || null,
    };
    if (state.lastReportPayload) renderMissionBoard(state.lastReportPayload);
  }

  function renderMissionBoard(payload) {
    const d = payload.diagnosis || {};
    const missions = Array.isArray(d.missions) ? d.missions : [];
    const meName = (d.me && d.me.name) || "내 브랜드";
    const rivalName = (d.rival && d.rival.name) || "경쟁사";
    const pairKey = currentPairKey(payload);

    clearNode(el.missionFilters);
    clearNode(el.missionList);
    el.missionMoreWrap.classList.add("hidden");
    el.defenseModeBox.classList.add("hidden");

    // 미션 0개 & 건강한 브랜드 → 방어 모드
    if (missions.length === 0 && d.status === "ok") {
      el.missionFilters.classList.add("hidden");
      el.defenseModeBox.classList.remove("hidden");
      renderDefenseMode(payload);
      return;
    }

    // 미션 0개 (부분 데이터 등)
    if (missions.length === 0) {
      el.missionFilters.classList.add("hidden");
      el.missionList.appendChild(
        createEl(
          "div",
          "empty-hint",
          "비교 가능한 질문 데이터가 충분하지 않아 생성된 주간 미션 카드가 없습니다. 하단 상세 근거 패널을 확인해 주세요."
        )
      );
      return;
    }

    // 필터 바 구성
    const savedMap = new Map();
    for (const m of missions) {
      const s = pairKey ? MissionStore.findSavedMission(pairKey, m) : null;
      if (s) savedMap.set(m.id, s);
    }

    const filterDefs = [
      { key: "all", label: "전체", count: missions.length },
      {
        key: "critical",
        label: "완전 뺏김",
        count: missions.filter(function (m) { return m.steal_grade === "critical"; }).length,
      },
      {
        key: "selected",
        label: "이번 주 선택",
        count: missions.filter(function (m) { return savedMap.has(m.id); }).length,
      },
      {
        key: "done",
        label: "완료됨",
        count: missions.filter(function (m) {
          const s = savedMap.get(m.id);
          return s && s.status === "done";
        }).length,
      },
    ];

    const llmPriorityMap = getLlmPriorityMap();
    const hasLlmPriorities = llmPriorityMap.size > 0;
    const ruleRankMap = new Map();
    missions.forEach(function (m, idx) {
      if (m && m.id) ruleRankMap.set(m.id, idx + 1);
    });

    el.missionFilters.classList.remove("hidden");
    for (const f of filterDefs) {
      const btn = createEl(
        "button",
        "filter-chip" + (state.missionFilter === f.key ? " is-active" : ""),
        f.label + " (" + f.count + ")"
      );
      btn.type = "button";
      btn.dataset.focusId = "mission-filter:" + f.key;
      btn.setAttribute("aria-pressed", state.missionFilter === f.key ? "true" : "false");
      btn.addEventListener("click", function () {
        state.pendingFocusId = "mission-filter:" + f.key;
        state.missionFilter = f.key;
        state.showAllMissions = false;
        renderMissionBoard(payload);
      });
      el.missionFilters.appendChild(btn);
    }

    if (hasLlmPriorities) {
      const sortBtn = createEl(
        "button",
        "filter-chip filter-chip-sort" + (state.sortMissionsByLlm ? " is-active" : ""),
        state.sortMissionsByLlm ? "AI 우선순위순 정렬 ON" : "규칙 기본순 (AI 정렬 끄기)"
      );
      sortBtn.type = "button";
      sortBtn.dataset.focusId = "mission-sort-llm";
      sortBtn.setAttribute("aria-pressed", state.sortMissionsByLlm ? "true" : "false");
      sortBtn.addEventListener("click", function () {
        state.pendingFocusId = "mission-sort-llm";
        state.sortMissionsByLlm = !state.sortMissionsByLlm;
        renderMissionBoard(payload);
      });
      el.missionFilters.appendChild(sortBtn);
    }

    const filtered = missions.filter(function (m) {
      if (state.missionFilter === "critical") return m.steal_grade === "critical";
      if (state.missionFilter === "selected") return savedMap.has(m.id);
      if (state.missionFilter === "done") {
        const s = savedMap.get(m.id);
        return Boolean(s && s.status === "done");
      }
      return true;
    });

    if (filtered.length === 0) {
      el.missionList.appendChild(
        createEl("div", "empty-hint", "선택한 필터 조건에 해당하는 미션 카드가 없습니다.")
      );
      if (state.pendingFocusId) {
        const fid = state.pendingFocusId;
        state.pendingFocusId = "";
        restoreFocusById(el.missionBoardSection, fid);
      }
      return;
    }

    let ordered = filtered.slice();
    if (hasLlmPriorities && state.sortMissionsByLlm) {
      ordered.sort(function (a, b) {
        const pa =
          (a.id && llmPriorityMap.get(String(a.id))) ||
          (a.question_slug && llmPriorityMap.get("slug:" + String(a.question_slug))) ||
          null;
        const pb =
          (b.id && llmPriorityMap.get(String(b.id))) ||
          (b.question_slug && llmPriorityMap.get("slug:" + String(b.question_slug))) ||
          null;
        const ra = pa && pa.llm_rank ? Number(pa.llm_rank) : 9999;
        const rb = pb && pb.llm_rank ? Number(pb.llm_rank) : 9999;
        if (ra !== rb) return ra - rb;
        return (ruleRankMap.get(a.id) || 9999) - (ruleRankMap.get(b.id) || 9999);
      });
    }

    const visibleLimit = state.showAllMissions ? ordered.length : 3;
    const visibleItems = ordered.slice(0, visibleLimit);

    for (const m of visibleItems) {
      const saved = savedMap.get(m.id) || null;
      const isSelected = Boolean(saved);
      const isDone = Boolean(saved && saved.status === "done");
      const grade = m.steal_grade || "medium";
      const llmPriority =
        (m.id && llmPriorityMap.get(String(m.id))) ||
        (m.question_slug && llmPriorityMap.get("slug:" + String(m.question_slug))) ||
        null;
      const origRuleRank = ruleRankMap.get(m.id) || null;

      const card = createEl(
        "article",
        "mission-card grade-" + grade + (isDone ? " is-done" : isSelected ? " is-selected" : "")
      );

      // 카드 헤더 배지 줄
      const topRow = createEl("div", "mission-card-top");
      const leftBadges = createEl("div", "badge-group");
      leftBadges.appendChild(createEl("span", "grade-badge grade-badge-" + grade, m.steal_grade_label || grade));
      const intentLabel = (m.intent_label || m.intent || "질문") + (m.intent_inferred ? " (추정)" : "");
      leftBadges.appendChild(createEl("span", "badge badge-neutral", intentLabel));
      if (m.difficulty || m.estimated_time) {
        leftBadges.appendChild(
          createEl(
            "span",
            "badge badge-meta",
            [m.difficulty, m.estimated_time].filter(Boolean).join(" · ")
          )
        );
      }
      topRow.appendChild(leftBadges);

      const rightBadges = createEl("div", "badge-group");
      if (llmPriority && llmPriority.llm_rank) {
        const rankShiftText =
          origRuleRank && origRuleRank !== Number(llmPriority.llm_rank)
            ? "LLM 우선 #" + llmPriority.llm_rank + " (기존 #" + origRuleRank + ")"
            : "LLM 우선 #" + llmPriority.llm_rank;
        rightBadges.appendChild(createEl("span", "badge badge-ai", rankShiftText));
      }
      if (isDone) {
        rightBadges.appendChild(createEl("span", "badge badge-ok", "실행 완료"));
      } else if (isSelected) {
        rightBadges.appendChild(createEl("span", "badge badge-live", "이번 주 선택"));
      }
      if (saved) {
        const j = judgeMission(saved, payload);
        if (j.code !== "waiting") {
          rightBadges.appendChild(createEl("span", "judge-badge judge-badge-" + j.tone, j.label));
        }
      }
      topRow.appendChild(rightBadges);
      card.appendChild(topRow);

      // 질문 원문
      card.appendChild(createEl("h3", "mission-question", m.question_text || m.action_title));

      // 우리 vs 경쟁사 포함률 비교 막대 (분모 병기)
      if (m.card_kind === "question" && (m.me_rate !== null || m.rival_rate !== null)) {
        const barsBox = createEl("div", "mission-bars");
        const mePct = Math.max(0, Math.min(100, (Number(m.me_rate) || 0) * 100));
        const rivalPct = Math.max(0, Math.min(100, (Number(m.rival_rate) || 0) * 100));

        // 우리 바
        const meRow = createEl("div", "rate-bar-row");
        meRow.appendChild(createEl("span", "rate-bar-name rate-me", truncateLabel(meName, 10)));
        const meTrack = createEl("div", "rate-bar-track");
        const meFill = createEl("div", "rate-bar-fill fill-me");
        meFill.style.width = mePct.toFixed(1) + "%";
        meTrack.appendChild(meFill);
        meRow.appendChild(meTrack);
        meRow.appendChild(
          createEl(
            "span",
            "rate-bar-val",
            !m.me_in_top10
              ? "상위 10개 질문 기준 0회(추정)"
              : formatMentionsRate(m.me_mentions, m.me_trials, m.me_rate)
          )
        );
        barsBox.appendChild(meRow);

        // 경쟁사 바
        const rivalRow = createEl("div", "rate-bar-row");
        rivalRow.appendChild(createEl("span", "rate-bar-name rate-rival", truncateLabel(rivalName, 10)));
        const rivalTrack = createEl("div", "rate-bar-track");
        const rivalFill = createEl("div", "rate-bar-fill fill-rival");
        rivalFill.style.width = rivalPct.toFixed(1) + "%";
        rivalTrack.appendChild(rivalFill);
        rivalRow.appendChild(rivalTrack);
        const gapPp =
          m.gap !== null && m.gap !== undefined ? " (-" + (Number(m.gap) * 100).toFixed(1) + "%p)" : "";
        rivalRow.appendChild(
          createEl(
            "span",
            "rate-bar-val",
            formatMentionsRate(m.rival_mentions, m.rival_trials, m.rival_rate) + gapPp
          )
        );
        barsBox.appendChild(rivalRow);

        if (!m.me_in_top10) {
          barsBox.appendChild(
            createEl(
              "p",
              "mission-subnote",
              "※ GenRank API는 브랜드별 상위 10개 질문만 제공하므로, 목록 밖 질문은 실측 0회가 아닌 상위 10개 질문 기준 0회(추정)로 표시했습니다."
            )
          );
        }
        card.appendChild(barsBox);
      }

      // 지난 4주 질문별 실측 이력 스트립 (GET /questions/{slug}/history)
      if (
        m.history_summary &&
        Array.isArray(m.history_summary.weeks) &&
        m.history_summary.weeks.length > 0
      ) {
        const histStrip = createEl("div", "mission-history-strip");
        histStrip.appendChild(
          createEl(
            "p",
            "mission-history-summary",
            m.history_summary.summary_text || "최근 주간 질문 실측 이력"
          )
        );
        const wkRow = createEl("div", "mission-history-weeks");
        for (const wk of m.history_summary.weeks) {
          const pill = createEl(
            "span",
            "history-week-pill " + (wk.me_mentioned ? "me-hit" : "me-miss"),
            formatShortWeek(wk.week_start) +
              " 우리 " +
              (wk.me_mentioned ? (wk.me_rank ? wk.me_rank + "위" : "언급") : "미언급") +
              " · 경쟁 " +
              (wk.rival_mentioned ? (wk.rival_rank ? wk.rival_rank + "위" : "언급") : "미언급")
          );
          wkRow.appendChild(pill);
        }
        histStrip.appendChild(wkRow);
        card.appendChild(histStrip);
      }

      // 경쟁사만 언급된 AI 모델 칩
      if (Array.isArray(m.rival_only_models) && m.rival_only_models.length > 0) {
        const modelRow = createEl("div", "mission-models-row");
        modelRow.appendChild(createEl("span", "mission-meta-kicker", "경쟁사만 언급된 AI"));
        for (const modelName of m.rival_only_models) {
          modelRow.appendChild(createEl("span", "model-chip", modelName));
        }
        card.appendChild(modelRow);
      }

      // 근거 출처 유형 · 격차 · 대표 도메인 + 출처 역추적 연결 버튼
      const targetBox = createEl("div", "mission-target-box");
      const targetHeader = createEl("div", "mission-target-head");
      const targetInfo = createEl("div", "mission-target-info");
      targetInfo.appendChild(createEl("span", "mission-meta-kicker", "타깃 출처"));
      targetInfo.appendChild(
        createEl("span", "badge badge-source-chip", m.target_source_label || m.target_source_type || "출처")
      );
      if (m.target_source_gap && typeof m.target_source_gap === "object" && m.target_source_gap.text) {
        targetInfo.appendChild(createEl("span", "mission-source-gap", m.target_source_gap.text));
      }
      targetHeader.appendChild(targetInfo);

      const jumpBtn = createEl("button", "btn-link-primary", "연결된 출처 페이지 보기 ↓");
      jumpBtn.type = "button";
      jumpBtn.addEventListener("click", function () {
        const pages = Array.isArray(d.cited_pages) ? d.cited_pages : [];
        const hasType = pages.some(function (p) { return p.type === m.target_source_type; });
        state.citedTypeFilter = hasType ? m.target_source_type : "all";
        renderCitedPages(payload);
        scrollToSection(el.citedPagesSection);
      });
      targetHeader.appendChild(jumpBtn);
      targetBox.appendChild(targetHeader);

      if (Array.isArray(m.target_domains) && m.target_domains.length > 0) {
        const domRow = createEl("div", "mission-domains-row");
        for (const dom of m.target_domains) {
          const domChip = createEl("span", "domain-chip presence-" + (dom.presence_status || "shared"));
          domChip.appendChild(createEl("span", "domain-chip-name", dom.domain));
          domChip.appendChild(createEl("span", "domain-chip-status", dom.presence_label || ""));
          domRow.appendChild(domChip);
        }
        targetBox.appendChild(domRow);
      }
      card.appendChild(targetBox);

      // 이번 주 행동 1개 + 관찰 근거
      const actionBox = createEl("div", "mission-action-box");
      actionBox.appendChild(createEl("p", "mission-action-kicker", "이번 주 점검 행동 1개"));
      actionBox.appendChild(createEl("h4", "mission-action-title", m.action_title || ""));
      actionBox.appendChild(createEl("p", "mission-action-detail", m.action_detail || ""));
      if (m.observation_basis) {
        const obsP = createEl("p", "mission-observation");
        obsP.appendChild(createEl("span", "rx-obs-tag", "관찰 근거"));
        obsP.appendChild(document.createTextNode(" " + m.observation_basis));
        actionBox.appendChild(obsP);
      }
      card.appendChild(actionBox);

      // 인터랙션 바 (미션 담기 / 실행 완료 체크 / 1줄 메모)
      const controls = createEl("div", "mission-controls");
      const btnSelect = createEl(
        "button",
        isSelected ? "btn btn-outline btn-sm" : "btn btn-primary btn-sm",
        isSelected ? "이번 주 미션 담김 (해제)" : "이번 주 미션 담기"
      );
      btnSelect.type = "button";
      btnSelect.dataset.focusId = "mission-select:" + m.id;
      btnSelect.addEventListener("click", function () {
        state.pendingFocusId = "mission-select:" + m.id;
        MissionStore.selectOrRemoveMission(pairKey, m, payload);
        refreshMissionViews();
      });

      const doneLabel = createEl("label", "mission-check-label" + (isDone ? " is-checked" : ""));
      const doneCheck = document.createElement("input");
      doneCheck.type = "checkbox";
      doneCheck.className = "mission-checkbox";
      doneCheck.dataset.focusId = "mission-done:" + m.id;
      doneCheck.checked = isDone;
      doneCheck.addEventListener("change", function () {
        state.pendingFocusId = "mission-done:" + m.id;
        MissionStore.toggleDoneMission(pairKey, m, payload);
        refreshMissionViews();
      });
      doneLabel.appendChild(doneCheck);
      doneLabel.appendChild(createEl("span", "", isDone ? "실행 완료됨" : "실행 완료 체크"));

      controls.appendChild(btnSelect);
      controls.appendChild(doneLabel);
      card.appendChild(controls);

      if (saved) {
        const noteRow = createEl("div", "mission-note-row");
        const noteInput = document.createElement("input");
        noteInput.type = "text";
        noteInput.className = "text-input mission-note-input";
        noteInput.maxLength = 140;
        noteInput.value = saved.user_note || "";
        noteInput.placeholder = "1줄 실행 메모 (예: 네이버 플레이스 메뉴·링크 수정 완료)";
        noteInput.setAttribute("aria-label", "이번 주 실행 1줄 메모");

        const noteBtn = createEl("button", "btn btn-outline btn-sm", "메모 저장");
        noteBtn.type = "button";

        function saveNoteAction() {
          MissionStore.updateNote(pairKey, saved.mission_id, noteInput.value);
          noteBtn.textContent = "저장됨";
          setTimeout(function () {
            noteBtn.textContent = "메모 저장";
          }, 1200);
          renderWeeklyScoreboard(payload);
        }

        noteBtn.addEventListener("click", saveNoteAction);
        noteInput.addEventListener("keydown", function (e) {
          if (e.key === "Enter") {
            e.preventDefault();
            saveNoteAction();
          }
        });
        noteInput.addEventListener("blur", function () {
          if (noteInput.value.trim() !== (saved.user_note || "")) {
            MissionStore.updateNote(pairKey, saved.mission_id, noteInput.value);
            renderWeeklyScoreboard(payload);
          }
        });

        noteRow.appendChild(noteInput);
        noteRow.appendChild(noteBtn);
        card.appendChild(noteRow);
      }

      // 미션별 AI 실행 초안 만들기 바 (키보드 접근 가능 라디오 칩 그룹) & 결과 패널
      const assetState = getMissionAssetState(m);
      const assetKey = getMissionAssetKey(m);
      const isLlmReady = Boolean(state.llmStatus.configured);
      const assetBar = createEl("div", "mission-asset-bar");
      const assetHeaderRow = createEl("div", "mission-asset-bar-top");
      assetHeaderRow.appendChild(createEl("span", "mission-asset-label", "AI 실행 초안"));

      const radioGroupName = "asset-type-" + assetKey.replace(/[^a-zA-Z0-9_-]/g, "_");
      const radioGroup = createEl("div", "asset-type-radiogroup");
      radioGroup.setAttribute("role", "radiogroup");
      radioGroup.setAttribute("aria-label", "실행 초안 유형 선택");

      for (const optDef of ASSET_TYPE_OPTIONS) {
        const isChecked = assetState.assetType === optDef.value;
        const chipLabel = createEl(
          "label",
          "asset-type-chip" + (isChecked ? " is-selected" : "")
        );
        const radio = document.createElement("input");
        radio.type = "radio";
        radio.name = radioGroupName;
        radio.value = optDef.value;
        radio.className = "sr-only asset-type-radio";
        radio.checked = isChecked;
        radio.disabled = assetState.loading;
        radio.addEventListener("change", function () {
          if (radio.checked) {
            assetState.assetType = optDef.value;
            const siblings = radioGroup.querySelectorAll(".asset-type-chip");
            siblings.forEach(function (lbl) {
              lbl.classList.remove("is-selected");
            });
            chipLabel.classList.add("is-selected");
          }
        });
        chipLabel.appendChild(radio);
        chipLabel.appendChild(createEl("span", "", optDef.shortLabel || optDef.label));
        radioGroup.appendChild(chipLabel);
      }

      const assetActionWrap = createEl("div", "mission-asset-actions");
      const assetBtn = createEl(
        "button",
        "btn btn-outline btn-sm",
        assetState.loading
          ? "초안 생성 중..."
          : assetState.data
          ? "초안 다시 만들기"
          : "실행 초안 만들기"
      );
      assetBtn.type = "button";
      assetBtn.disabled = !isLlmReady || assetState.loading;
      assetBtn.setAttribute("aria-busy", assetState.loading ? "true" : "false");
      assetBtn.addEventListener("click", function () {
        runLlmAsset(m);
      });
      assetActionWrap.appendChild(assetBtn);

      if (state.llmStatus.loaded && !isLlmReady) {
        assetActionWrap.appendChild(
          createEl("span", "ai-btn-reason", "LLM 미연결로 비활성화됨")
        );
      }

      assetHeaderRow.appendChild(radioGroup);
      assetBar.appendChild(assetHeaderRow);
      assetBar.appendChild(assetActionWrap);
      card.appendChild(assetBar);

      if (assetState.loading || assetState.data || assetState.setupGuide || assetState.setupMessage || assetState.error) {
        const assetPanel = renderMissionAssetPanel(m, assetState);
        if (assetPanel) card.appendChild(assetPanel);
      }

      el.missionList.appendChild(card);
    }

    if (state.llm.pendingFocusAssetKey) {
      const targetKey = state.llm.pendingFocusAssetKey;
      state.llm.pendingFocusAssetKey = "";
      const panels = el.missionList.querySelectorAll(".mission-asset-panel");
      panels.forEach(function (p) {
        if (p.dataset.assetKey === targetKey) {
          p.focus({ preventScroll: true });
        }
      });
    } else if (state.pendingFocusId) {
      const fid = state.pendingFocusId;
      state.pendingFocusId = "";
      restoreFocusById(el.missionBoardSection, fid);
    }

    if (ordered.length > 3) {
      el.missionMoreWrap.classList.remove("hidden");
      el.btnMissionMore.textContent = state.showAllMissions
        ? "미션 접기 (상위 3개만 보기)"
        : "미션 " + (ordered.length - 3) + "개 더 보기";
    }
  }

  function getCitedPageKey(page) {
    return String((page && page.url) || "").trim();
  }

  function getCitedSourceState(page) {
    const key = getCitedPageKey(page);
    if (!state.llm.sources[key]) {
      state.llm.sources[key] = {
        loading: false,
        data: null,
        llm: null,
        cached: false,
        meta: null,
        setupGuide: null,
        setupMessage: "",
        error: null,
        collapsed: false,
      };
    }
    return state.llm.sources[key];
  }

  function normalizeQuoteText(text) {
    return String(text || "").replace(/\s+/g, " ").trim();
  }

  function renderCitedSourcePanel(page, sourceState) {
    const sourceKey = getCitedPageKey(page);
    const panel = createEl("div", "cited-source-panel");
    panel.tabIndex = -1;
    panel.dataset.sourceKey = sourceKey;
    panel.setAttribute("aria-live", "polite");

    if (sourceState.loading) {
      const row = createEl("div", "source-loading-row");
      row.setAttribute("role", "status");
      const sp = createEl("span", "spinner-inline");
      sp.setAttribute("aria-hidden", "true");
      row.appendChild(sp);
      row.appendChild(
        createEl(
          "span",
          "",
          "인용 페이지 본문을 안전하게 수집하고 LLM으로 정보 구조를 해부하는 중입니다..."
        )
      );
      panel.appendChild(row);
      return panel;
    }

    if (sourceState.setupGuide || sourceState.setupMessage) {
      const setupWrap = createEl("div", "llm-setup-box");
      setupWrap.setAttribute("role", "alert");
      const topRow = createEl("div", "source-error-head");
      const badges = createEl("div", "badge-group");
      badges.appendChild(createEl("span", "badge badge-llm-off", "503 · LLM 미설정"));
      topRow.appendChild(badges);
      const closeBtn = createEl("button", "btn btn-ghost btn-sm", "닫기");
      closeBtn.type = "button";
      closeBtn.addEventListener("click", function () {
        sourceState.setupGuide = null;
        sourceState.setupMessage = "";
        if (state.lastReportPayload) renderCitedPages(state.lastReportPayload);
      });
      topRow.appendChild(closeBtn);
      setupWrap.appendChild(topRow);

      const guideBody = createEl("div", "source-setup-body");
      renderLlmSetupGuide(guideBody, sourceState.setupMessage, sourceState.setupGuide);
      setupWrap.appendChild(guideBody);
      panel.appendChild(setupWrap);
      return panel;
    }

    if (sourceState.error) {
      const err = sourceState.error;
      const isMockExample =
        err.code === "MOCK_EXAMPLE_URL" ||
        err.code === "EXAMPLE_URL_NOT_FETCHABLE" ||
        err.status === 422;
      const isRateLimited =
        err.status === 429 ||
        String(err.code || "").indexOf("RATE_LIMIT") >= 0 ||
        String(err.code || "").indexOf("DAILY_LIMIT") >= 0;
      const isBlocked =
        err.status === 403 ||
        err.code === "URL_NOT_ALLOWED" ||
        err.code === "SOURCE_SSRF_BLOCKED" ||
        err.code === "SOURCE_SCHEME_BLOCKED";

      const errWrap = createEl(
        "div",
        isMockExample ? "source-mock-notice" : "llm-error-box source-error-box"
      );
      errWrap.setAttribute("role", "alert");

      const errHead = createEl("div", "source-error-head");
      const badgeGroup = createEl("div", "badge-group");
      if (isMockExample) {
        badgeGroup.appendChild(createEl("span", "badge badge-mock", "422 · MOCK_EXAMPLE_URL"));
        badgeGroup.appendChild(createEl("span", "badge badge-neutral", "예시 도메인 안내"));
      } else if (isRateLimited) {
        badgeGroup.appendChild(createEl("span", "badge badge-conf-medium", "429 · 호출 한도 초과"));
      } else {
        const statusLabel = err.status
          ? err.status + " · " + (err.code || "ERROR")
          : err.code || "ERROR";
        badgeGroup.appendChild(createEl("span", "badge badge-neutral", statusLabel));
      }
      errHead.appendChild(badgeGroup);

      const errActions = createEl("div", "source-error-actions");
      if (!isMockExample && !isBlocked) {
        const retryBtn = createEl("button", "btn btn-outline btn-sm", "다시 시도");
        retryBtn.type = "button";
        retryBtn.addEventListener("click", function () {
          runLlmSource(page);
        });
        errActions.appendChild(retryBtn);
      }
      const dismissBtn = createEl("button", "btn btn-ghost btn-sm", "닫기");
      dismissBtn.type = "button";
      dismissBtn.addEventListener("click", function () {
        sourceState.error = null;
        if (state.lastReportPayload) renderCitedPages(state.lastReportPayload);
      });
      errActions.appendChild(dismissBtn);
      errHead.appendChild(errActions);
      errWrap.appendChild(errHead);

      if (isMockExample) {
        errWrap.appendChild(
          createEl(
            "p",
            "source-mock-title",
            "예시 데이터(.example)는 가상 주소이므로 실제 웹페이지 본문을 해부할 수 없습니다."
          )
        );
      }

      const retryNote = err.retryAfter ? " (약 " + err.retryAfter + "초 후 재시도 권장)" : "";
      errWrap.appendChild(
        createEl(
          "p",
          isMockExample ? "source-mock-desc" : "llm-error-text",
          (err.message || "인용 출처 페이지 해부에 실패했습니다.") + retryNote
        )
      );

      panel.appendChild(errWrap);
      return panel;
    }

    const analysis = sourceState.data;
    if (!analysis) return null;

    const evidencePack = Array.isArray(analysis.evidence_pack) ? analysis.evidence_pack : [];
    const warningsObj =
      analysis.warnings && typeof analysis.warnings === "object" ? analysis.warnings : {};
    const unverifiedQuotesList = Array.isArray(warningsObj.unverified_quotes)
      ? warningsObj.unverified_quotes
      : Array.isArray(analysis.unverified_quotes)
      ? analysis.unverified_quotes
      : [];
    const unverifiedQuoteSet = new Set(unverifiedQuotesList.map(normalizeQuoteText));

    // 헤더 (배지 + 접기/펼치기)
    const head = createEl("div", "source-panel-head");
    const badgeRow = createEl("div", "badge-group");
    badgeRow.appendChild(createEl("span", "badge badge-ai", "[AI 해석]"));
    const pm = formatProviderModel(sourceState.llm || analysis.llm);
    if (pm) {
      badgeRow.appendChild(createEl("span", "badge badge-llm-on", "모델: " + pm));
    }
    if (sourceState.cached) {
      badgeRow.appendChild(createEl("span", "badge badge-cached", "캐시된 AI 결과"));
    }
    if (sourceState.meta && sourceState.meta.stale) {
      badgeRow.appendChild(createEl("span", "badge badge-stale", "캐시 보관 데이터"));
    }
    head.appendChild(badgeRow);

    const actions = createEl("div", "source-panel-actions");
    const toggleBtn = createEl(
      "button",
      "btn btn-ghost btn-sm",
      sourceState.collapsed ? "해부 결과 펼치기" : "접기"
    );
    toggleBtn.type = "button";
    toggleBtn.dataset.focusId = "source-collapse:" + sourceKey;
    toggleBtn.addEventListener("click", function () {
      state.pendingFocusId = "source-collapse:" + sourceKey;
      sourceState.collapsed = !sourceState.collapsed;
      if (state.lastReportPayload) renderCitedPages(state.lastReportPayload);
    });
    actions.appendChild(toggleBtn);
    head.appendChild(actions);
    panel.appendChild(head);

    // 출처 메타 + [AI 해석] 고지 줄
    const sourceMetaParts = ["[AI 해석] 외부 페이지 발췌본과 GenRank 근거 팩 기반 참고 분석"];
    const spMeta =
      analysis.source_page && typeof analysis.source_page === "object"
        ? analysis.source_page
        : null;
    if (spMeta && spMeta.excerpt_length) {
      sourceMetaParts.push(
        "수집 본문 " +
          spMeta.excerpt_length +
          "자" +
          (spMeta.excerpt_truncated ? " (일부 발췌)" : "")
      );
    }
    if (sourceState.meta && sourceState.meta.week_start) {
      sourceMetaParts.push("기준 주: " + sourceState.meta.week_start);
    }
    panel.appendChild(createEl("p", "source-panel-meta", sourceMetaParts.join(" · ")));

    if (sourceState.collapsed) return panel;

    // 자동 검증 경고 (unverified_quotes, unverified_numbers, causal_claims, dropped_evidence_ids)
    const warningsBox = buildLlmWarningsBox(analysis.warnings, analysis);
    if (warningsBox) panel.appendChild(warningsBox);

    // 페이지 구조 요약
    if (analysis.page_summary) {
      const summaryBox = createEl("div", "ai-summary-box source-summary-box");
      summaryBox.appendChild(createEl("p", "ai-summary-kicker", "[AI 해석] 페이지 정보 구조 요약"));
      summaryBox.appendChild(createEl("p", "ai-summary-text", analysis.page_summary));
      panel.appendChild(summaryBox);
    }

    // 전체 근거 ID 칩
    const topEvRow = renderEvidenceIdChips(analysis.evidence_ids, evidencePack);
    if (topEvRow) panel.appendChild(topEvRow);

    // 구조 패턴 (structure_patterns: 제목 · 원문 인용구 · 설명)
    const patterns = Array.isArray(analysis.structure_patterns) ? analysis.structure_patterns : [];
    if (patterns.length > 0) {
      const patSection = createEl("div", "source-subsection");
      patSection.appendChild(
        createEl("h5", "source-subhead", "인용 친화적 구조 패턴 (" + patterns.length + "개)")
      );
      const patList = createEl("div", "source-pattern-list");

      patterns.forEach(function (sp, idx) {
        if (!sp || typeof sp !== "object") return;
        const pCard = createEl("div", "source-pattern-card");

        const pHead = createEl("div", "source-pattern-head");
        pHead.appendChild(createEl("span", "source-pattern-num", "패턴 " + (idx + 1)));
        pHead.appendChild(createEl("h6", "source-pattern-title", sp.title || "구조 패턴"));
        if (sp.quote && unverifiedQuoteSet.has(normalizeQuoteText(sp.quote))) {
          pHead.appendChild(createEl("span", "badge badge-conf-medium", "원문 미검증 인용구"));
        }
        pCard.appendChild(pHead);

        if (sp.quote) {
          const quoteEl = createEl("blockquote", "source-pattern-quote");
          quoteEl.appendChild(createEl("span", "source-quote-label", "원문 인용구"));
          quoteEl.appendChild(createEl("p", "source-quote-text", "“" + sp.quote + "”"));
          pCard.appendChild(quoteEl);
        }

        if (sp.why_citable) {
          pCard.appendChild(createEl("p", "source-pattern-why", sp.why_citable));
        }

        patList.appendChild(pCard);
      });

      patSection.appendChild(patList);
      panel.appendChild(patSection);
    }

    // 우리 브랜드 빈틈 (our_gaps)
    const gaps = Array.isArray(analysis.our_gaps) ? analysis.our_gaps : [];
    if (gaps.length > 0) {
      const gapSection = createEl("div", "source-subsection");
      gapSection.appendChild(
        createEl("h5", "source-subhead", "우리 브랜드 보완 검토 빈틈 (" + gaps.length + "개)")
      );
      const gapList = createEl("div", "source-gap-list");

      gaps.forEach(function (g, idx) {
        if (!g || typeof g !== "object") return;
        const gCard = createEl("div", "source-gap-card");
        gCard.appendChild(createEl("p", "source-gap-title", (idx + 1) + ". " + (g.gap || "")));

        if (g.recommended_check) {
          const checkP = createEl("p", "source-gap-check");
          checkP.appendChild(createEl("span", "source-check-tag", "우선 점검"));
          checkP.appendChild(document.createTextNode(g.recommended_check));
          gCard.appendChild(checkP);
        }

        const gapEvRow = renderEvidenceIdChips(g.evidence_ids, evidencePack);
        if (gapEvRow) gCard.appendChild(gapEvRow);

        gapList.appendChild(gCard);
      });

      gapSection.appendChild(gapList);
      panel.appendChild(gapSection);
    }

    // 주의사항 / 데이터 한계
    if (analysis.caution) {
      panel.appendChild(createEl("p", "source-caution-note", analysis.caution));
    }

    return panel;
  }

  async function runLlmSource(page) {
    const payload = state.lastReportPayload;
    const sourceKey = getCitedPageKey(page);
    if (!payload || !payload.diagnosis || !sourceKey) return;

    const sourceState = getCitedSourceState(page);
    if (sourceState.loading) return;

    const epoch = state.llm.pairEpoch;
    sourceState.loading = true;
    sourceState.setupGuide = null;
    sourceState.setupMessage = "";
    sourceState.error = null;
    sourceState.collapsed = false;
    renderCitedPages(payload);

    const reqBody = buildLlmBaseRequest(payload);
    reqBody.url = sourceKey;

    const res = await postJson("/api/llm/source", reqBody);
    if (epoch !== state.llm.pairEpoch) return;

    sourceState.loading = false;

    const analysisObj =
      res.ok && res.data ? res.data.source_analysis || res.data.analysis || null : null;
    if (analysisObj && typeof analysisObj === "object") {
      sourceState.data = analysisObj;
      sourceState.llm = res.data.llm || analysisObj.llm || null;
      sourceState.cached = Boolean(res.data.cached || analysisObj.cached);
      sourceState.meta = {
        mode: res.data.mode || payload.mode,
        week_start: res.data.week_start || payload.week_start,
        source: res.data.source || payload.source,
        stale: Boolean(res.data.stale),
      };
      state.llm.pendingFocusSourceKey = sourceKey;
      if (sourceState.llm) {
        updateLlmStatus({
          configured: true,
          provider: sourceState.llm.provider,
          model: sourceState.llm.model,
        });
      } else if (state.lastReportPayload) {
        renderCitedPages(state.lastReportPayload);
      }
      return;
    }

    if (res.status === 503 && res.data && res.data.code === "LLM_NOT_CONFIGURED") {
      sourceState.data = null;
      sourceState.cached = false;
      sourceState.setupGuide = res.data.setup_guide || DEFAULT_LLM_SETUP_GUIDE;
      sourceState.setupMessage =
        res.data.error || "LLM 환경변수가 설정되지 않아 AI 출처 해부를 실행할 수 없습니다.";
      state.llm.pendingFocusSourceKey = sourceKey;
      updateLlmStatus({ configured: false, provider: null, model: null });
      return;
    }

    sourceState.error = {
      status: res.status || 0,
      code: (res.data && res.data.code) || "SOURCE_ANALYSIS_ERROR",
      message: (res.data && res.data.error) || "인용 출처 페이지 해부에 실패했습니다.",
      retryAfter: (res.data && res.data.retry_after) || null,
    };
    state.llm.pendingFocusSourceKey = sourceKey;
    if (state.lastReportPayload) renderCitedPages(state.lastReportPayload);
  }

  function renderCitedPages(payload) {
    clearNode(el.citedTypeFilters);
    clearNode(el.citedPagesList);

    const d = payload.diagnosis || {};
    const pages = Array.isArray(d.cited_pages) ? d.cited_pages : [];
    if (pages.length === 0) {
      el.citedPagesList.appendChild(
        createEl("div", "empty-hint", "이 카테고리에서 표시할 대표 인용 페이지 URL이 없습니다.")
      );
      return;
    }

    // 출처 유형 필터 수집
    const typeCounts = new Map();
    for (const p of pages) {
      const key = p.type || "other";
      const prev = typeCounts.get(key) || { label: p.type_label || key, count: 0 };
      prev.count += 1;
      typeCounts.set(key, prev);
    }

    if (state.citedTypeFilter !== "all" && !typeCounts.has(state.citedTypeFilter)) {
      state.citedTypeFilter = "all";
    }

    const filterItems = [{ key: "all", label: "전체", count: pages.length }];
    for (const [key, info] of typeCounts.entries()) {
      filterItems.push({ key: key, label: info.label, count: info.count });
    }

    for (const f of filterItems) {
      const btn = createEl(
        "button",
        "filter-chip" + (state.citedTypeFilter === f.key ? " is-active" : ""),
        f.label + " (" + f.count + ")"
      );
      btn.type = "button";
      btn.dataset.focusId = "cited-filter:" + f.key;
      btn.setAttribute("aria-pressed", state.citedTypeFilter === f.key ? "true" : "false");
      btn.addEventListener("click", function () {
        state.pendingFocusId = "cited-filter:" + f.key;
        state.citedTypeFilter = f.key;
        renderCitedPages(payload);
      });
      el.citedTypeFilters.appendChild(btn);
    }

    const visiblePages =
      state.citedTypeFilter === "all"
        ? pages
        : pages.filter(function (p) { return (p.type || "other") === state.citedTypeFilter; });

    for (const p of visiblePages) {
      const status = p.presence_status || "shared";
      const card = createEl("div", "cited-page-card presence-" + status);
      const topRow = createEl("div", "cited-page-top");

      const mainCol = createEl("div", "cited-page-main");
      const badges = createEl("div", "badge-group");
      badges.appendChild(
        createEl("span", "presence-badge presence-badge-" + status, p.presence_label || status)
      );
      badges.appendChild(createEl("span", "badge badge-neutral", p.type_label || p.type || "출처"));
      mainCol.appendChild(badges);

      mainCol.appendChild(createEl("h4", "cited-page-title", p.title || p.domain || "대표 페이지"));
      mainCol.appendChild(createEl("p", "cited-page-domain", p.domain || ""));

      const denomText =
        p.total_answers && p.total_answers > 0
          ? "카테고리 답변 " +
            p.responses +
            " / " +
            p.total_answers +
            "건 인용 (" +
            formatPct(p.rate) +
            ")"
          : "카테고리 답변 " + (p.responses || 0) + "건 인용";
      mainCol.appendChild(createEl("p", "cited-page-meta", denomText));

      if ((p.me_domain_answers || 0) > 0 || (p.rival_domain_answers || 0) > 0) {
        mainCol.appendChild(
          createEl(
            "p",
            "cited-page-dom-compare",
            "도메인 전체 기준 인용: 우리 " +
              (p.me_domain_answers || 0) +
              "건 vs 경쟁사 " +
              (p.rival_domain_answers || 0) +
              "건 (개별 URL이 아닌 도메인 합계)"
          )
        );
      }

      topRow.appendChild(mainCol);

      const actionCol = createEl("div", "cited-page-action");
      const safeHref = sanitizeHttpUrl(p.url);
      const sourceState = getCitedSourceState(p);
      const hasUrl = Boolean(getCitedPageKey(p));
      const isLlmReady = Boolean(state.llmStatus.configured);

      if (hasUrl) {
        const analyzeBtn = createEl(
          "button",
          "btn btn-primary btn-sm btn-source-analyze",
          sourceState.loading
            ? "AI 구조 해부 중..."
            : sourceState.data
            ? "AI 구조 다시 해부"
            : "AI 구조 해부"
        );
        analyzeBtn.type = "button";
        analyzeBtn.disabled = !isLlmReady || sourceState.loading || !safeHref;
        analyzeBtn.setAttribute("aria-busy", sourceState.loading ? "true" : "false");
        analyzeBtn.addEventListener("click", function () {
          runLlmSource(p);
        });
        actionCol.appendChild(analyzeBtn);

        if (state.llmStatus.loaded && !isLlmReady) {
          actionCol.appendChild(
            createEl("span", "ai-btn-reason", "LLM 미연결로 비활성화됨")
          );
        }
      }

      if (safeHref) {
        const link = createEl("a", "btn btn-outline btn-sm", "페이지 열어 확인 ↗");
        link.href = safeHref;
        link.target = "_blank";
        link.rel = "noopener noreferrer";
        actionCol.appendChild(link);
      } else {
        actionCol.appendChild(createEl("span", "badge badge-neutral", "외부 링크 없음"));
      }
      topRow.appendChild(actionCol);
      card.appendChild(topRow);

      if (
        sourceState.loading ||
        sourceState.data ||
        sourceState.setupGuide ||
        sourceState.setupMessage ||
        sourceState.error
      ) {
        const sourcePanel = renderCitedSourcePanel(p, sourceState);
        if (sourcePanel) card.appendChild(sourcePanel);
      }

      el.citedPagesList.appendChild(card);
    }

    if (state.llm.pendingFocusSourceKey) {
      const targetKey = state.llm.pendingFocusSourceKey;
      state.llm.pendingFocusSourceKey = "";
      const panels = el.citedPagesList.querySelectorAll(".cited-source-panel");
      panels.forEach(function (pnl) {
        if (pnl.dataset.sourceKey === targetKey) {
          pnl.focus({ preventScroll: true });
        }
      });
    } else if (state.pendingFocusId) {
      const fid = state.pendingFocusId;
      state.pendingFocusId = "";
      restoreFocusById(el.citedPagesSection, fid);
    }
  }

  function refreshMissionViews() {
    const payload = state.lastReportPayload;
    if (!payload) return;
    renderBoardKpis(payload);
    renderWeeklyScoreboard(payload);
    renderMissionBoard(payload);
    syncShareCardSection(payload);
    renderRevisitBanner();
  }

  /* ============================================================
     상세 근거 패널 (주간 추세·AI별·출처·지역 근거)
     ============================================================ */

  function severityLabel(severity) {
    if (severity === "high") return "우선 확인";
    if (severity === "medium") return "주의 관찰";
    if (severity === "ok") return "안정";
    return "참고";
  }

  function severityBadgeClass(severity) {
    if (severity === "high") return "badge badge-high";
    if (severity === "medium") return "badge badge-medium";
    if (severity === "ok") return "badge badge-ok";
    return "badge badge-neutral";
  }

  function severitySymbol(severity) {
    if (severity === "high") return "!";
    if (severity === "medium") return "▲";
    if (severity === "ok") return "✓";
    return "•";
  }

  function buildVerdictMetrics(meRank, rivalRank) {
    const metrics = [];
    const meRate = toFiniteNumber(meRank.inclusion_rate_4w);
    const rivalRate = toFiniteNumber(rivalRank.inclusion_rate_4w);
    const meRateDetail = formatMentionsRate(meRank.mentions_4w, meRank.trials_4w, meRate);
    const rivalRateDetail = formatMentionsRate(rivalRank.mentions_4w, rivalRank.trials_4w, rivalRate);

    if (meRate !== null && rivalRate !== null) {
      const diffPp = Number(((meRate - rivalRate) * 100).toFixed(1));
      const valueText =
        diffPp > 0 ? "+" + diffPp.toFixed(1) + "%p" : diffPp < 0 ? diffPp.toFixed(1) + "%p" : "0.0%p";
      const tone = diffPp < -0.05 ? "tone-danger" : diffPp > 0.05 ? "tone-ok" : "tone-neutral";
      metrics.push({
        label: "4주 포함률 격차",
        value: valueText,
        sub: "내 " + meRateDetail + " · 경쟁 " + rivalRateDetail,
        tone: tone,
      });
    } else if (meRate !== null) {
      metrics.push({
        label: "내 브랜드 4주 포함률",
        value: formatPct(meRate),
        sub: meRateDetail,
        tone: "tone-neutral",
      });
    }

    const meCatRank = toValidRank(meRank.rank);
    const rivalCatRank = toValidRank(rivalRank.rank);
    if (meCatRank !== null && rivalCatRank !== null) {
      const stepDiff = rivalCatRank - meCatRank;
      const valueText =
        stepDiff < 0 ? Math.abs(stepDiff) + "계단 뒤" : stepDiff > 0 ? stepDiff + "계단 앞" : "동일 순위";
      const tone = stepDiff < 0 ? "tone-danger" : stepDiff > 0 ? "tone-ok" : "tone-neutral";
      metrics.push({
        label: "카테고리 순위 격차",
        value: valueText,
        sub: "내 " + formatRank(meCatRank, meRank.total) + " · 경쟁 " + formatRank(rivalCatRank, rivalRank.total),
        tone: tone,
      });
    }

    const meMean = toFiniteNumber(meRank.mean_rank);
    const rivalMean = toFiniteNumber(rivalRank.mean_rank);
    if (meMean !== null && rivalMean !== null) {
      const meanDiff = Number((rivalMean - meMean).toFixed(1));
      const valueText =
        meanDiff < -0.05
          ? Math.abs(meanDiff).toFixed(1) + "단계 뒤"
          : meanDiff > 0.05
          ? meanDiff.toFixed(1) + "단계 앞"
          : "유사 순서";
      const tone =
        meanDiff < -0.05 ? (Math.abs(meanDiff) >= 2.0 ? "tone-danger" : "tone-warn") : meanDiff > 0.05 ? "tone-ok" : "tone-neutral";
      metrics.push({
        label: "평균 추천 순서 격차",
        value: valueText,
        sub: "내 평균 " + meMean.toFixed(1) + "위 · 경쟁 " + rivalMean.toFixed(1) + "위",
        tone: tone,
      });
    }
    return metrics;
  }

  function renderVerdictKpis(container, meRank, rivalRank) {
    clearNode(container);
    const metrics = buildVerdictMetrics(meRank || {}, rivalRank || {});
    if (metrics.length === 0) {
      container.classList.add("hidden");
      container.removeAttribute("data-count");
      return;
    }
    container.classList.remove("hidden");
    container.setAttribute("data-count", String(metrics.length));
    for (const m of metrics) {
      const card = createEl("div", "verdict-kpi " + m.tone);
      card.appendChild(createEl("p", "verdict-kpi-label", m.label));
      card.appendChild(createEl("p", "verdict-kpi-value", m.value));
      card.appendChild(createEl("p", "verdict-kpi-sub", m.sub));
      container.appendChild(card);
    }
  }

  function renderDetailEvidence(payload) {
    const d = payload.diagnosis || {};
    const ev = d.evidence || {};
    const ranking = ev.ranking || {};
    const meRank = ranking.me || {};
    const rivalRank = ranking.rival || {};
    const meName = (d.me && d.me.name) || "내 브랜드";
    const rivalName = (d.rival && d.rival.name) || "경쟁사";

    // 탭 1: 4주 추세
    clearNode(el.rankingSummary);
    const kpis = [
      {
        label: meName + " 카테고리 순위",
        value: formatRank(meRank.rank, meRank.total),
        sub: formatRankChange(meRank.rank_change),
        side: "me",
      },
      {
        label: rivalName + " 카테고리 순위",
        value: formatRank(rivalRank.rank, rivalRank.total),
        sub: formatRankChange(rivalRank.rank_change),
        side: "rival",
      },
      {
        label: meName + " 4주 포함률",
        value: formatPct(meRank.inclusion_rate_4w),
        sub:
          meRank.trials_4w
            ? meRank.mentions_4w + " / " + meRank.trials_4w + "회 (평균 " + (meRank.mean_rank ?? "-") + "위)"
            : "분모 데이터 없음",
        side: "me",
      },
      {
        label: rivalName + " 4주 포함률",
        value: formatPct(rivalRank.inclusion_rate_4w),
        sub:
          rivalRank.trials_4w
            ? rivalRank.mentions_4w + " / " + rivalRank.trials_4w + "회 (평균 " + (rivalRank.mean_rank ?? "-") + "위)"
            : "분모 데이터 없음",
        side: "rival",
      },
    ];
    for (const k of kpis) {
      const box = createEl("div", "kpi-box kpi-box-" + k.side);
      box.appendChild(createEl("p", "kpi-label", k.label));
      box.appendChild(createEl("p", "kpi-value", k.value));
      box.appendChild(createEl("p", "kpi-sub", k.sub));
      el.rankingSummary.appendChild(box);
    }

    const trend = ranking.trend || {};
    const breaks = Array.isArray(trend.methodology_breaks) ? trend.methodology_breaks : [];
    if (breaks.length > 0) {
      const b = breaks[0];
      el.trendBreakNote.textContent =
        "안내: " +
        b.week_start +
        " 주에 방법론 버전 변경(" +
        b.from_version +
        " → " +
        b.to_version +
        ")이 있어 이전 주와 직접 비교 시 주의가 필요합니다.";
      el.trendBreakNote.classList.remove("hidden");
    } else {
      el.trendBreakNote.classList.add("hidden");
    }

    clearNode(el.trendTableBody);
    const meTrend = Array.isArray(trend.me) ? trend.me : [];
    const rivalTrendMap = new Map(
      (Array.isArray(trend.rival) ? trend.rival : []).map(function (p) { return [p.week_start, p]; })
    );
    const allWeeks = Array.from(
      new Set(meTrend.map(function (p) { return p.week_start; }).concat(Array.from(rivalTrendMap.keys())))
    ).sort();
    const meTrendMap = new Map(meTrend.map(function (p) { return [p.week_start, p]; }));

    renderTrendChart(el.trendChartBox, allWeeks, meTrendMap, rivalTrendMap, breaks, meName, rivalName);

    if (allWeeks.length === 0) {
      const tr = createEl("tr");
      const td = createEl("td", "", "4주 추세 데이터가 없습니다.");
      td.colSpan = 4;
      tr.appendChild(td);
      el.trendTableBody.appendChild(tr);
    } else {
      for (const wk of allWeeks) {
        const mp = meTrendMap.get(wk) || {};
        const rp = rivalTrendMap.get(wk) || {};
        const tr = createEl("tr");
        tr.appendChild(createEl("td", "", wk));
        tr.appendChild(createEl("td", "", formatRank(mp.rank, mp.total)));
        tr.appendChild(createEl("td", "", formatRank(rp.rank, rp.total)));
        tr.appendChild(createEl("td", "", mp.methodology_version || rp.methodology_version || "-"));
        el.trendTableBody.appendChild(tr);
      }
    }

    // 탭 2: AI 서비스별
    clearNode(el.surfaceTableBody);
    const surfaces = Array.isArray(ev.surfaces) ? ev.surfaces : [];
    if (surfaces.length === 0) {
      const tr = createEl("tr");
      const td = createEl("td", "", "AI 서비스별 매트릭스 데이터가 없습니다.");
      td.colSpan = 4;
      tr.appendChild(td);
      el.surfaceTableBody.appendChild(tr);
    } else {
      for (const s of surfaces) {
        const tr = createEl("tr", s.is_blind_spot ? "row-highlight" : "");
        const roleTag = s.role === "observed" ? " (관찰)" : "";
        tr.appendChild(createEl("td", "", (s.name || s.model_id) + roleTag));
        tr.appendChild(
          createEl(
            "td",
            "",
            s.me_trials ? s.me_mentions + " / " + s.me_trials + " (" + formatPct(s.me_rate) + ")" : "-"
          )
        );
        tr.appendChild(
          createEl(
            "td",
            "",
            s.rival_trials
              ? s.rival_mentions + " / " + s.rival_trials + " (" + formatPct(s.rival_rate) + ")"
              : "-"
          )
        );
        const statusTd = createEl("td");
        if (s.is_blind_spot) {
          statusTd.appendChild(createEl("span", "badge badge-high", "사각지대 (0회)"));
        } else if (s.me_mentions > 0) {
          statusTd.appendChild(createEl("span", "badge badge-ok", "언급됨"));
        } else {
          statusTd.appendChild(createEl("span", "badge badge-neutral", "미언급"));
        }
        tr.appendChild(statusTd);
        el.surfaceTableBody.appendChild(tr);
      }
    }

    // 탭 3: 출처·지역 상세
    const sourceComp = ev.source_comparison || {};
    el.sourceDenomNote.textContent = sourceComp.denominator_note || "";
    clearNode(el.sourceTableBody);
    const byType = Array.isArray(sourceComp.by_type) ? sourceComp.by_type : [];
    renderSourceChart(el.sourceChartBox, byType, meName, rivalName);

    if (byType.length === 0) {
      const tr = createEl("tr");
      const td = createEl("td", "", "출처 비교 데이터가 없습니다.");
      td.colSpan = 5;
      tr.appendChild(td);
      el.sourceTableBody.appendChild(tr);
    } else {
      for (const row of byType) {
        const tr = createEl("tr");
        tr.appendChild(createEl("td", "", row.label_ko || row.type));
        tr.appendChild(createEl("td", "", row.me_answers + "건"));
        tr.appendChild(createEl("td", "", row.rival_answers + "건"));
        const gapText =
          row.gap > 0 ? "경쟁사 +" + row.gap : row.gap < 0 ? "우리 +" + Math.abs(row.gap) : "동일";
        tr.appendChild(createEl("td", "", gapText));
        const catText = row.category_answers_denom
          ? row.category_responses + "/" + row.category_answers_denom + " (" + formatPct(row.category_rate) + ")"
          : row.category_responses + "건";
        tr.appendChild(createEl("td", "", catText));
        el.sourceTableBody.appendChild(tr);
      }
    }

    clearNode(el.regionsGrid);
    const regions = Array.isArray(ev.regions) ? ev.regions : [];
    if (regions.length === 0) {
      el.regionsGrid.appendChild(
        createEl("div", "empty-hint", "이 카테고리는 전국 단위 측정만 제공되어 지역별 비교 데이터가 없습니다.")
      );
    } else {
      for (const reg of regions) {
        const card = createEl("div", "region-card status-" + (reg.status || "even"));
        card.appendChild(createEl("p", "region-name", reg.region_name || reg.region_slug));
        card.appendChild(
          createEl(
            "p",
            "region-ranks",
            meName + ": " + formatRank(reg.me_rank) + " · " + rivalName + ": " + formatRank(reg.rival_rank)
          )
        );
        el.regionsGrid.appendChild(card);
      }
    }

    // 탭 4: 규칙 판정 요약 (진단 판정 도장 스탬프 + 누락 유형 + 처방)
    const statusMeta =
      d.status === "ok"
        ? { stampClass: "verdict-stamp is-ok", symbol: "✓", kicker: "규칙 판정", label: "누락 징후 없음" }
        : d.status === "omission_detected"
        ? { stampClass: "verdict-stamp is-omission", symbol: "!", kicker: "규칙 판정", label: "누락 징후 관찰" }
        : { stampClass: "verdict-stamp is-partial", symbol: "◐", kicker: "규칙 판정", label: "부분 데이터 진단" };

    clearNode(el.reportVerdictStamp);
    el.reportVerdictStamp.className = statusMeta.stampClass;
    const stampSymbol = createEl("span", "verdict-stamp-symbol", statusMeta.symbol);
    stampSymbol.setAttribute("aria-hidden", "true");
    const stampBody = createEl("span", "verdict-stamp-body");
    stampBody.appendChild(createEl("span", "verdict-stamp-kicker", statusMeta.kicker));
    stampBody.appendChild(createEl("span", "verdict-stamp-label", statusMeta.label));
    el.reportVerdictStamp.appendChild(stampSymbol);
    el.reportVerdictStamp.appendChild(stampBody);
    el.reportHeadline.textContent = d.headline || "판정 결과를 확인하세요.";
    renderVerdictKpis(el.reportVerdictKpis, meRank, rivalRank);

    clearNode(el.omissionCards);
    const omissions = Array.isArray(d.omission_types) ? d.omission_types : [];
    if (omissions.length === 0) {
      el.omissionCards.appendChild(
        createEl("div", "empty-hint", "비교 가능한 데이터가 부족해 누락 유형을 판정하지 못했습니다.")
      );
    } else {
      for (const item of omissions) {
        const sev = item.severity || "medium";
        const card = createEl("div", "omission-card severity-" + sev);
        const head = createEl("div", "omission-head");
        const titleGroup = createEl("div", "omission-title-group");
        const icon = createEl("span", "omission-icon icon-" + sev, severitySymbol(sev));
        icon.setAttribute("aria-hidden", "true");
        titleGroup.appendChild(icon);
        titleGroup.appendChild(createEl("h4", "omission-title", item.label || item.code));
        head.appendChild(titleGroup);
        head.appendChild(createEl("span", severityBadgeClass(sev), severityLabel(sev)));
        card.appendChild(head);
        card.appendChild(createEl("p", "omission-summary", item.summary || ""));
        el.omissionCards.appendChild(card);
      }
    }

    clearNode(el.prescriptionList);
    const prescriptions = Array.isArray(d.prescriptions) ? d.prescriptions : [];
    if (prescriptions.length === 0) {
      const msg =
        d.status === "ok"
          ? "현재 경쟁사 대비 뚜렷한 누락 격차가 관찰되지 않아 별도 긴급 점검 항목이 없습니다."
          : "점검 항목에 연결할 수 있는 출처·질문·추세 데이터가 충분하지 않습니다.";
      el.prescriptionList.appendChild(createEl("div", "empty-hint", msg));
    } else {
      prescriptions.forEach(function (rx, idx) {
        const card = createEl("div", "rx-card");
        const stepCol = createEl("div", "rx-step");
        stepCol.appendChild(createEl("span", "rx-step-kicker", "CHECK"));
        stepCol.appendChild(createEl("span", "rx-num", String(idx + 1).padStart(2, "0")));

        const body = createEl("div", "rx-body");
        const header = createEl("div", "rx-header");
        header.appendChild(createEl("h4", "rx-title", rx.title || ""));
        header.appendChild(createEl("span", "rx-priority", "우선 " + (idx + 1)));
        body.appendChild(header);
        body.appendChild(createEl("p", "rx-action", rx.action || ""));
        const obs = createEl("p", "rx-observation");
        obs.appendChild(createEl("span", "rx-obs-tag", "관찰 근거"));
        obs.appendChild(document.createTextNode(" " + (rx.observation || "")));
        body.appendChild(obs);

        card.appendChild(stepCol);
        card.appendChild(body);
        el.prescriptionList.appendChild(card);
      });
    }
  }

  /* ============================================================
     전체 보드 렌더링 진입점
     ============================================================ */

  function renderBoard(payload) {
    const newSignature = makeLlmPairSignature(payload);
    resetLlmState(newSignature);

    state.lastReportPayload = payload;
    state.missionFilter = "all";
    state.showAllMissions = false;
    state.citedTypeFilter = "all";
    state.shareMissionId = "";

    const d = payload.diagnosis || {};
    const meName = (d.me && d.me.name) || "내 브랜드";
    const rivalName = (d.rival && d.rival.name) || "경쟁사";
    const isDefense = Array.isArray(d.missions) && d.missions.length === 0 && d.status === "ok";

    el.boardHeaderCard.classList.remove("status-omission", "status-ok", "status-partial");
    el.boardHeaderCard.classList.add(
      isDefense ? "status-ok" : d.status === "partial_only" ? "status-partial" : "status-omission"
    );

    // 배지
    clearNode(el.reportBadges);
    el.reportBadges.appendChild(createEl("span", "badge badge-measured", "GenRank 실측"));
    if (payload.mode === "mock") {
      el.reportBadges.appendChild(createEl("span", "badge badge-mock", "예시 데이터"));
    } else {
      el.reportBadges.appendChild(createEl("span", "badge badge-live", "GenRank 실데이터"));
    }
    if (payload.simulated_next_week) {
      el.reportBadges.appendChild(createEl("span", "badge badge-sim", "시뮬레이션 예시"));
    }
    if (payload.stale) {
      el.reportBadges.appendChild(createEl("span", "badge badge-stale", "캐시 보관 데이터"));
    }

    // 시뮬레이션 예시 배너
    clearNode(el.simBanner);
    if (payload.simulated_next_week) {
      el.simBanner.classList.remove("hidden");
      el.simBanner.appendChild(
        createEl(
          "span",
          "",
          "시뮬레이션 예시: 다음 주(" +
            (payload.week_start || "-") +
            ") 가상 재측정 결과를 미리 보고 있습니다. 실제 측정 데이터가 아닙니다."
        )
      );
      const backBtn = createEl("button", "btn btn-outline btn-sm", "현재 주 데이터로 돌아가기");
      backBtn.type = "button";
      backBtn.addEventListener("click", function () {
        if (d.me && d.rival) {
          runDiagnosis(d.me.id, d.rival.id, (d.category && d.category.key) || "", false);
        }
      });
      el.simBanner.appendChild(backBtn);
    } else {
      el.simBanner.classList.add("hidden");
    }

    // 브랜드 대결 구도
    clearNode(el.reportPair);
    const meChip = createEl("span", "pair-chip pair-chip-me");
    meChip.appendChild(createEl("span", "pair-role", "내 브랜드"));
    meChip.appendChild(createEl("span", "pair-name", meName));

    const vsBadge = createEl("span", "pair-vs", "VS");

    const rivalChip = createEl("span", "pair-chip pair-chip-rival");
    rivalChip.appendChild(createEl("span", "pair-role", "경쟁사"));
    rivalChip.appendChild(createEl("span", "pair-name", rivalName));

    const catChip = createEl("span", "pair-cat", (d.category && d.category.name) || "카테고리 미지정");

    el.reportPair.appendChild(meChip);
    el.reportPair.appendChild(vsBadge);
    el.reportPair.appendChild(rivalChip);
    el.reportPair.appendChild(catChip);

    // 핵심 KPI 3종 + 지역 배지 + 주간 스코어보드
    renderBoardKpis(payload);
    renderRegionBadges(d.region_badges || []);
    renderWeeklyScoreboard(payload);

    el.reportMeta.textContent =
      "측정 주: " +
      (payload.week_start || "최신 주") +
      (payload.run_status ? " (" + payload.run_status + ")" : "") +
      (d.methodology_version ? " · 방법론 v" + d.methodology_version : "") +
      " · " +
      (payload.source || "출처: GenRank.com") +
      (payload.simulated_next_week ? " · 시뮬레이션 예시" : "");

    // Partial 안내
    if (d.is_partial && Array.isArray(d.partial) && d.partial.length > 0) {
      el.reportPartialBanner.textContent =
        "일부 데이터 항목(" +
        d.partial.join(", ") +
        ")이 비어 있어 확인 가능한 항목 기준으로 보드를 구성했습니다.";
      el.reportPartialBanner.classList.remove("hidden");
    } else {
      el.reportPartialBanner.classList.add("hidden");
    }

    // 메인 섹션들
    renderAiCoachPanel();
    renderMissionBoard(payload);
    renderCitedPages(payload);
    syncShareCardSection(payload);
    renderDetailEvidence(payload);

    // 고지 및 출처
    clearNode(el.reportNotices);
    const notices = Array.isArray(d.notices) ? d.notices : [];
    for (const n of notices) {
      el.reportNotices.appendChild(createEl("li", "", n));
    }
    el.reportAttribution.textContent =
      (payload.source || "출처: GenRank.com") +
      (payload.week_start ? " · 기준 주: " + payload.week_start : "") +
      (payload.simulated_next_week
        ? " (시뮬레이션 예시 데이터입니다)"
        : payload.mode === "mock"
        ? " (현재 화면은 가상 브랜드 예시 데이터입니다)"
        : "");

    if (el.shareFeedback) el.shareFeedback.classList.add("hidden");
    el.boardSection.classList.remove("hidden");
    scrollToSection(el.boardSection);
  }

  /* ============================================================
     검색 · 상태 · API 호출 · URL 딥링크 · 공유 액션
     ============================================================ */

  function extractEntityCategories(entity) {
    if (!entity || !Array.isArray(entity.categories)) return [];
    const list = [];
    for (const c of entity.categories) {
      if (typeof c === "string" && c.trim()) {
        list.push({ key: c.trim(), label: c.trim() });
      } else if (c && typeof c === "object") {
        const key = c.key || c.category_key;
        if (key) {
          list.push({ key: String(key), label: String(c.name_ko || c.name || key) });
        }
      }
    }
    return list;
  }

  function renderRevisitBanner() {
    clearNode(el.revisitBanner);
    const savedPairs = MissionStore.getPairsForMode(state.mode);
    if (savedPairs.length === 0) {
      el.revisitBanner.classList.add("hidden");
      return;
    }

    const totalMissions = savedPairs.reduce(function (acc, p) { return acc + p.count; }, 0);
    el.revisitBanner.classList.remove("hidden");

    const text = createEl(
      "p",
      "revisit-text",
      "저장된 주간 미션 " + totalMissions + "건이 있습니다. 바로 열어 이번 주 진행 또는 재측정을 확인하세요."
    );
    el.revisitBanner.appendChild(text);

    const actions = createEl("div", "revisit-actions");
    for (const pair of savedPairs.slice(0, 3)) {
      const btn = createEl(
        "button",
        "btn btn-outline btn-sm",
        (pair.me.name || "내 브랜드") +
          " vs " +
          (pair.rival.name || "경쟁사") +
          " (" +
          pair.doneCount +
          "/" +
          pair.count +
          " 완료)"
      );
      btn.type = "button";
      btn.addEventListener("click", function () {
        if (pair.me.id && pair.rival.id) {
          runDiagnosis(pair.me.id, pair.rival.id, pair.category_key || "", false);
        }
      });
      actions.appendChild(btn);
    }
    el.revisitBanner.appendChild(actions);
  }

  function renderLiveQuickBox() {
    if (!el.liveQuickActions) return;
    const pairs =
      Array.isArray(state.liveExamplePairs) && state.liveExamplePairs.length > 0
        ? state.liveExamplePairs
        : DEFAULT_LIVE_EXAMPLE_PAIRS;

    clearNode(el.liveQuickActions);
    pairs.forEach(function (pair, idx) {
      const meId = (pair && pair.me && pair.me.id) || "";
      const rivalId = (pair && pair.rival && pair.rival.id) || "";
      if (!meId || !rivalId) return;
      const label =
        pair.label ||
        ((pair.me.name || meId) + " vs " + (pair.rival.name || rivalId));
      const badge = pair.badge ? " · " + pair.badge : "";
      const btn = createEl(
        "button",
        idx === 0 ? "btn btn-secondary" : "btn btn-ghost",
        label + badge
      );
      btn.type = "button";
      btn.dataset.liveMe = meId;
      btn.dataset.liveRival = rivalId;
      btn.addEventListener("click", function () {
        runDiagnosis(meId, rivalId, pair.category || "", false);
      });
      el.liveQuickActions.appendChild(btn);
    });
  }

  function updateModeBanner(mode, weekStart, stale) {
    state.mode = mode || "mock";
    if (weekStart) state.weekStart = weekStart;

    clearNode(el.modeBanner);
    el.modeBanner.classList.remove("hidden", "live");

    if (state.mode === "mock") {
      el.modeBanner.appendChild(createEl("span", "badge badge-mock", "예시 데이터 모드"));
      el.modeBanner.appendChild(
        createEl(
          "span",
          "",
          "가상 브랜드(햇살치킨 vs 달빛치킨) 예시 데이터로 동작 중입니다. 차주 재측정 시뮬레이션도 체험할 수 있습니다."
        )
      );
      el.mockQuickBox.classList.remove("hidden");
      if (el.liveQuickBox) el.liveQuickBox.classList.add("hidden");
      if (el.inputMe) el.inputMe.placeholder = "예: 햇살치킨";
      if (el.inputRival) el.inputRival.placeholder = "예: 달빛치킨";
    } else {
      el.modeBanner.classList.add("live");
      el.modeBanner.appendChild(createEl("span", "badge badge-live", "실데이터 모드"));
      const msg = stale
        ? "GenRank API 실데이터로 동작 중입니다. (일부 항목은 최근 캐시 데이터 사용)"
        : "GenRank API 실데이터로 동작 중입니다.";
      el.modeBanner.appendChild(createEl("span", "", msg));
      el.mockQuickBox.classList.add("hidden");
      if (el.liveQuickBox) {
        renderLiveQuickBox();
        el.liveQuickBox.classList.remove("hidden");
      }
      if (el.inputMe) el.inputMe.placeholder = "예: 교촌치킨";
      if (el.inputRival) el.inputRival.placeholder = "예: BBQ";
    }

    el.metaWeek.textContent = state.weekStart
      ? "기준 주: " + state.weekStart + " (주간 측정)"
      : "기준 주: 최신 측정 기준";
    renderRevisitBanner();
  }

  function showLoading(message) {
    el.loadingText.textContent = message || "불러오는 중입니다...";
    el.loadingBox.classList.remove("hidden");
    el.errorBox.classList.add("hidden");
  }

  function hideLoading() {
    el.loadingBox.classList.add("hidden");
  }

  function showError(message, options) {
    el.errorText.textContent = message || "알 수 없는 오류가 발생했습니다.";
    if (el.errorActions) {
      clearNode(el.errorActions);
      const opts = options && typeof options === "object" ? options : {};
      const candidates = Array.isArray(opts.candidates) ? opts.candidates : [];
      const hasActions = candidates.length > 0 || typeof opts.retryFn === "function";

      if (candidates.length > 0) {
        const slot = opts.role === "rival" ? "rival" : "me";
        const roleLabel = slot === "rival" ? "경쟁사" : "내 브랜드";
        el.errorActions.appendChild(
          createEl("p", "error-actions-label", roleLabel + " 후보를 클릭하면 바로 미션 보드를 엽니다:")
        );
        const candRow = createEl("div", "error-actions-row");
        for (const cand of candidates) {
          const cid = cand.id || cand.slug || cand.name || "";
          const cname = cand.name || cand.slug || cid;
          if (!cid) continue;
          const btn = createEl(
            "button",
            "btn btn-outline btn-sm",
            cname + (cand.slug && cand.slug !== cname ? " (" + cand.slug + ")" : "")
          );
          btn.type = "button";
          btn.addEventListener("click", function () {
            selectEntity(slot, { id: cid, name: cname, slug: cand.slug || "" });
            const nextMe = slot === "me" ? cid : opts.meId || "";
            const nextRival = slot === "rival" ? cid : opts.rivalId || "";
            if (nextMe && nextRival) {
              runDiagnosis(nextMe, nextRival, opts.categoryKey || "", Boolean(opts.simulateNext));
            }
          });
          candRow.appendChild(btn);
        }
        el.errorActions.appendChild(candRow);
      }

      if (typeof opts.retryFn === "function") {
        const retryRow = createEl("div", "error-actions-row");
        const retryBtn = createEl("button", "btn btn-primary btn-sm", "다시 시도");
        retryBtn.type = "button";
        retryBtn.addEventListener("click", function () {
          opts.retryFn();
        });
        retryRow.appendChild(retryBtn);
        el.errorActions.appendChild(retryRow);
      }

      el.errorActions.classList.toggle("hidden", !hasActions);
    }
    el.errorBox.classList.remove("hidden");
  }

  function clearError() {
    el.errorBox.classList.add("hidden");
    if (el.errorActions) {
      clearNode(el.errorActions);
      el.errorActions.classList.add("hidden");
    }
  }

  async function fetchJson(url, timeoutMs) {
    const limitMs = Number(timeoutMs) > 0 ? Number(timeoutMs) : API_REQUEST_TIMEOUT_MS;
    const controller = typeof AbortController === "function" ? new AbortController() : null;
    const timer = controller
      ? setTimeout(function () {
          controller.abort();
        }, limitMs)
      : null;

    let resp;
    try {
      const opts = { headers: { Accept: "application/json" } };
      if (controller) opts.signal = controller.signal;
      resp = await fetch(url, opts);
    } catch (err) {
      if (err && err.name === "AbortError") {
        const timeoutErr = new Error(
          "서버 응답 대기 시간(" + Math.round(limitMs / 1000) + "초)을 초과했습니다. 잠시 후 다시 시도해 주세요."
        );
        timeoutErr.code = "CLIENT_TIMEOUT";
        timeoutErr.status = 504;
        throw timeoutErr;
      }
      const netErr = new Error("서버와 연결할 수 없습니다. 네트워크 상태를 확인해 주세요.");
      netErr.code = "NETWORK_ERROR";
      netErr.status = 0;
      throw netErr;
    } finally {
      if (timer) clearTimeout(timer);
    }

    let data = null;
    try {
      data = await resp.json();
    } catch (_err) {
      throw new Error("서버 응답을 해석하지 못했습니다.");
    }

    if (!resp.ok) {
      const msg = (data && data.error) || "요청 처리에 실패했습니다 (HTTP " + resp.status + ").";
      const err = new Error(msg);
      err.status = resp.status;
      err.code = (data && data.code) || "HTTP_" + resp.status;
      err.data = data && typeof data === "object" ? data : null;
      throw err;
    }
    return data;
  }

  function updateCategoryOptions() {
    const map = new Map();
    const meCats = extractEntityCategories(state.selected.me);
    const rivalCats = extractEntityCategories(state.selected.rival);
    const rivalKeys = new Set(rivalCats.map(function (c) { return c.key; }));

    for (const c of meCats) {
      if (rivalKeys.has(c.key) && !map.has(c.key)) {
        map.set(c.key, c.label + " (공통)");
      }
    }
    for (const c of meCats.concat(rivalCats)) {
      if (!map.has(c.key)) map.set(c.key, c.label);
    }

    const prev = el.selectCategory.value;
    clearNode(el.selectCategory);

    if (map.size === 0) {
      const opt = createEl("option", "", "자동 선택 (진단 시 브랜드 기본 카테고리 사용)");
      opt.value = "";
      el.selectCategory.appendChild(opt);
    } else {
      for (const [key, label] of map.entries()) {
        const opt = createEl("option", "", label);
        opt.value = key;
        el.selectCategory.appendChild(opt);
      }
      if (prev && map.has(prev)) el.selectCategory.value = prev;
    }
  }

  function getEffectiveInputTarget(slot) {
    if (state.selected[slot] && state.selected[slot].id) {
      return state.selected[slot].id;
    }
    const input = slot === "me" ? el.inputMe : el.inputRival;
    const raw = input ? (input.value || "").trim() : "";
    return raw.length >= 2 ? raw : "";
  }

  function updateActionButtons() {
    const meVal = getEffectiveInputTarget("me");
    const rivalVal = getEffectiveInputTarget("rival");
    const ready = Boolean(meVal && rivalVal);
    el.btnDiagnose.disabled = !ready;
    el.btnSwap.disabled = !ready;
  }

  function clearLlmOnPickerChange() {
    resetLlmState("");
    if (state.lastReportPayload) {
      renderAiCoachPanel();
      renderMissionBoard(state.lastReportPayload);
      renderCitedPages(state.lastReportPayload);
    }
  }

  function renderSelected(slot) {
    const entity = state.selected[slot];
    const target = slot === "me" ? el.selectedMe : el.selectedRival;
    clearNode(target);
    if (!entity) {
      target.classList.add("hidden");
      return;
    }
    target.classList.remove("hidden");
    const cats = extractEntityCategories(entity);
    const catText = cats.length > 0 ? " · " + cats[0].label : "";
    const labelSpan = createEl("span", "", "선택됨: " + entity.name + catText);
    const clearBtn = createEl("button", "", "변경");
    clearBtn.type = "button";
    clearBtn.addEventListener("click", function () {
      state.selected[slot] = null;
      renderSelected(slot);
      updateCategoryOptions();
      updateActionButtons();
      clearLlmOnPickerChange();
    });
    target.appendChild(labelSpan);
    target.appendChild(clearBtn);
  }

  function selectEntity(slot, entity) {
    state.selected[slot] = entity;
    const input = slot === "me" ? el.inputMe : el.inputRival;
    const results = slot === "me" ? el.resultsMe : el.resultsRival;
    input.value = entity.name || "";
    clearNode(results);
    renderSelected(slot);
    updateCategoryOptions();
    updateActionButtons();
    clearError();
  }

  function syncPickersFromDiagnosis(diagnosis) {
    if (!diagnosis) return;
    const catKey = (diagnosis.category && diagnosis.category.key) || "";
    const catName = (diagnosis.category && diagnosis.category.name) || catKey;
    const cats = catKey ? [{ key: catKey, name_ko: catName }] : [];
    if (diagnosis.me && diagnosis.me.id) {
      selectEntity("me", { id: diagnosis.me.id, name: diagnosis.me.name, categories: cats });
    }
    if (diagnosis.rival && diagnosis.rival.id) {
      selectEntity("rival", { id: diagnosis.rival.id, name: diagnosis.rival.name, categories: cats });
    }
    if (catKey) el.selectCategory.value = catKey;
  }

  function appendUnlistedFallbackAlternatives(container, slot, query) {
    const box = createEl("div", "candidate-fallback-box");
    box.appendChild(
      createEl(
        "p",
        "candidate-fallback-title",
        "미등재 브랜드 대안: 같은 업종 대표 브랜드로 먼저 AI 추천 판도를 비교해 보세요"
      )
    );

    const actions = createEl("div", "candidate-fallback-actions");
    const seen = new Set();

    function addLeaderButton(entId, entName, metaLabel) {
      const key = String(entId || entName || "").trim();
      if (!key || seen.has(key)) return;
      seen.add(key);
      const btn = createEl(
        "button",
        "btn btn-outline btn-sm",
        metaLabel ? entName + " (" + metaLabel + ")" : entName
      );
      btn.type = "button";
      btn.addEventListener("click", function () {
        selectEntity(slot, { id: entId || entName, name: entName });
        clearLlmOnPickerChange();
      });
      actions.appendChild(btn);
    }

    if (state.mode === "mock" && state.examplePair) {
      addLeaderButton(state.examplePair.me.id, state.examplePair.me.name, "예시");
      addLeaderButton(state.examplePair.rival.id, state.examplePair.rival.name, "예시");
    } else {
      const pairs =
        Array.isArray(state.liveExamplePairs) && state.liveExamplePairs.length > 0
          ? state.liveExamplePairs
          : DEFAULT_LIVE_EXAMPLE_PAIRS;
      for (const pair of pairs.slice(0, 3)) {
        if (pair && pair.me) addLeaderButton(pair.me.id, pair.me.name, pair.badge || "대표");
        if (pair && pair.rival) addLeaderButton(pair.rival.id, pair.rival.name, pair.badge || "대표");
      }
    }

    box.appendChild(actions);
    container.appendChild(box);

    // 업종/카테고리 검색으로 해당 업종 상위 대표 브랜드(leaders)를 추가 제안
    if (query && query.length >= 2) {
      fetchJson("/api/categories?q=" + encodeURIComponent(query) + "&limit=3", 8000)
        .then(function (catData) {
          if (!box.isConnected) return;
          const cats = Array.isArray(catData && catData.categories) ? catData.categories : [];
          for (const cat of cats) {
            const catLabel = cat.name_ko || cat.name_en || cat.key || "업종 대표";
            const leaders = Array.isArray(cat.leaders) ? cat.leaders : [];
            for (const leader of leaders.slice(0, 3)) {
              if (leader && (leader.id || leader.name)) {
                addLeaderButton(
                  leader.id || leader.slug || leader.name,
                  leader.name || leader.slug || leader.id,
                  catLabel
                );
              }
            }
          }
        })
        .catch(function () {
          // 업종 보조 조회 실패는 기본 대표 브랜드 버튼으로 대체되므로 무시
        });
    }
  }

  function renderCandidates(slot, entities, query) {
    const container = slot === "me" ? el.resultsMe : el.resultsRival;
    clearNode(container);

    if (!entities || entities.length === 0) {
      const hint = createEl(
        "div",
        "empty-hint",
        "'" +
          query +
          "'에 해당하는 브랜드를 찾지 못했습니다. 아직 GenRank 측정 대상이 아니거나 표기가 다를 수 있습니다. " +
          (state.mode === "mock"
            ? "예시 모드에서는 '햇살치킨' 또는 '달빛치킨'으로 검색해 보세요."
            : "영문명·줄임말로 다시 검색하거나, 아래 업종 대표 브랜드로 먼저 비교해 보세요.")
      );
      container.appendChild(hint);
      appendUnlistedFallbackAlternatives(container, slot, query);
      return;
    }

    for (const ent of entities) {
      const btn = createEl("button", "candidate-item");
      btn.type = "button";
      btn.setAttribute("role", "option");

      const nameEl = createEl("span", "candidate-name", ent.name || ent.id);
      const cats = extractEntityCategories(ent);
      const parts = [];
      if (cats.length > 0) parts.push(cats[0].label);
      if (ent.website) parts.push(ent.website);
      if (ent.score_summary && ent.score_summary.trials_4w) {
        parts.push(
          "4주 포함률 " +
            formatPct(ent.score_summary.inclusion_rate_4w) +
            " (" +
            ent.score_summary.mentions_4w +
            "/" +
            ent.score_summary.trials_4w +
            ")"
        );
      }
      const metaEl = createEl("span", "candidate-meta", parts.join(" · ") || ent.slug || "");
      btn.appendChild(nameEl);
      btn.appendChild(metaEl);
      btn.addEventListener("click", function () {
        selectEntity(slot, ent);
        clearLlmOnPickerChange();
      });
      container.appendChild(btn);
    }
  }

  async function handleSearch(slot) {
    if (state.searchTimers[slot]) {
      clearTimeout(state.searchTimers[slot]);
      state.searchTimers[slot] = null;
    }
    const input = slot === "me" ? el.inputMe : el.inputRival;
    const query = (input.value || "").trim();
    const container = slot === "me" ? el.resultsMe : el.resultsRival;

    if (!query) {
      clearNode(container);
      container.appendChild(createEl("div", "empty-hint", "검색할 브랜드 이름을 입력해 주세요."));
      return;
    }

    if (query.length < 2) {
      clearNode(container);
      container.appendChild(createEl("div", "empty-hint", "최소 2글자 이상 입력해 주세요."));
      return;
    }

    const seq = (state.searchSeq[slot] || 0) + 1;
    state.searchSeq[slot] = seq;

    clearError();
    clearNode(container);
    container.appendChild(createEl("div", "empty-hint", "검색 중..."));

    try {
      const data = await fetchJson("/api/search?q=" + encodeURIComponent(query));
      if (state.searchSeq[slot] !== seq) return;
      updateModeBanner(data.mode, data.week_start, data.stale);
      renderCandidates(slot, data.entities || [], query);
    } catch (err) {
      if (state.searchSeq[slot] !== seq) return;
      clearNode(container);
      showError(err.message, {
        retryFn: function () {
          handleSearch(slot);
        },
      });
    }
  }

  async function runDiagnosis(meId, rivalId, categoryKey, simulateNext) {
    clearError();
    showLoading(
      simulateNext
        ? "다음 주 재측정 시뮬레이션 데이터를 불러오는 중입니다..."
        : "GenRank 데이터로 이번 주 미션 보드를 준비하는 중입니다..."
    );
    // 재진단 실패 시 기존 보드를 유지하기 위해 요청 성공 전에는 기존 보드를 숨기지 않는다

    const qs = new URLSearchParams({ me: meId, rival: rivalId });
    if (categoryKey) qs.set("category", categoryKey);
    if (simulateNext) qs.set("simulate_next", "1");

    try {
      const payload = await fetchJson("/api/diagnose?" + qs.toString());
      updateModeBanner(payload.mode, payload.week_start, payload.stale);
      syncPickersFromDiagnosis(payload.diagnosis);
      renderBoard(payload);
    } catch (err) {
      const errData = err && err.data && typeof err.data === "object" ? err.data : null;
      showError(err.message, {
        candidates: errData && Array.isArray(errData.candidates) ? errData.candidates : [],
        role: errData && errData.role ? errData.role : "me",
        meId: meId,
        rivalId: rivalId,
        categoryKey: categoryKey,
        simulateNext: simulateNext,
        retryFn: function () {
          runDiagnosis(meId, rivalId, categoryKey, simulateNext);
        },
      });
    } finally {
      hideLoading();
    }
  }

  async function runMockDemo(swap) {
    if (!state.examplePair) return;
    const meInfo = swap ? state.examplePair.rival : state.examplePair.me;
    const rivalInfo = swap ? state.examplePair.me : state.examplePair.rival;
    const cat = state.examplePair.category || "";

    selectEntity("me", {
      id: meInfo.id,
      name: meInfo.name,
      categories: cat ? [{ key: cat, name_ko: "외식 프랜차이즈 · 치킨 (예시)" }] : [],
    });
    selectEntity("rival", {
      id: rivalInfo.id,
      name: rivalInfo.name,
      categories: cat ? [{ key: cat, name_ko: "외식 프랜차이즈 · 치킨 (예시)" }] : [],
    });
    if (cat) el.selectCategory.value = cat;

    await runDiagnosis(meInfo.id, rivalInfo.id, cat, false);
  }

  function buildBattleShareUrl(payload) {
    const d = (payload && payload.diagnosis) || {};
    const params = new URLSearchParams();
    if (d.me && d.me.id) params.set("me", d.me.id);
    if (d.rival && d.rival.id) params.set("rival", d.rival.id);
    if (d.category && d.category.key) params.set("category", d.category.key);
    return window.location.origin + window.location.pathname + "?" + params.toString();
  }

  async function copyTextToClipboard(text, triggerBtn, feedbackMsg) {
    function flashButton(label) {
      if (!triggerBtn) return;
      const orig = triggerBtn.dataset.origLabel || triggerBtn.textContent;
      triggerBtn.dataset.origLabel = orig;
      triggerBtn.textContent = label;
      setTimeout(function () {
        triggerBtn.textContent = orig;
      }, 1600);
    }

    try {
      if (navigator.clipboard && navigator.clipboard.writeText) {
        await navigator.clipboard.writeText(text);
        flashButton("복사됨!");
        if (feedbackMsg) setShareFeedback(feedbackMsg);
        return;
      }
      const ta = document.createElement("textarea");
      ta.value = String(text || "");
      ta.setAttribute("readonly", "");
      ta.style.position = "fixed";
      ta.style.opacity = "0";
      document.body.appendChild(ta);
      ta.select();
      const ok = document.execCommand && document.execCommand("copy");
      document.body.removeChild(ta);
      if (ok) {
        flashButton("복사됨!");
        if (feedbackMsg) setShareFeedback(feedbackMsg);
        return;
      }
      flashButton("복사 불가");
      if (feedbackMsg) setShareFeedback("이 브라우저는 클립보드 복사를 지원하지 않습니다.");
    } catch (_err) {
      flashButton("복사 실패");
      if (feedbackMsg) setShareFeedback("클립보드 복사에 실패했습니다.");
    }
  }

  async function copyBattleLink(triggerBtn) {
    const payload = state.lastReportPayload;
    if (!payload) return;
    const url = buildBattleShareUrl(payload);
    await copyTextToClipboard(url, triggerBtn, "대결 딥링크 URL을 복사했습니다.");
  }

  async function copySummary() {
    const payload = state.lastReportPayload;
    if (!payload || !payload.diagnosis) return;
    const d = payload.diagnosis;
    const missions = Array.isArray(d.missions) ? d.missions : [];
    const selectedMission =
      missions.find(function (m) { return m.id === state.shareMissionId; }) || missions[0] || null;
    const model = buildShareCardModel(payload, selectedMission);

    const lines = [
      "[뺏긴 질문 되찾기 — 이번 주 미션 보드] " + model.meName + " vs " + model.rivalName,
      "카테고리: " + model.categoryName,
      "4주 포함률: " + model.meName + " " + model.meRateText + " vs " + model.rivalName + " " + model.rivalRateText,
      "뺏긴 질문: " + model.stolenCount + "개 (완전 뺏김 " + model.criticalCount + "개)",
    ];
    if (model.featuredMission) {
      lines.push('대표 질문: "' + model.featuredMission.questionText + '"');
      if (model.featuredMission.meStat && model.featuredMission.rivalStat) {
        lines.push("질문 포함률: " + model.featuredMission.meStat + " vs " + model.featuredMission.rivalStat);
      }
      if (model.featuredMission.meEstimatedZero) {
        lines.push("※ 우리 브랜드 상위 10개 질문 목록 외 미확인(상위 10개 질문 기준 0회 추정)");
      }
      lines.push("이번 주 미션: " + model.featuredMission.actionTitle);
    }
    if (model.regionBadges.length > 0) {
      lines.push(
        "지역 배지: " +
          model.regionBadges.map(function (b) { return b.text; }).join(" / ")
      );
    }
    lines.push("기준 주: " + model.weekStart + " / " + model.source);
    lines.push("직접 비교하기: " + model.serviceUrl);
    if (model.isSimulated) {
      lines.push("※ 시뮬레이션 예시 데이터입니다.");
    } else if (model.isMock) {
      lines.push("※ 가상 브랜드 예시 데이터입니다.");
    }
    lines.push("※ AI 추천 순위는 품질·판매 순위가 아닙니다.");

    await copyTextToClipboard(lines.join("\n"), el.btnCopySummary, "미션 요약 텍스트를 복사했습니다.");
  }

  /* ============================================================
     상세 근거 아코디언 & 탭 전환
     ============================================================ */

  function setEvidenceExpanded(expanded) {
    state.evidenceExpanded = Boolean(expanded);
    el.btnEvidenceToggle.setAttribute("aria-expanded", state.evidenceExpanded ? "true" : "false");
    el.evidencePanelBody.classList.toggle("hidden", !state.evidenceExpanded);
    el.evidenceToggleChevron.textContent = state.evidenceExpanded ? "▲" : "▼";
  }

  function switchEvidenceTab(tabKey, moveFocus) {
    state.activeEvidenceTab = tabKey;
    const buttons = el.evidenceTabs.querySelectorAll(".tab-btn");
    buttons.forEach(function (btn) {
      const isActive = btn.dataset.tab === tabKey;
      btn.classList.toggle("is-active", isActive);
      btn.setAttribute("aria-selected", isActive ? "true" : "false");
      btn.setAttribute("tabindex", isActive ? "0" : "-1");
      if (isActive && moveFocus && typeof btn.focus === "function") {
        btn.focus();
      }
    });

    const tabKeys = ["trend", "surfaces", "sources", "verdict"];
    for (const k of tabKeys) {
      const panel = document.getElementById("tab-panel-" + k);
      if (panel) panel.classList.toggle("hidden", k !== tabKey);
    }
  }

  function handleBrandInputTyping(slot) {
    const input = slot === "me" ? el.inputMe : el.inputRival;
    const currentText = input ? (input.value || "").trim() : "";
    if (state.selected[slot] && state.selected[slot].name !== currentText) {
      state.selected[slot] = null;
      renderSelected(slot);
      updateCategoryOptions();
    }
    updateActionButtons();
    if (state.searchTimers[slot]) {
      clearTimeout(state.searchTimers[slot]);
      state.searchTimers[slot] = null;
    }
    if (currentText.length >= 2) {
      state.searchTimers[slot] = setTimeout(function () {
        state.searchTimers[slot] = null;
        handleSearch(slot);
      }, 350);
    } else if (!currentText) {
      clearNode(slot === "me" ? el.resultsMe : el.resultsRival);
    }
  }

  /* ============================================================
     이벤트 바인딩 & 초기화 (URL 쿼리 자동 로드 포함)
     ============================================================ */

  function bindEvents() {
    el.btnSearchMe.addEventListener("click", function () { handleSearch("me"); });
    el.btnSearchRival.addEventListener("click", function () { handleSearch("rival"); });
    el.inputMe.addEventListener("input", function () { handleBrandInputTyping("me"); });
    el.inputRival.addEventListener("input", function () { handleBrandInputTyping("rival"); });
    el.inputMe.addEventListener("keydown", function (e) {
      if (e.key === "Enter") {
        e.preventDefault();
        handleSearch("me");
      }
    });
    el.inputRival.addEventListener("keydown", function (e) {
      if (e.key === "Enter") {
        e.preventDefault();
        handleSearch("rival");
      }
    });

    el.btnDiagnose.addEventListener("click", function () {
      const meTarget = getEffectiveInputTarget("me");
      const rivalTarget = getEffectiveInputTarget("rival");
      if (!meTarget || !rivalTarget) return;
      runDiagnosis(meTarget, rivalTarget, el.selectCategory.value || "", false);
    });

    el.btnSwap.addEventListener("click", function () {
      const prevMe = state.selected.me;
      const prevRival = state.selected.rival;
      const prevMeText = el.inputMe.value;
      const prevRivalText = el.inputRival.value;
      if (!getEffectiveInputTarget("me") || !getEffectiveInputTarget("rival")) return;
      state.selected.me = prevRival;
      state.selected.rival = prevMe;
      el.inputMe.value = prevRival ? prevRival.name || "" : prevRivalText;
      el.inputRival.value = prevMe ? prevMe.name || "" : prevMeText;
      renderSelected("me");
      renderSelected("rival");
      updateCategoryOptions();
      updateActionButtons();
      clearLlmOnPickerChange();
    });

    el.selectCategory.addEventListener("change", function () {
      clearLlmOnPickerChange();
    });

    el.btnDemoOmission.addEventListener("click", function () { runMockDemo(false); });
    el.btnDemoHealthy.addEventListener("click", function () { runMockDemo(true); });

    if (el.btnLlmAnalyze) {
      el.btnLlmAnalyze.addEventListener("click", runLlmAnalyze);
    }

    if (el.btnScrollCoach) {
      el.btnScrollCoach.addEventListener("click", function () {
        scrollToSection(el.aiCoachSection);
      });
    }

    el.btnScrollShare.addEventListener("click", function () {
      scrollToSection(el.shareCardSection);
    });
    el.btnCopyLinkTop.addEventListener("click", function () {
      copyBattleLink(el.btnCopyLinkTop);
    });

    el.btnMissionMore.addEventListener("click", function () {
      state.showAllMissions = !state.showAllMissions;
      if (state.lastReportPayload) renderMissionBoard(state.lastReportPayload);
    });

    el.shareMissionSelect.addEventListener("change", function () {
      state.shareMissionId = el.shareMissionSelect.value || "";
      if (state.lastReportPayload) syncShareCardSection(state.lastReportPayload);
    });

    el.btnDownloadPng.addEventListener("click", function () {
      if (!state.lastReportPayload) return;
      const missions = (state.lastReportPayload.diagnosis && state.lastReportPayload.diagnosis.missions) || [];
      const selected =
        missions.find(function (m) { return m.id === state.shareMissionId; }) || missions[0] || null;
      renderShareCardCanvasAndDownload(buildShareCardModel(state.lastReportPayload, selected), "download");
    });

    if (el.btnShareNative && typeof navigator.share === "function") {
      el.btnShareNative.classList.remove("hidden");
      el.btnShareNative.addEventListener("click", function () {
        if (!state.lastReportPayload) return;
        const missions = (state.lastReportPayload.diagnosis && state.lastReportPayload.diagnosis.missions) || [];
        const selected =
          missions.find(function (m) { return m.id === state.shareMissionId; }) || missions[0] || null;
        renderShareCardCanvasAndDownload(buildShareCardModel(state.lastReportPayload, selected), "share");
      });
    }

    // ClipboardItem 미지원 브라우저는 이미지 복사 버튼 숨김
    if (!(navigator.clipboard && navigator.clipboard.write && typeof window.ClipboardItem === "function")) {
      el.btnCopyImage.classList.add("hidden");
    } else {
      el.btnCopyImage.addEventListener("click", function () {
        if (!state.lastReportPayload) return;
        const missions = (state.lastReportPayload.diagnosis && state.lastReportPayload.diagnosis.missions) || [];
        const selected =
          missions.find(function (m) { return m.id === state.shareMissionId; }) || missions[0] || null;
        renderShareCardCanvasAndDownload(buildShareCardModel(state.lastReportPayload, selected), "copy");
      });
    }

    el.btnCopyLink.addEventListener("click", function () {
      copyBattleLink(el.btnCopyLink);
    });
    el.btnCopySummary.addEventListener("click", copySummary);

    el.btnEvidenceToggle.addEventListener("click", function () {
      setEvidenceExpanded(!state.evidenceExpanded);
    });

    el.evidenceTabs.addEventListener("click", function (e) {
      const btn = e.target.closest(".tab-btn");
      if (!btn || !btn.dataset.tab) return;
      switchEvidenceTab(btn.dataset.tab, false);
    });

    el.evidenceTabs.addEventListener("keydown", function (e) {
      const tabs = Array.from(el.evidenceTabs.querySelectorAll('.tab-btn[role="tab"]'));
      if (tabs.length === 0) return;
      const currentIdx = tabs.indexOf(document.activeElement);
      if (currentIdx === -1) return;
      let nextIdx = -1;
      if (e.key === "ArrowRight") {
        nextIdx = (currentIdx + 1) % tabs.length;
      } else if (e.key === "ArrowLeft") {
        nextIdx = (currentIdx - 1 + tabs.length) % tabs.length;
      } else if (e.key === "Home") {
        nextIdx = 0;
      } else if (e.key === "End") {
        nextIdx = tabs.length - 1;
      }
      if (nextIdx >= 0 && tabs[nextIdx] && tabs[nextIdx].dataset.tab) {
        e.preventDefault();
        switchEvidenceTab(tabs[nextIdx].dataset.tab, true);
      }
    });
  }

  async function init() {
    bindEvents();
    try {
      const status = await fetchJson("/api/status");
      state.examplePair = status.example_pair || null;
      state.liveExamplePairs = Array.isArray(status.live_example_pairs)
        ? status.live_example_pairs
        : null;
      updateModeBanner(status.mode, status.week_start, status.stale);
      updateLlmStatus(status.llm);
    } catch (err) {
      updateLlmStatus(null);
      showError(err.message);
    }

    // URL 딥링크 (?me=&rival=&category=) 자동 로드
    const qs = new URLSearchParams(window.location.search);
    const meParam = (qs.get("me") || "").trim();
    const rivalParam = (qs.get("rival") || "").trim();
    const catParam = (qs.get("category") || "").trim();
    const simParam = (qs.get("simulate_next") || "").trim().toLowerCase();
    const simFlag = state.mode === "mock" && (simParam === "1" || simParam === "true");
    if (meParam && rivalParam) {
      await runDiagnosis(meParam, rivalParam, catParam, simFlag);
    }
  }

  init();
})();
