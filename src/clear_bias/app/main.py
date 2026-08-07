"""Stage 7 -- Streamlit application. Three screens over the work already
built: data/case selection, run/trace inspection, and results/comparison.

Read-only except for explicitly starting a run (Screen 1). Holds no
pipeline, parsing, resolution, metrics, or Taneri CSV matching logic --
everything here calls into pipeline.case_runner, pipeline.parser,
pipeline.result_resolver, pipeline.provenance, and evaluation.comparison
/ evaluation.historical / evaluation.metrics unchanged. This file is
presentation only: formatting, labels, and layout.
"""

import datetime
import json
import pathlib
import sys

import pandas as pd
import streamlit as st
from dotenv import dotenv_values

ROOT = pathlib.Path(__file__).resolve().parent.parent.parent.parent
sys.path.insert(0, str(ROOT / "src"))

from clear_bias.pipeline import case_runner  # noqa: E402
from clear_bias.pipeline import config as config_module  # noqa: E402
from clear_bias.pipeline import prompt_builder as prompt_builder_module  # noqa: E402
from clear_bias.pipeline import provenance  # noqa: E402
from clear_bias.pipeline.result_resolver import TaneriResultResolver  # noqa: E402
from clear_bias.storage import database  # noqa: E402
from clear_bias.evaluation import comparison, historical, metrics  # noqa: E402

CONFIG_PATH = ROOT / "configs" / "pipelines" / "baseline_taneri_gpt4o_v1.yaml"
CSV_PATH = ROOT / "data" / "datasets" / "taneri" / "processed" / "taneri_cases.csv"

# The domain's own step -- where the model's full reasoning for that
# domain lives -- distinct from wherever the resolver actually took the
# final value from (usually, but not always, the same step).
DOMAIN_BASE_STEP = {"d1": 3, "d2": 4, "d3": 5, "d4": 6, "d5": 7, "overall": 8}

HISTORICAL_CASE_COUNT = 84
HISTORICAL_YEAR = 2025


# ---- shared setup ----
#
# The database connection is deliberately NOT cached with st.cache_resource:
# Streamlit can run different reruns of the same session on different
# worker threads, and a sqlite3 connection can only be used on the thread
# that created it (confirmed by a real ProgrammingError during headless
# AppTest navigation between screens). One fresh connection is opened per
# rerun in main() instead, and threaded through as a parameter -- cheap
# for a local single-file database.

def open_connection():
    env = dotenv_values(ROOT / ".env")
    return database.connect(ROOT / env["CLEAR_BIAS_DATABASE_PATH"])


def get_env():
    return dotenv_values(ROOT / ".env")


def get_config(conn):
    config_dict = config_module.load_configuration_file(CONFIG_PATH)
    configuration_id, config_dict = config_module.get_or_create_configuration(conn, config_dict)
    return configuration_id, config_dict


def get_prompt_builder(config_dict):
    prompt_dir = ROOT / "prompts" / config_dict["conversation"]["prompt_sequence"]
    pb = prompt_builder_module.TaneriSequentialPromptBuilder(prompt_dir)
    pb.verify()
    return pb


@st.cache_data
def get_csv_rows():
    return historical.load_rows(CSV_PATH)


def step_content(raw_response_json):
    """The assistant's readable text, from a stored raw_response (already
    the full JSON-decoded API response)."""
    try:
        return raw_response_json["choices"][0]["message"]["content"]
    except (KeyError, IndexError, TypeError):
        return None


def load_step_responses(conn, run_id):
    rows = conn.execute(
        "SELECT step_number, raw_response, status FROM prompt_step_result "
        "WHERE run_id = ? AND step_number IN (3,4,5,6,7,8,9)",
        (run_id,),
    ).fetchall()
    return {
        row["step_number"]: json.loads(row["raw_response"])
        for row in rows
        if row["status"] == "completed" and row["raw_response"]
    }


def yes_no(value):
    return "✓" if value else "✗"  # checkmark / cross


def format_timestamp(iso_string):
    if not iso_string:
        return "-"
    return datetime.datetime.fromisoformat(iso_string).strftime("%d %b %Y, %H:%M")


