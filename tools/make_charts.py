#!/usr/bin/env python3
"""문서에 들어가는 차트(SVG)를 만든다. 표준 라이브러리만 쓴다.

    python3 tools/make_charts.py      # images/*.svg, images/*-dark.svg (한국어)
                                      # images/en/*.svg, images/en/*-dark.svg (English)

밝은 판과 어두운 판을 함께 만들고, 문서에서는 <picture>로 GitHub 테마에 맞춰 고른다.
수치는 data/ 와 docs/ 본문에 적힌 실측값이다.
"""
import csv
import os
from html import escape

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
OUT = os.path.join(ROOT, "images")

THEMES = {
    "light": dict(t1="#191919", t2="#666666", grid="#e6e6e6", base="#bdbdbd",
                  blue="#257de0", orange="#f47230", aqua="#00b894", violet="#6a4ce2",
                  gray="#b8b8b8", wash=0.10, track="#f2f2f2"),
    "dark": dict(t1="#efefef", t2="#9c9c9c", grid="#30363d", base="#555555",
                 blue="#338ced", orange="#e76624", aqua="#00a888", violet="#9887ef",
                 gray="#5c5c5c", wash=0.16, track="#21262d"),
}
FONT = "Pretendard, 'Apple SD Gothic Neo', 'Noto Sans KR', 'Malgun Gothic', sans-serif"

LANG = "ko"

