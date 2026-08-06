from clear_bias.pipeline import parser

WELL_FORMED_CONTENT = """Here is the final risk of bias assessment in table format:

| **Domain**                          | **Risk of Bias Judgment** | **Reason** |
|-------------------------------------|---------------------------|-------------|
| **Domain 1: Risk of bias arising from the randomization process** | Some concerns | Lack of detail on allocation concealment. |
| **Domain 2: Risk of bias due to deviations from the intended interventions** | Some concerns | Possible lack of blinding. |
| **Domain 3: Risk of bias due to missing outcome data** | Low | Intention-to-treat analysis. |
| **Domain 4: Risk of bias in measurement of the outcome** | Low | Objective outcome. |
| **Domain 5: Risk of bias in selection of the reported result** | Some concerns | No pre-specified analysis plan. |

**Overall Predicted Direction of Bias:** Unpredictable

**Overall Risk-of-Bias Judgment:** Some concerns
"""

PARTIAL_CONTENT = WELL_FORMED_CONTENT.replace(
    "| **Domain 5: Risk of bias in selection of the reported result** | Some concerns | No pre-specified analysis plan. |",
    "| **Domain 5: Risk of bias in selection of the reported result** | Unclear | Not enough information. |",
)

UNPARSEABLE_CONTENT = "I'm sorry, I can't provide a risk of bias assessment for this document."


def _response(content):
    return {"choices": [{"message": {"content": content}}]}


def test_well_formed_response_produces_success():
    result = parser.parse_prompt9_response(_response(WELL_FORMED_CONTENT))

    assert result["parse_status"] == "success"
    assert result["d1"] == "some_concerns"
    assert result["d2"] == "some_concerns"
    assert result["d3"] == "low"
    assert result["d4"] == "low"
    assert result["d5"] == "some_concerns"
    assert result["overall"] == "some_concerns"
    assert result["direction_of_bias"] == "Unpredictable"
    # Neither effect-of-interest phrase is stated anywhere in the text.
    assert result["selected_effect_of_interest"] == "unknown"
    assert result["parser_notes"] is not None


def test_partial_response_leaves_unrecognized_domain_null():
    result = parser.parse_prompt9_response(_response(PARTIAL_CONTENT))

    assert result["parse_status"] == "partial"
    assert result["d5"] is None
    assert result["d1"] == "some_concerns"
    assert result["overall"] == "some_concerns"
    assert "Domain 5" in result["parser_notes"]


def test_unparseable_response_produces_failed_status():
    result = parser.parse_prompt9_response(_response(UNPARSEABLE_CONTENT))

    assert result["parse_status"] == "failed"
    for domain in ("d1", "d2", "d3", "d4", "d5", "overall"):
        assert result[domain] is None
    assert result["parser_notes"] is not None


def test_malformed_raw_response_structure_produces_failed_status():
    result = parser.parse_prompt9_response({"choices": []})

    assert result["parse_status"] == "failed"
    assert result["d1"] is None


def test_effect_of_interest_assignment_only():
    content = WELL_FORMED_CONTENT + "\nThe effect of assignment to intervention was assessed.\n"
    result = parser.parse_prompt9_response(_response(content))

    assert result["selected_effect_of_interest"] == "assignment"
    assert result["parser_notes"] is None
    # parse_status derivation is unaffected by the effect-of-interest phrase.
    assert result["parse_status"] == "success"


def test_effect_of_interest_adhering_only():
    content = WELL_FORMED_CONTENT + "\nThe effect of adhering to intervention was assessed.\n"
    result = parser.parse_prompt9_response(_response(content))

    assert result["selected_effect_of_interest"] == "adhering"
    assert result["parser_notes"] is None
    assert result["parse_status"] == "success"


def test_effect_of_interest_both_phrases_present():
    content = (
        WELL_FORMED_CONTENT
        + "\nDiscusses both the effect of assignment to intervention and the "
        "effect of adhering to intervention.\n"
    )
    result = parser.parse_prompt9_response(_response(content))

    assert result["selected_effect_of_interest"] == "unknown"
    assert "assignment" in result["parser_notes"]
    assert "adhering" in result["parser_notes"]
    assert result["parse_status"] == "success"


def test_effect_of_interest_neither_phrase_present():
    result = parser.parse_prompt9_response(_response(WELL_FORMED_CONTENT))

    assert result["selected_effect_of_interest"] == "unknown"
    assert "neither" in result["parser_notes"]
    assert result["parse_status"] == "success"


# The fixtures below are trimmed from real Prompt 9 responses collected in
# the 13-case pilot batch (run_ids 2-14). Each one is the exact shape that
# produced a partial or failed parse before the corresponding parser fix.

