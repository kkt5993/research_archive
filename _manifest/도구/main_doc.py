"""컨센서스 수정 방향 도구 (2026-12-04). 작업 폴더에서 fetch_rev.py → analyze.py → gen.py → main_doc.py 순서로 돌린다.
중간 파일(rev_raw.json, rev_metrics.json)은 작업 폴더에 생긴다."""
import os
import json,csv,statistics as st
R=json.load(open('rev_metrics.json'))
REPO=os.path.abspath(os.path.join(os.path.dirname(__file__),'..','..'))
U=list(csv.DictReader(open(REPO+'/_manifest/데이터/커버리지_유니버스_2026-12-04.csv')))
cov={u['코드']:{'n12':int(u['리포트12M'])} for u in U}
def f(x): return '–' if x is None else f'{x:,.0f}'
def p(x): return '–' if x is None else f'{x:+.1f}%'
def link(u):
    import glob; g=glob.glob(f"{REPO}/10_국내주식/*/{u['종목명']}_심층분석리포트.md")[0]
    return f"[{u['종목명']}](./{g.split('10_국내주식/')[1]})"
ev=[(u,k,R[u['코드']][k]) for u in U for k in ['Q2606','Q2609'] if R[u['코드']].get(k)]
pos=[(u,k,e) for u,k,e in ev if e['start']>0 and e['final']>0]
def sg(x,th=0.5): return 0 if x is None or abs(x)<th else (1 if x>0 else -1)
dh=[sg(e['rev'])==sg(e['actual']-e['start'],1e-9) for u,k,e in pos if sg(e['rev'])]
cont=[(sg(e['rev']),sg(e['surp'],1)) for u,k,e in pos if sg(e['rev'])]
same=sum(a==b and b for a,b in cont); opp=sum(a==-b and b for a,b in cont)
cl=[e['closure'] for u,k,e in pos if e.get('closure') is not None]
def bucket(k):
    out=[]
    for name,cond in [('하향 3% 넘게',lambda e:e['rev']<-3),('–3% – +3%',lambda e:-3<=e['rev']<=3),('상향 3% 넘게',lambda e:e['rev']>3)]:
        S=[e['surp'] for u,kk,e in pos if kk==k and cond(e)]
        if S: out.append(f"| {k.replace('Q2606','2Q26').replace('Q2609','3Q26')} | {name} | {len(S)} | {st.median(S):+.1f}% | {sum(x<-1 for x in S)}/{len(S)} | {sum(x>1 for x in S)}/{len(S)} |")
    return out