# English labels for the en/ variants. Exact strings first, then patterns.
EN = {
    "한 요청 생성 속도 (토큰/초)": "Single-stream generation speed (tok/s)",
    "GPU1 RTX PRO 5000 48GB 한 장 · 짧은 글 1,024토큰 생성 · 각 모델의 가장 빠른 실사용 설정": "One RTX PRO 5000 48GB · 1,024-token output · fastest practical config per model",
    "NVFP4 · CUDA 그래프": "NVFP4 · CUDA graphs",
    "Qwen3.8-27B는 같은 장비에서 CUDA 그래프를 끄면 약 19토큰/초였다. 측정 스크립트는 모델마다 조금씩 다르다(본문 참고).": "Qwen3.8-27B ran at ~19 tok/s with CUDA graphs off. Measurement scripts differ slightly per model (see text).",
    "동시 8개 요청의 합계 생성 속도 (토큰/초)": "Aggregate generation speed, 8 concurrent requests (tok/s)",
    "같은 GPU 한 장 · 요청마다 1,024토큰": "Same single GPU · 1,024 tokens per request",
    "Qwen3.8-27B는 동시 처리 측정 기록이 없다.": "No concurrency measurement exists for Qwen3.8-27B.",
    "한국어 10문항을 모두 답하는 데 걸린 시간 (초)": "Time to answer all 10 Korean questions (s)",
    "같은 문항 · 온도 0.6 · 생각 켬 · 한 문항씩 차례로": "Same questions · temperature 0.6 · thinking on · one at a time",
    "2문항은 한도 32K로 다시": "2 items re-run with a 32K limit",
    "Qwen3.8-27B는 이메일 한 통에 14분, 맞춤법 문항은 끝내 답을 내지 못했다.": "Qwen3.8-27B spent 14 min on one email and never answered the spelling item.",
    "긴 코드 묶음 질문: 입력 길이와 답까지 걸린 시간": "Long code-dump questions: input length vs. time to answer",
    "같은 문제 3개(계산 추적·버그 수정·호출 위치 찾기) · 점은 모두 3/3 정답 · 토큰 수는 모델마다 토크나이저가 달라 조금 다르다": "Same 3 questions (trace a value, fix a bug, find call sites) · every point scored 3/3 · token counts differ slightly by tokenizer",
    "입력 토큰": "input tokens",
    "초": "s",
    "Qwen3.8-27B 한계 262K": "Qwen3.8-27B limit 262K",
    "신의눈 운영 중 Qwen4 출력 속도 (시간 평균, 토큰/초)": "Qwen4 output rate in production (hourly mean, tok/s)",
    "2026-12-06 06시 ~ 12-11 09시 · 한 시간 동안 받은 출력 토큰 ÷ 3,600 · 생각 토큰 포함 · 0은 그 시간 호출 없음": "2026-12-06 06:00 – 12-11 09:00 KST · output tokens per hour ÷ 3,600 · includes thinking · 0 = no calls that hour",
    "선별 triage": "triage", "심층 조사원": "deep-research agent", "추출 extract": "extract",
    "집중 확장 dive": "dive", "공시 검토": "filing review", "전략 점검 director": "director", "분석 analyze": "analyze",
    "한국어 답에 중국어 등 외국 문자가 섞여 고쳐야 했던 비율 (%)": "Share of Korean answers that needed foreign-script fixes (%)",
    "신의눈 실운영 · 위에서 아래로 출력이 길어진다 · 고치기 호출 수 ÷ 원래 호출 수": "Production · output gets longer top to bottom · fix calls ÷ original calls",
    "한 답에 여러 곳이 섞여도 고치기는 한 번 부른다. 고친 곳 40,319곳 중 남은 곳은 11곳뿐(99.97%).": "One fix call per answer however many spots. Of 40,319 spots, only 11 were left unfixed (99.97%).",
    "MTP 추측 토큰 3개의 위치별 채택률 (%)": "MTP draft acceptance by position (%)",
    "vLLM 지표 · 12-10 재시작 뒤 누적 · 추측 1,447만 토큰": "vLLM metrics · cumulative since 12-10 restart · 14.47M draft tokens",
    "첫째 추측": "1st draft", "둘째 추측": "2nd draft", "셋째 추측": "3rd draft",
    "한 번의 계산으로 평균 2.43토큰을 내는 셈이다(1 + 채택 1.43).": "On average each forward pass emits 2.43 tokens (1 + 1.43 accepted).",
    "가중치": "weights", "KV 캐시": "KV cache", "기타": "other",
    "본체 RAM 96GB": "Host RAM 96GB", "n-gram 표(고정)": "n-gram table (pinned)", "그 밖 Qwen4": "other Qwen4",
    "Qwen4가 차지하는 메모리 (GiB)": "Memory taken by Qwen4 (GiB)",
    "vLLM 시작 기록 · gpuq 실측 · max-num-seqs 32 기준": "vLLM startup log · scheduler measurement · max-num-seqs 32",
    "n-gram 표는 SSD로 옮길 수도 있다(disk_offload) — 그때 RAM은 약 5GiB + 회수 가능한 파일 캐시.": "The n-gram table can move to SSD (disk_offload) — then RAM is ~5GiB + reclaimable page cache.",
    "생각을 켜면 얼마나 느려지나 — 응답 시간 중앙값 (초)": "Cost of thinking — median response time (s)",
    "신의눈 실운영 87,680회 · 생각 끔 80,648회 / 켬 6,763회": "87,680 production calls · thinking off 80,648 / on 6,763",
    "생각 끔": "thinking off", "생각 켬": "thinking on",
    "켠 쪽은 계획·전략·분석처럼 원래 긴 일이 많아 일의 종류 차이도 섞여 있다.": "Thinking-on calls are mostly long tasks (planning, strategy, analysis), so task type is mixed in.",
}
EN_RE = [
    (r"^1개당 약 (\d+)$", r"≈\1 per stream"),
    (r"^평균 출력 ([\d,]+)토큰$", r"avg output \1 tok"),
    (r"^([\d,.]+)초$", r"\1 s"),
    (r"^(.+) · ([\d,.]+)초$", r"\1 · \2 s"),
    (r"^최고 ([\d,]+) \((\d+)/(\d+) (\d+)시\)$", r"peak \1 (\2/\3 \4:00)"),
    (r"^(.+) (\d+\.\d) / ([\d.]+)$", r"\1 \2 / \3"),
]


def T(text):
    if LANG == "ko":
        return text
    import re as _re
    t = str(text)
    if t in EN:
        return EN[t]
    for pat, rep in EN_RE:
        if _re.match(pat, t):
            return _re.sub(pat, rep, t)
    m = _re.match(r"^(.*?) ([\d.]+)$", t)          # 「가중치 24.8」 같은 칸 이름 + 값
    if m and m.group(1) in EN:
        return f"{EN[m.group(1)]} {m.group(2)}"
    if _re.search("[가-힣]", t):
        raise SystemExit(f"번역 없음: {t}")
    return t


def fmt(v, dec=0):
    if isinstance(v, str):
        return v
    s = f"{v:,.{dec}f}"
    return s


