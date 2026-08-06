# Taneri Baseline Method Specification

## 1. Document purpose

This document specifies how the Taneri (2025) RoB 2 method is implemented as the first Clear-BIAS baseline.

It defines:

- the method being implemented;
- the required inputs;
- the prompt sequence and execution policy;
- the pipeline components;
- the required outputs;
- the implementation assumptions;
- the reproduction constraints;
- the evaluation boundary;
- the minimum acceptance criteria.

This document does not define the final Clear-BIAS assessment method. It also does not evaluate or critique the methodological quality of the Taneri approach. Method comparison and discussion are performed after the baseline has been implemented and evaluated.

---

## 2. Baseline objective

The objective is to implement a faithful, reproduction-oriented version of the method used by Taneri (2025).

For each assessment case, the baseline:

1. provides the published trial report to an LLM;
2. supplies the selected outcome;
3. executes the nine published Taneri prompts sequentially;
4. obtains model-generated RoB 2 judgments;
5. stores the complete execution trace;
6. compares the AI judgments with the corresponding human Cochrane judgments.

The baseline is a reference method. Later models, prompts, evidence-selection methods, and judgment strategies will be compared against it.

---

## 3. Scope

### Included in the baseline

- published main trial report;
- selected assessment outcome;
- the nine original Taneri prompts;
- one sequential conversation per assessment case;
- model-generated D1–D5 judgments;
- model-generated overall RoB 2 judgment;
- raw prompt-level responses;
- comparison with human Cochrane judgments;
- execution on the Taneri dataset;
- subsequent execution of the same method on the Clear-BIAS dataset.

### Not included in the baseline

- evidence retrieval;
- document chunk retrieval;
- reranking;
- separate protocol files;
- separate registry records;
- supplementary documents;
- related trial publications;
- deterministic RoB 2 decision algorithms;
- reviewer-facing interaction;
- prompt optimization;
- comparison of several models in the first implementation.

These exclusions define the baseline boundary. They are not presented here as criticisms of the Taneri method.

---

## 4. Units of data and execution

The baseline operates on one `AssessmentCase` at a time.

For this baseline, one case contains:

- one Review context;
- one Trial;
- one selected outcome;
- one linked published main report.

The human Cochrane judgments belong to the same case but are stored separately and are never included in the LLM input.

One case produces one `AIAssessmentRun`. A Run that completes Prompt 9 produces one `AIResult` containing the final judgments. A Run that fails or is cancelled before Prompt 9 completes produces no `AIResult`; its failure is recorded in the Run's status.

```text
AssessmentCase
    ↓
one stateful conversation
    ↓
nine sequential prompt steps
    ↓
one AIResult (only when Prompt 9 completes)
```

---

## 5. Input datasets

### 5.1 Taneri dataset

The Taneri importer reads Trial/study label, selected outcome, and human Cochrane judgments from the Taneri workbook.

### 5.2 Clear-BIAS dataset

The Clear-BIAS dataset contains human RoB 2 judgments collected from 14 Cochrane reviews and 55 assessment cases.

The same implemented Taneri method will later be executed on this dataset without changing the prompt sequence or pipeline logic.

---

## 6. Data import rules

The original source values must always be preserved.

The importer creates normalized internal labels using the ordered category set:

```text
Low
Some concerns
High
```

Required normalization includes:

```text
"Some concern" → "Some concerns"
leading/trailing whitespace → removed
```

Based on the verified project data audit, `HumanGoldAssessment` values are read from the raw `Chat GPT` judgment columns.

The workbook column labels are swapped. The column headed `Chat GPT` holds the human Cochrane judgment. The column headed `Article` holds the ChatGPT judgment.

This was verified by rebuilding Table 1 of Taneri (2025) from the workbook under both readings. Only the swapped reading reproduces Table 1, with no differing cells for Domains 1 to 4. Reading the labels literally produces the transpose of Table 1.

Weighted kappa is symmetric, so this error stays invisible when only kappa is reported. Sensitivity, specificity, positive predictive value, and negative predictive value are asymmetric. Reading the labels literally would produce silently incorrect values for those metrics.

The importer must preserve:

- original sheet name;
- original row identifier;
- original column name;
- original cell value;
- normalized value;
- applied transformation.

