import json,statistics as st
D=json.load(open('rev_raw.json'))
def num(x):
    try: return float(str(x).replace(',',''))
    except: return None
def pts(s):
    if not s: return []
    return [(d,v) for d,v in zip(s['dates'],s['val']) if v is not None]
def actual(r,q):
    w=r['wfQ']; 
    if q not in w['heads']: return None
    i=w['heads'].index(q); row=w['rows'].get('영업이익(발표기준)') or w['rows'].get('영업이익')
    return num(row[i]) if row and i<len(row) else None
res={}; ev=[]
for c,r in D.items():
    o={'name':r['name'],'sector':r['sector'],'role':r['role']}
    for key,q in [('Q2606','2026/06'),('Q2609','2026/09')]:
        p=pts(r.get(key+'_OP')); A=actual(r,q)
        if len(p)<2 or A is None: o[key]=None; continue
        s0,s4,sf=p[0][1],p[max(0,len(p)-5)][1],p[-1][1]
        e=dict(start_d=p[0][0],final_d=p[-1][0],start=s0,m4=s4,final=sf,actual=A,n=len(p),
               rev=(sf/s0-1)*100 if s0 else None, rev4=(sf/s4-1)*100 if s4 else None,
               surp=(A/sf-1)*100 if sf>0 else None, gap0=(A/s0-1)*100 if s0>0 else None)
        if s0>0 and A!=s0: e['closure']=(sf-s0)/(A-s0)*100
        o[key]=e; ev.append((c,key,e))
    for key in ['Q2612','Q2703','Y26','Y27']:
        p=pts(r.get(key+'_OP')); t=r.get(key+'_OP') or {}
        if len(p)<2: o[key]=None; continue
        cur=p[-1][1]
        def back(k): 
            return p[max(0,len(p)-1-k)][1]
        o[key]=dict(dates=[d for d,_ in p],vals=[v for _,v in p],cur=cur,cur_d=p[-1][0],first=p[0][1],first_d=p[0][0],
            ch4=(cur/back(4)-1)*100 if back(4) else None, ch8=(cur/back(8)-1)*100 if back(8) else None, chall=(cur/p[0][1]-1)*100 if p[0][1] else None,
            tp=[x for x in (t.get('tp') or []) if x], close=t.get('close'))
    res[c]=o
json.dump(res,open('rev_metrics.json','w'),ensure_ascii=False)
# 검정: 과거 2분기
def sgn(x,th=0.5): return 0 if x is None or abs(x)<th else (1 if x>0 else -1)
rows=[(c,k,e) for c,k,e in ev if e['start']>0 and e['final']>0]
dirhit=[sgn(e['rev'])==sgn(e['actual']-e['start'],1e-9) for c,k,e in rows if sgn(e['rev'])!=0]
cont=[(sgn(e['rev']),sgn(e['surp'],1)) for c,k,e in rows if sgn(e['rev'])!=0 and e['surp'] is not None]
print('events',len(ev),'positive base',len(rows))
print('수정 방향이 시작→실제 방향과 같음',sum(dirhit),'/',len(dirhit))
same=sum(1 for a,b in cont if a==b and b!=0); opp=sum(1 for a,b in cont if a==-b and b!=0); flat=sum(1 for a,b in cont if b==0)
print('수정 방향과 서프라이즈 방향: 같음',same,'반대',opp,'±1%내',flat)
for k in ['Q2606','Q2609']:
    R=[e for c,kk,e in rows if kk==k]
    print(k,'n',len(R),'시작대비실제 |gap0| 중앙',st.median(abs(e['gap0']) for e in R),'최종대비실제 |surp| 중앙',st.median(abs(e['surp']) for e in R if e['surp'] is not None),
      '하향수정 비중',sum(1 for e in R if e['rev']<-0.5)/len(R),'상향',sum(1 for e in R if e['rev']>0.5)/len(R))
    for dname,cond in [('하향(<-3%)',lambda e:e['rev']<-3),('보합',lambda e:-3<=e['rev']<=3),('상향(>3%)',lambda e:e['rev']>3)]:
        S=[e['surp'] for e in R if cond(e) and e['surp'] is not None]
        if S: print('  ',dname,len(S),'서프 중앙',round(st.median(S),1),'음(<-1%) 비중',round(sum(1 for x in S if x<-1)/len(S),2))
