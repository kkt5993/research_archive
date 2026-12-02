# -*- coding: utf-8 -*-
"""업종별 현역 애널리스트의 매출액·영업이익 추정 오차 순위 문서를 만든다.

입력: 애널리스트_정확도_가중컨센.py 를 --metric op_income / revenue, --qfrom 4Q23 으로 돌린 결과 JSON 2개,
      업종 종목 리포트의 '이름 칸 기준' 마지막 발간일 JSON.
    python3 _scripts/애널리스트_추정오차_순위문서.py OP.json REV.json NAME_LAST.json OUT.md

현역 = 업종 종목 리포트가 ACTIVE_FROM 이후 1건 이상. 신원은 이메일 기준(채점 결과의 표시 이름).
원장 이름 칸과 이메일이 어긋나는 사람은 ALIAS 로 실제 이름을 붙이고, 그 경우 이름 칸 발간일은 쓰지 않는다.
"""
import json
import statistics as st
import sys

ACTIVE_FROM = "2026-09-01"
# 채점 결과 표시 이름 → (실제 이름, 이름 칸 발간일을 현역 판정에 써도 되나)
ALIAS = {
    "고서영": ("한승한", True),            # 이메일 shane.han(SK 조선). 원장 이름 칸은 공동 작성자
    "경민정(songyi.bae)": ("배송이", False),  # 이메일 songyi.bae(미래에셋 화장품). 이름 칸 '경민정'은 다른 사람
    "정해창(jeeeun.lee)": ("이지은", False),  # 이메일 jeeeun.lee(대신 인터넷·게임)
    "강석오(sokang)": ("강석오", True),
    "한유정(yujung.han)": ("한유정", True),
    "변용진(yongjin.byun)": ("변용진", True),
    "정한솔(hansol.jung)": ("정한솔", False),
}
SECT = {"조선": "조선", "화장품": "화장품(미용기기·미용의료 제외)", "인터넷게임": "인터넷·게임"}

op, rev, name_last = (json.load(open(p, encoding="utf-8")) for p in sys.argv[1:4])
OUT = sys.argv[4]


def who(label):
    return ALIAS.get(label, (label, True))


def last_seen(sec, r):
    name, use_raw = who(r["analyst"])
    raw = r["analyst"].split("(")[0]
    cands = [r.get("last_pub")]
    if use_raw:
        cands.append(name_last.get(sec, {}).get(raw))
    cands = [x for x in cands if x]
    return max(cands) if cands else None


def fmt_rel(x):
    v = round(x * 100, 1)
    if v == 0:
        return "동료와 같음"
    return f"{abs(v):.1f}%p {'작음' if v < 0 else '큼'}"


lines = [
    "# 애널리스트 추정 오차 순위 — 매출액·영업이익, 최근 3년, 현역만 (2026-12-02)",
    "",
    "> **결론.** 세 업종 모두 영업이익 순위와 매출액 순위가 다르다. 영업이익을 잘 맞힌 사람이 매출액도 잘 맞힌 경우는 조선의 이한결·한승한, 인터넷·게임의 이준호·정의훈·남효지다.",
    "> 화장품은 두 순위가 거의 뒤집힌다. 영업이익 1–2위 권우정·형권훈이 매출액에선 3·5위이고, 영업이익 꼴찌 박현진이 매출액 1위다.",
    "> 종합 1위는 조선 한승한(SK), 화장품 권우정(교보), 인터넷·게임 이준호(하나)다.",
    "> 주의: 화장품은 현역 5명의 매출액 오차가 0.4%p 안에 몰려 있다. 표준화하면 이 작은 차이가 커진다. 박현진(신한)의 종합 2위는 매출액 채점 10건에서 나온 것이라 영업이익 순위(5위)를 함께 본다.",
    "> 업종마다 종목 난이도가 달라 업종을 섞은 한 줄 순위는 만들지 않았다.",
    "",
    "종합 순위 = 영업이익·매출액 동료 대비 오차를 업종 안 현역끼리 각각 표준화(평균 0, 표준편차 1)해 같은 비중으로 평균한 값. 매출 오차는 폭이 좁아 그대로 더하면 영업이익만 반영되기 때문이다.",
    "",
    "## 기준",
    "",
    "| 항목 | 내용 |",
    "|---|---|",
    "| 채점 기간 | 4Q23–3Q26, 12개 분기(최근 3년) |",
    "| 채점 대상 | 원장 `report_estimates` 분기 매출액·영업이익 추정(E·F). 실적은 DART 분기 연결 |",
    "| 쓰는 추정 | 분기말 92일 전부터 그 분기 실적 발표일 전날까지, 애널리스트별 마지막 1건 |",
    "| 오차 | APE(절대 오차율, 추정과 실적의 차이 ÷ 실적). 영업이익은 분모를 매출의 2% 이상으로 둔다(적자 근처 폭발 방지). 1.0에서 자른다 |",
    "| 동료 대비 오차 | 내 APE − 같은 종목·분기 추정자들의 APE 중앙값의 평균. 추정자 3명 이상인 분기만. 채점 건수가 적으면 n/(n+10)으로 줄인다(수축) |",
    "| 순위 조건 | 6건·3개 분기 이상 채점 |",
    "| 현역 | 이 업종 종목 리포트를 2026-09-01 이후 1건 이상 냈다. 과거에 잘했어도 지금 없으면 뺀다 |",
    "| 화장품 범위 | 미용기기·미용의료 7종목(클래시스·원텍·파마리서치·휴젤·엘앤씨바이오·메디톡스·바이오비쥬) 제외 |",
    "| 신원 | 이메일 기준. 이직해도 같은 사람 |",
    "",
    "읽는 법: \"작음\"이면 동료보다 정확했다. \"오차 중앙값\"은 그 사람 추정의 절대 오차율 중앙값이다. 업종마다 종목 난이도가 달라 업종끼리는 비교하지 않는다.",
    "",
]

