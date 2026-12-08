# -*- coding: utf-8 -*-
"""E6: BM 대비 손절선 시뮬레이션 (투자전략 agent 백테스트, 2026-12-08).

미니에서만 실행한다(원장 읽기 전용).
    /usr/bin/python3 backtest_e6_stoploss.py --univ 커버리지_유니버스_2026-12-04.csv [--out /tmp/e6]

질문: BM 대비 상대 성과가 -L%에 닿으면 BM 비중으로 돌아가는 손절이 기대 상대수익을 높이나, 낮추나.
진입: 매월 첫 거래일, 유니버스 모든 종목을 BM 대비 비중 확대(OW)로 산다고 본다(아이디어 조건 없음).
경로: 상대 자산 P_t = (1+종목 누적) / (1+BM 누적) - 1. BM = KOSPI(2021-01-04–). 2016–2020은 유니버스 동일가중을 BM으로(강건성).
규칙: 고정 손절(P_t <= -L), 추적 손절(고점 대비 하락 <= -L). L = 5, 10, 15, 20, 25, 30%. 보유 H = 63, 126거래일.
  손절이 걸리면 그날 P_t로 끝난다(갭 포함). 걸리지 않으면 P_H.
지표: 평균 결과(손절, 무손절, 차이), 중앙값, 5% 분위(꼬리), 손절 발동률, 발동 뒤 남은 기간 상대수익(놓친 반등), 발동 뒤 회복 확률.
유의성: 진입 월별로 종목 평균 차이를 낸 뒤 뉴이-웨스트 t(lag = H/21 - 1), 블록 부트스트랩(6개월).
모멘텀 점검(Kaminski & Lo 2014): 손절은 수익률에 추세가 있을 때만 돕는다.
  (1) 월간 상대수익 1차 자기상관, (2) 과거 1, 3개월 상대수익과 다음 1개월 상대수익의 횡단면 IC,
  (3) 종목별 일간 상대수익을 무작위로 섞어 추세를 지운 경로에서 같은 손절을 돌린 값(20회 평균)과 비교.
"""
import argparse
import json
from pathlib import Path

import numpy as np
import pandas as pd

import bt_common as bt

LS = [0.05, 0.10, 0.15, 0.20, 0.25, 0.30]
HS = [63, 126]


def outcomes(R, starts, H, L, trailing):
    """R: (T, N) 일간 상대 로그가 아닌 단순 수익(종목/BM 상대 자산의 일간 변화율). starts: 진입 행 인덱스 배열."""
    rows = []
    T, N = R.shape
    for s in starts:
        if s + H > T:
            continue
        seg = R[s:s + H]  # H x N
        ok = ~np.isnan(seg).any(axis=0)
        if not ok.any():
            continue
        W = np.cumprod(1 + np.nan_to_num(seg), axis=0)  # 상대 자산
        P = W - 1
        ref = np.maximum.accumulate(W, axis=0) if trailing else np.ones_like(W)
        dd = W / ref - 1
        hit = dd <= -L
        first = np.where(hit.any(axis=0), hit.argmax(axis=0), -1)
        for j in np.where(ok)[0]:
            end = P[-1, j]
            if first[j] >= 0:
                k = first[j]; stop = P[k, j]; after = W[-1, j] / W[k, j] - 1
                rows.append((s, j, end, stop, 1, after, end >= 0))
            else:
                rows.append((s, j, end, end, 0, np.nan, np.nan))
    return pd.DataFrame(rows, columns=["s", "j", "nostop", "stop", "trig", "after", "recover"])


