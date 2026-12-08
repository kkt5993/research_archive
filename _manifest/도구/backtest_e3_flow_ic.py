# -*- coding: utf-8 -*-
"""E3: 수급 지표의 예측력 (투자전략 agent 백테스트, 2026-12-08).

미니에서만 실행한다(원장 읽기 전용).
    /usr/bin/python3 backtest_e3_flow_ic.py --univ 커버리지_유니버스_2026-12-04.csv --secidx 섹터지수_장기_2026-12-04.csv [--out /tmp/e3]

A. 종목 IC (짧은 표본, 예비)
  데이터: toss_stock_flow(2026-05-08–12-02: 외국인, 기관, 개인, 기타법인 순매수 수량, 외국인 보유율),
          short_trading(2026-08-12–: 공매도 비중, 잔고 비율), 수정주가·시가총액 qw_cov_ts, BM = KOSPI(prices).
  신호(기준일 t, 그날 장 마감 뒤 알 수 있는 값): 주체별 순매수 금액(수량 x 종가) 5, 20일 합 / 시가총액,
          외국인+기관 20일, 외국인 보유율 20일 변화, 공매도 비중 20일 평균, 공매도 잔고 비율 20일 변화.
  수익: t 다음 거래일 종가 -> 5, 20거래일 뒤 종가, KOSPI 대비 초과.
  IC: 5거래일마다 횡단면 스피어만(원값, 업종 중립). 20일 수익은 겹치므로 뉴이-웨스트 lag 3.
B. 업종 시계열 (2021-01–2026-10)
  데이터: flow_by_sector(WI26 업종별 주체별 순매수, 2005–2026-10-28), 아카이브 섹터지수_장기 CSV, KOSPI(prices, 2021-).
  대응: 조선 -> 조선 지수, 화장품,의류,완구 -> 화장품 지수, 소프트웨어 -> 인터넷, 게임, 보안, SI·SW 지수 평균.
  신호: 월말 기준 주체별 20일 순매수(window_days=20)를 직전 250거래일 표준편차로 나눈 z.
  수익: 다음 1개월 업종 지수 수익 - KOSPI 수익. 3개 업종을 묶은 월별 회귀 기울기와 순위상관, 업종별 상관.
"""
import argparse
import json
from pathlib import Path

import numpy as np
import pandas as pd

import bt_common as bt


def stock_part(c, u, out):
    codes = u.index.tolist(); cl = ",".join(f"'{x}'" for x in codes)
    tf = c.execute(f"""select as_of, ticker, foreigner_net_qty f, institution_net_qty i, individual_net_qty r,
                       other_corp_net_qty o, foreign_holding_ratio fh from toss_stock_flow where ticker in ({cl})""").df()
    tf["as_of"] = pd.to_datetime(tf.as_of); tf = tf.drop_duplicates(["as_of", "ticker"], keep="last")
    st = c.execute(f"select d as as_of, ticker, short_pct, balance_ratio from short_trading where ticker in ({cl})").df()
    st["as_of"] = pd.to_datetime(st.as_of); st = st.drop_duplicates(["as_of", "ticker"], keep="last")
    p = bt.prices(c, codes); px, mc = p["S100300"], p["S102100"]
    k = bt.kospi(c)
    days = px.index[(px.index >= "2026-05-08")]
    px = px.loc[days]; mc = mc.reindex(days).ffill()
    piv = {x: tf.pivot_table(index="as_of", columns="ticker", values=x).reindex(days) for x in ("f", "i", "r", "o", "fh")}
    sp = {x: st.pivot_table(index="as_of", columns="ticker", values=x).reindex(days) for x in ("short_pct", "balance_ratio")}
    val = {x: piv[x] * px / (mc * 1e3) for x in ("f", "i", "r", "o")}  # 수량 x 원 / (시총 백만원? -> 비율만 쓰므로 단위 상수 무관)
    sig = {}
    for x, nm in (("f", "외국인"), ("i", "기관"), ("r", "개인"), ("o", "기타법인")):
        for wd in (5, 20):
            sig[f"{nm}{wd}"] = val[x].rolling(wd, min_periods=wd - 1).sum()
    sig["외국인+기관20"] = sig["외국인20"] + sig["기관20"]
    sig["외국인보유율chg20"] = piv["fh"].ffill().diff(20)
    sig["공매도비중20"] = sp["short_pct"].rolling(20, min_periods=10).mean()
    sig["공매도잔고chg20"] = sp["balance_ratio"].ffill().diff(20)
    kk = k.reindex(days).ffill()
    rows = []
    sec = u["sec"]
    for h in (5, 20):
        fwd = px.shift(-1 - h) / px.shift(-1) - 1
        kf = kk.shift(-1 - h) / kk.shift(-1) - 1
        ex = fwd.sub(kf, axis=0)
        for name, S in sig.items():
            for neutral in (False, True):
                ics = []
                for i in range(20, len(days) - h - 1, 5):
                    a_, b_ = S.iloc[i], ex.iloc[i]
                    if neutral:
                        df_ = pd.DataFrame({"a": a_, "b": b_, "s": sec.reindex(a_.index)}).dropna()
                        if len(df_) < 10:
                            ics.append(np.nan); continue
                        a_ = df_.groupby("s").a.rank(pct=True); b_ = df_.groupby("s").b.rank(pct=True)
                    ics.append(bt.spearman(a_, b_))
                ics = np.array(ics, float)
                rows.append(dict(part="A종목", signal=name, h=h, neutral=neutral, n_dates=int(np.sum(~np.isnan(ics))),
                                 ic=np.nanmean(ics), t=bt.newey_west_t(ics, 0 if h == 5 else 3),
                                 first=str(days[20].date()), last=str(days[len(days) - h - 2].date())))
    return rows