# run_id 2: judgments end in "Risk" ("Low Risk"), and the overall judgment
# is its own table row rather than a "Label: value" line.
RISK_SUFFIX_TABLE_CONTENT = """\
| Domain                               | Judgement    | Reasoning |
|---------------------------------------|--------------|-----------|
| **Domain 1: Randomization Process**  | Low Risk     | Appropriate. |
| **Domain 2: Deviations from Intended Interventions** | Low Risk | ITT analysis. |
| **Domain 3: Missing Outcome Data**   | Low Risk     | Complete data. |
| **Domain 4: Measurement of Outcome** | Low Risk     | Objective. |
| **Domain 5: Selection of Reported Result** | Low Risk | Registered. |
| **Overall Bias Judgement**           | Low Risk     | |

**Predicted Direction of Bias**: Unpredictable
"""


def test_real_shape_judgment_with_risk_suffix_and_table_row_overall():
    result = parser.parse_prompt9_response(_response(RISK_SUFFIX_TABLE_CONTENT))

    assert result["parse_status"] == "success"
    for domain in ("d1", "d2", "d3", "d4", "d5", "overall"):
        assert result[domain] == "low"
    assert result["direction_of_bias"] == "Unpredictable"


# run_id 4: domain labels are bare numbers ("1. ...", no word "Domain"),
# and the overall judgment is a markdown heading with the value on the
# following bullet line, not on the same line as the label.
BARE_NUMBER_DOMAIN_CONTENT = """\
| Domain | Risk of Bias Judgement | Reason |
|--------|-------------------------|--------|
| **1. Bias arising from the randomization process** | Some concerns | ... |
| **2. Bias due to deviations from intended interventions** | Low | ... |
| **3. Bias due to missing outcome data** | Low | ... |
| **4. Bias in measurement of the outcome** | Low | ... |
| **5. Bias in selection of the reported result** | Low | ... |

### Overall Predicted Direction of Bias
- **Unpredictable**

### Overall Risk-of-bias Judgement
- **Low**
"""


def test_real_shape_bare_number_domains_and_heading_overall():
    result = parser.parse_prompt9_response(_response(BARE_NUMBER_DOMAIN_CONTENT))

    assert result["parse_status"] == "success"
    assert result["d1"] == "some_concerns"
    assert result["d2"] == result["d3"] == result["d4"] == result["d5"] == "low"
    assert result["overall"] == "low"


# run_id 6: the overall label is "Overall Risk of Bias" -- no "judgment"
# word at all -- and must still be told apart from the unrelated "Overall
# Predicted Direction of Bias" line.
OVERALL_WITHOUT_JUDGMENT_WORD_CONTENT = """\
| **Domain** | **Judgement** | **Reason** |
|-------------|----------------|------------|
| **1. Risk of bias arising from the randomization process** | Some concerns | ... |
| **2. Risk of bias due to deviations from the intended interventions** | Some concerns | ... |
| **3. Risk of bias due to missing outcome data** | High | ... |
| **4. Risk of bias in measurement of the outcome** | Some concerns | ... |
| **5. Risk of bias in selection of the reported result** | High | ... |

**Overall Risk of Bias:** High

- **Overall Predicted Direction of Bias:** Unpredictable
"""


def test_real_shape_overall_label_without_the_word_judgment():
    result = parser.parse_prompt9_response(_response(OVERALL_WITHOUT_JUDGMENT_WORD_CONTENT))

    assert result["parse_status"] == "success"
    assert result["overall"] == "high"
    # No ambiguity note: "Overall Predicted Direction of Bias" must not be
    # confused with the "Overall Risk of Bias" verdict line.
    assert "overall" not in (result["parser_notes"] or "")


# run_id 13: signalling-question rows are numbered "1.1", "1.2", "1.3" --
# these must not be mistaken for the domain-level row "1." (regression
# guard for the domain-number matcher).
SUBQUESTION_NUMBERS_ARE_NOT_DOMAIN_ROWS_CONTENT = """\
| Domain | Question | Response | Judgement |
|--------|----------|----------|-----------|
| **Domain 1: Risk of bias arising from the randomization process** | | | |
| 1.1 Allocation sequence random? | Probably yes | Some concerns | ... |
| 1.2 Allocation concealed? | Probably no | Some concerns | ... |
| 1.3 Baseline differences? | Low | Low | ... |
"""


def test_subquestion_numbers_do_not_count_as_the_domain_row():
    result = parser.parse_prompt9_response(_response(SUBQUESTION_NUMBERS_ARE_NOT_DOMAIN_ROWS_CONTENT))

    # The domain header row has no judgment cell, and none of the numbered
    # sub-question rows (1.1, 1.2, 1.3) may be read as domain 1's verdict,
    # even though 1.3's response cell happens to read "Low".
    assert result["d1"] is None
    assert "Domain 1" in result["parser_notes"]


