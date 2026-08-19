# Current Runtime Flow

Source of truth: current `main` implementation.

## One case: start → model → stored result

```text
app/main.py
  run_selected_case(case_id)
        │
        ├─ get_config()
        ├─ get_prompt_builder()
        │
        ▼
pipeline/case_runner.py
  run_case(...)
        │
        ├─ run_preflight()
        │    ├─ load_document()
        │    └─ database.sha256_checksum()
        │
        ├─ pb.build(case_fields)
        │    └─ TaneriSequentialPromptBuilder.build()
        │
        ├─ INSERT ai_assessment_run
        │
        ├─ OpenRouterModelClient
        ├─ RetryingModelClient
        ├─ StatefulConversationRunner
        │
        ▼
pipeline/conversation.py
  StatefulConversationRunner.run(prompts, pdf)
        │
        ├─ Prompt 1 + PDF
        ├─ Prompt 2
        ├─ Prompt 3
        ├─ Prompt 4
        ├─ Prompt 5
        ├─ Prompt 6
        ├─ Prompt 7
        ├─ Prompt 8
        └─ Prompt 9
             │
             └─ each step → model_client.send(messages)
                            → INSERT prompt_step_result
        │
        ▼
case_runner._load_step_responses(run_id)
        │
        ▼
TaneriResultResolver.resolve(step_responses)
        │
        ▼
resolved
  d1
  d2
  d3
  d4
  d5
  overall
  direction_of_bias
  selected_effect_of_interest
  parse_status
  resolution_notes
  field_notes
        │
        ▼
case_runner._insert_ai_result()
        │
        ▼
ai_result
```

## Interpretation path inside `resolve()`

```text
Prompt 9
  │
  └─ parser.parse_prompt9_response()
       ├─ D1
       ├─ D2
       ├─ D3
       ├─ D4
       ├─ D5
       ├─ Overall
       ├─ Direction
       └─ Effect of interest

Prompt 3 ── _extract_single() ──────────────► earlier D1
Prompt 4 ── _extract_domain2()
              └─ _resolve_d2_earlier() ─────► earlier D2 + branch
Prompt 5 ── _extract_single() ──────────────► earlier D3
Prompt 6 ── _extract_single() ──────────────► earlier D4
Prompt 7 ── _extract_single() ──────────────► earlier D5
Prompt 8 ── _extract_step8() ───────────────► earlier Overall + Direction

for each field:
  earlier value + Prompt 9 value
             │
             ▼
       _resolve_field()
             │
             ▼
        final value
```

## Prompt 9 parser path

```text
parse_prompt9_response()
  │
  ├─ _extract_domain_judgment() × 5
  │    └─ _iter_domain_candidates()
  │         ├─ _split_table_row()
  │         └─ _normalize_judgment()
  │
  ├─ _extract_overall_judgment()
  │    └─ _iter_overall_candidates()
  │
  ├─ _extract_direction_of_bias()
  └─ _extract_effect_of_interest()
```

## Domain 2 path

```text
Prompt 4 response
      │
      ▼
_extract_domain2()
      │
      ├─ _candidates()
      ├─ _is_judgment_label()
      ├─ _classify_branch()
      └─ _normalize_judgment()
      │
      ▼
[(branch, judgment), ...]
      │
      ▼
_resolve_d2_earlier()
      │
      ▼
earlier D2
      │
      │  + Prompt 9 D2
      ▼
_resolve_field()
      │
      ▼
final D2
```

## Evaluation path

```text
database
  │
  ├─ human_gold_assessment
  └─ ai_result
       │
       ▼
evaluation/comparison.py
  load_matched_runs()
       │
       ▼
compute_clear_bias_metrics()
       │
       ▼
evaluation/metrics.py
  compute_metrics()
       ├─ quadratic_weighted_kappa()
       ├─ accuracy()
       ├─ confusion_matrix()
       └─ one_vs_rest_stats()
```
