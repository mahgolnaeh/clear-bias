# Clear-BIAS Storage Design v0.1

## 1. Purpose

This document defines where each kind of data is stored on disk.

It covers:

- the SQLite database and what it holds;
- raw dataset files and how they are imported;
- trial documents and how they are referenced;
- prompt templates and configuration files;
- run and trace records;
- the extracted-text cache.

It does not define database column types or query patterns. Entity fields are defined in `data_model.md`.

---

## 2. Storage principles

1. SQLite is the canonical structured store.
2. PDF files stay on the filesystem. Binary content is not stored in the database.
3. Raw source files are preserved unchanged and are never edited in place.
4. Derived text and temporary artifacts are rebuildable cache.
5. Each Run records the exact Document and its checksum.
6. Prompt templates and Experiment Configurations are versioned and immutable after first use.
7. `HumanGoldAssessment` is isolated from the model input.
8. Normalization happens in code. Import provenance files record how each raw value became a normalized value.

---

## 3. Repository storage layout

```text
clear-bias/
├── data/
│   ├── datasets/
│   │   ├── taneri/
│   │   │   ├── raw/
│   │   │   │   └── ChatGPT.xlsx
│   │   │   └── processed/
│   │   │       └── imports/
│   │   │           └── <import_id>/
│   │   │               ├── import_manifest.json
│   │   │               ├── import_provenance.jsonl
│   │   │               └── import_errors.csv
│   │   └── clear_bias/
│   │       ├── raw/
│   │       └── processed/
│   │           └── imports/
│   ├── database/
│   │   └── clear_bias.db
│   └── cache/
│       └── document_text/
│           └── <document_checksum>.json
│
├── prompts/
│   └── taneri_original_v1/
│       ├── 01_article_intake.txt
│       ├── 02_role_and_outcome.txt
│       ├── 03_domain_1.txt
│       ├── 04_domain_2.txt
│       ├── 05_domain_3.txt
│       ├── 06_domain_4.txt
│       ├── 07_domain_5.txt
│       ├── 08_overall.txt
│       ├── 09_final_recheck.txt
│       └── prompt_manifest.json
│
├── configs/
│   └── pipelines/
│       └── baseline_taneri_gpt4o_v1.yaml
│
├── runs/
├── .env
└── .env.example
```

Trial PDFs are not stored in the repository. They stay in the local RCT collection, which is used as the configured external document root.

---

## 4. Environment paths

Local paths are configured through environment variables.

```text
CLEAR_BIAS_DOCUMENT_ROOT=C:\path\to\RCT collection
CLEAR_BIAS_DATABASE_PATH=data\database\clear_bias.db
CLEAR_BIAS_CACHE_ROOT=data\cache
```

Rules:

- `.env` is local and is not committed;
- `.env.example` contains variable names but no private paths and no API keys;
- `Document` records store paths relative to `CLEAR_BIAS_DOCUMENT_ROOT`, never machine-specific absolute paths.

Example:

```text
Document.relative_path = Win/Costa 2003.pdf
```

---

## 5. SQLite database

The canonical database file is:

```text
data/database/clear_bias.db
```

It stores the entities defined in `data_model.md`:

```text
Review
Trial
ReviewTrial
AssessmentTarget
AssessmentCase
Document
CaseDocument
HumanGoldAssessment
ExperimentConfiguration
AIAssessmentRun
PromptStepResult
AIResult
```

### 5.1 Canonical-data rule

When information exists both in a source file and in SQLite:

- the source file stays the preserved raw source;
- the normalized value in SQLite is the value used by the application;
- the import provenance files explain how the raw value became the normalized value.

---

## 6. Dataset source and import storage

### 6.1 Raw datasets

Raw source files are copied into the `raw/` directory of their dataset and are never edited in place.

For the Taneri dataset:

```text
data/datasets/taneri/raw/ChatGPT.xlsx
```

### 6.2 Import source hierarchy

The Taneri workbook contains eight Review-specific sheets and one `TOTAL` sheet. They are not interchangeable.

```text
Review-specific sheet
→ study_label_in_review
→ outcome
→ HumanGoldAssessment
→ Review context and row order

TOTAL sheet
→ cross-check of the final case count
→ canonical_label enrichment
```

The `TOTAL` sheet is not the source of outcomes, human judgments, or review-specific study labels.

