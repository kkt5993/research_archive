# -*- coding: utf-8 -*-
"""E1b: 발표 전 컨센서스 수정 방향과 실적 발표 전후 주가 (투자전략 agent 백테스트, 2026-12-08).

미니에서만 실행한다(원장 읽기 전용).
    /usr/bin/python3 backtest_e1b_revision_event.py --univ 커버리지_유니버스_2026-12-04.csv \
        --dates DART_분기발표일_2026-12-04.csv --actuals 발표전추정_실제_2024-12_2026-12.csv [--out /tmp/e1b]

사건: 종목 x 분기(3Q24 – 3Q26), 발표일 A = DART 잠정실적 등 공시일.
신호: 분기 영업이익 컨센서스(qw_cov_ts E121500.M, period=YYYYMM, 월말 값)
  C_early = A-56일 이전 마지막 월말, C_last = A-5일 이전 마지막 월말(신호 시점 t_sig)
  수정률 = (C_last - C_early) / |C_early|.  하향: <= -3%, 상향: >= +3%, 그 사이 보합.
실적: 아카이브 발표전추정_실제 CSV의 실제영업이익(연결, 억원). QW M121500은 별도 기준이라 쓰지 않는다
  (HD한국조선해양 같은 지주사에서 연결 컨센서스와 크게 어긋남, 2026-12-08 확인). 서프라이즈 = 실제 / C_last - 1.
주가(수정주가 S100300), 초과수익 = 종목 - 같은 창의 유니버스 동일가중 평균:
  pre   : t_sig 다음 거래일 종가 -> A 전 거래일 종가
  react : A 전 거래일 종가 -> A 다음 거래일 종가
  post  : A 다음 거래일 종가 -> 그로부터 20거래일 뒤 종가
  full  : t_sig 다음 거래일 -> post 끝
유의성: 분기별 그룹 평균을 낸 뒤 분기(9개) 단위 t, 그리고 사건 단위 t. 분기 군집을 무시하면 과대평가된다.
"""
import argparse
import json
import sys
from pathlib import Path

import numpy as np
import pandas as pd

sys.path.insert(0, str(Path.home() / "research-site/stable/scripts"))
import warehouse as w  # noqa: E402

