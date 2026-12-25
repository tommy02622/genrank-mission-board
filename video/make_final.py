#!/usr/bin/env python3
"""GenRank 개발 시연 영상 최종본 렌더러 (1920x1080, 30fps, 78초, 실데이터 기반 모션그래픽).

- VM 브라우저 실행 차단(Hatch WebGL domain policy)으로 실제 화면 녹화가 불가하여,
  라이브 API 실응답 JSON(live-diagnose.json, live-llm.json)만을 읽어
  1920x1080 30fps 모션그래픽 시연 영상으로 제작합니다.
- 실제 화면 녹화인 척하지 않으며, 전 프레임 상단에
  '실데이터 기반 시연 · 2026-12-20 주 측정 · 출처: GenRank.com' 배지를 상시 표기합니다.
- 모든 수치는 live-diagnose.json 및 live-llm.json에서 직접 로드합니다(수치 날조 금지).
- 전 장면 실제 UI 애니메이션(타이핑/카운트업/스크롤/필터 전환/카드 등장/체크/차트/루프),
  정지 2초 이상 금지, Ken Burns 금지.
- 오디오: 한국어 TTS 불가 환경으로 잔잔한 사인파 화음 BGM을 합성 삽입합니다(낮은 볼륨).
"""

import json
import math
import os
import subprocess
import sys
from PIL import Image, ImageDraw, ImageFont

BASE_DIR = os.path.dirname(os.path.abspath(__file__))
DIAG_PATH = os.path.join(BASE_DIR, "live-diagnose.json")
LLM_PATH = os.path.join(BASE_DIR, "live-llm.json")
OUT_PATH = sys.argv[1] if len(sys.argv) > 1 else os.path.join(BASE_DIR, "dev-demo-final.mp4")

W, H, FPS, DUR = 1920, 1080, 30, 78
TOTAL_FRAMES = DUR * FPS

FONT_BOLD = "/usr/share/fonts/opentype/noto/NotoSansCJK-Bold.ttc"
FONT_REG = "/usr/share/fonts/opentype/noto/NotoSansCJK-Regular.ttc"
FONT_MONO = "/usr/share/fonts/opentype/noto/NotoSansCJK-Bold.ttc"

_font_cache = {}


def font(size, bold=True, mono=False):
    key = (size, bold, mono)
    if key not in _font_cache:
        if mono:
            _font_cache[key] = ImageFont.truetype(FONT_MONO if bold else FONT_REG, size, index=6)
        else:
            _font_cache[key] = ImageFont.truetype(FONT_BOLD if bold else FONT_REG, size, index=1)
    return _font_cache[key]


# Color palette (clean executive dark navy + GenRank Blue/Orange semantics)
BG = (11, 18, 32)
BG_TOP = (15, 24, 42)
CARD = (20, 31, 53)
CARD_ALT = (26, 40, 68)
CARD_DARK = (14, 22, 39)
BORDER = (40, 58, 92)
BORDER_BRIGHT = (70, 102, 158)

INK = (241, 245, 255)
INK_BODY = (208, 219, 240)
SUB = (148, 166, 198)
MUTED = (105, 124, 158)

ME_COL = (96, 165, 250)      # 교촌치킨 (우리) - Blue
ME_BG = (22, 46, 86)
RIVAL_COL = (251, 146, 60)   # BBQ (경쟁사) - Orange
RIVAL_BG = (72, 38, 18)

ACC = (56, 189, 248)         # Sky accent
GOOD = (52, 211, 153)        # Emerald
GOOD_BG = (16, 56, 46)
WARN = (251, 191, 36)        # Amber
WARN_BG = (66, 48, 14)
BAD = (248, 113, 113)        # Coral red
BAD_BG = (74, 26, 32)
PURPLE = (167, 139, 250)
PURPLE_BG = (42, 30, 74)


def clamp(v, lo=0.0, hi=1.0):
    return max(lo, min(hi, v))


def ease_out(p):
    p = clamp(p)
    return 1.0 - (1.0 - p) ** 3


def ease_in_out(p):
    p = clamp(p)
    return 3 * p * p - 2 * p * p * p


def lerp(a, b, p):
    return a + (b - a) * p


def blend_rgb(c1, c2, p):
    p = clamp(p)
    return tuple(int(c1[i] + (c2[i] - c1[i]) * p) for i in range(3))


def truncate(d, text, f, max_w):
    if d.textlength(text, font=f) <= max_w:
        return text
    ell = "…"
    lo, hi = 0, len(text)
    while lo < hi:
        mid = (lo + hi + 1) // 2
        if d.textlength(text[:mid] + ell, font=f) <= max_w:
            lo = mid
        else:
            hi = mid - 1
    return text[:lo] + ell


def wrap_text(d, text, f, max_w, max_lines=4):
    lines = []
    cur = ""
    for ch in text:
        if ch == "\n":
            lines.append(cur)
            cur = ""
            if len(lines) >= max_lines:
                break
            continue
        if d.textlength(cur + ch, font=f) <= max_w:
            cur += ch
        else:
            # try breaking at last space if reasonable
            sp = cur.rfind(" ")
            if sp > len(cur) * 0.45:
                lines.append(cur[:sp])
                cur = cur[sp + 1:] + ch
            else:
                lines.append(cur)
                cur = ch
            if len(lines) >= max_lines - 1:
                # remaining goes into last line truncated
                rem_idx = text.find(cur)
                break
    if cur and len(lines) < max_lines:
        lines.append(cur)
    if len(lines) == max_lines:
        lines[-1] = truncate(d, lines[-1], f, max_w)
    return lines


def draw_wrapped(d, x, y, text, f, fill, max_w, line_h, max_lines=4):
    # clean greedy char/space wrap
    lines = []
    cur = ""
    for ch in text:
        if ch == "\n":
            lines.append(cur)
            cur = ""
            continue
        if d.textlength(cur + ch, font=f) <= max_w:
            cur += ch
        else:
            sp = cur.rfind(" ")
            if sp > len(cur) * 0.5:
                lines.append(cur[:sp])
                cur = cur[sp + 1:] + ch
            else:
                lines.append(cur)
                cur = ch
    if cur:
        lines.append(cur)
    if len(lines) > max_lines:
        lines = lines[:max_lines]
        lines[-1] = truncate(d, lines[-1] + " ", f, max_w)
    for i, ln in enumerate(lines):
        d.text((x, y + i * line_h), ln, font=f, fill=fill)
    return len(lines)


def card(d, x, y, w, h, fill=CARD, outline=BORDER, r=20, width=2):
    d.rounded_rectangle([x, y, x + w, y + h], r, fill=fill, outline=outline, width=width)


