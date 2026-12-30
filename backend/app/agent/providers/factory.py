from app.agent.providers.disabled import DisabledLLMProvider
from app.agent.providers.interface import LLMProvider
from app.agent.providers.openai import OpenAIProvider
from app.core.config import Settings


def create_llm_provider(settings: Settings) -> LLMProvider:
    if settings.llm_provider == "openai":
        api_key = (
            settings.openai_api_key.get_secret_value()
            if settings.openai_api_key is not None
            else None
        )
        return OpenAIProvider(
            api_key=api_key,
            model=settings.llm_model,
            timeout_seconds=settings.llm_timeout_seconds,
        )
    return DisabledLLMProvider()