L=[]
A=L.append
A('# 실적 추정 수정 방향 — 발표 전 컨센서스는 실제 쪽으로 움직인다 (2026-12-04)\n')
A(f'> 2Q26·3Q26 발표 전 12주 동안 컨센서스가 움직인 방향은 실제 실적 방향과 {sum(dh)}/{len(dh)}건({sum(dh)/len(dh)*100:.0f}%) 같았다. 수정은 끝까지 가지 않는다. 처음 컨센서스와 실제의 차이 가운데 중앙값 {st.median(cl):.0f}%만 발표 전에 메워졌다. 그래서 수정 방향이 서프라이즈 방향도 알려 준다. 내린 종목은 마지막 컨센서스보다 또 낮게 나왔다. 3Q26에 3% 넘게 내린 17종목은 17종목 모두 마지막 컨센서스를 밑돌았다.\n')
A('| 항목 | 값 |\n|---|---|')
A('| 기준일 | 2026-12-04 (와이즈리포트 조회) |')
A('| 범위 | 커버리지 유니버스 51종목. 영업이익 컨센서스. 과거 2개 분기(2Q26·3Q26)와 진행 중 4Q26E·1Q27E·FY2026E·FY2027E |')
A('| 사용자 관점 (원문, 2026-12-04) | "리포트의 특징은 실적발표 근처가 되면 컨센서스가 점점 실제 실적에 점점 가까워진다. IR의 숫자가 실제 실적과 거의 맞아 떨어지기 때문이고, 그렇기 때문에 증권사 실적이 어떤 방향으로 수정되는지 알 필요가 있다" |')
A('| 자료 | 와이즈리포트 컨센서스 추이(`navercomp.wisereport.co.kr/v2/company/ajax/cF5001.aspx`, 주재무제표, 계정 121500 영업이익), 실제 = 와이즈리포트 분기 재무 "영업이익(발표기준)" |')
A('| 데이터 파일 | [`_manifest/데이터/컨센서스_수정방향_2026-12-04.csv`](../_manifest/데이터/컨센서스_수정방향_2026-12-04.csv) (종목별 지표), [`_manifest/데이터/컨센서스_주간시계열_2026-12-04.json`](../_manifest/데이터/컨센서스_주간시계열_2026-12-04.json) (원 시계열·목표가·종가) |')
A('| 관련 문서 | [커버리지 유니버스](./_커버리지_유니버스_2026-12-04.md) 4절(리포트 수) · [담당 업종 의견](./_커버리지_업종의견_2026-12-04.md) · 각 종목 문서 2-10절 |')
A('\n## 1. 왜 수정 방향을 보나\n')
A('결론: 발표가 가까워지면 증권사는 회사 IR(기업설명 담당)에게 들은 숫자로 추정을 고친다. 그 숫자는 실제와 가깝다. 그래서 컨센서스가 움직이는 방향이 실제 실적의 방향이다.\n')
A('- 이 절의 인과 설명(IR 접촉 → 추정 수정)은 사용자 관점이다. 이 문서의 숫자는 결과(수정 방향과 실제의 관계)만 잰다. IR 접촉 자체는 재지 않았다.')
A('- 종목 리포트가 많은 종목일수록 컨센서스에 들어간 증권사가 많다. 리포트 수는 [커버리지 유니버스](./_커버리지_유니버스_2026-12-04.md) 4절에 있다. 리포트가 적은 종목(보안 대부분)은 컨센서스가 한두 곳 추정이라 수정 방향이 신호로 약하다.')
A('\n## 2. 과거 2개 분기 검정\n')
A('### 2-1. 잰 것\n')
A('- 분기마다 발표 전 13주 창(2Q26: 2026-04-30 – 07-24, 3Q26: 2026-07-31 – 10-23)의 주간 영업이익 컨센서스를 받았다.')
A('- 수정 = 창 마지막 값 / 창 처음 값 − 1. 서프라이즈 = 실제 / 창 마지막 값 − 1.')
A('- 메운 비율 = (마지막 − 처음) / (실제 − 처음). 100%면 발표 전에 실제까지 갔다는 뜻이다.')
A(f'- 사례: {len(ev)}건(종목×분기). 처음·마지막 컨센서스가 둘 다 흑자인 {len(pos)}건으로 비율을 셌다. 수정이 ±0.5% 안인 건은 방향 판정에서 뺐다.')
A('\n### 2-2. 결과\n')
A('| 항목 | 값 |\n|---|---|')
A(f'| 수정 방향 = (실제 − 처음) 방향 | {sum(dh)}/{len(dh)}건 ({sum(dh)/len(dh)*100:.0f}%) |')
A(f'| 수정 방향 = 서프라이즈 방향 (±1% 밖) | 같음 {same}건 · 반대 {opp}건 |')
A(f'| 메운 비율 | 중앙값 {st.median(cl):.0f}% · 사분위 {st.quantiles(cl,n=4)[0]:.0f}% – {st.quantiles(cl,n=4)[2]:.0f}% |')
for k,lab in [('Q2606','2Q26'),('Q2609','3Q26')]:
    P=[e for u,kk,e in pos if kk==k]
    A(f"| {lab} 처음→실제 차이 / 마지막→실제 차이 (절댓값 중앙) | {st.median(abs(e['gap0']) for e in P):.1f}% / {st.median(abs(e['surp']) for e in P):.1f}% ({len(P)}종목) |")
