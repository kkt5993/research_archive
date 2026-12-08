# -*- coding: utf-8 -*-
"""E4: 비중 방법 비교 — 같은 점수, 같은 위험 예산에서 어떤 방법이 신호를 IR로 가장 잘 바꾸나 (투자전략 agent 백테스트, 2026-12-08).

미니에서만 실행한다(원장 읽기 전용).
    /usr/bin/python3 backtest_e4_weighting.py --univ 커버리지_유니버스_2026-12-04.csv [--out /tmp/e4] [--seeds 20]

설정
  유니버스: 주분석 46종목(관찰 목록 제외). BM = 월말 시가총액 가중(슬리브 안 종목만, 업종 비중은 그때 시총 그대로).
  기간: 2017-01 – 2026-10 월말 리밸런싱. 수익: 월말 다음 거래일 종가 -> 다음 월말 다음 거래일 종가.
  위험 모형: E5 결론대로 업종 팩터 모형(직전 252거래일).
  제약(실제 운용과 같게): 롱온리, 비중 합 1, 업종 비중 <= BM 업종 비중 x 2, 종목 비중 <= BM 비중 + 5%p.
  위험 예산: 모든 방법의 사전 TE를 연 5%에 맞춘다(방법마다 강도 계수를 이분법으로 조정). 같은 위험으로 누가 더 버나를 본다.
  비용: 편도 회전율 x 0.25%(수수료, 거래세, 충격 평균 가정)를 매월 뺀다. 0.50% 가정 IR(ir_cost50)도 낸다.
  무거래 구간(--bands): 목표와 현재 비중 차이가 band(비중 단위, 0.005 = 0.5%p)를 넘는 종목만 옮긴다(E4b).
점수
  real  : E1 업종 중립 1개월 수정 점수(IC 약 0.03, 유의하지 않음). 실제 신호로 돌려 본 결과
  synth : 알고 있는 IC를 가진 합성 점수. z = IC x (다음 달 업종 중립 실현 수익 순위 z) + sqrt(1-IC^2) x 잡음, IC = 0.05.
          미래 수익을 일부러 섞은 시뮬레이션이며 방법의 '전달 효율'만 잰다. 잡음 seed 20개 평균
방법
  bm      : BM 그대로(액티브 0)
  tilt    : 승수 틸트 w = w_BM x (1 + k x clip(z, -2, 2) / 2), k <= 1이면 롱온리 자동
  heur    : 업종 안 상위 1/3 +d, 하위 1/3 -d(BM 비중 한도), 업종 중립 휴리스틱
  qptcK   : qp 목적함수에 거래비용 항 K x 0.25% x 12 x 편도 |w - 현재 비중|을 더한 것(E4c, K = 상각 배수). 연 단위 알파와 맞추려 12를 곱함
  qp_sn   : qp에 업종 비중 = BM 업종 비중(업종 중립) 제약을 더한 것
  qp      : 그리놀드-칸. 알파 = IC x 잔차 변동성 x z, max 알파'w - λ (w-w_BM)'V(w-w_BM) s.t. 제약 (SLSQP)
지표: 연율 액티브 수익, 실현 TE, IR, 샤프(무위험 0 가정), 편도 회전율(연), TC = corr(액티브 비중 x 잔차 변동성, 점수 z) 평균(Clarke-de Silva-Thorley). 회전율은 가격 변동으로 흘러간 직전 비중 대비.
"""
import argparse
import json
from pathlib import Path

import numpy as np
import pandas as pd
from scipy.optimize import minimize
from scipy.stats import norm

import bt_common as bt
from backtest_e5_riskmodel import cov_factor

TE_TARGET, COST, IC_SYN = 0.05, 0.0025, 0.05


def zscore_within(x, sec):
    df = pd.DataFrame({"x": x, "s": sec}).dropna()
    pr = df.groupby("s").x.rank(pct=True) - 0.5 / df.groupby("s").x.transform("count")
    return pd.Series(norm.ppf(pr.clip(0.01, 0.99)), index=df.index)


def te(a, V):
    return float(np.sqrt(max(a @ V @ a, 0) * 252))


