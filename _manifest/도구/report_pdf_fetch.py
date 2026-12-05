"""WORK 환경변수 폴더 기준. 발표 60일 안 리포트 중 요약에서 추정이 안 뽑힌 건의 PDF를 받아 텍스트로 바꾸고 PDF는 지운다."""
import json,datetime as dt,os,time,random,subprocess,urllib.request
S=os.environ.get('WORK','.').rstrip('/')+'/'  # 작업 폴더: newdocs/nv_reports.json, conv/converge.json, pdfdl/ 이 있는 곳
OUT=S+'pdfdl/'
nv=json.load(open(S+'newdocs/nv_reports.json')); c=json.load(open(S+'conv/converge.json')); rel=c['rel']
pts={(p['code'],p['date'],p['broker']) for p in c['points']}
D=dt.date.fromisoformat
cand=[]
for code,v in nv.items():
    R=sorted(D(x) for x in rel.get(code,{}).values())
    for x in v['reports']:
        d=D(x['writeDate']); nxt=[r for r in R if r>d]
        if not nxt or (nxt[0]-d).days>60: continue
        b=x['brokerName'].replace('투자증권','').replace('증권','')
        if (code,x['writeDate'],b) in pts: continue
        cand.append(dict(code=code,id=str(x['researchId']),date=x['writeDate'],broker=b))
json.dump(cand,open(OUT+'cand.json','w'),ensure_ascii=False)
H={'User-Agent':'Mozilla/5.0'}
def get(u,t=30):
    return urllib.request.urlopen(urllib.request.Request(u,headers=H),timeout=t).read()
done=0
for x in cand:
    txt=OUT+f"{x['code']}_{x['id']}.txt"
    if os.path.exists(txt): continue
    for k in range(4):
        try:
            j=json.loads(get(f"https://m.stock.naver.com/api/research/company/{x['id']}"))
            u=j['researchContent'].get('attachUrl')
            if not u: open(txt,'w').write(''); break
            pdf=OUT+'tmp.pdf'; open(pdf,'wb').write(get(u,60))
            subprocess.run(['pdftotext','-layout','-l','4',pdf,txt],timeout=60)
            os.remove(pdf); done+=1; break
        except Exception as e:
            time.sleep(5*(k+1))
    time.sleep(random.uniform(1.0,2.0))
print('done',done,'of',len(cand))
