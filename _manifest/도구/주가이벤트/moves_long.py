import pandas as pd, warnings; warnings.filterwarnings('ignore')
df=pd.read_csv('long_idx.csv',index_col=0,parse_dates=True)
def zigzag(s,th):
    s=s.dropna().resample('W-FRI').last().dropna()
    piv=[('시작',s.index[0],s.iloc[0])]; hi=lo=(s.index[0],s.iloc[0]); trend=0
    for d,v in s.items():
        if v>hi[1]: hi=(d,v)
        if v<lo[1]: lo=(d,v)
        if trend>=0 and v<=hi[1]*(1-th): piv.append(('고점',)+hi); trend=-1; lo=(d,v)
        elif trend<=0 and v>=lo[1]*(1+th): piv.append(('저점',)+lo); trend=1; hi=(d,v)
    piv.append(('끝',s.index[-1],s.iloc[-1]))
    return [(a[0],a[1].date(),b[1].date(),round((b[2]/a[2]-1)*100,1)) for a,b in zip(piv,piv[1:]) if a[1]<b[1]]
TH={'조선':.3,'화장품':.3,'미용기기':.3,'인터넷':.3,'게임':.3,'보안':.4,'SI·SW':.3}
with open('moves_long.txt','w') as f:
    for c in ['KOSPI','KOSDAQ','SPX','NASDAQ','RUT','N225','SHCOMP','TAIEX','SX5E']+list(TH):
        th=TH.get(c,.2); z=zigzag(df[c],th)
        f.write(f'## {c} (주간 종가, {int(th*100)}% 반전, {df[c].first_valid_index().date()}–)\n')
        for t,a,b,p in z: f.write(f'{t} {a} → {b}  {p:+.1f}%\n')
import collections
for l in open('moves_long.txt'):
    if l.startswith('##'): print(l.strip(),end=' : ')
    elif l.startswith('끝') or True: pass
print()
