# -*- coding: utf-8 -*-
"""정확도 상위 애널리스트의 최근 리포트 본문 추출 (맥미니에서 실행, 원장 읽기 전용 사본).

    python3 정확도상위_리포트추출.py   → /tmp/sel_txt/<업종>__<발간일>__<애널>__<종목>__<source_id>.txt + _manifest.json

SEL 명단은 _애널리스트_정확도_가중컨센_<날짜>.md 순위에서 상대오차 음수이고 지금도 그 업종 리포트를 내는 사람.
이미지 PDF(본문 추출 0자)는 맥북에서 정확도상위_리포트OCR.swift(macOS Vision)로 1–3쪽을 OCR한다.
산업·연간전망 리포트는 앞 14쪽까지 따로 뽑았다. 데일리·위클리는 업데이트 문서에서 뺐다.
"""
import duckdb, json, os, re, fitz
U=json.load(open("/tmp/u.json"))["sectors"]
SEL={"조선":["한승한","이한결","양승윤"],
     "화장품":["신민수","형권훈","김지영","권우정","한유정"],  # 정한솔 제외: 대신 12/1 리포트는 로스터 오귀속(실제 김다혜)
     "인터넷게임":["정의훈","임희석","이준호","박수영","남효지"]}
c=duckdb.connect("/Users/benopenclaw/research-site/stable/warehouse/research.ro.duckdb",read_only=True)
os.makedirs("/tmp/sel_txt",exist_ok=True)
man=[]
for s,names in SEL.items():
    tk=list(U[s])
    for n in names:
        rows=c.execute("""select r.source_id,r.published_at,r.firm,coalesce(r.analyst,r.analyst_raw),r.ticker,r.name,r.title,r.opinion,r.target_price,r.source,r.body,
              (select path from report_pdf_files p where p.source_id=r.source_id and p.status='ok' limit 1) path
            from reports r where r.published_at>=date '2026-10-22' and (r.analyst=? or r.analyst_raw like ?)""",[n,"%"+n+"%"]).fetchall()
        for r in rows:
            sid,pub,firm,an,t,nm,ti,op,tp,src,body,path=r
            if t and t not in tk: continue   # 다른 업종 종목 제외
            if not t:
                KW={"조선":["조선","해양","선박","마스가","MASGA","LNG","엔진","방산","함정","해군","MEPC","선가","수주","HD현대","한화오션","삼성중공업","한수위","리레이팅"],
                    "화장품":["화장품","뷰티","미용","톡신","올리브영","ODM","인디","K-뷰티","K뷰티","Corporate Day","코스메틱","에스테틱"],
                    "인터넷게임":["인터넷","게임","플랫폼","AI","광고","웹툰","콘텐츠","OUTLOOK","한한령","트래픽","컴퓨트","SW","엔터","팬덤"]}[s]
                if not any(k in (ti or "") for k in KW): continue
            if s=="인터넷게임" and t is None and n=="박수영": pass
            txt=""
            if path and os.path.exists(path):
                try:
                    d=fitz.open(path); txt="\n".join(d[i].get_text() for i in range(min(3,len(d))))
                except Exception as e: txt=""
                txt=txt.replace("\x00","")
            fn=f"/tmp/sel_txt/{s}__{pub}__{n}__{(nm or 'IND')}__{re.sub(r'[^0-9A-Za-z가-힣]','_',sid)}.txt"
            open(fn,"w").write(f"# {pub} {firm} {an} | {nm} {t} | {ti} | {op} TP {tp} | {src}\n## body\n{body or ''}\n## pdf(p1-3)\n{txt}")
            man.append(dict(sector=s,analyst=n,pub=str(pub),firm=firm,ticker=t,name=nm,title=ti,opinion=op,tp=tp,source=src,sid=sid,has_pdf=bool(txt.strip()),file=os.path.basename(fn),chars=len(txt)))
json.dump(man,open("/tmp/sel_txt/_manifest.json","w"),ensure_ascii=False)
import collections
print(collections.Counter((m["sector"],m["has_pdf"]) for m in man))
