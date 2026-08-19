# Current Code Structure

Source of truth: current `main` code, mapped from `src/clear_bias/`.

```text
src/clear_bias/
├── app/
│   └── main.py
│       ├── open_connection()
│       ├── get_env()
│       ├── get_config()
│       ├── get_prompt_builder()
│       ├── get_csv_rows()
│       ├── step_content()
│       ├── load_step_responses()
│       ├── yes_no()
│       ├── format_timestamp()
│       ├── format_duration()
│       ├── labelled()
│       ├── screen_data_and_cases()
│       ├── run_selected_case()
│       ├── screen_run_and_trace()
│       ├── _style_disagreements()
│       ├── screen_results_and_comparison()
│       ├── _render_trace_details()
│       ├── _render_metric_tables()
│       └── main()
│
├── evaluation/
│   ├── comparison.py
│   │   ├── load_matched_runs()
│   │   ├── build_csv_lookup()
│   │   ├── csv_row_for()
│   │   ├── compute_clear_bias_metrics()
│   │   ├── format_kappa()
│   │   ├── format_rate()
│   │   └── case_counts()
│   ├── historical.py
│   │   ├── load_rows()
│   │   └── compute_historical_metrics()
│   └── metrics.py
│       ├── confusion_matrix()
│       ├── accuracy()
│       ├── quadratic_weighted_kappa()
│       ├── one_vs_rest_stats()
│       └── compute_metrics()
│
├── pipeline/
│   ├── case_runner.py
│   │   ├── _now()
│   │   ├── PreflightError
│   │   ├── RetryingModelClient
│   │   │   ├── __init__()
│   │   │   └── send()
│   │   ├── load_document()
│   │   ├── run_preflight()
│   │   ├── describe_error()
│   │   ├── _load_step_responses()
│   │   ├── _insert_ai_result()
│   │   └── run_case()
│   │
│   ├── config.py
│   │   ├── load_configuration_file()
│   │   └── get_or_create_configuration()
│   │
│   ├── conversation.py
│   │   ├── _now()
│   │   └── StatefulConversationRunner
│   │       ├── __init__()
│   │       ├── run()
│   │       └── _write_step()
│   │
│   ├── model_client.py
│   │   └── OpenRouterModelClient
│   │       ├── __init__()
│   │       └── send()
│   │
│   ├── parser.py
│   │   ├── _strip_markdown()
│   │   ├── _normalize_judgment()
│   │   ├── _split_table_row()
│   │   ├── _iter_domain_candidates()
│   │   ├── _extract_domain_judgment()
│   │   ├── _is_overall_verdict_label()
│   │   ├── _iter_overall_candidates()
│   │   ├── _extract_overall_judgment()
│   │   ├── _extract_direction_of_bias()
│   │   ├── _extract_effect_of_interest()
│   │   ├── parse_prompt9_response()
│   │   └── _failed_result()
│   │
│   ├── prompt_builder.py
│   │   ├── PromptManifestError
│   │   ├── PlaceholderError
│   │   ├── _sha256()
│   │   ├── _step_name()
│   │   └── TaneriSequentialPromptBuilder
│   │       ├── __init__()
│   │       ├── verify()
│   │       └── build()
│   │
│   ├── provenance.py
│   │   ├── UnrecognizedResolutionNote
│   │   └── provenance_step()
│   │
│   └── result_resolver.py
│       ├── _get_content()
│       ├── _is_judgment_label()
│       ├── _is_direction_label()
│       ├── _normalize_direction()
│       ├── _classify_branch()
│       ├── _candidates()
│       ├── _extract_single()
│       ├── _extract_domain2()
│       ├── _resolve_d2_earlier()
│       ├── _extract_step8()
│       ├── _resolve_field()
│       └── TaneriResultResolver
│           └── resolve()
│
└── storage/
    ├── database.py
    │   ├── connect()
    │   ├── init_schema()
    │   └── sha256_checksum()
    ├── importer.py
    │   ├── import_taneri()
    │   ├── _get_or_create_review()
    │   ├── _get_or_create_trial()
    │   ├── _get_or_create_review_trial()
    │   ├── _get_or_create_assessment_target()
    │   ├── _get_or_create_document()
    │   ├── _get_or_create_assessment_case()
    │   ├── _get_or_create_case_document()
    │   └── _get_or_create_human_gold()
    └── schema.sql
```

## Current source packages

```text
app
evaluation
pipeline
storage
```

## Not present as source packages

```text
orchestrator
plugins
trace
```
