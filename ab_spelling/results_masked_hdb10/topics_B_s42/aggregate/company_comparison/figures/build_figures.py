#!/usr/bin/env python3
"""Figures for Section 3.3 / Appendix E, in the style of the thesis's Figure 3.4 (grey reference band, dark dot, value at right)."""
import csv, json, re, sys
from pathlib import Path
import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt
from matplotlib.lines import Line2D

OUT = Path(sys.argv[1]); (OUT / 'figures').mkdir(parents=True, exist_ok=True)
T = OUT / 'tables'
DOT, BAND, TEXT, MUTED, GRID = '#404040', '#d9d9d9', '#1a1a1a', '#6f6f6f', '#e6e6e6'
plt.rcParams.update({'font.family': 'DejaVu Sans', 'svg.fonttype': 'none', 'axes.edgecolor': '#bbbbbb', 'axes.linewidth': 0.6})

def rd(p): return list(csv.DictReader(open(p, encoding='utf-8')))
def save(fig, name):
    fig.savefig(OUT / 'figures' / f'{name}.png', dpi=300, facecolor='white')
    fig.savefig(OUT / 'figures' / f'{name}.svg', facecolor='white')
    plt.close(fig)

# ------------------------------------------------------------------ Figure 3.8: concentration within two tragedy groups
e4 = rd(T / 'table_E4_concentration_data.csv')
DISPLAY = {'1 Tamburlaine the Great': 'Tamburlaine, Part I', '2 Tamburlaine the Great': 'Tamburlaine, Part II', 'The Battle of Alcazar': 'The Battle of Alcazar',
           'Catiline His Conspiracy': 'Catiline', 'Sejanus His Fall': 'Sejanus', 'Coriolanus': 'Coriolanus', 'Antony and Cleopatra': 'Antony and Cleopatra'}
def disp(t):
    if t in DISPLAY: return DISPLAY[t]
    if t.startswith("The Devil's Charter"): return "The Devil's Charter"
    return t
panels = [("Admiral's Men tragedies", 'T17 Eastern conquest'), ("King's Men tragedies", 'T2 Roman politics')]
W, H = 7.2, 3.5
fig = plt.figure(figsize=(W, H))
def ax_in(x, y, w, h): return fig.add_axes([x / W, y / H, w / W, h / H])
UNIT = 0.34; TOPY = 2.62
axes = [ax_in(1.55, TOPY - 3 * UNIT, 1.35, 3 * UNIT), ax_in(5.3, TOPY - 5 * UNIT, 1.35, 5 * UNIT)]
block_left = [0.12, 3.87]
xmax = 100
for ax, bl, (panel, topic) in zip(axes, block_left, panels):
    rows = [r for r in e4 if r['panel'] == panel]
    nz = [r for r in rows if float(r['share_pct']) > 0]
    n = len(rows)
    names = [disp(r['title']) for r in nz][::-1]; vals = [float(r['share_pct']) for r in nz][::-1]
    y = list(range(len(nz)))
    ax.barh(y, vals, height=0.6, color='#8a8a8a', edgecolor='none')
    for yi, v in zip(y, vals): ax.text(v + 2, yi, f'{v:.1f} %', va='center', ha='left', fontsize=8, color=TEXT, clip_on=False)
    ax.set_yticks(y); ax.set_yticklabels(names, fontsize=8.5, fontstyle='italic', color=TEXT)
    ax.set_xlim(0, xmax); ax.set_ylim(-0.6, len(nz) - 0.4)
    ax.set_xticks([0, 25, 50, 75, 100]); ax.set_xticklabels(['0', '25', '50', '75', '100 %'], fontsize=7.5, color=MUTED)
    ax.xaxis.grid(True, color=GRID, linewidth=0.6); ax.set_axisbelow(True)
    for s_ in ('top', 'right', 'left'): ax.spines[s_].set_visible(False)
    ax.tick_params(axis='y', length=0); ax.tick_params(axis='x', length=0)
    x0 = bl / W
    fig.text(x0, 2.95 / H, f'{panel} \u2014 {n} plays', fontsize=9.5, fontweight='bold', color=TEXT, va='bottom')
    fig.text(x0, 2.78 / H, topic, fontsize=8.5, color=MUTED, va='bottom')
    fig.text(x0, 0.52 / H, f'{len(nz)} of {n} tragedies have passages assigned to {topic.split()[0]};\nthe other {n-len(nz)} have none (0.0 %).', fontsize=7.5, color=MUTED, va='top', linespacing=1.35)
fig.text(0.25 / W, 3.33 / H, 'Two tragedy groups: how the topic is distributed across the group\u2019s plays', fontsize=11, fontweight='bold', color=TEXT, va='bottom')
fig.text(0.25 / W, 3.14 / H, 'Bar = share of each play\u2019s own words in passages assigned to the topic (per play, not a share of the group total)', fontsize=8, color=MUTED, va='bottom')
save(fig, 'figure_3_8_concentration')

# ------------------------------------------------------------------ Figure E.1: company groups, full period and date-restricted, in the style of Figure 3.4
e1 = rd(T / 'table_E1_within_genre_full.csv')
meta = json.load(open(T / 'meta.json'))
def groups_for(genre):
    out = []; seen = []
    for r in e1:
        if r['genre'] != genre or 'descriptive' in r['company']: continue
        if r['company'] not in seen: seen.append(r['company'])
    for c in seen:
        rows = {r['variant'].split(' ')[0] if r['variant'].startswith('date') else r['variant']: r for r in [x for x in e1 if x['genre'] == genre and x['company'] == c]}
        full = rows.get('full period'); dated = rows.get('date-restricted')
        out.append((c, full, dated))
    return out
