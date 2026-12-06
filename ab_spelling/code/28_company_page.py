#!/usr/bin/env python3
"""
28_company_page.py — the Companies page of the site (companies.html), built from the frozen result files of
26_company_by_genre.py and 27_company_overall.py.

Reads   <aggregate>/company_comparison/   (the company comparison: results_within_genre/, results_overall_pool_companies/,
                                           inputs/, thesis_tables/, figures/, README.md)
        <runs>/chunks_w500/chunk_meta.csv and <run>/doc_topics.csv   (work -> representative edition, for the play links)
        <docs>/chronology.html (or any analysis page)                  (the site shell: head, masthead, footer)
writes  <docs>/companies.html  and copies the result files to <docs>/data/company_comparison/ (downloads).

With --patch-nav it also inserts the "Companies" link into the Analysis group of the masthead of every existing page
under <docs> (top level, plays/, chunks/) and adds the landing card on index.html, so that a site generated before this
page existed gets the link without a full rebuild. 13_site.py / 13b_analysis_pages.py add the link themselves when the
company_comparison folder is present, so after a full rebuild --patch-nav is a no-op.

Every number on the page is read from the result files; nothing is recomputed here except the sums shown as
"share of the group total" and the per-play lists, which are read from inputs/work_topic_share.csv with the same
attribution rule as the analysis (documented in the folder's README).
"""
import argparse, csv, datetime, html, json, re, shutil, sys
from collections import Counter, defaultdict
from pathlib import Path

E = html.escape
ALIAS = {"Children of the Queens Revels (Children of the Whitefriars)": "Children of the Queen's Revels"}
GENRES3 = ('comedy', 'tragedy', 'history')
POS = {'inside range': 'within range', 'above range': 'above range', 'below range': 'below range',
       'inside': 'within range', 'above': 'above range', 'below': 'below range'}


def rd(p):
    with open(p, encoding='utf-8') as f:
        return list(csv.DictReader(f))


def f3(x):
    try: return f'{float(x):.3f}'
    except (TypeError, ValueError): return ''


def fs(x, nd=1):
    """signed number with a real minus sign"""
    try: v = float(x)
    except (TypeError, ValueError): return ''
    return f'{v:+.{nd}f}'.replace('-', '−')


def en(s):
    return s.replace('-', '–') if re.fullmatch(r'\d{4}-\d{4}', s or '') else (s or '')


def variant_label(v):
    if v == 'base': return 'full period'
    m = re.match(r'period-matched (\d{4})-(\d{4})', v)
    if m: return f'date-restricted {m.group(1)}–{m.group(2)}'
    m = re.match(r'without (.+?) \(n=(\d+) removed\)', v) or re.match(r'without (.+?) \((\d+) removed\)', v)
    if m: return f'without {m.group(1).split(",")[0]} ({m.group(2)} removed)'
    return v


def authors(v):
    """display form of the author field, whose names are run together ('AnonymousFletcher, JohnMassinger, Philip') — the rule of 13_site.py"""
    if not v or str(v).strip().lower() in ('', 'nan', 'none', 'n/a'): return ''
    parts = re.split(r';\s*|(?<=[a-z])(?=[A-Z][a-z]+, )', str(v))
    return ' / '.join(x.strip() for x in parts if x.strip())