QMAP = {"1Q": "03", "2Q": "06", "3Q": "09", "4Q": "12"}


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--univ", required=True); ap.add_argument("--dates", required=True); ap.add_argument("--actuals", required=True); ap.add_argument("--out", default="/tmp/e1b")
    a = ap.parse_args(); out = Path(a.out); out.mkdir(parents=True, exist_ok=True)
    u = pd.read_csv(a.univ, dtype={"코드": str}); u = u[u["코드"] != "100090"]
    u["obs"] = u["섹터"].eq("미용기기·미용의료")
    ev = pd.read_csv(a.dates, dtype={"코드": str}); ev = ev[ev["코드"].isin(u["코드"])]
    ev["A"] = pd.to_datetime(ev["발표일"])
    ev["period"] = "20" + ev["분기"].str[2:] + ev["분기"].str[:2].map(QMAP)

    c = w.connect(read_only=True) if "read_only" in w.connect.__code__.co_varnames else w.connect()
    c.execute("SET memory_limit='2GB'"); c.execute("SET threads=2")
    codes = ",".join(f"'{x}'" for x in u["코드"])
    d = c.execute(f"""select code, as_of, item_code, period, value from qw_cov_ts where code in ({codes})
                      and item_code in ('E121500.M','S100300') and as_of >= '2024-01-01'""").df()
    d["as_of"] = pd.to_datetime(d["as_of"])
    px = d[d.item_code == "S100300"].pivot_table(index="as_of", columns="code", values="value").sort_index()
    cons = d[(d.item_code == "E121500.M") & ~d.period.str.endswith("AS")]
    ac = pd.read_csv(a.actuals, dtype={"코드": str}).dropna(subset=["실제영업이익억"])
    ac["period"] = "20" + ac["분기"].str[2:] + ac["분기"].str[:2].map(QMAP)
    act = ac.groupby(["코드", "period"])["실제영업이익억"].first() * 1e5  # 억원 -> 천원(QW 단위)
    td = px.index

    def ti(dt, side):  # 거래일 인덱스: side='before' -> dt 이전(미포함) 마지막, 'after' -> dt 이후(미포함) 첫
        return td.searchsorted(dt, side="left") - 1 if side == "before" else td.searchsorted(dt, side="right")

    def exret(i0, i1, code):
        if i0 < 0 or i1 >= len(td) or i1 <= i0:
            return np.nan
        r = px.iloc[i1] / px.iloc[i0] - 1
        if pd.isna(r.get(code)):
            return np.nan
        return r[code] - r.dropna().mean()

    rows = []
    for e in ev.itertuples():
        cs = cons[(cons.code == e.코드) & (cons.period == e.period)].set_index("as_of").value.sort_index()
        early = cs[cs.index <= e.A - pd.Timedelta(days=56)]
        last = cs[cs.index <= e.A - pd.Timedelta(days=5)]
        if early.empty or last.empty or early.index[-1] >= last.index[-1] or early.iloc[-1] == 0:
            continue
        ce, cl, tsig = early.iloc[-1], last.iloc[-1], last.index[-1]
        rev = (cl - ce) / abs(ce)
        actual = act.get((e.코드, e.period), np.nan)
        sur = actual / cl - 1 if cl > 0 and not pd.isna(actual) else np.nan
        i_s = ti(tsig, "after"); i_am1 = ti(e.A, "before"); i_ap1 = ti(e.A, "after"); i_p = i_ap1 + 20
        rows.append(dict(code=e.코드, name=e.종목명, q=e.분기, A=e.A.date(), tsig=tsig.date(), rev=rev, surprise=sur,
                         has_actual=not pd.isna(actual), obs=bool(u.set_index("코드").obs.get(e.코드)),
                         pre=exret(i_s, i_am1, e.코드), react=exret(i_am1, i_ap1, e.코드),
                         post=exret(i_ap1, i_p, e.코드), full=exret(i_s, i_p, e.코드)))
    df = pd.DataFrame(rows)
    df["grp"] = np.where(df.rev <= -0.03, "하향", np.where(df.rev >= 0.03, "상향", "보합"))
    df.to_csv(out / "e1b_events.csv", index=False, encoding="utf-8-sig")

    res = []
    for univ, dd in (("주분석", df[~df.obs]), ("강건성", df)):
        for g in ("하향", "보합", "상향"):
            x = dd[dd.grp == g]
            r = dict(univ=univ, grp=g, n=len(x), quarters=x.q.nunique(), n_surprise=int(x.surprise.notna().sum()),
                     surprise_neg=(x.surprise.dropna() < -0.01).mean(), surprise_pos=(x.surprise.dropna() > 0.01).mean(),
                     surprise_med=x.surprise.median())
            for win in ("pre", "react", "post", "full"):
                v = x[win].dropna(); qm = x.groupby("q")[win].mean().dropna()
                r[f"{win}_mean"] = v.mean(); r[f"{win}_med"] = v.median(); r[f"{win}_neg"] = (v < 0).mean()
                r[f"{win}_t_event"] = v.mean() / v.std() * np.sqrt(len(v)) if len(v) > 2 else np.nan
                r[f"{win}_t_quarter"] = qm.mean() / qm.std() * np.sqrt(len(qm)) if len(qm) > 2 else np.nan
            res.append(r)
        # 수정률과 서프라이즈 순위상관 (실제값 있는 사건만)
        sv = dd.dropna(subset=["surprise"])
        res.append(dict(univ=univ, grp="rev~surprise", n=len(sv), quarters=sv.q.nunique(),
                        surprise_med=sv[["rev", "surprise"]].corr(method="spearman").iloc[0, 1]))
        # 하향 - 상향 차이 (분기 단위)
        for win in ("pre", "react", "post", "full"):
            qd = (dd[dd.grp == "하향"].groupby("q")[win].mean() - dd[dd.grp == "상향"].groupby("q")[win].mean()).dropna()
            res.append(dict(univ=univ, grp="하향-상향", n=len(qd), quarters=len(qd), **{f"{win}_mean": qd.mean(),
                       f"{win}_t_quarter": qd.mean() / qd.std() * np.sqrt(len(qd)) if len(qd) > 2 else np.nan}))
    r = pd.DataFrame(res)
    r.to_csv(out / "e1b_results.csv", index=False, encoding="utf-8-sig")
    meta = dict(events=len(df), quarters=sorted(df.q.unique().tolist()), trials="그룹 3 x 창 4 x 유니버스 2 = 24, 차이 8",
                surprise_coverage=df.groupby("q").has_actual.mean().round(2).to_dict(),
                price_last=str(td.max().date()))
    (out / "e1b_meta.json").write_text(json.dumps(meta, ensure_ascii=False, indent=1), encoding="utf-8")
    print(json.dumps(meta, ensure_ascii=False))
    pd.set_option("display.width", 300)
    cols = ["univ", "grp", "n", "quarters", "n_surprise", "surprise_neg", "surprise_pos", "surprise_med"] + \
           [f"{w_}_{s}" for w_ in ("pre", "react", "post", "full") for s in ("mean", "neg", "t_quarter")]
    print(r[[c_ for c_ in cols if c_ in r]].round(3).to_string(index=False))


if __name__ == "__main__":
    main()