def project(w, wb, secs, sec_bm):
    """롱온리, 합 1, 종목 상한, 업종 상한을 근사적으로 맞춘다(틸트·휴리스틱용)."""
    w = np.clip(w, 0, wb + 0.05)
    for _ in range(20):
        w = w / w.sum()
        for s, cap in sec_bm.items():
            m = secs == s; tot = w[m].sum()
            if tot > 2 * cap:
                w[m] *= 2 * cap / tot
        w = np.clip(w, 0, wb + 0.05)
    return w / w.sum()


def bisect(fn, lo, hi, it=25):
    for _ in range(it):
        mid = (lo + hi) / 2
        if fn(mid) > TE_TARGET:
            hi = mid
        else:
            lo = mid
    return lo


def build(method, z, wb, V, secs, sec_bm, omega, cur=None):
    if method == "bm":
        return wb.copy()
    if method == "tilt":
        f = lambda k: te(project(wb * (1 + k * np.clip(z, -2, 2) / 2), wb, secs, sec_bm) - wb, V)
        k = bisect(f, 0, 1.0)
        return project(wb * (1 + k * np.clip(z, -2, 2) / 2), wb, secs, sec_bm)
    if method == "heur":
        sz = pd.Series(z); top = np.zeros(len(z)); bot = np.zeros(len(z))
        for s in np.unique(secs):
            m = secs == s; q = sz[m].rank(pct=True).values
            top[np.where(m)[0][q > 2 / 3]] = 1; bot[np.where(m)[0][q <= 1 / 3]] = 1

        def mk(d):
            w = wb + d * top / max(top.sum(), 1) - np.minimum(wb, d * bot / max(bot.sum(), 1))
            return project(w, wb, secs, sec_bm)
        d = bisect(lambda d: te(mk(d) - wb, V), 0, 1.0)
        return mk(d)
    if method in ("qp", "qp_sn") or method.startswith("qptc"):
        alpha = IC_SYN * omega * z
        neutral = method == "qp_sn"
        # 거래비용 항(E4c): kappa x 편도 비용 x |w - cur|. |x|는 sqrt(x^2 + eps)로 매끈하게. kappa = 상각 배수
        kap = float(method[4:]) * COST if method.startswith("qptc") and cur is not None else 0.0
        cur_ = cur if cur is not None else wb
        eps = 1e-8

        def solve(lam):
            obj = lambda w: (-(alpha @ (w - wb)) + lam * (w - wb) @ V @ (w - wb) * 252
                             + kap * 12 * np.sqrt((w - cur_) ** 2 + eps).sum())
            jac = lambda w: (-alpha + 2 * lam * 252 * V @ (w - wb)
                             + kap * 12 * (w - cur_) / np.sqrt((w - cur_) ** 2 + eps))
            cons = [{"type": "eq", "fun": lambda w: w.sum() - 1}]
            for s, cap in sec_bm.items():
                m = (secs == s).astype(float)
                if neutral:
                    cons.append({"type": "eq", "fun": lambda w, m=m, cap=cap: m @ w - cap})
                else:
                    cons.append({"type": "ineq", "fun": lambda w, m=m, cap=cap: 2 * cap - m @ w})
            r = minimize(obj, cur_ if kap > 0 else wb, jac=jac, method="SLSQP", bounds=[(0, b + 0.05) for b in wb], constraints=cons,
                         options={"maxiter": 200, "ftol": 1e-10})
            return r.x
        # λ가 클수록 TE가 작아진다 -> log λ 이분법
        lo, hi = -1.0, 3.0
        for _ in range(12):
            mid = (lo + hi) / 2
            if te(solve(10 ** mid) - wb, V) > TE_TARGET:
                lo = mid
            else:
                hi = mid
        return solve(10 ** hi)
    raise ValueError(method)


