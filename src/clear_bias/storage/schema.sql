-- Clear-BIAS SQLite schema v0.1.
-- The twelve entities of docs/data_model.md section 10.

CREATE TABLE IF NOT EXISTS review (
    review_id INTEGER PRIMARY KEY,
    external_id TEXT,
    title TEXT NOT NULL,
    year INTEGER,
    doi TEXT,
    research_question TEXT,
    population TEXT,
    intervention_context TEXT,
    comparison_context TEXT,
    outcomes_of_interest TEXT,
    source TEXT,
    notes TEXT
);

CREATE TABLE IF NOT EXISTS trial (
    trial_id INTEGER PRIMARY KEY,
    canonical_label TEXT NOT NULL,
    title TEXT,
    publication_year INTEGER,
    registry_id TEXT,
    notes TEXT
);

CREATE TABLE IF NOT EXISTS review_trial (
    review_trial_id INTEGER PRIMARY KEY,
    review_id INTEGER NOT NULL REFERENCES review (review_id),
    trial_id INTEGER NOT NULL REFERENCES trial (trial_id),
    study_label_in_review TEXT NOT NULL,
    mapping_status TEXT NOT NULL CHECK (mapping_status IN ('confirmed', 'probable', 'uncertain')),
    notes TEXT,
    UNIQUE (review_id, trial_id)
);

CREATE TABLE IF NOT EXISTS assessment_target (
    assessment_target_id INTEGER PRIMARY KEY,
    review_trial_id INTEGER NOT NULL REFERENCES review_trial (review_trial_id),
    intervention TEXT,
    comparison TEXT,
    outcome TEXT NOT NULL,
    measurement TEXT,
    time_point TEXT,
    effect_of_interest TEXT CHECK (effect_of_interest IS NULL OR effect_of_interest IN ('assignment', 'adhering', 'unknown')),
    source_location TEXT,
    notes TEXT
);

CREATE TABLE IF NOT EXISTS assessment_case (
    assessment_case_id INTEGER PRIMARY KEY,
    assessment_target_id INTEGER NOT NULL REFERENCES assessment_target (assessment_target_id),
    status TEXT NOT NULL CHECK (status IN ('ready', 'incomplete', 'excluded', 'archived')),
    source_dataset TEXT,
    source_record_id TEXT,
    notes TEXT,
    UNIQUE (assessment_target_id)
);

CREATE TABLE IF NOT EXISTS document (
    document_id INTEGER PRIMARY KEY,
    trial_id INTEGER NOT NULL REFERENCES trial (trial_id),
    document_type TEXT NOT NULL CHECK (document_type IN ('main_report', 'protocol', 'registry', 'supplement', 'sap', 'other')),
    title TEXT,
    source_url TEXT,
    relative_path TEXT,
    checksum TEXT,
    availability_status TEXT NOT NULL CHECK (availability_status IN ('available', 'missing', 'restricted', 'invalid')),
    notes TEXT
);

CREATE TABLE IF NOT EXISTS case_document (
    case_document_id INTEGER PRIMARY KEY,
    assessment_case_id INTEGER NOT NULL REFERENCES assessment_case (assessment_case_id),
    document_id INTEGER NOT NULL REFERENCES document (document_id),
    role TEXT NOT NULL CHECK (role IN ('primary_evidence', 'supporting', 'context')),
    UNIQUE (assessment_case_id, document_id)
);

CREATE TABLE IF NOT EXISTS human_gold_assessment (
    human_gold_id INTEGER PRIMARY KEY,
    assessment_case_id INTEGER NOT NULL REFERENCES assessment_case (assessment_case_id),
    d1 TEXT CHECK (d1 IS NULL OR d1 IN ('low', 'some_concerns', 'high', 'not_reported', 'not_available', 'unclear')),
    d2 TEXT CHECK (d2 IS NULL OR d2 IN ('low', 'some_concerns', 'high', 'not_reported', 'not_available', 'unclear')),
    d3 TEXT CHECK (d3 IS NULL OR d3 IN ('low', 'some_concerns', 'high', 'not_reported', 'not_available', 'unclear')),
    d4 TEXT CHECK (d4 IS NULL OR d4 IN ('low', 'some_concerns', 'high', 'not_reported', 'not_available', 'unclear')),
    d5 TEXT CHECK (d5 IS NULL OR d5 IN ('low', 'some_concerns', 'high', 'not_reported', 'not_available', 'unclear')),
    overall TEXT CHECK (overall IS NULL OR overall IN ('low', 'some_concerns', 'high', 'not_reported', 'not_available', 'unclear')),
    source TEXT NOT NULL,
    source_location TEXT,
    source_record_id TEXT,
    notes TEXT,
    UNIQUE (assessment_case_id)
);

CREATE TABLE IF NOT EXISTS experiment_configuration (
    configuration_id INTEGER PRIMARY KEY,
    name TEXT NOT NULL,
    method_id TEXT NOT NULL,
    version TEXT NOT NULL,
    configuration_json TEXT NOT NULL,
    created_at TEXT NOT NULL,
    notes TEXT,
    UNIQUE (name, version)
);

CREATE TABLE IF NOT EXISTS ai_assessment_run (
    run_id INTEGER PRIMARY KEY,
    assessment_case_id INTEGER NOT NULL REFERENCES assessment_case (assessment_case_id),
    configuration_id INTEGER NOT NULL REFERENCES experiment_configuration (configuration_id),
    document_id INTEGER NOT NULL REFERENCES document (document_id),
    document_checksum TEXT NOT NULL,
    status TEXT NOT NULL CHECK (status IN ('pending', 'running', 'completed', 'failed', 'cancelled')),
    started_at TEXT,
    completed_at TEXT,
    error_message TEXT
);

CREATE TABLE IF NOT EXISTS prompt_step_result (
    prompt_step_result_id INTEGER PRIMARY KEY,
    run_id INTEGER NOT NULL REFERENCES ai_assessment_run (run_id),
    step_number INTEGER NOT NULL CHECK (step_number > 0),
    step_name TEXT,
    rendered_prompt TEXT NOT NULL,
    raw_response TEXT,
    status TEXT NOT NULL CHECK (status IN ('completed', 'failed', 'skipped')),
    started_at TEXT,
    completed_at TEXT,
    error_message TEXT,
    usage_json TEXT,
    UNIQUE (run_id, step_number)
);

CREATE TABLE IF NOT EXISTS ai_result (
    ai_result_id INTEGER PRIMARY KEY,
    run_id INTEGER NOT NULL REFERENCES ai_assessment_run (run_id),
    d1 TEXT CHECK (d1 IS NULL OR d1 IN ('low', 'some_concerns', 'high')),
    d2 TEXT CHECK (d2 IS NULL OR d2 IN ('low', 'some_concerns', 'high')),
    d3 TEXT CHECK (d3 IS NULL OR d3 IN ('low', 'some_concerns', 'high')),
    d4 TEXT CHECK (d4 IS NULL OR d4 IN ('low', 'some_concerns', 'high')),
    d5 TEXT CHECK (d5 IS NULL OR d5 IN ('low', 'some_concerns', 'high')),
    overall TEXT CHECK (overall IS NULL OR overall IN ('low', 'some_concerns', 'high')),
    direction_of_bias TEXT,
    selected_effect_of_interest TEXT CHECK (selected_effect_of_interest IS NULL OR selected_effect_of_interest IN ('assignment', 'adhering', 'unknown')),
    parse_status TEXT NOT NULL CHECK (parse_status IN ('success', 'partial', 'failed')),
    parser_notes TEXT,
    UNIQUE (run_id)
);
