# Clear-BIAS Data Model v0.1

## 1. Purpose

This document defines the first general data model for Clear-BIAS.

The model is not specific to the Taneri baseline. Taneri is the first method implemented on top of it. The same entities must also support the Clear-BIAS dataset, later assessment methods, repeated experiments, and the future reviewer-facing application.

This is a logical data-model specification. It defines the entities, fields, relationships, and main constraints needed before the first implementation. It is not yet a final SQL schema.

---

## 2. Core design rule

RoB 2 is result-specific. The unit of work is therefore:

```text
one Review
+ one Trial included in that Review
+ one specific Result / AssessmentTarget
= one AssessmentCase
```

The model must support all of the following:

- one Review containing several Trials;
- one Review containing several outcomes or result targets;
- one Trial being assessed for several targets within the same Review;
- one Trial appearing in more than one Review;
- several AI methods or models being run on the same AssessmentCase.

The Taneri workbook showed why this matters: a single Review can contain assessment rows for different outcomes, and the selected outcome must therefore be stored at case level rather than assumed to be one fixed value for the whole Review.

---

## 3. Conceptual model

```text
Review
  └── ReviewTrial ───────── Trial
          │                    └── Document
          │
          └── AssessmentTarget
                    │
                    └── AssessmentCase
                           ├── CaseDocument
                           ├── HumanGoldAssessment
                           ├── ReviewerAssessment   [later]
                           └── AIAssessmentRun
                                  ├── PromptStepResult
                                  ├── AIResult
                                  └── EvidenceItem [later]

ExperimentConfiguration ────────┘
```

The central relation is:

```text
ReviewTrial + AssessmentTarget = AssessmentCase
```

In v0.1, an `AssessmentTarget` belongs to one `ReviewTrial`. This keeps the model simple and allows the exact intervention, comparison, outcome, measurement, and time point to differ between Trials in the same Review.

---

## 4. Core domain entities

### 4.1 Review

Represents one systematic-review workspace.

| Field | Required | Meaning |
| --- | --- | --- |
| `review_id` | yes | Internal identifier. |
| `external_id` | no | Source identifier such as a Cochrane CD number. |
| `title` | yes | Review title. |
| `year` | no | Publication year. |
| `doi` | no | Review DOI. |
| `research_question` | no | Review question in free text. |
| `population` | no | Population or review-level context. |
| `intervention_context` | no | Review-level intervention context or list. |
| `comparison_context` | no | Review-level comparison context or list. |
| `outcomes_of_interest` | no | Review-level outcome list or summary. Exact assessed results remain in `AssessmentTarget`. |
| `source` | no | Source such as `cochrane`, `taneri`, or reviewer-created. |
| `notes` | no | Additional context or uncertainties. |

A Review may contain many `ReviewTrial` records.

A Review does **not** have one mandatory global outcome. Different Trials in the Review may be assessed for different targets.

---

### 4.2 Trial

Represents the underlying randomized trial independently of any Review or publication.

| Field | Required | Meaning |
| --- | --- | --- |
| `trial_id` | yes | Internal identifier. |
| `canonical_label` | yes | Preferred internal Trial label. |
| `title` | no | Trial or main-publication title. |
| `publication_year` | no | Main publication year. |
| `registry_id` | no | Trial-registration identifier when known. |
| `notes` | no | Mapping or identification notes. |

A Trial may:

- appear in several Reviews;
- have several Documents;
- have different study labels in different Reviews.

---

### 4.3 ReviewTrial

Represents the inclusion of one Trial in one Review.

| Field | Required | Meaning |
| --- | --- | --- |
| `review_trial_id` | yes | Internal identifier. |
| `review_id` | yes | Foreign key to `Review`. |
| `trial_id` | yes | Foreign key to `Trial`. |
| `study_label_in_review` | yes | Label used by the Review, for example `Fisher 2019a`. |
| `mapping_status` | yes | `confirmed`, `probable`, or `uncertain`. |
| `notes` | no | Review-specific mapping notes. |

