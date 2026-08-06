"""TaneriResultResolver: carries a judgment forward from the step where the
model stated it when Prompt 9 is silent about it, and prefers Prompt 9's
value when Prompt 9 does state one.

This is not a RoB 2 decision algorithm. Nothing is derived from
signalling-question answers -- only from judgment statements the model
itself wrote out, at whichever step it wrote them. Pure: no database
access, no model calls. Reuses parser.py's normalization primitives and
`parse_prompt9_response` unchanged; parser.py is not modified by this
module.
"""

import re

from . import parser

# Steps 3, 5, 6, 7 each cover exactly one domain.
SINGLE_DOMAIN_STEP = {"d1": 3, "d3": 5, "d4": 6, "d5": 7}

# The exact vocabulary 08_overall.txt gives the model: "NA / Favours
# experimental / Favours comparator / Towards null / Away from null /
# Unpredictable". Validating a direction candidate against it is the same
# principle as parser._normalize_judgment validating against low/some
# concerns/high -- it is what stops an unrelated sentence that happens to
# contain the word "direction" from being read as a stated value.
VALID_DIRECTIONS = {
    "na": "NA",
    "favours experimental": "Favours experimental",
    "favors experimental": "Favours experimental",
    "favours comparator": "Favours comparator",
    "favors comparator": "Favours comparator",
    "towards null": "Towards null",
    "toward null": "Towards null",
    "away from null": "Away from null",
    "unpredictable": "Unpredictable",
}


def _get_content(response_json):
    if response_json is None:
        return None
    try:
        content = response_json["choices"][0]["message"]["content"]
    except (KeyError, IndexError, TypeError):
        return None
    return content if isinstance(content, str) and content.strip() else None


def _is_judgment_label(text):
    lowered = text.lower()
    return "judg" in lowered or "risk of bias" in lowered or "risk-of-bias" in lowered


def _is_direction_label(text):
    return "direction" in text.lower()


def _normalize_direction(text):
    cleaned = parser._strip_markdown(text).strip().rstrip(".").strip().lower()
    return VALID_DIRECTIONS.get(cleaned)


def _classify_branch(label_text):
    lowered = label_text.lower()
    has_assign = "assign" in lowered
    has_adher = "adher" in lowered
    if has_assign and not has_adher:
        return "assignment"
    if has_adher and not has_assign:
        return "adhering"
    return None


def _candidates(content, label_ok):
    """Yield (label, value_text) for every judgment-like statement whose
    label passes label_ok(), across the three shapes already proven in
    parser.py: a table row (label in any cell, value the first cell after
    it that is itself a valid judgment), a same-line "Label: Value", or a
    heading with the value on the next non-blank line."""
    lines = content.splitlines()
    for i, line in enumerate(lines):
        cells = parser._split_table_row(line)
        if cells is not None:
            label = parser._strip_markdown(cells[0])
            if label_ok(label):
                for cell in cells[1:]:
                    if parser._normalize_judgment(cell) is not None:
                        yield label, cell
                        break
            continue

        if not label_ok(line):
            continue

        m = re.search(r":\s*(.+)$", line)
        if m and parser._strip_markdown(m.group(1)):
            yield line.strip(), m.group(1)
            continue

        # Heading with no colon+value on the same line, e.g.
        # "### Overall Risk-of-Bias Judgement" followed by "- **Low**".
        for next_line in lines[i + 1:]:
            cand = next_line.strip()
            if not cand:
                continue
            cleaned = re.sub(r"^[-*#\s]+", "", cand)
            # The next line can itself be a sub-label, e.g.
            # "- **Judgement:** Some concerns" -- unwrap one more layer.
            m2 = re.search(r":\s*(.+)$", cleaned)
            if m2 and parser._strip_markdown(m2.group(1)):
                yield line.strip(), m2.group(1)
            else:
                yield line.strip(), cleaned
            break


def _extract_single(content):
    """Steps 3, 5, 6, 7: exactly one domain in scope.
    Returns a normalized value, None (nothing found), or "AMBIGUOUS"
    (candidates disagree)."""
    values = {
        parser._normalize_judgment(v)
        for _, v in _candidates(content, _is_judgment_label)
        if parser._normalize_judgment(v) is not None
    }
    if len(values) == 1:
        return values.pop()
    if len(values) == 0:
        return None
    return "AMBIGUOUS"


def _extract_domain2(content):
    """Step 4: returns a list of (branch_or_None, normalized_value)."""
    out = []
    for label, value in _candidates(content, _is_judgment_label):
        normalized = parser._normalize_judgment(value)
        if normalized is not None:
            out.append((_classify_branch(label), normalized))
    return out


def _resolve_d2_earlier(branch_values):
    """Collapse step 4's branch findings into one earlier d2 value + branch."""
    if not branch_values:
        return None, None
    distinct_values = {v for _, v in branch_values}
    if len(distinct_values) > 1:
        return "AMBIGUOUS", None
    value = distinct_values.pop()
    tagged_branches = {b for b, _ in branch_values if b is not None}
    branch = tagged_branches.pop() if len(tagged_branches) == 1 else None
    return value, branch


def _extract_step8(content):
    """Step 8: returns (overall_value, direction_value), each a normalized
    value, None, or "AMBIGUOUS"."""
    overall_values = {
        parser._normalize_judgment(v)
        for _, v in _candidates(content, parser._is_overall_verdict_label)
        if parser._normalize_judgment(v) is not None
    }
    if len(overall_values) == 1:
        overall = overall_values.pop()
    elif len(overall_values) == 0:
        overall = None
    else:
        overall = "AMBIGUOUS"

    direction_values = {
        _normalize_direction(v)
        for _, v in _candidates(content, _is_direction_label)
        if _normalize_direction(v) is not None
    }
    if len(direction_values) == 1:
        direction = direction_values.pop()
    elif len(direction_values) == 0:
        direction = None
    else:
        direction = "AMBIGUOUS"

    return overall, direction


