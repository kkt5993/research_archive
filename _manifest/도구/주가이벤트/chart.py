import pandas as pd, numpy as np, matplotlib, sys, os, textwrap, warnings; warnings.filterwarnings('ignore')
matplotlib.use('Agg'); import matplotlib.pyplot as plt, matplotlib.dates as mdates
from matplotlib import font_manager as fm
fm.fontManager.addfont('/System/Library/Fonts/AppleSDGothicNeo.ttc')
plt.rcParams['font.family']='Apple SD Gothic Neo'; plt.rcParams['axes.unicode_minus']=False
df=pd.read_csv('sector_idx.csv',index_col=0,parse_dates=True)
OUT=sys.argv[1]; os.makedirs(OUT,exist_ok=True)
ev=pd.concat([pd.read_csv(f,dtype=str) for f in sys.argv[2:]]) if len(sys.argv)>2 else pd.DataFrame(columns=['섹터'])
NAMES={'조선':'조선 13종목','화장품':'화장품 9종목','미용기기':'미용기기·미용의료 4종목','인터넷':'인터넷 3종목','게임':'게임 11종목','보안':'보안 8종목','SI·SW':'SI·SW 3종목','시장':'코스피'}
X0,X1=pd.Timestamp('2019-12-01'),pd.Timestamp('2027-01-20')
FS=7.2; WRAP=16
def wlen(s): return sum(1.0 if ord(c)>0x1100 else 0.55 for c in s)
def place(ax,s,sub):
    W_IN=ax.get_window_extent().width/ax.figure.dpi*72  # axes width pt
    dpp=(X1-X0).days/W_IN
    lanes={True:[],False:[]}
    TOP=[0.995,0.875,0.755,0.635]; BOT=[0.005,0.125,0.245]
    for d,grp in sub.groupby('전환점날짜',sort=True):
        dd=s.index[s.index.get_indexer([pd.Timestamp(d)],method='nearest')[0]]
        y=s.loc[dd]; up=grp['전환유형'].iloc[0]=='고점'
        lines=[]
        for l in grp.sort_values('라벨')['라벨']: lines+=textwrap.wrap(l,WRAP)
        txt='\n'.join(lines); w=max(wlen(l) for l in lines)*FS*1.05+10
        half=pd.Timedelta(days=w*dpp/2+8)
        cx=min(max(dd,X0+half),X1-half)
        L=lanes[up]; ys=TOP if up else BOT
        lv=next((i for i,e in enumerate(L) if e<cx-half),None)
        if lv is None:
            lv=len(L); L.append(cx+half)
        else: L[lv]=cx+half
        lv=min(lv,len(ys)-1)
        ax.annotate(txt,xy=(dd,y),xycoords='data',xytext=(cx,ys[lv]),textcoords=('data','axes fraction'),
            ha='center',va='top' if up else 'bottom',fontsize=FS,fontweight='bold',linespacing=1.15,
            bbox=dict(boxstyle='square,pad=0.3',fc='#f2f2f2',ec='#555',lw=0.7),
            arrowprops=dict(arrowstyle='-',ls='--',lw=0.6,color='#333',shrinkA=0,shrinkB=3),zorder=5)
        ax.plot([dd],[y],marker='v' if up else '^',color='#222',ms=5,zorder=6)
def draw(sec,fn):
    k=df['코스피']
    s=k if sec=='시장' else df[sec+'_시총']
    fig,ax=plt.subplots(figsize=(15,7.6),dpi=130)
    if sec!='시장': ax.plot(s.index,s,color='#4a9fd8',lw=1.6,label=f'{NAMES[sec]} 시총가중')
    ax.plot(k.index,k,color='#b22222',lw=1.6,label='코스피')
    hi=max(s.max(),k.max()); lo=min(s.min(),k.min())
    ax.set_xlim(X0,X1); ax.set_ylim(lo-(hi-lo)*0.42, hi+(hi-lo)*0.72)
    stp=50 if hi<300 else 100
    ax.set_yticks(np.arange(max(0,np.floor(lo/stp)*stp),hi+stp,stp))
    sub=ev[ev['섹터']==sec]
    if len(sub): place(ax,s,sub)
    ax.axhline(100,color='#999',lw=0.5)
    ttl='코스피' if sec=='시장' else f'{NAMES[sec]}와 코스피'
    ax.set_title(f'{ttl} (2020-01-02 = 100)',fontsize=14,fontweight='bold',pad=26)
    ax.set_ylabel('2020-01-02 = 100'); ax.grid(axis='y',ls='--',alpha=0.4)
    ax.xaxis.set_major_locator(mdates.MonthLocator(bymonth=[1,7])); ax.xaxis.set_major_formatter(mdates.DateFormatter('%y-%m'))
    plt.setp(ax.get_xticklabels(),fontsize=8)
    ax.legend(loc='lower center',bbox_to_anchor=(0.5,1.0),ncol=2,fontsize=9,frameon=False)
    for sp in ['top','right']: ax.spines[sp].set_visible(False)
    fig.text(0.01,0.012,'자료: 네이버 금융 일별 수정종가(2026-12-04까지). 시총가중은 2026-12-04 주식수 고정, 상장 전 종목 제외 후 연쇄 연결. ▼고점 ▲저점: 주간 종가 15% 이상 반전. 상자: 그 전환점 전후의 계기 사건. 마지막 점(2026-12-04)은 확정 전환점이 아님',fontsize=7.2,color='#444')
    fig.tight_layout(rect=(0,0.03,1,1)); fig.savefig(f'{OUT}/{fn}.png'); plt.close(fig)
for i,sec in enumerate(NAMES,1): draw(sec,f'{i:02d}_{sec}')
print('done')
