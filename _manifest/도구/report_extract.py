"""리포트 요약 본문에서 분기 영업이익 (1) 증권사 추정 + 그 시점 컨센서스, (2) 발표 실적 + 발표 직전 컨센서스를 엄격한 규칙으로 뽑는다."""
import re,glob,json,os,sys
U=r'(?:조\s*\d{1,3}(?:,\d{3})*\s*억|억|조)\s*원'
N=r'(\d{1,3}(?:,\d{3})+|\d+(?:\.\d+)?)\s*('+U+')'
def val(num,unit):
    v=float(num.replace(',','')); u=re.sub(r'\s','',unit)
    if u.startswith('조') and '억' in u: return v*10000+float(re.sub(r'[^\d.]','',u.split('조')[1]))
    if u.startswith('조'): return v*10000
    return v
QR=re.compile(r'(?<![\dA-Za-z])([1-4])Q\s?(2[3-8])(?![\d])|(?<!\d)(20)?(2[3-8])년?\s?([1-4])분기|(?<![\dA-Za-z])([1-4])Q(20)(2[3-8])')
def qk(m):
    if m.group(1): return f'{m.group(2)}Q{m.group(1)}'
    if m.group(5): return f'{m.group(4)}Q{m.group(5)}'
    return f'{m.group(8)}Q{m.group(6)}'
# own OP: '영업이익(은/는/을/이)? [괄호 없는 수식어 0-25자] N'
PAIR=re.compile(r'(?:매출액?|영업수익)\s*(?:과|와)\s*영업이익(?:은|는|을|이)?\s*(?:각각\s*)?'+N+r'\s*(?:,|과|와|및)\s*'+N)
OWN=re.compile(r'영업이익(?:은|는|을|이)?\s*(?:YoY\s*[+-]?\d+(?:\.\d+)?%\s*(?:증가|감소)한\s*)?(?:각각\s*)?'+N)
CONS=[re.compile(r'(?:컨센서스|컨센|시장\s*(?:예상치|기대치|추정치|전망치))\s*(?:영업이익|영익)\s*\(?\s*'+N+r'(?!\s*/)'),
      re.compile(r'(?:컨센서스|컨센|시장\s*(?:예상치|기대치|추정치|전망치))\s*\(([^)]*)\)'),
      re.compile(r'(?:컨센서스|컨센|시장\s*(?:예상치|기대치|추정치|전망치))\s*(?:인|대비|를|을)?\s*'+N+r'(?!\s*/)')]
EST=re.compile(r'추정|전망|예상|예측|판단|것으로|할\s*것|Preview|프리뷰|preview')
ACT=re.compile(r'기록|발표|시현|달성|Review|리뷰|review|잠정')
def cons_val(s):
    for p in CONS:
        m=p.search(s)
        if not m: continue
        if m.lastindex==1:  # 괄호 안
            mm=re.search(r'(?:영업이익|영익|OP)\s*'+N,m.group(1))
            if mm: return val(mm.group(1),mm.group(2))
            nums=list(re.finditer(N,m.group(1)))
            if len(nums)==1 and '매출' not in m.group(1): return val(nums[0].group(1),nums[0].group(2))
        else:
            return val(m.group(1),m.group(2))
    return None
def parse(fn):
    code=os.path.basename(fn)[:6]; out=[]
    for blk in open(fn).read().split('\n## ')[1:]:
        h,_,body=blk.partition('\n')
        m=re.match(r'(\d{4}-\d{2}-\d{2}) (\S+)',h)
        if not m or '(한경만)' in h: continue
        date,broker=m.group(1),re.sub(r'(증권|투자증권|금융투자)$','',m.group(2))
        sents=re.split(r'\s/\s|(?<=[다함됨음])\.\s',body)
        for s in sents:
            qs={qk(x) for x in QR.finditer(s)}
            if len(qs)!=1: continue
            q=qs.pop()
            if '누적' in s or '연간' in s or '상반기' in s or '하반기' in s: continue
            pm=PAIR.search(s)
            if pm:
                out.append(dict(code=code,date=date,broker=broker,q=q,kind='est' if EST.search(s) and not ACT.search(s) else 'amb',op=val(pm.group(3),pm.group(4)),cons=None,sent=s.strip()[:260])); continue
            om=OWN.search(s)
            if not om: continue
            # 영업이익 숫자가 괄호 안(컨센 괄호)이면 제외
            pre=s[:om.start()]
            if pre.count('(')>pre.count(')'): continue
            own=val(om.group(1),om.group(2)); c=cons_val(s[om.end():]) or None
            if c and not (0.5<c/own<2): c=None
            e,a=bool(EST.search(s)),bool(ACT.search(s))
            kind='est' if e and not a else ('act' if a and not e else ('act' if re.search(r'기록했|기록하며|발표했|시현했',s) else 'amb'))
            out.append(dict(code=code,date=date,broker=broker,q=q,kind=kind,op=own,cons=c,sent=s.strip()[:260]))
    return out
if __name__=='__main__':
    rows=[]
    for d in sys.argv[1:]:
        for fn in sorted(glob.glob(d+'/*.md')): rows+=parse(fn)
    json.dump(rows,open('extract2.json','w'),ensure_ascii=False)
    from collections import Counter
    print(len(rows),Counter(r['kind'] for r in rows),'cons',sum(1 for r in rows if r['cons']))