Four study labels in the `Ernst` sheet have no year: `Cheng`, `Choi`, `Ebersbach`, `Feng`. The `TOTAL` sheet gives the fuller labels `Cheng 2017`, `Choi 2013`, `Ebersbach 2010`, `Feng 2019`. Both values are kept:

```text
ReviewTrial.study_label_in_review = Cheng
Trial.canonical_label             = Cheng 2017
```

The link between a Review-sheet label and a `TOTAL` label must be explicit and recorded in the import provenance. General fuzzy matching is not used.

### 6.3 Outcome source

The selected outcome is read from column 17 of each Review-specific sheet. Two layouts occur:

```text
Block layout (most sheets)
row 2 → OUTCOME: All-cause mortality
row 3 → Costa 2003
row 4 → Daher 2000
row 6 → OUTCOME: Serious adverse event ...
row 7 → Suputtamongkol 2004

Per-row layout (Rasoul sheet)
row 3 → Allen 2010     | Net weight loss (kilograms)
row 5 → Llorens 2014   | Acute kidney injury (adverse event)
```

In the block layout, an `OUTCOME:` marker applies to every study row below it until the next marker. In the per-row layout, the block marker is empty and each row carries its own outcome.

The importer must support both layouts. Every study row in the workbook has an outcome. A row without a resolvable outcome is an import error and is not guessed.

The complete source outcome string is preserved in `AssessmentTarget.outcome` without splitting.

### 6.4 Study cohort

The Review-specific sheets contain 86 study rows. Two of them are marked `NO FULL TEXT!` in column 15:

```text
Win / Edwards 1988
Win / Fairburn 1956
```

These two rows are excluded from the runnable baseline cohort, which leaves 84 cases. This matches the 84 rows of the `TOTAL` sheet and the count reported by Taneri (2025).

The `TOTAL` sheet is used to confirm this count. It is not used to select the rows.

### 6.5 Processed import records

Each import run creates one folder:

```text
data/datasets/taneri/processed/imports/<import_id>/
```

**`import_manifest.json`** records import-level information:

```text
import_id
dataset_name
source_file
source_file_checksum
importer_version
started_at
completed_at
status
row_counts
```

**`import_provenance.jsonl`** records one line per imported field:

```text
target_entity
target_id
target_field
source_file
source_sheet
source_row
source_column
raw_value
normalized_value
transformation
```

Example line:

```json
{
  "target_entity": "HumanGoldAssessment",
  "target_id": "hga_001",
  "target_field": "d1",
  "source_file": "ChatGPT.xlsx",
  "source_sheet": "Win",
  "source_row": 3,
  "source_column": "Chat GPT",
  "raw_value": "Some concerns",
  "normalized_value": "some_concerns",
  "transformation": "trim_and_label_normalization"
}
```

`source_row` is the 1-based Excel row number.

**`import_errors.csv`** records rows that could not be imported unambiguously. Import errors are reported, not guessed.

These three files are audit artifacts. They are written once and are not queried by the application. The database remains the source of truth for operational data.

---

## 7. Document storage

### 7.1 Document root

The local RCT collection is the v0.1 document root. Files are not moved or renamed.

```text
RCT collection/
└── Win/
    ├── Costa 2003.pdf
    ├── Daher 2000.pdf
    └── Suputtamongkol 2004.pdf
```

Only PDFs are registered as `Document` records.

### 7.2 Document record

For `Costa 2003.pdf` the database stores:

```text
document_id
trial_id
document_type      = main_report
relative_path      = Win/Costa 2003.pdf
checksum           = <SHA-256>
availability_status = available
```

### 7.3 Checksum policy

SHA-256 is calculated when a Document is registered.

Before a Run starts, the system:

1. resolves the file from the document root and `relative_path`;
2. verifies that the file exists;
3. calculates its current SHA-256 checksum;
4. compares it with `Document.checksum`;
5. confirms that the Document belongs to the same Trial as the AssessmentCase.

If the current checksum differs from the registered checksum, the Run does not start until the Document record is reviewed and refreshed.

---

## 8. Extracted-text cache

Full-text extraction output is stored as rebuildable cache:

```text
data/cache/document_text/<document_checksum>.json
```

Each cache file records the checksum, the extractor name and version, the extraction time, the page count, and the text of each page.

Rules:

- the cache is keyed by checksum, not by filename;
- a changed PDF produces a different cache key;
- deleting the cache does not delete canonical data;
- the cache can always be rebuilt from the PDF.

---

## 9. Prompt and configuration storage

### 9.1 Prompt templates

The nine original Taneri prompts are stored as separate text files inside one versioned directory:

