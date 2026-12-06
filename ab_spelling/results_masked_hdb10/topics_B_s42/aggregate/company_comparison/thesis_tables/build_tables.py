#!/usr/bin/env python3
"""Build the tables for Section 3.3 (acting companies within genre) and Appendix E from the frozen result files.
All displayed values are derived from the files; nothing is typed in by hand."""
import csv, json, re, sys
from collections import Counter, defaultdict
from pathlib import Path

SRC = Path(sys.argv[1])            # company_analysis_2026-11-22 folder
OUT = Path(sys.argv[2]); (OUT / 'tables').mkdir(parents=True, exist_ok=True)

ALIAS = {"Children of the Queens Revels (Children of the Whitefriars)": "Children of the Queen's Revels"}
QM_CORE = "Queen Elizabeth's Men (core: McMillin & MacLean)"

def rd(p): return list(csv.DictReader(open(p, encoding='utf-8')))
def wr(name, rows, fields):
    with open(OUT / 'tables' / name, 'w', encoding='utf-8', newline='') as f:
        w = csv.DictWriter(f, fieldnames=fields); w.writeheader(); w.writerows(rows)
def f3(x): return '' if x in ('', None) else f'{float(x):.3f}'
def f1s(x): v = float(x); return f'{v:+.1f}'.replace('-', '\u2212')
def pos(p): return {'inside range': 'within range', 'above range': 'above range', 'below range': 'below range', 'inside': 'within range', 'above': 'above range', 'below': 'below range'}.get(p, p)
def en(s): return s.replace('-', '–') if re.fullmatch(r'\d{4}-\d{4}', s or '') else s

# ---------- inputs ----------
jsd = rd(SRC / 'results_within_genre/company_jsd.csv')
td = rd(SRC / 'results_within_genre/topic_differences.csv')
dec = rd(SRC / 'results_within_genre/kings_men_decomposition.csv')
ov = rd(SRC / 'results_overall_pool_companies/company_overall_jsd.csv')
works = rd(SRC / 'inputs/work_topic_share.csv')
comp = {r['work_id']: r for r in rd(SRC / 'inputs/company_fields_by_work.csv')}
sheet = {int(r['topic']): r for r in rd(SRC / 'inputs/topic_sheet.csv')}
cfg = json.load(open(SRC / 'results_within_genre/config.json'))
assert cfg['min_group'] == 5 and cfg['draws'] == 1000

# short topic names in the style of Table 3.4 (label up to the colon; a few trimmed by hand)
SHORT = {4: 'Love-longing', 15: 'Friars and holy orders', 10: 'England and France', 18: "Rebels, barons and the king's wars",
         0: 'Court life', 2: 'Roman politics', 17: 'Eastern conquest', 5: 'Christian faith, sin and salvation'}
def short(t):
    if t in SHORT: return SHORT[t]
    lab = sheet[t].get('Label') or sheet[t].get('draft_label') or f'topic {t}'
    return lab.split(':')[0].strip()

# genre sizes
genre_n = Counter(w['genre_main'] for w in works)

# ---------- variant parsing ----------
def vkind(v):
    if v == 'base': return 'full', None
    m = re.match(r'period-matched (\d{4})-(\d{4})', v)
    if m: return 'period', f'{m.group(1)}–{m.group(2)}'
    m = re.match(r'without (.+?) \(n=(\d+) removed\)', v)
    if m:
        surname = m.group(1).split(',')[0]
        return 'without', f'without {surname} ({m.group(2)} removed)'
    m = re.match(r'without (.+?) \((\d+) removed\)', v)
    if m:
        surname = m.group(1).split(',')[0]
        return 'without', f'without {surname} ({m.group(2)} removed)'
    return 'other', v

# ---------- Table 3.6 (compact, in text) ----------
by_group = defaultdict(dict)
for r in jsd:
    k, lab = vkind(r['variant']); by_group[(r['genre'], r['company'])][k] = (r, lab)
largest = {}
for r in td:
    if r['variant'] != 'base': continue
    k = (r['genre'], r['company'])
    if k not in largest or abs(float(r['diff_pp'])) > abs(float(largest[k]['diff_pp'])): largest[k] = r

