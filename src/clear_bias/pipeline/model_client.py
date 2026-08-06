"""OpenRouterModelClient: sends chat completion requests to OpenRouter.

Knows nothing about RoB 2, prompts, steps, or the database. It sends
whatever message history it is given and returns the raw response.
"""

import requests

OPENROUTER_URL = "https://openrouter.ai/api/v1/chat/completions"


class OpenRouterModelClient:
    def __init__(self, api_key, model, pdf_engine, provider_order, allow_fallbacks, timeout=120):
        self.api_key = api_key
        self.model = model
        self.pdf_engine = pdf_engine
        self.provider_order = provider_order
        self.allow_fallbacks = allow_fallbacks
        self.timeout = timeout

    def send(self, messages):
        payload = {
            "model": self.model,
            "messages": messages,
            "plugins": [{"id": "file-parser", "pdf": {"engine": self.pdf_engine}}],
            "provider": {"order": self.provider_order, "allow_fallbacks": self.allow_fallbacks},
        }
        headers = {"Authorization": f"Bearer {self.api_key}"}
        response = requests.post(OPENROUTER_URL, headers=headers, json=payload, timeout=self.timeout)
        response.raise_for_status()
        return response.json()
