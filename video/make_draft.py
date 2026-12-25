#!/usr/bin/env python3
"""개발 시연 영상 모션그래픽 초안 렌더러 (1280x720, 30fps, 72초).

주의: 이 VM에서는 브라우저 실행이 막혀 실제 화면 녹화가 불가능하다
(PRODUCTION_FEASIBILITY.md 참조). 이 초안은 대본 타이밍·자막·장면 흐름 검수용
모션그래픽이며, 화면 안에 '모션그래픽 초안 · 실제 화면 아님'을 상시 표기한다.
수치는 mock 데이터(2026-12-13 주, 햇살치킨 vs 달빛치킨) 실제 API 응답 값이다.
전 장면 실제 애니메이션(스크롤/타이핑/카운트업/상태 변화)만 사용, Ken Burns 없음.
사용법: python3 make_draft.py [출력.mp4]
"""
import math, os, subprocess, sys
from PIL import Image, ImageDraw, ImageFont

W, H, FPS, DUR = 1280, 720, 30, 72
OUT = sys.argv[1] if len(sys.argv) > 1 else os.path.join(
    os.path.dirname(os.path.abspath(__file__)), "dev-demo-draft-v1.mp4")
BOLD = "/usr/share/fonts/opentype/noto/NotoSansCJK-Bold.ttc"
REG = "/usr/share/fonts/opentype/noto/NotoSansCJK-Regular.ttc"
_f = {}
def font(size, bold=True):
    k = (size, bold)
    if k not in _f:
        _f[k] = ImageFont.truetype(BOLD if bold else REG, size, index=1)  # KR
    return _f[k]

BG, CARD, INK, SUB = (13, 21, 38), (24, 36, 61), (232, 238, 252), (160, 175, 205)
ACC, WARN, BAD, GOOD = (96, 165, 250), (255, 209, 102), (248, 113, 113), (74, 222, 128)

def ease(p): p = max(0.0, min(1.0, p)); return 1 - (1 - p) ** 3
def lerp(a, b, p): return a + (b - a) * p

MISSIONS = [
    ("완전 뺏김", BAD, "소자본 치킨 프랜차이즈 창업 브랜드 비교해줘", "우리 0/10회 · 경쟁사 7/10회"),
    ("완전 뺏김", BAD, "구운 치킨 vs 후라이드 프랜차이즈 어디가 나을까", "우리 0/10회 · 경쟁사 5/10회"),
    ("심각 열세", WARN, "가성비 치킨 프랜차이즈 브랜드별 장단점 비교", "우리 1/10회 · 경쟁사 6/10회"),
    ("추격 가능", ACC, "야식으로 인기 있는 치킨 프랜차이즈 추천", "우리 2/10회 · 경쟁사 5/10회"),
    ("추격 가능", ACC, "바삭한 후라이드 치킨 프랜차이즈 추천해줘", "우리 5/10회 · 경쟁사 7/10회"),
]
PAGES = [
    ("전국 치킨 브랜드 매장·배달 디렉토리 (예시)", "지도·디렉토리", "경쟁사만 인용", "17/230건"),
    ("주말 가족 배달 치킨 비교 후기 (예시)", "포털·블로그", "경쟁사만 인용", "12/230건"),
    ("외식 프랜차이즈 창업 브랜드 목록 (예시)", "지도·디렉토리", "경쟁사만 인용", "11/230건"),
]
CAPTIONS = [
    (0, 6, "뺏긴 질문 되찾기 — 이번 주 미션 보드"),
    (6, 14, "뺏긴 질문 수와 4주 포함률 격차 — 분모까지 병기"),
    (14, 26, "빠지는 질문 1개 = 미션 카드 1장 · 이번 주 행동 1개"),
    (26, 34, "AI가 실제로 읽은 페이지 역추적 — 경쟁사만 인용된 곳이 타깃"),
    (34, 46, "LLM 판단: 근거 ID에 묶인 원인 가설 + 반론 (자리표시)"),
    (46, 56, "실행 초안 생성 — 모르는 사실은 [확인 필요]로 남김 (자리표시)"),
    (56, 66, "결과는 VS 카드 한 장으로 공유 — 출처·측정 주 내장"),
    (66, 72, "다음 주 재측정으로 판정 · AI 추천 순위는 품질·판매 순위가 아닙니다"),
]

