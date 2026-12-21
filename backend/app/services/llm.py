from typing import Protocol
from app.core.config import settings

class LLMProvider(Protocol):
    def complete(self, system: str, user: str) -> str: ...

class StubProvider:
    def complete(self, system: str, user: str) -> str:
        return "stub reply"

PROVIDERS = {"stub": StubProvider}  # add NVIDIA NIM and Groq here

def get_llm() -> LLMProvider:
    return PROVIDERS[settings.llm_provider]()