### Constraint

```text
unique(review_id, trial_id)
```

The same Trial can occur in another Review through a different `ReviewTrial` record.

---

### 4.4 AssessmentTarget

Defines the exact result for which RoB 2 is assessed.

| Field | Required in v0.1 | Meaning |
| --- | --- | --- |
| `assessment_target_id` | yes | Internal identifier. |
| `review_trial_id` | yes | Foreign key to `ReviewTrial`. |
| `intervention` | no | Intervention relevant to this result. |
| `comparison` | no | Comparator relevant to this result. |
| `outcome` | yes | Outcome or result name. |
| `measurement` | no | Scale, definition, or measurement method. |
| `time_point` | no | Follow-up or assessment time. |
| `effect_of_interest` | no | `assignment`, `adhering`, or `unknown`. |
| `source_location` | no | Where the target was identified in the Review. |
| `notes` | no | Mapping details, subgroup, dose, or uncertainty. |

### Important rule

A Review may contain many different AssessmentTargets because each `ReviewTrial` may have one or more targets.

Example:

```text
Review A
├── Trial 1 → All-cause mortality
├── Trial 1 → Serious adverse events
├── Trial 2 → All-cause mortality
└── Trial 3 → Pain score at 14 days
```

No separate global `Outcome` table is introduced in v0.1. The exact source wording is preserved in `AssessmentTarget.outcome`. A shared outcome taxonomy can be added later only if it becomes necessary.

### Outcome preservation

For the Taneri dataset, the importer preserves the complete source outcome string in `AssessmentTarget.outcome` and does not infer `measurement` or `time_point` by splitting that string. If structured values are separately available from a source, they may be populated without altering the original `outcome`.

---

### 4.5 AssessmentCase

Represents one executable RoB 2 assessment unit.

| Field | Required | Meaning |
| --- | --- | --- |
| `assessment_case_id` | yes | Internal identifier. |
| `assessment_target_id` | yes | Foreign key to `AssessmentTarget`. |
| `status` | yes | `ready`, `incomplete`, `excluded`, or `archived`. |
| `source_dataset` | no | Dataset from which the case was imported. |
| `source_record_id` | no | Original row or case identifier. |
| `notes` | no | Case-level notes. |

### Constraint

```text
unique(assessment_target_id)
```

In v0.1, each AssessmentTarget creates one AssessmentCase. They remain separate because:

- `AssessmentTarget` describes the clinical/result target;
- `AssessmentCase` is the operational object to which documents, human judgments, AI runs, and reviewer decisions are attached.

---

### 4.6 Document

Represents one source file or record related to a Trial.

| Field | Required | Meaning |
| --- | --- | --- |
| `document_id` | yes | Internal identifier. |
| `trial_id` | yes | Foreign key to `Trial`. |
| `document_type` | yes | `main_report`, `protocol`, `registry`, `supplement`, `sap`, or `other`. |
| `title` | no | Document title. |
| `source_url` | no | Original source URL when available. |
| `relative_path` | no | File path relative to the configured document root. |
| `checksum` | no | SHA-256 file checksum. |
| `availability_status` | yes | `available`, `missing`, `restricted`, or `invalid`. |
| `notes` | no | File or linking notes. |

PDF binary content is not part of the logical database record. File-storage details are defined in `storage_design.md`.

---

### 4.7 CaseDocument

Links an AssessmentCase to the Documents available or relevant for that assessment.

| Field | Required | Meaning |
| --- | --- | --- |
| `case_document_id` | yes | Internal identifier. |
| `assessment_case_id` | yes | Foreign key to `AssessmentCase`. |
| `document_id` | yes | Foreign key to `Document`. |
| `role` | yes | `primary_evidence`, `supporting`, or `context`. |

### Constraint

```text
unique(assessment_case_id, document_id)
```

For the Taneri baseline, each ready case normally links one `main_report` as `primary_evidence`. Later methods may link protocols, registry records, or supplementary documents as well. The exact documents actually used in a particular run are recorded in the run trace or future `EvidenceItem` records, not as a permanent case-level selection.