class Svg:
    def __init__(self, w, h, th):
        self.w, self.h, self.th, self.parts = w, h, th, []

    def add(self, s):
        self.parts.append(s)

    def text(self, x, y, s, size=13, color="t1", anchor="start", weight=400):
        c = self.th.get(color, color)
        self.add(f'<text x="{x:.1f}" y="{y:.1f}" font-size="{size}" fill="{c}" '
                 f'text-anchor="{anchor}" font-weight="{weight}">{escape(T(s))}</text>')

    def line(self, x1, y1, x2, y2, color="grid", width=1, dash=None):
        c = self.th.get(color, color)
        d = f' stroke-dasharray="{dash}"' if dash else ""
        self.add(f'<line x1="{x1:.1f}" y1="{y1:.1f}" x2="{x2:.1f}" y2="{y2:.1f}" stroke="{c}" '
                 f'stroke-width="{width}"{d}/>')

    def hbar(self, x, y, w, h, color):
        """왼쪽(기준선)은 각지고 오른쪽 끝만 4px 둥근 막대."""
        c = self.th.get(color, color)
        if w <= 0:
            return
        r = min(4, w, h / 2)
        self.add(f'<path d="M{x:.1f},{y:.1f} h{w - r:.1f} a{r},{r} 0 0 1 {r},{r} v{h - 2 * r:.1f} '
                 f'a{r},{r} 0 0 1 -{r},{r} h-{w - r:.1f} z" fill="{c}"/>')

    def vbar(self, x, y_base, w, h, color):
        c = self.th.get(color, color)
        if h <= 0:
            return
        r = min(4, h, w / 2)
        y = y_base - h
        self.add(f'<path d="M{x:.1f},{y_base:.1f} v-{h - r:.1f} a{r},{r} 0 0 1 {r},-{r} h{w - 2 * r:.1f} '
                 f'a{r},{r} 0 0 1 {r},{r} v{h - r:.1f} z" fill="{c}"/>')

    def dot(self, x, y, color, r=4.5):
        c = self.th.get(color, color)
        self.add(f'<circle cx="{x:.1f}" cy="{y:.1f}" r="{r + 2}" fill="var(--bg, none)"/>')
        self.add(f'<circle cx="{x:.1f}" cy="{y:.1f}" r="{r}" fill="{c}"/>')

    def save(self, name):
        body = "\n".join(self.parts)
        svg = (f'<svg xmlns="http://www.w3.org/2000/svg" width="{self.w}" height="{self.h}" '
               f'viewBox="0 0 {self.w} {self.h}" font-family="{FONT}">\n{body}\n</svg>\n')
        d = OUT if LANG == "ko" else os.path.join(OUT, "en")
        os.makedirs(d, exist_ok=True)
        with open(os.path.join(d, name), "w", encoding="utf-8") as f:
            f.write(svg)


def header(s, title, sub=None):
    s.text(24, 34, title, size=17, weight=700)
    if sub:
        s.text(24, 56, sub, size=12.5, color="t2")


def nice_ticks(vmax, n=5):
    raw = vmax / n
    mag = 10 ** len(str(int(raw))) / 10 if raw >= 1 else 1
    for m in (1, 2, 2.5, 5, 10):
        step = m * mag
        if vmax / step <= n:
            break
    ticks, v = [], 0
    while v <= vmax + 1e-9:
        ticks.append(v)
        v += step
    return ticks


def hbar_chart(name, title, sub, rows, vmax=None, unit="", note=None, label_w=190, w=760, dec=0):
    """rows: (라벨, 값, 색, 보조 라벨 또는 None)"""
    for mode, th in THEMES.items():
        bar_h, gap = 22, 18
        top = 84 if sub else 64
        h = top + len(rows) * (bar_h + gap) + (64 if note else 40)
        s = Svg(w, h, th)
        header(s, title, sub)
        vm = vmax or max(r[1] for r in rows) * 1.18
        x0, x1 = 24 + label_w, w - 90
        scale = (x1 - x0) / vm
        for t in nice_ticks(vm):
            x = x0 + t * scale
            if x > x1 + 1:
                continue
            s.line(x, top - 8, x, top + len(rows) * (bar_h + gap) - gap + 8)
            s.text(x, top + len(rows) * (bar_h + gap) + 14, fmt(t), size=11, color="t2", anchor="middle")
        for i, (lab, val, col, extra) in enumerate(rows):
            y = top + i * (bar_h + gap)
            s.text(x0 - 12, y + bar_h / 2 + 5, lab, size=13, anchor="end")
            s.hbar(x0, y, max(val * scale, 2), bar_h, col)
            vlabel = fmt(val, dec) + unit
            s.text(x0 + val * scale + 8, y + bar_h / 2 + 5, vlabel, size=13, weight=600)
            if extra:
                s.text(x0 - 12, y + bar_h + 12, extra, size=10.5, color="t2", anchor="end")
        s.line(x0, top - 8, x0, top + len(rows) * (bar_h + gap) - gap + 8, color="base")
        if note:
            s.text(24, h - 16, note, size=11, color="t2")
        s.save(name + ("" if mode == "light" else "-dark") + ".svg")