def base(d, t):
    # 상시 배지 + 자막 오버레이 (배경은 main에서 장면보다 먼저 그림)
    txt = "모션그래픽 초안 · 실제 화면 아님 · 예시 데이터 · 출처: GenRank.com"
    f = font(19)
    tw = d.textlength(txt, font=f)
    d.rounded_rectangle([W - tw - 44, 16, W - 16, 58], 21, fill=(30, 24, 8))
    d.text((W - tw - 30, 25), txt, font=f, fill=WARN)
    for s, e, c in CAPTIONS:
        if s <= t < e:
            f2 = font(31)
            tw2 = d.textlength(c, font=f2)
            d.rectangle([0, H - 84, W, H], fill=(8, 12, 22))
            d.text(((W - tw2) / 2, H - 66), c, font=f2, fill=(255, 255, 255))
    d.rectangle([0, H - 6, W * t / DUR, H], fill=ACC)  # 진행 바

def card(d, x, y, w, h, fill=CARD, outline=None, r=18):
    d.rounded_rectangle([x, y, x + w, y + h], r, fill=fill, outline=outline, width=3 if outline else 1)

def scene1(d, t):  # 타이틀 + 질문 카드 마퀴
    qs = [m[2] for m in MISSIONS]
    for row in range(3):
        y = 96 + row * 86
        off = (t * (46 + row * 18) + row * 420) % 1500
        for i, q in enumerate(qs):
            x = ((i * 560 - off) % 1680) - 200
            card(d, x, y, 520, 64, fill=(19, 30, 52))
            d.text((x + 24, y + 16), q[:26], font=font(23, False), fill=SUB)
    p = ease(t / 1.2)
    title = "뺏긴 질문 되찾기"
    f = font(84)
    tw = d.textlength(title, font=f)
    d.text(((W - tw) / 2, lerp(430, 380, p)), title, font=f, fill=INK)
    sub = "경쟁사에게 뺏긴 AI 질문을, 이번 주 미션으로 되찾는 보드"
    f2 = font(32, False); tw2 = d.textlength(sub, font=f2)
    if t > 1.0:
        d.text(((W - tw2) / 2, 492), sub, font=f2, fill=ACC)

def scene2(d, t):  # KPI 카운트업 + 바 + 지역 배지
    lt = t - 6
    d.text((90, 84), "이번 주 미션 보드", font=font(46), fill=INK)
    n = int(round(5 * ease(lt / 1.6)))
    card(d, 90, 170, 330, 190)
    d.text((124, 196), "뺏긴 질문", font=font(28, False), fill=SUB)
    d.text((124, 238), f"{n}개", font=font(64), fill=BAD)
    d.text((124, 326), "완전 뺏김 2개", font=font(24, False), fill=SUB)
    card(d, 460, 170, 730, 190)
    d.text((494, 196), "4주 포함률 (분모 병기)", font=font(28, False), fill=SUB)
    for i, (name, num, col) in enumerate([("햇살치킨(우리)", 12, ACC), ("달빛치킨(경쟁사)", 36, BAD)]):
        y = 252 + i * 56
        d.text((494, y), name, font=font(25), fill=INK)
        bw = 330 * (num / 60) * ease((lt - 0.6) / 1.8)
        d.rounded_rectangle([760, y + 4, 760 + max(bw, 2), y + 30], 8, fill=col)
        d.text((760 + bw + 14, y), f"{num}/60회", font=font(25), fill=col)
    badges = [("서울 거점 강세 · 전국 11위 → 서울 6위", GOOD),
              ("부산 미집계 · 경쟁사 3위", BAD),
              ("대구 열세 · 우리 15위 vs 경쟁사 2위", WARN)]
    for i, (b, col) in enumerate(badges):
        p = ease((lt - 2.4 - i * 0.7) / 0.8)
        x = lerp(W + 40, 90 + i * 372, p)
        yb = 420 + 5 * math.sin(t * 2.2 + i * 1.3)
        card(d, x, yb, 356, 92, outline=col)
        d.text((x + 22, yb + 16), "지역 배지", font=font(21, False), fill=col)
        d.text((x + 22, yb + 46), b, font=font(21), fill=INK)
    d.text((90, 552), "2026-12-13 주 측정 · 예시 데이터(가상 브랜드)", font=font(23, False), fill=SUB)