compact = []
GENRES = ['comedy', 'tragedy', 'history']
for g in GENRES:
    groups = [(k, v) for k, v in by_group.items() if k[0] == g and k[1] != QM_CORE and v['full'][0]['note'] == '']
    groups.sort(key=lambda kv: -int(kv[1]['full'][0]['n_A']))
    for (gg, c), v in groups:
        b = v['full'][0]
        full = f"{f3(b['jsd_cond_bits'])} ({pos(b['position'])})"
        if 'period' in v:
            p = v['period'][0]; dated = f"{f3(p['jsd_cond_bits'])} ({pos(p['position'])})"; span = v['period'][1]
        else:
            dated = '—'; span = ''
        L = largest[(gg, c)]
        compact.append({'genre': g, 'genre_plays': genre_n[g], 'company': c, 'n': b['n_A'], 'n_queried': b['n_A_uncertain_attribution'],
                        'n_display': f"{b['n_A']} ({b['n_A_uncertain_attribution']})",
                        'full_period': full, 'date_restricted': dated, 'date_span': span,
                        'largest_difference': f"T{L['topic']} {short(int(L['topic']))} {f1s(L['diff_pp'])}",
                        'largest_topic': L['topic'], 'largest_diff_pp': L['diff_pp'], 'largest_works_A_with': L['works_A_with']})
wr('table_3_6_compact.csv', compact, list(compact[0].keys()))
print('Table 3.6 rows:', len(compact))

# ---------- Table E.1 (within genre, all variants) ----------
e1 = []
for g in GENRES:
    rows = [r for r in jsd if r['genre'] == g]
    order = {}
    for r in rows: order.setdefault(r['company'], len(order))
    rows.sort(key=lambda r: (r['company'] == QM_CORE, -int(by_group[(g, r['company'])]['full'][0]['n_A']), order[r['company']], ['full', 'period', 'without'].index(vkind(r['variant'])[0])))
    for r in rows:
        k, lab = vkind(r['variant'])
        e1.append({'genre': g, 'company': r['company'] + (' — descriptive only (n < 5)' if r['company'] == QM_CORE else ''),
                   'variant': 'full period' if k == 'full' else (f'date-restricted {lab}' if k == 'period' else lab),
                   'n': r['n_A'], 'n_queried': r['n_A_uncertain_attribution'], 'comparison_plays': r['n_B'], 'dates': en(r['years_A']),
                   'jsd': f3(r['jsd_cond_bits']), 'random_median': f3(r['random_median']), 'range_2_5_97_5': f"{f3(r['random_p2_5'])}–{f3(r['random_p97_5'])}",
                   'percentile': r['observed_percentile'], 'position': pos(r['position']),
                   'delta_vs_full': '' if r['jsd_delta_vs_base'] == '' else f"{float(r['jsd_delta_vs_base']):+.3f}".replace('-', '\u2212'),
                   'most_influential_play': r['loo_most_influential'], 'loo_delta': r['loo_delta']})
wr('table_E1_within_genre_full.csv', e1, list(e1[0].keys()))
print('Table E.1 rows:', len(e1))

# ---------- Table E.2 (overall repertory, pool = 288 company-attributed works) ----------
e2 = []
for r in ov:
    k, lab = vkind(r['variant'])
    core = r['company'].startswith("Queen Elizabeth's Men (core")
    e2.append({'block': 'descriptive (n < 10)' if core else 'regular', 'company': r['company'],
               'variant': 'full period' if k == 'full' else (f'date-restricted {lab}' if k == 'period' else lab),
               'n': r['n_A'], 'n_queried': r['n_uncertain'], 'comparison_plays': r['n_B'], 'dates': en(r['years']),
               'genre_mix': r['genre_mix'], 'jsd': f3(r['jsd_cond_bits']),
               'plain_range': f"{f3(r['plain_p2_5'])}–{f3(r['plain_p97_5'])}", 'plain_position': pos(r['vs_plain']),
               'matched_median': f3(r['matched_median']), 'matched_range': f"{f3(r['matched_p2_5'])}–{f3(r['matched_p97_5'])}",
               'matched_percentile': r['matched_percentile'], 'matched_position': pos(r['vs_genre_matched']),
               'delta_vs_full': '' if r['jsd_delta_vs_base'] == '' else f"{float(r['jsd_delta_vs_base']):+.3f}".replace('-', '\u2212'),
               'note': 'descriptive only (n < 10)' if (r['note'] and not core) else ''})