# run_id 12 (Reynolds 1995), exact stored choices[0].message.content: the
# domain verdict rows use a generic label cell ("Risk of Bias Judgement")
# with the domain reference one cell over ("Overall for Domain 1"), so the
# domain number is not in cell 0.
RUN_12_CONTENT = """\
Certainly! Here’s a comprehensive summary table for the risk of bias assessment based on the Cochrane RoB 2 tool:

| **Domain**                                     | **Question**                                                         | **Response**      | **Reason**                                                                                                                                               |
|------------------------------------------------|---------------------------------------------------------------------|-------------------|----------------------------------------------------------------------------------------------------------------------------------------------------------|
| **Domain 1: Randomization Process**            | 1.1 Was the allocation sequence random?                             | Probably yes      | Mention of computer-generated assignments, but no detailed description.                                                                                  |
|                                                | 1.2 Was the allocation sequence concealed until participants were enrolled and assigned to interventions? | Probably yes      | General indication of randomization, but specific concealment methods not detailed.                                                                       |
|                                                | 1.3 Did baseline differences suggest a problem with randomization?  | No                | No significant differences reported between groups.                                                                                                       |
| **Risk of Bias Judgement**                     | Overall for Domain 1                                                | Some concerns     | Lack of detailed reporting on allocation concealment.                                                                                                     |
| **Domain 2: Deviations from Intended Interventions (Assignment)** | 2.1 Were participants aware of their intervention?                  | Probably yes      | No mention of blinding; participants likely aware of group assignments.                                                                                   |
|                                                | 2.2 Were carers aware of participants' intervention?                | Probably yes      | Likely aware due to lack of blinding.                                                                                                                     |
|                                                | 2.3 Were there deviations from intended intervention due to trial context? | No information    | Deviations due to trial context not clearly reported.                                                                                                      |
|                                                | 2.6 Was an appropriate analysis used for effect of assignment?      | Probably yes      | ITT analysis mentioned.                                                                                                                                  |
| **Risk of Bias Judgement (Assignment)**        | Overall for Domain 2                                                | Some concerns     | Awareness of interventions could have led to deviations, but ITT analysis mitigates this somewhat.                                                        |
| **Domain 2: Deviations from Intended Interventions (Adherence)** | User did not request detailed assessment of adherence, only assignment. |
| **Domain 3: Missing Outcome Data**             | 3.1 Were data available for nearly all participants?                | Yes               | 99% follow-up reported, indicating minimal missing data.                                                                                                  |
| **Risk of Bias Judgement**                     | Overall for Domain 3                                                | Low               | Nearly complete data reduces risk of bias from missing outcomes.                                                                                         |
| **Domain 4: Measurement of the Outcome**       | 4.1 Was the measurement method inappropriate?                       | No                | Standard method for measuring drinks per day used.                                                                                                        |
|                                                | 4.2 Could measurement differ between groups?                        | Probably no       | Methods likely consistent, though not explicitly detailed.                                                                                                |
|                                                | 4.3 Were outcome assessors aware of intervention?                   | Yes               | Participants self-reported outcomes, indicating awareness of assignment.                                                                                  |
|                                                | 4.4 Could assessment have been influenced by intervention knowledge? | Probably yes      | Self-reporting could lead to biased outcomes based on perceived intervention.                                                                             |
| **Risk of Bias Judgement**                     | Overall for Domain 4                                                | Some concerns     | Self-reported data introduces bias risk.                                                                                                                 |
| **Domain 5: Selection of the Reported Result** | 5.1 Was the analysis plan pre-specified?                            | Probably no       | No explicit mention of a pre-specified analysis plan or trial registration.                                                                               |
|                                                | 5.2 Were multiple outcome measurements selectively reported?        | Probably yes      | Potential for selective reporting due to lack of clear pre-specification.                                                                                  |
|                                                | 5.3 Were multiple eligible analyses selectively reported?           | Probably yes      | Possibility of selective analysis, with no clear analysis plan detailed.                                                                                   |
| **Risk of Bias Judgement**                     | Overall for Domain 5                                                | High              | The absence of a pre-specified analysis plan and potential selective reporting indicate a high risk of bias.                                              |
| **Overall Risk of Bias Judgement**             |                                                                    | High              | Combined concerns across domains, particularly in measurement and reporting, lead to an overall high risk of bias.                                       |
| **Overall Predicted Direction of Bias**        |                                                                    | Towards null      | Self-reporting and potential bias might underestimate the true effect, skewing results towards null.                                                      |
"""


def test_real_shape_domain_reference_in_a_later_cell_run_12():
    result = parser.parse_prompt9_response(_response(RUN_12_CONTENT))

    assert result["parse_status"] == "success"
    assert result["d1"] == "some_concerns"
    assert result["d2"] == "some_concerns"
    assert result["d3"] == "low"
    assert result["d4"] == "some_concerns"
    assert result["d5"] == "high"
    assert result["overall"] == "high"
