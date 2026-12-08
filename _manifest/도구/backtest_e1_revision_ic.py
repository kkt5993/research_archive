# -*- coding: utf-8 -*-
"""E1: 컨센서스 영업이익 수정 신호의 IC (투자전략 agent 백테스트, 2026-12-08).

미니에서만 실행한다(원장 읽기 전용).
    /usr/bin/python3 backtest_e1_revision_ic.py [--out /tmp/e1] [--univ 커버리지_유니버스_2026-12-04.csv]

데이터: research.duckdb qw_cov_ts
  - E121500.M  영업이익 컨센서스(월말 Base Date, period YYYYAS = 연간)  -> 시점 정보
  - S100300    수정주가(일별), S102100 시가총액(일별)
유니버스: 커버리지 유니버스 CSV(2026-12-04)에서 SK오션플랜트(범위 밖) 제외.
  주 분석 = 관찰 목록(미용기기·미용의료 4) 제외 46종목, 강건성 = 포함 50종목.

신호 (월말 t):
  fwd12(t, τ) = (12-m)/12 * FY(τ) + m/12 * FY(τ+1),  m = t의 월, τ = t의 연도
  REV_k(t) = [fwd12 가중치를 t에 고정한 채, t와 t-k 컨센서스 차이] / 시가총액(t)   (k = 1, 3개월)
  이익 부호 문제를 피하려 시가총액으로 나눈다(가격 대비 수정, 업계 통상).
수익: t 다음 거래일 종가부터 h개월 뒤 월말 다음 거래일 종가까지 (h = 1, 3, 6). 하루 건너뛰어 미래 정보 차단.
IC: 월별 횡단면 스피어만. 원값과 업종 중립(업종 안 순위의 z) 두 가지.
유의성: 1M은 단순 t, 3M·6M은 겹침 때문에 뉴이-웨스트(lag h-1). 평균 IC의 블록 부트스트랩(블록 6개월) 95% 구간.
"""
import argparse
import json
import sys
from pathlib import Path

import numpy as np
import pandas as pd

sys.path.insert(0, str(Path.home() / "research-site/stable/scripts"))
import warehouse as w  # noqa: E402

UNIV_CSV = Path.home() / "research_archive/_manifest/데이터/커버리지_유니버스_2026-12-04.csv"
SECTOR_MAP = {"조선": "조선", "화장품": "화장품", "미용기기·미용의료": "미용", "인터넷": "인터넷SW게임",
              "게임": "인터넷SW게임", "소프트웨어": "인터넷SW게임", "보안": "인터넷SW게임", "SI·IT서비스": "인터넷SW게임"}


def load(c, codes):
    q = """select code, as_of, item_code, period, value from qw_cov_ts
           where code in ({}) and item_code in ('E121500.M','S100300','S102100')""".format(",".join(f"'{x}'" for x in codes))
    return c.execute(q).df()


def newey_west_t(x, lag):
    x = np.asarray(x, float); x = x[~np.isnan(x)]; n = len(x)
    if n < 6:
        return np.nan, n
    e = x - x.mean()
    s = (e @ e) / n
    for L in range(1, lag + 1):
        s += 2 * (1 - L / (lag + 1)) * (e[L:] @ e[:-L]) / n
    return x.mean() / np.sqrt(s / n), n


def block_boot(x, block=6, B=5000, seed=7):
    x = np.asarray(x, float); x = x[~np.isnan(x)]; n = len(x)
    rng = np.random.default_rng(seed); means = []
    for _ in range(B):
        idx = []
        while len(idx) < n:
            s = rng.integers(0, n); idx.extend(((s + np.arange(block)) % n).tolist())
        means.append(x[idx[:n]].mean())
    return np.percentile(means, [2.5, 97.5])


