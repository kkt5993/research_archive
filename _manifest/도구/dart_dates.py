import os
import csv,json,time,urllib.request,urllib.parse,re,html
U=list(csv.DictReader(open(os.path.join(os.environ.get('REPO',''),'_manifest/데이터/커버리지_유니버스_2026-12-04.csv'))))
DNAME={'NAVER':'NAVER','NC':'엔씨소프트','한컴':'한글과컴퓨터','파수AI':'파수','이글루':'이글루코퍼레이션','HD현대중공업':'HD현대중공업','한라IMS':'한라IMS','LG생활건강':'LG생활건강'}
def search(name,rn,page=1):
    data=urllib.parse.urlencode({'currentPage':page,'maxResults':100,'maxLinks':10,'sort':'date','series':'desc','textCrpCik':'','lateKeyword':'','keyword':'','reportNamePopYn':'N','textkeyword':'','businessCode':'all','autoSearch':'N','option':'corp','textCrpNm':name,'reportName':rn,'startDate':'20240901','endDate':'20261204','decadeType':'','finalReport':'recent','businesses':'all','corporationType':'all','closingAccountsMonth':'all'}).encode()
    req=urllib.request.Request('https://dart.fss.or.kr/dsab007/detailSearch.ax',data=data,headers={'User-Agent':'Mozilla/5.0','X-Requested-With':'XMLHttpRequest','Referer':'https://dart.fss.or.kr/dsab007/main.do'})
    for i in range(5):
        try: h=urllib.request.urlopen(req,timeout=30).read().decode('utf-8','ignore'); break
        except Exception as e: time.sleep(3*(i+1))
    rows=[]
    for tr in re.findall(r'<tr>(.*?)</tr>',h,re.S):
        tds=[re.sub(r'\s+',' ',html.unescape(re.sub('<[^>]+>',' ',t))).strip() for t in re.findall(r'<td[^>]*>(.*?)</td>',tr,re.S)]
        if len(tds)>=5: rows.append({'corp':tds[1],'report':tds[2],'by':tds[3],'date':tds[4]})
    return rows
out={}
for u in U:
    n=DNAME.get(u['종목명'],u['종목명']); r={}
    for rn in ['잠정','분기보고서','반기보고서','사업보고서','손익구조']:
        r[rn]=search(n,rn); time.sleep(1.2)
    out[u['코드']]={'name':u['종목명'],'dart_name':n,**r}
    print(u['종목명'],{k:len(v) for k,v in r.items()},set(x['corp'] for v in r.values() for x in v),flush=True)
json.dump(out,open('dart_dates.json','w'),ensure_ascii=False)