e2.sort(key=lambda x: (x['block'] != 'regular', ov.index(next(r for r in ov if r['company'] == x['company'] and r['variant'].startswith('base'))) if False else 0))
wr('table_E2_overall_pool288.csv', e2, list(e2[0].keys()))
print('Table E.2 rows:', len(e2))

# ---------- Table E.3 (regrouping comparisons) ----------
e3 = []
for r in dec:
    j = float(r['jsd_cond_bits']); lo, hi = float(r['random_p2_5']), float(r['random_p97_5'])
    e3.append({'genre': r['genre'], 'comparison': r['comparison'].replace('(thesis 3.2)', '(cf. Section 3.2)'), 'n_X': r['n_X'], 'n_Y': r['n_Y'],
               'jsd': f3(j), 'range_2_5_97_5': f'{lo:.3f}–{hi:.3f}', 'percentile': r['observed_percentile'],
               'position': 'above range' if j > hi else ('below range' if j < lo else 'within range')})
wr('table_E3_regrouping.csv', e3, list(e3[0].keys()))

# ---------- Table E.4 / Figure 3.8 data (per-work shares) ----------
def company_of(r):
    if r['company_brit_status'] in ('clear', 'uncertain') and r['company_brit_base']: return ALIAS.get(r['company_brit_base'], r['company_brit_base']), r['company_brit_status']
    if r['company_annals_status'] in ('clear', 'uncertain') and r['company_annals_base']: return ALIAS.get(r['company_annals_base'], r['company_annals_base']), r['company_annals_status'] + ' (Annals)'
    return None, r['company_brit_status']
e4 = []
for panel, comp_name, topic in [("Admiral's Men tragedies", "Admiral's (Nottingham's) Men", 17), ("King's Men tragedies", "King's Men", 2)]:
    sel = []
    for w in works:
        c, st = company_of(comp[w['work_id']])
        if c == comp_name and w['genre_main'] == 'tragedy':
            y = comp[w['work_id']]['date_brit_year'] or comp[w['work_id']]['date_annals_year']
            sel.append({'panel': panel, 'topic': f'T{topic}', 'title': w['title'], 'author': w['author'], 'year': y, 'attribution': st,
                        'share_pct': f"{100*float(w[f't{topic}']):.1f}", 'share_raw': float(w[f't{topic}']), 'words_mean': w['words_mean']})
    sel.sort(key=lambda x: -x['share_raw'])
    nz = [x for x in sel if x['share_raw'] > 0]
    tot = sum(x['share_raw'] for x in sel)
    print(f"{panel}: {len(sel)} plays, {len(nz)} with assigned passages; share of group total by work: " + ', '.join(f"{x['title'][:28]} {100*x['share_raw']/tot:.1f}%" for x in nz))
    e4 += sel
for x in e4: x.pop('share_raw')
wr('table_E4_concentration_data.csv', e4, list(e4[0].keys()))

# ---------- checks requested ----------
chk = {k: largest[k] for k in largest if k in [('tragedy', "King's Men"), ('tragedy', "Admiral's (Nottingham's) Men"), ('history', "Queen Elizabeth's Men")]}
for k, L in chk.items(): print('largest', k, 'T' + L['topic'], L['diff_pp'], 'works_A_with', L['works_A_with'], '/', L['n_A'])
sec = sorted([r for r in td if r['variant'] == 'base' and (r['genre'], r['company']) == ('tragedy', "King's Men")], key=lambda r: -abs(float(r['diff_pp'])))[1]
print("King's tragedy second largest: T" + sec['topic'], sec['diff_pp'])
json.dump({'genre_n': genre_n}, open(OUT / 'tables' / 'meta.json', 'w'), indent=1)
