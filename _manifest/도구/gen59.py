"""종목별 5-A-9 절(발표 전 증권사 추정과 실제)과 전체 집계를 만든다.
입력: converge.json(점), extract2.json(전체 추출), 유니버스 CSV. 출력: sec59/<코드>.md, summary59.json"""
import json, csv, os, statistics as st
from collections import defaultdict
HERE = os.path.dirname(os.path.abspath(__file__))
REPO = os.environ.get('REPO', '')
C = json.load(open(os.path.join(HERE, 'converge.json')))
P, REL, SRC = C['points'], C['rel'], C['src']
U = {r['코드']: r for r in csv.DictReader(open(os.path.join(REPO, '_manifest/데이터/커버리지_유니버스_2026-12-04.csv')))}
DOC = '../_실적추정_수정방향_2026-12-04.md'
SRCNAME = {'리뷰': '실적 리뷰 리포트 날짜', '잠정': '잠정실적 공시', '분기보고서': '분기보고서', '반기보고서': '반기보고서', '사업보고서': '사업보고서', '손익구조': '손익구조 변경 공시'}
ASRC = {'발표 직후 리포트': '발표 직후 리포트 2건 이상이 적은 발표값', '와이즈리포트': '와이즈리포트 분기 실적', '리포트': '발표 뒤 리포트 본문'}

def jo(n):
    c=n[-1]
    if '가'<=c<='힣': return '은' if (ord(c)-0xAC00)%28 else '는'
    return '은' if n.endswith('NHN') else '는'
def SRCP(p): return {'문장':'PDF 본문','표':'PDF 분기 표'}.get(p.get('how'),'요약') if p.get('src')=='pdf' else '요약'
def f0(x): return f'{x:,.0f}'
def pct(x): return f'{x*100:+.1f}%'
def ql(q): return f'{q[-1]}Q{q[:2]}'

