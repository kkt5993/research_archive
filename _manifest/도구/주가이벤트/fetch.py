import csv,requests,re,time,json,sys
U='_manifest/데이터/커버리지_유니버스_2026-12-04.csv'
rows=list(csv.DictReader(open(U)))
syms=[(r['코드'],r['종목명'],r['섹터'],r['시총억'],r['종가']) for r in rows]+[('KOSPI','코스피','지수','',''),('KOSDAQ','코스닥','지수','','')]
out=open('prices.csv','w',newline=''); w=csv.writer(out); w.writerow(['code','date','close'])
miss=[]
for code,name,*_ in syms:
    t=requests.get(f'https://fchart.stock.naver.com/sise.nhn?symbol={code}&timeframe=day&count=2000&requestType=0',timeout=20,headers={'User-Agent':'Mozilla/5.0'}).text
    items=re.findall(r'data="([^"]+)"',t)
    if not items: miss.append(code)
    for it in items:
        d,o,h,l,c,v=it.split('|'); w.writerow([code,d,c])
    print(code,name,len(items),items[0][:8] if items else '-',flush=True); time.sleep(0.4)
print('miss',miss)
