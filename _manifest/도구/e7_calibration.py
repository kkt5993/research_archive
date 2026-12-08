# -*- coding: utf-8 -*-
"""E7: 확신도 보정 — 복기 기록으로 확신도와 실제 적중률이 맞는지 잰다 (투자전략 agent, 2026-12-08 준비).

복기 기록이 쌓이면 돌린다. 기록 형식은 _manifest/데이터/복기기록_형식_2026-12-08.csv(머리글만).
    python3 e7_calibration.py --log 복기기록.csv [--out /tmp/e7]

기록 한 줄 = 판단 하나(매매 아이디어, 업종 판정, 종목 비중 결정 중 하나).
  확신도 p: 판단을 낼 때 적은 "BM 대비 이길 확률"(0–1). 나중에 고치지 않는다.
  결과 y: 채점 시점(1개월, 3개월, 촉매일)의 BM 대비 초과수익 > 0 이면 1. 방향이 비중 축소면 초과수익 < 0 이 1.
지표(채점 시점마다, 판단 종류마다):
  브라이어 점수 = 평균 (p - y)^2. 0.25가 동전 던지기(p = 0.5) 수준.
  보정 곡선: p를 0.5–0.6, 0.6–0.7, 0.7–0.8, 0.8–1.0 구간으로 나눠 구간별 평균 p와 실제 적중률, 건수.
  해상도와 신뢰도(머피 분해): 브라이어 = 신뢰도 - 해상도 + 불확실성.
  확신도와 초과수익 크기의 스피어만 상관(IC). 종목 비중 agent의 IC 갱신 입력이 된다.
판정 기준: 구간별 적중률이 평균 p와 ±10%p 안이면 보정됨. 30건 미만 구간은 판정하지 않는다.
"""
import argparse
import json
from pathlib import Path

import numpy as np
import pandas as pd

COLS = ["기록ID", "판단일", "agent", "종류", "대상", "방향", "확신도", "채점시점", "채점일", "BM대비초과수익", "적중"]
BINS = [0.5, 0.6, 0.7, 0.8, 1.0001]


def main():
    ap = argparse.ArgumentParser(); ap.add_argument("--log", required=True); ap.add_argument("--out", default="/tmp/e7")
    a = ap.parse_args(); out = Path(a.out); out.mkdir(parents=True, exist_ok=True)
    d = pd.read_csv(a.log)
    miss = [c for c in COLS if c not in d.columns]
    if miss:
        raise SystemExit(f"기록 형식에 없는 칸: {miss}")
    d = d.dropna(subset=["확신도", "BM대비초과수익"])
    if d.empty:
        print("채점된 기록 없음. 기록이 쌓이면 다시 돌린다."); return
    d["y"] = np.where(d["방향"].eq("축소"), d["BM대비초과수익"] < 0, d["BM대비초과수익"] > 0).astype(int)
    d["p"] = d["확신도"].clip(0, 1)
    rows = []
    for (kind, h), g in d.groupby(["종류", "채점시점"]):
        base = g.y.mean(); brier = ((g.p - g.y) ** 2).mean()
        g = g.assign(bin=pd.cut(g.p, BINS, right=False))
        cal = g.groupby("bin", observed=True).agg(n=("y", "size"), p_mean=("p", "mean"), hit=("y", "mean"))
        rel = ((cal.p_mean - cal.hit) ** 2 * cal.n).sum() / len(g)
        res = ((cal.hit - base) ** 2 * cal.n).sum() / len(g)
        signed = np.where(g["방향"].eq("축소"), -g["BM대비초과수익"], g["BM대비초과수익"])
        ic = pd.Series(g.p.values).rank().corr(pd.Series(signed).rank())
        ok = all(abs(r.p_mean - r.hit) <= 0.10 for r in cal.itertuples() if r.n >= 30)
        rows.append(dict(종류=kind, 채점시점=h, n=len(g), 적중률=base, 평균확신도=g.p.mean(), 브라이어=brier,
                         신뢰도=rel, 해상도=res, 불확실성=base * (1 - base), IC=ic, 보정됨=ok,
                         구간=json.dumps({str(k): [int(v.n), round(v.p_mean, 3), round(v.hit, 3)] for k, v in cal.iterrows()}, ensure_ascii=False)))
    r = pd.DataFrame(rows); r.to_csv(out / "e7_calibration.csv", index=False, encoding="utf-8-sig")
    pd.set_option("display.width", 250); print(r.round(3).to_string(index=False))


if __name__ == "__main__":
    main()
