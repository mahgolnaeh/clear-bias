"""TaneriResponseParser: turns the Prompt 9 response into structured fields.

Rule-based only. Reads model output, never calls the model, and never
reads HumanGoldAssessment -- this module has no database access at all.
Ambiguous or missing values stay None; nothing is guessed.
"""

import re

VALID_JUDGMENTS = {"low": "low", "some concerns": "some_concerns", "high": "high"}

DIRECTION_OF_BIAS_LINE = re.compile(r"direction of bias[^:\n]*:\s*(.+)", re.IGNORECASE)
ASSIGNMENT_PHRASE = re.compile(r"effect of assignment to intervention", re.IGNORECASE)
ADHERING_PHRASE = re.compile(r"effect of adhering to intervention", re.IGNORECASE)


def _strip_markdown(text):
    return re.sub(r"\*+", "", text).strip()


def _normalize_judgment(text):
    cleaned = _strip_markdown(text).lower()
    # "Low Risk" / "High Risk" are the same judgment as "Low" / "High" in
    # standard RoB 2 phrasing; "Some concerns" has no such suffix.
    cleaned = re.sub(r"\s+risk$", "", cleaned).strip()
    return VALID_JUDGMENTS.get(cleaned)


def _split_table_row(line):
    if line.count("|") < 2:
        return None
    cells = [c.strip() for c in line.strip().split("|")]
    cells = [c for c in cells if c != ""]
    return cells if len(cells) >= 2 else None


def _iter_domain_candidates(content, n):
    # Matches "Domain N" (word form) or a bare "N." label such as
    # "1. Bias arising from the randomization process" -- the negative
    # lookahead excludes signalling-question numbers like "1.1", "1.2".
    domain_pattern = re.compile(rf"(?:domain\s*{n}\b|^\s*{n}\.(?!\d))", re.IGNORECASE)
    plain_line_pattern = re.compile(rf"^\s*\**\s*domain\s*{n}\b[^:\n]*:\s*(.+)$", re.IGNORECASE)
    for line in content.splitlines():
        cells = _split_table_row(line)
        if cells is not None:
            # The domain reference can be in any cell (e.g. a generic label
            # cell like "Risk of Bias Judgement" with "Overall for Domain 1"
            # one cell over). Once a row is identified as domain N's, only
            # cells that are themselves a whole valid judgment are yielded,
            # so a reason or question cell is never mistaken for one.
            if any(domain_pattern.search(_strip_markdown(cell)) for cell in cells):
                for cell in cells[1:]:
                    if _normalize_judgment(cell) is not None:
                        yield cell
            continue
        m = plain_line_pattern.match(line)
        if m:
            yield m.group(1)


def _extract_domain_judgment(content, n):
    candidates = [_normalize_judgment(c) for c in _iter_domain_candidates(content, n)]
    distinct = {c for c in candidates if c is not None}
    if len(distinct) == 1:
        return distinct.pop(), None
    if not candidates:
        return None, f"no Domain {n} judgment line found"
    if not distinct:
        return None, f"Domain {n} line found but judgment value not recognized"
    return None, f"Domain {n} matched multiple lines with different judgments"


def _is_overall_verdict_label(text):
    # "Overall Risk of Bias", "Overall Risk-of-Bias Judgement", and
    # "Overall Bias Judgement" are all the same field in different
    # phrasing. "Overall Predicted Direction of Bias" is a different
    # field entirely and must not be matched here.
    lowered = text.lower()
    if "overall" not in lowered or "direction" in lowered:
        return False
    return "judg" in lowered or "risk of bias" in lowered or "risk-of-bias" in lowered


def _iter_overall_candidates(content):
    lines = content.splitlines()
    for i, line in enumerate(lines):
        cells = _split_table_row(line)
        if cells is not None:
            label = _strip_markdown(cells[0])
            if _is_overall_verdict_label(label) and len(cells) >= 2:
                yield cells[1]
            continue

        if not _is_overall_verdict_label(line):
            continue

        m = re.search(r":\s*(.+)$", line)
        if m and m.group(1).strip():
            yield m.group(1)
            continue

        # A heading line with no colon+value on the same line, e.g.
        # "### Overall Risk-of-Bias Judgement" followed by "- **Low**".
        for next_line in lines[i + 1:]:
            candidate = next_line.strip()
            if candidate:
                yield re.sub(r"^[-*#\s]+", "", candidate)
                break


def _extract_overall_judgment(content):
    candidates = [_normalize_judgment(c) for c in _iter_overall_candidates(content)]
    distinct = {c for c in candidates if c is not None}
    if len(distinct) == 1:
        return distinct.pop(), None
    if not candidates:
        return None, "no overall judgment line found"
    if not distinct:
        return None, "overall judgment line found but value not recognized"
    return None, "multiple overall judgment lines with different values"


def _extract_direction_of_bias(content):
    for line in content.splitlines():
        m = DIRECTION_OF_BIAS_LINE.search(line)
        if m:
            value = _strip_markdown(m.group(1))
            if value:
                return value
    return None


def _extract_effect_of_interest(content):
    has_assignment = bool(ASSIGNMENT_PHRASE.search(content))
    has_adhering = bool(ADHERING_PHRASE.search(content))

    if has_assignment and has_adhering:
        return "unknown", (
            'both "effect of assignment to intervention" and '
            '"effect of adhering to intervention" are present'
        )
    if has_assignment:
        return "assignment", None
    if has_adhering:
        return "adhering", None
    return "unknown", (
        'neither "effect of assignment to intervention" nor '
        '"effect of adhering to intervention" is present'
    )


def parse_prompt9_response(response_json):
    """response_json is the full stored raw_response, already JSON-decoded."""
    try:
        content = response_json["choices"][0]["message"]["content"]
    except (KeyError, IndexError, TypeError) as exc:
        return _failed_result(f"could not read choices[0].message.content: {exc}")

    if not isinstance(content, str) or not content.strip():
        return _failed_result("choices[0].message.content is empty or not text")

    notes = []
    domains = {}
    for n in range(1, 6):
        value, note = _extract_domain_judgment(content, n)
        domains[f"d{n}"] = value
        if note:
            notes.append(note)

    overall, overall_note = _extract_overall_judgment(content)
    if overall_note:
        notes.append(overall_note)

    selected_effect_of_interest, effect_note = _extract_effect_of_interest(content)
    if effect_note:
        notes.append(effect_note)

    extracted = list(domains.values()) + [overall]
    n_found = sum(1 for v in extracted if v is not None)
    if n_found == 0:
        parse_status = "failed"
    elif n_found == len(extracted):
        parse_status = "success"
    else:
        parse_status = "partial"

    return {
        **domains,
        "overall": overall,
        "direction_of_bias": _extract_direction_of_bias(content),
        "selected_effect_of_interest": selected_effect_of_interest,
        "parse_status": parse_status,
        "parser_notes": "; ".join(notes) if notes else None,
    }


def _failed_result(note):
    return {
        "d1": None, "d2": None, "d3": None, "d4": None, "d5": None, "overall": None,
        "direction_of_bias": None, "selected_effect_of_interest": None,
        "parse_status": "failed", "parser_notes": note,
    }
