import json,csv,statistics as st,os
from collections import defaultdict,Counter
P=json.load(open('converge.json'))['points']
U={r['코드']:r for r in csv.DictReader(open(os.path.join(os.environ.get('REPO',''),'_manifest/데이터/커버리지_유니버스_2026-12-04.csv')))}
o=[]
def med(v): return st.median(v)*100
B=[(1,7),(8,14),(15,30),(31,60),(61,120)]
o.append('BUCKETS')
for a,b in B:
    v=[p for p in P if a<=p['days']<=b]; pr=[p for p in v if 'cerr' in p]
    o.append(f"| {a}–{b}일 | {len(v)} | {med([abs(p['err']) for p in v]):.1f}% | {sum(abs(p['err'])<=.05 for p in v)}/{len(v)} | {sum(abs(p['err'])<=.10 for p in v)}/{len(v)} | {len(pr)} | {med([abs(p['cerr']) for p in pr]) if pr else float('nan'):.1f}% | {sum(abs(p['err'])<abs(p['cerr']) for p in pr)}/{len(pr)} |")
o.append('YEAR')
for y in ['24','25','26']:
    v=[p for p in P if p['q'][:2]==y]; 
    if v: o.append(f"{y} n={len(v)} med={med([abs(p['err']) for p in v]):.1f} bias={med([p['err'] for p in v]):+.1f}")
o.append('SIGN bias (est above actual share)')
for a,b in B:
    v=[p for p in P if a<=p['days']<=b]
    if v: o.append(f"{a}-{b}: over {sum(p['err']>0 for p in v)}/{len(v)} median signed {med([p['err'] for p in v]):+.1f}")
o.append('SECTOR')
sec=defaultdict(list)
for p in P: sec[U[p['code']]['섹터']].append(p)
for s,v in sorted(sec.items(),key=lambda t:-len(t[1])):
    o.append(f"| {s} | {len({p['code'] for p in v})} | {len(v)} | {med([abs(p['err']) for p in v]):.1f}% | {med([p['err'] for p in v]):+.1f}% | {sum(p['err']>0 for p in v)}/{len(v)} |")
o.append('PAIRED same broker same q earlier vs later (days gap>=7)')
g=defaultdict(list)
for p in P: g[(p['code'],p['q'],p['broker'])].append(p)
n=c=0; ex=[]
for k,v in g.items():
    v=sorted(v,key=lambda p:-p['days'])
    if len(v)>=2 and v[0]['days']-v[-1]['days']>=7:
        n+=1; c+= abs(v[-1]['err'])<abs(v[0]['err']); ex.append((k,v[0]['days'],round(v[0]['err']*100,1),v[-1]['days'],round(v[-1]['err']*100,1)))
o.append(f'{c}/{n}'); o+= [str(e) for e in ex]
o.append('STOCK-Q earliest vs latest any broker (gap>=14)')
g2=defaultdict(list)
for p in P: g2[(p['code'],p['q'])].append(p)
n=c=0;ch=[]
for k,v in g2.items():
    v=sorted(v,key=lambda p:-p['days'])
    if len(v)>=2 and v[0]['days']-v[-1]['days']>=14:
        n+=1;c+=abs(v[-1]['err'])<abs(v[0]['err']); ch.append((abs(v[0]['err']),abs(v[-1]['err'])))
o.append(f"{c}/{n} med early {med([a for a,b in ch]):.1f} late {med([b for a,b in ch]):.1f}")
o.append('BROKER >=5')
bb=defaultdict(list)
for p in P: bb[p['broker']].append(p)
for b,v in sorted(bb.items(),key=lambda t:-len(t[1])):
    if len(v)<5: continue
    e=[abs(p['err']) for p in v]; pr=[p for p in v if 'cerr' in p]
    o.append(f"| {b} | {len(v)} | {len({p['code'] for p in v})} | {med([p['days']/100 for p in v])*1:.0f}일 | {med(e):.1f}% | {sum(x<=.05 for x in e)}/{len(v)} | {med([p['err'] for p in v]):+.1f}% | {sum(abs(p['err'])<abs(p['cerr']) for p in pr)}/{len(pr)} |")
o.append('DIRECTION')
for a,b in [(1,14),(15,60)]:
    pr=[p for p in P if a<=p['days']<=b and 'cerr' in p and abs(p['op']/p['cons']-1)>0.01]
    o.append(f"{a}-{b}: {sum((p['op']>p['cons'])==(p['actual']>p['cons']) for p in pr)}/{len(pr)}; est>cons {sum(p['op']>p['cons'] for p in pr)} hit {sum(p['op']>p['cons'] and p['actual']>p['cons'] for p in pr)}; est<cons {sum(p['op']<p['cons'] for p in pr)} hit {sum(p['op']<p['cons'] and p['actual']<p['cons'] for p in pr)}")
o.append(f"TOTAL pts {len(P)} stocks {len({p['code'] for p in P})} sq {len({(p['code'],p['q']) for p in P})} brokers {len(bb)} cons-pairs {sum('cerr' in p for p in P)} asrc {Counter(p['asrc'] for p in P)}")
open('summ.md','w').write('\n'.join(o))
o=[]
o.append('SOURCE')
for name,f in [('요약',lambda p:p.get('src')!='pdf'),('PDF 본문',lambda p:p.get('how')=='문장'),('PDF 표',lambda p:p.get('how')=='표')]:
    v=[p for p in P if f(p)]
    if v: o.append(f"| {name} | {len(v)} | {len({p['code'] for p in v})} | {len({p['broker'] for p in v})} | {med([abs(p['err']) for p in v]):.1f}% | {med([p['err'] for p in v]):+.1f}% |")
o.append('BUCKET by source (summary / pdf)')
for a,b in B:
    s=[p for p in P if a<=p['days']<=b and p.get('src')!='pdf']; q=[p for p in P if a<=p['days']<=b and p.get('src')=='pdf']
    o.append(f"{a}-{b}: sum {len(s)} {med([abs(p['err']) for p in s]) if s else float('nan'):.1f} | pdf {len(q)} {med([abs(p['err']) for p in q]) if q else float('nan'):.1f}")
o.append('BROKER >=8 all sources')
for b,v in sorted(bb.items(),key=lambda t:-len(t[1])):
    if len(v)<8: continue
    e=[abs(p['err']) for p in v]
    o.append(f"| {b} | {len(v)} | {len({p['code'] for p in v})} | {med([p['days'] for p in v])/100:.0f}일 | {med(e):.1f}% | {sum(x<=.05 for x in e)}/{len(v)} | {med([p['err'] for p in v]):+.1f}% | {sum(p.get('src')=='pdf' for p in v)} |")
open('summ.md','a').write('\n'+'\n'.join(o))
