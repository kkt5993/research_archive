import pandas as pd, numpy as np, csv
U='_manifest/데이터/커버리지_유니버스_2026-12-04.csv'
u=pd.read_csv(U,dtype={'코드':str})
u['종가n']=u['종가'].str.replace(',','').astype(float)
u['shares']=u['시총억']*1e8/u['종가n']
p=pd.read_csv('prices.csv',dtype={'code':str}); p['date']=pd.to_datetime(p['date'].astype(str))
px=p.pivot(index='date',columns='code',values='close').sort_index()
px=px[px.index>='2019-01-02']
# check last close vs CSV
last=px.iloc[-1]; print('last date',px.index[-1].date())
chk=[(r['종목명'],r['종가n'],last[r['코드']]) for _,r in u.iterrows() if abs(last[r['코드']]-r['종가n'])>1]
print('close mismatch',chk[:10])
grp={'조선':['조선'],'화장품':['화장품'],'미용기기':['미용기기·미용의료'],'인터넷':['인터넷'],'게임':['게임'],'보안':['보안'],'SI·SW':['SI·IT서비스','소프트웨어']}
ret=px.pct_change()
idx={}
for g,secs in grp.items():
    m=u[u['섹터'].isin(secs)]
    codes=list(m['코드']); sh=m.set_index('코드')['shares']
    cap=px[codes]*sh
    w=cap.shift(1); r=ret[codes]
    valid=r.notna()&w.notna()
    cw=(r.where(valid,0)*w.where(valid,0)).sum(1)/w.where(valid,0).sum(1)
    ew=r.where(valid).mean(1)
    idx[g+'_시총']=(1+cw.fillna(0)).cumprod()
    idx[g+'_동일']=(1+ew.fillna(0)).cumprod()
    idx[g+'_n']=valid.sum(1)
idx['코스피']=px['KOSPI']/px['KOSPI'].iloc[0]; idx['코스닥']=px['KOSDAQ']/px['KOSDAQ'].iloc[0]
df=pd.DataFrame(idx)
base=df.index[df.index>='2020-01-02'][0]
for c in df.columns:
    if not c.endswith('_n'): df[c]=df[c]/df.loc[base,c]*100
df=df[df.index>=base]
df.round(2).to_csv('sector_idx.csv')
print(df.iloc[[0,-1]].T)
# zigzag moves on cap-weighted
def zigzag(s,th=0.25):
    s=s.resample('W-FRI').last()
    piv=[(s.index[0],s.iloc[0])]; trend=0; ext=(s.index[0],s.iloc[0])
    for d,v in s.items():
        if trend>=0:
            if v>ext[1]: ext=(d,v)
            elif v<ext[1]*(1-th): 
                if trend==1 or True: piv.append(ext)
                trend=-1; ext=(d,v); continue
        if trend<=0:
            if v<ext[1]: ext=(d,v)
            elif v>ext[1]*(1+th):
                piv.append(ext); trend=1; ext=(d,v)
    piv.append(ext); 
    out=[]
    for a,b in zip(piv,piv[1:]):
        if a[0]==b[0]: continue
        out.append((a[0].date(),b[0].date(),round((b[1]/a[1]-1)*100,1)))
    return out
with open('moves.txt','w') as f:
    for g in grp:
        f.write(f'## {g}\n')
        for m in zigzag(df[g+'_시총'],0.25 if g!='SI·SW' else 0.2): f.write(str(m)+'\n')
print(open('moves.txt').read())
