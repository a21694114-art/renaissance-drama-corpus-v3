#!/usr/bin/env python3
"""
26_company_by_genre.py — acting-company topic profiles against the rest of the same genre.

Mirrors 22_author_by_genre.py (same measure, same divergence, same random reference, same leave-one-out),
with the group = works whose first-performance company (British Drama, Annals as fallback) is the same.

    python 26_company_by_genre.py --wts work_topic_share.csv --sheet topic_sheet.csv --company company_fields_by_work.csv
                                  [--genres comedy,tragedy,history] [--min-group 5] [--min-rest 10] [--draws 1000] [--seed 42]
                                  [--lineage] [--out DIR]

Company of a work: company_brit_base when company_brit_status is clear/uncertain; else company_annals_base when
its status is clear/uncertain; works with 'multiple' values, unknown, unacted or n/a belong to no group (they stay
in the rest of the genre).  --lineage merges renamed companies: Chamberlain's+King's, Admiral's+Prince Henry's+
Palsgrave's, Chapel (second)+Queen's Revels, Worcester's+Queen Anne's.

Variants per company x genre:
    base            A = company works of the genre, B = all other works of the genre
    period-matched  B restricted to works whose adopted year lies within the span of A's adopted years
    drop-top-author A without the works of its most frequent author (reported with the author and n)
Random reference: --draws random groups of |A| from A ∪ B (base pool, or the matched pool for the matched variant).
Shakespeare check: the attributed-Shakespeare author comparison is recomputed and printed so the implementation
can be compared with author_jsd.csv.
King's Men decomposition (per genre where possible): Shakespeare's works, the other King's/Chamberlain's works,
and the works of all other companies — pairwise divergences and topic differences.
"""
import argparse, csv, json, re
from collections import Counter, defaultdict
from pathlib import Path
import numpy as np

ALIAS = {"Children of the Queens Revels (Children of the Whitefriars)": "Children of the Queen's Revels"}
# McMillin & MacLean 1998: 86-89 — the nine plays conservatively attributed to the Queen's Men (six titles / seven records are in the corpus)
QM_CORE_TITLES = ("The Troublesome Reign of King John", "The True Tragedy of Richard the Third", "King Leir", "Friar Bacon and Friar Bongay",
                  "The Old Wives Tale", "The Three Lords and Three Ladies of London")
QM_CORE = "Queen Elizabeth's Men (core: McMillin & MacLean)"


def split_authors(v):
    """22_author_by_genre.py rule: the corpus author field concatenates 'Surname, Given' names without a separator."""
    return [p.strip() for p in re.split(r';\s*|(?<=[a-z])(?=[A-Z][a-z]+, )', v or '') if p.strip()]


LINEAGE = {
    "Lord Chamberlain's (Hunsdon's) Men": "Chamberlain's/King's Men", "King's Men": "Chamberlain's/King's Men",
    "Admiral's (Nottingham's) Men": "Admiral's/Prince Henry's Men", "Prince Henry's Men": "Admiral's/Prince Henry's Men",
    "Prince Palatine's (Palsgrave's) Men": "Admiral's/Prince Henry's Men",
    "Children of the Chapel (second)": "Chapel/Queen's Revels children", "Children of the Queen's Revels": "Chapel/Queen's Revels children",
    "Worcester's Men": "Worcester's/Queen Anne's Men", "Queen Anne's Men": "Worcester's/Queen Anne's Men",
}


def jsd(p, q):
    p = np.asarray(p, float); q = np.asarray(q, float); m = (p + q) / 2
    def kl(a, b):
        mask = a > 0
        return float(np.sum(a[mask] * np.log2(a[mask] / b[mask])))
    return 0.5 * kl(p, m) + 0.5 * kl(q, m)


def profile(ws, topics, mode):
    M = np.array([[w[f't{t}'] for t in topics] for w in ws], float)
    v = M.mean(axis=0)
    if mode == 'cond':
        s = v.sum(); return v / s if s > 0 else v
    return np.append(v, max(0.0, 1.0 - v.sum()))


