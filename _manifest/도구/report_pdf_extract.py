"""리포트 PDF 텍스트(pdftotext -layout, 앞 4쪽)에서 분기 영업이익 추정을 뽑는다.
두 경로: (1) 본문 문장 — 분기 하나 + '영업이익 N억(원)' (2) 분기 표 — 분기 머리행 + '영업이익' 행.
출력: pdf_extract.json [{code,date,broker,q,op,unit_src,how,line}]. 단위가 안 적힌 표는 unit_src='?'로 두고 converge 단계에서 실제와 크기를 맞춘다."""
import re, json, glob, os, sys, datetime as dt
from collections import defaultdict

U = r'(?:조\s*\d{1,3}(?:,\d{3})*\s*억|억|조)\s*원?'
N = r'(\d{1,3}(?:,\d{3})+|\d+(?:\.\d+)?)\s*(' + U + ')'
def val(num, unit):
    v = float(num.replace(',', '')); u = re.sub(r'\s', '', unit).rstrip('원')
    if u.startswith('조') and '억' in u: return v * 10000 + float(re.sub(r'[^\d.]', '', u.split('조')[1]))
    if u.startswith('조'): return v * 10000
    return v
QY = re.compile(r'(?<![\dA-Za-z])([1-4])Q\s?(?:20)?(2[3-8])(?!\d)|(?<!\d)(?:20)?(2[3-8])년\s?([1-4])분기|(?<![\dA-Za-z])(?:20)?(2[3-8])\.?\s?([1-4])Q')
QN = re.compile(r'(?<![\d년])([1-4])분기')
PAIR = re.compile(r'(?:매출액?|영업수익)\s*(?:과|와)\s*영업이익(?:은|는|을|이)?\s*(?:각각\s*)?' + N + r'\s*(?:,|과|와|및)\s*' + N)
OWN = re.compile(r'영업이익(?:은|는|을|이)?\s*(?:각각\s*)?' + N)
QE = {1: (3, 31), 2: (6, 30), 3: (9, 30), 4: (12, 31)}

def qk(m):
    g = m.groups()
    if g[0]: return f'{g[1]}Q{g[0]}'
    if g[2]: return f'{g[2]}Q{g[3]}'
    return f'{g[4]}Q{g[5]}'

def nearest_q(n, d):
    best = None
    for y in (d.year - 1, d.year, d.year + 1):
        e = dt.date(y, *QE[n]); k = abs((e - d).days)
        if best is None or k < best[0]: best = (k, f'{y % 100}Q{n}')
    return best[1]

HEAD_TOK = re.compile(r'(?<![\w.])(?:[1-4]Q\s?(?:20)?2[3-8][AEFP]?|(?:20)?2[3-8]\.?[1-4]Q[AEFP]?|20[12]\d[AEFP]?|[12]\d[AEFP])(?![\w.])')
NUM = re.compile(r'(?<![\w.%])(?:\(?-?\d{1,3}(?:,\d{3})+(?:\.\d+)?\)?|\(?-?\d+(?:\.\d+)?\)?)(?![\w%])')

def head_q(tok):
    m = QY.search(tok)
    return qk(m) if m else None

def unit_near(lines, i):
    ctx = re.sub(r'\s+', '', ''.join(lines[max(0, i - 8):i + 1]))
    if '십억원' in ctx or 'bn' in ctx.lower() and 'krw' in ctx.lower(): return 10.0, '십억원'
    if '백만원' in ctx: return 0.01, '백만원'
    if '억원' in ctx: return 1.0, '억원'
    return None, '?'

def parse(fn, meta):
    s = open(fn, errors='ignore').read()
    if len(s) < 300: return []
    d = dt.date.fromisoformat(meta['date']); out = []
    lines = s.split('\n')
    # (1) 본문 문장
    for ln in lines:
        if '영업이익' not in ln or '누적' in ln or '연간' in ln or '반기' in ln: continue
        qs = {qk(m) for m in QY.finditer(ln)}
        if not qs:
            ns = {m.group(1) for m in QN.finditer(ln)}
            if len(ns) == 1: qs = {nearest_q(int(ns.pop()), d)}
        if len(qs) != 1: continue
        pm = PAIR.search(ln)
        if pm:
            out.append(dict(how='문장', q=qs.pop(), op=val(pm.group(3), pm.group(4)), unit_src='본문', line=ln.strip()[:200])); continue
        om = OWN.search(ln)
        if not om: continue
        pre = ln[:om.start()]
        if pre.count('(') > pre.count(')') or re.search(r'컨센|기대치|예상치\s*$', pre[-12:]): continue
        out.append(dict(how='문장', q=qs.pop(), op=val(om.group(1), om.group(2)), unit_src='본문', line=ln.strip()[:200]))
    # (2) 분기 표
    for i, ln in enumerate(lines):
        toks = HEAD_TOK.findall(ln)
        qtoks = [t for t in toks if head_q(t)]
        if len(qtoks) < 3: continue
        if len({head_q(t) for t in qtoks}) != len(qtoks): continue  # 같은 분기가 두 번(변경 전·후, 컨센서스) 나오면 어느 칸인지 모른다
        for j in range(i + 1, min(i + 40, len(lines))):
            r = lines[j].strip()
            if not re.match(r'^영업이익\s', r) or re.match(r'^영업이익\s*(률|율|증가|성장|\()', r): continue
            if '%' in r: break
            nums = NUM.findall(r[len('영업이익'):])
            if len(nums) != len(toks): break
            mult, usrc = unit_near(lines, i)
            for t, x in zip(toks, nums):
                q = head_q(t)
                if not q: continue
                v = float(x.strip('()').replace(',', '')) * (-1 if x.startswith('(') else 1)
                out.append(dict(how='표', q=q, op=v * (mult or 1.0), unit_src=usrc, line=r[:200], head=ln.strip()[:200]))
            break
    for o in out: o.update(code=meta['code'], date=meta['date'], broker=meta['broker'])
    return out

if __name__ == '__main__':
    D = sys.argv[1]
    cand = {f"{x['code']}_{x['id']}": x for x in json.load(open(os.path.join(D, 'cand.json')))}
    rows = []
    for fn in sorted(glob.glob(os.path.join(D, '*.txt'))):
        k = os.path.basename(fn)[:-4]
        if k in cand: rows += parse(fn, cand[k])
    # 한 리포트·분기에 값이 여럿이면 문장 우선, 그다음 표의 첫 값
    best = {}
    for r in rows:
        key = (r['code'], r['date'], r['broker'], r['q'])
        if key not in best or (best[key]['how'] == '표' and r['how'] == '문장'): best[key] = r
    json.dump(list(best.values()), open(os.path.join(os.path.dirname(__file__), 'pdf_extract.json'), 'w'), ensure_ascii=False)
    from collections import Counter
    print(len(rows), 'raw', len(best), 'kept', Counter(r['how'] for r in best.values()), Counter(r['unit_src'] for r in best.values()))