---

## 7. Assessment inputs

Each baseline execution requires:

```text
assessment_case_id
review_id
trial_id
selected_outcome
main_report_document
prompt_version
model_configuration
```

Human judgments are evaluation data and must not be accessible to the assessment pipeline.

The selected outcome is case-specific. The implementation must not assume that every Trial in the same Review always uses an identical outcome string.

---

## 8. Prompt sequence

The baseline uses the nine prompts supplied with the Taneri study.

**Prompt 1 — Article intake**

The model is instructed to read the attached or supplied trial report without summarizing it.

**Prompt 2 — Role, assessment target, and output format**

The model is instructed to:

- act as an expert systematic reviewer;
- use RoB 2;
- assess one specified outcome;
- rely only on the trial report;
- avoid unsupported speculation;
- answer signalling questions;
- provide reasons for its answers.

The selected outcome is inserted into this prompt.

**Prompt 3 — Domain 1**

The model answers the Domain 1 signalling questions and produces a Domain 1 judgment.

**Prompt 4 — Domain 2**

The full original Domain 2 prompt is supplied.

It contains both:

- effect of assignment to intervention;
- effect of adhering to intervention.

The model is instructed to select the relevant effect of interest and apply the corresponding branch.

**Prompt 5 — Domain 3**

The model answers the Domain 3 signalling questions and produces a Domain 3 judgment.

**Prompt 6 — Domain 4**

The model answers the Domain 4 signalling questions and produces a Domain 4 judgment.

**Prompt 7 — Domain 5**

The model answers the Domain 5 signalling questions and produces a Domain 5 judgment.

**Prompt 8 — Overall assessment**

The model produces:

- predicted direction of bias;
- overall RoB 2 judgment.

**Prompt 9 — Final re-evaluation**

The model is instructed to re-evaluate its previous decisions and produce a final table.

The original prompt texts are stored unchanged and versioned separately from the implementation code.

---

## 9. Execution policy

### 9.1 Conversation structure

The baseline uses:

```text
one AssessmentCase
→ one stateful conversation
→ nine sequential model requests
```

Each new request includes the conversation history required for the model to use the article and its previous assessments.

The nine prompts must not be executed as unrelated independent requests.

### 9.2 Document evidence

The published main trial report is the only active evidence document.

No separate protocol, registry, supplementary file, related publication, or Cochrane Review PDF is provided to the model.

Information mentioned inside the trial report, such as a registration number or reference to a protocol, remains part of the report and may be used by the model.

### 9.3 Human-label isolation

The following information must not enter the prompt or conversation context:

- human D1–D5 judgments;
- human overall judgment;
- evaluation results.

### 9.4 Judgment policy

The model directly generates the domain and overall judgments.

No deterministic RoB 2 algorithm is applied after the signalling-question answers.

```text
model response
→ parsed model judgment
→ stored AIResult
```

### 9.5 Authoritative output

The implementation treats the final table from Prompt 9 as the authoritative result and stores it as the run's `AIResult`.

Earlier judgments produced during Prompts 3–8 are preserved only in the raw responses stored in `PromptStepResult` records. They are not stored as separate structured `AIResult` records.

```text
Prompts 3–8 → raw responses in PromptStepResult
Prompt 9    → final judgments in AIResult (when Prompt 9 completes)
```

This is a documented and revisable implementation assumption.

### 9.6 Domain 2 policy

The implementation sends the complete original Prompt 4, including both Domain 2 branches.

The system does not choose a branch before the model request.

Where possible, the parser records:

```text
selected_effect_of_interest
```

Valid values are:

```text
assignment
adhering
unknown
```

When the model does not state the choice clearly, the stored value is `unknown`.

The system must not infer the choice silently.

---

## 10. Pipeline components

| Slot | Component | Responsibility |
| --- | --- | --- |
| Document Loader | `FullTextLoader` | Resolves the linked main report and prepares the full-document input. |
| Retriever | none | No evidence retrieval is used. |
| Reranker | none | No reranking is used. |
| Prompt Builder | `TaneriSequentialPromptBuilder` | Loads the nine original prompts, inserts case-specific variables, and creates the ordered prompt sequence. |
| Conversation Runner | `StatefulConversationRunner` | Executes all nine prompt steps while preserving conversation history. |
| Model Client | registered model client | Sends each prompt request to the configured LLM and records model metadata. |
| Parser | `TaneriResponseParser` | Preserves raw responses and extracts required RoB 2 judgments. |
| Judgment Builder | `PassthroughJudgment` | Accepts the model-generated judgments without applying a separate decision algorithm. |
| Trace Store | run trace component | Stores prompt inputs, model responses, parser outputs, errors, and configuration. |

