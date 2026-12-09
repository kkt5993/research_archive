# -*- coding: utf-8 -*-
"""E7 운영: 복기 기록의 채점 칸을 채우고, 판단 칸이 사후에 고쳐지지 않았는지 검사한다 (투자전략 agent, 2026-12-10).

기록 파일: _manifest/데이터/복기기록.csv (머리글은 복기기록_형식_2026-12-08.csv와 같다).
  한 행 = 판단 하나 x 채점시점 하나. 판단 하나를 1M, 3M으로 채점하려면 같은 판단을 두 행으로 적는다.
  기록ID는 "판단ID-채점시점" 꼴로 행마다 다르게 쓴다. 촉매 채점은 채점시점 "촉매", 채점일에 촉매 날짜를 미리 적는다.
  판단 칸(기록ID, 판단일, agent, 종류, 대상, 방향, 확신도, 채점시점)은 판단 당일 커밋하고 이후 고치지 않는다.

채점 규칙:
  진입가 = 판단일 다음 거래일 종가(판단이 장 마감 뒤에 나와도 앞을 보지 않게).
  채점일 = 1M은 진입일 + 21거래일, 3M은 + 63거래일, 촉매는 적힌 날짜 이후 첫 거래일.
  BM대비초과수익 = 종목 수익률 - KOSPI 수익률(같은 구간). 적중 = 확대면 > 0, 축소면 < 0. 중립 방향은 채점하지 않는다.
  채점일이 아직 안 온 행은 비워 둔다.

실행:
  미니(DB):   /usr/bin/python3 e7_score.py --log 복기기록.csv --check-git ~/research_archive
  가격 CSV:   python -I e7_score.py --log 복기기록.csv --prices 가격.csv   (칸: 코드, 날짜, 종가. KOSPI는 코드 "KOSPI")
  --dry-run 이면 파일을 쓰지 않고 결과만 보여 준다.
검사(--check-git 저장소경로):
  1) 이미 커밋된 기록ID의 판단 칸이 지금 파일과 같아야 한다.
  2) 각 기록ID가 처음 커밋된 날짜가 판단일 + 1일 이내여야 한다(소급 기록 차단).
  하나라도 어기면 채점하지 않고 멈춘다.
"""
import argparse
import io
import subprocess
from pathlib import Path

import numpy as np
import pandas as pd

COLS = ["기록ID", "판단일", "agent", "종류", "대상", "방향", "확신도", "채점시점", "채점일", "BM대비초과수익", "적중"]
JUDGE = ["기록ID", "판단일", "agent", "종류", "대상", "방향", "확신도", "채점시점"]
LAG = {"1M": 21, "3M": 63}


def load_prices_csv(path, codes):
    p = pd.read_csv(path, dtype={"코드": str}, parse_dates=["날짜"])
    p = p[p["코드"].isin(set(codes) | {"KOSPI"})]
    return p.pivot_table(index="날짜", columns="코드", values="종가").sort_index()


def load_prices_db(codes):
    import bt_common as bt  # 미니에서만
    c = bt.connect()
    px = bt.prices(c, list(codes), items=("S100300",))
    px = px["S100300"] if isinstance(px.columns, pd.MultiIndex) else px
    px = px.copy(); px["KOSPI"] = bt.kospi(c)
    return px.sort_index()


def git_check(repo, rel, d):
    def git(*a):
        return subprocess.run(["git", "-C", str(repo), *a], capture_output=True, text=True, encoding="utf-8").stdout
    head = git("show", f"HEAD:{rel}")
    errs = []
    if head.strip():
        old = pd.read_csv(io.StringIO(head.lstrip("﻿")), dtype=str).set_index("기록ID")
        cur = d[JUDGE].astype(str).set_index("기록ID")
        for rid in old.index.intersection(cur.index):
            o, n = old.loc[rid, JUDGE[1:]].astype(str).str.strip(), cur.loc[rid, JUDGE[1:]].str.strip()
            same = all(float(o[c]) == float(n[c]) if c == "확신도" else o[c] == n[c] for c in JUDGE[1:])
            if not same:
                errs.append(f"{rid}: 커밋 뒤 판단 칸이 바뀜")
        for rid in old.index.difference(cur.index):
            errs.append(f"{rid}: 커밋된 행이 지워짐")
    for r in d.itertuples():
        first = git("log", "--reverse", "--format=%cs", "-S", r.기록ID, "--", rel).split()
        if first and pd.Timestamp(first[0]) > pd.Timestamp(str(r.판단일)) + pd.DateOffset(days=1):
            errs.append(f"{r.기록ID}: 판단일 {r.판단일}보다 늦게 처음 커밋됨({first[0]})")
    return errs


def score(d, px):
    idx = px.index
    out = d.copy()
    for i, r in d.iterrows():
        if pd.notna(r["BM대비초과수익"]) and str(r["BM대비초과수익"]).strip() != "":
            continue
        if r["방향"] not in ("확대", "축소") or r["대상"] not in px.columns:
            continue
        k = idx.searchsorted(pd.Timestamp(r["판단일"]), side="right")  # 판단일 다음 거래일
        if k >= len(idx):
            continue
        if r["채점시점"] in LAG:
            j = k + LAG[r["채점시점"]]
        elif pd.notna(r["채점일"]) and str(r["채점일"]).strip():
            j = idx.searchsorted(pd.Timestamp(r["채점일"]), side="left")
        else:
            continue
        if j >= len(idx) or j <= k:
            continue
        s, b = px[r["대상"]], px["KOSPI"]
        if pd.isna(s.iloc[[k, j]]).any() or pd.isna(b.iloc[[k, j]]).any():
            continue
        ex = (s.iloc[j] / s.iloc[k] - 1) - (b.iloc[j] / b.iloc[k] - 1)
        out.at[i, "채점일"] = idx[j].date().isoformat()
        out.at[i, "BM대비초과수익"] = round(float(ex), 6)
        out.at[i, "적중"] = int(ex > 0) if r["방향"] == "확대" else int(ex < 0)
    return out


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--log", required=True); ap.add_argument("--prices"); ap.add_argument("--check-git")
    ap.add_argument("--dry-run", action="store_true")
    a = ap.parse_args()
    d = pd.read_csv(a.log, dtype={"대상": str, "기록ID": str}, encoding="utf-8-sig")
    miss = [c for c in COLS if c not in d.columns]
    if miss:
        raise SystemExit(f"기록 형식에 없는 칸: {miss}")
    if d.기록ID.duplicated().any():
        raise SystemExit(f"기록ID 중복: {d.기록ID[d.기록ID.duplicated()].tolist()}")
    if a.check_git:
        repo = Path(a.check_git).resolve()
        rel = Path(a.log).resolve().relative_to(repo).as_posix()
        errs = git_check(repo, rel, d)
        if errs:
            raise SystemExit("사후 수정 검사 실패, 채점 안 함:\n" + "\n".join(errs))
    if d.empty:
        print("기록 0건. 채점할 것 없음."); return
    codes = d["대상"].dropna().unique()
    px = load_prices_csv(a.prices, codes) if a.prices else load_prices_db(codes)
    out = score(d, px)
    new = int(out["BM대비초과수익"].notna().sum() - d["BM대비초과수익"].notna().sum())
    print(f"기록 {len(d)}행, 이번에 채점 {new}행, 미채점 {int(out['BM대비초과수익'].isna().sum())}행")
    out["적중"] = pd.to_numeric(out["적중"], errors="coerce").astype("Int64")
    if not a.dry_run:
        out.to_csv(a.log, index=False, encoding="utf-8-sig")


if __name__ == "__main__":
    main()
