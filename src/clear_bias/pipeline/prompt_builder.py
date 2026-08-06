"""TaneriSequentialPromptBuilder: builds the nine rendered Taneri prompts.

Never calls the model. Loads the prompt version, verifies the prompt file
checksums against prompt_manifest.json, fills the placeholders named in
the manifest, and returns the ordered prompt sequence.
"""

import hashlib
import json
import pathlib


class PromptManifestError(Exception):
    """The prompt files or their checksums do not match the manifest."""


class PlaceholderError(Exception):
    """A placeholder token did not occur the expected number of times."""


def _sha256(path):
    digest = hashlib.sha256()
    with open(path, "rb") as f:
        for chunk in iter(lambda: f.read(65536), b""):
            digest.update(chunk)
    return digest.hexdigest()


def _step_name(filename):
    stem = pathlib.Path(filename).stem
    return stem.split("_", 1)[1]


class TaneriSequentialPromptBuilder:
    def __init__(self, prompt_dir):
        self.prompt_dir = pathlib.Path(prompt_dir)
        manifest_path = self.prompt_dir / "prompt_manifest.json"
        self.manifest = json.loads(manifest_path.read_text(encoding="utf-8"))

    def verify(self):
        for filename, expected in self.manifest["file_checksums"].items():
            path = self.prompt_dir / filename
            if not path.is_file():
                raise PromptManifestError(f"missing prompt file: {filename}")
            actual = _sha256(path)
            if actual != expected:
                raise PromptManifestError(
                    f"checksum mismatch for {filename}: expected {expected}, got {actual}"
                )

    def build(self, case_fields):
        placeholders = self.manifest.get("placeholders", {})
        prompts = []
        for step_number, filename in enumerate(self.manifest["ordered_files"], start=1):
            text = (self.prompt_dir / filename).read_text(encoding="utf-8")
            for entry in placeholders.get(filename, []):
                token = entry["token"]
                occurrences = entry["occurrences"]
                fill_from = entry["fill_from"]
                actual_occurrences = text.count(token)
                if actual_occurrences != occurrences:
                    raise PlaceholderError(
                        f"{filename}: expected {token!r} to occur {occurrences} time(s), "
                        f"found {actual_occurrences}"
                    )
                text = text.replace(token, case_fields[fill_from])
            prompts.append(
                {"step_number": step_number, "step_name": _step_name(filename), "text": text}
            )
        return prompts
