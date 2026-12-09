import asyncio
from dataclasses import dataclass
from typing import Sequence

from langchain_core.messages import BaseMessage, HumanMessage, SystemMessage
from langchain_core.tools import BaseTool
from langchain_openai import ChatOpenAI
from openai import APITimeoutError, OpenAIError

from app.core.config import Settings


class LLMProviderError(Exception):
    def __init__(self, code: str) -> None:
        super().__init__(code)
        self.code = code


@dataclass(frozen=True)
class LLMResult:
    text: str
    input_tokens: int
    output_tokens: int
    message: BaseMessage


class LLMProvider:
    """OpenAI-compatible LLM contract used by AI workflows."""

    async def complete(
        self, *, system: str, prompt: str, tools: Sequence[BaseTool] | None = None
    ) -> LLMResult:
        raise NotImplementedError

    async def complete_messages(
        self, *, messages: list[BaseMessage], tools: Sequence[BaseTool] | None = None
    ) -> LLMResult:
        raise NotImplementedError


class GroqOpenAIProvider(LLMProvider):
    """Groq OpenAI-compatible provider with bounded timeout and sanitized errors."""

    def __init__(self, settings: Settings) -> None:
        if settings.groq_api_key is None or not settings.groq_api_key.get_secret_value().strip():
            raise LLMProviderError("provider_not_configured")
        self._settings = settings
        self._model = ChatOpenAI(
            api_key=settings.groq_api_key.get_secret_value(),
            base_url=settings.groq_base_url,
            model=settings.groq_model,
            temperature=0.2,
            timeout=settings.ai_request_timeout_seconds,
            max_retries=0,
            max_tokens=settings.ai_max_output_tokens,
        )

    async def complete(
        self, *, system: str, prompt: str, tools: Sequence[BaseTool] | None = None
    ) -> LLMResult:
        return await self.complete_messages(
            messages=[SystemMessage(content=system), HumanMessage(content=prompt)],
            tools=tools,
        )

    async def complete_messages(
        self, *, messages: list[BaseMessage], tools: Sequence[BaseTool] | None = None
    ) -> LLMResult:
        model = self._model.bind_tools(list(tools)) if tools else self._model
        try:
            response = await asyncio.wait_for(
                model.ainvoke(messages),
                timeout=self._settings.ai_request_timeout_seconds,
            )
        except (asyncio.TimeoutError, APITimeoutError):
            raise LLMProviderError("provider_timeout") from None
        except OpenAIError:
            raise LLMProviderError("provider_error") from None

        usage = getattr(response, "usage_metadata", None) or {}
        if not usage:
            usage = response.response_metadata.get("token_usage", {})
        content = response.content
        if isinstance(content, str):
            text = content
        else:
            text = "\n".join(
                str(part.get("text", ""))
                for part in content
                if isinstance(part, dict) and part.get("type") == "text"
            )
        return LLMResult(
            text=text,
            input_tokens=int(usage.get("input_tokens", usage.get("prompt_tokens", 0))),
            output_tokens=int(
                usage.get("output_tokens", usage.get("completion_tokens", 0))
            ),
            message=response,
        )
