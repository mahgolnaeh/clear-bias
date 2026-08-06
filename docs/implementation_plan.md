# Clear-BIAS Implementation Plan v0.1

## 1. Purpose

This document defines the order in which the Taneri baseline is built, what each stage delivers, and how each stage is accepted.

It is written to be executed. Each stage is small enough to finish and verify on its own, and each stage leaves the project in a working state.

The design it implements is defined in `data_model.md`, `baseline_specification.md`, and `storage_design.md`.

---

## 2. Prerequisites

Three things must be in place before Stage 1.

```text
prompts/taneri_original_v1/    the nine Taneri prompt files and their manifest   [done]
.env                           copied from .env.example, with the OpenRouter key
data/documents/Win/Costa 2003.pdf
```

The prepared dataset `data/datasets/taneri/processed/taneri_cases.csv` is already in place.

---

## 3. Technology choices

| Concern | Choice |
| --- | --- |
| Language | Python 3.11 or later |
| Database | `sqlite3` from the standard library, no ORM |
| Model access | OpenRouter, OpenAI-compatible chat completions endpoint |
| Model for the first runs | `openai/gpt-4o` |
| Document input | the trial PDF, base64 encoded, with PDF engine `native` |
| Metrics | scikit-learn for kappa and confusion matrices |
| Interface | Streamlit |

### 3.1 Conversation state

OpenRouter does not keep conversation state. The application holds the message list for one case and sends the accumulated history with each of the nine requests. The PDF is part of the first message and stays in the history.

### 3.2 Model switching

The provider, model name, parameters, prompt version, and document-input strategy live in `ExperimentConfiguration`. Switching to another OpenRouter model needs a new configuration and no code change. A model that does not support native file input needs a different document-input strategy, which is why Stage 1 exists.

### 3.3 Recorded parameters

Taneri (2025) does not report generation parameters. Any value the implementation chooses, such as temperature, is written into the configuration and reported as an implementation choice.

---

## 4. Stage 1 — OpenRouter PDF smoke test

**Goal.** Proof that the selected model receives the PDF and answers.

**Work**

- send one request to OpenRouter with `Costa 2003.pdf` base64 encoded, PDF engine `native`, and Prompt 1;
- confirm from the response that the model has the document content rather than a refusal or an empty acknowledgement.

**Acceptance**

```text
the request succeeds
the response shows knowledge of the trial report
the model, engine, and token usage are recorded
```

This stage runs first because it needs nothing but the PDF, the prompt files, and the API key. If the selected model cannot take native file input, that is known before any other code is written.

---

## 5. Stage 2 — Database and dataset setup

**Goal.** A populated SQLite database built from the prepared CSV.

**Work**

- create the schema for the twelve v0.1 entities listed in `data_model.md` section 10;
- read `taneri_cases.csv`;
- create `Review`, `Trial`, `ReviewTrial`, `AssessmentTarget`, and `AssessmentCase` records;
- create one `HumanGoldAssessment` per case;
- register the trial PDFs that exist under the document root, with their SHA-256 checksums, and link each one to its case through `CaseDocument`;
- set `AssessmentCase.status` to `ready` when a PDF is registered and `incomplete` when it is not.

**Acceptance**

```text
84 AssessmentCase records exist
84 HumanGoldAssessment records exist
every case has an outcome
every registered Document belongs to the Trial of its case
running the import twice produces the same database
```

---

## 6. Stage 3 — Historical baseline evaluation

**Goal.** The published Taneri ChatGPT judgments measured against the human Cochrane judgments.

This stage reads `taneri_cases.csv` directly. It writes nothing to the database, creates no run, and adds no entity.

**Work**

- read the `d1`–`d5` and `overall` columns as the reference labels;
- read the `taneri_gpt_*` columns as the predicted labels;
- compute, per domain and for the overall judgment: quadratic weighted Cohen's kappa, accuracy, a 3 × 3 confusion matrix, and one-vs-rest sensitivity, specificity, positive predictive value, and negative predictive value.

