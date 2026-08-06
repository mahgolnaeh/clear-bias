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
