# -*- coding: utf-8 -*-
"""E5: 위험 모형 비교 — 표본 공분산, 레도잇-울프 축소, EWMA, 업종 팩터 모형 (투자전략 agent 백테스트, 2026-12-08).

미니에서만 실행한다(원장 읽기 전용).
    /usr/bin/python3 backtest_e5_riskmodel.py --univ 커버리지_유니버스_2026-12-04.csv [--out /tmp/e5]

질문: 종목 비중 문서 2절의 QP와 추적오차(TE) 예산에 어떤 공분산을 넣어야 사전 TE가 사후 TE와 맞나.
매월 말 t에 직전 252거래일 일간 수익으로 공분산을 추정하고, 다음 21거래일의 실현 변동성과 비교한다.
  sample : 표본 공분산
  lw     : 레도잇-울프 축소(상수 상관 아닌 sklearn 기본: 단위행렬 x 평균 분산 쪽으로 축소)
  ewma   : RiskMetrics 지수가중, λ = 0.97(반감기 약 23일), 같은 252일 창
  factor : 업종 팩터 모형. 팩터 = 업종별 동일가중 수익(조선, 화장품, 인터넷SW게임). 종목 = β·팩터 + 잔차, 잔차는 대각
시험 포트폴리오(매월):
  active  : 무작위 액티브 비중 200개(합 0, 총 노출 20%). 비중 문서의 액티브 베팅을 흉내 낸다
  secneut : 업종 중립 무작위 액티브 200개(업종 안에서 합 0)
  minvar  : 최소분산 포트폴리오(합 1, 공매도 허용) — 추정 오차가 가장 크게 드러나는 시험
지표: 실현/예측 변동성 비율 q의 중앙값(1이 정확), 평균 |ln q|(작을수록 좋음), 편향 통계량(표준화 수익의 표준편차, 1이 정확),
  minvar는 실현 연율 변동성(낮을수록 좋음).
"""
import argparse
import json
from pathlib import Path

import numpy as np
import pandas as pd
from sklearn.covariance import LedoitWolf

import bt_common as bt

WIN, FWD, NP = 252, 21, 200


def cov_ewma(X, lam=0.97):
    n = len(X); wts = lam ** np.arange(n - 1, -1, -1); wts /= wts.sum()
    Xc = X - (wts[:, None] * X).sum(0)
    return (Xc * wts[:, None]).T @ Xc


def cov_factor(X, secs):
    labs = sorted(set(secs)); F = np.column_stack([X[:, [s == l for s in secs]].mean(1) for l in labs])
    Fc = F - F.mean(0); Xc = X - X.mean(0)
    B = np.linalg.lstsq(Fc, Xc, rcond=None)[0].T  # N x K
    E = Xc - Fc @ B.T
    return B @ np.cov(Fc, rowvar=False) @ B.T + np.diag(E.var(0, ddof=1))


