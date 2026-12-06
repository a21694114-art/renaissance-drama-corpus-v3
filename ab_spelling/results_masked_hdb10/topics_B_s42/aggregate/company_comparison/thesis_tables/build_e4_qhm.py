#!/usr/bin/env python3
"""Table E.4 (continued): Court life (T0) in the thirty works attributed to Queen Henrietta Maria's Men.
Reads the frozen inputs of company_analysis_2026-11-22 and writes one CSV row per work; prints the checks."""
import csv, sys
from collections import Counter
from pathlib import Path

SRC = Path(sys.argv[1]); OUT = Path(sys.argv[2]); OUT.mkdir(parents=True, exist_ok=True)
ALIAS = {"Children of the Queens Revels (Children of the Whitefriars)": "Children of the Queen's Revels"}
QHM = "Queen Henrietta Maria's Men"
THRESH = 0.30

def rd(p): return list(csv.DictReader(open(p, encoding='utf-8')))
works = {r['work_id']: r for r in rd(SRC / 'inputs/work_topic_share.csv')}
comp = {r['work_id']: r for r in rd(SRC / 'inputs/company_fields_by_work.csv')}

def attribution(r):
    """Same rule as the company analysis: the single first-performance company in British Drama (clear or queried),
    else the single company in the Annals (clear or queried); otherwise unassigned."""
    if r['company_brit_status'] in ('clear', 'uncertain') and r['company_brit_base']:
        return ALIAS.get(r['company_brit_base'], r['company_brit_base']), 'British Drama', r['company_brit_status']
    if r['company_annals_status'] in ('clear', 'uncertain') and r['company_annals_base']:
        return ALIAS.get(r['company_annals_base'], r['company_annals_base']), 'Annals', r['company_annals_status']
    return None, None, None

rows = []
for wid, w in works.items():
    c, src, st = attribution(comp[wid])
    if c != QHM: continue
    r = comp[wid]
    year = r['date_brit_year'] or r['date_annals_year']
    raw = float(w['t0'])
    rows.append({
        'work_id': wid, 'play': w['title'], 'author': w['author'].replace('\n', ' '),
        'genre': w['genre_main'], 'adopted_year': year,
        'attribution_source': src, 'attribution_status': 'queried (?)' if st == 'uncertain' else 'unqueried',
        't0_share_pct': f'{100 * raw:.1f}', 't0_share_raw': w['t0'],
        'high_share': 'yes' if raw >= THRESH else '',
        'year_first_in_share_file': w.get('year_first', ''),
    })
rows.sort(key=lambda x: (-float(x['t0_share_raw']), x['play']))
fields = ['work_id', 'play', 'author', 'genre', 'adopted_year', 'attribution_source', 'attribution_status', 't0_share_pct', 't0_share_raw', 'high_share']
with open(OUT / 'table_E4_qhm_court_life.csv', 'w', encoding='utf-8', newline='') as f:
    wr = csv.DictWriter(f, fieldnames=fields, extrasaction='ignore'); wr.writeheader(); wr.writerows(rows)

# ---- checks ----
print('rows:', len(rows), '| distinct work_id:', len({x['work_id'] for x in rows}))
print('genres:', dict(Counter(x['genre'] for x in rows)))
hi = [x for x in rows if float(x['t0_share_raw']) >= THRESH]
mid = [x for x in rows if 0 < float(x['t0_share_raw']) < THRESH]
zero = [x for x in rows if float(x['t0_share_raw']) == 0.0]
tiny = [x for x in rows if 0 < float(x['t0_share_raw']) < 0.0005]
print(f'>=30%: {len(hi)} | between: {len(mid)} ({", ".join(x["play"] + " " + x["t0_share_pct"] + "%" for x in mid)}) | exact zero: {len(zero)} | nonzero rounding to 0.0: {len(tiny)}')
print('high-share genres:', dict(Counter(x['genre'] for x in hi)), '| authors:', sorted({x['author'] for x in hi}))
print('1631 Shirley:', [(x['play'], x['t0_share_pct']) for x in rows if x['adopted_year'] == '1631' and 'Shirley' in x['author']])
print('queried:', [(x['play'], x['attribution_source']) for x in rows if x['attribution_status'].startswith('queried')])
print('sources:', dict(Counter(x['attribution_source'] for x in rows)))
mism = [(x['play'], x['adopted_year'], x['year_first_in_share_file']) for x in rows if x['year_first_in_share_file'] and x['year_first_in_share_file'] != x['adopted_year']]
print('adopted_year vs year_first mismatches:', mism if mism else 'none')
print('years of high-share plays:', sorted(x['adopted_year'] for x in hi))
