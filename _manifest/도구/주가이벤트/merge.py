# 2020+ 섹터 이벤트(15% 전환점)를 장기 전환점(30–40%)에 붙인다
import pandas as pd, re
piv={}; cur=None
for l in open('moves_long.txt'):
    m=re.match(r'## (\S+)',l)
    if m: cur=m.group(1); piv[cur]=[]; continue
    a=re.match(r'(고점|저점) (\S+) → (\S+)\s+(\S+)%',l)
    if a: piv[cur].append((a.group(2),a.group(1),a.group(4)+'%'))
e20=pd.concat([pd.read_csv(f,dtype=str) for f in ['events_조선.csv','events_화장품.csv','events_인터넷게임.csv','events_보안시장.csv']])
rows=[]
for sec,P in piv.items():
    if sec not in set(e20['섹터']): continue
    sub=e20[e20['섹터']==sec].copy(); sub['d']=pd.to_datetime(sub['전환점날짜'])
    for d,t,p in P:
        if d<'2020-01-01': continue
        cand=sub[(sub['전환유형']==t)&((sub['d']-pd.Timestamp(d)).abs()<=pd.Timedelta(days=60))]
        if not len(cand): continue
        best=cand.loc[(cand['d']-pd.Timestamp(d)).abs().idxmin(),'전환점날짜']
        g=cand[cand['전환점날짜']==best].copy(); g['전환점날짜']=d; g['구간등락']=p
        rows.append(g.drop(columns='d'))
out=pd.concat(rows) if rows else pd.DataFrame()
out.to_csv('evL_2020map.csv',index=False,quoting=1); print(len(out)); print(out.groupby('섹터').size())
# missing long pivots after 2020 for sectors
for sec,P in piv.items():
    if sec in set(e20['섹터']):
        miss=[d for d,t,p in P if d>='2020-01-01' and d not in set(out[out['섹터']==sec]['전환점날짜'])]
        if miss: print('미매칭',sec,miss)