def main():
    ap = argparse.ArgumentParser(); ap.add_argument("--out", default="/tmp/e1"); ap.add_argument("--univ", default=str(UNIV_CSV)); a = ap.parse_args()
    out = Path(a.out); out.mkdir(parents=True, exist_ok=True)
    u = pd.read_csv(a.univ, dtype={"코드": str})
    u = u[u["코드"] != "100090"]
    u["sec"] = u["섹터"].map(SECTOR_MAP)
    c = w.connect(read_only=True) if "read_only" in w.connect.__code__.co_varnames else w.connect()
    c.execute("SET memory_limit='2GB'"); c.execute("SET threads=2")
    d = load(c, u["코드"].tolist()); d["as_of"] = pd.to_datetime(d["as_of"])

    px = d[d.item_code == "S100300"].pivot_table(index="as_of", columns="code", values="value").sort_index()
    mc = d[d.item_code == "S102100"].pivot_table(index="as_of", columns="code", values="value").sort_index()
    op = d[(d.item_code == "E121500.M") & d.period.str.endswith("AS")].copy()
    op["fy"] = op.period.str[:4].astype(int)
    opw = op.pivot_table(index=["as_of", "code"], columns="fy", values="value")
    months = sorted(op.as_of.unique())
    tdays = px.index

    def nxt(dt):  # 다음 거래일
        i = tdays.searchsorted(dt, side="right")
        return tdays[i] if i < len(tdays) else None

    rows = []
    for i, t in enumerate(months):
        t = pd.Timestamp(t); m = t.month; yr = t.year
        wt = {yr: (12 - m) / 12, yr + 1: m / 12}
        for k in (1, 3):
            if i - k < 0:
                continue
            t0 = pd.Timestamp(months[i - k])
            for code in u["코드"]:
                try:
                    a1 = opw.loc[(t, code)]; a0 = opw.loc[(t0, code)]
                except KeyError:
                    continue
                if any(pd.isna(a1.get(y)) or pd.isna(a0.get(y)) for y in wt):
                    continue
                dop = sum(wt[y] * (a1[y] - a0[y]) for y in wt) * 1000  # 천원 -> 원
                cap_t = mc[code].asof(t) if code in mc else np.nan
                if pd.isna(cap_t) or cap_t <= 0:
                    continue
                rows.append((t, code, k, dop / cap_t))
    sig = pd.DataFrame(rows, columns=["t", "code", "k", "rev"])

    # 수익: t 다음 거래일 -> t+h 월말 다음 거래일
    fr = []
    for i, t in enumerate(months):
        t = pd.Timestamp(t); s = nxt(t)
        if s is None:
            continue
        for h in (1, 3, 6):
            if i + h >= len(months):
                continue
            e = nxt(pd.Timestamp(months[i + h]))
            if e is None:
                continue
            r = px.loc[e] / px.loc[s] - 1
            for code, v in r.dropna().items():
                fr.append((t, code, h, v))
    fwd = pd.DataFrame(fr, columns=["t", "code", "h", "ret"])
    df = sig.merge(fwd, on=["t", "code"]).merge(u[["코드", "sec"]].rename(columns={"코드": "code"}), on="code")

    res, ic_series = [], {}
    for univ_name, excl in (("주분석46", True), ("강건성50", False)):
        dd = df[df.sec != "미용"] if excl else df
        for k in (1, 3):
            for h in (1, 3, 6):
                for neut in (False, True):
                    x = dd[(dd.k == k) & (dd.h == h)].copy()
                    if neut:
                        x["s"] = x.groupby(["t", "sec"]).rev.rank(pct=True); x["r"] = x.groupby(["t", "sec"]).ret.rank(pct=True)
                    else:
                        x["s"] = x.rev; x["r"] = x.ret
                    ics = x.groupby("t").apply(lambda g: g.s.rank().corr(g.r.rank()) if len(g) >= 10 else np.nan).dropna()
                    tstat, n = newey_west_t(ics.values, max(h - 1, 0))
                    lo, hi = block_boot(ics.values) if len(ics) > 12 else (np.nan, np.nan)
                    # 상하위 3분위 수익 차 (월평균 횡단면, 동일가중)
                    def spread(g):
                        if len(g) < 10:
                            return np.nan
                        q = g.s.rank(pct=True)
                        return g.ret[q > 2 / 3].mean() - g.ret[q <= 1 / 3].mean()
                    sp = x.groupby("t").apply(spread).dropna()
                    # 1M(겹침 없음)만: 상위 3분위 동일가중 - 유니버스 동일가중 = 액티브 수익 -> IR, 상위 3분위 샤프(무위험 0 가정)
                    ir_top = sharpe_top = np.nan
                    if h == 1:
                        def top_act(g):
                            if len(g) < 10:
                                return pd.Series({"top": np.nan, "act": np.nan})
                            q = g.s.rank(pct=True); top = g.ret[q > 2 / 3].mean()
                            return pd.Series({"top": top, "act": top - g.ret.mean()})
                        ta = x.groupby("t").apply(top_act).dropna()
                        ir_top = ta.act.mean() / ta.act.std() * np.sqrt(12)
                        sharpe_top = ta.top.mean() / ta.top.std() * np.sqrt(12)
                    key = f"{univ_name}|k{k}|h{h}|{'업종중립' if neut else '원값'}"
                    ic_series[key] = ics
                    sub = {p: ics[(ics.index >= a_) & (ics.index < b_)].mean() for p, (a_, b_) in
                           {"2016-2020": ("2016-01-01", "2021-01-01"), "2021-2026": ("2021-01-01", "2027-01-01")}.items()}
                    res.append(dict(key=key, univ=univ_name, k=k, h=h, neutral=neut, months=len(ics),
                                    avg_n=round(x.groupby("t").size().mean(), 1), ic_mean=ics.mean(), ic_std=ics.std(),
                                    icir=ics.mean() / ics.std() if ics.std() else np.nan, t_nw=tstat,
                                    boot_lo=lo, boot_hi=hi, hit=(ics > 0).mean(),
                                    spread_mean=sp.mean(), ir_top_vs_univ=ir_top, sharpe_top=sharpe_top, ic_2016_2020=sub["2016-2020"], ic_2021_2026=sub["2021-2026"],
                                    first=str(ics.index.min().date()) if len(ics) else None,
                                    last=str(ics.index.max().date()) if len(ics) else None))
    r = pd.DataFrame(res)
    r.to_csv(out / "e1_results.csv", index=False, encoding="utf-8-sig")
    pd.DataFrame(ic_series).to_csv(out / "e1_ic_series.csv", encoding="utf-8-sig")
    meta = dict(trials=len(res), signal_rows=len(sig), months=len(months), first_month=str(pd.Timestamp(months[0]).date()),
                last_month=str(pd.Timestamp(months[-1]).date()), price_first=str(px.index.min().date()))
    (out / "e1_meta.json").write_text(json.dumps(meta, ensure_ascii=False, indent=1), encoding="utf-8")
    print(json.dumps(meta, ensure_ascii=False))
    pd.set_option("display.width", 250)
    print(r[["key", "months", "avg_n", "ic_mean", "icir", "t_nw", "boot_lo", "boot_hi", "hit", "spread_mean", "ir_top_vs_univ", "sharpe_top",
             "ic_2016_2020", "ic_2021_2026"]].round(3).to_string(index=False))


if __name__ == "__main__":
    main()
