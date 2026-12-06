import yfinance as yf, pandas as pd, csv, time
u=list(csv.DictReader(open('_manifest/데이터/커버리지_유니버스_2026-12-04.csv')))
rows=[]
for r in u:
    t=r['코드']+('.KS' if r['시장']=='코스피' else '.KQ')
    h=yf.Ticker(t).history(period='max',auto_adjust=False)
    if len(h)==0:
        t=r['코드']+('.KQ' if r['시장']=='코스피' else '.KS'); h=yf.Ticker(t).history(period='max',auto_adjust=False)
    print(r['종목명'],t,len(h),h.index[0].date() if len(h) else '-',flush=True)
    for d,c in h['Close'].items(): rows.append([r['코드'],d.strftime('%Y%m%d'),c])
idx={'KOSPI':'^KS11','KOSDAQ':'^KQ11','SPX':'^GSPC','NASDAQ':'^IXIC','RUT':'^RUT','N225':'^N225','SHCOMP':'000001.SS','TAIEX':'^TWII','SX5E':'^STOXX50E'}
for k,t in idx.items():
    h=yf.Ticker(t).history(period='max',auto_adjust=False)
    for d,c in h['Close'].items(): rows.append([k,d.strftime('%Y%m%d'),c])
pd.DataFrame(rows,columns=['code','date','close']).to_csv('prices_yf.csv',index=False)
