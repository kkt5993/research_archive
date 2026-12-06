import pandas as pd, numpy as np, matplotlib, sys, os, re, textwrap, warnings; warnings.filterwarnings('ignore')
matplotlib.use('Agg'); import matplotlib.pyplot as plt, matplotlib.dates as mdates, matplotlib.ticker as mt
from matplotlib import font_manager as fm
fm.fontManager.addfont('/System/Library/Fonts/AppleSDGothicNeo.ttc')
plt.rcParams['font.family']='Apple SD Gothic Neo'; plt.rcParams['axes.unicode_minus']=False
df=pd.read_csv('long_idx.csv',index_col=0,parse_dates=True)
OUT=sys.argv[1]; NMAX=int(sys.argv[2]); files=sys.argv[3:]
os.makedirs(OUT,exist_ok=True)
ev=pd.concat([pd.read_csv(f,dtype=str) for f in files]) if files else pd.DataFrame(columns='섹터,전환점날짜,전환유형,구간등락,라벨'.split(','))
# pivots
piv={}; cur=None
for l in open('moves_long.txt'):
    m=re.match(r'## (\S+)',l)
    if m: cur=m.group(1); piv[cur]=[]; continue
    a=re.match(r'(고점|저점) (\S+) → (\S+)\s+(\S+)%',l)
    if a: piv[cur].append((a.group(2),a.group(1),float(a.group(4))))
NAMES={'KOSPI':'코스피','KOSDAQ':'코스닥','SPX':'S&P500','NASDAQ':'나스닥 종합','RUT':'러셀2000','N225':'닛케이225','SHCOMP':'상하이종합','TAIEX':'대만 가권','SX5E':'유로스톡스50',
 '조선':'조선 13종목','화장품':'화장품 9종목','미용기기':'미용기기·미용의료 4종목','인터넷':'인터넷 3종목','게임':'게임 11종목','보안':'보안 8종목','SI·SW':'SI·SW 3종목'}
