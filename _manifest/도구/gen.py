"""컨센서스 수정 방향 도구 (2026-12-04). 작업 폴더에서 fetch_rev.py → analyze.py → gen.py → main_doc.py 순서로 돌린다.
중간 파일(rev_raw.json, rev_metrics.json)은 작업 폴더에 생긴다."""
import os
import json,csv,statistics as st,re,os
R=json.load(open('rev_metrics.json')); RAW=json.load(open('rev_raw.json'))
REPO=os.path.abspath(os.path.join(os.path.dirname(__file__),'..','..'))
U=list(csv.DictReader(open(REPO+'/_manifest/데이터/커버리지_유니버스_2026-12-04.csv')))
def f(x,d=0): return '–' if x is None else (f'{x:,.{d}f}')
def p(x): return '–' if x is None else f'{x:+.1f}%'
def md(d): return d.replace('/','-') if d else '–'
def stock_sec(c):
    o=R[c]; L=[]
    q2,q3,q4,q1,y6,y7=[o.get(k) for k in ['Q2606','Q2609','Q2612','Q2703','Y26','Y27']]
    concl=[]
    if q4: concl.append(f"4Q26E 영업이익 컨센서스는 {md(q4['first_d'])} {f(q4['first'])}억원에서 {md(q4['cur_d'])} {f(q4['cur'])}억원으로 {p(q4['chall'])} 움직였다")
    else: concl.append('4Q26E 분기 컨센서스가 없다')
    if q3 and q3['surp'] is not None and q3['final']>0: concl.append(f"3Q26은 발표 전 12주 동안 컨센서스가 {p(q3['rev'])} 움직였고, 실제는 마지막 컨센서스보다 {p(q3['surp'])}였다")
    L.append('결론: '+'. '.join(concl)+'.\n')
    L.append('| 기간 | 컨센서스 처음 (날짜, 억원) | 컨센서스 마지막 (날짜, 억원) | 처음→마지막 | 마지막 4주 | 실제 영업이익 (억원) | 실제 / 마지막 컨센 |')
    L.append('|---|---:|---:|---:|---:|---:|---:|')
    for lab,e in [('2Q26 (발표 전)',q2),('3Q26 (발표 전)',q3)]:
        if e: L.append(f"| {lab} | {md(e['start_d'])} {f(e['start'])} | {md(e['final_d'])} {f(e['final'])} | {p(e['rev'])} | {p(e['rev4'])} | {f(e['actual'])} | {p(e['surp']) if e['final']>0 else '–'} |")
        else: L.append(f'| {lab} | 없음 | 없음 | – | – | – | – |')
    for lab,e in [('4Q26E (진행 중)',q4),('1Q27E (진행 중)',q1)]:
        if e: L.append(f"| {lab} | {md(e['first_d'])} {f(e['first'])} | {md(e['cur_d'])} {f(e['cur'])} | {p(e['chall'])} | {p(e['ch4'])} | – | – |")
        else: L.append(f'| {lab} | 없음 | 없음 | – | – | – | – |')
    for lab,e in [('FY2026E',y6),('FY2027E',y7)]:
        if e: L.append(f"| {lab} (월말 기준) | {md(e['first_d'])} {f(e['first'])} | {md(e['cur_d'])} {f(e['cur'])} | {p(e['chall'])} | 3개월 {p(e['ch4'])} | – | – |")
        else: L.append(f'| {lab} | 없음 | 없음 | – | – | – | – |')
    if q4 and q4['tp']:
        L.append(f"\n목표주가 컨센서스: {md(q4['first_d'])} {f(q4['tp'][0])}원 → {md(q4['cur_d'])} {f(q4['tp'][-1])}원 ({p((q4['tp'][-1]/q4['tp'][0]-1)*100)}).")
    if q4:
        L.append('\n4Q26E 주간 값(억원): '+' · '.join(f"{md(d)[5:]} {f(v)}" for d,v in zip(q4['dates'],q4['vals'])))
    L.append('\n읽는 법과 51종목 비교는 [실적 추정 수정 방향](../_실적추정_수정방향_2026-12-04.md). 출처: 와이즈리포트 컨센서스 추이(cF5001, 주재무제표 영업이익), 실제 값은 와이즈리포트 분기 재무(영업이익, 발표기준). 2026-12-04 조회. 분기 시계열은 13주 창이고, 2Q26 창은 07-24, 3Q26 창은 10-23에 끝난다. 발표일이 창 끝보다 늦은 종목은 마지막 몇 주가 빠진다.')
    return '\n'.join(L)
# insert into docs
for u in U:
    c=u['코드']; fs=[x for x in os.popen(f"ls {REPO}/10_국내주식/*/{u['종목명']}_심층분석리포트.md").read().split()]
    fn=fs[0]; s=open(fn).read()
    sec='### 2-10. 컨센서스 수정 방향 (발표 전 수정과 실제)\n\n'+stock_sec(c)+'\n'
    if '### 2-10. 컨센서스 수정 방향' in s:
        s=re.sub(r'### 2-10\. 컨센서스 수정 방향.*?(?=\n## 3\.)',sec.rstrip('\n')+'\n',s,flags=re.S)
    else:
        i=s.index('\n## 3.'); 
        j=s.rfind('\n---',0,i)
        k=j if j>0 and s[j:i].strip()=='---' else i
        s=s[:k]+'\n\n'+sec+s[k:]
    open(fn,'w').write(s)
print('ok')