The Prompt Builder defines what should be sent.

The Conversation Runner controls when and in what context each prompt is sent.

These responsibilities must remain separate.

---

## 11. Minimum parser requirements

For the first implementation, the parser must extract:

```text
D1
D2
D3
D4
D5
Overall
```

Valid domain and overall values are:

```text
Low
Some concerns
High
```

The parser should also extract the following where clearly available:

```text
direction_of_bias
selected_effect_of_interest
signalling_question_answers
rationales
```

However, successful structured extraction of every signalling answer and rationale is not required for the first baseline version.

Every raw response must be stored even when parsing fails.

A parsing failure must produce an explicit status such as:

```text
parse_status: failed
```

It must not be converted silently into a risk-of-bias label.

---

## 12. Required outputs

**Run metadata**

The following fields are stored directly on `AIAssessmentRun`:

- `run_id`;
- `assessment_case_id`;
- `configuration_id`;
- `document_id`;
- `document_checksum`;
- `status`;
- `started_at`;
- `completed_at`;
- `error_message`.

The following information is not duplicated on the Run because it is reachable through linked immutable records:

- dataset — via `AssessmentCase.source_dataset`;
- model provider, model name, model parameters, and prompt version — via the referenced `ExperimentConfiguration.configuration_json`.

Because `ExperimentConfiguration` and its referenced prompt templates are immutable after the first Run, this information can be reconstructed exactly from `configuration_id` alone.

**Prompt-level trace**

For each executed step, one `PromptStepResult` record with:

- prompt number;
- rendered prompt;
- model response;
- timestamp;
- error status;
- token or usage metadata when available.

A fully completed Taneri Run produces nine `PromptStepResult` records. Runs that fail earlier produce fewer.

**Parsed assessment**

When Prompt 9 completes, the Run produces exactly one `AIResult` containing the final judgments extracted from Prompt 9:

- D1–D5 judgments from Prompt 9;
- overall judgment from Prompt 9;
- direction of bias, where available;
- `selected_effect_of_interest`, where available;
- `parse_status`.

When Prompt 9 does not complete, no `AIResult` is produced. The Run's failure is recorded in `status` and `error_message`.

Provisional judgments produced during Prompts 3–8 are preserved only in the raw `PromptStepResult` responses; they are not stored as separate structured records.

The raw outputs remain the authoritative record of what the model returned. Parsed fields are structured interpretations of those outputs.

---

## 13. Configuration example

```yaml
name: baseline_taneri_gpt4o
method: taneri_2025
dataset: taneri
document:
  type: main_report
  evidence_mode: full_document
conversation:
  mode: stateful_sequential
  prompt_sequence: taneri_original_v1
  authoritative_output_step: prompt_9
model:
  plugin: OpenAIModel
  params:
    name: gpt-4o
parser:
  plugin: TaneriResponseParser
  params:
    required_outputs:
      - d1
      - d2
      - d3
      - d4
      - d5
      - overall
judgment_builder:
  plugin: PassthroughJudgment
trace:
  preserve_raw_prompts: true
  preserve_raw_responses: true
```

The original paper does not report all generation parameters. Values such as temperature must not be presented as part of the Taneri method unless they are independently confirmed.

Any implementation-selected parameter is recorded explicitly in the run configuration.

---

## 14. Reproduction assumptions

The available paper, prompt file, and workbook do not document every operational detail.

The initial implementation therefore uses the following assumptions:

1. Each Trial was assessed in a separate ChatGPT conversation.
2. The nine prompts were sent sequentially within that conversation.
3. The complete Prompt 4, including both Domain 2 branches, was supplied.
4. The model selected the relevant Domain 2 effect of interest.
5. Prompt 9 provided the final judgments recorded for the assessment.
6. The published trial report was supplied through direct file attachment in the original interaction.
7. When equivalent API file attachment is unavailable, extracted full text is used as a documented technical approximation.

