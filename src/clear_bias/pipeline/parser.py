"""TaneriResponseParser: turns the Prompt 9 response into structured fields.

Rule-based only. Reads model output, never calls the model, and never
reads HumanGoldAssessment -- this module has no database access at all.
Ambiguous or missing values stay None; nothing is guessed.
"""

import re

VALID_JUDGMENTS = {"low": "low", "some concerns": "some_concerns", "high": "high"}

OVERALL_LINE = re.compile(r"overall[^:\n]*judg(?:e)?ment[^:\n]*:\s*(.+)", re.IGNORECASE)
DIRECTION_OF_BIAS_LINE = re.compile(r"direction of bias[^:\n]*:\s*(.+)", re.IGNORECASE)
ASSIGNMENT_PHRASE = re.compile(r"effect of assignment to intervention", re.IGNORECASE)
ADHERING_PHRASE = re.compile(r"effect of adhering to intervention", re.IGNORECASE)


def _strip_markdown(text):
    return re.sub(r"\*+", "", text).strip()


def _normalize_judgment(text):
    return VALID_JUDGMENTS.get(_strip_markdown(text).lower())


def _split_table_row(line):
    if line.count("|") < 2:
        return None
    cells = [c.strip() for c in line.strip().split("|")]
    cells = [c for c in cells if c != ""]
    return cells if len(cells) >= 2 else None


def _iter_domain_candidates(content, n):
    domain_pattern = re.compile(rf"domain\s*{n}\b", re.IGNORECASE)
    plain_line_pattern = re.compile(rf"^\s*\**\s*domain\s*{n}\b[^:\n]*:\s*(.+)$", re.IGNORECASE)
    for line in content.splitlines():
        cells = _split_table_row(line)
        if cells is not None:
            label = _strip_markdown(cells[0])
            if domain_pattern.search(label):
                yield cells[1]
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


def _extract_overall_judgment(content):
    candidates = [_normalize_judgment(m.group(1)) for m in
                  (OVERALL_LINE.search(line) for line in content.splitlines()) if m]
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