def format_duration(start_iso, end_iso):
    if not start_iso or not end_iso:
        return "-"
    seconds = (datetime.datetime.fromisoformat(end_iso) - datetime.datetime.fromisoformat(start_iso)).total_seconds()
    if seconds < 60:
        return f"{seconds:.0f}s"
    minutes, secs = divmod(int(seconds), 60)
    return f"{minutes}m {secs}s"


def labelled(label, value, help_text=None):
    st.markdown(f"**{label}:** {value}")
    if help_text:
        st.caption(help_text)


# ---- Screen 1: Data and case selection ----

def screen_data_and_cases(conn):
    st.header("Data and case selection")
    st.caption("Browse the imported reviews and cases, and start a new Clear-BIAS run for one of them.")
    configuration_id, _ = get_config(conn)

    rows = conn.execute(
        """
        SELECT
            r.external_id AS review_id, r.title AS review_title,
            t.canonical_label AS study_label,
            at.outcome, ac.assessment_case_id, ac.status AS case_status,
            d.relative_path AS pdf_path,
            hg.human_gold_id IS NOT NULL AS has_human_gold
        FROM assessment_case ac
        JOIN assessment_target at ON at.assessment_target_id = ac.assessment_target_id
        JOIN review_trial rt ON rt.review_trial_id = at.review_trial_id
        JOIN trial t ON t.trial_id = rt.trial_id
        JOIN review r ON r.review_id = rt.review_id
        LEFT JOIN case_document cd ON cd.assessment_case_id = ac.assessment_case_id AND cd.role = 'primary_evidence'
        LEFT JOIN document d ON d.document_id = cd.document_id
        LEFT JOIN human_gold_assessment hg ON hg.assessment_case_id = ac.assessment_case_id
        ORDER BY r.external_id, t.canonical_label
        """
    ).fetchall()

    completed_case_ids = {
        row["assessment_case_id"]
        for row in conn.execute(
            "SELECT assessment_case_id FROM ai_assessment_run WHERE configuration_id = ? AND status = 'completed'",
            (configuration_id,),
        ).fetchall()
    }

    table = pd.DataFrame([
        {
            "case_id": row["assessment_case_id"],
            "review_id": row["review_id"],
            "review_full": f"{row['review_title']} ({row['review_id']})",
            "study_label": row["study_label"],
            "outcome": row["outcome"],
            "pdf_path": row["pdf_path"],
            "pdf_bool": bool(row["pdf_path"]),
            "human_gold_bool": bool(row["has_human_gold"]),
            "status": row["case_status"],
            "completed_run_bool": row["assessment_case_id"] in completed_case_ids,
        }
        for row in rows
    ])

    review_options = ["All reviews"] + sorted(table["review_id"].unique())
    selected_review = st.selectbox("Review", review_options)
    filtered = table if selected_review == "All reviews" else table[table["review_id"] == selected_review]

    display = pd.DataFrame({
        "case_id": filtered["case_id"],
        "review": filtered["review_id"],
        "study_label": filtered["study_label"],
        "outcome": filtered["outcome"],
        "pdf_path": filtered["pdf_path"].fillna("-"),
        "human_gold": filtered["human_gold_bool"].map(yes_no),
        "status": filtered["status"],
        "has_completed_run": filtered["completed_run_bool"].map(yes_no),
    })
    st.dataframe(display, use_container_width=True, hide_index=True)

    st.subheader("Run a case")
    case_id = st.selectbox(
        "Case", filtered["case_id"],
        format_func=lambda cid: f"{cid}: " + filtered.loc[filtered.case_id == cid, "study_label"].iloc[0]
        + " / " + filtered.loc[filtered.case_id == cid, "outcome"].iloc[0],
    )
    selected = filtered.loc[filtered.case_id == case_id].iloc[0]

    labelled("Review", selected["review_full"])
    labelled("Study", selected["study_label"])
    labelled("Outcome", selected["outcome"])
    labelled("Status", selected["status"])
    labelled("PDF registered", yes_no(selected["pdf_bool"]))
    labelled("Human Cochrane judgment available", yes_no(selected["human_gold_bool"]))
    labelled("Already has a completed run", yes_no(selected["completed_run_bool"]))

    if selected["status"] != "ready":
        st.warning(f"Case status is '{selected['status']}' (no registered PDF) -- cannot run.")
        return

    proceed = True
    if selected["completed_run_bool"]:
        st.warning("This case already has a completed run under the current configuration.")
        proceed = st.checkbox("Run it anyway (this creates an additional AIAssessmentRun, not a replacement)")

    st.caption("Starting a run makes 9 real OpenRouter requests and costs roughly $0.20-0.30.")
    if proceed and st.button("Run this case", type="primary"):
        run_selected_case(conn, int(case_id))