---

## 5. Human assessment entity

### 5.1 HumanGoldAssessment

Stores the imported human reference judgment used for research evaluation.

| Field | Required | Meaning |
| --- | --- | --- |
| `human_gold_id` | yes | Internal identifier. |
| `assessment_case_id` | yes | Foreign key to `AssessmentCase`. |
| `d1` | no | Domain 1 judgment. |
| `d2` | no | Domain 2 judgment. |
| `d3` | no | Domain 3 judgment. |
| `d4` | no | Domain 4 judgment. |
| `d5` | no | Domain 5 judgment. |
| `overall` | no | Overall RoB 2 judgment. |
| `source` | yes | For example `cochrane_review`. |
| `source_location` | no | Figure, table, supplement, or analysis location. |
| `source_record_id` | no | Original dataset row identifier. |
| `notes` | no | Extraction notes or uncertainties. |

### Constraint

```text
unique(assessment_case_id)
```

Each AssessmentCase has at most one imported HumanGoldAssessment.

Allowed imported values are:

```text
low
some_concerns
high
not_reported
not_available
unclear
```

Only `low`, `some_concerns`, and `high` are valid classification labels for metric calculation. Other values must be flagged or excluded explicitly rather than silently converted.

HumanGoldAssessment is never available to the AI assessment pipeline.

---

## 6. Experiment and execution entities

### 6.1 ExperimentConfiguration

Stores a reusable method and pipeline configuration.

| Field | Required | Meaning |
| --- | --- | --- |
| `configuration_id` | yes | Internal identifier. |
| `name` | yes | Human-readable configuration name. |
| `method_id` | yes | Method identifier, for example `taneri_2025`. |
| `version` | yes | Configuration version. |
| `configuration_json` | yes | Loader, prompt, model, parser, judgment, and parameter settings. |
| `created_at` | yes | Creation timestamp. |
| `notes` | no | Assumptions or purpose. |

Plugin-specific settings remain inside `configuration_json` in v0.1. Separate tables for every plugin type are unnecessary at this stage.

### Configuration and Prompt immutability

An `ExperimentConfiguration` may be edited until it is referenced by its first `AIAssessmentRun`. After that, it is immutable.

Any change to the method, components, model, parameters, or referenced Prompt version requires a new `configuration_id` and version.

Prompt templates referenced by a Configuration must also be versioned and immutable. Changing Prompt content requires a new Prompt version.

### Constraint

```text
unique(name, version)
```

---

### 6.2 AIAssessmentRun

Represents one execution of one configuration on one AssessmentCase.

| Field | Required | Meaning |
| --- | --- | --- |
| `run_id` | yes | Internal identifier. |
| `assessment_case_id` | yes | Foreign key to `AssessmentCase`. |
| `configuration_id` | yes | Foreign key to `ExperimentConfiguration`. |
| `document_id` | yes | Foreign key to `Document`. Identifies the active input document used for this run. |
| `document_checksum` | yes | SHA-256 checksum of the document file as it was used at run time. Records the exact file content used in this run. |
| `status` | yes | `pending`, `running`, `completed`, `failed`, or `cancelled`. |
| `started_at` | no | Start timestamp. |
| `completed_at` | no | Completion timestamp. |
| `error_message` | no | Run-level error. |

One AssessmentCase may have many AIAssessmentRuns.

This allows the same case to be compared across:

- different models;
- different prompt strategies;
- different evidence-selection methods;
- repeated runs of the same configuration.

In v0.1, each `AIAssessmentRun` uses exactly one active input document. Support for multiple input documents per run is deferred; a `RunDocument` linking entity is not introduced in v0.1.

Because `configuration_id` references an immutable `ExperimentConfiguration`, model provider, model name, model parameters, and prompt version can always be reconstructed exactly from the linked configuration. They are not duplicated on the Run itself.

### Document integrity

