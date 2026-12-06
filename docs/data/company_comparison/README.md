# Company-level topic comparison — exploratory run, 2026-11-22 (corrected 2026-11-23)

## Changelog 2026-11-23 — corrections after the external audit
All three result sets were rerun (same inputs, same seed, 1,000 draws). Changes to the scripts:
1. Author names: the author field concatenates names without a separator ("Shakespeare, WilliamMiddleton, Thomas").
   The "without <author>" variants now split names with the rule of 22_author_by_genre.py, so collaborative plays
   (Macbeth, Timon of Athens, ...) are removed as well. King's Men overall "without Shakespeare" now removes 14 works
   (JSD 0.171, inside the genre-matched range); tragedy removes 6 (0.266, inside).
2. Alias: "Children of the Queens Revels (Children of the Whitefriars)" is merged into Children of the Queen's Revels
   (A Woman Is a Weathercock). Comedy group 14 -> 15 (0.136, inside); overall 21 -> 22 (0.176, inside).
3. kings_men_decomposition.csv: comparisons relabelled. "Shakespeare vs genre without any Chamberlain/King work" and
   "... vs works of other named companies" say what is excluded; "Shakespeare vs all other works of the genre (thesis 3.2)"
   is the author comparison of the thesis (here Shakespeare's works within the Chamberlain's/King's group:
   9 comedies, 10 tragedies). The earlier label "rest of genre" was wrong.
4. Queen's Men: an extra group "Queen Elizabeth's Men (core: McMillin & MacLean)" contains only the works in
   McMillin & MacLean's nine-play catalogue (7 records = 6 titles; history core 4). It is descriptive only (n < 10 / < 5).
   The T5 "faith, sin and salvation" result of the 13-work group comes entirely from David and Bathsheba, an uncertain
   attribution, and must not be used for the company.
5. Every variant row carries jsd_delta_vs_base (observed JSD minus the base JSD). Read it together with the reference
   position: a value can fall inside the range because the group shrank and the range widened, not because the
   difference disappeared (e.g. QHM comedy without Shirley: JSD rises 0.216 -> 0.267, position "inside").
Unchanged: all base values of the within-genre and overall sets except the Queen's Revels rows; the genre-matched
random reference; the Admiral's Men result (overall 0.296, above both references; period-matched 0.283 above both;
without Dekker 0.323 above both).

All numbers here were computed from the frozen results of the thesis model (masked_hdb10, seed 42):
`work_topic_share.csv` (share of each work's words in each of the 63 clusters; one representative edition per
work; all chunks in the denominator), `topic_sheet.csv` (the 53 topics with use_in_genre_analysis = included),
and `company_fields_by_work.csv` (DEEP / British Drama / Annals company fields per work, from 20_company_coverage.py).
No text was added, nothing was re-embedded or re-clustered.

## Company of a work
British Drama first-performance company when its status is clear or uncertain ("(?)" in British Drama); otherwise
the Annals company when clear/uncertain; works with several companies, unknown, unacted or n/a belong to no group.
Chamberlain's Men and King's Men are kept separate (the scripts have a --lineage switch that merges renamed companies).
Uncertain attributions are counted (n_A_uncertain_attribution / n_uncertain) but included.

## Measure (identical to the thesis, Section 3.2 / 22_author_by_genre.py)
Group mean profile over the 53 included topics, works equal-weighted; Jensen–Shannon divergence, log2, bits;
"cond" = the two mean profiles renormalised over the 53 topics; "rest" = with one extra bin for the remaining words.
Random reference: 1,000 random groups of the same size drawn from A ∪ B, same computation; 2.5–97.5 % range and the
percentile of the observed value. It is a reference range for group size, not a confidence interval.
Leave-one-out over A (most influential work and its delta).
Check: the same code gives Shakespeare (attributed) vs the rest of the genre 0.2129 / 0.2773 / 0.2948
(comedy / tragedy / history) — the thesis values (see inputs/author_jsd.csv).

## Three result sets
1. results_within_genre/ (26_company_by_genre.py): companies with >= 5 works in comedy / tragedy / history vs
   all other works of the genre. Variants: base; period-matched (B restricted to the span of A's adopted years);
   without the most frequent author. kings_men_decomposition.csv: Shakespeare / other Chamberlain's–King's works /
   other companies / rest of genre, pairwise. topic_differences.csv: every topic, means on both sides in %,
   difference in percentage points, works with the topic on each side, and the works supplying most of each side.
2. results_overall_pool_all516/ (27_company_overall.py, --pool all): whole repertories (all genres together),
   companies with >= 10 works vs all other works of the corpus (masques, closet and university plays included —
   this is why every company shows a negative difference on T12 Olympian gods; kept only for comparison).
3. results_overall_pool_companies/ (27_company_overall.py, --pool company): the same, but the comparison pool is
   the 288 works that have a company (company vs other companies). Two random references: plain (same size) and
   genre-matched (same number of works per genre group as the company). The gap between the two shows how much
   of a company's divergence its genre mix alone produces. This is the set summarised in the chat.

## Rerun (from the thesis run directory R = .../topics_B_s42)
python3 code/26_company_by_genre.py --wts R/aggregate/work_topic_share.csv --sheet R/topic_sheet.csv \
    --company R/aggregate/company/company_fields_by_work.csv --draws 1000 --out results_within_genre
python3 code/27_company_overall.py  --wts ... --sheet ... --company ... --draws 1000 --pool company --out results_overall_pool_companies
(27 imports 26 from the same folder; numpy only.)

## Known limits of this run
- Coverage: shares use all words in the denominator; mean included share per group is reported.
- Period and company move together; the period-matched variant narrows B to the company's active years only.
- Queen's Men: 8 of 13 works carry "(?)" in British Drama. Admiral's T17: the two Tamburlaine parts supply ~90 % of
  the company's side. Group sizes 5–20 are small; read works counts beside every mean.
- Plays first printed after 1641 (e.g. the 1647 Beaumont–Fletcher folio: 27 King's Men plays of 1612–26) are not in the corpus.
