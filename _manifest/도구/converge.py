import json,re,statistics as st,datetime as dt
from collections import defaultdict,Counter
D=json.load(open('dart_dates.json')); X=json.load(open('extract2.json')); RAW=json.load(open('../rev/rev_raw.json'))
import os
PDF=json.load(open(os.environ['PDFX'])) if os.environ.get('PDFX') else []
def d(s): return dt.date(*map(int,re.findall(r'\d+',s)[:3]))
def qof_filed(day):
    y,m=day.year%100,day.month
    return f'{y-1}Q4' if m<=3 else (f'{y}Q1' if m<=6 else (f'{y}Q2' if m<=9 else f'{y}Q3'))
rel=defaultdict(dict); src=defaultdict(dict)
for c,r in D.items():
    cand=defaultdict(list)
    only_cons=sum('연결' in x['report'] for x in r['잠정'])>=6 and len(r['잠정'])>30
    for x in r['잠정']:
        if only_cons and '연결' not in x['report']: continue
        names={r['dart_name'],r.get('name','')}-{''}
        if '영업(잠정)실적' not in x['report'] or '자회사' in x['report'] or (x['corp'].split()[-1] not in names and not any(n in x['corp'] for n in names)): continue
        cand[qof_filed(d(x['date']))].append((d(x['date']),'잠정'))
    for k,qn in [('분기보고서',None),('반기보고서','Q2'),('사업보고서','Q4')]:
        for x in r[k]:
            m=re.search(r'\((\d{4})\.(\d{2})\)',x['report'])
            if not m or '정정' in x['report']: continue
            y,mo=int(m.group(1))%100,int(m.group(2)); q={3:1,6:2,9:3,12:4}.get(mo)
            if q: cand[f'{y}Q{q}'].append((d(x['date']),k))
    for x in r['손익구조']:
        if '정정' in x['report'] or not any(n in x['corp'] for n in {r['dart_name'],r.get('name','')}-{''}): continue
        dd=d(x['date'])
        if dd.month<=3: cand[f'{dd.year%100-1}Q4'].append((dd,'손익구조'))
    for q,v in cand.items():
        v.sort(); rel[c][q]=v[0][0]; src[c][q]=v[0][1]
# 리뷰 리포트 날짜: 같은 날 실적 리뷰가 2건 이상이고 DART 날짜보다 앞서면 그 날을 발표일로 (원 공시가 정정으로 대체돼 검색에 없는 경우)
QE={1:(3,31),2:(6,30),3:(9,30),4:(12,31)}
rv=defaultdict(Counter)
for x in X:
    if x['kind']=='act': rv[(x['code'],x['q'])][x['date']]+=1
for (c,q),cnt in rv.items():
    qe=dt.date(2000+int(q[:2]),*QE[int(q[-1])])
    ok=sorted(dd for dd,n in cnt.items() if n>=2 and 10<=(d(dd)-qe).days<=100)
    if ok and (q not in rel[c] or d(ok[0])<rel[c][q]):
        rel[c][q]=d(ok[0]); src[c][q]='리뷰'
def actual_wf(c,q):
    w=RAW.get(c,{}).get('wfQ'); 
    if not w: return None
    key=f'20{q[:2]}/{ {1:"03",2:"06",3:"09",4:"12"}[int(q[-1])] }'
    if key not in w['heads']: return None
    i=w['heads'].index(key); row=w['rows'].get('영업이익(발표기준)') or w['rows'].get('영업이익')
    try: return float(row[i].replace(',',''))
    except: return None
# post-release text actuals
post=defaultdict(list)
for x in X:
    R=rel[x['code']].get(x['q'])
    if R and d(x['date'])>=R and x['kind'] in ('act','amb'): post[(x['code'],x['q'])].append(round(x['op']))
# 실제 = 발표 직후(0–10일) 리포트 2건 이상이 같은 값을 적으면 그 발표값. 없으면 와이즈리포트 분기 재무, 그것도 없으면 발표 뒤 리포트 최빈값.
near=defaultdict(list)
for x in X:
    R=rel[x['code']].get(x['q'])
    if R and 0<=(d(x['date'])-R).days<=10: near[(x['code'],x['q'])].append(round(x['op']))
A={}
for (c,q),v in post.items():
    m,n=Counter(v).most_common(1)[0]
    if n>=2 or len(v)==1: A[(c,q)]=(m,'리포트')
for c in RAW:
    for q in ['25Q3','25Q4','26Q1','26Q2','26Q3']:
        a=actual_wf(c,q)
        if a is not None: A[(c,q)]=(a,'와이즈리포트')
for (c,q),v in near.items():
    m,n=Counter(v).most_common(1)[0]
    if n>=2: A[(c,q)]=(m,'발표 직후 리포트')