def rng(r): lo, hi = r['range_2_5_97_5'].split('–'); return float(lo), float(hi)

def draw_facet(ax, genre, title_n):
    gs = groups_for(genre)
    y = 0
    labels = []
    for c, full, dated in gs:
        rows = [(full, 'full period', 'o'), (dated, None, 'D')]
        for r, tag, mk in rows:
            if r is None:
                labels.append((y, f'date-restricted: n/a (fewer than 10 comparison plays in {full["dates"]})', 'na')); y += 1; continue
            if tag == 'full period':
                labels.append((y, f'{c} \u00b7 {r["n"]} plays', 'company'))
            else:
                labels.append((y, f'date-restricted {r["dates"]} ({r["comparison_plays"]} comparison plays)', 'dated'))
            lo, hi = rng(r); j = float(r['jsd'])
            ax.plot([lo, hi], [y, y], color=BAND, linewidth=6, solid_capstyle='butt', zorder=1)
            ax.plot([j], [y], marker=mk, markersize=6.5 if mk == 'o' else 5.5, color=DOT, linestyle='none', zorder=3)
            ax.text(0.72, y, f'{j:.3f}', va='center', ha='left', fontsize=8, color=TEXT, clip_on=False)
            y += 1
        y += 0.35
    ax.set_ylim(y - 0.35 - 0.5, -0.6); ax.set_xlim(0, 0.7)
    ax.set_yticks([l[0] for l in labels]); ax.set_yticklabels([l[1] for l in labels])
    for tick, (yy, txt, kind) in zip(ax.get_yticklabels(), labels):
        tick.set_fontsize(8.3 if kind == 'company' else 7); tick.set_color(TEXT if kind == 'company' else MUTED)
        if kind == 'company': tick.set_fontweight('bold')
        if kind == 'na': tick.set_fontstyle('italic')
    ax.set_xticks([0, 0.1, 0.2, 0.3, 0.4, 0.5, 0.6, 0.7]); ax.tick_params(axis='x', labelsize=7.5, colors=MUTED, length=0, pad=2); ax.tick_params(axis='y', length=0, pad=4)
    ax.xaxis.grid(True, color=GRID, linewidth=0.6); ax.set_axisbelow(True)
    for s_ in ('top', 'right', 'left'): ax.spines[s_].set_visible(False)
    ax.set_title(f'{genre.capitalize()} \u2014 {title_n} plays', loc='left', fontsize=10, fontweight='bold', color=TEXT, pad=5)

def page(name, facets, height, title_note, gap=0.05, bottom=0.125, foot_y=0.055, xlab_y=0.082):
    fig = plt.figure(figsize=(7.0, height))
    nrows = [len(groups_for(g)) * 2.35 for g, _ in facets]
    tot = sum(nrows)
    top = 0.845
    avail = top - bottom - gap * (len(facets) - 1)
    y0 = top
    for (g, n), h in zip(facets, nrows):
        hh = avail * h / tot
        ax = fig.add_axes([0.50, y0 - hh, 0.37, hh])
        draw_facet(ax, g, n); y0 = y0 - hh - gap
    fig.text(0.03, 0.978, 'Acting companies and the rest of their genre', fontsize=12.5, fontweight='bold', color=TEXT, va='top')
    fig.text(0.03, 0.952, 'How different is each company\u2019s topic distribution, over the full period and within its own date span?', fontsize=8.8, color=MUTED, va='top')
    h1 = Line2D([], [], marker='o', color=DOT, linestyle='none', markersize=6); h2 = Line2D([], [], marker='D', color=DOT, linestyle='none', markersize=5); h3 = Line2D([], [], color=BAND, linewidth=6)
    fig.legend([h1, h2, h3], ['full period: all other plays of the genre as comparison', 'date-restricted: comparison limited to the company\u2019s own date span', 'grey line: middle 95 % of 1,000 random groups of the same size, for that row\u2019s comparison'],
               loc='upper left', bbox_to_anchor=(0.02, 0.935), frameon=False, fontsize=7.6, handlelength=1.6, labelspacing=0.3, borderaxespad=0)
    fig.text(0.685, xlab_y, 'Difference in topic distribution (JSD)  \u2192  larger difference', fontsize=8.8, color=TEXT, ha='center')
    foot = ('Each row compares one company\u2019s plays with the rest of the same genre (works equal-weighted; the 53 included topics). The grey line\n'
            'is the middle 95 % of 1,000 random groups with the same number of plays, drawn from that row\u2019s own comparison set \u2014 a reference for\n'
            'the group size, not a confidence interval. Numbers at the right: observed JSD (bits). Queried attributions and dates: Table E.1.' + title_note)
    fig.text(0.03, foot_y, foot, fontsize=6.6, color=MUTED, va='top', linespacing=1.35)
    save(fig, name)

page('figure_E1a_companies_comedy', [('comedy', meta['genre_n']['comedy'])], 9.0, '')
page('figure_E1b_companies_tragedy_history', [('tragedy', meta['genre_n']['tragedy']), ('history', meta['genre_n']['history'])], 8.2,
     '\nThe descriptive Queen\u2019s Men core group (n = 4) is omitted here and reported in Table E.1.', gap=0.085, bottom=0.165, foot_y=0.08, xlab_y=0.105)
print('figures written')