def _resolve_field(base_step_number, earlier_value, p9_value, is_direction=False):
    def eq(a, b):
        if is_direction:
            return a.strip().lower() == b.strip().lower()
        return a == b

    if p9_value is not None and p9_value != "AMBIGUOUS":
        if earlier_value is None:
            return p9_value, f"stated at prompt 9 only (not stated at prompt {base_step_number})"
        if earlier_value == "AMBIGUOUS":
            return p9_value, f"prompt {base_step_number} was ambiguous; resolved by prompt 9 value"
        if eq(earlier_value, p9_value):
            return p9_value, "confirmed at prompt 9"
        return p9_value, f"revised at prompt 9 from {earlier_value} to {p9_value}"

    if earlier_value is None:
        return None, f"no value stated at prompt {base_step_number} or prompt 9"
    if earlier_value == "AMBIGUOUS":
        return None, f"ambiguous: prompt {base_step_number} stated two different values, prompt 9 did not restate"
    return earlier_value, f"from prompt {base_step_number}, not restated"


class TaneriResultResolver:
    """Judgment Builder: resolves one AIResult from all nine prompt steps."""

    def resolve(self, step_responses):
        """step_responses: {step_number: response_json_or_None} for steps
        3-9, each a full stored raw_response, already JSON-decoded.

        Returns d1..d5, overall, direction_of_bias,
        selected_effect_of_interest, parse_status, and resolution_notes
        (one "field: note; field: note; ..." string covering every field,
        not just problems).
        """
        p9 = parser.parse_prompt9_response(step_responses.get(9) or {})
        p9_content = _get_content(step_responses.get(9))

        resolved = {}
        notes = {}

        for field, step_no in SINGLE_DOMAIN_STEP.items():
            content = _get_content(step_responses.get(step_no))
            earlier = _extract_single(content) if content is not None else None
            value, note = _resolve_field(step_no, earlier, p9[field])
            resolved[field] = value
            notes[field] = note

        content4 = _get_content(step_responses.get(4))
        branch_values = _extract_domain2(content4) if content4 is not None else []
        earlier_d2, earlier_branch = _resolve_d2_earlier(branch_values)
        d2_value, d2_note = _resolve_field(4, earlier_d2, p9["d2"])
        resolved["d2"] = d2_value
        notes["d2"] = d2_note

        # selected_effect_of_interest: prefer a branch tag on prompt 9's own
        # d2 row/label (scanned the same way as prompt 4's), then
        # parser.py's phrase-based guess, then prompt 4's tag if prompt 4
        # was unambiguous. An untagged d2 value is still a valid d2 -- this
        # only ever affects selected_effect_of_interest, never d2 itself.
        p9_branch_values = _extract_domain2(p9_content) if p9_content is not None else []
        p9_tagged_branches = {b for b, _ in p9_branch_values if b is not None}
        if len(p9_tagged_branches) == 1:
            resolved["selected_effect_of_interest"] = p9_tagged_branches.pop()
            notes["selected_effect_of_interest"] = "named at prompt 9 (its own d2 row is tagged)"
        elif p9["selected_effect_of_interest"] in ("assignment", "adhering"):
            resolved["selected_effect_of_interest"] = p9["selected_effect_of_interest"]
            notes["selected_effect_of_interest"] = "named at prompt 9 (phrase match)"
        elif earlier_branch is not None:
            resolved["selected_effect_of_interest"] = earlier_branch
            notes["selected_effect_of_interest"] = "named at prompt 4, not restated"
        else:
            resolved["selected_effect_of_interest"] = "unknown"
            notes["selected_effect_of_interest"] = "no response ever named a branch"

        content8 = _get_content(step_responses.get(8))
        earlier_overall, earlier_direction = (
            _extract_step8(content8) if content8 is not None else (None, None)
        )

        overall_value, overall_note = _resolve_field(8, earlier_overall, p9["overall"])
        resolved["overall"] = overall_value
        notes["overall"] = overall_note

        direction_value, direction_note = _resolve_field(
            8, earlier_direction, p9["direction_of_bias"], is_direction=True
        )
        resolved["direction_of_bias"] = direction_value
        notes["direction_of_bias"] = direction_note

        domain_fields = ("d1", "d2", "d3", "d4", "d5", "overall")
        n_found = sum(1 for f in domain_fields if resolved[f] is not None)
        if n_found == 0:
            parse_status = "failed"
        elif n_found == len(domain_fields):
            parse_status = "success"
        else:
            parse_status = "partial"

        note_order = ("d1", "d2", "d3", "d4", "d5", "overall", "direction_of_bias", "selected_effect_of_interest")
        # Individual notes can themselves contain "; " (e.g. "prompt 4 was
        # ambiguous; resolved by prompt 9 value"), so the joined string is
        # for storage/display only -- callers that need one field's note
        # back out should read field_notes, not re-split resolution_notes.
        resolution_notes = "; ".join(f"{field}: {notes[field]}" for field in note_order)

        return {
            "d1": resolved["d1"], "d2": resolved["d2"], "d3": resolved["d3"],
            "d4": resolved["d4"], "d5": resolved["d5"], "overall": resolved["overall"],
            "direction_of_bias": resolved["direction_of_bias"],
            "selected_effect_of_interest": resolved["selected_effect_of_interest"],
            "parse_status": parse_status,
            "resolution_notes": resolution_notes,
            "field_notes": dict(notes),
        }
