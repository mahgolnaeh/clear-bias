# Clear-BIAS

An open-source tool for AI-assisted Risk of Bias 2 (RoB 2) assessment of randomized controlled trials.

## Problem

Cochrane systematic reviews use RoB 2 to assess the risk of bias in specific results from randomized trials. Doing it by hand can take up to six hours per trial and requires two reviewers working independently. This is a bottleneck in evidence synthesis and slows down the translation of research into clinical practice.

Recent studies show that large language models (LLMs) can approximate human RoB 2 judgments, but these are proof-of-concept efforts using a closed model in a chat window. There is no reusable tool. There is no way to compare methods. There is no audit trail that a Cochrane reviewer can verify.

## What Clear-BIAS does

Clear-BIAS is a tool that takes a randomized trial in the context of a systematic review and produces a RoB 2 judgment with a rationale for each of the five domains. Every judgment is traceable back to the prompt, the model, and the evidence in the trial documents.

## Input, Process, Output

**Input**
- Assessment Case:
    - Review context
    - Trial
    - Specific Result / Assessment Target
    - Available Documents
- Method Configuration:
    - Loader
    - Evidence-selection strategy
    - Prompt strategy
    - Model
    - Parser
    - Judgment strategy
    - Parameters


**Process**
- The system assembles a pipeline from configurable plugins, runs it on one assessment case, and records every step

**Output**
- A RoB 2 judgment (Low / Some concerns / High) for the five domains and the overall risk
- A rationale for each judgment
- A full trace of the run: prompts sent, model responses received, parsing steps applied

## Unit of work

The unit of work in the system is a single assessment case:

**one Review + one Trial + one Result = one RoB 2 assessment case**

RoB 2 is result-specific. The same trial can receive different judgments for different results within the same review, and can be included in more than one review. The system models this explicitly.

Review context defines what is being assessed (research question, population, intervention arms, outcomes of interest). Trial documents provide the evidence. The system keeps the two separate: review context lives in the workspace; trial documents are the input to the model.

## Architecture

The system has six major architectural components.

```
┌─────────────────────────────────────────────────────────┐
│                         GUI                              │
│   Nav 1: Data    Nav 2: Pipeline Builder + Run           │
│   Nav 3: Results & Comparison    Nav 4: Debug & Trace    │
└─────────────────────────┬───────────────────────────────┘
                          │
┌─────────────────────────▼───────────────────────────────┐
│                    Orchestrator                          │
│    assembles pipelines, runs them, compares results      │
└───┬─────────────┬──────────────┬──────────────┬─────────┘
    │             │              │              │
┌───▼─────┐  ┌────▼────────┐  ┌──▼────────┐  ┌─▼────────┐
│ Storage │  │Plugin       │  │Evaluation │  │TraceStore│
│         │  │Registry     │  │           │  │          │
│Reviews  │  │             │  │Aggregator │  │per-step  │
│Trials   │  │Loader × N   │  │Metrics    │  │records   │
│Targets  │  │Retriever × N│  │Reporter   │  │+ config  │
│Docs     │  │Reranker × N │  │           │  │          │
│Ground   │  │Prompt × N   │  │           │  │          │
│Truth    │  │Model × N    │  │           │  │          │
│         │  │Parser × N   │  │           │  │          │
│         │  │Judgment × N │  │           │  │          │
└─────────┘  └─────────────┘  └───────────┘  └──────────┘
```

**Storage** — holds reviews, trials, review-trial links, assessment targets, documents, human judgments. Bottom layer.

**Plugin Registry** — a catalog of interchangeable components. Every stage of a pipeline (loader, retriever, reranker, prompt builder, model, parser, judgment builder) can have several plugins. New plugins can be added without touching the rest of the system.

**Pipeline** — one run of assessment for one case. Assembled by the Orchestrator from plugins.

**Evaluation** — compares pipeline outputs against human judgments; reports kappa, accuracy, sensitivity, specificity.

**TraceStore** — every step of every run, queryable. This is what makes the audit trail transparent, as required by Cochrane reviewers.

**Orchestrator + GUI** — top layer. Researcher assembles a pipeline in the GUI, launches a run, inspects the trace, compares results. The reviewer-facing interface will be a restricted version of this GUI, defined after the best method is identified.

## Data model

The system distinguishes the following entities:

**Core domain entities**

- **Review** — a systematic review workspace with a research question, population, intervention, comparisons, and outcomes of interest.
- **Trial** — a randomized controlled trial, identified independently of any single review.
- **ReviewTrial** — the inclusion of a trial in a specific review, with any review-specific labeling.
- **AssessmentTarget** — the exact result being judged: intervention, comparison, outcome, measurement, time point, effect of interest.
- **Document** — a file attached to a trial: report, protocol, registry entry, supplementary material.

A Trial can belong to more than one review. Each ReviewTrial can have several AssessmentTargets. Each AssessmentTarget, within a ReviewTrial, defines one AssessmentCase.

**Assessment and execution entities**

