import pandas as pd, numpy as np, warnings; warnings.filterwarnings('ignore')
def load(f):
    p=pd.read_csv(f,dtype={'code':str}); p['date']=pd.to_datetime(p['date'].astype(str)); return p.pivot_table(index='date',columns='code',values='close')
y=load('prices_yf.csv'); n=load('prices.csv')
U='_manifest/데이터/커버리지_유니버스_2026-12-04.csv'
u=pd.read_csv(U,dtype={'코드':str}); u['종가n']=u['종가'].str.replace(',','').astype(float); u['shares']=u['시총억']*1e8/u['종가n']
codes=list(u['코드'])
ry=y[codes].pct_change(fill_method=None); rn=n[codes].pct_change(fill_method=None)
lim=pd.Series(np.where(ry.index<'2015-06-15',0.155,0.305),index=ry.index)
ry=ry.where(~(ry.abs().gt(lim,axis=0)),0.0)
cut=n.index[1]
idxall=ry.index.union(rn.index)
r=pd.concat([ry[ry.index<cut],rn[rn.index>=cut]]).reindex(idxall)
r=r[r.index>=cut].combine_first(r) if False else r
# price level reconstruct for cap weights: back out from current price
lvl=(1+r.fillna(0)).cumprod(); lvl=lvl/lvl.iloc[-1]*u.set_index('코드')['종가n']
FIRST={'018260':'2014-11-14','095660':'2007-07-02'}
alive=pd.DataFrame(False,index=r.index,columns=codes)
for c in codes:
    first=y[c].first_valid_index(); fn=n[c].first_valid_index()
    f=min([d for d in [first,fn] if d is not None])
    if c in FIRST: f=max(f,pd.Timestamp(FIRST[c]))
    alive.loc[alive.index>f,c]=True
sh=u.set_index('코드')['shares']; cap=lvl*sh
grp={'조선':['조선'],'화장품':['화장품'],'미용기기':['미용기기·미용의료'],'인터넷':['인터넷'],'게임':['게임'],'보안':['보안'],'SI·SW':['SI·IT서비스','소프트웨어']}
minn={k:2 for k in grp}; minn['보안']=3
out={}
for g,secs in grp.items():
    cs=list(u[u['섹터'].isin(secs)]['코드'])
    v=alive[cs]&r[cs].notna(); w=cap[cs].shift(1).where(v,0)
    cw=(r[cs].where(v,0)*w).sum(axis=1)/w.sum(axis=1)
    nn=v.sum(axis=1); start=nn[nn>=minn[g]].index[0]
    s=(1+cw[cw.index>=start].fillna(0)).cumprod(); out[g]=s; out[g+'_n']=nn
    print(g,'start',start.date(),'n',int(nn.iloc[-1]))
idx=y[['KOSPI','KOSDAQ','SPX','NASDAQ','RUT','N225','SHCOMP','TAIEX','SX5E']]
df=pd.DataFrame(out).join(idx,how='outer')
df.to_csv('long_idx.csv')
print(df[['KOSPI']].dropna().iloc[-1], df.index.min().date())
