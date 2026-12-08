# -*- coding: utf-8 -*-
"""E7a: 확신도 보정 기준선 — 기계 규칙의 확신도를 E7 채점기로 잰다 (투자전략 agent, 2026-12-09).

E7은 agent가 적은 확신도를 채점한다. 기록이 쌓이기 전에 두 가지를 먼저 확인한다.
  1) 채점기(e7_calibration.py)가 실제 결과 데이터에서 끝까지 도는가.
  2) agent가 넘어야 할 기준선: 컨센서스 수정 방향만 보는 기계 규칙의 브라이어 점수와 보정 상태.

재료: E1b 사건 파일(분기 실적 발표 363건, 2024-10 – 2026-11). 발표 전 컨센서스 수정률 rev, 실적 서프라이즈, 발표 후 BM 대비 수익 post.
규칙(분기별 전진 검증, 앞을 보지 않음):
  방향 = rev 부호(위로 수정 → 확대, 아래로 → 축소).
  확신도 p = 그 분기 이전 사건에서 같은 부호 그룹의 적중률(20건 미만이면 0.5). p < 0.5면 방향을 뒤집고 1 - p.
  판단 종류 두 가지:
    실적방향: 결과 = 서프라이즈 부호(BM대비초과수익 칸에 서프라이즈를 넣었다. 기준선 전용)
    주가_post: 결과 = 발표 후 BM 대비 수익 post 부호
기록은 복기 기록 형식 그대로 쓰고 agent 칸은 "기계규칙_E1b"로 적는다. agent 판단 기록과 섞지 않는다.
    python -I e7a_baseline.py --events ../데이터/백테스트_E1b_사건_2026-12-08.csv --log 기록.csv
    python -I e7_calibration.py --log 기록.csv --out 출력폴더
"""
import argparse

import numpy as np
import pandas as pd

MIN_TRAIN = 20


def main():
    ap = argparse.ArgumentParser(); ap.add_argument("--events", required=True); ap.add_argument("--log", required=True)
    a = ap.parse_args()
    e = pd.read_csv(a.events, parse_dates=["A"])
    e = e[e.rev.notna() & (e.rev != 0)].copy()
    e["s"] = np.sign(e.rev)
    order = e.groupby("q").A.min().sort_values().index.tolist()
    rows = []
    for kind, col in (("실적방향", "surprise"), ("주가_post", "post")):
        x = e[e[col].notna()]
        for i, q in enumerate(order):
            train, test = x[x.q.isin(order[:i])], x[x.q == q]
            for r in test.itertuples():
                tr = train[train.s == r.s]
                p_up = (np.sign(getattr(tr, col)) == r.s).mean() if len(tr) >= MIN_TRAIN else 0.5
                direction, p = ("확대" if r.s > 0 else "축소"), p_up
                if p < 0.5:
                    direction, p = ("축소" if r.s > 0 else "확대"), 1 - p
                rows.append(dict(기록ID=f"E7a-{kind}-{r.code}-{q}", 판단일=r.A.date(), agent="기계규칙_E1b", 종류=kind,
                                 대상=str(r.code).zfill(6), 방향=direction, 확신도=round(p, 4), 채점시점="발표후" if kind == "주가_post" else "실적발표",
                                 채점일=r.A.date(), BM대비초과수익=getattr(r, col), 적중=int((getattr(r, col) > 0) == (direction == "확대"))))
    d = pd.DataFrame(rows)
    d.to_csv(a.log, index=False, encoding="utf-8-sig")
    for k, g in d.groupby("종류"):
        print(k, "n", len(g), "p=0.5(학습 부족)", int((g.확신도 == 0.5).sum()))


if __name__ == "__main__":
    main()