**Acceptance**

```text
metrics are produced for D1 to D5 and Overall
the metric code passes the fixture tests in section 11
the same functions are reused unchanged in Stage 6
```

This stage needs no model call and no PDF. It is a complete result on its own.

---

## 7. Stage 4 — Single-case Taneri execution

**Goal.** One complete nine-prompt run stored as a trace.

**Work**

- load one `AssessmentCase` and verify it against the checks in `storage_design.md` section 13;
- create an `ExperimentConfiguration` and lock it;
- create one `AIAssessmentRun`;
- build the ordered sequence of nine rendered prompts with the Prompt Builder;
- send them one at a time with the Conversation Runner, in a single accumulated conversation, with the PDF attached to the first message;
- write one `PromptStepResult` immediately after each step, holding the rendered prompt, the raw response, timings, status, and token usage.

**Component separation**

`baseline_specification.md` section 10 keeps these two roles apart, and the code follows it.

```text
TaneriSequentialPromptBuilder
  loads the prompt version, verifies the file checksums against the manifest,
  fills the placeholders, and returns the nine prompts in order

StatefulConversationRunner
  attaches the PDF to the first request, sends each prompt with the
  accumulated history, and records every step
```

The Conversation Runner never edits prompt text. The Prompt Builder never calls the model.

**Placeholders**

`prompt_manifest.json` is the only definition of what may be replaced. It names the token, the file it appears in, the case field that fills it, and how many times it occurs.

```text
[Author name]      01_article_intake.txt      ← study_label     e.g. Costa 2003
[insert outcome]   02_role_and_outcome.txt    ← outcome         e.g. All-cause mortality
```

Matching is exact and case-sensitive, brackets included. Each token is replaced once. If a token does not occur exactly the stated number of times, the run stops.

Every other bracketed string in the files belongs to the original prompt wording and is sent unchanged. `[insert outcome]` and `[Insert Outcome Name]` differ only in case, so a case-insensitive replacement would destroy the second one.

**Acceptance**

```text
nine PromptStepResult records exist for a completed run
step numbers are unique within the run
raw responses are stored exactly as received
a failure at any step is recorded and leaves earlier steps intact
no HumanGold field appears in any rendered prompt
```

---

## 8. Stage 5 — Final result parsing

**Goal.** One structured `AIResult` from the Prompt 9 response.

**Work**

- read the Prompt 9 response;
- extract D1 to D5 and the overall judgment;
- extract the direction of bias and `selected_effect_of_interest` when the model states them;
- write one `AIResult` with `parse_status` of `success`, `partial`, or `failed`.

The parser is rule-based. Ambiguous output stays `NULL` and is never guessed.

**Acceptance**

```text
a run whose Prompt 9 response returns produces exactly one AIResult
an unparseable response produces one AIResult with parse_status = failed
a run that stops before Prompt 9 produces no AIResult
```

---

## 9. Stage 6 — New-run evaluation and comparison

**Goal.** The runs produced by Clear-BIAS measured against the human judgments, next to the historical numbers from Stage 3.

**Work**

- read the completed `AIResult` records and their `HumanGoldAssessment` records;
- compute the same metrics as Stage 3 using the same functions;
- produce a per-case table with three columns: human Cochrane, Taneri ChatGPT, Clear-BIAS run;
- produce a dataset-level comparison of the two metric sets;
- report the case counts: eligible, run, completed, failed, parse failures.

**Acceptance**

```text
metrics for our runs use the same code as Stage 3
the per-case table shows all three judgment sources
the counts add up to the number of eligible cases
```

---

## 10. Stage 7 — Streamlit application

**Goal.** Three screens over the work already built.

**Data and case selection**

- browse reviews and their cases;
- show the outcome, the PDF path, whether a human judgment exists, and the case status;
- start a run for the selected case.

**Run and trace**

