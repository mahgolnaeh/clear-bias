"""Stage 1 -- OpenRouter PDF smoke test.

Sends Costa 2003.pdf and Prompt 1 of the Taneri sequence to openai/gpt-4o
through OpenRouter, with the PDF engine explicitly set to native. Proves
that the model receives the document before any other code is written.

A second, temporary message is sent in the same conversation asking for
the number of randomized participants (expected: 253 for Costa 2003).
This question is a smoke-test-only verification step. It is not part of
the Taneri prompt sequence and the prompt files are never modified.
"""

import base64
import json
import pathlib

import requests
from dotenv import dotenv_values

ROOT = pathlib.Path(__file__).resolve().parent.parent
OPENROUTER_URL = "https://openrouter.ai/api/v1/chat/completions"
MODEL = "openai/gpt-4o"
PDF_ENGINE = "native"
PROVIDER_ORDER = ["OpenAI"]
ALLOW_FALLBACKS = False
PROMPT_FILE = ROOT / "prompts" / "taneri_original_v1" / "01_article_intake.txt"
PDF_RELATIVE_PATH = "Win/Costa 2003.pdf"

# Smoke-test-only check, not a production prompt. Expected answer: 253.
VERIFICATION_QUESTION = (
    "What was the number of randomized participants in the attached trial?"
)


def send(messages, api_key):
    payload = {
        "model": MODEL,
        "messages": messages,
        "plugins": [{"id": "file-parser", "pdf": {"engine": PDF_ENGINE}}],
        # OpenRouter can otherwise route requests for the same model name to
        # different backend providers between calls in one conversation, and
        # not every backend preserves resent native PDF content the same way.
        # Pinning keeps every request in a run on the same provider.
        "provider": {"order": PROVIDER_ORDER, "allow_fallbacks": ALLOW_FALLBACKS},
    }
    headers = {
        "Authorization": f"Bearer {api_key}",
        # Documented header (openrouter.ai/docs/api_reference/errors-and-debugging).
        "X-OpenRouter-Experimental-Metadata": "enabled",
        # Sent alongside it: some docs pages refer to this shorter name.
        "X-OpenRouter-Metadata": "enabled",
    }
    response = requests.post(OPENROUTER_URL, headers=headers, json=payload, timeout=120)
    response.raise_for_status()
    return response.json(), payload


def report(label, data, payload):
    message = data["choices"][0]["message"]
    annotations = message.get("annotations")
    metadata = data.get("openrouter_metadata")

    print(f"=== {label} ===")
    print("request plugins block:")
    print(json.dumps(payload["plugins"], indent=2))
    print()
    print("response text:")
    print(message["content"])
    print()
    print("configured PDF engine:", payload["plugins"][0]["pdf"]["engine"])
    print("configured provider order:", payload["provider"]["order"])
    print("configured allow_fallbacks:", payload["provider"]["allow_fallbacks"])
    print("response id:", data.get("id"))
    print("model:", data.get("model"))
    print("usage:", data.get("usage"))
    print()
    print("message contains file annotations:", bool(annotations))
    if annotations:
        print("annotations:", json.dumps(annotations, indent=2))
    print()
    print("openrouter_metadata present:", bool(metadata))
    if metadata:
        print("openrouter_metadata:", json.dumps(metadata, indent=2))
        print("openrouter_metadata.pipeline:", metadata.get("pipeline"))
    print()


def main():
    env = dotenv_values(ROOT / ".env")
    api_key = env["OPENROUTER_API_KEY"]
    document_root = pathlib.Path(env["CLEAR_BIAS_DOCUMENT_ROOT"])
    if not document_root.is_absolute():
        document_root = ROOT / document_root

    pdf_path = document_root / PDF_RELATIVE_PATH
    pdf_base64 = base64.b64encode(pdf_path.read_bytes()).decode("ascii")
    prompt_text = PROMPT_FILE.read_text(encoding="utf-8")

    messages = [
        {
            "role": "user",
            "content": [
                {"type": "text", "text": prompt_text},
                {
                    "type": "file",
                    "file": {
                        "filename": pdf_path.name,
                        "file_data": f"data:application/pdf;base64,{pdf_base64}",
                    },
                },
            ],
        }
    ]

    data, payload = send(messages, api_key)
    report("Prompt 1 (article intake)", data, payload)

    messages.append(data["choices"][0]["message"])
    messages.append({"role": "user", "content": VERIFICATION_QUESTION})

    data2, payload2 = send(messages, api_key)
    report("Verification question (participant count)", data2, payload2)


if __name__ == "__main__":
    main()