# 발표일 보정 2: 같은 날 증권사 2곳 이상이 실제값(±0.5%)을 적었고 그날이 DART 날짜보다 앞서면, 그날이 실제 발표일이다(원 공시가 검색에 없는 경우).
QE2={1:(3,31),2:(6,30),3:(9,30),4:(12,31)}
hit=defaultdict(lambda: defaultdict(set))
for x in X+PDF:
    a=A.get((x['code'],x['q']))
    if not a or a[0]<=0: continue
    vals=[x['op']]+([x['op']*10] if x.get('unit_src')=='?' else [])
    if any(abs(v/a[0]-1)<=0.005 for v in vals): hit[(x['code'],x['q'])][x['date']].add(x['broker'])
moved=0
for (c,q),dd in hit.items():
    qe=dt.date(2000+int(q[:2]),*QE2[int(q[-1])])
    ok=sorted(k for k,b in dd.items() if len(b)>=2 and 10<=(d(k)-qe).days<=100)
    if ok and q in rel[c] and d(ok[0])<rel[c][q]:
        rel[c][q]=d(ok[0]); src[c][q]='리뷰'; moved+=1
print('발표일 보정(실제값 리뷰 2곳+)',moved)
pts=[]; seen=set()
for x in X:
    k=(x['code'],x['date'],x['broker'],x['q'])
    if k in seen: continue
    R=rel[x['code']].get(x['q']); a=A.get((x['code'],x['q']))
    if not R or not a or a[0]<=0: continue
    days=(R-d(x['date'])).days
    if days<=0 or days>120: continue
    if not (0.3<x['op']/a[0]<3): continue
    p=dict(x,days=days,actual=a[0],asrc=a[1],err=x['op']/a[0]-1)
    if x['cons'] and 0.3<x['cons']/a[0]<3: p['cerr']=x['cons']/a[0]-1
    pts.append(p); seen.add(k)
for x in PDF:
    k=(x['code'],x['date'],x['broker'],x['q'])
    if k in seen: continue
    R=rel[x['code']].get(x['q']); a=A.get((x['code'],x['q']))
    if not R or not a or a[0]<=0 or x['op']<=0: continue
    days=(R-d(x['date'])).days
    if days<=0 or days>120: continue
    if x['unit_src']=='?':
        ms=[m for m in (1,10) if 0.3<x['op']*m/a[0]<3]
        if len(ms)!=1: continue
        op=x['op']*ms[0]
    else:
        op=x['op']
        if not (0.3<op/a[0]<3): continue
    p=dict(code=x['code'],date=x['date'],broker=x['broker'],q=x['q'],kind='est',op=op,cons=None,sent=x['line'],src='pdf',how=x['how'],days=days,actual=a[0],asrc=a[1],err=op/a[0]-1)
    pts.append(p); seen.add(k)
json.dump(dict(rel={c:{q:str(v) for q,v in r.items()} for c,r in rel.items()},src=src,points=pts),open('converge.json','w'),ensure_ascii=False,default=str)
B=[(1,7),(8,14),(15,30),(31,60),(61,120)]
def bk(n): return next((f'{a}–{b}일' for a,b in B if a<=n<=b),None)
print('pre-release 추정 점',len(pts),'종목',len({p['code'] for p in pts}),'분기',len({(p['code'],p['q']) for p in pts}))
print('| 발표까지 | 추정 수 | 증권사 추정 오차 중앙(절댓값) | 같은 리포트에 적힌 컨센서스 오차 중앙 | 짝 수 | 증권사 추정이 컨센보다 실제에 가까움 |')
for a,b in B:
    P=[p for p in pts if a<=p['days']<=b]
    if not P: continue
    pr=[p for p in P if 'cerr' in p]
    closer=sum(abs(p['err'])<abs(p['cerr']) for p in pr)
    print(f"| {a}–{b}일 | {len(P)} | {st.median(abs(p['err']) for p in P)*100:.1f}% | {st.median(abs(p['cerr']) for p in pr)*100 if pr else float('nan'):.1f}% | {len(pr)} | {closer}/{len(pr)} |")
# direction: est vs cons sign -> actual vs cons sign
for a,b in [(1,14),(15,60)]:
    pr=[p for p in pts if a<=p['days']<=b and 'cerr' in p and abs(p['err']-p['cerr'])>0.01]
    hit=sum((p['op']>p['cons'])==(p['actual']>p['cons']) for p in pr)
    print(f'방향 {a}–{b}일: 증권사 추정이 컨센 위/아래라고 한 방향 = 실제 방향 {hit}/{len(pr)}')
print('발표일 출처',Counter(v for r in src.values() for v in r.values()))