def speed_single():
    hbar_chart("speed-single", "한 요청 생성 속도 (토큰/초)",
               "GPU1 RTX PRO 5000 48GB 한 장 · 짧은 글 1,024토큰 생성 · 각 모델의 가장 빠른 실사용 설정",
               [("Qwen3.8-27B", 66.7, "orange", "NVFP4 · CUDA 그래프"),
                ("Inkling 2 Mini", 143, "aqua", "NVFP4 · CUDA 그래프"),
                ("Qwen4 W4A4 (12-04~)", 203, "violet", "NVFP4 · MTP 3"),
                ("Qwen4 W4A16 (12-07~)", 247, "blue", "NVFP4A16 · MTP 3")],
               vmax=280, note="Qwen3.8-27B는 같은 장비에서 CUDA 그래프를 끄면 약 19토큰/초였다. 측정 스크립트는 모델마다 조금씩 다르다(본문 참고).")


def speed_concurrent():
    hbar_chart("speed-concurrent", "동시 8개 요청의 합계 생성 속도 (토큰/초)",
               "같은 GPU 한 장 · 요청마다 1,024토큰",
               [("Inkling 2 Mini", 340, "aqua", "1개당 약 43"),
                ("Qwen4 W4A4", 1025, "violet", "1개당 약 131"),
                ("Qwen4 W4A16", 1178, "blue", "1개당 약 152")],
               vmax=1300, note="Qwen3.8-27B는 동시 처리 측정 기록이 없다.")


def ko_time():
    hbar_chart("ko10-time", "한국어 10문항을 모두 답하는 데 걸린 시간 (초)",
               "같은 문항 · 온도 0.6 · 생각 켬 · 한 문항씩 차례로",
               [("Qwen3.8-27B", 1609, "orange", "2문항은 한도 32K로 다시"),
                ("Inkling 2 Mini", 408, "aqua", None),
                ("Qwen4 W4A16", 130, "blue", None)],
               vmax=1800, unit="초", note="Qwen3.8-27B는 이메일 한 통에 14분, 맞춤법 문항은 끝내 답을 내지 못했다.")


def longctx():
    pts = {
        "Qwen3.8-27B": ("orange", [(33899, 156), (128263, 174), (248839, 290)]),
        "Inkling 2 Mini": ("aqua", [(40264, 63), (162071, 95), (313462, 167), (638576, 295), (1021731, 685)]),
        "Qwen4-35B-A3B": ("blue", [(33871, 6.3), (807203, 64.9), (995363, 105.1)]),
    }
    for mode, th in THEMES.items():
        w, h = 760, 400
        s = Svg(w, h, th)
        header(s, "긴 코드 묶음 질문: 입력 길이와 답까지 걸린 시간",
               "같은 문제 3개(계산 추적·버그 수정·호출 위치 찾기) · 점은 모두 3/3 정답 · 토큰 수는 모델마다 토크나이저가 달라 조금 다르다")
        x0, x1, y0, y1 = 80, w - 40, h - 60, 90
        xmax, ymax = 1_050_000, 750
        X = lambda v: x0 + v / xmax * (x1 - x0)
        Y = lambda v: y0 - v / ymax * (y0 - y1)
        for t in range(0, 751, 150):
            s.line(x0, Y(t), x1, Y(t))
            s.text(x0 - 8, Y(t) + 4, f"{t}", size=11, color="t2", anchor="end")
        for t in (0, 250_000, 500_000, 750_000, 1_000_000):
            s.text(X(t), y0 + 18, f"{t // 1000:,}K" if t else "0", size=11, color="t2", anchor="middle")
        s.text(x0 + (x1 - x0) / 2, y0 + 40, "입력 토큰", size=11.5, color="t2", anchor="middle")
        s.text(26, y1 - 14, "초", size=11.5, color="t2")
        # Qwen3.8 한계선
        s.line(X(262144), y1, X(262144), y0, color="orange", width=1)
        s.text(X(262144) + 6, y1 + 12, "Qwen3.8-27B 한계 262K", size=11, color="t2")
        s.line(x0, y0, x1, y0, color="base")
        for name, (col, p) in pts.items():
            d = " ".join(f"{'M' if i == 0 else 'L'}{X(a):.1f},{Y(b):.1f}" for i, (a, b) in enumerate(p))
            s.add(f'<path d="{d}" fill="none" stroke="{th[col]}" stroke-width="2" stroke-linejoin="round" stroke-linecap="round"/>')
            for a, b in p:
                s.add(f'<circle cx="{X(a):.1f}" cy="{Y(b):.1f}" r="6" fill="none" stroke="none"/>')
                s.add(f'<circle cx="{X(a):.1f}" cy="{Y(b):.1f}" r="4.5" fill="{th[col]}"/>')
        s.text(X(248839) - 8, Y(290) - 10, "249K · 290초", size=11.5, anchor="end")
        s.text(X(1021731) - 10, Y(685) + 4, "1.02M · 685초", size=11.5, anchor="end")
        s.text(X(33871) + 10, Y(6.3) - 8, "34K · 6초", size=11.5)
        s.text(X(807203) - 6, Y(64.9) - 10, "807K · 65초", size=11.5, anchor="end")
        s.text(X(995363) - 6, Y(105.1) - 12, "995K · 105초", size=11.5, anchor="end")
        # 범례
        lx = w - 270
        for i, (name, (col, _)) in enumerate(pts.items()):
            yy = 76 + i * 18
            s.line(lx, yy - 4, lx + 18, yy - 4, color=col, width=2)
            s.text(lx + 24, yy, name, size=12)
        s.save("longctx" + ("" if mode == "light" else "-dark") + ".svg")


