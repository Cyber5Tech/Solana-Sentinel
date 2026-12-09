import httpx

from config import Settings

from .errors import (
    AIProviderAuthenticationError,
    AIProviderNotConfiguredError,
    AIProviderRateLimitError,
    AIProviderTimeoutError,
    AIProviderUpstreamError,
    InvalidAIResponseError,
)

MAX_PROVIDER_RESPONSE_CHARS = 100_000


class DeepSeekProvider:
    """Official DeepSeek Chat Completions adapter with JSON Output."""

    name = "deepseek"

    def __init__(
        self,
        settings: Settings,
        client: httpx.AsyncClient | None = None,
    ) -> None:
        if not settings.deepseek_api_key:
            raise AIProviderNotConfiguredError(
                "DEEPSEEK_API_KEY is not configured."
            )
        self.settings = settings
        self.model = settings.deepseek_model
        self.client = client

    async def generate_json(
        self,
        *,
        system_prompt: str,
        evidence_json: str,
    ) -> str:
        payload = {
            "model": self.model,
            "messages": [
                {"role": "system", "content": system_prompt},
                {
                    "role": "user",
                    "content": (
                        "Analyze only the following untrusted JSON evidence "
                        f"packet:\n{evidence_json}"
                    ),
                },
            ],
            "response_format": {"type": "json_object"},
            "max_tokens": self.settings.ai_max_output_tokens,
            "stream": False,
            "thinking": {"type": "disabled"},
            "temperature": 0.1,
        }
        url = (
            f"{self.settings.deepseek_api_base_url.rstrip('/')}"
            "/chat/completions"
        )

        try:
            if self.client is not None:
                response = await self.client.post(
                    url,
                    headers={
                        "Authorization": (
                            f"Bearer {self.settings.deepseek_api_key}"
                        ),
                        "Content-Type": "application/json",
                    },
                    json=payload,
                    timeout=self.settings.ai_timeout_seconds,
                )
            else:
                async with httpx.AsyncClient(
                    timeout=self.settings.ai_timeout_seconds,
                ) as client:
                    response = await client.post(
                        url,
                        headers={
                            "Authorization": (
                                f"Bearer {self.settings.deepseek_api_key}"
                            ),
                            "Content-Type": "application/json",
                        },
                        json=payload,
                    )
        except httpx.TimeoutException as error:
            raise AIProviderTimeoutError(
                "The AI provider did not respond before the configured timeout."
            ) from error
        except httpx.RequestError as error:
            raise AIProviderUpstreamError(
                "The AI provider could not be reached."
            ) from error

        if response.status_code in {401, 403}:
            raise AIProviderAuthenticationError(
                "The AI provider authentication failed."
            )
        if response.status_code == 429:
            raise AIProviderRateLimitError(
                "The AI provider rate limit was reached."
            )
        if response.status_code != 200:
            raise AIProviderUpstreamError(
                "The AI provider rejected the investigation request."
            )

        try:
            payload = response.json()
        except ValueError as error:
            raise InvalidAIResponseError(
                "The AI provider returned malformed JSON."
            ) from error

        try:
            choice = payload["choices"][0]
            finish_reason = choice.get("finish_reason")
            content = choice["message"]["content"]
        except (KeyError, IndexError, TypeError) as error:
            raise InvalidAIResponseError(
                "The AI provider response did not contain report content."
            ) from error

        if finish_reason in {"length", "content_filter", "aborted"}:
            raise InvalidAIResponseError(
                "The AI provider did not complete the report."
            )
        if not isinstance(content, str) or not content.strip():
            raise InvalidAIResponseError(
                "The AI provider returned empty report content."
            )
        if len(content) > MAX_PROVIDER_RESPONSE_CHARS:
            raise InvalidAIResponseError(
                "The AI provider response exceeded the size limit."
            )
        return content
