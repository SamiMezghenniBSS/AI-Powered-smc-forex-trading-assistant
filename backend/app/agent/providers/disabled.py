from app.agent.providers.errors import LLMConfigurationError


class DisabledLLMProvider:
    async def complete(self, system_prompt: str, evidence_json: str) -> str:
        del system_prompt, evidence_json
        raise LLMConfigurationError(
            "AI analysis is disabled. Configure LLM_PROVIDER and its credentials."
        )