def company_of(r):
    """the rule of the analysis: single first-performance company in British Drama (clear or queried), else in the Annals"""
    if r['company_brit_status'] in ('clear', 'uncertain') and r['company_brit_base']:
        return ALIAS.get(r['company_brit_base'], r['company_brit_base']), r['company_brit_status'] == 'uncertain'
    if r['company_annals_status'] in ('clear', 'uncertain') and r['company_annals_base']:
        return ALIAS.get(r['company_annals_base'], r['company_annals_base']), r['company_annals_status'] == 'uncertain'
    return None, False


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--runs', required=True, help='results folder, e.g. ab_spelling/results_masked_hdb10')
    ap.add_argument('--seed', type=int, default=42); ap.add_argument('--variant', default='B')
    ap.add_argument('--docs', default='docs')
    ap.add_argument('--company', default='', help='company_comparison folder; default <run>/aggregate/company_comparison')
    ap.add_argument('--shell-page', default='chronology.html', help='existing page whose head/masthead/footer are reused')
    ap.add_argument('--patch-nav', action='store_true', help='insert the Companies link into every existing page and the landing card on index.html')
    a = ap.parse_args()

    runs = Path(a.runs); run = runs / f'topics_{a.variant}_s{a.seed}'; agg = run / 'aggregate'
    co = Path(a.company) if a.company else agg / 'company_comparison'
    docs = Path(a.docs)
    wg, ov, inp = co / 'results_within_genre', co / 'results_overall_pool_companies', co / 'inputs'
    for p in (wg / 'company_jsd.csv', wg / 'topic_differences.csv', ov / 'company_overall_jsd.csv', inp / 'work_topic_share.csv', inp / 'company_fields_by_work.csv', inp / 'topic_sheet.csv'):
        if not p.exists(): sys.exit(f'missing {p}')

    # ---------------- shell from an existing page ----------------
    shell_src = (docs / a.shell_page).read_text(encoding='utf-8')
    head = re.search(r'<!doctype html>.*?</head><body>', shell_src, re.S).group(0)
    head = re.sub(r'<title>[^<]*</title>', '<title>Companies · ' + E(re.search(r'<title>[^·<]*· ([^<]*)</title>', shell_src).group(1).strip()) + '</title>', head, count=1)
    mast = re.search(r'<div class="masthead">.*?<div class="wrap">', shell_src, re.S).group(0)
    mast = mast.replace(' class=active', '')
    if 'companies.html' not in mast:
        mast = re.sub(r'(<a href="chronology.html"[^>]*>Chronology</a>)', r'\1<a href="companies.html" class=active>Companies</a>', mast, count=1)
    else:
        mast = mast.replace('<a href="companies.html">', '<a href="companies.html" class=active>')
    foot = shell_src[shell_src.find('<div class="footer">'):]
    foot = foot.replace('generated by <code>13_site.py</code>', 'generated by <code>28_company_page.py</code>')
    runs_name = re.search(r'from run <code>([^<]*)</code>', foot).group(1)

    # ---------------- data ----------------
    jsd = rd(wg / 'company_jsd.csv'); td = rd(wg / 'topic_differences.csv'); ovj = rd(ov / 'company_overall_jsd.csv')
    ovt = rd(ov / 'company_overall_topic_differences.csv') if (ov / 'company_overall_topic_differences.csv').exists() else []
    dec = rd(wg / 'kings_men_decomposition.csv') if (wg / 'kings_men_decomposition.csv').exists() else []
    works = {r['work_id']: r for r in rd(inp / 'work_topic_share.csv')}
    comp = {r['work_id']: r for r in rd(inp / 'company_fields_by_work.csv')}
    sheet = {int(r['topic']): r for r in rd(inp / 'topic_sheet.csv')}
    cfg = json.load(open(wg / 'config.json')) if (wg / 'config.json').exists() else {}
    label_of = lambda t: (sheet.get(int(t), {}).get('Label') or sheet.get(int(t), {}).get('draft_label') or f'topic {t}')
    tpage = lambda t: f'topic_{int(t):02d}.html'
    def topic_link(t, full=False):
        lab = label_of(t); short = lab if full or len(lab) <= 44 else lab[:43].rstrip() + '…'
        return f'<a href="{tpage(t)}">T{int(t)} {E(short)}</a>'

    # work -> representative (fitted) edition, for the play links
    rep = {}
    dt = {r['chunk_id']: r for r in rd(run / 'doc_topics.csv')}
    for r in rd(runs / 'chunks_w500' / 'chunk_meta.csv'):
        d = dt.get(r['chunk_id'])
        if d and d.get('in_fit', '1') == '1': rep.setdefault(r['work_id'], r['edition_id'])
    def work_link(wid, title=None):
        t = E((title or works.get(wid, {}).get('title', f'work {wid}'))[:70])
        e = rep.get(wid)
        return f'<a href="plays/{e}.html">{t}</a>' if e and (docs / 'plays' / f'{e}.html').exists() else t
    title_to_id = {}
    for wid, w in works.items(): title_to_id.setdefault(w['title'], wid)
    def top_list(s):
        """'Title (27% of side); Title2 (21% of side)' -> linked list"""
        out = []
        for part in (s or '').split('; '):
            m = re.match(r'(.*) \((\d+)% of side\)$', part.strip())
            if not m: continue
            t, pct = m.group(1), m.group(2)
            wid = title_to_id.get(t)
            out.append((work_link(wid, t) if wid else E(t)) + f' <span class="small">({pct} %)</span>')
        return '; '.join(out)

    attributed = {wid: company_of(comp[wid]) for wid in works if wid in comp}
    attributed = {k: v for k, v in attributed.items() if v[0]}
    n_att = len(attributed); n_q = sum(1 for v in attributed.values() if v[1]); n_comp = len({v[0] for v in attributed.values()})
    genre_n = Counter(w['genre_main'] for w in works.values())
    def yr(wid):
        r = comp.get(wid, {}); return r.get('date_brit_year') or r.get('date_annals_year') or ''

    def stamp():
        files = [x for d in (wg, ov) for x in d.glob('*.csv')]
        m = max(x.stat().st_mtime for x in files)
        n_topics = len({r['topic'] for r in td})
        return (f'<p class="stamp">Run <code>{E(runs_name)}</code>, seed {a.seed} · {n_topics} included topics · result files: company comparison ({datetime.date.fromtimestamp(m).isoformat()}) '
                f'· page built {datetime.date.today().isoformat()}. Measure: one representative edition per work, works equal-weighted, topic shares as a share of ALL words of a work; '
                f'JSD in bits over the included topics (the two mean profiles renormalised over those topics).</p>')

    # ---------------- 1. within genre: the compact table ----------------
    by_group = defaultdict(dict)
    for r in jsd: by_group[(r['genre'], r['company'])][r['variant']] = r
    def is_core(c): return 'core' in c
    rows_html = ''
    for g in GENRES3:
        groups = [(k, v) for k, v in by_group.items() if k[0] == g and not is_core(k[1]) and v.get('base') and v['base']['note'] == '']
        groups.sort(key=lambda kv: -int(kv[1]['base']['n_A']))
        rows_html += f'<tr class="grp"><td colspan="6"><b>{E(g.capitalize())}</b> <span class="small">({genre_n[g]} plays)</span></td></tr>'
        for (gg, c), v in groups:
            b = v['base']
            per = next((x for k, x in v.items() if k.startswith('period-matched')), None)
            full = f'{f3(b["jsd_cond_bits"])} <span class="small">({f3(b["random_p2_5"])}–{f3(b["random_p97_5"])})</span><br><span class="small">{E(POS.get(b["position"], b["position"]))}</span>'
            dated = (f'{f3(per["jsd_cond_bits"])} <span class="small">({f3(per["random_p2_5"])}–{f3(per["random_p97_5"])})</span><br><span class="small">{E(POS.get(per["position"], per["position"]))}; {E(en(per["years_A"]))}, {per["n_B"]} comparison plays</span>' if per else '<span class="small">— (fewer than ten comparison plays in ' + E(en(b['years_A'])) + ')</span>')
            L = max((x for x in td if x['variant'] == 'base' and x['genre'] == gg and x['company'] == c), key=lambda x: abs(float(x['diff_pp'])), default=None)
            largest = f'{topic_link(L["topic"])} {fs(L["diff_pp"])} <span class="small">({L["works_A_with"]}/{L["n_A"]} plays)</span>' if L else ''
            rows_html += (f'<tr><td>{E(c)}</td><td class="num">{b["n_A"]} ({b["n_A_uncertain_attribution"]})</td><td class="small">{E(en(b["years_A"]))}</td>'
                          f'<td class="num">{full}</td><td class="num">{dated}</td><td>{largest}</td></tr>')
    core = [(k, v) for k, v in by_group.items() if is_core(k[1])]
    core_html = ''
    for (g, c), v in core:
        b = v.get('base')
        if b: core_html += f'<p class="note">Descriptive only: {E(c)}, {E(g)} — {b["n_A"]} plays, divergence {f3(b["jsd_cond_bits"])} (reference {f3(b["random_p2_5"])}–{f3(b["random_p97_5"])}); below the inclusion threshold and not compared.</p>'
    table1 = ('<div class="tblx"><table><thead><tr><th>company group</th><th class="num">plays (queried)</th><th>dates</th><th class="num">full period: JSD (reference range)</th><th class="num">date-restricted: JSD (reference range)</th><th>largest topic difference, pp (plays with the topic)</th></tr></thead><tbody>'
              + rows_html + '</tbody></table></div>' + core_html)

    # variants: without the most frequent author
    wo_rows = ''
    for (g, c), v in sorted(by_group.items(), key=lambda kv: (GENRES3.index(kv[0][0]) if kv[0][0] in GENRES3 else 9, -int(kv[1]['base']['n_A']) if kv[1].get('base') else 0)):
        for k, r in v.items():
            if k.startswith('without'):
                b = v['base']
                wo_rows += (f'<tr><td>{E(c)}</td><td>{E(g)}</td><td>{E(variant_label(k))}</td><td class="num">{r["n_A"]}</td><td class="num">{f3(b["jsd_cond_bits"])} ({E(POS.get(b["position"], b["position"]))})</td>'
                            f'<td class="num">{f3(r["jsd_cond_bits"])} <span class="small">({f3(r["random_p2_5"])}–{f3(r["random_p97_5"])})</span></td><td>{E(POS.get(r["position"], r["position"]))}</td><td class="num">{fs(r["jsd_delta_vs_base"], 3)}</td></tr>')
    table_wo = ('<details><summary>Without the most frequent author (where at least three works can be removed and three remain)</summary><div class="tblx"><table><thead><tr><th>company group</th><th>genre</th><th>variant</th><th class="num">plays left</th><th class="num">full-period JSD</th><th class="num">JSD (reference range)</th><th>position</th><th class="num">Δ vs full</th></tr></thead><tbody>'
                + wo_rows + '</tbody></table></div><p class="note">Δ vs full = observed JSD minus the full-period JSD of the same group. A smaller group has a wider reference range, so a value can move within range while the difference itself rises; read the two columns together.</p></details>') if wo_rows else ''

    # ---------------- 2. per-group topic differences ----------------
    diff_rows = ''
    order = []
    for g in GENRES3:
        for (gg, c), v in sorted(((k, v) for k, v in by_group.items() if k[0] == g and not is_core(k[1]) and v.get('base')), key=lambda kv: -int(kv[1]['base']['n_A'])):
            order.append((gg, c))
    for gg, c in order:
        rows = sorted([x for x in td if x['variant'] == 'base' and x['genre'] == gg and x['company'] == c], key=lambda x: -abs(float(x['diff_pp'])))[:3]
        first = True
        for x in rows:
            diff_rows += (f'<tr><td>{E(c) + " <span class=small>(" + E(gg) + ")</span>" if first else ""}</td><td>{topic_link(x["topic"])}</td><td class="num">{float(x["mean_A_pct"]):.1f}</td><td class="num">{float(x["mean_B_pct"]):.1f}</td>'
                          f'<td class="num">{fs(x["diff_pp"])}</td><td class="num">{x["works_A_with"]}/{x["n_A"]}</td><td class="num">{x["works_B_with"]}/{x["n_B"]}</td><td class="small">{top_list(x["top_A"])}</td></tr>')
            first = False
    table2 = ('<div class="tblx"><table><thead><tr><th>company group</th><th>topic</th><th class="num">group mean %</th><th class="num">rest mean %</th><th class="num">diff. (pp)</th><th class="num">plays with topic (group)</th><th class="num">(rest)</th><th>leading plays of the group (share of the group’s side)</th></tr></thead><tbody>'
              + diff_rows + '</tbody></table></div>')

    # ---------------- 3. whole repertories ----------------
    ov_rows = ''
    seen = []
    for r in ovj:
        if r['company'] not in seen: seen.append(r['company'])
    for c in seen:
        rs = [r for r in ovj if r['company'] == c]
        for i, r in enumerate(rs):
            first = i == 0
            ov_rows += (f'<tr><td>{E(c) if first else ""}</td><td>{E(variant_label(r["variant"]))}</td><td class="num">{r["n_A"]} ({r["n_uncertain"]})</td><td class="small">{E(en(r["years"]))}</td><td class="small">{E(r["genre_mix"])}</td>'
                        f'<td class="num">{f3(r["jsd_cond_bits"])}</td><td class="num">{f3(r["plain_p2_5"])}–{f3(r["plain_p97_5"])}<br><span class="small">{E(POS.get(r["vs_plain"], r["vs_plain"]))}</span></td>'
                        f'<td class="num">{f3(r["matched_p2_5"])}–{f3(r["matched_p97_5"])}<br><span class="small">{E(POS.get(r["vs_genre_matched"], r["vs_genre_matched"]))}</span></td></tr>')
    table3 = ('<div class="tblx"><table><thead><tr><th>company</th><th>comparison</th><th class="num">works (queried)</th><th>dates</th><th>genre mix</th><th class="num">JSD</th><th class="num">plain reference (2.5–97.5 %)</th><th class="num">genre-matched reference</th></tr></thead><tbody>'
              + ov_rows + '</tbody></table></div>')
    ovt_rows = ''
    for c in seen:
        rows = sorted([x for x in ovt if x['company'] == c], key=lambda x: -abs(float(x['diff_pp'])))[:3]
        for i, x in enumerate(rows):
            ovt_rows += (f'<tr><td>{E(c) if i == 0 else ""}</td><td>{topic_link(x["topic"])}</td><td class="num">{fs(x["diff_pp"])}</td><td class="num">{x["works_A_with"]}/{x["n_A"]}</td><td class="small">{top_list(x["top_A"])}</td></tr>')
    table3b = ('<details><summary>Largest topic differences of each whole repertory (full period)</summary><div class="tblx"><table><thead><tr><th>company</th><th>topic</th><th class="num">diff. (pp)</th><th class="num">plays with topic</th><th>leading plays (share of the company’s side)</th></tr></thead><tbody>'
               + ovt_rows + '</tbody></table></div></details>') if ovt_rows else ''

    # ---------------- 4. the plays behind two concentrations ----------------
    def play_table(company, topic, genre=None, hi=None):
        sel = [wid for wid, (c, q) in attributed.items() if c == company and (genre is None or works[wid]['genre_main'] == genre)]
        sel.sort(key=lambda wid: (-float(works[wid][f't{topic}']), works[wid]['title']))
        tot = sum(float(works[wid][f't{topic}']) for wid in sel)
        rows = ''
        for wid in sel:
            v = float(works[wid][f't{topic}']); w = works[wid]
            cell = f'{100 * v:.1f}'
            if hi is not None and v >= hi: cell = f'<b>{cell}</b>'
            rows += (f'<tr><td>{work_link(wid)}{" <span class=small>(?)</span>" if attributed[wid][1] else ""}</td><td class="small">{E(authors(w["author"]))}</td><td>{E(w["genre_main"])}</td><td class="num">{E(yr(wid))}</td>'
                     f'<td class="num">{cell}</td><td class="num">{(100 * v / tot):.0f}</td></tr>')
        n = len(sel); nz = sum(1 for wid in sel if float(works[wid][f't{topic}']) > 0)
        return (f'<div class="tblx"><table><thead><tr><th>play</th><th>author(s)</th><th>genre</th><th class="num">adopted date</th><th class="num">share of the play’s words (%)</th><th class="num">share of the group total (%)</th></tr></thead><tbody>'
                + rows + f'</tbody></table></div><p class="note">{n} plays; {nz} with passages assigned to the topic, {n - nz} with none. (?) = queried attribution in the source used. '
                '“Share of the group total” = the play’s share divided by the sum of the per-play shares of the group.</p>')

    qhm = play_table("Queen Henrietta Maria's Men", 0, hi=0.30)
    adm = play_table("Admiral's (Nottingham's) Men", 17)
    kng = play_table("King's Men", 2, genre='tragedy')

    # ---------------- 5. regrouping ----------------
    dec_rows = ''
    for r in dec:
        j = float(r['jsd_cond_bits']); lo, hi_ = float(r['random_p2_5']), float(r['random_p97_5'])
        pos = 'above range' if j > hi_ else ('below range' if j < lo else 'within range')
        dec_rows += f'<tr><td>{E(r["genre"])}</td><td>{E(r["comparison"].replace("(thesis 3.2)", "(the author comparison of the Authors page)"))}</td><td class="num">{r["n_X"]}</td><td class="num">{r["n_Y"]}</td><td class="num">{f3(j)}</td><td class="num">{lo:.3f}–{hi_:.3f}</td><td>{pos}</td></tr>'
    table5 = ('<div class="tblx"><table><thead><tr><th>genre</th><th>comparison (X vs Y)</th><th class="num">n X</th><th class="num">n Y</th><th class="num">JSD</th><th class="num">reference range</th><th>position</th></tr></thead><tbody>' + dec_rows + '</tbody></table></div>') if dec_rows else ''

    # ---------------- downloads: copy the files ----------------
    ddir = docs / 'data' / 'company_comparison'
    if ddir.exists(): shutil.rmtree(ddir)
    ddir.mkdir(parents=True)
    copied = []
    for sub in ('results_within_genre', 'results_overall_pool_companies', 'inputs', 'thesis_tables', 'figures'):
        src = co / sub
        if not src.exists(): continue
        for p in sorted(src.glob('*')):
            if p.is_file() and p.suffix.lower() in ('.csv', '.json', '.md', '.png', '.svg'):
                q = ddir / sub / p.name; q.parent.mkdir(parents=True, exist_ok=True); shutil.copy(p, q); copied.append(f'{sub}/{p.name}')
    if (co / 'README.md').exists(): shutil.copy(co / 'README.md', ddir / 'README.md'); copied.append('README.md')
    def dl(names):
        items = [f'<a href="data/company_comparison/{n}" download>{E(n.split("/")[-1])}</a>' for n in names if n in copied]
        return '<p class="dl">' + ' '.join(items) + '</p>' if items else ''
    figs = ''
    for n, cap in (('figures/figure_E1a_companies_comedy.png', 'Comedy'), ('figures/figure_E1b_companies_tragedy_history.png', 'Tragedy and history')):
        if n in copied:
            svg = n.replace('.png', '.svg')
            figs += (f'<figure><img src="data/company_comparison/{n}" alt="{E(cap)}: company groups and the rest of their genre" style="max-width:100%;height:auto">'
                     f'<figcaption class="note">{E(cap)}: observed divergence (circle: full period; diamond: date-restricted) over the 2.5–97.5 per cent range of 1,000 random groups of the same size drawn from the same comparison set (grey line). '
                     + (f'<a href="data/company_comparison/{svg}" download>SVG</a>' if svg in copied else '') + ' “Table E.1” in the figure is table_E1_within_genre_full.csv in the downloads below.</figcaption></figure>')

    # ---------------- page ----------------
    n_groups = sum(1 for (g, c), v in by_group.items() if g in GENRES3 and not is_core(c) and v.get('base') and v['base']['note'] == '')
    draws = cfg.get('draws', 1000); min_group = cfg.get('min_group', 5); min_rest = cfg.get('min_rest', 10)
    body = (
        '<nav class="crumbs"><a href="index.html">Home</a> › Companies</nav>'
        '<h1>Acting companies <span class="sub">company groups and the rest of their genre, in this corpus</span></h1>'
        f'<p class="lede">The works of this corpus grouped by the acting company of their first performance, compared with the other plays of the same genre on the measure used throughout the site. '
        f'Of the {len(works)} works, {n_att} have a single company of first performance in British Drama or, failing that, in the Annals ({n_q} of them queried in the source), spread over {n_comp} companies. '
        f'Within comedy, tragedy and history a company group needs at least {min_group} works; {n_groups} groups qualify. Each group is compared with all other plays of its genre, attributed or not, and with {draws:,} random groups of the same size drawn from the same pool, so that the reader can see how far a group of that size differs from its genre when company plays no part in its composition. '
        'The page follows the same route as the other analyses: from the divergence of a group to the topics that make the difference and to the plays that carry them.</p>'
        + stamp()
        + '<div class="caveat">What the comparison can and cannot show. The groups are printed survivals, not repertories: Gurr counts 229 titles staged by the Admiral’s Men at the Rose and the Fortune between 1594 and 1625, of which thirty-five survive in early printed texts. '
          'Attributions marked with a query in the source are counted but flagged. Groups of five to nine plays have wide reference ranges, and the date-restricted comparison narrows the comparison set further, so “within range” for a small group records the limit of the comparison rather than similarity. '
          'A share of 0.0 means that no passage of the play was assigned to the topic in this run; it does not mean that the play has no related material.</div>'
        '<h2>Company groups within genre</h2>'
        f'<p class="note">For each group: the divergence from the rest of the genre over the full period, with the central 95 per cent range of {draws:,} random groups of the same size and the group’s position relative to that range; the same comparison with the other plays limited to those dated within the group’s own span (reported when at least {min_rest} such plays exist; the random reference is then drawn from the group and those plays); and the topic with the largest absolute difference of mean share, with the number of plays of the group that contain it. Dates are the adopted first-performance / composition years.</p>'
        + table1 + dl(['thesis_tables/table_3_6_compact.csv', 'results_within_genre/company_jsd.csv', 'thesis_tables/table_E1_within_genre_full.csv', 'results_within_genre/leave_one_out.csv', 'results_within_genre/config.json'])
        + table_wo
        + ('<h2>The same comparison drawn</h2>' + figs if figs else '')
        + '<h2>Which topics, which plays</h2>'
        '<p class="note">The three largest absolute differences of mean share for each group (full period), with the number of plays containing the topic on each side and the plays that contribute most to the group’s side. A difference carried by one or two plays is a fact about those plays, not about the company.</p>'
        + table2 + dl(['results_within_genre/topic_differences.csv'])
        + '<h2>Whole repertories</h2>'
        f'<p class="note">For companies with at least ten attributed works, all their works of every genre against the other works with a recorded first company (works without a company are not in this pool). Two random references of {draws:,} draws each: a plain one (as many works as the group, drawn from the pool regardless of genre) and a genre-matched one (for each genre, as many works as the group has in that genre, drawn from the pool’s works of that genre). A group above the plain reference but within the genre-matched one differs from the others mainly in its mix of genres; the genre-matched reference does not remove a “genre effect” from the observed value, it only changes the comparison.</p>'
        + table3 + table3b + dl(['thesis_tables/table_E2_overall_pool288.csv', 'results_overall_pool_companies/company_overall_jsd.csv', 'results_overall_pool_companies/company_overall_topic_differences.csv', 'results_overall_pool_companies/config.json'])
        + '<h2>Two concentrations, play by play</h2>'
        '<p class="note">Two company groups concentrate on a particular subject in ways that have a documented company history. The tables give every attributed play of the group with its own share of the topic (words in passages assigned to the topic ÷ all words of the play) and its share of the group total, so that the concentration can be traced to the plays that carry it.</p>'
        f'<h3>Court life ({topic_link(0, True)}) in the works attributed to Queen Henrietta Maria’s Men</h3>'
        '<p class="note">Bold marks shares of at least 30 per cent, a descriptive threshold. Nine plays reach it — six comedies and three tragedies, by four dramatists, dated 1627–1634 — while Shirley’s London comedies for the same company have no passages assigned to the topic.</p>'
        + qhm + dl(['thesis_tables/table_E4_qhm_court_life.csv'])
        + f'<h3>Eastern conquest ({topic_link(17, True)}) in the works attributed to the Admiral’s Men</h3>'
        '<p class="note">The two parts of Tamburlaine account for about nine-tenths of the sum of the company’s per-play shares; The Battle of Alcazar and Old Fortunatus carry the rest. Related material appears in other repertories (The Wars of Cyrus, Alphonsus King of Aragon): see the topic page.</p>'
        + adm
        + f'<h3>Roman politics ({topic_link(2, True)}) in the tragedies attributed to the King’s Men</h3>'
        + kng + dl(['thesis_tables/table_E4_concentration_data.csv'])
        + ('<h2>Regrouping within the Chamberlain’s/King’s lineage</h2>'
           '<p class="note">Shakespeare’s works that belong to the Chamberlain’s or King’s group of a genre against the other works of that lineage, and against the works of other named companies. The two sides are weighted towards different phases of the lineage and are not date-matched: the comparison shows only that groups within one company lineage can differ markedly, and that company membership does not summarise a play’s thematic composition.</p>'
           + table5 + dl(['thesis_tables/table_E3_regrouping.csv', 'results_within_genre/kings_men_decomposition.csv']) if table5 else '')
        + '<h2>Files and method</h2>'
        '<p class="note">Company of a work: the single first-performance company recorded in British Drama (clear or queried), else the single company recorded in the Annals; a work with no single company in either source is unassigned and remains in the comparison set of its genre. Measure: group mean profile over the included topics, works equal-weighted; Jensen–Shannon divergence in bits (log<sub>2</sub>), the two profiles renormalised over the included topics. '
        'Random reference: 1,000 groups of the observed size drawn from the pool of the comparison (the group and its comparison plays together), each compared with the plays left over; the central 95 per cent range is a reference for the group size, not a confidence interval. '
        'Scripts: <code>26_company_by_genre.py</code> (within genre, with the date-restricted and without-author variants and the regrouping), <code>27_company_overall.py</code> (whole repertories), <code>28_company_page.py</code> (this page); the inputs are the frozen <code>work_topic_share.csv</code>, <code>topic_sheet.csv</code> and <code>company_fields_by_work.csv</code> of the run. The README in the download folder records the corrections made after the external audit of the first run.</p>'
        + dl(['README.md', 'inputs/work_topic_share.csv', 'inputs/company_fields_by_work.csv', 'inputs/topic_sheet.csv'])
    )
    page = head + mast + body + foot
    (docs / 'companies.html').write_text(page, encoding='utf-8')
    print(f'companies.html written; {len(copied)} files copied to data/company_comparison/')

    # ---------------- patch the navigation of the existing pages ----------------
    if a.patch_nav:
        n_pages = 0; n_skip = 0
        link_re = re.compile(r'(<a href="(\.\./)?chronology\.html"[^>]*>Chronology</a>)')
        for p in list(docs.glob('*.html')) + list((docs / 'plays').glob('*.html')) + list((docs / 'chunks').glob('*.html')):
            if p.name == 'companies.html': continue
            s = p.read_text(encoding='utf-8')
            if 'companies.html' in s: n_skip += 1; continue
            s2, n = link_re.subn(lambda m: m.group(1) + f'<a href="{m.group(2) or ""}companies.html">Companies</a>', s, count=1)
            if n:
                if p.name == 'index.html' and 'Chronology</a></h3>' in s2:
                    card = ('<div class="card"><h3><a href="companies.html">Acting companies</a></h3><div class="whence">Within comedy, tragedy and history: how the topic shares of the plays first performed by a company compare with the rest of the genre, with a random same-size reference and a date-restricted check; whole repertories with plain and genre-matched references; and the plays behind two concentrations of subject matter.</div></div>')
                    i = s2.find('Chronology</a></h3>'); j = s2.find('</div></div>', i) + len('</div></div>')
                    s2 = s2[:j] + card + s2[j:]
                p.write_text(s2, encoding='utf-8'); n_pages += 1
        print(f'navigation patched on {n_pages} pages ({n_skip} already had the link)')


if __name__ == '__main__':
    main()