def both(A, B, topics):
    pa, pb = profile(A, topics, 'cond'), profile(B, topics, 'cond')
    cond = None if pa.sum() == 0 or pb.sum() == 0 else jsd(pa, pb)
    return cond, jsd(profile(A, topics, 'rest'), profile(B, topics, 'rest'))


def cov(ws): return float(np.mean([w['cat:included'] for w in ws]))


def ref(rng, A, B, topics, draws):
    pool = A + B; nA = len(A); rc = []
    for _ in range(draws):
        pick = rng.choice(len(pool), nA, replace=False); s = set(pick.tolist())
        SA = [pool[i] for i in pick]; SB = [pool[i] for i in range(len(pool)) if i not in s]
        c, _ = both(SA, SB, topics); rc.append(np.nan if c is None else c)
    rc = np.array(rc, float); rc = rc[~np.isnan(rc)]
    return rc


def summarise(rc, obs):
    if obs is None or len(rc) == 0: return {'median': '', 'p2_5': '', 'p97_5': '', 'pct': ''}
    return {'median': round(float(np.median(rc)), 4), 'p2_5': round(float(np.percentile(rc, 2.5)), 4),
            'p97_5': round(float(np.percentile(rc, 97.5)), 4), 'pct': round(100 * float(np.mean(rc <= obs)), 1)}


