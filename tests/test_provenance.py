"""Every case here is one of result_resolver.py's exact, literal note
templates (verified against its source, not guessed). If that wording
ever changes, these tests catch the mismatch instead of provenance_step
silently mis-reporting a step number.
"""

import pytest

from clear_bias.pipeline import provenance

# --- base fields (d1..d5, overall, direction_of_bias): 7 templates ---

BASE_FIELD_CASES = [
    ("confirmed at prompt 9", 9),
    ("revised at prompt 9 from low to high", 9),
    ("stated at prompt 9 only (not stated at prompt 3)", 9),
    ("prompt 4 was ambiguous; resolved by prompt 9 value", 9),
    ("from prompt 8, not restated", 8),
    ("from prompt 3, not restated", 3),
    ("no value stated at prompt 5 or prompt 9", None),
    ("ambiguous: prompt 4 stated two different values, prompt 9 did not restate", None),
]

# --- selected_effect_of_interest: 4 templates ---

EFFECT_OF_INTEREST_CASES = [
    ("named at prompt 9 (its own d2 row is tagged)", 9),
    ("named at prompt 9 (phrase match)", 9),
    ("named at prompt 4, not restated", 4),
    ("no response ever named a branch", None),
]


@pytest.mark.parametrize("note,expected_step", BASE_FIELD_CASES)
def test_base_field_templates(note, expected_step):
    assert provenance.provenance_step(note) == expected_step


@pytest.mark.parametrize("note,expected_step", EFFECT_OF_INTEREST_CASES)
def test_selected_effect_of_interest_templates(note, expected_step):
    assert provenance.provenance_step(note) == expected_step


def test_unrecognized_note_raises_instead_of_guessing():
    with pytest.raises(provenance.UnrecognizedResolutionNote):
        provenance.provenance_step("some future wording nobody has seen yet")