def run_selected_case(conn, case_id):
    configuration_id, config_dict = get_config(conn)
    env = get_env()

    case_row = conn.execute(
        """
        SELECT ac.assessment_case_id, at.outcome, rt.study_label_in_review, rt.trial_id
        FROM assessment_case ac
        JOIN assessment_target at ON at.assessment_target_id = ac.assessment_target_id
        JOIN review_trial rt ON rt.review_trial_id = at.review_trial_id
        WHERE ac.assessment_case_id = ?
        """,
        (case_id,),
    ).fetchone()

    with st.spinner("Running the nine-prompt sequence..."):
        try:
            pb = get_prompt_builder(config_dict)
            result = case_runner.run_case(
                conn, case_row, config_dict, configuration_id,
                ROOT / env["CLEAR_BIAS_DOCUMENT_ROOT"], env["OPENROUTER_API_KEY"], pb,
            )
        except (case_runner.PreflightError,
                prompt_builder_module.PlaceholderError,
                prompt_builder_module.PromptManifestError) as exc:
            st.error(f"Pre-flight check failed, no run was created: {exc}")
            return

    if result["status"] == "completed":
        st.success(f"Run {result['run_id']} completed, parse_status={result['parse_status']}. "
                    "See it on the Run and trace screen.")
    else:
        st.error(f"Run {result['run_id']} failed: {result['error_message']}")


# ---- Screen 2: Run and trace ----