def topic_table(A, B, topics, label, top=5, topw=3):
    rows = []
    for t in topics:
        a = np.array([w[f't{t}'] for w in A]); b = np.array([w[f't{t}'] for w in B])
        rows.append({'topic': t, 'label': label[t], 'mean_A_pct': round(100 * a.mean(), 2), 'mean_B_pct': round(100 * b.mean(), 2),
                     'diff_pp': round(100 * (a.mean() - b.mean()), 2), 'works_A_with': int((a > 0).sum()), 'n_A': len(A),
                     'works_B_with': int((b > 0).sum()), 'n_B': len(B),
                     'top_A': '; '.join(f"{w['title'][:40]} ({100*w[f't{t}']/max(1e-12,a.sum()):.0f}% of side)" for w in sorted(A, key=lambda w: -w[f't{t}'])[:topw] if w[f't{t}'] > 0),
                     'top_B': '; '.join(f"{w['title'][:40]} ({100*w[f't{t}']/max(1e-12,b.sum()):.0f}% of side)" for w in sorted(B, key=lambda w: -w[f't{t}'])[:topw] if w[f't{t}'] > 0)})
    rows.sort(key=lambda r: -abs(r['diff_pp']))
    return rows


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--wts', required=True); ap.add_argument('--sheet', required=True); ap.add_argument('--company', required=True)
    ap.add_argument('--genres', default='comedy,tragedy,history'); ap.add_argument('--min-group', type=int, default=5); ap.add_argument('--min-rest', type=int, default=10)
    ap.add_argument('--draws', type=int, default=1000); ap.add_argument('--seed', type=int, default=42); ap.add_argument('--lineage', action='store_true')
    ap.add_argument('--out', default='company_by_genre')
    a = ap.parse_args()
    out = Path(a.out); out.mkdir(parents=True, exist_ok=True)

    sheet = {int(r['topic']): r for r in csv.DictReader(open(a.sheet, encoding='utf-8'))}
    topics = sorted(t for t, r in sheet.items() if (r.get('use_in_genre_analysis') or '') == 'included')
    label = {t: (sheet[t].get('Label') or sheet[t].get('draft_label') or f'topic {t}') for t in topics}
    works = list(csv.DictReader(open(a.wts, encoding='utf-8')))
    for w in works:
        for t in topics: w[f't{t}'] = float(w[f't{t}'])
        w['cat:included'] = float(w['cat:included'])
    comp = {r['work_id']: r for r in csv.DictReader(open(a.company, encoding='utf-8'))}

    def company_of(r):
        if r['company_brit_status'] in ('clear', 'uncertain') and r['company_brit_base']: return r['company_brit_base'], r['company_brit_status']
        if r['company_annals_status'] in ('clear', 'uncertain') and r['company_annals_base']: return r['company_annals_base'], r['company_annals_status'] + ' (Annals)'
        return None, r['company_brit_status']
    for w in works:
        r = comp[w['work_id']]
        c, st = company_of(r)
        c = ALIAS.get(c, c)
        if a.lineage and c in LINEAGE: c = LINEAGE[c]
        w['company'] = c; w['company_status'] = st
        w['qm_core'] = c == "Queen Elizabeth's Men" and any(t in w['title'] for t in QM_CORE_TITLES)
        y = r['date_brit_year'] or r['date_annals_year']
        w['year'] = int(y) if y else None
        w['names'] = split_authors(w['author'])

    genres = [g.strip() for g in a.genres.split(',')]
    jsd_rows, topic_rows, loo_rows, decomp_rows, ref_rows = [], [], [], [], []
    rng = np.random.default_rng(a.seed)
    print(f'{len(topics)} included topics; {len(works)} works; lineage={a.lineage}')
    for g in genres:
        G = [w for w in works if w['genre_main'] == g]
        groups = Counter(w['company'] for w in G if w['company'])
        print(f'\n=== {g}: {len(G)} works; companies with >= {a.min_group}: ' + ', '.join(f'{c} {n}' for c, n in groups.most_common() if n >= a.min_group))
        extra = [(QM_CORE, sum(1 for w in G if w['qm_core']))]
        for c, n in list(groups.most_common()) + extra:
            core = c == QM_CORE
            if n < (3 if core else a.min_group): continue
            if core: A = [w for w in G if w['qm_core']]; B = [w for w in G if not w['qm_core']]
            else: A = [w for w in G if w['company'] == c]; B = [w for w in G if w['company'] != c]
            if len(B) < a.min_rest: continue
            variants = [('base', A, B)]
            ys = [w['year'] for w in A if w['year']]
            if ys:
                lo, hi = min(ys), max(ys)
                Bm = [w for w in B if w['year'] and lo <= w['year'] <= hi]
                if len(Bm) >= a.min_rest: variants.append((f'period-matched {lo}-{hi}', A, Bm))
            top_author, ta_n = Counter(nm for w in A for nm in w['names'] if nm != 'Anonymous').most_common(1)[0] if any(nm != 'Anonymous' for w in A for nm in w['names']) else ('', 0)
            if ta_n >= 3:
                A2 = [w for w in A if top_author not in w['names']]
                if len(A2) >= 3: variants.append((f'without {top_author} (n={ta_n} removed)', A2, B))
            for vname, VA, VB in variants:
                c_obs, r_obs = both(VA, VB, topics)
                rc = ref(rng, VA, VB, topics, a.draws); s = summarise(rc, c_obs)
                # leave-one-out
                lc = []
                for w in VA:
                    A2 = [x for x in VA if x is not w]; cc, _ = both(A2, VB, topics)
                    if cc is not None: lc.append((cc - c_obs, w['title']))
                    loo_rows.append({'genre': g, 'company': c, 'variant': vname, 'dropped': w['title'], 'jsd_cond': '' if cc is None else round(cc, 4), 'delta': '' if cc is None else round(cc - c_obs, 4)})
                most = max(lc, key=lambda p: abs(p[0])) if lc else (0, '')
                unc = sum(1 for w in VA if 'uncertain' in w['company_status'])
                base_obs = [r for r in jsd_rows if r['genre'] == g and r['company'] == c and r['variant'] == 'base']
                row = {'genre': g, 'company': c, 'variant': vname, 'note': 'descriptive only: n_A < 5' if len(VA) < 5 else '', 'n_A': len(VA), 'n_B': len(VB), 'n_A_uncertain_attribution': unc,
                       'years_A': f'{min(ys)}-{max(ys)}' if ys else '', 'mean_included_share_A': round(cov(VA), 3), 'mean_included_share_B': round(cov(VB), 3),
                       'jsd_cond_bits': '' if c_obs is None else round(c_obs, 4), 'jsd_rest_bits': round(r_obs, 4),
                       'random_median': s['median'], 'random_p2_5': s['p2_5'], 'random_p97_5': s['p97_5'], 'observed_percentile': s['pct'],
                       'position': '' if c_obs is None or s['p97_5'] == '' else ('above range' if c_obs > s['p97_5'] else 'below range' if c_obs < s['p2_5'] else 'inside range'),
                       'loo_most_influential': most[1], 'loo_delta': round(most[0], 4), 'top_author': top_author, 'top_author_n': ta_n,
                       'jsd_delta_vs_base': '' if (vname == 'base' or c_obs is None or not base_obs or base_obs[0]['jsd_cond_bits'] == '') else round(c_obs - base_obs[0]['jsd_cond_bits'], 4)}
                jsd_rows.append(row)
                print(f"  {c:38s} {vname:38s} nA={len(VA):3d} nB={len(VB):3d} JSD={row['jsd_cond_bits']} ref[{s['p2_5']}-{s['p97_5']}] pct={s['pct']} {row['position']}")
                if vname == 'base' or vname.startswith('period'):
                    for tr in topic_table(VA, VB, topics, label):
                        tr.update({'genre': g, 'company': c, 'variant': vname}); topic_rows.append(tr)
        # King's/Chamberlain's decomposition
        KM = [w for w in G if w['company'] in ("King's Men", "Lord Chamberlain's (Hunsdon's) Men", "Chamberlain's/King's Men")]
        S = [w for w in KM if any('Shakespeare' in nm for nm in w['names'])]
        K = [w for w in KM if w not in S]
        O = [w for w in G if w not in KM and w['company']]           # works of other named companies
        R = [w for w in G if w not in KM]                              # the genre without the whole Chamberlain's/King's lineage
        T = [w for w in G if w not in S]                               # the genre without Shakespeare's works only (= the thesis's author comparison)
        if len(S) >= 3 and len(K) >= 3:
            for name, X, Y in (('Shakespeare vs other Chamberlain/King works', S, K), ('Shakespeare vs works of other named companies', S, O), ('other Chamberlain/King works vs works of other named companies', K, O),
                               ('Shakespeare vs genre without any Chamberlain/King work', S, R), ('other Chamberlain/King works vs genre without any Chamberlain/King work', K, R),
                               ('Shakespeare vs all other works of the genre (thesis 3.2)', S, T)):
                if len(Y) < 3: continue
                c_obs, r_obs = both(X, Y, topics); rc = ref(rng, X, Y, topics, a.draws); s = summarise(rc, c_obs)
                decomp_rows.append({'genre': g, 'comparison': name, 'n_X': len(X), 'n_Y': len(Y), 'jsd_cond_bits': '' if c_obs is None else round(c_obs, 4),
                                    'random_p2_5': s['p2_5'], 'random_p97_5': s['p97_5'], 'observed_percentile': s['pct']})
                print(f"  DECOMP {name:48s} nX={len(X):3d} nY={len(Y):3d} JSD={decomp_rows[-1]['jsd_cond_bits']} ref[{s['p2_5']}-{s['p97_5']}] pct={s['pct']}")
                if name.startswith('Shakespeare vs other Chamberlain'):
                    for tr in topic_table(X, Y, topics, label):
                        tr.update({'genre': g, 'company': 'DECOMP: Shakespeare vs other Chamberlain/King works', 'variant': 'base'}); topic_rows.append(tr)
        # Shakespeare author check (attributed, vs rest of genre) for validation against author_jsd.csv
        SA = [w for w in G if any('Shakespeare' in nm for nm in w['names'])]; SB = [w for w in G if w not in SA]
        if len(SA) >= 5:
            c_obs, _ = both(SA, SB, topics); print(f"  CHECK Shakespeare (attributed) vs rest of {g}: n={len(SA)} vs {len(SB)} JSD cond = {c_obs:.4f}")

    def dump(name, rows):
        if not rows: return
        cols = list(rows[0].keys())
        with open(out / name, 'w', encoding='utf-8', newline='') as f:
            wr = csv.DictWriter(f, fieldnames=cols); wr.writeheader(); wr.writerows(rows)
    dump('company_jsd.csv', jsd_rows); dump('topic_differences.csv', topic_rows); dump('leave_one_out.csv', loo_rows); dump('kings_men_decomposition.csv', decomp_rows)
    json.dump({'topics': topics, 'n_works': len(works), 'genres': genres, 'min_group': a.min_group, 'draws': a.draws, 'seed': a.seed, 'lineage': a.lineage}, open(out / 'config.json', 'w'), indent=1)
    print('\nwritten to', out)


if __name__ == '__main__':
    main()