def main():
    ap = argparse.ArgumentParser(); ap.add_argument("--univ", required=True); ap.add_argument("--out", default="/tmp/e4")
    ap.add_argument("--seeds", type=int, default=20)
    ap.add_argument("--methods", default="bm,tilt,heur,qp,qp_sn"); ap.add_argument("--bands", default="0")
    a = ap.parse_args(); methods = a.methods.split(","); bands = [float(x) for x in a.bands.split(",")]; out = Path(a.out); out.mkdir(parents=True, exist_ok=True)
    u = bt.universe(a.univ); u = u[~u.obs]; c = bt.connect()
    codes = u.index.tolist()
    p = bt.prices(c, codes); px, mc = p["S100300"], p["S102100"]
    ret = px.pct_change(fill_method=None).where(lambda r: r.abs() < 0.35)
    op = c.execute("select code, as_of, period, value from qw_cov_ts where item_code='E121500.M' and period like '%AS' and code in ({})".format(
        ",".join(f"'{x}'" for x in codes))).df()
    op["as_of"] = pd.to_datetime(op.as_of); op["fy"] = op.period.str[:4].astype(int)
    opw = op.pivot_table(index=["as_of", "code"], columns="fy", values="value")
    months = sorted(op.as_of.unique())
    td = px.index
    rows, wlog = [], []
    rng = np.random.default_rng(3)
    prev_w = {}
    for mi in range(1, len(months) - 1):
        t, tp = pd.Timestamp(months[mi]), pd.Timestamp(months[mi - 1])
        if t < pd.Timestamp("2017-01-01") or t > pd.Timestamp("2026-10-31"):
            continue
        it = td.searchsorted(t, side="right") - 1
        i0 = it + 1; i1 = td.searchsorted(pd.Timestamp(months[mi + 1]), side="right")
        if i1 >= len(td) or it < 252:
            continue
        m_, y_ = t.month, t.year
        wts = {y_: (12 - m_) / 12, y_ + 1: m_ / 12}

        def fwd(dt):
            try:
                g = opw.xs(dt, level=0)
            except KeyError:
                return pd.Series(dtype=float)
            return sum(g.get(fy, np.nan) * wv for fy, wv in wts.items())
        rev = (fwd(t) - fwd(tp)) * 1000 / mc.iloc[it]
        H = ret.iloc[it - 251:it + 1]
        fr = px.iloc[i1] / px.iloc[i0] - 1
        cols = [x for x in codes if H[x].notna().all() and pd.notna(fr.get(x)) and pd.notna(mc.iloc[it].get(x))]
        if len(cols) < 15:
            continue
        secs = u.loc[cols, "sec"].values
        X = H[cols].values; V = cov_factor(X, list(secs))
        wb = mc.iloc[it][cols].values; wb = wb / wb.sum()
        sec_bm = {s: wb[secs == s].sum() for s in np.unique(secs)}
        # 잔차 변동성(업종 팩터 모형 잔차)
        labs = sorted(set(secs)); F = np.column_stack([X[:, secs == l].mean(1) for l in labs])
        Bt = np.linalg.lstsq(F - F.mean(0), X - X.mean(0), rcond=None)[0]
        omega = (X - X.mean(0) - (F - F.mean(0)) @ Bt).std(0) * np.sqrt(252)
        r_next = fr[cols].values
        z_real = zscore_within(pd.Series(rev.reindex(cols).values, index=cols), pd.Series(secs, index=cols)).reindex(cols).fillna(0).values
        z_true = zscore_within(pd.Series(r_next, index=cols), pd.Series(secs, index=cols)).reindex(cols).fillna(0).values
        scores = {"real": [z_real]}
        scores["synth"] = [IC_SYN * z_true + np.sqrt(1 - IC_SYN ** 2) * rng.standard_normal(len(cols)) for _ in range(a.seeds)]
        bm_ret = wb @ r_next
        for sname, zs in scores.items():
            for si, z in enumerate(zs):
                z = (z - z.mean()) / (z.std() + 1e-12)
                for meth in methods:
                  tgt0 = None if meth.startswith("qptc") else build(meth, z, wb, V, secs, sec_bm, omega)
                  for band in bands:
                    key = (sname, si, meth, band)
                    pw = prev_w.get(key)
                    tgt = tgt0 if tgt0 is not None else build(meth, z, wb, V, secs, sec_bm, omega,
                                                              cur=pw.reindex(cols).fillna(0).values if pw is not None else None)
                    if pw is None:
                        w, turn = tgt, 0.0
                    else:
                        cur = pw.reindex(cols).fillna(0).values
                        # 무거래 구간: 목표와 현재 비중 차이가 band(비중 %p)를 넘는 종목만 목표로 옮긴다
                        w = np.where(np.abs(tgt - cur) > band, tgt, cur); w = np.clip(w, 0, None); w = w / w.sum()
                        turn = 0.5 * np.abs(w - cur).sum()
                    act = w - wb
                    tc = np.corrcoef(act * omega, z)[0, 1] if act.std() > 0 else np.nan
                    rows.append(dict(t=t.date(), score=sname, seed=si, method=meth, band=band, ret=w @ r_next, bm=bm_ret,
                                     active=w @ r_next - bm_ret - turn * COST, active_gross=w @ r_next - bm_ret,
                                     turnover=turn, te_ex=te(act, V), tc=tc, n=len(cols)))
                    prev_w[key] = pd.Series(w * (1 + r_next) / (w @ (1 + r_next)), index=cols)  # 다음 리밸런싱 직전(가격 변동 반영) 비중
    df = pd.DataFrame(rows); df.to_csv(out / "e4_monthly.csv", index=False, encoding="utf-8-sig")
    df["active_cost50"] = df.active_gross - df.turnover * 0.005

    def agg(g):
        act = g.active; ann = act.mean() * 12; tev = act.std() * np.sqrt(12)
        return pd.Series(dict(months=len(g), active_ann=ann, active_gross_ann=g.active_gross.mean() * 12, te_real=tev,
                              ir=ann / tev if tev > 0 else np.nan, sharpe=g.ret.mean() * 12 / (g.ret.std() * np.sqrt(12)),
                              turnover_ann=g.turnover.mean() * 12, te_ex=g.te_ex.mean(), tc=g.tc.mean(),
                              ir_cost50=g.active_cost50.mean() * 12 / (g.active_cost50.std() * np.sqrt(12)) if tev > 0 else np.nan))
    per = df.groupby(["score", "seed", "method", "band"]).apply(agg).reset_index()
    res = per.groupby(["score", "method", "band"]).agg({k: "mean" for k in ["months", "active_ann", "active_gross_ann", "te_real", "ir",
                                                                    "sharpe", "turnover_ann", "te_ex", "tc", "ir_cost50"]}).reset_index()
    sd = per.groupby(["score", "method", "band"]).ir.std().rename("ir_sd_across_seeds").reset_index()
    res = res.merge(sd, on=["score", "method", "band"])
    # 합성 점수에서 방법 간 IR 차이: seed별 차이의 평균과 seed 간 t
    syn = per[(per.score == "synth") & (per.band == bands[0])].pivot(index="seed", columns="method", values="ir")
    diffs = {f"{m}-tilt": dict(mean=float((syn[m] - syn["tilt"]).mean()), t=float(bt.tstat(syn[m] - syn["tilt"])))
             for m in ("qp", "qp_sn", "heur") if m in syn and "tilt" in syn} if len(syn) > 2 else {}
    res.to_csv(out / "e4_results.csv", index=False, encoding="utf-8-sig")
    meta = dict(months=int(df.t.nunique()), first=str(df.t.min()), last=str(df.t.max()), seeds=a.seeds, te_target=TE_TARGET,
                cost=COST, ic_synth=IC_SYN, ir_diffs_synth=diffs,
                theory_ir_synth=f"IC x sqrt(BR) = {IC_SYN} x sqrt(12 x 약 40) = {IC_SYN * np.sqrt(12 * 40):.2f} (TC=1일 때 상한)")
    (out / "e4_meta.json").write_text(json.dumps(meta, ensure_ascii=False, indent=1), encoding="utf-8")
    pd.set_option("display.width", 250)
    print(json.dumps(meta, ensure_ascii=False)); print(res.round(4).to_string(index=False))


if __name__ == "__main__":
    main()