`AIAssessmentRun.document_id` must reference a Document that belongs to the same Trial as the Run's AssessmentCase. That is, the `Document.trial_id` must equal the `trial_id` reached from `AssessmentCase → AssessmentTarget → ReviewTrial → Trial`.

This rule prevents a Run from being executed against a PDF belonging to a different Trial.

---

### 6.3 PromptStepResult

Stores one step of a multi-step LLM method.

| Field | Required | Meaning |
| --- | --- | --- |
| `prompt_step_result_id` | yes | Internal identifier. |
| `run_id` | yes | Foreign key to `AIAssessmentRun`. |
| `step_number` | yes | Ordered step number. |
| `step_name` | no | For example `domain_1` or `final_recheck`. |
| `rendered_prompt` | yes | Exact prompt sent to the model. |
| `raw_response` | no | Exact model response. |
| `status` | yes | `completed`, `failed`, or `skipped`. |
| `started_at` | no | Step start time. |
| `completed_at` | no | Step completion time. |
| `error_message` | no | Step-level error. |
| `usage_json` | no | Token or provider usage metadata. |

### Constraint

```text
unique(run_id, step_number)
```

A fully completed Taneri run produces nine `PromptStepResult` records. Runs that fail earlier produce fewer.

---

### 6.4 AIResult

Stores the structured interpretation of an AI run.

| Field | Required | Meaning |
| --- | --- | --- |
| `ai_result_id` | yes | Internal identifier. |
| `run_id` | yes | Foreign key to `AIAssessmentRun`. |
| `d1` | no | Parsed Domain 1 judgment. |
| `d2` | no | Parsed Domain 2 judgment. |
| `d3` | no | Parsed Domain 3 judgment. |
| `d4` | no | Parsed Domain 4 judgment. |
| `d5` | no | Parsed Domain 5 judgment. |
| `overall` | no | Parsed overall judgment. |
| `direction_of_bias` | no | Parsed direction of bias when available. |
| `selected_effect_of_interest` | no | `assignment`, `adhering`, or `unknown`. |
| `parse_status` | yes | `success`, `partial`, or `failed`. |
| `parser_notes` | no | Ambiguities or validation details. |

### Constraint

```text
unique(run_id)
```

### Cardinality

Each `AIAssessmentRun` produces at most one `AIResult`:

- Runs that complete Prompt 9 and produce a parsable response produce one `AIResult` with `parse_status` of `success` or `partial`.
- Runs that complete Prompt 9 but whose response cannot be parsed produce one `AIResult` with `parse_status = failed`.
- Runs that fail or are cancelled before Prompt 9 completes produce no `AIResult`. The failure is recorded in the Run's `status` and `error_message`.

For the Taneri baseline, the `AIResult` holds the final judgments extracted from Prompt 9 under the current implementation assumption. Provisional judgments produced during Prompts 3–8 are preserved only in the raw model responses stored in `PromptStepResult` and are not stored as separate structured records.

Valid AI judgment labels are only:

```text
low
some_concerns
high
```

A missing or ambiguous parse remains `NULL` with `parse_status = partial/failed`; it must not be guessed.

---

## 7. Entities defined for later phases

These entities belong to the general Clear-BIAS model but do not need full implementation for the first Taneri run.

### 7.1 EvidenceItem

Will link a Run or judgment to a specific Document location, such as a page, section, or retrieved passage.

Minimum future fields:

```text
evidence_item_id
run_id
document_id
location
text
supports_domain_or_question
```

### 7.2 ReviewerAssessment

Will store the reviewer's accepted, corrected, or final assessment separately from the AI output and imported human gold.

Minimum future fields:

```text
reviewer_assessment_id
assessment_case_id
reviewer_id
d1 ... d5
overall
status
created_at
```

These are documented now so that the v0.1 model does not block later work, but they are not required for the first baseline migration.

---

## 8. Main relationship and integrity rules