def screen_run_and_trace(conn):
    st.header("Run and trace")
    st.caption("Inspect one run's nine prompt steps and its final judgment, step by step.")

    runs = conn.execute(
        """
        SELECT run.run_id, run.status, run.started_at, run.completed_at, run.error_message,
               run.configuration_id, t.canonical_label AS study_label, at.outcome
        FROM ai_assessment_run run
        JOIN assessment_case ac ON ac.assessment_case_id = run.assessment_case_id
        JOIN assessment_target at ON at.assessment_target_id = ac.assessment_target_id
        JOIN review_trial rt ON rt.review_trial_id = at.review_trial_id
        JOIN trial t ON t.trial_id = rt.trial_id
        ORDER BY run.run_id
        """
    ).fetchall()
    if not runs:
        st.info("No runs yet.")
        return

    run_id = st.selectbox(
        "Run", [r["run_id"] for r in runs],
        format_func=lambda rid: next(
            f"run {rid}: {r['study_label']} / {r['outcome']} ({r['status']})"
            for r in runs if r["run_id"] == rid
        ),
    )
    run = next(r for r in runs if r["run_id"] == run_id)

    col1, col2 = st.columns(2)
    with col1:
        st.subheader("Run")
        labelled("Status", run["status"])
        labelled("Started", format_timestamp(run["started_at"]))
        labelled("Completed", format_timestamp(run["completed_at"]))
        labelled("Duration", format_duration(run["started_at"], run["completed_at"]))
        if run["error_message"]:
            labelled("Error", run["error_message"])
    with col2:
        st.subheader("Configuration")
        config_row = conn.execute(
            "SELECT name, version, configuration_json FROM experiment_configuration WHERE configuration_id = ?",
            (run["configuration_id"],),
        ).fetchone()
        config_dict = json.loads(config_row["configuration_json"])
        labelled("Name", config_row["name"])
        labelled("Version", config_row["version"])
        labelled("Model name", config_dict.get("model", {}).get("name", "-"))
        labelled("Temperature", config_dict.get("model", {}).get("parameters", {}).get("temperature", "-"))
        labelled("PDF engine", config_dict.get("document", {}).get("pdf_engine", "-"))
        routing = config_dict.get("model", {}).get("routing", {})
        labelled("Provider routing", f"{routing.get('provider_order', '-')}, "
                                       f"fallbacks {'allowed' if routing.get('allow_fallbacks') else 'not allowed'}")
        with st.expander("Full configuration (JSON)", expanded=False):
            st.json(config_dict)

    st.subheader("Nine prompt steps")
    steps = conn.execute(
        "SELECT step_number, step_name, status, error_message, usage_json, rendered_prompt, raw_response "
        "FROM prompt_step_result WHERE run_id = ? ORDER BY step_number",
        (run_id,),
    ).fetchall()

    step_table = pd.DataFrame([
        {
            "step": s["step_number"], "name": s["step_name"], "status": s["status"],
            "total_tokens": json.loads(s["usage_json"])["total_tokens"] if s["usage_json"] else None,
            "cost": json.loads(s["usage_json"]).get("cost") if s["usage_json"] else None,
            "error": s["error_message"] or "",
        }
        for s in steps
    ])
    st.dataframe(step_table, use_container_width=True, hide_index=True)

    step_number = st.selectbox("Inspect step", [s["step_number"] for s in steps])
    step = next(s for s in steps if s["step_number"] == step_number)
    st.text_area("Rendered prompt", step["rendered_prompt"] or "", height=150)
    if step["raw_response"]:
        content = step_content(json.loads(step["raw_response"]))
        st.markdown("**Model response:**")
        with st.container(border=True):
            st.markdown(content or "*(no text content)*")
        with st.expander("Full raw response JSON, exactly as stored"):
            st.code(step["raw_response"], language="json")
    elif step["error_message"]:
        st.error(step["error_message"])

    st.subheader("Final AIResult")
    st.caption("Final AIResult -- the six judgments the system settled on for this case.")
    ai_result = conn.execute("SELECT * FROM ai_result WHERE run_id = ?", (run_id,)).fetchone()
    if ai_result is None:
        st.info("No AIResult yet (the run may not have completed Prompt 9).")
    else:
        for domain in metrics.DOMAINS:
            labelled(domain.upper(), ai_result[domain] or "-")
        labelled(
            "Direction of bias", ai_result["direction_of_bias"] or "-",
            "From prompt 8. One of: NA, Favours experimental, Favours comparator, "
            "Towards null, Away from null, Unpredictable.",
        )
        labelled("Selected effect of interest", ai_result["selected_effect_of_interest"] or "-")
        labelled("parse_status", ai_result["parse_status"],
                 "whether all six judgments could be read")
        labelled("interpretation_version", ai_result["interpretation_version"] or "-",
                 "which version of the reading rules produced this result")
        labelled("parser_notes", ai_result["parser_notes"] or "-",
                 "which prompt each judgment came from")


# ---- Screen 3: Results and comparison ----

def _style_disagreements(df):
    def highlight(row):
        disagrees = (
            row["human"] not in ("-", None)
            and row["clear_bias"] not in ("-", None)
            and row["human"] != row["clear_bias"]
        )
        style = "background-color: #f8d7da; color: #000" if disagrees else ""
        return ["" if col != "clear_bias" else style for col in df.columns]
    return df.style.apply(highlight, axis=1)