A('\n수정 크기별 서프라이즈:\n')
A('| 분기 | 발표 전 12주 수정 | 종목 수 | 서프라이즈 중앙 | 하회(−1% 밑) | 상회(+1% 위) |\n|---|---|---:|---:|---:|---:|')
for k in ['Q2606','Q2609']: L.extend(bucket(k))
A('\n### 2-3. 뜻\n')
A('- 컨센서스는 실제 쪽으로 움직인다. 방향은 네 번 중 세 번 맞는다.')
A(f'- 그러나 끝까지 가지 않는다. 처음 차이의 중앙 {st.median(cl):.0f}%만 메운다. 남은 차이는 같은 방향의 서프라이즈로 나온다.')
A('- 3Q26은 하향 신호가 강했다. 3% 넘게 내린 종목은 모두 하회했다(중앙 −14.9%). 2Q26은 업종 전반이 위로 나온 분기라 수정 보합·상향 종목도 상회 쪽이었다.')
A('- 실무 규칙(이 2개 분기 기준): 발표 전 4–8주 컨센서스가 내리면 실제는 마지막 컨센서스보다 더 낮게 볼 근거가 있다. 올리면 반대다.')
A('\n### 2-4. 말하지 못하는 것\n')
A('- 분기가 둘뿐이다. 와이즈리포트는 지난 2개 분기 창만 준다. 2025년 이전 분기는 이 방식으로 잴 수 없다.')
A('- 창은 07-24·10-23에 끝난다. 11월 중순 발표 종목(코스닥 중소형 다수)은 마지막 2–3주 수정이 빠졌다. 그래서 메운 비율은 실제보다 낮게 나왔을 수 있다(추정).')
A('- 업종 전반 충격(3Q26 조선·게임 동시 하회)이 사례를 묶는다. 종목 수 81건을 서로 독립인 81건으로 볼 수 없다.')
A('- 컨센서스에 들어간 증권사 수를 모른다. 같은 증권사 한 곳의 수정이 컨센서스 전체 수정으로 보일 수 있다.')
A('- 매출·순이익은 재지 않았다. 영업이익만 쟀다.')
# current
A('\n## 3. 지금 수정 방향 — 4Q26E (발표 2027-01 – 03)\n')
q=[(u,R[u['코드']].get('Q2612')) for u in U]
dn=[u['종목명'] for u,e in q if e and e['ch8'] is not None and e['ch8']<-3]; up=[u['종목명'] for u,e in q if e and e['ch8'] is not None and e['ch8']>3]
A(f'결론: 4Q26E 영업이익 컨센서스가 8주 동안 3% 넘게 내린 종목은 {len(dn)}개, 3% 넘게 오른 종목은 {len(up)}개다. 내리는 쪽이 더 많다. 하향이 큰 곳은 LG생활건강(−61.2%), 성광벤드(−37.6%), 클래시스(−36.6%), 넷마블(−35.0%)이다. 상향은 펌텍코리아(+27.0%), 코스맥스(+16.4%), 라온시큐어(+13.0%)다.\n')
A('- 지금은 발표 6–10주 전이다. 2절 결과로 보면 발표 직전 4–8주의 수정이 더 중요하다. 2027-01 중순에 이 표를 다시 만든다.')
A('- 표의 "4주·8주·12주"는 2026-12-03 주간 값과 그만큼 앞 주간 값의 차이다. FY는 월말 값이라 "3개월"은 2026-08-30 대비다.\n')
A('| 종목 | 섹터 | 역할 | 리포트 12M | 4Q26E 영업이익 (억원, 12-03) | 4주 | 8주 | 12주 | 3Q26 발표 전 수정 → 서프라이즈 | FY2027E 3개월 | FY2027E 연초 대비 | 목표가 컨센 12주 |')
A('|---|---|---|---:|---:|---:|---:|---:|---|---:|---:|---:|')
def key(u):
    e=R[u['코드']].get('Q2612'); return (0 if e and e['ch8'] is not None else 1, e['ch8'] if e and e['ch8'] is not None else 0)
