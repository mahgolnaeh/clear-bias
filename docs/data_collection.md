# Data Collection

How the Clear-BIAS Cochrane dataset (Task 1) was built.

## Purpose

A small, clean dataset of human RoB 2 judgments from recent Cochrane intervention reviews. It stores what the Cochrane reviewers reported for each included trial. This dataset will serve as a human "gold standard" that AI judgments can later be compared against.

The dataset does not reproduce effect sizes, confidence intervals, or meta-analysis results. Only RoB 2 judgments.

## Method

The method follows Section 2 of Taneri (2025), simplified where needed for a single-researcher pilot.

**Source.** Cochrane Database of Systematic Reviews, searched with the term "systematic review".

**Time window.** The task set the period as 1 December 2024 onward. Cochrane reviews become open-access about one year after publication, so recent reviews had no full text. To use only reviews with accessible full text, the window was narrowed to 1 December 2024 – 1 May 2025, open access only. This makes the dataset a subset of eligible reviews, not a complete census.

**Inclusion.** Intervention reviews of RCTs that used the RoB 2 tool.

**Exclusion.** Protocols, qualitative reviews, prognostic reviews, diagnostic test accuracy reviews, reviews using a non-RoB 2 tool, and reviews on traditional or complementary medicine.

**Result.** 14 reviews were completed (13 from 2025, 1 from 2024), yielding 55 study-result rows.

## RoB 2 target selection

RoB 2 is result-specific: the same RCT can receive different judgments for different outcomes. To keep each review's contribution comparable, one primary RoB 2 target was selected per review, using this rule in order:

1. Select the outcome that the review authors most clearly treat as primary.
2. If several outcomes are primary or critical with no clear priority, select the one with the largest number of study labels that have visible or traceable RoB 2 judgments.
3. If there is a tie, select the earliest eligible outcome in the Summary of Findings order.
4. If the selected outcome has several follow-up points or result variants, select the variant with the largest number of study labels with visible or traceable judgments.

Each row of the dataset represents one study contributing a RoB 2 judgment to the selected target:

**one row = one review + one study + one RoB 2 target + judgments**

## Schema

19 fields, one row per study-result.

| Field | Meaning |
| --- | --- |
| review_id | Cochrane review identifier, e.g. CD015326 |
| review_title | Full title of the review |
| year | Publication year |
| doi | Review DOI |
| doi_url | DOI link |
| included_rcts_total | Total RCTs reported as included in the review |
| population | Participant group (P in PICO) |
| intervention | Intervention arm for this row |
| comparison | Comparator arm for this row |
| rob2_target | The exact outcome/result the judgment applies to |
| study_label | Study name as written by Cochrane (e.g. Fisher 2019a) |
| source_location | Where the judgment was read from (e.g. Figure 2 / Analysis 1.1) |
| d1_randomisation | Domain 1 — randomisation |
| d2_deviations | Domain 2 — deviations from intended interventions |
| d3_missing_data | Domain 3 — missing outcome data |
| d4_measurement | Domain 4 — measurement of the outcome |
| d5_selective_reporting | Domain 5 — selection of the reported result |
| rob2_overall | Overall judgment |
| notes | Extraction notes, mapping decisions, target-selection reasons |

**Allowed values** for the six RoB 2 fields (lowercase): `low`, `some concerns`, `high`, `not reported`, `not available`, `unclear`.

**Traffic-light mapping** from forest plots: green "+" = low, yellow "?" = some concerns, red "−" = high.

## Extraction assumptions

- Only judgments visible or traceable in the review (forest plots, risk-of-bias tables, or linked supplementary files) were extracted.
- The forest plot was used as the primary source. When narrative text disagreed with the forest plot, the forest plot was used and the difference was noted.
- Studies that did not contribute to the selected target were coded as `not reported` and removed from the main dataset.
- Cross-over RCTs: only first-arm data were used, following Cochrane practice.
- Multi-comparison reviews: intervention and comparison can differ per row and were read from the relevant analysis.
- Effect estimates, confidence intervals, and detailed study design were not extracted.

## Relationship to Taneri (2025)

Both datasets follow the same method, but they cover different reviews:

- **Taneri dataset** — 8 reviews, 84 study-results, includes both human and ChatGPT-4o judgments. Published before this project.
- **Clear-BIAS Cochrane dataset** — 14 reviews, 55 study-results, human judgments only. Reviews from a later time window (December 2024 – May 2025).

There is no overlap between the two review sets. Both datasets share the same internal structure once loaded by the system, so any pipeline can be run on either.

## Where this dataset fits in the system

The dataset lives in `data/datasets/clear_bias/` and is exposed to the rest of the system through the Storage layer. Any pipeline reads it through the same interface used for the Taneri dataset. The system does not care where the data came from.

## Limitations

- Small sample (14 reviews, 55 study-results), biased toward open-access reviews.
- One RoB 2 target per review — the dataset describes the selected result, not the complete risk of bias of each review.
- One review (CD014585) contributes 12 of 55 rows (about 22%), so it carries more weight than the others.
- The RoB 2 target field is currently a single string. The full structure of a RoB 2 target (intervention, comparison, outcome, time point, effect of interest as separate fields) is an open question — see the README.
- Human judgments only. No AI column, unlike the Taneri dataset.
- Manual extraction; some human error is possible.

## Descriptive check

To verify the dataset behaves like real RoB 2 data, the distribution of judgments across the five domains and the overall judgment was computed and compared with Taneri (2025).

This dataset shows a higher share of low-risk judgments, especially for D3, D4, and overall. Taneri's dataset skews toward "some concerns" (overall 61.9%). Differences are expected: smaller sample, more recent reviews, open-access selection, and simplified extraction (only visible or traceable judgments). The overall pattern is consistent — the dataset reproduces the basic descriptive shape of RoB 2 judgments.