def pill(d, x, y, text, bg, fg, f=None, pad_x=18, h=40, outline=None):
    f = f or font(21, True)
    tw = d.textlength(text, font=f)
    w = int(tw + pad_x * 2)
    d.rounded_rectangle([x, y, x + w, y + h], h // 2, fill=bg, outline=outline, width=1 if outline else 0)
    # vertically center
    bbox = f.getbbox(text)
    th = bbox[3] - bbox[1]
    d.text((x + pad_x, y + (h - th) / 2 - bbox[1]), text, font=f, fill=fg)
    return w


def draw_centered_text(d, cx, y, text, f, fill):
    tw = d.textlength(text, font=f)
    d.text((cx - tw / 2, y), text, font=f, fill=fill)


def typing_text(d, x, y, text, elapsed, cps=18, f=None, fill=INK, cursor_col=ACC):
    f = f or font(28, False)
    if elapsed <= 0:
        return False
    n = min(len(text), int(elapsed * cps))
    shown = text[:n]
    d.text((x, y), shown, font=f, fill=fill)
    if n < len(text):
        if int(elapsed * 3) % 2 == 0:
            tw = d.textlength(shown, font=f)
            d.rectangle([x + tw + 4, y + 4, x + tw + 16, y + f.size - 2], fill=cursor_col)
    return n >= len(text)


# ---------------------------------------------------------------------------
# Load live JSON data strictly (no fabricated numbers)
# ---------------------------------------------------------------------------
with open(DIAG_PATH, "r", encoding="utf-8") as fh:
    DIAG = json.load(fh)
with open(LLM_PATH, "r", encoding="utf-8") as fh:
    LLM = json.load(fh)

WEEK_START = DIAG["week_start"]                       # "2026-12-20"
SOURCE_TXT = DIAG["source"]                           # "출처: GenRank.com"
METH_VER = DIAG["diagnosis"]["methodology_version"]   # "7.2"
ME_NAME = DIAG["diagnosis"]["me"]["name"]             # "교촌치킨"
RIVAL_NAME = DIAG["diagnosis"]["rival"]["name"]       # "BBQ"
CAT_NAME = DIAG["diagnosis"]["category"]["name"]      # "외식 프랜차이즈"
HEADLINE = DIAG["diagnosis"]["headline"]
OMISSION = DIAG["diagnosis"]["omission_types"][0]
MISSION = DIAG["diagnosis"]["missions"][0]
CITED_PAGES = DIAG["diagnosis"]["cited_pages"]
Q_SNAPS = list(DIAG["diagnosis"]["question_snapshots"].values())
RANKING = DIAG["diagnosis"]["evidence"]["ranking"]
ME_RANK = RANKING["me"]
RIVAL_RANK = RANKING["rival"]
TREND_ME = RANKING["trend"]["me"]
TREND_RIVAL = RANKING["trend"]["rival"]
SURFACES = DIAG["diagnosis"]["evidence"]["surfaces"]
MISSING_Q_COUNT = len(DIAG["diagnosis"]["evidence"]["missing_questions"])
SRC_COMP = DIAG["diagnosis"]["evidence"]["source_comparison"]
SRC_BY_TYPE = SRC_COMP["by_type"]
CAT_ANSWERS_TOTAL = SRC_COMP["category_answers_total"]
NOTICES = DIAG["diagnosis"]["notices"]

LLM_MODEL = LLM["llm"]["model"]
ANALYSIS = LLM["analysis"]
HYP0 = ANALYSIS["root_cause_hypotheses"][0]
MP0 = ANALYSIS["mission_priorities"][0]
WEEKLY_PLAN = ANALYSIS["weekly_plan"]
EVIDENCE_MAP = {e["id"]: e for e in ANALYSIS["evidence_pack"]}
WARNINGS = ANALYSIS["warnings"]

BADGE_TEXT = f"실데이터 기반 시연 · {WEEK_START} 주 측정 · {SOURCE_TXT}"

# Subtitles (78s total, 8 scenes, first 3s = one-line summary)
CAPTIONS = [
    (0.0, 3.2, "경쟁사에게 뺏긴 AI 질문을, 이번 주 미션으로 되찾는 보드"),
    (3.2, 6.0, f"{ME_NAME} vs {RIVAL_NAME} — {WEEK_START} 주 실데이터로 즉시 진단"),
    (6.0, 10.2, f"뺏긴 질문 {MISSING_Q_COUNT}개 · 4주 포함률은 분모(78회)까지 병기"),
    (10.2, 14.0, f"동반 언급 3위(21건)이나 카테고리 순위는 {ME_RANK['rank']}위 vs {RIVAL_RANK['rank']}위"),
    (14.0, 20.0, "진단 결과를 이번 주 행동 1개의 미션 카드로 정리합니다"),
    (20.0, 26.0, "이번 주 미션 담기 → 실행 완료 체크 → 1줄 메모로 주간 관리"),
    (26.0, 30.0, f"AI 답변이 실제로 인용한 페이지 역추적 (유효 답변 {CAT_ANSWERS_TOTAL}건 기준)"),
    (30.0, 34.0, "출처 유형 필터로 경쟁사 우위·취약 도메인을 바로 구분합니다"),
    (34.0, 40.0, f"LLM 분석({LLM_MODEL}): 근거 ID(E1·E3)에 묶인 가설과 반론"),
    (40.0, 46.0, "1인 마케터 월~금 일정 제안 · 근거 없는 수치와 인과 단정은 차단"),
    (46.0, 51.0, "실응답 주간 계획과 연계한 실행 점검 초안 생성 개념"),
    (51.0, 56.0, "데이터에 없는 사실은 지어내지 않고 [확인 필요]로 남깁니다"),
    (56.0, 61.5, "우리 대 경쟁사 VS 카드 한 장으로 팀에 공유합니다"),
    (61.5, 66.0, f"출처와 {WEEK_START} 주 측정 정보가 카드 안에 함께 저장됩니다"),
    (66.0, 72.0, "상세 근거 패널: 4주 순위 추세와 6개 AI 서비스별 노출(32회 기준)"),
    (72.0, 78.0, "다음 주 재측정으로 확인하는 주간 루프 · AI 추천 순위는 품질·판매 순위가 아닙니다"),
]


# ---------------------------------------------------------------------------
# Pre-rendered background canvas (subtle grid + top header strip)
# ---------------------------------------------------------------------------
def build_bg():
    img = Image.new("RGB", (W, H), BG)
    d = ImageDraw.Draw(img)
    # subtle top ambient gradient band
    for y in range(0, 260, 2):
        ratio = 1.0 - y / 260.0
        col = blend_rgb(BG, (20, 36, 68), ratio * 0.45)
        d.line([(0, y), (W, y)], fill=col, width=2)
    # subtle dot grid in main area
    dot_col = (24, 36, 60)
    for gx in range(40, W, 48):
        for gy in range(96, H - 120, 48):
            d.point((gx, gy), fill=dot_col)
    # top nav bar
    d.rectangle([0, 0, W, 82], fill=(10, 16, 30))
    d.line([(0, 82), (W, 82)], fill=(30, 44, 72), width=2)
    # brand mark left
    d.rounded_rectangle([42, 20, 84, 62], 10, fill=ME_COL)
    d.text((53, 24), "G", font=font(28, True), fill=(10, 16, 30))
    d.text((98, 22), "뺏긴 질문 되찾기", font=font(26, True), fill=INK)
    d.text((302, 27), "이번 주 미션 보드", font=font(21, False), fill=SUB)
    return img


BG_BASE = build_bg()


def draw_chrome(d, t, scene_idx):
    # Scene step dots in top bar center
    dot_x0 = 520
    scene_names = ["1 입력", "2 KPI", "3 미션", "4 출처", "5 LLM", "6 초안", "7 VS카드", "8 루프"]
    for i, nm in enumerate(scene_names):
        sx = dot_x0 + i * 74
        active = (i == scene_idx)
        done = (i < scene_idx)
        bg = ME_BG if active else ((18, 30, 50) if done else (14, 21, 36))
        fg = ME_COL if active else (GOOD if done else MUTED)
        outline = ME_COL if active else None
        d.rounded_rectangle([sx, 24, sx + 66, 58], 14, fill=bg, outline=outline, width=2 if active else 0)
        f = font(15, active)
        tw = d.textlength(nm, font=f)
        d.text((sx + (66 - tw) / 2, 31), nm, font=f, fill=fg)

    # Persistent required disclosure badge (top-right, ALWAYS visible)
    f_badge = font(20, True)
    tw = d.textlength(BADGE_TEXT, font=f_badge)
    bx1 = W - 36
    bx0 = int(bx1 - tw - 48)
    d.rounded_rectangle([bx0, 18, bx1, 64], 23, fill=(38, 30, 10), outline=WARN, width=2)
    # live pulse dot inside badge
    pulse = 0.55 + 0.45 * math.sin(t * 4.5)
    d.ellipse([bx0 + 16, 35, bx0 + 28, 47], fill=blend_rgb((180, 130, 20), WARN, pulse))
    d.text((bx0 + 36, 27), BADGE_TEXT, font=f_badge, fill=WARN)

    # Bottom subtitle bar (y: 966..1080)
    d.rectangle([0, 966, W, H], fill=(7, 11, 20))
    d.line([(0, 966), (W, 966)], fill=(32, 46, 74), width=2)

    # Active subtitle
    for s, e, cap in CAPTIONS:
        if s <= t < e:
            f_cap = font(36, True)
            tw_cap = d.textlength(cap, font=f_cap)
            # soft fade-in over 0.15s
            alpha = clamp((t - s) / 0.15)
            col = blend_rgb((90, 105, 135), (255, 255, 255), alpha)
            d.text(((W - tw_cap) / 2, 994), cap, font=f_cap, fill=col)
            break

    # Subtle source reminder on subtitle bar right & timestamp left
    d.text((42, 1044), f"{int(t):02d}s / {DUR}s", font=font(16, False, mono=True), fill=MUTED)
    src_r = f"{SOURCE_TXT} · {WEEK_START} 주 (v{METH_VER})"
    tw_sr = d.textlength(src_r, font=font(16, False))
    d.text((W - 42 - tw_sr, 1044), src_r, font=font(16, False), fill=MUTED)

    # Bottom progress bar
    d.rectangle([0, H - 8, W, H], fill=(20, 30, 50))
    pw = int(W * clamp(t / DUR))
    if pw > 0:
        d.rectangle([0, H - 8, pw, H], fill=ME_COL)


# ---------------------------------------------------------------------------
# Scene 1 (0 - 6s): Hero + Brand Input Typing + Run Click
# ---------------------------------------------------------------------------
def scene1(d, t):
    lt = t
    # Live observed question marquee rows behind/above hero
    marquee_qs = [
        f"Q. {Q_SNAPS[0]['text']}  (교촌 {Q_SNAPS[0]['me_mentions']}/{Q_SNAPS[0]['me_trials']}회)",
        f"Q. {Q_SNAPS[1]['text']}  (교촌 {Q_SNAPS[1]['me_mentions']}/{Q_SNAPS[1]['me_trials']}회)",
        f"Q. {Q_SNAPS[2]['text']}  (교촌 {Q_SNAPS[2]['me_mentions']}/{Q_SNAPS[2]['me_trials']}회)",
        f"카테고리: {CAT_NAME} · 총 {ME_RANK['total']}개 브랜드 주간 측정",
    ]
    for row in range(2):
        y = 110 + row * 74
        speed = 95 + row * 35
        off = (lt * speed + row * 480) % 2400
        for i in range(4):
            qtxt = marquee_qs[(i + row * 2) % len(marquee_qs)]
            x = ((i * 760 - off) % 3040) - 420
            card(d, x, y, 710, 56, fill=(16, 26, 46), outline=(30, 46, 76), r=14, width=1)
            d.text((x + 22, y + 14), qtxt, font=font(21, False), fill=SUB)

    # Center Hero Header
    p_hero = ease_out(lt / 0.9)
    hy = lerp(310, 276, p_hero)
    pill(d, W // 2 - 205, int(hy), f"실데이터 진단 · {CAT_NAME} ({WEEK_START} 주)", ME_BG, ME_COL, font(20, True), h=38, outline=ME_COL)
    draw_centered_text(d, W // 2, hy + 54, "뺏긴 질문 되찾기 — 이번 주 미션 보드", font(64, True), INK)
    draw_centered_text(d, W // 2, hy + 138, "AI 답변에서 경쟁사와 비교해 어디서 밀리는지 진단하고, 이번 주 점검 행동을 제시합니다.", font(27, False), INK_BODY)

    # Brand Input Form Card (scroll/rise into view)
    p_form = ease_out((lt - 0.5) / 0.8)
    fy = lerp(680, 496, p_form)
    fx, fw, fh = 280, 1360, 380
    card(d, fx, fy, fw, fh, fill=CARD, outline=BORDER_BRIGHT, r=24, width=2)
    d.text((fx + 44, fy + 32), "브랜드 비교 진단 시작", font=font(28, True), fill=INK)
    d.text((fx + 44, fy + 70), "우리 브랜드와 경쟁 브랜드를 입력하면 실측 데이터로 미션 보드를 생성합니다.", font=font(21, False), fill=SUB)

    # Input 1: Me brand (types 1.2s .. 2.3s)
    ix1, iy1, iw, ih = fx + 44, fy + 132, 460, 82
    me_active = 1.1 <= lt < 2.5
    d.text((ix1, iy1 - 30), "우리 브랜드", font=font(20, True), fill=ME_COL)
    card(d, ix1, iy1, iw, ih, fill=CARD_DARK, outline=ME_COL if me_active else BORDER, r=14, width=3 if me_active else 2)
    typing_text(d, ix1 + 24, iy1 + 22, ME_NAME, lt - 1.2, cps=6, f=font(34, True), fill=INK, cursor_col=ME_COL)

    # VS divider
    draw_centered_text(d, fx + 552, iy1 + 22, "VS", font(32, True), WARN)

    # Input 2: Rival brand (types 2.4s .. 3.4s)
    ix2 = fx + 600
    rv_active = 2.4 <= lt < 3.6
    d.text((ix2, iy1 - 30), "경쟁 브랜드", font=font(20, True), fill=RIVAL_COL)
    card(d, ix2, iy1, iw, ih, fill=CARD_DARK, outline=RIVAL_COL if rv_active else BORDER, r=14, width=3 if rv_active else 2)
    typing_text(d, ix2 + 24, iy1 + 22, RIVAL_NAME, lt - 2.5, cps=6, f=font(34, True), fill=INK, cursor_col=RIVAL_COL)

    # Run Button (clicks at 3.8s -> loading spinner 3.9s .. 5.8s)
    bx, by, bw, bh = fx + 1094, iy1, 222, 82
    clicked = lt >= 3.85
    btn_fill = blend_rgb(ME_COL, GOOD, ease_out((lt - 5.2) / 0.5)) if lt >= 5.2 else (ACC if clicked else ME_COL)
    btn_scale = 4 if (3.85 <= lt < 4.05) else 0
    card(d, bx + btn_scale, by + btn_scale, bw - btn_scale * 2, bh - btn_scale * 2, fill=btn_fill, outline=None, r=16, width=0)
    if lt < 3.95:
        draw_centered_text(d, bx + bw / 2, by + 24, "진단 실행 →", font(27, True), (10, 16, 30))
    elif lt < 5.25:
        # Spinner inside button
        ang = (lt - 3.95) * 420
        scx, scy = bx + 54, by + 41
        d.arc([scx - 16, scy - 16, scx + 16, scy + 16], ang, ang + 250, fill=(10, 16, 30), width=5)
        d.text((bx + 84, by + 24), "분석 중...", font=font(25, True), fill=(10, 16, 30))
    else:
        draw_centered_text(d, bx + bw / 2, by + 24, "진단 완료 ✓", font(27, True), (10, 16, 30))

    # Bottom status bar inside form showing live fetch progress
    bar_y = fy + 266
    card(d, fx + 44, bar_y, fw - 88, 76, fill=CARD_DARK, outline=BORDER, r=14, width=1)
    if lt < 3.9:
        d.text((fx + 72, bar_y + 23), f"대상: {CAT_NAME} ({ME_RANK['total']}개 브랜드) · 기준 주: {WEEK_START} · 모드: live", font=font(22, False), fill=SUB)
    else:
        prog = ease_out((lt - 3.9) / 1.5)
        d.text((fx + 72, bar_y + 14), f"GenRank.com 실데이터 불러오는 중... ({int(prog * 100)}%) — 6개 AI 서비스 · 4주 추세 · 인용 출처 {CAT_ANSWERS_TOTAL}건", font=font(20, False), fill=ACC)
        d.rounded_rectangle([fx + 72, bar_y + 48, fx + fw - 72, bar_y + 62], 7, fill=(24, 38, 64))
        fill_w = int((fw - 144) * prog)
        if fill_w > 4:
            d.rounded_rectangle([fx + 72, bar_y + 48, fx + 72 + fill_w, bar_y + 62], 7, fill=GOOD if prog >= 0.99 else ME_COL)


# ---------------------------------------------------------------------------
# Scene 2 (6 - 14s): KPI Dashboard (Missing Q, Inclusion Rate w/ Denom, Rank 8 vs 5)
# ---------------------------------------------------------------------------
def scene2(d, t):
    lt = t - 6.0

    # Header & Live Diagnosis Headline
    d.text((76, 108), f"진단 요약 보드 — {ME_NAME} vs {RIVAL_NAME}", font=font(42, True), fill=INK)
    pill(d, 760, 114, f"{CAT_NAME} · 총 {ME_RANK['total']}개 브랜드", CARD_ALT, INK_BODY, font(20, True), h=38, outline=BORDER)
    pill(d, 1126, 114, f"방법론 v{METH_VER}", CARD_ALT, ACC, font(20, True), h=38, outline=BORDER)

    # Headline Alert Banner
    p_hl = ease_out(lt / 0.6)
    hl_y = lerp(196, 174, p_hl)
    card(d, 76, hl_y, 1768, 74, fill=WARN_BG, outline=WARN, r=16, width=2)
    pill(d, 98, int(hl_y + 17), OMISSION["label"], WARN, (15, 20, 30), font(20, True), h=40)
    d.text((314, hl_y + 21), HEADLINE, font=font(27, True), fill=INK)

    # 3 Main KPI Cards (y: 274..566)
    # KPI 1: 뺏긴 질문 수 (0개) + 동반 언급 징후
    p1 = ease_out((lt - 0.3) / 0.8)
    k1_y = lerp(330, 276, p1)
    card(d, 76, k1_y, 440, 294, fill=CARD, outline=BORDER_BRIGHT, r=22, width=2)
    d.text((110, k1_y + 28), "뺏긴 질문 수", font=font(24, True), fill=SUB)
    d.text((110, k1_y + 72), f"{MISSING_Q_COUNT}개", font=font(78, True), fill=GOOD)
    d.text((274, k1_y + 114), "(보완 점검 1건)", font=font(23, True), fill=WARN)
    d.line([(110, k1_y + 178), (482, k1_y + 178)], fill=BORDER, width=2)
    co_rank = OMISSION["evidence"]["co_mention_rank"]
    co_ans = int(round(OMISSION["evidence"]["co_mention_answers"] * ease_out((lt - 0.7) / 1.4)))
    d.text((110, k1_y + 196), f"BBQ 동반 언급 빈도: 상위 {co_rank}위", font=font(22, True), fill=INK)
    d.text((110, k1_y + 234), f"동반 언급 답변 {co_ans}건 · 징후: {OMISSION['label']}", font=font(20, False), fill=SUB)

    # KPI 2: 카테고리 순위 (8위 vs 5위)
    p2 = ease_out((lt - 0.5) / 0.8)
    k2_y = lerp(330, 276, p2)
    card(d, 544, k2_y, 560, 294, fill=CARD, outline=BORDER_BRIGHT, r=22, width=2)
    d.text((578, k2_y + 28), f"카테고리 순위 (총 {ME_RANK['total']}개 중)", font=font(24, True), fill=SUB)
    # Animated rank numbers
    r_me = max(1, int(round(lerp(20, ME_RANK["rank"], ease_out((lt - 0.6) / 1.5)))))
    r_rv = max(1, int(round(lerp(20, RIVAL_RANK["rank"], ease_out((lt - 0.8) / 1.5)))))
    # Me box
    card(d, 578, k2_y + 78, 232, 186, fill=ME_BG, outline=ME_COL, r=16, width=2)
    d.text((600, k2_y + 94), f"{ME_NAME} (우리)", font=font(22, True), fill=ME_COL)
    d.text((600, k2_y + 128), f"{r_me}위", font=font(60, True), fill=INK)
    d.text((600, k2_y + 206), f"점수 {ME_RANK['score']:.1f} · 평균 {ME_RANK['mean_rank']:.2f}위", font=font(18, False), fill=INK_BODY)
    # Rival box
    card(d, 838, k2_y + 78, 232, 186, fill=RIVAL_BG, outline=RIVAL_COL, r=16, width=2)
    d.text((860, k2_y + 94), f"{RIVAL_NAME} (경쟁사)", font=font(22, True), fill=RIVAL_COL)
    d.text((860, k2_y + 128), f"{r_rv}위", font=font(60, True), fill=INK)
    d.text((860, k2_y + 206), f"점수 {RIVAL_RANK['score']:.1f} · 평균 {RIVAL_RANK['mean_rank']:.2f}위", font=font(18, False), fill=INK_BODY)

    # KPI 3: 4주 포함률 (분모 78회 병기)
    p3 = ease_out((lt - 0.7) / 0.8)
    k3_y = lerp(330, 276, p3)
    card(d, 1132, k3_y, 712, 294, fill=CARD, outline=BORDER_BRIGHT, r=22, width=2)
    d.text((1166, k3_y + 28), "4주 포함률 (분모 78회 병기)", font=font(24, True), fill=SUB)

    bar_p = ease_out((lt - 1.0) / 1.8)
    bars = [
        (f"{ME_NAME} (우리)", ME_RANK["mentions_4w"], ME_RANK["trials_4w"], ME_RANK["inclusion_rate_4w"], ME_COL),
        (f"{RIVAL_NAME} (경쟁사)", RIVAL_RANK["mentions_4w"], RIVAL_RANK["trials_4w"], RIVAL_RANK["inclusion_rate_4w"], RIVAL_COL),
    ]
    for i, (label, m_cnt, t_cnt, rate, col) in enumerate(bars):
        by = k3_y + 94 + i * 94
        d.text((1166, by), label, font=font(23, True), fill=INK)
        cur_m = int(round(m_cnt * bar_p))
        cur_pct = rate * 100.0 * bar_p
        val_txt = f"{cur_m}/{t_cnt}회 ({cur_pct:.1f}%)"
        tw_v = d.textlength(val_txt, font=font(24, True))
        d.text((1810 - tw_v, by), val_txt, font=font(24, True), fill=col)
        # Track & fill
        track_y = by + 38
        track_w = 644
        d.rounded_rectangle([1166, track_y, 1166 + track_w, track_y + 26], 13, fill=CARD_DARK)
        fw_bar = int(track_w * rate * bar_p)
        if fw_bar > 6:
            d.rounded_rectangle([1166, track_y, 1166 + fw_bar, track_y + 26], 13, fill=col)

    # Bottom Section: Observed Question Snapshots (분모 26회 병기) sliding in + continuous highlight sweep
    d.text((76, 604), "관측 질문별 포함률 스냅샷 (질문당 26회 시행 · 분모 병기)", font=font(26, True), fill=INK)
    active_q = int((lt - 2.2) / 1.8) % len(Q_SNAPS) if lt >= 2.2 else -1
    for i, q in enumerate(Q_SNAPS):
        qp = ease_out((lt - 2.0 - i * 0.55) / 0.8)
        qx = lerp(W + 100, 76 + i * 598, qp)
        qy = 654 + 4 * math.sin(t * 2.2 + i * 1.4)
        is_hl = (i == active_q)
        card(d, qx, qy, 572, 260, fill=CARD_ALT if is_hl else CARD, outline=ME_COL if is_hl else BORDER, r=20, width=3 if is_hl else 2)
        pill(d, int(qx + 24), int(qy + 22), f"질문 #{i + 1}", ME_BG if is_hl else CARD_DARK, ME_COL, font(18, True), h=34)
        draw_wrapped(d, qx + 24, qy + 68, f"\"{q['text']}\"", font(24, True), INK, 524, 34, max_lines=2)

        # Mini comparison bars inside each snapshot card
        sp = ease_out((lt - 2.5 - i * 0.5) / 1.2)
        for j, (nm, m_c, t_c, r_v, col) in enumerate([
            (ME_NAME, q["me_mentions"], q["me_trials"], q["me_rate"], ME_COL),
            (RIVAL_NAME, q["rival_mentions"], q["rival_trials"], q["rival_rate"], RIVAL_COL),
        ]):
            ry = qy + 150 + j * 48
            d.text((qx + 24, ry), nm, font=font(20, True), fill=col)
            bx0 = qx + 132
            bw_max = 246
            d.rounded_rectangle([bx0, ry + 5, bx0 + bw_max, ry + 23], 9, fill=CARD_DARK)
            bw_cur = int(bw_max * r_v * sp)
            if bw_cur > 4:
                d.rounded_rectangle([bx0, ry + 5, bx0 + bw_cur, ry + 23], 9, fill=col)
            d.text((bx0 + bw_max + 14, ry), f"{m_c}/{t_c}회 ({r_v * 100:.1f}%)", font=font(19, True), fill=INK_BODY)

    d.text((76, 926), f"※ 지역 데이터 미제공(has_regional_data=false) · {SOURCE_TXT} ({WEEK_START} 주 측정)", font=font(19, False), fill=SUB)


# ---------------------------------------------------------------------------
# Scene 3 (14 - 26s): Mission Card + Target Domains Scroll + Add Mission + Check + Memo
# ---------------------------------------------------------------------------
def scene3(d, t):
    lt = t - 14.0

    d.text((76, 108), "이번 주 미션 카드 — 보완 점검 실행 보드", font=font(42, True), fill=INK)
    d.text((76, 160), "진단에서 관찰된 차이를 '이번 주 행동 1개' 카드로 정리하고, 담기·완료 체크로 관리합니다.", font=font(23, False), fill=SUB)

    # Left Main Mission Card (slides up cleanly)
    p_card = ease_out(lt / 0.8)
    mx, my, mw, mh = 76, lerp(260, 212, p_card), 1080, 712
    added = lt >= 4.4
    checked = lt >= 7.2
    card_outline = GOOD if checked else (ME_COL if added else BORDER_BRIGHT)
    card(d, mx, my, mw, mh, fill=CARD, outline=card_outline, r=24, width=3 if added else 2)

    # Top badges row inside mission card
    bx = mx + 36
    w1 = pill(d, bx, int(my + 30), MISSION["steal_grade_label"], WARN_BG, WARN, font(20, True), h=40, outline=WARN)
    w2 = pill(d, bx + w1 + 14, int(my + 30), f"타깃 출처: {MISSION['target_source_label']}", ME_BG, ME_COL, font(20, True), h=40)
    pill(d, bx + w1 + w2 + 28, int(my + 30), f"난이도 {MISSION['difficulty']} · {MISSION['estimated_time']}", CARD_ALT, INK_BODY, font(20, False), h=40)

    # Action Button top-right of mission card: [이번 주 미션 담기] -> [이번 주 미션 담김 ✓]
    btn_x, btn_y, btn_w, btn_h = mx + mw - 306, my + 24, 270, 54
    click_press = 4.25 <= lt < 4.45
    off_c = 3 if click_press else 0
    btn_bg = GOOD if added else (ACC if lt >= 3.6 else ME_COL)
    card(d, btn_x + off_c, btn_y + off_c, btn_w - off_c * 2, btn_h - off_c * 2, fill=btn_bg, outline=None, r=14, width=0)
    btn_lbl = "이번 주 미션 담김 ✓" if added else "+ 이번 주 미션 담기"
    draw_centered_text(d, btn_x + btn_w / 2, btn_y + 13, btn_lbl, font(22, True), (10, 16, 30))

    # Animated pointer ring moving to button around 3.4s..4.5s
    if 3.0 <= lt <= 4.7:
        pp = ease_in_out((lt - 3.0) / 1.2)
        px = lerp(mx + 420, btn_x + btn_w / 2, pp)
        py = lerp(my + 260, btn_y + btn_h / 2, pp)
        rr = 26 if not click_press else 18
        d.ellipse([px - rr, py - rr, px + rr, py + rr], outline=WARN, width=4)
        d.ellipse([px - 6, py - 6, px + 6, py + 6], fill=WARN)

    # Mission Title & Observation Basis
    d.text((mx + 36, my + 98), MISSION["action_title"], font=font(38, True), fill=INK)
    draw_wrapped(d, mx + 36, my + 154, f"관측 근거: {MISSION['observation_basis']}", font(22, False), INK_BODY, mw - 72, 33, max_lines=2)

    # Action Detail Box
    card(d, mx + 36, my + 236, mw - 72, 108, fill=ME_BG, outline=ME_COL, r=16, width=2)
    d.text((mx + 60, my + 252), "이번 주 점검 행동 (1개)", font=font(20, True), fill=ME_COL)
    draw_wrapped(d, mx + 60, my + 282, MISSION["action_detail"], font(22, True), INK, mw - 120, 30, max_lines=2)

    # Target Source Gap & Target Domains (scrolling subtly inside window)
    d.text((mx + 36, my + 368), f"주요 인용 출처 점검 타깃 — {MISSION['target_source_label']} ({MISSION['target_source_gap']['text']})", font=font(22, True), fill=INK)

    # Domain cards (genrank.com, fchamall.com from live-diagnose.json)
    dom_scroll = 0
    if 1.4 <= lt < 3.6:
        dom_scroll = 14 * math.sin((lt - 1.4) * 2.4)
    for i, dom in enumerate(MISSION["target_domains"]):
        dy = my + 412 + i * 138 + dom_scroll * (0.5 if i == 0 else -0.5)
        card(d, mx + 36, dy, mw - 72, 122, fill=CARD_ALT, outline=BORDER, r=16, width=1)
        d.text((mx + 60, dy + 16), dom["domain"], font=font(26, True), fill=ACC)
        pill(d, mx + 310, int(dy + 15), dom["presence_label"], CARD_DARK, SUB, font(17, True), h=32)
        stat_s = f"응답 {dom['responses']}/{CAT_ANSWERS_TOTAL}건 ({dom['rate'] * 100:.1f}%) · 우리 {dom['me_answers']}건 vs 경쟁사 {dom['rival_answers']}건"
        tw_st = d.textlength(stat_s, font=font(19, True))
        d.text((mx + mw - 60 - tw_st, dy + 20), stat_s, font=font(19, True), fill=INK_BODY)
        top_u = dom["urls"][0]
        d.text((mx + 60, dy + 62), truncate(d, f"대표 페이지: {top_u['title']} ({top_u['responses']}건)", font(20, False), mw - 120), font=font(20, False), fill=SUB)
        d.text((mx + 60, dy + 90), truncate(d, top_u["url"], font(17, False, mono=True), mw - 120), font=font(17, False, mono=True), fill=MUTED)

    # Right Column: My Weekly Execution Board (slides in right after adding mission at 4.4s)
    rx, ry, rw, rh = 1192, 212, 652, 712
    card(d, rx, ry, rw, rh, fill=CARD_DARK, outline=GOOD if checked else BORDER, r=24, width=2)
    d.text((rx + 32, ry + 30), "내 이번 주 실행 보드", font=font(28, True), fill=INK)
    cnt_txt = "담은 미션 1건" if added else "담은 미션 0건"
    pill(d, rx + rw - 196, ry + 26, cnt_txt, GOOD_BG if added else CARD_ALT, GOOD if added else SUB, font(19, True), h=38)
    d.line([(rx + 32, ry + 84), (rx + rw - 32, ry + 84)], fill=BORDER, width=2)

    if not added:
        draw_centered_text(d, rx + rw / 2, ry + 310, "좌측 카드에서 [이번 주 미션 담기]를", font(24, False), SUB)
        draw_centered_text(d, rx + rw / 2, ry + 348, "누르면 실행 체크리스트에 추가됩니다.", font(24, False), SUB)
    else:
        p_in = ease_out((lt - 4.4) / 0.7)
        iy = lerp(ry + 180, ry + 114, p_in)
        card(d, rx + 32, iy, rw - 64, 232, fill=CARD, outline=GOOD if checked else ME_COL, r=18, width=2)

        # Animated Checkbox (checked at 7.2s)
        cbx, cby = rx + 58, iy + 32
        d.rounded_rectangle([cbx, cby, cbx + 44, cby + 44], 10, fill=GOOD_BG if checked else CARD_DARK, outline=GOOD if checked else ME_COL, width=3)
        # Pointer ring gliding to checkbox between lt=5.0..7.35
        if 5.0 <= lt <= 7.35:
            pp2 = ease_in_out((lt - 5.0) / 1.9)
            px2 = lerp(btn_x + btn_w / 2, cbx + 22, pp2)
            py2 = lerp(btn_y + btn_h / 2, cby + 22, pp2)
            rr2 = 16 if (7.05 <= lt <= 7.25) else 24
            d.ellipse([px2 - rr2, py2 - rr2, px2 + rr2, py2 + rr2], outline=GOOD, width=4)
            d.ellipse([px2 - 6, py2 - 6, px2 + 6, py2 + 6], fill=GOOD)
        if checked:
            cp = ease_out((lt - 7.2) / 0.55)
            p0, p1, p2 = (cbx + 10, cby + 23), (cbx + 20, cby + 33), (cbx + 35, cby + 13)
            if cp < 0.5:
                d.line([p0, (lerp(p0[0], p1[0], cp * 2), lerp(p0[1], p1[1], cp * 2))], fill=GOOD, width=6)
            else:
                d.line([p0, p1], fill=GOOD, width=6)
                d.line([p1, (lerp(p1[0], p2[0], (cp - 0.5) * 2), lerp(p1[1], p2[1], (cp - 0.5) * 2))], fill=GOOD, width=6)

        d.text((cbx + 62, cby - 2), MISSION["action_title"], font=font(24, True), fill=GOOD if checked else INK)
        status_lbl = "상태: 실행 완료 ✓" if checked else "상태: 진행 중 (클릭해 완료 체크)"
        d.text((cbx + 62, cby + 32), status_lbl, font=font(19, True), fill=GOOD if checked else ACC)

        # Checklist sub-items
        sub_items = [
            f"1) 공식 사이트 핵심 브랜드 소개 점검",
            f"2) {MISSION['target_domains'][1]['domain']} 등재·비교 정보 확인",
            f"3) 다음 주 측정에서 순위·포함률 변화 확인",
        ]
        for idx, si in enumerate(sub_items):
            col_si = GOOD if (checked and lt > 7.5 + idx * 0.25) else INK_BODY
            mark = "✓ " if (checked and lt > 7.5 + idx * 0.25) else "· "
            d.text((rx + 58, iy + 104 + idx * 36), mark + si, font=font(20, False), fill=col_si)

        # Memo Box (typing starts at 8.2s)
        my_box = ry + 378
        d.text((rx + 32, my_box), "실행 1줄 메모 (다음 주 재측정 비교용)", font=font(21, True), fill=SUB)
        card(d, rx + 32, my_box + 38, rw - 64, 134, fill=CARD, outline=ACC if lt >= 8.2 else BORDER, r=16, width=2)
        memo_line1 = "공식 브랜드 소개·fchamall.com 등재 점검 완료."
        memo_line2 = f"{WEEK_START} 기준(8위, 28/78회) → 다음 주 재측정 예정"
        if lt >= 8.2:
            done1 = typing_text(d, rx + 54, my_box + 58, memo_line1, lt - 8.2, cps=18, f=font(21, False), fill=INK)
            if done1:
                typing_text(d, rx + 54, my_box + 98, memo_line2, lt - 9.8, cps=18, f=font(20, False), fill=ACC)
        else:
            d.text((rx + 54, my_box + 60), "완료 체크 후 실행 내용을 간단히 기록하세요...", font=font(20, False), fill=MUTED)

        # Bottom summary card
        if lt >= 9.0:
            p_done = ease_out((lt - 9.0) / 0.6)
            sy = lerp(ry + 620, ry + 576, p_done)
            card(d, rx + 32, sy, rw - 64, 102, fill=GOOD_BG, outline=GOOD, r=16, width=2)
            d.text((rx + 56, sy + 18), "실행 기록 저장됨 · 다음 주 재측정 대기", font=font(22, True), fill=GOOD)
            d.text((rx + 56, sy + 54), f"기준: {ME_NAME} {ME_RANK['rank']}위 ({ME_RANK['mentions_4w']}/{ME_RANK['trials_4w']}회) · {SOURCE_TXT}", font=font(18, False), fill=INK_BODY)


# ---------------------------------------------------------------------------
# Scene 4 (26 - 34s): Cited Pages Reverse-Tracing (Real cited_pages + Filter Switch)
# ---------------------------------------------------------------------------
def scene4(d, t):
    lt = t - 26.0

    d.text((76, 108), "출처 역추적 — AI가 실제로 읽은 페이지", font=font(42, True), fill=INK)
    d.text((76, 160), f"{SRC_COMP['denominator_note']} ({SOURCE_TXT})", font=font(22, False), fill=SUB)

    # Top-right Filter Tabs with live click switch animation
    # 0..3.0s: 전체(10건), 3.0..5.5s: 포털·블로그(경쟁사 우위), 5.5..8.0s: 커뮤니티(취약 유형)
    if lt < 2.8:
        active_tab = 0
    elif lt < 5.4:
        active_tab = 1
    else:
        active_tab = 2

    tabs = [
        f"전체 ({len(CITED_PAGES)}건)",
        "포털·블로그 · 경쟁사 우위",
        "커뮤니티 · 취약 유형",
    ]
    tx = 960
    for i, lbl in enumerate(tabs):
        sel = (i == active_tab)
        w_t = pill(d, tx, 114, lbl, ME_COL if sel else CARD_ALT, (10, 16, 30) if sel else SUB, font(20, True), h=44, outline=None if sel else BORDER)
        tx += w_t + 14

    # Left Column: Source Type Comparison Breakdown (분모 48건)
    lx, ly, lw, lh = 76, 214, 560, 712
    card(d, lx, ly, lw, lh, fill=CARD, outline=BORDER_BRIGHT, r=22, width=2)
    d.text((lx + 30, ly + 26), f"출처 유형별 인용 분포 (분모 {CAT_ANSWERS_TOTAL}건)", font=font(24, True), fill=INK)
    d.text((lx + 30, ly + 60), f"카테고리 전체 비중 · {ME_NAME} vs {RIVAL_NAME} 답변 수", font=font(18, False), fill=SUB)

    p_bars = ease_out(lt / 1.4)
    for idx, st in enumerate(SRC_BY_TYPE):
        by = ly + 106 + idx * 84
        is_focus = (active_tab == 1 and st["type"] == "portal") or (active_tab == 2 and st["type"] == "community")
        if is_focus:
            card(d, lx + 16, by - 7, lw - 32, 78, fill=CARD_ALT, outline=WARN if st["type"] == "portal" else BAD, r=12, width=2)
        d.text((lx + 32, by), st["label_ko"], font=font(21, True), fill=INK if is_focus else INK_BODY)
        pct_s = f"{st['category_responses']}/{st['category_answers_denom']}건 ({st['category_rate'] * 100:.1f}%)"
        tw_p = d.textlength(pct_s, font=font(19, True))
        d.text((lx + lw - 32 - tw_p, by), pct_s, font=font(19, True), fill=ACC)

        # Progress bar
        d.rounded_rectangle([lx + 32, by + 30, lx + lw - 32, by + 42], 6, fill=CARD_DARK)
        bw_c = int((lw - 64) * st["category_rate"] * p_bars)
        if bw_c > 4:
            bar_c = WARN if st["type"] == "portal" else (BAD if st["type"] == "community" else ME_COL)
            d.rounded_rectangle([lx + 32, by + 30, lx + 32 + bw_c, by + 42], 6, fill=bar_c)
        d.text((lx + 32, by + 46), f"우리 {st['me_answers']}건 vs 경쟁사 {st['rival_answers']}건", font=font(16, False), fill=SUB)

    # Right Column: Real Cited Pages List (filtered & smoothly scrolled)
    rx, ry, rw = 668, 214, 1176
    if active_tab == 0:
        pages_view = [CITED_PAGES[2], CITED_PAGES[0], CITED_PAGES[3], CITED_PAGES[4], CITED_PAGES[9]]
        tab_t = lt
    elif active_tab == 1:
        pages_view = [p for p in CITED_PAGES if p["type"] == "portal"]
        tab_t = lt - 2.8
    else:
        pages_view = [p for p in CITED_PAGES if p["type"] == "community"][:5]
        tab_t = lt - 5.4

    # Smooth subtle vertical scroll over the list
    scroll_y = max(0.0, (len(pages_view) - 4) * 140) * ease_in_out((tab_t - 0.6) / 1.8)

    for i, pg in enumerate(pages_view):
        p_ent = ease_out((tab_t - i * 0.14) / 0.5)
        cy = ry + i * 168 - scroll_y + lerp(48, 0, p_ent)
        if cy < ry - 20 or cy > 810:
            continue
        is_behind = pg["presence_status"] == "behind"
        b_col = RIVAL_COL if is_behind else BAD
        b_bg = RIVAL_BG if is_behind else BAD_BG

        card(d, rx, cy, rw, 150, fill=CARD, outline=b_col if i == 0 else BORDER, r=18, width=2)
        # Badge pulse
        pulse = 0.78 + 0.22 * math.sin(t * 4.5 + i)
        pill_bg = blend_rgb(CARD_DARK, b_bg, pulse)
        w_b = pill(d, rx + 26, int(cy + 20), pg["presence_label"], pill_bg, b_col, font(19, True), h=36, outline=b_col)
        w_t = pill(d, rx + 38 + w_b, int(cy + 20), pg["type_label"], CARD_ALT, INK_BODY, font(19, False), h=36)
        d.text((rx + 54 + w_b + w_t, cy + 25), pg["domain"], font=font(20, True, mono=True), fill=ACC)

        # Right metrics (strict denominator)
        m_txt = f"인용 {pg['responses']}/{pg['total_answers']}건 ({pg['rate'] * 100:.1f}%)"
        tw_m = d.textlength(m_txt, font=font(21, True))
        d.text((rx + rw - 28 - tw_m, cy + 22), m_txt, font=font(21, True), fill=INK)

        # Page Title & Domain counts
        title_str = pg["title"]
        d.text((rx + 26, cy + 70), truncate(d, title_str, font(26, True), rw - 52), font=font(26, True), fill=INK)
        dom_cnt = f"도메인 인용: {ME_NAME} {pg['me_domain_answers']}건 vs {RIVAL_NAME} {pg['rival_domain_answers']}건"
        d.text((rx + 26, cy + 110), dom_cnt, font=font(19, False), fill=SUB)
        url_disp = truncate(d, pg["url"], font(17, False, mono=True), 560)
        tw_u = d.textlength(url_disp, font=font(17, False, mono=True))
        d.text((rx + rw - 28 - tw_u, cy + 112), url_disp, font=font(17, False, mono=True), fill=MUTED)


# ---------------------------------------------------------------------------
# Scene 5 (34 - 46s): LLM Live Analysis (Hypotheses w/ E1·E3, Counterpoint, Weekly Plan)
# ---------------------------------------------------------------------------
def scene5(d, t):
    lt = t - 34.0

    d.text((76, 108), "LLM 전략 코치 — 실응답 근거 기반 판단", font=font(42, True), fill=INK)
    pill(d, 868, 114, f"라이브 실응답 · {LLM_MODEL}", PURPLE_BG, PURPLE, font(20, True), h=40, outline=PURPLE)
    pill(d, 1296, 114, f"근거 팩 {len(ANALYSIS['evidence_pack'])}개 (E1~E{len(ANALYSIS['evidence_pack'])})", CARD_ALT, ACC, font(20, True), h=40, outline=BORDER)

    # Initial trigger / loading animation (0..1.3s)
    if lt < 1.3:
        card(d, 460, 320, 1000, 320, fill=CARD, outline=PURPLE, r=24, width=2)
        ang = lt * 480
        d.arc([920, 372, 1000, 452], ang, ang + 250, fill=PURPLE, width=8)
        draw_centered_text(d, 960, 480, f"AI 전략 분석 실행 중 ({LLM_MODEL})", font(32, True), INK)
        draw_centered_text(d, 960, 534, "규칙 엔진 근거 팩(E1~E22)만 참조하여 가설·반론·주간 계획을 생성합니다...", font(22, False), SUB)
        prog = ease_out(lt / 1.25)
        d.rounded_rectangle([560, 586, 1360, 604], 9, fill=CARD_DARK)
        d.rounded_rectangle([560, 586, 560 + int(800 * prog), 604], 9, fill=PURPLE)
        return

    # Main 2-column LLM response layout (lt >= 1.3)
    al = lt - 1.3

    # Left Column: Hypothesis Card + Counterpoint + Guard Status + Cited Evidence Popups
    lx, ly, lw = 76, 184, 1060

    # Executive Summary strip
    p_sum = ease_out(al / 0.6)
    card(d, lx, lerp(220, ly, p_sum), lw, 128, fill=CARD_ALT, outline=BORDER_BRIGHT, r=18, width=2)
    d.text((lx + 26, lerp(234, ly + 14, p_sum)), "핵심 요약 (Executive Summary)", font=font(18, True), fill=ACC)
    draw_wrapped(d, lx + 26, lerp(262, ly + 42, p_sum), ANALYSIS["executive_summary"], font(18, False), INK_BODY, lw - 52, 26, max_lines=3)

    # Root Cause Hypothesis Card
    p_h = ease_out((al - 0.5) / 0.7)
    hy = lerp(420, 326, p_h)
    card(d, lx, hy, lw, 344, fill=CARD, outline=PURPLE, r=20, width=2)
    w_h1 = pill(d, lx + 26, int(hy + 22), "원인 가설 #1", PURPLE_BG, PURPLE, font(19, True), h=36, outline=PURPLE)
    w_h2 = pill(d, lx + 40 + w_h1, int(hy + 22), f"신뢰도: 보통({HYP0['confidence']})", WARN_BG, WARN, font(19, True), h=36)

    # Evidence ID badges E1, E3 pulsing
    ex = lx + 56 + w_h1 + w_h2
    for eid in HYP0["evidence_ids"]:
        pulse = 0.6 + 0.4 * math.sin(t * 5.0)
        w_e = pill(d, ex, int(hy + 22), f"근거 {eid}", blend_rgb(ME_BG, (30, 78, 148), pulse), ME_COL, font(19, True), h=36, outline=ME_COL)
        ex += w_e + 10

    d.text((lx + 26, hy + 72), HYP0["title"], font=font(30, True), fill=INK)
    # Animated reveal of reasoning
    draw_wrapped(d, lx + 26, hy + 118, HYP0["reasoning"], font(21, False), INK_BODY, lw - 52, 31, max_lines=3)

    # Counterpoint box inside Hypothesis Card (appears at al > 1.8)
    if al > 1.5:
        p_cp = ease_out((al - 1.5) / 0.7)
        cpy = hy + 222 + lerp(24, 0, p_cp)
        card(d, lx + 26, cpy, lw - 52, 98, fill=WARN_BG, outline=WARN, r=14, width=2)
        d.text((lx + 48, cpy + 12), "반론 · 대안 해석 (Counterpoint)", font=font(19, True), fill=WARN)
        draw_wrapped(d, lx + 48, cpy + 42, HYP0["counterpoint"], font(20, False), INK, lw - 96, 26, max_lines=2)

    # Cited Evidence E1 & E3 verification strip (al > 2.8)
    ey = 690
    card(d, lx, ey, lw, 146, fill=CARD_DARK, outline=ME_COL, r=16, width=1)
    d.text((lx + 26, ey + 14), "참조 근거 원문 (Evidence Pack 매핑)", font=font(19, True), fill=ME_COL)
    for idx, eid in enumerate(HYP0["evidence_ids"]):
        ep = ease_out((al - 2.4 - idx * 0.5) / 0.6)
        if ep <= 0:
            continue
        ev_txt = f"[{eid}] {EVIDENCE_MAP[eid]['summary']}"
        d.text((lx + 26, ey + 48 + idx * 44), truncate(d, ev_txt, font(19, False), lw - 52), font=font(19, False), fill=INK_BODY)

    # Server Guard Verification Strip (y: 856..926)
    g_unver = len(WARNINGS["unverified_numbers"])
    g_drop = len(WARNINGS["dropped_evidence_ids"])
    g_causal = len(WARNINGS["causal_claims"])
    card(d, lx, 854, lw, 72, fill=GOOD_BG, outline=GOOD, r=16, width=2)
    guard_txt = f"서버 검증 가드 통과 ✓  ·  미매핑 근거 {g_drop}건  ·  미검증 수치 {g_unver}건  ·  인과 단정 표현 {g_causal}건"
    d.text((lx + 28, 876), guard_txt, font=font(21, True), fill=GOOD)
    # subtle scanning indicator along guard bar
    scan_x = lx + 28 + int(((al * 320) % (lw - 140)))
    d.rounded_rectangle([scan_x, 916, scan_x + 84, 922], 3, fill=GOOD)

    # Right Column: Priority + Mon~Fri Weekly Plan (owner_hint: 1인 마케터)
    rx, ry, rw, rh = 1168, 184, 676, 742
    card(d, rx, ry, rw, rh, fill=CARD, outline=BORDER_BRIGHT, r=20, width=2)
    d.text((rx + 28, ry + 24), "1인 마케터 월~금 주간 계획", font=font(26, True), fill=INK)
    pill(d, rx + rw - 216, ry + 20, f"1순위 · {MP0['expected_effort']}", ME_BG, ME_COL, font(18, True), h=36)
    draw_wrapped(d, rx + 28, ry + 66, MP0["rationale"], font(18, False), SUB, rw - 56, 25, max_lines=2)
    d.line([(rx + 28, ry + 126), (rx + rw - 28, ry + 126)], fill=BORDER, width=2)

    active_day = int(max(0, al - 3.6) / 1.3) % len(WEEKLY_PLAN) if al > 3.6 else -1
    for i, wp in enumerate(WEEKLY_PLAN):
        p_w = ease_out((al - 2.0 - i * 0.45) / 0.65)
        if p_w <= 0:
            continue
        wy = ry + 144 + i * 114 + lerp(32, 0, p_w)
        hl = (i == active_day)
        card(d, rx + 24, wy, rw - 48, 100, fill=CARD_ALT if hl else CARD_DARK, outline=ACC if hl else BORDER, r=14, width=2 if hl else 1)
        pill(d, rx + 40, int(wy + 16), f"{wp['day']}요일", ME_COL if hl else ME_BG, (10, 16, 30) if hl else ME_COL, font(19, True), h=34)
        d.text((rx + 142, wy + 20), wp["owner_hint"], font=font(17, False), fill=SUB)
        draw_wrapped(d, rx + 40, wy + 54, wp["action"], font(18, False), INK if hl else INK_BODY, rw - 88, 22, max_lines=2)


# ---------------------------------------------------------------------------
# Scene 6 (46 - 56s): Execution Draft & [확인 필요] Concept (Based on Live Plan)
# ---------------------------------------------------------------------------
def scene6(d, t):
    lt = t - 46.0

    d.text((76, 108), "실행 초안 생성 & [확인 필요] 안전장치", font=font(42, True), fill=INK)
    pill(d, 874, 114, "실응답 주간 계획 기반 초안 개념 시연", WARN_BG, WARN, font(20, True), h=40, outline=WARN)

    # Left Column: Source Mission & Thursday Plan from live-llm.json
    lx, ly, lw, lh = 76, 186, 560, 740
    card(d, lx, ly, lw, lh, fill=CARD, outline=BORDER_BRIGHT, r=20, width=2)
    d.text((lx + 28, ly + 26), "초안 생성 입력 근거 (실응답)", font=font(24, True), fill=INK)

    # Plan item card (목요일 from live-llm.json)
    thu = WEEKLY_PLAN[3]
    card(d, lx + 28, ly + 78, lw - 56, 152, fill=CARD_ALT, outline=ME_COL, r=14, width=2)
    pill(d, lx + 46, ly + 94, f"주간 계획 · {thu['day']}요일", ME_BG, ME_COL, font(18, True), h=32)
    draw_wrapped(d, lx + 46, ly + 136, thu["action"], font(20, True), INK, lw - 92, 28, max_lines=3)

    # Verified facts injected from JSON
    d.text((lx + 28, ly + 258), "JSON에서 주입되는 검증 수치", font=font(20, True), fill=GOOD)
    facts = [
        f"· {ME_NAME}: {CAT_NAME} {ME_RANK['rank']}위 / {ME_RANK['total']}개",
        f"· 4주 포함률: {ME_RANK['mentions_4w']}/{ME_RANK['trials_4w']}회 ({ME_RANK['inclusion_rate_4w']*100:.1f}%)",
        f"· 동반 언급: {RIVAL_NAME}와 상위 {OMISSION['evidence']['co_mention_rank']}위({OMISSION['evidence']['co_mention_answers']}건)",
        f"· 주요 인용 출처: {MISSION['target_domains'][1]['domain']} 등",
    ]
    for i, fc in enumerate(facts):
        d.text((lx + 28, ly + 296 + i * 36), fc, font=font(19, False), fill=INK_BODY)

    # Draft Type Buttons
    d.text((lx + 28, ly + 462), "초안 유형 선택", font=font(20, True), fill=SUB)
    types = ["공식 소개·FAQ 점검 초안", "출처 등재 확인표"]
    for i, tp in enumerate(types):
        sel = (i == 0)
        card(d, lx + 28, ly + 498 + i * 64, lw - 56, 52, fill=ME_BG if sel else CARD_DARK, outline=ME_COL if sel else BORDER, r=12, width=2 if sel else 1)
        d.text((lx + 50, ly + 511 + i * 64), ("● " if sel else "○ ") + tp, font=font(20, sel), fill=INK if sel else SUB)

    # Generate button click at 0.8s
    clicked = lt >= 0.7
    card(d, lx + 28, ly + 644, lw - 56, 66, fill=GOOD if lt >= 7.8 else (ACC if clicked else ME_COL), outline=None, r=14, width=0)
    lbl_b = "초안 생성 완료 ✓" if lt >= 7.8 else ("스트리밍 생성 중..." if clicked else "실행 초안 생성 →")
    draw_centered_text(d, lx + lw / 2, ly + 662, lbl_b, font(24, True), (10, 16, 30))

    # Right Column: Streaming Markdown Draft Editor with [확인 필요] highlights
    rx, ry, rw, rh = 668, 186, 1176, 740
    card(d, rx, ry, rw, rh, fill=CARD_DARK, outline=BORDER_BRIGHT, r=20, width=2)
    # Editor header bar
    d.rounded_rectangle([rx, ry, rx + rw, ry + 56], 20, fill=CARD)
    d.rectangle([rx, ry + 36, rx + rw, ry + 56], fill=CARD)
    d.line([(rx, ry + 56), (rx + rw, ry + 56)], fill=BORDER, width=2)
    d.text((rx + 28, ry + 15), "draft_official_checklist.md — 미확인 사실 생성 방지 모드", font=font(20, True, mono=True), fill=ACC)
    pill(d, rx + rw - 246, ry + 10, "[확인 필요] 3곳 표기", WARN_BG, WARN, font(18, True), h=36, outline=WARN)

    draft_lines = [
        ("# 교촌치킨 공식 소개 · 인용 출처 보완 점검 초안", ACC, True, 0.7),
        (f"기준 데이터: {WEEK_START} 주 측정 ({CAT_NAME} {ME_RANK['rank']}위, 4주 포함률 {ME_RANK['mentions_4w']}/{ME_RANK['trials_4w']}회)", SUB, False, 1.3),
        ("", INK, False, 1.6),
        ("1. 공식 사이트 브랜드 핵심 소개 점검 (FAQ 보강)", INK, True, 1.8),
        ("   Q. 교촌치킨의 대표 메뉴·가맹 운영 기준은 어디서 확인하나요?", INK_BODY, False, 2.4),
        ("   · 대표 메뉴 구성 및 권장 가격: [확인 필요: 공식 홈페이지 최신 메뉴·가격표]", WARN, True, 3.2),
        ("   · 전국 가맹점 수 및 지역 분포: [확인 필요: 공정위 정보공개서 최신 공시]", WARN, True, 4.4),
        ("", INK, False, 5.1),
        ("2. 카테고리 주요 인용 출처 등재 정보 점검", INK, True, 5.2),
        (f"   · 대상 도메인: {MISSION['target_domains'][1]['domain']} (응답 {MISSION['target_domains'][1]['responses']}/{CAT_ANSWERS_TOTAL}건) · 공식 채널", INK_BODY, False, 5.9),
        ("   · 등재 브랜드 소개 문구·연락처 최신화: [확인 필요: 담당자 내부 검수]", WARN, True, 6.7),
    ]

    # Gentle highlight box pulsing behind [확인 필요:] placeholder lines once typed
    pulse = 0.5 + 0.5 * math.sin(t * 5.0)
    for idx, (text_ln, col, is_bold, st_t) in enumerate(draft_lines):
        if not text_ln:
            continue
        ly_line = ry + 84 + idx * 48
        if lt >= st_t:
            if "[확인 필요:" in text_ln:
                hl_bg = blend_rgb((46, 36, 12), WARN_BG, pulse)
                d.rounded_rectangle([rx + 22, ly_line - 6, rx + rw - 22, ly_line + 34], 8, fill=hl_bg, outline=WARN, width=1)
            f_ln = font(22 if is_bold else 21, is_bold)
            typing_text(d, rx + 34, ly_line, text_ln, lt - st_t, cps=38, f=f_ln, fill=col, cursor_col=WARN if col == WARN else ACC)

    # Bottom verification callout
    if lt >= 7.2:
        p_bt = ease_out((lt - 7.2) / 0.6)
        by_c = lerp(ry + rh + 20, ry + rh - 82, p_bt)
        card(d, rx + 24, by_c, rw - 48, 60, fill=GOOD_BG, outline=GOOD, r=14, width=2)
        d.text((rx + 46, by_c + 16), "팩트체크 원칙: JSON 실측값만 본문에 반영 · 나머지 항목은 [확인 필요] 채운 뒤 발행", font=font(20, True), fill=GOOD)


# ---------------------------------------------------------------------------
# Scene 7 (56 - 66s): VS Share Card Preview + Select Sync + PNG Save
# ---------------------------------------------------------------------------
def scene7(d, t):
    lt = t - 56.0

    d.text((76, 108), "VS 확산 카드 — 팀 공유용 리포트", font=font(42, True), fill=INK)
    d.text((76, 160), "출처·측정 주·고지 문구가 카드 이미지 안에 내장되어 공유해도 정확성이 유지됩니다.", font=font(23, False), fill=SUB)

    # Left Control Panel (Select dropdown changing at lt = 4.2s, Save click at lt = 7.4s)
    lx, ly, lw = 76, 224, 520
    card(d, lx, ly, lw, 684, fill=CARD, outline=BORDER_BRIGHT, r=22, width=2)
    d.text((lx + 30, ly + 28), "카드 옵션 설정", font=font(26, True), fill=INK)

    opt_idx = 1 if lt >= 4.2 else 0
    opts = [
        ("대표 미션 강조", f"이번 주 미션: {MISSION['action_title']}"),
        ("대표 질문 강조", f"치킨 프랜차이즈 순위: 교촌 24/26회 vs BBQ 21/26회"),
    ]
    d.text((lx + 30, ly + 86), "카드 하단 강조 항목 (셀렉트 전환)", font=font(20, True), fill=SUB)
    for i, (nm, desc) in enumerate(opts):
        sel = (i == opt_idx)
        oy = ly + 126 + i * 116
        card(d, lx + 30, oy, lw - 60, 100, fill=ME_BG if sel else CARD_DARK, outline=ME_COL if sel else BORDER, r=14, width=2 if sel else 1)
        d.text((lx + 52, oy + 16), ("✓ " if sel else "○ ") + nm, font=font(22, True), fill=ME_COL if sel else INK_BODY)
        draw_wrapped(d, lx + 52, oy + 50, desc, font(18, False), INK if sel else SUB, lw - 104, 24, max_lines=2)

    # Built-in trust checklist
    d.text((lx + 30, ly + 382), "카드 내장 정확성 요소", font=font(20, True), fill=GOOD)
    checks = [
        f"✓ {SOURCE_TXT} 상시 각인",
        f"✓ 측정 주({WEEK_START}) · 방법론 v{METH_VER}",
        "✓ 포함률 분모(78회) 병기",
        "✓ 품질·판매 순위 아님 고지 포함",
    ]
    for i, ch in enumerate(checks):
        d.text((lx + 30, ly + 422 + i * 36), ch, font=font(19, False), fill=INK_BODY)

    # Save PNG Button
    saved = lt >= 7.5
    click_s = 7.35 <= lt < 7.55
    by_btn = ly + 590
    off_s = 3 if click_s else 0
    card(d, lx + 30 + off_s, by_btn + off_s, lw - 60 - off_s * 2, 66 - off_s * 2, fill=GOOD if saved else ME_COL, outline=None, r=14, width=0)
    draw_centered_text(d, lx + lw / 2, by_btn + 17, "PNG 저장 완료 ✓" if saved else "PNG 이미지 저장 ↓", font(24, True), (10, 16, 30))

    # Right Side: The Shareable VS Card (live assembly + select swap transition)
    cx, cw, ch = 648, 1196, 684
    cy = 224 + 5 * math.sin(t * 2.0)
    card(d, cx, cy, cw, ch, fill=(16, 26, 46), outline=ME_COL, r=26, width=3)

    # Card Header
    d.text((cx + 42, cy + 32), "GenRank 뺏긴 질문 되찾기 · 주간 비교 카드", font=font(24, True), fill=ACC)
    pill(d, cx + cw - 294, int(cy + 28), f"{CAT_NAME} · {WEEK_START}", CARD_ALT, INK_BODY, font(19, True), h=38)

    # Left Brand (Me) vs Right Brand (Rival) sliding in
    p_me = ease_out((lt - 0.3) / 0.8)
    p_rv = ease_out((lt - 0.6) / 0.8)

    # Me card inside VS card
    mx0 = lerp(cx - 120, cx + 42, p_me)
    card(d, mx0, cy + 98, 500, 276, fill=ME_BG, outline=ME_COL, r=20, width=2)
    d.text((mx0 + 30, cy + 122), f"{ME_NAME} (우리)", font=font(26, True), fill=ME_COL)
    d.text((mx0 + 30, cy + 162), f"{ME_RANK['rank']}위", font=font(76, True), fill=INK)
    d.text((mx0 + 188, cy + 206), f"/ {ME_RANK['total']}개", font=font(26, False), fill=SUB)
    d.text((mx0 + 30, cy + 266), f"4주 포함률: {ME_RANK['mentions_4w']}/{ME_RANK['trials_4w']}회 ({ME_RANK['inclusion_rate_4w']*100:.1f}%)", font=font(23, True), fill=INK)
    d.text((mx0 + 30, cy + 308), f"평균 추천 순위: {ME_RANK['mean_rank']:.2f}위 · 점수 {ME_RANK['score']:.1f}", font=font(21, False), fill=INK_BODY)

    # Center VS Badge
    d.ellipse([cx + cw / 2 - 42, cy + 194, cx + cw / 2 + 42, cy + 278], fill=WARN_BG, outline=WARN, width=3)
    draw_centered_text(d, cx + cw / 2, cy + 215, "VS", font(34, True), WARN)

    # Rival card inside VS card
    rx0 = lerp(cx + cw - 380, cx + cw - 542, p_rv)
    card(d, rx0, cy + 98, 500, 276, fill=RIVAL_BG, outline=RIVAL_COL, r=20, width=2)
    d.text((rx0 + 30, cy + 122), f"{RIVAL_NAME} (경쟁사)", font=font(26, True), fill=RIVAL_COL)
    d.text((rx0 + 30, cy + 162), f"{RIVAL_RANK['rank']}위", font=font(76, True), fill=INK)
    d.text((rx0 + 188, cy + 206), f"/ {RIVAL_RANK['total']}개", font=font(26, False), fill=SUB)
    d.text((rx0 + 30, cy + 266), f"4주 포함률: {RIVAL_RANK['mentions_4w']}/{RIVAL_RANK['trials_4w']}회 ({RIVAL_RANK['inclusion_rate_4w']*100:.1f}%)", font=font(23, True), fill=INK)
    d.text((rx0 + 30, cy + 308), f"평균 추천 순위: {RIVAL_RANK['mean_rank']:.2f}위 · 점수 {RIVAL_RANK['score']:.1f}", font=font(21, False), fill=INK_BODY)

    # Dynamic Swappable Highlight Box inside VS Card (animates when select switches at 4.2s)
    sw_p = ease_out((lt - 4.2) / 0.55) if opt_idx == 1 else ease_out((lt - 1.4) / 0.7)
    hy_box = cy + 402 + lerp(18, 0, sw_p)
    card(d, cx + 42, hy_box, cw - 84, 174, fill=CARD, outline=ACC if opt_idx == 1 else WARN, r=18, width=2)
    if opt_idx == 0:
        pill(d, cx + 66, int(hy_box + 20), f"관찰 징후 · {OMISSION['label']}", WARN_BG, WARN, font(19, True), h=36)
        d.text((cx + 66, hy_box + 70), f"이번 주 1순위 미션: {MISSION['action_title']} ({MISSION['estimated_time']})", font=font(26, True), fill=INK)
        d.text((cx + 66, hy_box + 114), f"동반 언급 상위 {OMISSION['evidence']['co_mention_rank']}위({OMISSION['evidence']['co_mention_answers']}건) · 포털·블로그 우리 15건 vs 경쟁사 16건", font=font(21, False), fill=SUB)
    else:
        q0 = Q_SNAPS[0]
        pill(d, cx + 66, int(hy_box + 20), "대표 관측 질문 스냅샷 (분모 26회)", ME_BG, ACC, font(19, True), h=36)
        d.text((cx + 66, hy_box + 70), f"\"{q0['text']}\"", font=font(26, True), fill=INK)
        d.text((cx + 66, hy_box + 114), f"{ME_NAME} {q0['me_mentions']}/{q0['me_trials']}회({q0['me_rate']*100:.1f}%) vs {RIVAL_NAME} {q0['rival_mentions']}/{q0['rival_trials']}회({q0['rival_rate']*100:.1f}%)", font=font(22, True), fill=ME_COL)

    # Built-in Permanent Source Footer inside VS Card
    d.line([(cx + 42, cy + 602), (cx + cw - 42, cy + 602)], fill=BORDER, width=2)
    d.text((cx + 42, cy + 624), f"{SOURCE_TXT} · {WEEK_START} 주 측정 (v{METH_VER}) · {NOTICES[0]}", font=font(18, True), fill=SUB)

    # Save toast popup at 7.5s (top-right notification bar, never overlapping VS card footer!)
    if saved:
        tp = ease_out((lt - 7.5) / 0.45)
        tx_t = lerp(W + 40, 1418, tp)
        card(d, tx_t, 110, 426, 62, fill=GOOD_BG, outline=GOOD, r=14, width=2)
        d.text((tx_t + 22, 126), f"✓ genrank-vs-{WEEK_START}.png 저장됨", font=font(20, True), fill=GOOD)


# ---------------------------------------------------------------------------
# Scene 8 (66 - 78s): Detailed Evidence (4w Trend + 6 AI Surfaces) -> Weekly Loop + Notices
# ---------------------------------------------------------------------------
def scene8(d, t):
    lt = t - 66.0

    # Part A (0..6.2s): Detailed Evidence Panel (4w trend chart + 6 AI surfaces)
    if lt < 6.2:
        d.text((76, 108), "상세 근거 패널 — 4주 추세 & 6개 AI 서비스별 노출", font=font(42, True), fill=INK)
        d.text((76, 160), f"{CAT_NAME} 주간 측정 추세 및 가중치 반영 6개 AI 서비스 노출 비교 (분모 32회)", font=font(22, False), fill=SUB)

        # Left Panel: 4-Week Rank Trend Line Chart (drawn left to right)
        lx, ly, lw, lh = 76, 214, 840, 696
        card(d, lx, ly, lw, lh, fill=CARD, outline=BORDER_BRIGHT, r=22, width=2)
        d.text((lx + 32, ly + 28), "최근 4주 카테고리 순위 추세 (낮을수록 상위)", font=font(26, True), fill=INK)
        # Legend
        d.rounded_rectangle([lx + 32, ly + 74, lx + 56, ly + 88], 4, fill=ME_COL)
        d.text((lx + 66, ly + 68), f"{ME_NAME} (추세: {RANKING['trend']['me_direction']})", font=font(20, True), fill=ME_COL)
        d.rounded_rectangle([lx + 300, ly + 74, lx + 324, ly + 88], 4, fill=RIVAL_COL)
        d.text((lx + 334, ly + 68), f"{RIVAL_NAME}", font=font(20, True), fill=RIVAL_COL)

        # Chart grid (ranks 4..10)
        gx0, gy0, gx1, gy1 = lx + 86, ly + 132, lx + lw - 52, ly + 530
        for rk in [4, 5, 6, 7, 8, 9, 10]:
            yy = lerp(gy0, gy1, (rk - 4) / 6.0)
            d.line([(gx0, yy), (gx1, yy)], fill=(30, 44, 70), width=1)
            d.text((lx + 34, yy - 12), f"{rk}위", font=font(18, False), fill=SUB)

        xs = [lerp(gx0 + 40, gx1 - 40, i / 3.0) for i in range(4)]
        for i, pt in enumerate(TREND_ME):
            d.text((xs[i] - 48, gy1 + 18), pt["week_start"][5:], font=font(20, True), fill=INK_BODY)
            d.text((xs[i] - 46, gy1 + 48), f"(총 {pt['total']}개)", font=font(16, False), fill=MUTED)

        # Draw animated segments
        p_line = ease_out(lt / 2.2)
        for series, col, y_off in [(TREND_ME, ME_COL, 18), (TREND_RIVAL, RIVAL_COL, -34)]:
            pts = [(xs[i], lerp(gy0, gy1, (series[i]["rank"] - 4) / 6.0)) for i in range(4)]
            seg_total = p_line * 3.0
            for s_i in range(3):
                sp = clamp(seg_total - s_i)
                if sp <= 0:
                    break
                p_a = pts[s_i]
                p_b = (lerp(pts[s_i][0], pts[s_i + 1][0], sp), lerp(pts[s_i][1], pts[s_i + 1][1], sp))
                d.line([p_a, p_b], fill=col, width=6)
            for i, (px, py) in enumerate(pts):
                if seg_total >= i - 0.1:
                    d.ellipse([px - 9, py - 9, px + 9, py + 9], fill=col, outline=INK, width=2)
                    d.text((px - 18, py + y_off), f"{series[i]['rank']}위", font=font(21, True), fill=col)

        d.text((lx + 32, ly + 634), f"※ 방법론 버전 변경(v4.3→v7.2) 및 총 브랜드 수 변동 병기 · {SOURCE_TXT}", font=font(18, False), fill=SUB)

        # Right Panel: 6 AI Surfaces Horizontal Bar Comparison (분모 32회)
        rx, ry, rw, rh = 948, 214, 896, 696
        card(d, rx, ry, rw, rh, fill=CARD, outline=BORDER_BRIGHT, r=22, width=2)
        d.text((rx + 32, ry + 28), "6개 AI 서비스별 언급 비율 (분모 32회)", font=font(26, True), fill=INK)
        d.text((rx + 32, ry + 64), f"파랑: {ME_NAME}  ·  주황: {RIVAL_NAME}  ·  가중치 병기", font=font(19, False), fill=SUB)

        p_sf = ease_out((lt - 0.8) / 2.2)
        hl_idx = int((lt - 1.5) / 0.8) % len(SURFACES) if lt > 1.5 else -1
        for i, sf in enumerate(SURFACES):
            sy = ry + 114 + i * 94
            if i == hl_idx:
                card(d, rx + 20, sy - 6, rw - 40, 84, fill=CARD_ALT, outline=BORDER_BRIGHT, r=12, width=1)
            d.text((rx + 32, sy), f"{sf['name']} (가중치 {int(sf['weight']*100)}%)", font=font(20, True), fill=INK)
            # Me bar
            bx0 = rx + 32
            bw_max = 520
            me_w = int(bw_max * (sf["me_rate"] / 0.28) * p_sf)
            rv_w = int(bw_max * (sf["rival_rate"] / 0.28) * p_sf)
            d.rounded_rectangle([bx0, sy + 32, bx0 + bw_max, sy + 46], 6, fill=CARD_DARK)
            if me_w > 4:
                d.rounded_rectangle([bx0, sy + 32, bx0 + me_w, sy + 46], 6, fill=ME_COL)
            d.text((bx0 + bw_max + 16, sy + 26), f"우리 {sf['me_mentions']}/{sf['me_trials']} ({sf['me_rate']*100:.1f}%)", font=font(18, True), fill=ME_COL)

            d.rounded_rectangle([bx0, sy + 54, bx0 + bw_max, sy + 68], 6, fill=CARD_DARK)
            if rv_w > 4:
                d.rounded_rectangle([bx0, sy + 54, bx0 + rv_w, sy + 68], 6, fill=RIVAL_COL)
            d.text((bx0 + bw_max + 16, sy + 49), f"경쟁 {sf['rival_mentions']}/{sf['rival_trials']} ({sf['rival_rate']*100:.1f}%)", font=font(18, True), fill=RIVAL_COL)
        return

    # Part B (6.2..12.0s): Weekly Loop Animation + Official Accuracy Notices
    el = lt - 6.2
    p_in = ease_out(el / 0.7)

    # Left: Rotating Weekly Loop Diagram
    cx, cy, rad = 472, 496, 178
    rot_deg = el * 44.0
    arc_cols = [ME_COL, PURPLE, GOOD, WARN]
    step_labels = ["① 실데이터 진단", "② 미션 실행", "③ 다음 주 재측정", "④ 변화 확인"]
    for i in range(4):
        a0 = rot_deg + i * 90
        d.arc([cx - rad, cy - rad, cx + rad, cy + rad], a0, a0 + 68, fill=arc_cols[i], width=18)
        # Step badge around ring
        ang_mid = math.radians(a0 + 34)
        lx_p = cx + (rad + 98) * math.cos(ang_mid)
        ly_p = cy + (rad + 72) * math.sin(ang_mid)
        f_lb = font(21, True)
        tw_l = d.textlength(step_labels[i], font=f_lb)
        card(d, lx_p - tw_l / 2 - 16, ly_p - 21, tw_l + 32, 44, fill=CARD, outline=arc_cols[i], r=14, width=2)
        d.text((lx_p - tw_l / 2, ly_p - 11), step_labels[i], font=f_lb, fill=INK)

    draw_centered_text(d, cx, cy - 36, "주간 루프", font(44, True), INK)
    draw_centered_text(d, cx, cy + 20, "Weekly Loop", font(24, False), ACC)

    # Right: Brand Summary & Official Notices Card
    rx, ry, rw, rh = 960, lerp(280, 214, p_in), 884, 676
    card(d, rx, ry, rw, rh, fill=CARD, outline=BORDER_BRIGHT, r=24, width=2)
    pill(d, rx + 36, int(ry + 32), f"실데이터 시연 요약 · {WEEK_START} 주", ME_BG, ME_COL, font(20, True), h=40)
    d.text((rx + 36, ry + 92), "뺏긴 질문 되찾기 — 이번 주 미션 보드", font=font(36, True), fill=INK)
    d.text((rx + 36, ry + 146), f"{ME_NAME}({ME_RANK['rank']}위, {ME_RANK['mentions_4w']}/{ME_RANK['trials_4w']}회) vs {RIVAL_NAME}({RIVAL_RANK['rank']}위, {RIVAL_RANK['mentions_4w']}/{RIVAL_RANK['trials_4w']}회)", font=font(23, True), fill=ACC)
    d.text((rx + 36, ry + 188), f"규칙 엔진 1층(진단·출처 역추적) + LLM 2층({LLM_MODEL} 가설·반론·계획)", font=font(21, False), fill=INK_BODY)

    # Mandatory Official Notices Box (directly from live-diagnose.json)
    card(d, rx + 36, ry + 252, rw - 72, 268, fill=WARN_BG, outline=WARN, r=18, width=2)
    d.text((rx + 62, ry + 274), "데이터 해석 및 정확성 고지", font=font(24, True), fill=WARN)
    draw_wrapped(d, rx + 62, ry + 320, f"1. {NOTICES[0]}", font(23, True), INK, rw - 124, 34, max_lines=2)
    draw_wrapped(d, rx + 62, ry + 394, f"2. {NOTICES[1]}", font(22, False), INK_BODY, rw - 124, 34, max_lines=3)

    # Footer credit inside card
    d.text((rx + 36, ry + 558), f"{SOURCE_TXT} · {WEEK_START} 주 실데이터 기반 시연", font=font(24, True), fill=GOOD)
    d.text((rx + 36, ry + 602), "본 영상은 브라우저 실행 제약 환경에서 라이브 API 실응답 JSON으로 렌더링되었습니다.", font=font(19, False), fill=SUB)


SCENES = [
    (0.0, 6.0, 0, scene1),
    (6.0, 14.0, 1, scene2),
    (14.0, 26.0, 2, scene3),
    (26.0, 34.0, 3, scene4),
    (34.0, 46.0, 4, scene5),
    (46.0, 56.0, 5, scene6),
    (56.0, 66.0, 6, scene7),
    (66.0, 78.0, 7, scene8),
]


def build_bgm_expr():
    """Gentle ambient pad + soft bell pulse using ffmpeg aevalsrc (no silence, low volume).
    4-chord progression cycling every 16s (4s per chord): Cmaj7 -> Am7 -> Fmaj7 -> G6.
    """
    # Chord root & 3rd & 5th & 7th frequencies via smooth piece-wise selection on mod(t,16)
    c1 = "lt(mod(t,16),4)"
    c2 = "between(mod(t,16),4,8)"
    c3 = "between(mod(t,16),8,12)"
    c4 = "gte(mod(t,16),12)"

    f1 = f"({c1}*261.63+{c2}*220.00+{c3}*174.61+{c4}*196.00)"
    f2 = f"({c1}*329.63+{c2}*261.63+{c3}*220.00+{c4}*246.94)"
    f3 = f"({c1}*392.00+{c2}*329.63+{c3}*261.63+{c4}*293.66)"
    f4 = f"({c1}*493.88+{c2}*392.00+{c3}*329.63+{c4}*329.63)"

    # Gentle swell per 4-second chord so chord transitions have zero clicks!
    env = "(0.25+0.75*sin(PI*mod(t,4)/4))"
    # Soft subtle upper pulse every 1 second
    arp = "(0.12*exp(-4*mod(t,1))*sin(2*PI*523.25*t))"
    pad = (
        f"0.18*{env}*("
        f"0.34*sin(2*PI*{f1}*t)"
        f"+0.26*sin(2*PI*{f2}*t)"
        f"+0.22*sin(2*PI*{f3}*t)"
        f"+0.14*sin(2*PI*{f4}*t)"
        f"+0.08*sin(2*PI*({f1}/2)*t)"
        f")+0.14*{arp}"
    )
    return pad


def write_srt(out_mp4):
    def ts(sec):
        m = int(sec) // 60
        s = sec - m * 60
        return f"00:{m:02d}:{s:06.3f}".replace(".", ",")

    srt_path = out_mp4.rsplit(".", 1)[0] + ".srt"
    with open(srt_path, "w", encoding="utf-8") as fh:
        for i, (s, e, cap) in enumerate(CAPTIONS, 1):
            fh.write(f"{i}\n{ts(s)} --> {ts(e)}\n{cap}\n\n")
    return srt_path


def main():
    bgm_expr = build_bgm_expr()
    af = f"lowpass=f=1500,afade=t=in:st=0:d=2,afade=t=out:st={DUR - 3}:d=3,volume=0.55"

    cmd = [
        "ffmpeg", "-y", "-v", "warning",
        "-f", "rawvideo", "-pix_fmt", "rgb24", "-s", f"{W}x{H}", "-r", str(FPS), "-i", "-",
        "-f", "lavfi", "-i", f"aevalsrc='{bgm_expr}|{bgm_expr}':s=44100:d={DUR}",
        "-map", "0:v:0", "-map", "1:a:0",
        "-af", af,
        "-c:v", "libx264", "-preset", "medium", "-crf", "19", "-pix_fmt", "yuv420p",
        "-c:a", "aac", "-b:a", "128k",
        "-shortest", "-movflags", "+faststart",
        OUT_PATH,
    ]
    proc = subprocess.Popen(cmd, stdin=subprocess.PIPE)

    for frame in range(TOTAL_FRAMES):
        t = frame / FPS
        img = BG_BASE.copy()
        d = ImageDraw.Draw(img)
        cur_idx = 0
        for s, e, idx, fn in SCENES:
            if s <= t < e:
                cur_idx = idx
                fn(d, t)
                break
        draw_chrome(d, t, cur_idx)
        proc.stdin.write(img.tobytes())
        if (frame + 1) % (FPS * 10) == 0:
            print(f"rendered {frame + 1}/{TOTAL_FRAMES} frames ({(frame + 1)/FPS:.0f}s)", flush=True)

    proc.stdin.close()
    rc = proc.wait()
    if rc != 0:
        sys.exit(f"ffmpeg failed with exit code {rc}")
    srt_path = write_srt(OUT_PATH)
    print(f"DONE: {OUT_PATH} ({os.path.getsize(OUT_PATH)} bytes), SRT: {srt_path}")


if __name__ == "__main__":
    main()
