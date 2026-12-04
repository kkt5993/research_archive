"""컨센서스 수정 방향 도구 (2026-12-04). 작업 폴더에서 fetch_rev.py → analyze.py → gen.py → main_doc.py 순서로 돌린다.
중간 파일(rev_raw.json, rev_metrics.json)은 작업 폴더에 생긴다."""
import os
REPO=os.path.abspath(os.path.join(os.path.dirname(__file__),'..','..'))
import json,urllib.request,csv,time,re,html,sys
U=list(csv.DictReader(open(REPO+'/_manifest/데이터/커버리지_유니버스_2026-12-04.csv')))
def g(u,ref=None):
    for i in range(8):
        try: return urllib.request.urlopen(urllib.request.Request(u,headers={'User-Agent':'Mozilla/5.0','Referer':ref or u}),timeout=20).read().decode('utf-8','ignore')
        except Exception as e: err=e; time.sleep(2*(i+1))
    raise err
def series(c,yymm,frq,acc):
    b=g(f"https://navercomp.wisereport.co.kr/v2/company/ajax/cF5001.aspx?cmp_cd={c}&dt=20261204&yymm={yymm}&frq={frq}&acc_cd={acc}&fingubun=MAIN&chartType=svg")
    try: d=json.loads(b); c2=json.loads(d['chart2']); c1=json.loads(d['chart1'])
    except Exception: return None
    return {'dates':c2['categories'],'val':c2['select_item'],'close':c2['close_price'],'tp':c2['target_price']}
from wfparse import parse
import os
out=json.load(open('rev_raw.json')) if os.path.exists('rev_raw.json') else {}
for u in U:
    c=u['코드']
    if c in out: continue
    r={'name':u['종목명'],'sector':u['섹터'],'role':u['역할']}
    for key,yymm,frq in [('Q2606','202606','Q'),('Q2609','202609','Q'),('Q2612','202612','Q'),('Q2703','202703','Q'),('Y26','202612','Y'),('Y27','202712','Y')]:
        for acc,an in [('121500','OP'),('121000','SALES')]:
            r[f'{key}_{an}']=series(c,yymm,frq,acc); time.sleep(0.25)
    ref=f'https://navercomp.wisereport.co.kr/v2/company/c1010001.aspx?cmp_cd={c}'
    p=re.search(r"encparam: '([^']*)'",g(ref)).group(1)
    r['wfQ']=parse(g(f'https://navercomp.wisereport.co.kr/v2/company/ajax/cF1001.aspx?cmp_cd={c}&fin_typ=0&freq_typ=Q&encparam={p}&id=',ref))
    out[c]=r; print(u['종목명'],flush=True)
    json.dump(out,open('rev_raw.json','w'),ensure_ascii=False)
