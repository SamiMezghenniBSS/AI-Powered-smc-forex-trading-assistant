from app.agent.providers.errors import (
    LLMConfigurationError,
    LLMProviderError,
    LLMResponseError,
    LLMTimeoutError,
)


class OpenAIProvider:
    def __init__(
        self,
        api_key: str | None,
        model: str,
        timeout_seconds: float,
    ) -> None:
        self._api_key = api_key
        self._model = model
        self._timeout_seconds = timeout_seconds

    async def complete(self, system_prompt: str, evidence_json: str) -> str:
        if not self._api_key:
            raise LLMConfigurationError(
                "OPENAI_API_KEY is required when LLM_PROVIDER=openai."
            )

        try:
            from openai import (
                APIConnectionError,
                APIStatusError,
                APITimeoutError,
                AsyncOpenAI,
            )
        except ImportError as exc:
            raise LLMConfigurationError(
                'Install the optional AI dependency with "pip install -e .[ai-openai]".'
            ) from exc

        try:
            async with AsyncOpenAI(
                api_key=self._api_key,
                timeout=self._timeout_seconds,
            ) as client:
                response = await client.chat.completions.create(
                    model=self._model,
                    messages=[
                        {"role": "system", "content": system_prompt},
                        {"role": "user", "content": evidence_json},
                    ],
                    response_format={"type": "json_object"},
                )
        except APITimeoutError as exc:
            raise LLMTimeoutError("The configured AI provider timed out.") from exc
        except APIConnectionError as exc:
            raise LLMProviderError(
                "The configured AI provider could not be reached."
            ) from exc
        except APIStatusError as exc:
            raise LLMProviderError(
                f"The configured AI provider returned HTTP {exc.status_code}."
            ) from exc
        except TimeoutError as exc:
            raise LLMTimeoutError("The configured AI provider timed out.") from exc

        if not response.choices:
            raise LLMResponseError("The configured AI provider returned no choices.")
        content = response.choices[0].message.content
        if not content:
            raise LLMResponseError("The configured AI provider returned no text.")
        return content