def scene3(d, t):  # 미션 카드 스크롤 + 담기/체크
    lt = t - 14
    d.text((90, 76), "미션 카드 — 질문 1개 = 미션 1장", font=font(44), fill=INK)
    scroll = 300 * ease(lt / 5.0) if lt < 6 else 300 - 300 * ease((lt - 6) / 2.0)
    for i, (grade, col, q, nums) in enumerate(MISSIONS):
        y = 160 + i * 168 - scroll
        if y < 120 or y > 600: continue
        hl = ACC if (i == 0 and lt > 8) else None
        card(d, 90, y, 1100, 146, outline=hl)
        d.rounded_rectangle([118, y + 22, 118 + d.textlength(grade, font=font(23)) + 28, y + 62], 20, fill=col)
        d.text((132, y + 28), grade, font=font(23), fill=(10, 14, 24))
        d.text((118, y + 76), q, font=font(31), fill=INK)
        d.text((880, y + 80), nums, font=font(24, False), fill=SUB)
    if lt > 8:  # 담기 버튼 + 체크
        y = 160
        pressed = lt > 9.2
        label = "이번 주 미션 담김 ✓" if pressed else "이번 주 미션 담기"
        card(d, 800, y + 16, 360, 52, fill=GOOD if pressed else ACC)
        f = font(25); tw = d.textlength(label, font=f)
        d.text((800 + (360 - tw) / 2, y + 27), label, font=f, fill=(10, 14, 24))
        if lt > 10.2:
            p = ease((lt - 10.2) / 0.7)
            d.rounded_rectangle([118, 528, 162, 572], 8, outline=GOOD, width=4)
            pts = [(126, 550), (140, 564), (156, 536)]
            if p < 0.5:
                d.line([pts[0], (lerp(126, 140, p * 2), lerp(550, 564, p * 2))], fill=GOOD, width=7)
            else:
                d.line([pts[0], pts[1]], fill=GOOD, width=7)
                d.line([pts[1], (lerp(140, 156, (p - .5) * 2), lerp(564, 536, (p - .5) * 2))], fill=GOOD, width=7)
            d.text((180, 534), "실행 완료 체크 — 다음 주 재측정으로 승패 판정", font=font(28), fill=GOOD)

def scene4(d, t):  # 인용 페이지 목록
    lt = t - 26
    d.text((90, 76), "AI가 실제로 읽은 페이지", font=font(44), fill=INK)
    d.text((90, 136), "카테고리 AI 답변이 실제로 인용한 대표 페이지", font=font(25, False), fill=SUB)
    for i, (title, typ, badge, cnt) in enumerate(PAGES):
        p = ease((lt - i * 1.1) / 0.9)
        y = lerp(640, 206 + i * 138, p)
        card(d, 90, y, 1100, 118)
        pulse = 0.5 + 0.5 * math.sin(t * 4)
        bc = tuple(int(c * (0.75 + 0.25 * pulse)) for c in BAD)
        d.rounded_rectangle([118, y + 20, 118 + d.textlength(badge, font=font(23)) + 28, y + 60], 20, fill=bc)
        d.text((132, y + 26), badge, font=font(23), fill=(10, 14, 24))
        d.text((330, y + 26), typ, font=font(23, False), fill=SUB)
        d.text((118, y + 70), title, font=font(29), fill=INK)
        d.text((1000, y + 72), cnt, font=font(25, False), fill=SUB)

