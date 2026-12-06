import pandas as pd, re, glob
piv={}; cur=None
for l in open('moves_long.txt'):
    m=re.match(r'## (\S+)',l)
    if m: cur=m.group(1); piv[cur]={}; continue
    a=re.match(r'(고점|저점) (\S+) → (\S+)\s+(\S+)%',l)
    if a: piv[cur][a.group(2)]=(a.group(1),a.group(4)+'%')
fs=[f for f in glob.glob('evL_*.csv') if 'final' not in f]
e=pd.concat([pd.read_csv(f,dtype=str) for f in fs],ignore_index=True)
e['보조']=e['설명'].str.contains(r'^\[보조',na=False)
bk=set(zip(e[e['보조']]['섹터'],e[e['보조']]['전환점날짜']))
e['보조']=[(a,b) in bk for a,b in zip(e['섹터'],e['전환점날짜'])]
keep=e.apply(lambda r: r['보조'] or (r['섹터'] in piv and r['전환점날짜'] in piv[r['섹터']]),axis=1)
print('dropped',(~keep).sum()); e=e[keep]
# fix 구간등락/유형 from pivots
for i,r in e.iterrows():
    if not r['보조']:
        t,p=piv[r['섹터']][r['전환점날짜']]; e.at[i,'전환유형']=t; e.at[i,'구간등락']=p
e=e.drop_duplicates(subset=['섹터','전환점날짜','라벨'])
e['기간']='장기'
e20=pd.concat([pd.read_csv(f,dtype=str) for f in ['events_조선.csv','events_화장품.csv','events_인터넷게임.csv','events_보안시장.csv']]); e20['기간']='2020+'; e20['보조']=False
e20.loc[e20['섹터']=='시장','섹터']='KOSPI'
allv=pd.concat([e,e20])[['기간','섹터','전환점날짜','전환유형','구간등락','이벤트날짜','라벨','설명','출처','확인','보조']]
allv=allv.sort_values(['기간','섹터','전환점날짜','라벨'])
allv.to_csv('evL_final_all.csv',index=False,quoting=1)
print(allv.groupby(['기간','섹터']).size().to_string())
print(allv['확인'].value_counts())
