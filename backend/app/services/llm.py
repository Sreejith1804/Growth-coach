import logging
from typing import Protocol
import httpx
from app.core.config import settings

log = logging.getLogger("coach")

class LLMProvider(Protocol):
    def complete(self, system: str, user: str) -> str: ...

class ProviderError(Exception):
    pass

class StubProvider:
    def complete(self, system: str, user: str) -> str:
        return "stub reply"

class OpenAICompatible:
    def __init__(self, url: str, key: str, model: str):
        self.url, self.key, self.model = url, key, model

    def complete(self, system: str, user: str) -> str:
        if not (self.key and self.model):
            raise ProviderError("not configured")
        r = httpx.post(self.url + "/chat/completions", timeout=30,
            headers={"Authorization": f"Bearer {self.key}"},
            json={"model": self.model, "temperature": 0.4, "messages": [
                {"role": "system", "content": system}, {"role": "user", "content": user}]})
        r.raise_for_status()
        return r.json()["choices"][0]["message"]["content"]

PROVIDERS = {
    "stub": StubProvider,
    "nim": lambda: OpenAICompatible("https://integrate.api.nvidia.com/v1", settings.nvidia_api_key, settings.nim_model),
    "groq": lambda: OpenAICompatible("https://api.groq.com/openai/v1", settings.groq_api_key, settings.groq_model),
}

class Fallback:
    def complete(self, system: str, user: str) -> str:
        for name in settings.llm_provider.split(","):
            try:
                return PROVIDERS[name.strip()]().complete(system, user)
            except (ProviderError, httpx.HTTPError, KeyError, IndexError, ValueError) as e:
                log.warning("llm provider %s failed: %s", name, type(e).__name__)
        raise ProviderError("all providers failed")

def get_llm() -> LLMProvider:
    return Fallback()
