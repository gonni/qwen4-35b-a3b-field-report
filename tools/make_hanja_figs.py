#!/usr/bin/env python3
"""8장(한자 제거) 그림을 만든다. 표준 라이브러리만 쓴다.

    python3 tools/make_hanja_figs.py     # images/hanja-*.svg

수치는 신의눈 운영 기록(2026-12-06 ~ 12-14)이다. 그리기 도구는 make_charts.py 의 것을 그대로 쓴다.
"""
import os
import sys
from html import escape

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import make_charts as mc  # noqa: E402

TH = mc.THEMES["light"]
RED, GREEN = "#d63a3a", "#0a8a5f"


def rich(s, x, y, parts, size=15, anchor="start"):
    """parts: (글, 색 또는 None) — 한 줄 안에서 일부만 색을 바꾼다."""
    spans = "".join(
        f'<tspan fill="{c}" font-weight="700">{escape(t)}</tspan>' if c else escape(t) for t, c in parts)
    s.add(f'<text x="{x}" y="{y}" font-size="{size}" fill="{TH["t1"]}" text-anchor="{anchor}">{spans}</text>')


def box(s, x, y, w, h, fill="#f6f8fa", stroke="#d0d7de"):
    s.add(f'<rect x="{x}" y="{y}" width="{w}" height="{h}" rx="8" fill="{fill}" stroke="{stroke}"/>')


def step(s, x, y, n, title, color):
    s.add(f'<circle cx="{x + 13}" cy="{y - 5}" r="13" fill="{color}"/>')
    s.text(x + 13, y, str(n), size=14, color="#ffffff", anchor="middle", weight=700)
    s.text(x + 34, y, title, size=15, weight=700)


def arrow(s, x, y1, y2):
    s.line(x, y1, x, y2 - 6, color="base", width=2)
    s.add(f'<path d="M{x - 6},{y2 - 8} L{x},{y2} L{x + 6},{y2 - 8} z" fill="{TH["base"]}"/>')


def flow():
    w, h = 820, 560
    s = mc.Svg(w, h, TH)
    mc.header(s, "한 문장이 고쳐지는 과정", "실제 기록에 자주 나온 낱말로 만든 예")
    L = 32

    step(s, L, 100, 1, "Qwen4가 쓴 답", RED)
    box(s, L, 112, w - 2 * L, 44)
    rich(s, L + 16, 140, [("이 계약은 ", None), ("法人", RED), (" 명의로 ", None), ("同日", RED),
                          (" 체결되었고, 시장 반응은 ", None), ("值得关注", RED), (" 수준이었다.", None)])
    arrow(s, w / 2, 160, 192)

    step(s, L, 216, 2, "코드가 섞인 낱말만 뽑는다", "#666666")
    s.text(L + 34, 238, "문장은 보내지 않는다 — 「다시 써라」고 하면 같은 문장을 그대로 돌려줬다", size=12.5, color="t2")
    x = L + 34
    for word in ("法人", "同日", "值得关注"):
        bw = 24 + 17 * len(word)
        box(s, x, 252, bw, 32, fill="#fdecec", stroke=RED)
        s.text(x + bw / 2, 273, word, size=15, color=RED, anchor="middle", weight=700)
        x += bw + 12
    arrow(s, w / 2, 290, 322)

    step(s, L, 346, 3, "Qwen4가 낱말마다 한국어 대응을 답한다", "#257de0")
    s.text(L + 34, 368, "답 칸은 「한글·숫자·영문만」으로 묶여 있어 한자를 쓸 수 없다(정규식 스키마)", size=12.5, color="t2")
    x = L + 34
    for a, b in (("法人", "법인"), ("同日", "같은 날"), ("值得关注", "주목할 만한")):
        bw = 70 + 17 * (len(a) + len(b))
        box(s, x, 382, bw, 32, fill="#eef5fd", stroke="#257de0")
        rich(s, x + bw / 2, 403, [(a, RED), ("  →  ", None), (b, GREEN)], anchor="middle")
        x += bw + 12
    arrow(s, w / 2, 420, 452)

    step(s, L, 476, 4, "코드가 그 자리에 바꿔 넣는다", GREEN)
    box(s, L, 488, w - 2 * L, 44, fill="#eaf7f1", stroke=GREEN)
    rich(s, L + 16, 516, [("이 계약은 ", None), ("법인", GREEN), (" 명의로 ", None), ("같은 날", GREEN),
                          (" 체결되었고, 시장 반응은 ", None), ("주목할 만한", GREEN), (" 수준이었다.", None)])
    s.text(w - L, 548, "나머지 글자는 손대지 않는다 — 사실·숫자·문서 번호가 바뀔 일이 없다", size=11.5, color="t2", anchor="end")
    s.save("hanja-flow.svg")


def rate():
    # (용도, 본 호출 수, 고치기 호출 수) — llm_call 표, 2026-12-06 ~ 12-14
    data = [("선별", 24222, 1546), ("추출", 67182, 25404), ("보고서", 205, 101),
            ("공시 검토", 2614, 1693), ("분석", 643, 440), ("전략 점검", 1119, 1001)]
    rows = [(n, round(k / b * 100), "blue", None) for n, b, k in data]
    mc.hbar_chart("hanja-rate", "한자가 섞여 고쳐야 했던 답의 비율 (%)",
                  "신의눈 실운영 · 짧게 답하는 일(선별·추출)보다 길게 쓰는 일에서 더 자주 섞인다",
                  rows, vmax=100, unit="%", label_w=110,
                  note="전체로는 답 3개 중 1개꼴. 섞인 곳 63,233곳 중 끝내 못 고친 곳은 19곳(99.97% 고침).")


def top_words():
    data = [("同日 → 같은 날", 1284), ("法人 → 법인", 742), ("无任何 → 어떤 것도 없는", 487),
            ("本人的 → 본인의", 410), ("值得关注 → 주목할 만하다", 408), ("同年 → 같은 해", 388),
            ("参考价值 → 참고 가치", 360), ("公司的 → 회사의", 306), ("是否存在 → 존재하는지 여부", 302),
            ("として → 로서", 188)]
    rows = [(n, v, "orange", None) for n, v in data]
    mc.hbar_chart("hanja-top-words", "가장 자주 섞인 낱말 (횟수)",
                  "2026-12-06 ~ 12-14 · 한국어에도 있는 말(법인·같은 날)을 중국 글자로 쓰는 일이 많다",
                  rows, unit="번", label_w=230)


if __name__ == "__main__":
    mc.LANG = "ko"
    flow()
    rate()
    top_words()
    print("ok")
