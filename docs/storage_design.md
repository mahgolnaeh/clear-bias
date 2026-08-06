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
8. Dataset cleaning happens once, before import, and is documented next to the cleaned file.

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
│   │   │       ├── taneri_cases.csv
│   │   │       └── cleaning_notes.md
│   │   └── clear_bias/
│   │       ├── raw/
│   │       └── processed/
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

When information exists both in a dataset file and in SQLite:

- the raw source file stays the preserved origin;
- the value in SQLite is the value used by the application;
- the cleaning notes beside the processed file explain how the raw value became the imported value.

---

## 6. Dataset storage

### 6.1 Raw and processed dataset files

Each dataset has two directories.

```text
raw/        the original source file, kept unchanged
processed/  the prepared file the system reads, plus its cleaning notes
```

For the Taneri dataset:

```text
data/datasets/taneri/raw/ChatGPT.xlsx
data/datasets/taneri/processed/taneri_cases.csv
data/datasets/taneri/processed/cleaning_notes.md
```

The raw file is never edited. Preparation happens once, outside the running system, and produces the processed file. `cleaning_notes.md` records where each column came from and what was changed.

### 6.2 Dataset input format

The system reads datasets as CSV. One row is one assessment case.

Each dataset provides the fields that the entities in `data_model.md` require for its cases, and enough source references to trace a row back to its origin. For the Taneri dataset those references are `review_sheet` and `source_row`.

Judgment values in a processed file are:

```text
low
some_concerns
high
```

Columns that a dataset carries but the system does not use are ignored rather than removed.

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

`runs/` holds explicit exports and debug bundles. The canonical run record stays in SQLite.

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
