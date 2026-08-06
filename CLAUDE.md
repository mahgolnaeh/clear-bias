# Clear-BIAS — working agreement

Clear-BIAS runs a RoB 2 assessment of one randomized trial result with an LLM and keeps a full audit trail. The first method implemented is the Taneri (2025) baseline.

## Read before writing code

These four documents are the source of truth. Read them at the start of a session:

```text
docs/data_model.md              entities, fields, constraints
docs/baseline_specification.md  the Taneri method
docs/storage_design.md          where every file and record lives
docs/implementation_plan.md     build order, per-stage acceptance
```

If the code and a document disagree, the document wins. If a document is wrong, say so and stop. Do not silently change a document to match code.

## How to work

- Build one stage at a time, in the order given in the implementation plan. Do not start the next stage.
- Before finishing a stage, show that every line of its acceptance block is true.
- Prefer plan mode. Describe the change before making it.
- Ask before adding any dependency that is not already listed in the implementation plan.

## Architecture that is not negotiable

These boundaries exist so that models, prompts, and document-input strategies can be swapped and compared. That comparison is the point of the project. Do not merge them to save lines.

```text
Prompt Builder      builds prompt text, never calls the model
Conversation Runner sends requests and keeps history, never edits prompt text
Model Client        talks to the provider, knows nothing about RoB 2
Parser              reads model output, never calls the model
Evaluation          reads stored results, never part of the pipeline
GUI                 calls functions and displays, holds no logic
```

Model name, parameters, prompt version, and document-input strategy belong in `ExperimentConfiguration`, never hard-coded.

## Simplicity, everywhere else

- Do not write it if nothing needs it yet. No fields, tables, options, or abstractions for a future that has not arrived.
- Standard library first. `sqlite3`, no ORM.
- One clear function beats a class hierarchy.
- Write the same logic once. Evaluation metrics are shared by Stage 3 and Stage 6.

Simplicity never removes input validation, error handling, or anything that protects stored data.

## Project rules

- `HumanGoldAssessment` values must never reach a prompt, a message, or the model context.
- Raw source files are never edited. Cleaning happens once and is documented beside the cleaned file.
- An `ExperimentConfiguration` and its prompt version are immutable once a run has used them.
- A failed or ambiguous parse is recorded as such. Never guess a judgment.
- Store raw model responses exactly as received, including on failure.
- Never commit the API key, trial PDFs, or the raw Taneri workbook.

## Writing

- All files, code, comments, and commit messages in English.
- Documents state what the system does. They do not record rejected options or past discussion.
- Short sentences. No decorative language.

## Verifying

```bash
python scripts/smoke_test.py         # Stage 1
python scripts/import_taneri.py      # Stage 2
python scripts/historical_metrics.py # Stage 3
python scripts/run_case.py           # Stage 4
pytest                               # tests in implementation_plan.md section 11
```

Run `/code-review` after each stage.