os.makedirs(os.path.join(HERE, 'sec59'), exist_ok=True)
by = defaultdict(list)
for p in P: by[p['code']].append(p)
summary = {}
for code, r in U.items():
    name = r['종목명']; pts = sorted(by.get(code, []), key=lambda p: (p['q'], -p['days']), reverse=True)
    L = ['### 5-A-9. 발표 전 증권사 추정과 실제 (분기 영업이익)', '']
    if not pts:
        L += [f'{name}{jo(name)} 리포트 요약 본문과 리포트 PDF에서 발표 전 분기 영업이익 추정을 뽑지 못했다. 리포트에 분기 숫자가 없거나, 실제 실적과 짝지을 발표일·실적이 없었다(2024-12 – 2026-12 리포트, 2026-12-05 추출).', '',
              f'방법과 전체 결과는 [실적 추정 수정 방향]({DOC}) 4절에 있다.', '']
        summary[code] = dict(name=name, n=0)
        open(os.path.join(HERE, 'sec59', f'{code}.md'), 'w').write('\n'.join(L)); continue
    errs = [abs(p['err']) for p in pts]
    near = [p for p in pts if p['days'] <= 14]; far = [p for p in pts if p['days'] > 14]
    qs = sorted({p['q'] for p in pts})
    head = f"{name}{jo(name)} 발표 전 증권사 분기 영업이익 추정 {len(pts)}건({len(qs)}개 분기, {ql(qs[0]) if len(qs)==1 else ql(qs[0])+' – '+ql(qs[-1])})을 실제와 맞춰 봤다. 추정 오차는 절댓값 중앙값 {st.median(errs)*100:.1f}%다."
    if near and far:
        head += f" 발표 14일 안 추정은 {st.median(abs(p['err']) for p in near)*100:.1f}%({len(near)}건), 15일 이상 전 추정은 {st.median(abs(p['err']) for p in far)*100:.1f}%({len(far)}건)다."
    L += [head, '']
    pr = [p for p in pts if 'cerr' in p]
    if pr:
        closer = sum(abs(p['err']) < abs(p['cerr']) for p in pr)
        L += [f"같은 리포트에 컨센서스가 적힌 {len(pr)}건 중 {closer}건은 증권사 추정이 컨센서스보다 실제에 가까웠다.", '']
    # 분기별 가장 가까운 증권사
    bq = defaultdict(list)
    for p in pts: bq[p['q']].append(p)
    best = []
    for q in sorted(bq, reverse=True):
        v = bq[q]
        if len(v) < 2: continue
        b = min(v, key=lambda p: abs(p['err']))
        best.append(f"{ql(q)} {b['broker']}({b['date']}, 발표 {b['days']}일 전, {pct(b['err'])})")
    if best:
        L += ['분기마다 실제에 가장 가까웠던 추정(추정이 2건 이상인 분기만): ' + '; '.join(best) + '.', '']
    bb = defaultdict(list)
    for p in pts: bb[p['broker']].append(abs(p['err']))
    rows = sorted(((b, len(v), st.median(v), sum(x <= 0.05 for x in v)) for b, v in bb.items()), key=lambda t: (-t[1], t[2]))
    L += ['증권사별 (이 종목, 발표 전 추정만):', '', '| 증권사 | 추정 수 | 오차 절댓값 중앙 | 오차 5% 안 |', '|---|---|---|---|']
    L += [f'| {b} | {n} | {m*100:.1f}% | {k}/{n} |' for b, n, m, k in rows]
    L += ['', '전건 (분기 최근 순, 같은 분기 안에서는 발표에 가까운 순):', '',
          '| 분기 | 발표일 (출처) | 리포트 날짜 | 증권사 | 발표까지 | 증권사 추정 | 추정 출처 | 리포트에 적힌 컨센서스 | 실제 | 추정 오차 | 컨센서스 오차 |', '|---|---|---|---|---|---|---|---|---|---|---|']
    for p in sorted(pts, key=lambda p: (p['q'], -p['days']), reverse=True):
        rel = REL[code][p['q']]; rs = SRCNAME[SRC[code][p['q']]]
        L.append(f"| {ql(p['q'])} | {rel} ({rs}) | {p['date']} | {p['broker']} | {p['days']}일 | {f0(p['op'])} | {SRCP(p)} | {f0(p['cons']) if p.get('cons') else '–'} | {f0(p['actual'])} | {pct(p['err'])} | {pct(p['cerr']) if 'cerr' in p else '–'} |")
    asrc = sorted({ASRC[p['asrc']] for p in pts})
    L += ['', f"단위 억원, IFRS 연결. 추정은 네이버 증권 리포트 요약 본문과 리포트 PDF(앞 4쪽의 본문 문장·분기 표)에서 파이썬 규칙으로 뽑았다. 컨센서스는 요약 본문에 적힌 값이다. 손검수는 [실적 추정 수정 방향]({DOC}) 4-1절에 있다. 실제는 {', '.join(asrc)}이다. 발표일은 DART 공시 중 그 분기의 가장 이른 공시다. 오차 = 추정 ÷ 실제 − 1.", "",
          f"한계: PDF는 다음 발표 60일 안 리포트만 읽었다. 60일 넘는 점은 그 리포트가 다음 분기에 대해 적은 숫자다(대부분 분기 표 칸). PDF에 분기 숫자가 없거나 표 머리가 겹치는 리포트는 빠진다. 방법과 전체 결과는 [실적 추정 수정 방향]({DOC}) 4절에 있다.", '']
    summary[code] = dict(name=name, n=len(pts), q=len(qs), med=st.median(errs))
    open(os.path.join(HERE, 'sec59', f'{code}.md'), 'w').write('\n'.join(L))
json.dump(summary, open(os.path.join(HERE, 'summary59.json'), 'w'), ensure_ascii=False)
print(sum(1 for v in summary.values() if v['n']), 'stocks with points of', len(summary))
