# -*- coding: utf-8 -*-
"""E2: 리포트 신호의 주가 예측력 — 목표가 변경, 애널리스트 추정과 컨센서스의 차이 (투자전략 agent 백테스트, 2026-12-08).

미니에서만 실행한다(원장 읽기 전용).
    /usr/bin/python3 backtest_e2_report_signal.py --univ 커버리지_유니버스_2026-12-04.csv \
        --acc 애널리스트추정오차_영업이익_3년_2026-12-02.json [--out /tmp/e2]

사건(2021-01 – 2026-11, 유니버스 종목):
  TP  : v_analyst_revisions. 같은 애널리스트의 직전 목표가 대비 상향, 하향, 유지. 상향·하향은 변화율 10% 이상을 따로 본다.
  EST : report_estimate_revisions, 영업이익(op_income) fy1. vs_peer_pct = 그 애널리스트 추정 / 같은 시점 다른 증권사 중앙값 - 1.
        컨센서스보다 5% 넘게 높음(위), 5% 넘게 낮음(아래), 그 사이(근처). 자기 수정 chg_pct도 ±5%로 본다.
  상위 애널리스트: 추정오차 순위(2026-12-02) 업종별 상위 3인. 순위 산출 구간이 4Q23–3Q26이므로
        2021-01 – 2023-09 사건만 순위에 대해 표본 밖이다. 두 구간을 나눠 적는다.
날짜: 발간일 d. 기준 = d 전 거래일 종가. react = 기준 -> d 다음 거래일 종가(장전 발간 반영, 실제로는 매매 불가 구간 포함).
  post20, post60 = d 다음 거래일 종가 -> 20, 60거래일 뒤(매매 가능 구간). 초과수익 = 종목 - KOSPI.
중복: 같은 종목·같은 날·같은 그룹은 한 사건으로 합친다.
유의성: 그룹 차이(예: 상향 - 하향)를 발간 월별 평균으로 만든 뒤 뉴이-웨스트 t(react·post20 lag 1, post60 lag 3).
"""
import argparse
import json
from pathlib import Path

import numpy as np
import pandas as pd

import bt_common as bt


def event_returns(ev, px, k):
    td = px.index
    kk = k.reindex(td).ffill()
    out = []
    for e in ev.itertuples():
        if e.ticker not in px.columns:
            out.append((np.nan, np.nan, np.nan)); continue
        i0 = td.searchsorted(e.d, side="left") - 1      # d 전 거래일
        i1 = td.searchsorted(e.d, side="right")         # d 다음 거래일
        if i0 < 0 or i1 >= len(td):
            out.append((np.nan, np.nan, np.nan)); continue
        p = px[e.ticker].values; kv = kk.values

        def ex(a, b):
            if b >= len(td) or np.isnan(p[a]) or np.isnan(p[b]) or np.isnan(kv[a]) or np.isnan(kv[b]):
                return np.nan
            return (p[b] / p[a] - 1) - (kv[b] / kv[a] - 1)
        out.append((ex(i0, i1), ex(i1, i1 + 20), ex(i1, i1 + 60)))
    ev = ev.copy(); ev[["react", "post20", "post60"]] = out
    return ev


def group_stats(ev, label, groups, gcol):
    rows = []
    for g in groups:
        x = ev[ev[gcol] == g]
        r = dict(test=label, grp=g, n=len(x))
        for win in ("react", "post20", "post60"):
            v = x[win].dropna(); m = x.groupby("ym")[win].mean().dropna()
            r[f"{win}_mean"] = v.mean(); r[f"{win}_med"] = v.median()
            r[f"{win}_t"] = bt.newey_west_t(m.values, 1 if win != "post60" else 3)
        rows.append(r)
    return rows


def diff_stats(ev, label, hi, lo, gcol):
    r = dict(test=label, grp=f"{hi}-{lo}", n=int(((ev[gcol] == hi) | (ev[gcol] == lo)).sum()))
    for win in ("react", "post20", "post60"):
        a = ev[ev[gcol] == hi].groupby("ym")[win].mean(); b = ev[ev[gcol] == lo].groupby("ym")[win].mean()
        d = (a - b).dropna()
        r[f"{win}_mean"] = d.mean(); r[f"{win}_t"] = bt.newey_west_t(d.values, 1 if win != "post60" else 3)
        r[f"{win}_months"] = len(d)
    return r


