"""converge.json 을 저장소 데이터 CSV 두 개로 쓴다. REPO 환경변수 = 저장소 루트."""
import json, csv, os
HERE = os.path.dirname(os.path.abspath(__file__)); REPO = os.environ['REPO']
C = json.load(open(os.path.join(HERE, 'converge.json')))
U = {r['코드']: r for r in csv.DictReader(open(os.path.join(REPO, '_manifest/데이터/커버리지_유니버스_2026-12-04.csv')))}
SRCNAME = {'리뷰': '실적 리뷰 리포트 날짜', '잠정': '잠정실적 공시', '분기보고서': '분기보고서', '반기보고서': '반기보고서', '사업보고서': '사업보고서', '손익구조': '손익구조 변경 공시'}
ASRC = {'발표 직후 리포트': '발표 직후 리포트 발표값', '와이즈리포트': '와이즈리포트', '리포트': '발표 뒤 리포트 최빈값'}
def ql(q): return f'{q[-1]}Q{q[:2]}'
def SRCP(p): return {'문장': 'PDF 본문', '표': 'PDF 분기 표'}.get(p.get('how'), '요약') if p.get('src') == 'pdf' else '요약'
D = os.path.join(REPO, '_manifest/데이터')
with open(os.path.join(D, '발표전추정_실제_2024-12_2026-12.csv'), 'w', newline='') as f:
    w = csv.writer(f, lineterminator='\n')
    w.writerow(['섹터', '종목명', '코드', '분기', '증권사', '리포트날짜', '발표일', '발표일출처', '발표까지일', '추정영업이익억', '추정출처', '리포트컨센서스억', '실제영업이익억', '실제출처', '추정오차', '컨센서스오차'])
    for p in sorted(C['points'], key=lambda p: (U[p['code']]['섹터'], p['code'], p['q'], p['date'], p['broker'])):
        u = U[p['code']]
        w.writerow([u['섹터'], u['종목명'], p['code'], ql(p['q']), p['broker'], p['date'], C['rel'][p['code']][p['q']], SRCNAME[C['src'][p['code']][p['q']]], p['days'],
                    round(p['op']), SRCP(p), round(p['cons']) if p.get('cons') else '', round(p['actual']), ASRC[p['asrc']], round(p['err'], 4), round(p['cerr'], 4) if 'cerr' in p else ''])
with open(os.path.join(D, 'DART_분기발표일_2026-12-04.csv'), 'w', newline='') as f:
    w = csv.writer(f, lineterminator='\n'); w.writerow(['종목명', '코드', '분기', '발표일', '출처'])
    for code in sorted(C['rel']):
        for q in sorted(C['rel'][code]):
            w.writerow([U[code]['종목명'], code, ql(q), C['rel'][code][q], SRCNAME[C['src'][code][q]]])
print(len(C['points']), sum(len(v) for v in C['rel'].values()))