```text
prompts/taneri_original_v1/
```

`prompt_manifest.json` records:

```text
prompt_version
ordered_files
file_checksums
created_at
notes
```

After the first Run references a prompt version, its files are immutable. The system verifies the file checksums against the manifest before each Run. A mismatch stops the Run.

Any change to prompt content requires a new directory, for example `prompts/taneri_original_v2/`.

### 9.2 Pipeline configuration

The human-readable configuration file is stored under:

```text
configs/pipelines/baseline_taneri_gpt4o_v1.yaml
```

It is imported into `ExperimentConfiguration`. After its first linked `AIAssessmentRun`, the Configuration is immutable. A settings change creates a new Configuration version.

---

## 10. Run and trace storage

### 10.1 Canonical run storage

All run data is stored in SQLite. `AIAssessmentRun` stores:

```text
run_id
assessment_case_id
configuration_id
document_id
document_checksum
status
started_at
completed_at
error_message
```

Dataset context is resolved through `AssessmentCase`. Model, parameters, and prompt version are resolved through the immutable `ExperimentConfiguration`.

### 10.2 PromptStepResult

Each prompt step is written to SQLite immediately after that step finishes. Writing each step at once prevents completed responses from being lost when a later prompt fails.

A completed Taneri Run produces nine `PromptStepResult` records.

`step_number` is a positive integer. The rule that a Taneri Run has exactly nine steps belongs to the Taneri method validation, not to the general table.

### 10.3 AIResult

A Run has zero or one `AIResult`.

```text
AIAssessmentRun 1 ── 0..1 AIResult
```

Rules:

- no `AIResult` exists before the Prompt 9 response returns;
- Prompt 9 is the only source of the structured `AIResult`;
- responses from Prompts 3 to 8 stay in `PromptStepResult.raw_response`;
- an unparseable Prompt 9 response still creates one `AIResult` with `parse_status = failed`;
- `unique(run_id)` prevents more than one `AIResult` per Run.

### 10.4 The `runs/` directory

`runs/` is reserved for explicit exports and debug bundles. It is not the canonical store and does not need to be written during the first implementation.

---

## 11. HumanGold isolation

`HumanGoldAssessment` is stored in SQLite and linked to `assessment_case_id`.

Rules:

- one AssessmentCase has zero or one `HumanGoldAssessment`;
- `unique(assessment_case_id)` is enforced;
- only the Evaluation module reads it;
- the Loader, Prompt Builder, Conversation Runner, and Model Client never receive its fields.

---

## 12. Pilot case storage

The first pilot case is:

```text
Review        Win
Study label   Costa 2003
Outcome       All-cause mortality
Document      Win/Costa 2003.pdf
Document type main_report
```

The PDF is the randomized trial report *Penicillin at the Late Stage of Leptospirosis: A Randomized Controlled Trial*.

The import creates:

```text
Review
Trial
ReviewTrial
AssessmentTarget
AssessmentCase
Document
CaseDocument
HumanGoldAssessment
```

The execution creates:

```text
ExperimentConfiguration
AIAssessmentRun
PromptStepResult × 9, when completed
AIResult × 0..1
```

---

## 13. Required v0.1 validation

Before the first model call, the system verifies:

```text
AssessmentCase exists
ExperimentConfiguration exists and is valid
Document exists on disk
Document belongs to the Case's Trial
Document checksum matches the registered checksum
selected outcome exists
prompt version contains all nine ordered prompt files
prompt file checksums match the prompt manifest
HumanGold is not part of the model input
```

After execution, the system verifies:

```text
step numbers are unique within a Run
a completed Taneri Run has nine PromptStepResult records
a Prompt 9 response produces exactly one AIResult, success or failed
a Run never has more than one AIResult
```

---

## 14. v0.1 implementation order

1. Create the storage directories and `.env.example`.
2. Create `clear_bias.db` and the initial SQLite schema.
3. Import the Win / Costa 2003 pilot case and its HumanGoldAssessment.
4. Register `Win/Costa 2003.pdf` and calculate its checksum.
5. Extract and cache its full text.
6. Register the immutable Taneri prompt version and the ExperimentConfiguration.
7. Create one AIAssessmentRun.
8. Execute the nine prompt steps and save each `PromptStepResult`.
9. Parse the Prompt 9 response into one `AIResult`.
10. Compare the `AIResult` with the `HumanGoldAssessment`.

The first storage implementation is complete when this single pilot path works end to end.