def typing(d, x, y, text, lt, cps=14, f=None, fill=INK):
    n = max(0, int(lt * cps))
    d.text((x, y), text[:n] + ("▌" if n < len(text) and int(lt * 2) % 2 == 0 else ""), font=f or font(30, False), fill=fill)
    return n >= len(text)

def scene5(d, t):  # LLM 가설 (자리표시)
    lt = t - 34
    d.text((90, 76), "LLM 판단 — 원인 가설", font=font(44), fill=INK)
    d.rounded_rectangle([700, 84, 1190, 132], 24, fill=(30, 24, 8))
    d.text((724, 94), "자리표시 · UI 구현 후 실제 화면 교체", font=font(22), fill=WARN)
    card(d, 90, 170, 1100, 150)
    typing(d, 124, 196, "가설 1: 지도·디렉토리 인용 격차와 함께 관찰됨", lt - 0.5, f=font(31))
    if lt > 3.4:
        d.text((124, 252), "근거 E3·E5 인용 · 반론: 커뮤니티 격차도 동시 관찰", font=font(26, False), fill=ACC)
    if lt > 4.6:
        p = ease((lt - 4.6) / 0.8)
        card(d, 90, lerp(640, 352, p), 1100, 110)
        d.text((124, lerp(664, 376, p)), "미션 우선순위 재조정: 1인 마케터 일정 기준 월~금 계획", font=font(29), fill=INK)
    if lt > 6.4:
        d.text((90, 510), "근거 없는 수치·순위 보장 표현은 서버 가드가 차단", font=font(27, False), fill=GOOD)
    sx = 90 + (lt * 260) % 1100
    d.line([(sx, 170), (sx, 462)], fill=(96, 165, 250), width=3)
    for i in range(3):
        dy = 12 * abs(math.sin(t * 3.4 + i * 1.1))
        d.ellipse([1120 + i * 34, 540 - dy, 1144 + i * 34, 564 - dy], fill=ACC)

def scene6(d, t):  # LLM 초안 (자리표시)
    lt = t - 46
    d.text((90, 76), "LLM 초안 생성 — FAQ", font=font(44), fill=INK)
    d.rounded_rectangle([700, 84, 1190, 132], 24, fill=(30, 24, 8))
    d.text((724, 94), "자리표시 · UI 구현 후 실제 화면 교체", font=font(22), fill=WARN)
    card(d, 90, 170, 1100, 380)
    lines = ["Q. 소자본 치킨 프랜차이즈 창업, 무엇을 비교해야 하나요?",
             "A. 창업 비용 구성, 가맹 조건, 운영 지원을 나란히 비교하세요.",
             "· 초기 비용: [확인 필요: 가맹비·교육비]",
             "· 매장 수·지역 분포: [확인 필요: 공식 자료]",
             "확인되지 않은 사실은 지어내지 않고 플레이스홀더로 남깁니다."]
    for i, line in enumerate(lines):
        start = 0.6 + i * 1.7
        if lt > start:
            col = WARN if "[확인 필요" in line else INK
            typing(d, 124, 206 + i * 64, line, lt - start, cps=22, f=font(28, False), fill=col)