def hourly():
    rows = list(csv.DictReader(open(os.path.join(ROOT, "data", "ase_hourly.csv"), encoding="utf-8")))
    vals = [int(r["out_tok_per_s"]) for r in rows]
    for mode, th in THEMES.items():
        w, h = 760, 330
        s = Svg(w, h, th)
        header(s, "신의눈 운영 중 Qwen4 출력 속도 (시간 평균, 토큰/초)",
               "2026-12-06 06시 ~ 12-11 09시 · 한 시간 동안 받은 출력 토큰 ÷ 3,600 · 생각 토큰 포함 · 0은 그 시간 호출 없음")
        x0, x1, y0, y1 = 64, w - 30, h - 52, 80
        ymax = 1500
        X = lambda i: x0 + i / (len(vals) - 1) * (x1 - x0)
        Y = lambda v: y0 - v / ymax * (y0 - y1)
        for t in range(0, 1501, 500):
            s.line(x0, Y(t), x1, Y(t))
            s.text(x0 - 8, Y(t) + 4, f"{t:,}", size=11, color="t2", anchor="end")
        for i, r in enumerate(rows):
            if r["hour_kst"][11:13] == "00":
                s.line(X(i), y0, X(i), y0 + 5, color="base")
                s.text(X(i), y0 + 19, r["hour_kst"][5:10].replace("-", "/"), size=11, color="t2", anchor="middle")
        d = " ".join(f"{'M' if i == 0 else 'L'}{X(i):.1f},{Y(v):.1f}" for i, v in enumerate(vals))
        s.add(f'<path d="{d} L{X(len(vals) - 1):.1f},{y0} L{X(0):.1f},{y0} z" fill="{th["blue"]}" fill-opacity="{th["wash"]}"/>')
        s.add(f'<path d="{d}" fill="none" stroke="{th["blue"]}" stroke-width="2" stroke-linejoin="round"/>')
        s.line(x0, y0, x1, y0, color="base")
        imax = max(range(len(vals)), key=lambda i: vals[i])
        s.add(f'<circle cx="{X(imax):.1f}" cy="{Y(vals[imax]):.1f}" r="4.5" fill="{th["blue"]}"/>')
        hh = rows[imax]["hour_kst"]
        s.text(X(imax) + 8, Y(vals[imax]) - 6, f"최고 {vals[imax]:,} ({hh[5:7]}/{hh[8:10]} {hh[11:13]}시)", size=11.5, weight=600)
        s.save("ase-hourly" + ("" if mode == "light" else "-dark") + ".svg")