- **AssessmentCase** — the unit of work that connects one ReviewTrial with one AssessmentTarget.
- **HumanGoldAssessment** — the reference human RoB 2 judgments imported from a research dataset and used only for evaluation.
- **AIAssessmentRun** — one execution of a selected Method Configuration on one AssessmentCase.
- **AIResult** — the structured final result of an AIAssessmentRun. Raw prompt-level responses are stored separately in `PromptStepResult` records.
- **ReviewerAssessment** — the reviewer's accepted, corrected, or final RoB 2 assessment for an AssessmentCase.
- **EvidenceItem** — a specific piece of evidence linked to a document location and used to support an answer or judgment.
- **ExperimentConfiguration** — the saved configuration of components, models, prompts, parameters, and evidence-selection strategies used in one or more runs.


## Researcher GUI navigation

This section describes the researcher-facing GUI. The reviewer-facing interface will be defined later, after the validated assessment method and reviewer workflow are established.
Each Nav answers a specific need from the project proposal.

- **Nav 1 — Data**: create, import, browse, and manage Reviews, Trials, ReviewTrial links, AssessmentTargets, Documents, human reference judgments, and available AssessmentCases.
- **Nav 2 — Pipeline Builder + Run**: assemble a pipeline from registered components, configure its parameters, select one or more AssessmentCases, and launch a single-case or batch run.
- **Nav 3 — Results & Comparison**: inspect the outputs of completed runs and compare human reference judgments with AI results across domains, models, pipeline configurations, and datasets. The view includes domain-level and overall judgments, metrics, confusion matrices, and case-level differences.
- **Nav 4 — Debug & Trace**: inspect the complete execution trace of a run, including the selected configuration, input documents, extracted text or evidence, prompts, raw model responses, parser outputs, judgment-building steps, errors, timing, and other technical metadata.

- **Reviewer interface** — its workflow, navigation, visible information, and allowed controls will be defined after the validated assessment method is selected.


## Datasets

**Taneri (2025)** — 8 Cochrane reviews and 84 RCT-level assessment cases. The Cochrane human judgments are imported as `HumanGoldAssessment` and used to evaluate newly generated runs of the implemented Taneri method.

**Clear-BIAS Cochrane dataset** — 14 Cochrane reviews, 55 study-results, human judgments only. Reviews from December 2024 to May 2025, open access. See [`docs/data_collection.md`](docs/data_collection.md).

Both datasets are loaded into the same internal data model. Any compatible pipeline can run on either dataset without code changes, provided that the dataset contains the documents and fields required by that pipeline.

### Reviewer-created data

In the final application, reviewers can create Review workspaces, add Trials, define AssessmentTargets, and upload related Documents. These records use the same internal data model as imported research datasets but do not normally contain pre-existing HumanGoldAssessments.


## Current status

- [x] Task 1 — Human-judgment dataset built (55 rows / assessment cases from 14 reviews)
- [ ] Task 2 — Baseline: implement the Taneri method and evaluate new runs on the Taneri and Clear-BIAS datasets
- [ ] Later — additional pipelines, cross-method comparison, and a reviewer-facing application

## Repository structure

```
clear-bias/
├── src/
│   └── clear_bias/
│       ├── storage/
│       ├── pipeline/
│       ├── evaluation/
│       ├── trace/
│       ├── orchestrator/
│       ├── plugins/
│       └── gui/
├── configs/
│   ├── pipelines/
│   └── experiments/
├── prompts/
├── data/
│   ├── datasets/
│   │   ├── taneri/
│   │   │   ├── raw/
│   │   │   └── processed/
│   │   └── clear_bias/
│   │       ├── raw/
│   │       └── processed/
│   ├── documents/
│   ├── database/
│   └── cache/
├── runs/
├── tests/
├── scripts/
├── docs/
├── pyproject.toml
├── .env.example
├── .gitignore
└── README.md
```

The repository separates application code, configurations, prompt templates, persistent research data, reproducible run records, and generated cache files. Large or restricted documents may be stored outside the repository through a configurable document root.

This structure defines the intended organization of the repository. Folders are introduced incrementally when their corresponding functionality is implemented; empty or unused directories do not need to be created in advance.

## Documentation

Some documents are still being finalized and will be added as their sections are completed.

- `docs/system_scope.md` — project scope, system boundaries, and relationship between the final system and the research baseline.
- [`docs/data_collection.md`](docs/data_collection.md) — construction and documentation of the Clear-BIAS Cochrane dataset.
- [`docs/baseline_specification.md`](docs/baseline_specification.md) — Taneri baseline method, inputs, pipeline, execution, and evaluation.
- [`docs/data_model.md`](docs/data_model.md) — entities, relationships, fields, and constraints.
- [`docs/storage_design.md`](docs/storage_design.md) — datasets, trial documents, database, cache, and run-artifact storage.
- [`docs/implementation_plan.md`](docs/implementation_plan.md) — implementation stages, dependencies, tests, and acceptance criteria.

## References and source materials

- Clear-BIAS project proposal.
- Taneri (2025), *Human Versus Artificial Intelligence: Comparing Cochrane Authors' and ChatGPT's Risk of Bias Assessments*.
- Official Cochrane Risk of Bias 2 guidance and tools.
- D'Souza et al. (2025), *YESciEval*.
