# -*- coding: utf-8 -*-
"""슬리브 종목 유동성 한도 계산 (투자전략 agent, 2026-12-08). 미니에서만 실행(원장 읽기 전용).
    /usr/bin/python3 liquidity_limits.py --univ 커버리지_유니버스_2026-12-04.csv [--out /tmp/liq]

규칙(업계 통상): 하루 매매는 그 종목 20일 평균 거래대금(ADV20)의 20% 이하(참여율), 3거래일 안에 채우거나 뺀다.
  -> 종목 보유 한도(원) = ADV20 x 0.20 x 3 = 0.6 x ADV20.
한도는 매매 규모에 건다. BM 비중만큼은 이미 들고 있으므로 운용 중 매매는 액티브 비중 변경분이다.
  액티브 비중 상한 = min(2.5%p, 0.6 x ADV20 / 슬리브 규모). 2.5%p = 거래당 위험 예산 0.5%p / 손절 거리 20%.
  -> 액티브 2.5%p를 다 쓸 수 있는 슬리브 규모 상한 = 0.6 x ADV20 / 0.025 = 24 x ADV20.
  참고로 처음 슬리브를 만들 때(전체 보유를 사야 할 때)의 상한 = 0.6 x ADV20 / (BM 비중 + 0.025)도 낸다.
BM 비중 = 슬리브 업종 비중(공통 문서 1-0: 소프트웨어 40.2, 조선 36.9, 화장품·의류·완구 22.9%) x 업종 안 시총 비중.
데이터: qw_cov_ts S101200(거래대금, 원), S102100(시가총액). 두 항목 모두 실제 값은 원 단위(qw_items 단위 표기와 다름, 2026-12-08 확인). 기준일 = 최근 거래일.
"""
import argparse
import json
from pathlib import Path

import numpy as np
import pandas as pd

import bt_common as bt

SLEEVE = {"인터넷SW게임": 0.402, "조선": 0.369, "화장품": 0.229}


def main():
    ap = argparse.ArgumentParser(); ap.add_argument("--univ", required=True); ap.add_argument("--out", default="/tmp/liq")
    a = ap.parse_args(); out = Path(a.out); out.mkdir(parents=True, exist_ok=True)
    u = bt.universe(a.univ); u = u[~u.obs]; c = bt.connect()
    p = bt.prices(c, u.index.tolist(), items=("S101200", "S102100"))
    tv, mc = p["S101200"], p["S102100"]
    asof = tv.index.max()
    adv = tv.iloc[-20:].mean() / 1e8  # 억원
    cap = mc.iloc[-1] / 1e8  # 원 -> 억원 (qw_items 단위 표기 KRW Bil과 달리 실제 값은 원)
    df = pd.DataFrame({"종목명": u["종목명"], "업종": u["sec"], "시장": u["시장"], "시총억": cap, "ADV20억": adv}).dropna(subset=["ADV20억"])
    df["업종내비중"] = df.시총억 / df.groupby("업종").시총억.transform("sum")
    df["BM비중"] = df.업종내비중 * df.업종.map(SLEEVE)
    df["보유한도억"] = 0.6 * df.ADV20억
    df["액티브상한기준_슬리브상한억"] = df.보유한도억 / 0.025
    df["초기구축기준_슬리브상한억"] = df.보유한도억 / (df.BM비중 + 0.025)
    df = df.sort_values("액티브상한기준_슬리브상한억")
    df.round(4).to_csv(out / "liquidity_limits.csv", encoding="utf-8-sig")
    q = {f"슬리브 {s}억에서 액티브 2.5%p를 못 쓰는 종목 수": int((df.액티브상한기준_슬리브상한억 < s).sum()) for s in (300, 1000, 3000, 10000)}
    meta = dict(asof=str(asof.date()), stocks=len(df), **q)
    (out / "liquidity_meta.json").write_text(json.dumps(meta, ensure_ascii=False, indent=1), encoding="utf-8")
    pd.set_option("display.width", 200); print(json.dumps(meta, ensure_ascii=False)); print(df.round(3).head(15).to_string())
    print(df.round(3).tail(5).to_string())


if __name__ == "__main__":
    main()