def scene7(d, t):  # VS 카드 조립
    lt = t - 56
    d.text((90, 70), "VS 확산 카드", font=font(44), fill=INK)
    cx, cy, cw, ch = 340, 140 + 6 * math.sin(t * 1.8), 600, 440
    card(d, cx, cy, cw, ch, fill=(18, 28, 50), outline=ACC)
    p1 = ease(lt / 1.0)
    d.text((cx + 36, lerp(cy - 60, cy + 28, p1)), "뺏긴 질문 되찾기 · 주간 미션 카드", font=font(25), fill=SUB)
    for i, (name, num, col) in enumerate([("햇살치킨", "12/60회 (20.0%)", ACC), ("달빛치킨", "36/60회 (60.0%)", BAD)]):
        p = ease((lt - 0.8 - i * 0.6) / 0.8)
        x = lerp(cx - 320 if i == 0 else cx + cw + 40, cx + 36 + i * 300, p)
        d.text((x, cy + 92), name, font=font(38), fill=col)
        d.text((x, cy + 146), num, font=font(25, False), fill=INK)
    if lt > 2.4:
        d.text((cx + 262, cy + 96), "VS", font=font(44), fill=WARN)
    rows = ["뺏긴 질문 5개 (완전 뺏김 2개)",
            "대표 질문: 소자본 치킨 프랜차이즈 창업 비교",
            "이번 주 미션: 지도·디렉토리 공식 정보 점검",
            "출처: GenRank.com · 2026-12-13 주 · 예시 데이터"]
    for i, r in enumerate(rows):
        p = ease((lt - 3.0 - i * 0.9) / 0.7)
        if p > 0:
            d.text((cx + 36, lerp(cy + ch + 30, cy + 222 + i * 52, p)), r, font=font(25, i == 3), fill=INK if i < 3 else SUB)
    if lt > 5.6:
        by = 596 + 5 * math.sin(t * 3.0)
        card(d, 490, by, 300, 54, fill=ACC)
        d.text((548, by + 11), "PNG 이미지 저장 ↓", font=font(26), fill=(10, 14, 24))

def scene8(d, t):  # 엔딩 루프
    lt = t - 66
    cx, cy, r = 640, 300, 128
    for i in range(3):
        a0 = math.radians(lt * 50 + i * 120)
        d.arc([cx - r, cy - r, cx + r, cy + r], math.degrees(a0), math.degrees(a0) + 86, fill=[ACC, GOOD, WARN][i], width=14)
    labels = ["미션 실행", "다음 주 재측정", "승패 판정"]
    for i, lb in enumerate(labels):
        a = math.radians(lt * 50 + i * 120 + 43)
        x, y = cx + (r + 88) * math.cos(a), cy + (r + 62) * math.sin(a)
        f = font(27); tw = d.textlength(lb, font=f)
        d.text((x - tw / 2, y - 16), lb, font=f, fill=INK)
    d.text((cx - 88, cy - 26), "주간 루프", font=font(40), fill=INK)
    if lt > 2.0:
        s = "뺏긴 질문 되찾기 — 출처: GenRank.com"
        f = font(36); tw = d.textlength(s, font=f)
        d.text(((W - tw) / 2, 540), s, font=f, fill=ACC)

SCENES = [(0, 6, scene1), (6, 14, scene2), (14, 26, scene3), (26, 34, scene4),
          (34, 46, scene5), (46, 56, scene6), (56, 66, scene7), (66, 72, scene8)]

def main():
    proc = subprocess.Popen(
        ["ffmpeg", "-y", "-v", "error", "-f", "rawvideo", "-pix_fmt", "rgb24",
         "-s", f"{W}x{H}", "-r", str(FPS), "-i", "-",
         "-c:v", "libx264", "-preset", "medium", "-crf", "19", "-pix_fmt", "yuv420p",
         "-movflags", "+faststart", OUT], stdin=subprocess.PIPE)
    for frame in range(DUR * FPS):
        t = frame / FPS
        img = Image.new("RGB", (W, H), BG)
        d = ImageDraw.Draw(img)
        for s, e, fn in SCENES:
            if s <= t < e:
                fn(d, t); break
        base(d, t)
        proc.stdin.write(img.tobytes())
    proc.stdin.close(); proc.wait()
    print("rc", proc.returncode, "->", OUT)
    # SRT
    def ts(x): return f"00:{int(x)//60:02d}:{x%60:06.3f}".replace(".", ",")
    srt = OUT.rsplit(".", 1)[0] + ".srt"
    with open(srt, "w", encoding="utf-8") as fh:
        for i, (s, e, c) in enumerate(CAPTIONS, 1):
            fh.write(f"{i}\n{ts(s)} --> {ts(e)}\n{c}\n\n")
    print("srt ->", srt)

if __name__ == "__main__":
    main()
