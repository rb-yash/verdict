class LLMUnavailableError(Exception):
    """All LLM providers failed for a task."""


class LLMResponseParseError(Exception):
    """LLM returned a response that could not be parsed into the expected type."""