def screen_results_and_comparison(conn):
    st.header("Results and comparison")
    st.caption("Compare Clear-BIAS's judgments with the human Cochrane reference and the historical Taneri ChatGPT results.")
    csv_rows = get_csv_rows()
    csv_lookup = comparison.build_csv_lookup(csv_rows)
    matched_runs = comparison.load_matched_runs(conn)

    if not matched_runs:
        st.info("No completed, parsed runs yet.")
        return

    historical_overall = historical.compute_historical_metrics(csv_rows)["overall"]
    clear_bias_overall_entry = comparison.compute_clear_bias_metrics(matched_runs)["overall"]

    st.subheader("Agreement with Human Cochrane (Overall judgment)")
    col1, col2 = st.columns(2)
    with col1:
        st.metric(
            f"Clear-BIAS (n={clear_bias_overall_entry['n']})",
            f"{clear_bias_overall_entry['metrics']['accuracy']:.0%}" if clear_bias_overall_entry["metrics"] else "N/A",
        )
    with col2:
        st.metric(f"Taneri ChatGPT (n={len(csv_rows)})", f"{historical_overall['accuracy']:.0%}")
    st.caption(
        f"Taneri ChatGPT's numbers come from all {HISTORICAL_CASE_COUNT} cases assessed in {HISTORICAL_YEAR}. "
        f"Clear-BIAS's numbers so far come from {len(matched_runs)} completed run"
        f"{'s' if len(matched_runs) != 1 else ''}. The two samples are different sizes -- "
        "this is a pilot comparison, not a head-to-head result."
    )

    counts = comparison.case_counts(conn)
    st.subheader("Case counts")
    labelled("Eligible cases", counts["eligible"])
    labelled("Cases with a run", counts["cases_with_run"])
    labelled("Completed runs", counts["completed_runs"])
    labelled("Failed runs", counts["failed_runs"])
    labelled("Parse failures", counts["parse_failures"])
    labelled("Not yet run (eligible)", counts["not_yet_run"])

    st.subheader("Per-case comparison: Human Cochrane | Taneri ChatGPT | Clear-BIAS")
    case_labels = [f"{row['assessment_case_id']}: {row['study_label']} / {row['outcome']}" for row in matched_runs]
    case_filter = st.selectbox("Filter by case", ["All cases"] + case_labels, key="per_case_filter")

    table_rows = []
    for row in matched_runs:
        case_label = f"{row['assessment_case_id']}: {row['study_label']} / {row['outcome']}"
        if case_filter != "All cases" and case_label != case_filter:
            continue
        csv_row = comparison.csv_row_for(row, csv_lookup)
        for domain in metrics.DOMAINS:
            table_rows.append({
                "case": case_label,
                "domain": domain,
                "human": row[f"gold_{domain}"] or "-",
                "taneri_gpt": (csv_row[f"taneri_gpt_{domain}"] if csv_row else "-"),
                "clear_bias": row[f"ai_{domain}"] or "-",
            })
    per_case_df = pd.DataFrame(table_rows)
    st.dataframe(_style_disagreements(per_case_df), use_container_width=True, hide_index=True)
    st.caption("Red background: Clear-BIAS disagrees with Human Cochrane for that domain.")

    st.subheader("Why this judgment?")
    st.caption("Screen 2 walks through a whole run. This explains one domain of one case: "
               "where the final judgment came from, and where the model reasoned about it.")
    case_options = {
        f"{row['assessment_case_id']}: {row['study_label']} / {row['outcome']}": row
        for row in matched_runs
    }
    case_key = st.selectbox("Case", list(case_options.keys()), key="trace_case")
    domain_key = st.selectbox("Domain", list(metrics.DOMAINS), key="trace_domain")
    _render_trace_details(conn, case_options[case_key], domain_key)

    st.subheader(f"Historical: Taneri ChatGPT vs. Human Cochrane (all {len(csv_rows)} CSV cases)")
    historical_results = historical.compute_historical_metrics(csv_rows)
    _render_metric_tables(historical_results, {d: len(csv_rows) for d in metrics.DOMAINS}, "taneri_gpt")

    st.subheader("Clear-BIAS vs. Human Cochrane -- PILOT RESULT, not a dataset-level performance conclusion")
    clear_bias_results = comparison.compute_clear_bias_metrics(matched_runs)
    _render_metric_tables(
        {d: entry["metrics"] for d, entry in clear_bias_results.items()},
        {d: entry["n"] for d, entry in clear_bias_results.items()},
        "clear_bias",
    )


