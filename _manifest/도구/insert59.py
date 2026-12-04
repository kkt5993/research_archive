"""5-A절에 '발표 전 증권사 추정과 실제' 소절을 넣는다. 번호: 같은 제목이 있으면 그 자리, '(메인이 채운다)' 자리표시가 있으면 그 번호, 없으면 5-A 마지막 번호+1."""
import csv,glob,os,re,sys
R=os.environ.get('REPO','.').rstrip('/')+'/'
U={r['코드']:r for r in csv.DictReader(open(R+'_manifest/데이터/커버리지_유니버스_2026-12-04.csv'))}
N={r['종목명']:r['코드'] for r in U.values()}
H=re.compile(r'^#{2,3} ',re.M)
for name in sys.argv[1:]:
    code=N[name]; fs=glob.glob(R+f'10_국내주식/*/{name}_심층분석리포트.md')
    if len(fs)!=1: print('FILE?',name,fs); continue
    f=fs[0]; s=open(f).read(); body=open(f'sec59/{code}.md').read().split('\n',1)[1].strip('\n')
    a=re.search(r'^## 5-A\.',s,re.M)
    if not a: print('NO 5-A',name); continue
    aend=(re.compile(r'^## ',re.M).search(s,a.end()) or re.search(r'\Z',s)).start()
    subs=list(re.finditer(r'^### 5-A-(\d+)\.(.*)$',s[:aend],re.M))
    tgt=[m for m in subs if '발표 전 증권사 추정과 실제' in m.group(2)] or [m for m in subs if '메인이 채운다' in m.group(2) or '메인이 채운다' in s[m.end():m.end()+200].split('\n###')[0]]
    if tgt:
        m=tgt[0]; n=m.group(1); end=H.search(s,m.end()).start()
        s=s[:m.start()]+f'### 5-A-{n}. 발표 전 증권사 추정과 실제 (분기 영업이익)\n\n{body}\n\n'+s[end:]; how='replace'
    else:
        n=max(int(m.group(1)) for m in subs)+1 if subs else 1
        s=s[:aend].rstrip('\n')+f'\n\n### 5-A-{n}. 발표 전 증권사 추정과 실제 (분기 영업이익)\n\n{body}\n\n'+s[aend:]; how='append'
    open(f,'w').write(s); print(how,f'5-A-{n}',name)