def main():
    ap = argparse.ArgumentParser(); ap.add_argument("--univ", required=True); ap.add_argument("--acc", required=True)
    ap.add_argument("--out", default="/tmp/e2"); a = ap.parse_args(); out = Path(a.out); out.mkdir(parents=True, exist_ok=True)
    u = bt.universe(a.univ); u = u[~u.obs]; c = bt.connect()
    acc = json.load(open(a.acc, encoding="utf-8"))
    top = {n for s in acc["sectors"].values() for n in s["top"]}
    cl = ",".join(f"'{x}'" for x in u.index)
    px = bt.prices(c, u.index.tolist(), items=("S100300",))["S100300"].loc["2020-12-01":]
    k = bt.kospi(c)

    tp = c.execute(f"""select ticker, analyst, firm, published_at, tp_direction, tp_chg_pct from v_analyst_revisions
                       where ticker in ({cl}) and published_at >= '2021-01-01' and published_at < '2026-12-01'""").df()
    tp["d"] = pd.to_datetime(tp.published_at).dt.normalize()
    tp["grp"] = np.select([(tp.tp_direction == "상향") & (tp.tp_chg_pct >= 10), tp.tp_direction == "상향",
                           (tp.tp_direction == "하향") & (tp.tp_chg_pct <= -10), tp.tp_direction == "하향", tp.tp_direction == "유지"],
                          ["상향10+", "상향", "하향10+", "하향", "유지"], "기타")
    tp = tp[tp.grp != "기타"]
    tp["dir"] = tp.grp.str[:2]
    tp["top"] = tp.analyst.isin(top)

    es = c.execute(f"""select ticker, analyst, firm, published_at, chg_pct, vs_peer_pct, peer_firms, suspect
                       from report_estimate_revisions where ticker in ({cl}) and metric='op_income' and axis='fy1'
                       and published_at >= '2021-01-01' and published_at < '2026-12-01'""").df()
    es = es[(es.suspect.isna()) | (es.suspect == False)]  # noqa: E712
    es["d"] = pd.to_datetime(es.published_at).dt.normalize()
    es["vs"] = np.select([es.vs_peer_pct >= 5, es.vs_peer_pct <= -5, es.vs_peer_pct.notna()], ["위", "아래", "근처"], "없음")
    es["rv"] = np.select([es.chg_pct >= 5, es.chg_pct <= -5, es.chg_pct.notna()], ["상향", "하향", "보합"], "없음")
    es["top"] = es.analyst.isin(top)

    rows = []
    sets = []
    for nm, df, gcol, groups, pairs in (
            ("TP", tp, "dir", ["상향", "유지", "하향"], [("상향", "하향")]),
            ("TP10", tp[tp.grp.isin(["상향10+", "하향10+"])], "grp", ["상향10+", "하향10+"], [("상향10+", "하향10+")]),
            ("EST_vs컨센", es[es.vs != "없음"], "vs", ["위", "근처", "아래"], [("위", "아래")]),
            ("EST_자기수정", es[es.rv != "없음"], "rv", ["상향", "보합", "하향"], [("상향", "하향")])):
        ev = df.groupby(["ticker", "d", gcol], as_index=False).agg(top=("top", "max"))
        ev = event_returns(ev, px, k)
        ev["ym"] = ev.d.dt.to_period("M")
        ev["era"] = np.where(ev.d < "2023-10-01", "2021-23Q3(순위 표본 밖)", "2023Q4-26(순위 표본 안)")
        ev["set"] = nm; sets.append(ev.rename(columns={gcol: "grp"}))
        for sub, x in (("전체", ev), ("상위애널", ev[ev.top])) + tuple((e_, ev[ev.era == e_]) for e_ in sorted(ev.era.unique())) + \
                      tuple(("상위애널·" + e_, ev[(ev.era == e_) & ev.top]) for e_ in sorted(ev.era.unique())):
            if len(x) < 20:
                continue
            rows += group_stats(x, f"{nm}|{sub}", groups, gcol)
            for hi, lo in pairs:
                rows.append(diff_stats(x, f"{nm}|{sub}", hi, lo, gcol))
    r = pd.DataFrame(rows); r.to_csv(out / "e2_results.csv", index=False, encoding="utf-8-sig")
    pd.concat(sets).to_csv(out / "e2_events.csv", index=False, encoding="utf-8-sig")
    meta = dict(top_analysts=sorted(top), tp_events=int(len(sets[0])), est_events=int(len(sets[2])),
                trials="차이 검정 기준: 신호 4 x 하위표본 최대 7 x 창 3")
    (out / "e2_meta.json").write_text(json.dumps(meta, ensure_ascii=False, indent=1), encoding="utf-8")
    pd.set_option("display.width", 260); pd.set_option("display.max_rows", 300)
    print(json.dumps(meta, ensure_ascii=False))
    cols = ["test", "grp", "n"] + [f"{w_}_{s}" for w_ in ("react", "post20", "post60") for s in ("mean", "t")]
    print(r[cols].round(4).to_string(index=False))


if __name__ == "__main__":
    main()
