from typing import Protocol


class LLMProvider(Protocol):
    async def complete(self, system_prompt: str, evidence_json: str) -> str: ...