for sec in op["sectors"]:
    R = {m: {r["analyst"]: r for r in d["sectors"][sec]["ranking"]} for m, d in (("op", op), ("rev", rev))}
    labels = set(R["op"]) | set(R["rev"])
    active, gone = [], []
    for lb in labels:
        r = R["op"].get(lb) or R["rev"].get(lb)
        ls = max(x for x in [last_seen(sec, R[m][lb]) for m in R if lb in R[m]] + [""] if x is not None) or None
        (active if ls and ls >= ACTIVE_FROM else gone).append((lb, ls))
    act = {lb for lb, _ in active}
    rank = {m: [lb for lb in sorted(R[m], key=lambda k: R[m][k]["rel_shrunk"]) if lb in act] for m in R}
    lines += [f"## {SECT[sec]}", ""]
    # 종합: 항목별로 현역끼리 표준화(z)한 동료 대비 오차를 평균. 한 항목만 채점되면 그 항목만.
    z = {}
    for m in R:
        vals = {lb: R[m][lb]["rel_shrunk"] for lb in rank[m]}
        mu, sd = st.mean(vals.values()), (st.pstdev(vals.values()) or 1.0)
        z[m] = {lb: (v - mu) / sd for lb, v in vals.items()}
    comb = {lb: st.mean([z[m][lb] for m in z if lb in z[m]]) for lb in act}
    lines += ["### 종합 순위", "",
              "| 종합 | 애널리스트 | 증권사 | 종합 점수 | 영업이익 순위 (동료 대비) | 매출액 순위 (동료 대비) | 채점 건수 영업이익/매출액 |",
              "|---:|---|---|---:|---|---|---|"]
    for i, lb in enumerate(sorted(comb, key=lambda k: comb[k]), 1):
        cells = []
        for m in ("op", "rev"):
            cells.append(f"{rank[m].index(lb) + 1}위 ({fmt_rel(R[m][lb]['rel_shrunk'])})" if lb in rank[m] else "채점 부족")
        firm = (R["op"].get(lb) or R["rev"].get(lb))["firm"]
        ns = "/".join(str(R[m][lb]["n"]) if lb in R[m] else "—" for m in ("op", "rev"))
        lines.append(f"| {i} | {who(lb)[0]} | {firm} | {comb[lb]:+.2f} | {cells[0]} | {cells[1]} | {ns} |")
    lines += ["", "종합 점수는 낮을수록 정확하다. 0은 이 업종 현역 평균이다.", ""]
    for m, title in (("op", "영업이익"), ("rev", "매출액")):
        lines += [f"### {title} 오차 순위", "",
                  "| 순위 | 애널리스트 | 증권사 | 동료 대비 오차 | 오차 중앙값 | 동료보다 정확했던 비율 | 채점 건수 | 분기 수 | 다른 항목 순위 |",
                  "|---:|---|---|---|---:|---:|---:|---:|---:|"]
        other = "rev" if m == "op" else "op"
        for i, lb in enumerate(rank[m], 1):
            r = R[m][lb]
            o = rank[other].index(lb) + 1 if lb in rank[other] else "—"
            lines.append(f"| {i} | {who(lb)[0]} | {r['firm']} | {fmt_rel(r['rel_shrunk'])} | {r['ape_med']*100:.1f}% | {r['beat']:.0%} | {r['n']} | {r['quarters']} | {o} |")
        lines.append("")
    if gone:
        g = sorted(gone, key=lambda x: x[1] or "")
        lines.append("**뺀 사람(현역 아님):** " + " · ".join(
            f"{who(lb)[0]}({(R['op'].get(lb) or R['rev'].get(lb))['firm']}, 마지막 {ls or '미확인'})" for lb, ls in g) + "")
        lines.append("")
    lines.append(f"채점 이벤트: 영업이익 {op['sectors'][sec]['scored_events']}건 · 매출액 {rev['sectors'][sec]['scored_events']}건(추정자 3명 이상 종목·분기).")
    lines.append("")

open(OUT, "w", encoding="utf-8").write("\n".join(lines))
print("wrote", OUT)
