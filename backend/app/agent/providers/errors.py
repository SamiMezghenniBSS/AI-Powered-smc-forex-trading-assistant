class LLMProviderError(RuntimeError):
    """A sanitized error raised by an LLM provider."""


class LLMConfigurationError(LLMProviderError):
    """The selected provider is not configured or installed."""


class LLMTimeoutError(LLMProviderError):
    """The configured provider did not respond before its deadline."""


class LLMResponseError(LLMProviderError):
    """The provider response could not be validated."""
