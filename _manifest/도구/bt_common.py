# -*- coding: utf-8 -*-
"""투자전략 agent 백테스트 공통 모듈 (E2–E6, 2026-12-08).

미니에서만 쓴다(원장 읽기 전용). 각 실험 스크립트와 같은 폴더에 두고 import 한다.
- 유니버스: 커버리지 유니버스 CSV에서 SK오션플랜트(100090, 범위 밖) 제외. obs = 관찰 목록(미용기기·미용의료).
- 주가: qw_cov_ts S100300(수정주가, 2015-12-30–), 시가총액 S102100(값은 원 단위. qw_items 표기 KRW Bil과 다름). S101200은 거래대금이다(2026-12-08 확인).
- BM: prices 테이블 symbol='KOSPI'(2021-01-04–). 그 전 구간은 유니버스 동일가중으로 대신한다(각 스크립트에 명시).
"""
import sys
from pathlib import Path

import numpy as np
import pandas as pd

sys.path.insert(0, str(Path.home() / "research-site/stable/scripts"))
import warehouse as w  # noqa: E402

SECTOR_MAP = {"조선": "조선", "화장품": "화장품", "미용기기·미용의료": "미용", "인터넷": "인터넷SW게임",
              "게임": "인터넷SW게임", "소프트웨어": "인터넷SW게임", "보안": "인터넷SW게임", "SI·IT서비스": "인터넷SW게임"}


def connect():
    c = w.connect(read_only=True) if "read_only" in w.connect.__code__.co_varnames else w.connect()
    c.execute("SET memory_limit='2GB'"); c.execute("SET threads=2")
    return c


def universe(path):
    u = pd.read_csv(path, dtype={"코드": str})
    u = u[u["코드"] != "100090"].copy()
    u["sec"] = u["섹터"].map(SECTOR_MAP)
    u["sub"] = u["섹터"]
    u["obs"] = u["섹터"].eq("미용기기·미용의료")
    return u.set_index("코드")


def prices(c, codes, items=("S100300", "S102100")):
    q = "select code, as_of, item_code, value from qw_cov_ts where code in ({}) and item_code in ({})".format(
        ",".join(f"'{x}'" for x in codes), ",".join(f"'{x}'" for x in items))
    d = c.execute(q).df(); d["as_of"] = pd.to_datetime(d["as_of"])
    out = {it: d[d.item_code == it].pivot_table(index="as_of", columns="code", values="value").sort_index() for it in items}
    return out


def kospi(c):
    k = c.execute("select d, close from prices where symbol='KOSPI' order by d").df()
    k["d"] = pd.to_datetime(k["d"])
    return k.set_index("d")["close"]


def newey_west_t(x, lag):
    x = np.asarray(x, float); x = x[~np.isnan(x)]; n = len(x)
    if n < 6:
        return np.nan
    e = x - x.mean(); s = (e @ e) / n
    for L in range(1, lag + 1):
        s += 2 * (1 - L / (lag + 1)) * (e[L:] @ e[:-L]) / n
    return x.mean() / np.sqrt(s / n)


def block_boot(x, block=6, B=5000, seed=7):
    x = np.asarray(x, float); x = x[~np.isnan(x)]; n = len(x)
    if n < 6:
        return (np.nan, np.nan)
    rng = np.random.default_rng(seed); means = np.empty(B)
    for b in range(B):
        idx = []
        while len(idx) < n:
            s = rng.integers(0, n); idx.extend(((s + np.arange(block)) % n).tolist())
        means[b] = x[idx[:n]].mean()
    return tuple(np.percentile(means, [2.5, 97.5]))


def spearman(a, b):
    m = pd.concat([pd.Series(a), pd.Series(b)], axis=1).dropna()
    if len(m) < 5:
        return np.nan
    return m.iloc[:, 0].rank().corr(m.iloc[:, 1].rank())


def tstat(x):
    x = pd.Series(x).dropna()
    return x.mean() / x.std() * np.sqrt(len(x)) if len(x) > 2 else np.nan
