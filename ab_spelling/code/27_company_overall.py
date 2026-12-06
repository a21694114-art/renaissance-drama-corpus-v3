#!/usr/bin/env python3
"""
27_company_overall.py — whole-repertory topic profiles of acting companies (all genres together).

Group A = all works of the company (any genre); B = every other work of the corpus (516 works, those without a
company included).  Divergence as in 22/26 (JSD, log2, cond = renormalised over the included topics, works
equal-weighted).  Two random references of --draws draws each:
    plain          |A| works drawn from A ∪ B at random;
    genre-matched  for each genre group g, as many works as A has in g, drawn from the works of g in A ∪ B.
The gap between the two references measures how much of the company's divergence its genre mix would produce.
Variants: period-matched (B restricted to the company's active years), without the most frequent author.
"""
import argparse, csv, json, re
from collections import Counter, defaultdict
from pathlib import Path
import numpy as np
import sys
sys.path.insert(0, str(Path(__file__).parent))
from importlib import import_module
m26 = import_module('26_company_by_genre')
jsd, profile, both, cov, topic_table, LINEAGE, ALIAS, QM_CORE_TITLES, QM_CORE, split_authors = m26.jsd, m26.profile, m26.both, m26.cov, m26.topic_table, m26.LINEAGE, m26.ALIAS, m26.QM_CORE_TITLES, m26.QM_CORE, m26.split_authors