- the state of each of the nine prompt steps;
- the rendered prompt and the raw response for any step;
- the configuration and model used;
- the final Prompt 9 output and any error.

**Results and evaluation**

- the per-case table of human, Taneri ChatGPT, and Clear-BIAS judgments across D1 to D5 and overall;
- the dataset-level metrics for both AI sources;
- confusion matrices and case counts.

**Acceptance**

```text
a case can be selected and run from the interface
a completed run can be inspected step by step
the comparison table and the metrics render for the cases that have run
```

---

## 11. Tests

Small and specific. They exist to catch silent errors, not to reach coverage targets.

| Test | What it protects |
| --- | --- |
| Import fixture | a small CSV produces the expected entity counts and links |
| Metric fixtures | kappa, accuracy, sensitivity, and specificity against hand-computed values |
| Label orientation | reference and predicted labels are not swapped in the metric calls |
| Placeholder substitution | rendered prompts carry the case's study label and outcome, and no other prompt text changed |
| Parser fixtures | a well-formed Prompt 9 response, a partial one, and an unparseable one |
| Human-gold isolation | no rendered prompt in a run contains a human judgment value |
| Document integrity | a document from another trial, and a changed checksum, both stop the run |

---

## 12. Module layout

Only what v0.1 needs.

```text
src/clear_bias/
├── storage/
│   ├── schema.sql
│   ├── database.py          connection, schema creation, checksums
│   └── importer.py          taneri_cases.csv into the database
├── pipeline/
│   ├── config.py            ExperimentConfiguration load and lock
│   ├── prompt_builder.py    TaneriSequentialPromptBuilder
│   ├── model_client.py      OpenRouter client, PDF attachment, usage
│   ├── conversation.py      StatefulConversationRunner
│   └── parser.py            Prompt 9 into AIResult
├── evaluation/
│   └── metrics.py           shared by Stage 3 and Stage 6
└── app/
    └── main.py              Streamlit, three screens

scripts/
├── init_db.py
├── import_taneri.py
├── historical_metrics.py
├── smoke_test.py
└── run_case.py
```

---

## 13. Configuration for the first runs

```yaml
name: baseline_taneri_gpt4o
method: taneri_2025
version: v1

provider: openrouter
model:
  name: openai/gpt-4o
  parameters:
    temperature: 0
  routing:
    provider_order: ["OpenAI"]
    allow_fallbacks: false

document_input:
  mode: direct_pdf
  pdf_engine: native

prompt_version: taneri_original_v1

parser: TaneriResponseParser
judgment_builder: PassthroughJudgment
```

`temperature` is an implementation choice and is reported as such.

`routing` is required, not optional. OpenRouter can route requests for the same model name to different backend providers between calls in the same conversation, and not every backend preserves resent native PDF content the same way. All nine requests within one `AIAssessmentRun` must use the routing settings stored in the run's `ExperimentConfiguration`, so every step stays on the same provider.

---

## 14. Demonstration path

The shortest route to something complete that can be shown.

```text
Stage 1  →  the model reads the PDF
Stage 2  →  84 cases in the database
Stage 3  →  historical metrics, no model call needed
Stage 4  →  one full nine-prompt run with its trace
Stage 5  →  one AIResult
Stage 6  →  our metrics beside the historical metrics
Stage 7  →  all of it on screen
```

Stage 1 comes first because it proves the external dependency with one request and needs nothing else in place. Stages 2 and 3 produce real numbers without any further model call. Stages 4 to 6 build the run and its evaluation. Stage 7 presents what exists.

---

## 15. Definition of done for v0.1

```text
the Taneri dataset is imported and queryable
the historical Taneri judgments are measured against the human judgments
one assessment case runs through all nine prompts and stores its full trace
the Prompt 9 response produces one AIResult
our runs are measured against the human judgments with the same metric code
the three judgment sources can be compared per case and per dataset
the interface shows data, trace, and results
```