def sector_part(c, secidx_csv):
    fb = c.execute("""select d, investor, sector, net_mn from flow_by_sector
                      where window_days = 20 and sector in ('조선','화장품,의류,완구','소프트웨어')""").df()
    fb["d"] = pd.to_datetime(fb.d)
    invs = sorted(fb.investor.unique().tolist())
    si = pd.read_csv(secidx_csv, parse_dates=["date"]).set_index("date")
    idx = pd.DataFrame({"조선": si["조선"], "화장품,의류,완구": si["화장품"],
                        "소프트웨어": si[["인터넷", "게임", "보안", "SI·SW"]].pct_change(fill_method=None).mean(1).add(1).cumprod()})
    k = bt.kospi(c)
    me = k.resample("ME").last().index
    kme = k.resample("ME").last()
    ime = idx.reindex(idx.index.union(k.index)).ffill().reindex(k.index).resample("ME").last()
    rel = (ime.pct_change(fill_method=None).sub(kme.pct_change(fill_method=None), axis=0)).shift(-1)  # 다음 달 상대수익
    rows = []
    for inv in invs:
        f = fb[fb.investor == inv].pivot_table(index="d", columns="sector", values="net_mn").sort_index()
        z = f / f.rolling(250, min_periods=120).std()
        zm = z.resample("ME").last()
        panel = []
        for s in ("조선", "화장품,의류,완구", "소프트웨어"):
            dd = pd.DataFrame({"z": zm.get(s), "r": rel.get(s)}).dropna()
            dd = dd[dd.index >= "2021-01-31"]
            dd["sec"] = s; panel.append(dd)
            if len(dd) > 12:
                rows.append(dict(part="B업종", signal=inv, h="1M", neutral=s, n_dates=len(dd), ic=bt.spearman(dd.z, dd.r),
                                 t=np.nan, first=str(dd.index.min().date()), last=str(dd.index.max().date())))
        P = pd.concat(panel)
        if len(P) > 20:
            # 월별 3개 업종 순위상관은 표본 3이라 무의미 -> 묶은 회귀: r = a + b z, 월 군집 표준오차 대신 업종 고정효과 + NW
            P = P.copy(); P["r_dm"] = P.r - P.groupby("sec").r.transform("mean"); P["z_dm"] = P.z - P.groupby("sec").z.transform("mean")
            b = (P.z_dm * P.r_dm).sum() / (P.z_dm ** 2).sum()
            m = P.groupby(level=0).apply(lambda g: (g.z_dm * g.r_dm).sum() / (P.z_dm ** 2).sum() * len(P.index.unique()))
            rows.append(dict(part="B업종", signal=inv, h="1M", neutral="3업종 묶음", n_dates=len(P), ic=bt.spearman(P.z_dm, P.r_dm),
                             t=bt.newey_west_t(m.values, 2), slope=b, first=str(P.index.min().date()), last=str(P.index.max().date())))
    return rows


def main():
    ap = argparse.ArgumentParser(); ap.add_argument("--univ", required=True); ap.add_argument("--secidx", required=True)
    ap.add_argument("--out", default="/tmp/e3"); a = ap.parse_args(); out = Path(a.out); out.mkdir(parents=True, exist_ok=True)
    u = bt.universe(a.univ); u = u[~u.obs]; c = bt.connect()
    rows = stock_part(c, u, out) + sector_part(c, a.secidx)
    r = pd.DataFrame(rows); r.to_csv(out / "e3_results.csv", index=False, encoding="utf-8-sig")
    meta = dict(trials_A=int((r.part == "A종목").sum()), trials_B=int((r.part == "B업종").sum()),
                note="A는 7개월 표본(5일 간격 약 25–30개 횡단면). 예비 결과")
    (out / "e3_meta.json").write_text(json.dumps(meta, ensure_ascii=False, indent=1), encoding="utf-8")
    pd.set_option("display.width", 250); pd.set_option("display.max_rows", 200)
    print(json.dumps(meta, ensure_ascii=False)); print(r.round(4).to_string(index=False))


if __name__ == "__main__":
    main()