def mix_rate():
    # (용도, 평균 출력 토큰, 기본 호출 수, 한자 고치기 호출 수)
    data = [("선별 triage", 315, 17654, 1013), ("심층 조사원", 953, 1754, 169),
            ("추출 extract", 2469, 40042, 16548), ("집중 확장 dive", 8154, 825, 567),
            ("공시 검토", 11180, 1871, 1209), ("전략 점검 director", 15752, 790, 720),
            ("분석 analyze", 24575, 446, 305)]
    rows = [(f"{n}", round(k / b * 100), "blue", f"평균 출력 {o:,}토큰") for n, o, b, k in data]
    hbar_chart("mix-rate", "한국어 답에 중국어 등 외국 문자가 섞여 고쳐야 했던 비율 (%)",
               "신의눈 실운영 · 위에서 아래로 출력이 길어진다 · 고치기 호출 수 ÷ 원래 호출 수",
               rows, vmax=100, unit="%", label_w=170,
               note="한 답에 여러 곳이 섞여도 고치기는 한 번 부른다. 고친 곳 40,319곳 중 남은 곳은 11곳뿐(99.97%).")


def mtp():
    hbar_chart("mtp-accept", "MTP 추측 토큰 3개의 위치별 채택률 (%)",
               "vLLM 지표 · 12-10 재시작 뒤 누적 · 추측 1,447만 토큰",
               [("첫째 추측", 84.1, "blue", None), ("둘째 추측", 43.6, "blue", None), ("셋째 추측", 15.2, "blue", None)],
               vmax=100, unit="%", dec=1, label_w=110,
               note="한 번의 계산으로 평균 2.43토큰을 내는 셈이다(1 + 채택 1.43).")


def memory():
    """GPU1 VRAM과 본체 RAM 안에서 Qwen4가 차지하는 몫."""
    bars = [
        ("GPU1 VRAM 48GB", 47.8, [("가중치", 24.8, "blue"), ("KV 캐시", 16.6, "aqua"), ("기타", 2.1, "violet")]),
        ("본체 RAM 96GB", 91.9, [("n-gram 표(고정)", 20.5, "blue"), ("그 밖 Qwen4", 16.5, "violet")]),
    ]
    for mode, th in THEMES.items():
        w, h = 760, 250
        s = Svg(w, h, th)
        header(s, "Qwen4가 차지하는 메모리 (GiB)", "vLLM 시작 기록 · gpuq 실측 · max-num-seqs 32 기준")
        x0, x1 = 170, w - 30
        for i, (lab, tot, segs) in enumerate(bars):
            y = 96 + i * 66
            scale = (x1 - x0) / tot
            s.text(x0 - 12, y + 16, lab, size=13, anchor="end")
            s.add(f'<rect x="{x0}" y="{y}" width="{x1 - x0}" height="24" rx="4" fill="{th["track"]}"/>')
            x = x0
            for name, v, col in segs:
                ww = v * scale
                s.add(f'<rect x="{x:.1f}" y="{y}" width="{max(ww - 2, 1):.1f}" height="24" fill="{th[col]}"/>')
                if ww > 70:
                    lbl = escape(T(name + ' ' + str(v)))
                    s.add(f'<text x="{x + 8:.1f}" y="{y + 16.5:.1f}" font-size="12" fill="#ffffff" font-weight="600">{lbl}</text>')
                else:
                    s.text(x + ww / 2, y + 40, f"{name} {v}", size=11, color="t2", anchor="middle")
                x += ww
            used = sum(v for _, v, _ in segs)
            s.text(x1, y - 6, f"Qwen4 {used:.1f} / {tot}", size=11.5, color="t2", anchor="end")
        s.text(24, h - 14, "n-gram 표는 SSD로 옮길 수도 있다(disk_offload) — 그때 RAM은 약 5GiB + 회수 가능한 파일 캐시.", size=11, color="t2")
        s.save("memory" + ("" if mode == "light" else "-dark") + ".svg")


def think_latency():
    hbar_chart("think-latency", "생각을 켜면 얼마나 느려지나 — 응답 시간 중앙값 (초)",
               "신의눈 실운영 87,680회 · 생각 끔 80,648회 / 켬 6,763회",
               [("생각 끔", 3.5, "aqua", "평균 출력 1,338토큰"), ("생각 켬", 83.7, "blue", "평균 출력 8,387토큰")],
               vmax=100, unit="초", dec=1, label_w=110,
               note="켠 쪽은 계획·전략·분석처럼 원래 긴 일이 많아 일의 종류 차이도 섞여 있다.")


if __name__ == "__main__":
    os.makedirs(OUT, exist_ok=True)
    for LANG in ("ko", "en"):
        for f in (speed_single, speed_concurrent, ko_time, longctx, hourly, mix_rate, mtp, memory, think_latency):
            f()
    print("ok", sorted(os.listdir(OUT)))
