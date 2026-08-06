# Taneri dataset — cleaning notes

`taneri_cases.csv` is the cleaned version of `../raw/ChatGPT.xlsx`. The raw workbook is kept unchanged.

One row = one assessment case. 84 rows.

## Where each column comes from

| Column | Source in the workbook |
| --- | --- |
| `review_id`, `review_title`, `review_year`, `review_doi` | the `in` sheet, matched by first-author surname |
| `review_sheet` | name of the Review-specific sheet |
| `study_label` | column 1 of the Review-specific sheet |
| `outcome` | column 17 of the Review-specific sheet |
| `d1`–`d5`, `overall` | the columns labelled `Chat GPT` |
| `taneri_gpt_d1`–`taneri_gpt_overall` | the columns labelled `Article` |
| `source_row` | 1-based Excel row number in the Review-specific sheet |

The columns labelled `Chat GPT` hold the human Cochrane judgments and the columns labelled `Article` hold the ChatGPT judgments. The workbook labels are swapped. See section 6 of `docs/baseline_specification.md`.

## Changes applied

1. **Two rows removed.** `Edwards 1988` and `Fairburn 1956`, both in the `Win` sheet, are marked `NO FULL TEXT!`. No trial report is available for them, so they cannot be assessed. 86 source rows become 84 cases.

2. **Years added to four study labels.** The `Ernst` sheet writes `Cheng`, `Choi`, `Ebersbach`, `Feng` without a year. The years come from the `TOTAL` sheet: `Cheng 2017`, `Choi 2013`, `Ebersbach 2010`, `Feng 2019`.

3. **Judgment labels normalized.** `Some concern` (7 cells) and `High ` with a trailing space (1 cell) are corrected. All judgments are then written as `low`, `some_concerns`, or `high`.

4. **Outcome hyphens normalized.** The `Constantin` and `Rasoul` sheets use the Unicode hyphen `U+2010`. It is replaced with the plain hyphen, so that `All-cause mortality` is one outcome and not two.

5. **Review titles repaired.** Titles in the `in` sheet were stored with a broken text encoding, for example `Parkinsonâ€™s`. They are decoded back to their correct form.

6. **Whitespace trimmed** at the start and end of every value.

## What was not changed

- Outcome strings are kept complete. They are not split into measurement or time point.
- No row was added.
- No judgment value was guessed. Every cell in the output comes from a filled cell in the workbook.

## Checks performed

```text
84 rows, 20 columns
no empty cells
no duplicate review + study label
all judgment values are low, some_concerns, or high
11 distinct outcomes
row counts per review: Constantin 1, Minozzi 2, Okwundu 1, Nagar 6,
                       Win 3, Sothornwit 4, Rasoul 7, Ernst 60
```