def main():
    ap = argparse.ArgumentParser(); ap.add_argument("--univ", required=True); ap.add_argument("--out", default="/tmp/e5")
    a = ap.parse_args(); out = Path(a.out); out.mkdir(parents=True, exist_ok=True)
    u = bt.universe(a.univ); u = u[~u.obs]; c = bt.connect()
    px = bt.prices(c, u.index.tolist(), items=("S100300",))["S100300"]
    ret = px.pct_change(fill_method=None).loc["2016-01-04":]
    ret = ret.where(ret.abs() < 0.35)  # 액면분할 등 이상치 차단(수정주가라 드묾)
    idx = ret.index
    me = np.where(idx.to_series().dt.month.diff().shift(-1).fillna(1).ne(0).values)[0]  # 월말 행
    rng = np.random.default_rng(5)
    rows = []
    for t in me:
        if t < WIN or t + FWD >= len(idx):
            continue
        H = ret.iloc[t - WIN + 1:t + 1]; Fw = ret.iloc[t + 1:t + 1 + FWD]
        cols = [x for x in ret.columns if H[x].notna().all() and Fw[x].notna().all()]
        if len(cols) < 12:
            continue
        X = H[cols].values; Y = Fw[cols].values; secs = [u.loc[x, "sec"] for x in cols]
        covs = {"sample": np.cov(X, rowvar=False), "lw": LedoitWolf().fit(X).covariance_,
                "ewma": cov_ewma(X), "factor": cov_factor(X, secs)}
        n = len(cols)
        Z = rng.standard_normal((NP, n)); A = Z - Z.mean(1, keepdims=True); A = A / np.abs(A).sum(1, keepdims=True) * 0.2
        S = Z.copy()
        for l in set(secs):
            m = np.array([s == l for s in secs]); S[:, m] -= S[:, m].mean(1, keepdims=True)
        S = S / np.abs(S).sum(1, keepdims=True) * 0.2
        for name, V in covs.items():
            for pname, P in (("active", A), ("secneut", S)):
                pred = np.sqrt(np.einsum("ij,jk,ik->i", P, V, P))
                real_d = (Y @ P.T).std(0, ddof=1)
                cum = (Y @ P.T).sum(0)
                q = real_d / pred
                rows.append(dict(t=idx[t].date(), model=name, port=pname, n=n, q_med=np.median(q),
                                 mrad=np.mean(np.abs(np.log(q))), bias=np.std(cum / (pred * np.sqrt(FWD)))))
            try:
                Vi = np.linalg.pinv(V); one = np.ones(n); wmv = Vi @ one / (one @ Vi @ one)
                rows.append(dict(t=idx[t].date(), model=name, port="minvar", n=n,
                                 q_med=(Y @ wmv).std(ddof=1) / np.sqrt(wmv @ V @ wmv), mrad=np.nan, bias=np.nan,
                                 mv_real_ann=(Y @ wmv).std(ddof=1) * np.sqrt(252), mv_gross=np.abs(wmv).sum()))
            except np.linalg.LinAlgError:
                pass
    df = pd.DataFrame(rows); df.to_csv(out / "e5_monthly.csv", index=False, encoding="utf-8-sig")
    g = df.groupby(["port", "model"]).agg(months=("t", "nunique"), stocks=("n", "mean"), q_med=("q_med", "median"),
                                           mrad=("mrad", "mean"), bias=("bias", "mean"),
                                           mv_real_ann=("mv_real_ann", "mean"), mv_gross=("mv_gross", "mean")).reset_index()
    # 모형 간 mrad 차이의 유의성: lw 대비 월별 차이 t
    for port in ("active", "secneut"):
        base = df[(df.port == port) & (df.model == "lw")].set_index("t").mrad
        for mdl in ("sample", "ewma", "factor"):
            d = df[(df.port == port) & (df.model == mdl)].set_index("t").mrad - base
            g.loc[(g.port == port) & (g.model == mdl), "mrad_minus_lw_t"] = bt.newey_west_t(d.values, 3)
    base = df[(df.port == "minvar") & (df.model == "lw")].set_index("t").mv_real_ann
    for mdl in ("sample", "ewma", "factor"):
        d = df[(df.port == "minvar") & (df.model == mdl)].set_index("t").mv_real_ann - base
        g.loc[(g.port == "minvar") & (g.model == mdl), "mv_minus_lw_t"] = bt.newey_west_t(d.values, 3)
    g.to_csv(out / "e5_results.csv", index=False, encoding="utf-8-sig")
    # 구간별
    df["half"] = np.where(pd.to_datetime(df.t) < "2021-07-01", "2017-2021H1", "2021H2-2026")
    h = df[df.port != "minvar"].groupby(["half", "port", "model"]).agg(q_med=("q_med", "median"), mrad=("mrad", "mean")).reset_index()
    h.to_csv(out / "e5_halves.csv", index=False, encoding="utf-8-sig")
    meta = dict(months=int(df.t.nunique()), first=str(df.t.min()), last=str(df.t.max()), window=WIN, fwd=FWD, portfolios=NP)
    (out / "e5_meta.json").write_text(json.dumps(meta, ensure_ascii=False, indent=1), encoding="utf-8")
    pd.set_option("display.width", 250)
    print(json.dumps(meta)); print(g.round(4).to_string(index=False)); print(h.round(4).to_string(index=False))


if __name__ == "__main__":
    main()
