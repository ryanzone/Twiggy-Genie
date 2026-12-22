"""The one place that talks to a language model.

OpenRouter, Groq and Gemini all accept the OpenAI request format, so switching
provider means changing the base URL, key and model names in .env.
"""

import logging
from collections.abc import AsyncIterator
from dataclasses import dataclass, field

from openai import AsyncOpenAI, OpenAIError

log = logging.getLogger(__name__)


@dataclass
# The AI asking to use a tool.
class ToolCall:
    id: str
    name: str
    arguments: str  # JSON text, as the model wrote it


@dataclass
# One answer from the AI.
class LLMReply:
    text: str = ""
    tool_calls: list[ToolCall] = field(default_factory=list)
    model: str = ""
    prompt_tokens: int = 0
    completion_tokens: int = 0


# No AI model could answer.
class LLMError(Exception):
    """No model could answer. The message is safe to show the user."""


# Talks to the AI. To change company, change only settings.
class LLM:
    def __init__(self, api_key: str, base_url: str, models: list[str],
                 temperature: float = 0.0, seed: int = 7):
        self.client = AsyncOpenAI(api_key=api_key, base_url=base_url,
                                  timeout=60, max_retries=1)
        self.models = models
        self.temperature = temperature
        self.seed = seed

    # Send the chat and get the answer piece by piece.
    async def stream(self, messages: list[dict], tools: list[dict]) -> AsyncIterator:
        """Yield pieces of text as they arrive, then one final LLMReply.

        Free models are often busy, so the next model in the list is tried, but
        only while nothing has been shown to the user yet.
        """
        failure = None
        # Try each model until one works.
        for model in self.models:
            reply = LLMReply(model=model)
            calls: dict[int, ToolCall] = {}
            try:
                chunks = await self.client.chat.completions.create(
                    model=model, messages=messages, tools=tools, stream=True,
                    temperature=self.temperature, seed=self.seed,
                    stream_options={"include_usage": True})
                # Read the answer as it arrives.
                async for chunk in chunks:
                    if chunk.usage:
                        reply.prompt_tokens = chunk.usage.prompt_tokens
                        reply.completion_tokens = chunk.usage.completion_tokens
                    if not chunk.choices:
                        continue
                    delta = chunk.choices[0].delta
                    if delta.content:
                        reply.text += delta.content
                        yield delta.content
                    # A tool call arrives in fragments, matched up by their index.
                    for part in delta.tool_calls or []:
                        call = calls.setdefault(part.index, ToolCall("", "", ""))
                        call.id = part.id or call.id
                        if part.function:
                            call.name = part.function.name or call.name
                            call.arguments += part.function.arguments or ""
            # This model failed: try the next.
            except OpenAIError as error:
                log.warning("model %s failed: %s", model, error)
                failure = error
                if reply.text:
                    break
                continue
            # Put the tool requests in order.
            reply.tool_calls = [calls[i] for i in sorted(calls)]
            if reply.text or reply.tool_calls:
                yield reply
                return
        # Explain why nothing worked.
        if "per-day" in str(failure):
            raise LLMError("The free daily limit for AI requests is used up. "
                           "Please try again tomorrow.")
        raise LLMError("The AI model is busy right now. Please try again in a minute.")