rows=[]
for u in sorted(U,key=key):
    o=R[u['코드']]; e=o.get('Q2612'); y=o.get('Y27'); e3=o.get('Q2609')
    s3=f"{p(e3['rev'])} → {p(e3['surp'])}" if e3 and e3['final']>0 and e3['surp'] is not None else '–'
    tp=p((e['tp'][-1]/e['tp'][0]-1)*100) if e and e['tp'] and len(e['tp'])>1 else '–'
    A(f"| {link(u)} | {u['섹터']} | {u['역할']} | {cov[u['코드']]['n12']} | {f(e['cur']) if e else '없음'} | {p(e['ch4']) if e else '–'} | {p(e['ch8']) if e else '–'} | {p(e['chall']) if e else '–'} | {s3} | {p(y['ch4']) if y else '–'} | {p(y['chall']) if y else '–'} | {tp} |")
    rows.append(dict(섹터=u['섹터'],종목명=u['종목명'],코드=u['코드'],역할=u['역할'],리포트12M=cov[u['코드']]['n12'],
        Q4_26E=e and round(e['cur'],1),Q4_4주=e and e['ch4'] and round(e['ch4'],2),Q4_8주=e and e['ch8'] and round(e['ch8'],2),Q4_12주=e and e['chall'] and round(e['chall'],2),
        Q3_발표전수정=e3 and round(e3['rev'],2),Q3_실제대비마지막=e3 and e3['surp'] is not None and round(e3['surp'],2),Q3_실제=e3 and e3['actual'],
        Q2_발표전수정=o.get('Q2606') and round(o['Q2606']['rev'],2),Q2_실제대비마지막=o.get('Q2606') and o['Q2606']['surp'] is not None and round(o['Q2606']['surp'],2),
        FY27_3개월=y and y['ch4'] and round(y['ch4'],2),FY27_연초대비=y and y['chall'] and round(y['chall'],2)))
A('\n섹터별 4Q26E 8주 수정 (종목 중앙값, 계산):\n')
A('| 섹터 | 종목 수(컨센 있음) | 8주 수정 중앙 | 하향 3% 넘게 | 상향 3% 넘게 |\n|---|---:|---:|---:|---:|')
from collections import defaultdict
b=defaultdict(list)
for u,e in q:
    if e and e['ch8'] is not None: b[u['섹터']].append(e['ch8'])
for s,v in sorted(b.items(),key=lambda kv:st.median(kv[1])): A(f'| {s} | {len(v)} | {st.median(v):+.1f}% | {sum(x<-3 for x in v)} | {sum(x>3 for x in v)} |')
A('\n- 컨센서스가 없는 종목: '+', '.join(u['종목명'] for u,e in q if not e)+'. 안랩·한라IMS는 4Q26E 값이 2026-11-27부터만 있다.')
A('\n## 4. 다음\n')
A('1. 2027-01 중순(4Q26 발표 2–4주 전)에 와이즈리포트 시계열을 다시 받아 3절 표를 고친다. 4주 수정이 신호다.')
A('2. 4Q26 발표 뒤 2절 검정에 3번째 분기를 더한다. 창이 2개 분기만 남으므로 받을 때마다 원 시계열을 `_manifest/데이터/`에 쌓는다.')
A('3. 리포트가 많은 종목은 종목 문서 5-A절(증권사 리포트 정리)에서 어느 증권사가 먼저 고쳤는지 본다. 발표 직전 프리뷰가 실제에 가장 가까웠던 증권사를 찾는 데 쓴다.')
A('4. 업종 의견에 쓸 때: 섹터 8주 수정 중앙값이 음이면 다음 분기 업종 이익의 하회 쪽 근거다. 단일 신호로 업종 의견을 바꾸지 않는다.')
A('\n## 5. 이력\n\n| 날짜 | 무엇이 바뀌었나 |\n|---|---|\n| 2026-12-04 | 첫 판. 사용자 관점(발표 전 컨센서스 수렴)을 2Q26·3Q26 81건으로 쟀다. 51종목 문서에 2-10절을 넣었다 |\n')
open(REPO+'/10_국내주식/_실적추정_수정방향_2026-12-04.md','w').write('\n'.join(L))
w=csv.DictWriter(open(REPO+'/_manifest/데이터/컨센서스_수정방향_2026-12-04.csv','w',newline=''),fieldnames=list(rows[0].keys())); w.writeheader(); w.writerows(rows)
raw=json.load(open('rev_raw.json'))
json.dump({c:{k:v for k,v in r.items() if k!='wfQ'} for c,r in raw.items()},open(REPO+'/_manifest/데이터/컨센서스_주간시계열_2026-12-04.json','w'),ensure_ascii=False)
print('done')
