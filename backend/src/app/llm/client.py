from __future__ import annotations

import asyncio
from collections.abc import AsyncIterator

import litellm
from litellm import acompletion

from app.circuit_breaker import get_breaker
from app.config.settings import settings

# Configure LiteLLM to use OpenRouter
litellm.api_base = settings.llm.base_url
litellm.api_key = settings.llm.openrouter_api_key_str

_BREAKER_NAME = "openrouter"


async def chat_completion(
    messages: list[dict],
    model: str | None = None,
    temperature: float = 0.1,
    max_tokens: int = 2048,
    stream: bool = False,
) -> str | AsyncIterator[str]:
    """
    Send a chat completion via OpenRouter/LiteLLM.
    Falls back to FALLBACK_LLM_MODEL if the primary model fails.
    """
    breaker = get_breaker(_BREAKER_NAME)
    if not breaker.allow_request():
        raise RuntimeError(f"Circuit breaker OPEN for {_BREAKER_NAME}")

    primary = model or settings.llm.default_model
    fallback = settings.llm.fallback_model

    for attempt, current_model in enumerate([primary, fallback]):
        try:
            response = await asyncio.wait_for(
                acompletion(
                    model=current_model,
                    messages=messages,
                    temperature=temperature,
                    max_tokens=max_tokens,
                    stream=stream,
                    api_base=settings.llm.base_url,
                    api_key=settings.llm.openrouter_api_key_str,
                ),
                timeout=settings.llm.timeout,
            )
            breaker.record_success()

            if stream:
                return _stream_tokens(response)

            return response.choices[0].message.content or ""

        except Exception as exc:
            if attempt == 0:
                # First attempt failed — try fallback
                continue
            breaker.record_failure()
            raise RuntimeError(f"LLM call failed on both models: {exc}") from exc

    raise RuntimeError("Unreachable")


async def _stream_tokens(response: object) -> AsyncIterator[str]:  # type: ignore[misc]
    async for chunk in response:  # type: ignore[union-attr]
        delta = chunk.choices[0].delta.content
        if delta:
            yield delta
