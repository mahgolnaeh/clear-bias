import hashlib
import json

import pytest

from clear_bias.pipeline.prompt_builder import (
    PlaceholderError,
    PromptManifestError,
    TaneriSequentialPromptBuilder,
)

FILE_1 = "01_intake.txt"
FILE_2 = "02_outcome.txt"

TEXT_1 = "Dear [Author name], welcome. Note: [Author Name] must stay as written.\n"
TEXT_2 = "You will evaluate [insert outcome]. Outcome Name: [Insert Outcome Name] stays too.\n"

PLACEHOLDERS = {
    FILE_1: [{"token": "[Author name]", "fill_from": "study_label", "occurrences": 1}],
    FILE_2: [{"token": "[insert outcome]", "fill_from": "outcome", "occurrences": 1}],
}

CASE_FIELDS = {"study_label": "Costa 2003", "outcome": "All-cause mortality"}


def _sha256(text):
    return hashlib.sha256(text.encode("utf-8")).hexdigest()


def _write_manifest(prompt_dir, checksums, placeholders):
    manifest = {
        "prompt_version": "test_v1",
        "ordered_files": [FILE_1, FILE_2],
        "file_checksums": checksums,
        "placeholders": placeholders,
    }
    (prompt_dir / "prompt_manifest.json").write_text(json.dumps(manifest), encoding="utf-8")


def _make_prompt_dir(tmp_path, text_1=TEXT_1, text_2=TEXT_2, placeholders=PLACEHOLDERS, checksums=None):
    prompt_dir = tmp_path / "prompts"
    prompt_dir.mkdir()
    (prompt_dir / FILE_1).write_text(text_1, encoding="utf-8")
    (prompt_dir / FILE_2).write_text(text_2, encoding="utf-8")

    if checksums is None:
        checksums = {FILE_1: _sha256(text_1), FILE_2: _sha256(text_2)}

    _write_manifest(prompt_dir, checksums, placeholders)
    return prompt_dir


def test_replaces_declared_placeholders(tmp_path):
    prompt_dir = _make_prompt_dir(tmp_path)
    prompts = TaneriSequentialPromptBuilder(prompt_dir).build(CASE_FIELDS)

    assert "Costa 2003" in prompts[0]["text"]
    assert "[Author name]" not in prompts[0]["text"]
    assert "All-cause mortality" in prompts[1]["text"]
    assert "[insert outcome]" not in prompts[1]["text"]


def test_preserves_other_bracketed_text(tmp_path):
    prompt_dir = _make_prompt_dir(tmp_path)
    prompts = TaneriSequentialPromptBuilder(prompt_dir).build(CASE_FIELDS)

    # Differs from the declared token only by case; must not be touched.
    assert "[Author Name]" in prompts[0]["text"]
    assert "[Insert Outcome Name]" in prompts[1]["text"]


def test_raises_when_placeholder_missing(tmp_path):
    text_1 = "Dear reviewer, no author token appears in this file.\n"
    prompt_dir = _make_prompt_dir(tmp_path, text_1=text_1)
    builder = TaneriSequentialPromptBuilder(prompt_dir)

    with pytest.raises(PlaceholderError):
        builder.build(CASE_FIELDS)


def test_raises_when_placeholder_duplicated(tmp_path):
    text_1 = "Dear [Author name], and again [Author name] appears a second time.\n"
    prompt_dir = _make_prompt_dir(tmp_path, text_1=text_1)
    builder = TaneriSequentialPromptBuilder(prompt_dir)

    with pytest.raises(PlaceholderError):
        builder.build(CASE_FIELDS)


def test_verify_stops_on_checksum_mismatch(tmp_path):
    prompt_dir = _make_prompt_dir(tmp_path)
    # Overwrite the manifest with a wrong checksum for FILE_1 only.
    bad_checksums = {FILE_1: "0" * 64, FILE_2: _sha256(TEXT_2)}
    _write_manifest(prompt_dir, bad_checksums, PLACEHOLDERS)

    builder = TaneriSequentialPromptBuilder(prompt_dir)
    with pytest.raises(PromptManifestError):
        builder.verify()
