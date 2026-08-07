"""Reads TaneriResultResolver's own recorded field_notes and reports which
step actually supplied the final value.

result_resolver.py is frozen: it returns a human-readable note per field,
not a step number. This module does not re-derive provenance by
assumption (e.g. "d1 always comes from prompt 3") -- the whole point of
the resolver is that a field's value can come from prompt 9 instead of
its own base step, and this must reflect that correctly. Every string
this module matches is one of the resolver's own exact, literal note
templates (there are 11, all covered by tests); anything else raises
rather than guessing a step number.
"""

import re

_PROMPT_9_PREFIXES = (
    "confirmed at prompt 9",
    "revised at prompt 9 from ",
    "stated at prompt 9 only",
    "named at prompt 9",
)
_PROMPT_9_SUBSTRING = "resolved by prompt 9 value"

_NO_VALUE_PREFIXES = (
    "no value stated at prompt ",
    "ambiguous: prompt ",
    "no response ever named a branch",
)

_FROM_EARLIER_STEP = re.compile(r"(?:from|named at) prompt (\d+), not restated")


class UnrecognizedResolutionNote(Exception):
    """A field_notes entry didn't match any of the resolver's known
    templates. Raised instead of guessing a source step."""


def provenance_step(field_note):
    """Returns the step number (int) the field's value came from, or None
    if no step ever stated a usable value for it."""
    if field_note.startswith(_PROMPT_9_PREFIXES) or _PROMPT_9_SUBSTRING in field_note:
        return 9

    if field_note.startswith(_NO_VALUE_PREFIXES):
        return None

    m = _FROM_EARLIER_STEP.match(field_note)
    if m:
        return int(m.group(1))

    raise UnrecognizedResolutionNote(field_note)