def summarize(df, H):
    df = df.copy(); df["diff"] = df.stop - df.nostop
    m = df.groupby("s")["diff"].mean()
    lo, hi = bt.block_boot(m.values, block=6)
    t = df[df.trig == 1]
    return dict(n=len(df), entries=df.s.nunique(), mean_nostop=df.nostop.mean(), mean_stop=df.stop.mean(),
                diff=df["diff"].mean(), diff_t_nw=bt.newey_west_t(m.values, lag=max(H // 21 - 1, 0)),
                diff_ci_lo=lo, diff_ci_hi=hi, med_nostop=df.nostop.median(), med_stop=df.stop.median(),
                p05_nostop=df.nostop.quantile(.05), p05_stop=df.stop.quantile(.05),
                trig_rate=df.trig.mean(), after_mean=t.after.mean(), after_pos=(t.after > 0).mean(),
                recover_rate=t.recover.astype(float).mean())


def main():
    ap = argparse.ArgumentParser(); ap.add_argument("--univ", required=True); ap.add_argument("--out", default="/tmp/e6")
    a = ap.parse_args(); out = Path(a.out); out.mkdir(parents=True, exist_ok=True)
    u = bt.universe(a.univ); c = bt.connect()
    px = bt.prices(c, u.index.tolist(), items=("S100300",))["S100300"]
    k = bt.kospi(c)
    ret = px.pct_change(fill_method=None)
    res, meta = [], {}
    rng = np.random.default_rng(11)

    periods = {
        "KOSPI_2021-": (ret.loc["2021-01-05":], k.pct_change().loc["2021-01-05":]),
        "EW_2016-2020": (ret.loc["2016-01-04":"2020-12-30"], None),
    }
    for pname, (r, kr) in periods.items():
        if kr is not None:
            r = r.loc[r.index.intersection(kr.index)]; kr = kr.loc[r.index]
            bm = kr.values[:, None]
        else:
            bm = r.mean(axis=1).values[:, None]
        for uname, cols in (("주분석", [x for x in r.columns if x in u.index and not u.loc[x, "obs"]]),
                            ("강건성", [x for x in r.columns if x in u.index])):
            rr = r[cols]
            R = (1 + rr.values) / (1 + bm) - 1
            idx = rr.index
            starts = np.where(idx.to_series().dt.month.diff().fillna(1).ne(0).values)[0]
            for H in HS:
                for trailing in (False, True):
                    for L in LS:
                        df = outcomes(R, starts, H, L, trailing)
                        s = summarize(df, H)
                        s.update(period=pname, univ=uname, H=H, rule="추적" if trailing else "고정", L=L)
                        if uname == "주분석":
                            # 추세 제거 대조군: 종목별 일간 상대수익을 섞는다
                            diffs = []
                            for _ in range(20):
                                Rs = R.copy()
                                for j in range(Rs.shape[1]):
                                    col = Rs[:, j]; nn = ~np.isnan(col); col[nn] = rng.permutation(col[nn]); Rs[:, j] = col
                                d2 = outcomes(Rs, starts, H, L, trailing)
                                diffs.append((d2.stop - d2.nostop).mean())
                            s["diff_shuffled"] = float(np.mean(diffs))
                        res.append(s)
                        if uname == "주분석" and pname == "KOSPI_2021-" and H == 126 and not trailing:
                            df["sec"] = [u.loc[cols[j], "sec"] for j in df.j]
                            for sec, g in df.groupby("sec"):
                                s2 = summarize(g, H); s2.update(period=pname, univ="업종:" + sec, H=H, rule="고정", L=L)
                                res.append(s2)
            # 모멘텀 점검
            if uname == "주분석":
                rel_d = pd.DataFrame(R, index=idx, columns=cols)
                mrel = (1 + rel_d).resample("ME").prod() - 1
                ac = [mrel[cname].autocorr(1) for cname in mrel.columns if mrel[cname].notna().sum() > 24]
                ics = {}
                for lb in (1, 3):
                    past = (1 + mrel).rolling(lb).apply(np.prod, raw=True) - 1
                    ic = [bt.spearman(past.iloc[i], mrel.iloc[i + 1]) for i in range(len(mrel) - 1)]
                    ics[f"IC_past{lb}M_next1M"] = dict(mean=float(np.nanmean(ic)), t=float(bt.tstat(ic)), n=int(np.sum(~np.isnan(ic))))
                meta[pname] = dict(months=len(mrel), autocorr1_mean=float(np.nanmean(ac)), autocorr1_pos=float(np.mean(np.array(ac) > 0)),
                                   stocks=len(cols), **ics)
    r = pd.DataFrame(res)
    r.to_csv(out / "e6_results.csv", index=False, encoding="utf-8-sig")
    meta["trials"] = "기간 2 x 유니버스 2 x 보유 2 x 규칙 2 x L 6 = 96 (업종별 분해 제외)"
    (out / "e6_meta.json").write_text(json.dumps(meta, ensure_ascii=False, indent=1), encoding="utf-8")
    pd.set_option("display.width", 250)
    print(json.dumps(meta, ensure_ascii=False))
    cols = ["period", "univ", "H", "rule", "L", "n", "trig_rate", "mean_nostop", "mean_stop", "diff", "diff_t_nw", "diff_shuffled",
            "p05_nostop", "p05_stop", "after_mean", "recover_rate"]
    print(r[r.univ.isin(["주분석"])][cols].round(4).to_string(index=False))
    print(r[r.univ.str.startswith("업종")][cols].round(4).to_string(index=False))


if __name__ == "__main__":
    main()