def _render_trace_details(conn, matched_run_row, domain):
    run_id = matched_run_row["run_id"]
    step_responses = load_step_responses(conn, run_id)
    resolved = TaneriResultResolver().resolve(step_responses)

    final_value = resolved[domain]
    note = resolved["field_notes"][domain]
    try:
        source_step = provenance.provenance_step(note)
    except provenance.UnrecognizedResolutionNote:
        source_step = None

    labelled("Final judgment", final_value or "-")

    base_step = DOMAIN_BASE_STEP[domain]

    def _show_step(title, explanation, step_number, note=None):
        st.markdown(f"**{title}**")
        st.caption(explanation)
        if note:
            st.caption(f"Resolution note: {note}")
        if step_number is None:
            st.info("Not available.")
            return
        st.markdown(f"prompt {step_number}")
        row = conn.execute(
            "SELECT rendered_prompt, raw_response, status FROM prompt_step_result "
            "WHERE run_id = ? AND step_number = ?",
            (run_id, step_number),
        ).fetchone()
        if row is None or row["status"] != "completed":
            st.info("This step did not complete.")
            return
        st.text_area("Rendered prompt", row["rendered_prompt"] or "", height=120, key=f"{title}-prompt-{step_number}")
        content = step_content(json.loads(row["raw_response"])) if row["raw_response"] else None
        with st.container(border=True):
            st.markdown(content or "*(no text content)*")

    col1, col2 = st.columns(2)
    with col1:
        _show_step(
            "Where the final judgment came from",
            "Computed from this run's own provenance, so it varies by case.",
            source_step,
            note=note,
        )
    with col2:
        _show_step(
            "Where the model reasoned about this domain",
            "Always this domain's own prompt, because the Taneri sequence assigns one prompt per domain.",
            base_step,
        )


def _render_metric_tables(results_by_domain, n_by_domain, predicted_label):
    reasons = {
        "sensitivity": "no actual-positive cases",
        "specificity": "no actual-negative cases",
        "ppv": "model never predicted this class",
        "npv": "model always predicted this class",
    }
    for domain in metrics.DOMAINS:
        result = results_by_domain.get(domain)
        n = n_by_domain.get(domain, 0)
        with st.expander(f"{domain.upper()} (n={n})", expanded=False):
            if result is None:
                st.info("N/A -- no completed, parsed case has both a human and an AI judgment for this domain.")
                continue
            st.write(f"kappa (quadratic weighted): {comparison.format_kappa(result['kappa'], n)}")
            st.write(f"accuracy: {result['accuracy']:.4f}")
            st.write(f"confusion matrix (rows=human, cols={predicted_label}; order low/some_concerns/high):")
            st.dataframe(
                pd.DataFrame(result["confusion_matrix"], columns=metrics.LABELS, index=metrics.LABELS),
                use_container_width=False,
            )
            per_class_rows = []
            na_reasons = []
            for label, stats in result["per_class"].items():
                row = {"class": label}
                for metric_key in ("sensitivity", "specificity", "ppv", "npv"):
                    value = stats[metric_key]
                    if value is None:
                        row[metric_key] = "N/A"
                        if reasons[metric_key] not in na_reasons:
                            na_reasons.append(reasons[metric_key])
                    else:
                        row[metric_key] = f"{value:.4f}"
                per_class_rows.append(row)
            st.table(pd.DataFrame(per_class_rows).set_index("class"))
            if na_reasons:
                st.caption("N/A: " + "; ".join(na_reasons))


# ---- entry point ----

def main():
    st.set_page_config(page_title="Clear-BIAS", layout="wide")
    st.title("Clear-BIAS")

    conn = open_connection()
    try:
        screen = st.sidebar.radio(
            "Screen", ["Data and case selection", "Run and trace", "Results and comparison"]
        )
        if screen == "Data and case selection":
            screen_data_and_cases(conn)
        elif screen == "Run and trace":
            screen_run_and_trace(conn)
        else:
            screen_results_and_comparison(conn)
    finally:
        conn.close()


if __name__ == "__main__":
    main()
