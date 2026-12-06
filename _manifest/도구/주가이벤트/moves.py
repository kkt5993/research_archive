import pandas as pd, warnings; warnings.filterwarnings('ignore')
p=pd.read_csv('prices.csv',dtype={'code':str}); p['date']=pd.to_datetime(p['date'].astype(str))
px=p.pivot(index='date',columns='code',values='close')
r=px.pct_change(fill_method=None)
st=r.stack(); print('daily |r|>40%:'); print(st[st.abs()>0.4])
df=pd.read_csv('sector_idx.csv',index_col=0,parse_dates=True)
def zigzag(s,th):
    s=s.resample('W-FRI').last().dropna()
    piv=[]; hi=lo=(s.index[0],s.iloc[0]); trend=0
    for d,v in s.items():
        if v>hi[1]: hi=(d,v)
        if v<lo[1]: lo=(d,v)
        if trend>=0 and v<=hi[1]*(1-th):
            piv.append(('고',)+hi); trend=-1; lo=(d,v)
        elif trend<=0 and v>=lo[1]*(1+th):
            piv.append(('저',)+lo); trend=1; hi=(d,v)
    piv.append(('끝',)+(s.index[-1],s.iloc[-1]))
    piv=[('시작',s.index[0],s.iloc[0])]+piv
    out=[]
    for a,b in zip(piv,piv[1:]):
        if a[1]>=b[1]: continue
        out.append(f'{a[1].date()} → {b[1].date()}  {a[2]:.0f}→{b[2]:.0f}  {(b[2]/a[2]-1)*100:+.1f}%')
    return out
with open('moves15.txt','w') as f:
    for g in ['조선','화장품','미용기기','인터넷','게임','보안','SI·SW','코스피']:
        col=g if g=='코스피' else g+'_시총'
        f.write(f'## {g} (시총가중, 주간, 15%)\n'+'\n'.join(zigzag(df[col],0.15))+'\n')
print(open('moves15.txt').read())