def summarise(rc, obs):
    rc = np.array([x for x in rc if x is not None], float)
    if obs is None or len(rc) == 0: return {'median': '', 'p2_5': '', 'p97_5': '', 'pct': ''}
    return {'median': round(float(np.median(rc)), 4), 'p2_5': round(float(np.percentile(rc, 2.5)), 4),
            'p97_5': round(float(np.percentile(rc, 97.5)), 4), 'pct': round(100 * float(np.mean(rc <= obs)), 1)}


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--wts', required=True); ap.add_argument('--sheet', required=True); ap.add_argument('--company', required=True)
    ap.add_argument('--min-group', type=int, default=10); ap.add_argument('--draws', type=int, default=1000); ap.add_argument('--seed', type=int, default=42)
    ap.add_argument('--lineage', action='store_true'); ap.add_argument('--pool', default='all', choices=['all','company']); ap.add_argument('--out', default='company_overall')
    a = ap.parse_args(); out = Path(a.out); out.mkdir(parents=True, exist_ok=True)
    sheet = {int(r['topic']): r for r in csv.DictReader(open(a.sheet, encoding='utf-8'))}
    topics = sorted(t for t, r in sheet.items() if (r.get('use_in_genre_analysis') or '') == 'included')
    label = {t: (sheet[t].get('Label') or sheet[t].get('draft_label') or f'topic {t}') for t in topics}
    works = list(csv.DictReader(open(a.wts, encoding='utf-8')))
    comp = {r['work_id']: r for r in csv.DictReader(open(a.company, encoding='utf-8'))}
    for w in works:
        for t in topics: w[f't{t}'] = float(w[f't{t}'])
        w['cat:included'] = float(w['cat:included'])
        r = comp[w['work_id']]
        if r['company_brit_status'] in ('clear', 'uncertain') and r['company_brit_base']: c, st = r['company_brit_base'], r['company_brit_status']
        elif r['company_annals_status'] in ('clear', 'uncertain') and r['company_annals_base']: c, st = r['company_annals_base'], r['company_annals_status'] + ' (Annals)'
        else: c, st = None, r['company_brit_status']
        c = ALIAS.get(c, c)
        if a.lineage and c in LINEAGE: c = LINEAGE[c]
        w['company'] = c; w['company_status'] = st
        w['qm_core'] = c == "Queen Elizabeth's Men" and any(t in w['title'] for t in QM_CORE_TITLES)
        y = r['date_brit_year'] or r['date_annals_year']; w['year'] = int(y) if y else None
        w['names'] = split_authors(w['author'])
    if a.pool == 'company': works = [w for w in works if w['company']]
    rng = np.random.default_rng(a.seed)
    groups = Counter(w['company'] for w in works if w['company'])
    by_genre_all = defaultdict(list)
    for w in works: by_genre_all[w['genre_main']].append(w)
    rows, trows = [], []
    print(f'{len(topics)} topics; {len(works)} works; companies >= {a.min_group}: ' + ', '.join(f'{c} {n}' for c, n in groups.most_common() if n >= a.min_group))
    for c, n in list(groups.most_common()) + [(QM_CORE, sum(1 for w in works if w['qm_core']))]:
        core = c == QM_CORE
        if n < (3 if core else a.min_group): continue
        if core: A = [w for w in works if w['qm_core']]; B = [w for w in works if not w['qm_core']]
        else: A = [w for w in works if w['company'] == c]; B = [w for w in works if w['company'] != c]
        mix = Counter(w['genre_main'] for w in A)
        ys = [w['year'] for w in A if w['year']]; lo, hi = (min(ys), max(ys)) if ys else (None, None)
        top_author, ta_n = Counter(nm for w in A for nm in w['names'] if nm != 'Anonymous').most_common(1)[0]
        variants = [('base', A, B)]
        if lo: variants.append((f'period-matched {lo}-{hi}', A, [w for w in B if w['year'] and lo <= w['year'] <= hi]))
        if ta_n >= 3 and len(A) - ta_n >= 5: variants.append((f'without {top_author} ({ta_n} removed)', [w for w in A if top_author not in w['names']], B))
        for vname, VA, VB in variants:
            c_obs, r_obs = both(VA, VB, topics)
            pool = VA + VB; nA = len(VA)
            plain, matched = [], []
            vmix = Counter(w['genre_main'] for w in VA)
            pool_by_g = defaultdict(list)
            for w in pool: pool_by_g[w['genre_main']].append(w)
            for _ in range(a.draws):
                pick = rng.choice(len(pool), nA, replace=False); s = set(pick.tolist())
                SA = [pool[i] for i in pick]; SB = [pool[i] for i in range(len(pool)) if i not in s]
                cc, _ = both(SA, SB, topics); plain.append(cc)
                SA = []
                for g, k in vmix.items():
                    cand = pool_by_g[g]; idx = rng.choice(len(cand), min(k, len(cand)), replace=False); SA += [cand[i] for i in idx]
                ids = set(id(x) for x in SA); SB = [w for w in pool if id(w) not in ids]
                cc, _ = both(SA, SB, topics); matched.append(cc)
            sp, sm = summarise(plain, c_obs), summarise(matched, c_obs)
            pos = lambda s: '' if c_obs is None or s['p97_5'] == '' else ('above' if c_obs > s['p97_5'] else 'below' if c_obs < s['p2_5'] else 'inside')
            base_obs = [r for r in rows if r['company'] == c and r['variant'] == 'base']
            row = {'company': c, 'variant': vname, 'note': 'descriptive only: n_A < 10' if len(VA) < 10 else '', 'n_A': len(VA), 'n_B': len(VB), 'years': f'{lo}-{hi}' if lo else '',
                   'genre_mix': '; '.join(f'{g} {k}' for g, k in mix.most_common()), 'n_uncertain': sum(1 for w in VA if 'uncertain' in w['company_status']),
                   'mean_included_share_A': round(cov(VA), 3), 'jsd_cond_bits': '' if c_obs is None else round(c_obs, 4),
                   'plain_p2_5': sp['p2_5'], 'plain_p97_5': sp['p97_5'], 'plain_percentile': sp['pct'], 'vs_plain': pos(sp),
                   'matched_median': sm['median'], 'matched_p2_5': sm['p2_5'], 'matched_p97_5': sm['p97_5'], 'matched_percentile': sm['pct'], 'vs_genre_matched': pos(sm),
                   'top_author': top_author, 'top_author_n': ta_n,
                   'jsd_delta_vs_base': '' if (vname == 'base' or c_obs is None or not base_obs or base_obs[0]['jsd_cond_bits'] == '') else round(c_obs - base_obs[0]['jsd_cond_bits'], 4)}
            rows.append(row)
            print(f"{c[:36]:38s} {vname[:34]:36s} nA={len(VA):3d} nB={len(VB):3d} JSD={row['jsd_cond_bits']}  plain[{sp['p2_5']}-{sp['p97_5']}] {pos(sp):6s}  genre-matched[{sm['p2_5']}-{sm['p97_5']}] {pos(sm):6s} pct={sm['pct']}")
            if vname == 'base':
                for tr in topic_table(VA, VB, topics, label): tr.update({'company': c}); trows.append(tr)
    def dump(name, rs):
        if not rs: return
        with open(out / name, 'w', encoding='utf-8', newline='') as f:
            wr = csv.DictWriter(f, fieldnames=list(rs[0].keys())); wr.writeheader(); wr.writerows(rs)
    dump('company_overall_jsd.csv', rows); dump('company_overall_topic_differences.csv', trows)
    json.dump({'topics': topics, 'min_group': a.min_group, 'draws': a.draws, 'seed': a.seed, 'lineage': a.lineage, 'n_works': len(works)}, open(out / 'config.json', 'w'), indent=1)


if __name__ == '__main__':
    main()