SECT=['조선','화장품','미용기기','인터넷','게임','보안','SI·SW']
FS=7.0; WRAP=15
def wlen(s): return sum(1.0 if ord(c)>0x1100 else 0.55 for c in s)
def draw(key,fn):
    s=df[key].dropna(); X0=s.index[0]-pd.Timedelta(days=(s.index[-1]-s.index[0]).days*0.01); X1=s.index[-1]+pd.Timedelta(days=(s.index[-1]-s.index[0]).days*0.01)
    s=s/s.iloc[0]*100
    fig,ax=plt.subplots(figsize=(16,7.8),dpi=130)
    ax.plot(s.index,s,color='#4a9fd8' if key in SECT else '#1f4e79',lw=1.3,label=NAMES[key]+(' 시총가중' if key in SECT else ''))
    if key in SECT:
        k=df['KOSPI'].reindex(s.index).ffill(); k=k/k.iloc[0]*100
        ax.plot(k.index,k,color='#b22222',lw=1.2,label='코스피')
        hi=max(s.max(),k.max()); lo=min(s.min(),k.min())
    else: hi,lo=s.max(),s.min()
    ax.set_yscale('log'); ax.set_xlim(X0,X1)
    lr=np.log10(hi/lo); ax.set_ylim(lo/10**(lr*0.38), hi*10**(lr*0.62))
    ax.yaxis.set_major_formatter(mt.FuncFormatter(lambda v,p: f'{v:,.0f}' if v>=1 else f'{v:g}'))
    # choose pivots
    pv=piv.get(key,[]); P=[]
    allp=[i for i,x in enumerate(pv) if x[1]=='고점']
    rec=[i for i in allp if pv[i][0]>='2010-01-01']
    if len(rec)>NMAX//2: rec=sorted(rec,key=lambda i:pv[i][2])[:NMAX//2]
    old=sorted([i for i in allp if i not in rec],key=lambda i:pv[i][2])[:max(NMAX//2-len(rec),4)]
    peaks=rec+old
    for i in peaks:
        P.append(pv[i])
        if i+1<len(pv): P.append(pv[i+1])
    P=list(dict.fromkeys(P))
    sub=ev[ev['섹터']==key]
    W_IN=16*0.9*72; dpp=(X1-X0).days/W_IN
    lanes={True:[],False:[]}; TOP=[0.995,0.88,0.765,0.65]; BOT=[0.005,0.12,0.235]
    for d,t,pct in sorted(P):
        dd=s.index[s.index.get_indexer([pd.Timestamp(d)],method='nearest')[0]]; y=s.loc[dd]; up=t=='고점'
        g=sub[sub['전환점날짜']==d]
        labs=g.sort_values('라벨')['라벨'].tolist()[:2] if len(g) else []
        head=f'{d[:7]} {pct:+.0f}%'
        lines=[head]+[x for l in labs for x in textwrap.wrap(l,WRAP)]
        txt='\n'.join(lines); w=max(wlen(l) for l in lines)*FS*1.05+10
        half=pd.Timedelta(days=w*dpp/2+5); cx=min(max(dd,X0+half),X1-half)
        L=lanes[up]; ys=TOP if up else BOT
        lv=next((i for i,e in enumerate(L) if e<cx-half),None)
        if lv is None: lv=len(L); L.append(cx+half)
        else: L[lv]=cx+half
        lv=min(lv,len(ys)-1)
        ax.annotate(txt,xy=(dd,y),xytext=(cx,ys[lv]),textcoords=('data','axes fraction'),ha='center',va='top' if up else 'bottom',
            fontsize=FS,linespacing=1.12,bbox=dict(boxstyle='square,pad=0.28',fc='#f2f2f2',ec='#555',lw=0.6),
            arrowprops=dict(arrowstyle='-',ls='--',lw=0.55,color='#333',shrinkA=0,shrinkB=3),zorder=5)
        ax.plot([dd],[y],marker='v' if up else '^',color='#222',ms=4.5,zorder=6)
    st=s.index[0].strftime('%Y-%m-%d')
    ttl=f'{NAMES[key]}와 코스피' if key in SECT else NAMES[key]
    ax.set_title(f'{ttl} ({st} = 100, 로그 눈금)',fontsize=14,fontweight='bold',pad=26)
    yrs=(s.index[-1]-s.index[0]).days/365
    ax.xaxis.set_major_locator(mdates.YearLocator(10 if yrs>60 else 5 if yrs>25 else 2 if yrs>12 else 1)); ax.xaxis.set_major_formatter(mdates.DateFormatter('%Y'))
    ax.grid(axis='y',ls='--',alpha=0.35); ax.legend(loc='lower center',bbox_to_anchor=(0.5,1.0),ncol=2,fontsize=9,frameon=False)
    for sp in ['top','right']: ax.spines[sp].set_visible(False)
    th='40%' if key=='보안' else '30%' if key in SECT else '20%'
    src='Yahoo Finance 일별 종가' if key not in SECT else 'Yahoo Finance(2018-10 이전)·네이버 금융(이후) 수정종가. 2026-12-04 주식수 고정 시총가중, 상장 전 제외 연쇄 연결, 생존 종목만'
    fig.text(0.01,0.012,f'자료: {src}. ▼고점 ▲저점: 주간 종가 {th} 이상 반전, 하락 폭 상위 {NMAX//2}개 고점과 그 뒤 저점만 표시(전체는 이벤트 표). 상자: 전환점 월·다음 전환점까지 등락·계기 사건',fontsize=7,color='#444')
    fig.tight_layout(rect=(0,0.03,1,1)); fig.savefig(f'{OUT}/{fn}.png'); plt.close(fig)
keys=['KOSPI','KOSDAQ','SPX','NASDAQ','RUT','N225','SHCOMP','TAIEX','SX5E']+SECT
for i,k in enumerate(keys,1): draw(k,f'L{i:02d}_{NAMES[k].split(" ")[0]}')
print('done')