These assumptions are stored in the specification and in the run configuration.

If clarification later shows that an assumption is incorrect, the corresponding configuration or component is revised without changing unrelated parts of the pipeline.

---

## 15. Reproduction constraints

The available materials support a faithful implementation of the method but not an exact reconstruction of the original Taneri sessions.

Current constraints are:

- the exact model snapshot used by Taneri is unavailable;
- complete generation parameters are not reported;
- original prompt-level responses are unavailable;
- direct PDF attachment may not be technically identical to API full-text input.

These constraints must be reported with the results. They do not block implementation.

---

## 16. Evaluation boundary

Evaluation is separate from the assessment pipeline.

```text
Taneri assessment pipeline
→ produces AIResult
Evaluation module
→ compares AIResult with HumanGoldAssessment
```

Human judgments are never used to generate the AI result.

Evaluation is implemented after the single-case pipeline and small pilot are working.

**Primary evaluation outputs**

For D1–D5 and overall judgment:

- quadratic weighted Cohen's kappa;
- accuracy;
- 3 × 3 confusion matrix;
- one-vs-rest sensitivity;
- one-vs-rest specificity;
- positive predictive value;
- negative predictive value.

Human Cochrane judgments are treated as the reference labels, and AI judgments are treated as predictions.

**Metric verification**

Metric calculations and label handling are verified using small, controlled fixtures with independently known expected results.

---

## 17. Implementation stages

### Stage 1 — Prepare one complete case

Prepare one Taneri `AssessmentCase` containing:

- selected outcome;
- linked main trial report;
- prompt version;
- isolated human judgments.

Acceptance criterion: the case can be loaded unambiguously, and human judgments are unavailable to the model pipeline.

### Stage 2 — Execute one complete Taneri run

Implement the minimum end-to-end path:

```text
load report
→ create conversation
→ execute Prompts 1–9
→ preserve all raw responses
```

Acceptance criteria:

- all nine prompts execute in order;
- conversation history is preserved;
- raw outputs are stored;
- no human labels enter the model context;
- failures are recorded explicitly.

### Stage 3 — Pilot on 3–5 cases

Run the pipeline on a small set of cases and implement minimum structured parsing.

Acceptance criteria:

- D1–D5 and Overall can be extracted from the Prompt 9 output when present;
- invalid or ambiguous outputs produce explicit parse failures;
- one failed case does not invalidate other runs;
- the resulting `AIResult` contains the final judgments from Prompt 9 when Prompt 9 completes.

### Stage 4 — Implement Evaluation

Implement the Evaluation module and verify its calculations with small controlled fixtures. Apply it to the pilot runs.

Acceptance criteria:

- human and AI label orientation is explicit;
- metric calculations are verified against known expected values;
- pilot runs can be evaluated against human judgments.

### Stage 5 — Run on the available Taneri cases

Run the baseline on every Taneri case with an available trial report.

Report:

- number of eligible cases;
- number with available documents;
- completed runs;
- failed runs;
- parse failures;
- excluded cases;
- per-domain and overall metrics.

### Stage 6 — Run on the Clear-BIAS dataset

Apply the same baseline method to Clear-BIAS cases with available trial reports.

The following remain unchanged:

- prompt sequence;
- conversation policy;
- parser;
- judgment policy;
- model configuration.

Only the dataset and case inputs change.

---

## 18. Acceptance definition for the baseline

The first Taneri baseline implementation is complete when:

1. one `AssessmentCase` can be executed through all nine prompts;
2. the conversation context is preserved;
3. all executed prompt-level inputs and outputs are stored in `PromptStepResult` records;
4. when Prompt 9 completes, D1–D5 and Overall are extracted into a single `AIResult`, with explicit parse failures recorded in `parse_status`; when a Run fails before Prompt 9, no `AIResult` is produced and the failure is recorded in the Run's `status` and `error_message`;
5. no human judgments enter the model context;
6. the same configuration can run on multiple cases;
7. generated results can be compared with human judgments through the separate Evaluation module;
8. assumptions and deviations from the documented method are recorded.

Acceptance requires the documented Taneri method to be implemented correctly and traceably.