1. A `Trial` can belong to many Reviews through `ReviewTrial`.
2. A `Review` can contain many `ReviewTrial` records.
3. A `ReviewTrial` can contain many `AssessmentTarget` records.
4. Every `AssessmentTarget` belongs to exactly one `ReviewTrial`.
5. Every `AssessmentTarget` creates exactly one `AssessmentCase` in v0.1.
6. A Trial may therefore have several AssessmentCases in the same Review when several results are assessed.
7. A Trial may also have AssessmentCases in several different Reviews.
8. A `Document` belongs to a Trial and can be linked to several AssessmentCases through `CaseDocument`.
9. A case has at most one imported `HumanGoldAssessment`.
10. A case may have many `AIAssessmentRun` records.
11. Each run uses exactly one saved `ExperimentConfiguration`.
12. HumanGoldAssessment data must never enter prompts or model context.
13. Raw source files and raw model responses are preserved; normalization and parsing must remain traceable.
14. An `ExperimentConfiguration` and its referenced prompt templates are immutable after the configuration is referenced by its first `AIAssessmentRun`.
15. Each `AIAssessmentRun` produces at most one `AIResult`. Runs that fail before the final structured-output step do not produce an `AIResult`.
16. Each `AIAssessmentRun` uses exactly one active input document, recorded through its `document_id` and `document_checksum` fields.
17. `AIAssessmentRun.document_id` must reference a Document belonging to the same Trial as the Run's AssessmentCase.

---

## 9. Validation scenarios

The model is considered sufficient for implementation when it can represent these scenarios without special-case tables or duplicated systems.

### Scenario A — one Review, one target, several Trials

```text
Review A
├── Trial 1 → mortality
├── Trial 2 → mortality
└── Trial 3 → mortality
```

Result: three ReviewTrial records, three AssessmentTargets, and three AssessmentCases.

### Scenario B — one Review with several outcomes

```text
Review B
├── Trial 1 → all-cause mortality
├── Trial 1 → serious adverse events
├── Trial 2 → serious adverse events
└── Trial 3 → quality of life at 14 days
```

Result: each exact Trial–result combination has its own AssessmentTarget and AssessmentCase. No assumption is made that the whole Review has one fixed outcome.

### Scenario C — the same Trial in two Reviews

```text
Trial X
├── Review A → mortality at 30 days
└── Review B → quality of life at 6 months
```

Result: one Trial record, two ReviewTrial records, and separate AssessmentTargets and AssessmentCases.

### Scenario D — several methods on one case

```text
AssessmentCase 12
├── Taneri + GPT-4o
├── Taneri + open model
└── retrieval-based method
```

Result: one AssessmentCase and three AIAssessmentRuns with different ExperimentConfigurations.

---

## 10. First implementation subset

The first database migration should implement only the entities needed for one complete Taneri run while using the general names and relationships above:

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

The following can be added later:

```text
EvidenceItem
ReviewerAssessment
reviewer accounts
consensus workflow
outcome taxonomy
advanced document linking
```

This is not a separate Taneri data model. It is the first implemented subset of the general Clear-BIAS model.

---

## 11. Explicit non-goals for v0.1

To avoid unnecessary complexity, v0.1 does not introduce:

- a shared global Outcome ontology;
- separate tables for every model parameter or plugin parameter;
- protocol-specific or registry-specific entity types beyond `Document.document_type`;
- a full reviewer and consensus workflow;
- database storage of PDF binary content;
- automatic Trial deduplication or probabilistic entity resolution;
- a separate schema for each dataset or pipeline;
- a `RunDocument` linking entity for multiple documents per run.

Both Taneri and Clear-BIAS data are imported into the same entities.

---

## 12. Source basis

This model is consistent with:

- the Clear-BIAS README and system unit of work;
- the project proposal's goal of supporting systematic-review workflows and repeated benchmarking;
- Taneri (2025), which treats RoB 2 as outcome-level assessment and evaluates selected results from RCTs;
- the Taneri prompt sequence, which requires one selected outcome for each assessment;
- the Clear-BIAS dataset documentation, where each row represents one Review + one study label + one RoB 2 target + judgments.
