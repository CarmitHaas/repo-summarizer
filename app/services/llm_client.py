import json
import logging
import os
import re

from app.errors import LLMError, MissingAPIKeyError

logger = logging.getLogger(__name__)

# Provider configurations (tried in this order)
PROVIDERS = [
    {
        "name": "nebius",
        "env_key": "NEBIUS_API_KEY",
        "base_url": "https://api.tokenfactory.nebius.com/v1",
        "model": "meta-llama/Meta-Llama-3.1-70B-Instruct",
        "type": "openai",
    },
    {
        "name": "claude",
        "env_key": "CLAUDE_API_KEY",
        "model": "claude-sonnet-4-20250514",
        "type": "anthropic",
    },
    {
        "name": "gemini",
        "env_key": "GEMINI_API_KEY",
        "base_url": "https://generativelanguage.googleapis.com/v1beta/openai/",
        "model": "gemini-2.0-flash",
        "type": "openai",
    },
]


class LLMClient:
    def __init__(self):
        self._provider_name = None
        self._provider_type = None
        self._model = None
        self._client = None

        # Auto-detect first available provider
        for provider in PROVIDERS:
            api_key = os.environ.get(provider["env_key"])
            if api_key:
                self._provider_name = provider["name"]
                self._provider_type = provider["type"]
                self._model = provider["model"]
                self._init_client(provider, api_key)
                logger.info(
                    f"Using LLM provider: {self._provider_name} "
                    f"(model: {self._model})"
                )
                return

        raise MissingAPIKeyError(
            "No LLM API key found. Set one of: "
            "NEBIUS_API_KEY, CLAUDE_API_KEY, or GEMINI_API_KEY"
        )

    def _init_client(self, provider: dict, api_key: str):
        if provider["type"] == "openai":
            from openai import AsyncOpenAI

            self._client = AsyncOpenAI(
                api_key=api_key,
                base_url=provider["base_url"],
            )
        elif provider["type"] == "anthropic":
            from anthropic import AsyncAnthropic

            self._client = AsyncAnthropic(api_key=api_key)

    async def summarize(self, system_prompt: str, user_prompt: str) -> dict:
        """Send prompts to LLM and return parsed JSON response."""
        if self._provider_type == "anthropic":
            return await self._summarize_anthropic(system_prompt, user_prompt)
        return await self._summarize_openai(system_prompt, user_prompt)

    async def _summarize_openai(
        self, system_prompt: str, user_prompt: str
    ) -> dict:
        """Send prompts via OpenAI-compatible API (Nebius, Gemini)."""
        try:
            response = await self._client.chat.completions.create(
                model=self._model,
                messages=[
                    {"role": "system", "content": system_prompt},
                    {"role": "user", "content": user_prompt},
                ],
                response_format={"type": "json_object"},
                temperature=0.3,
                max_tokens=2000,
                timeout=120.0,
            )
        except Exception as e:
            error_msg = str(e)
            if "response_format" in error_msg.lower() or "json" in error_msg.lower():
                logger.warning(
                    "JSON mode not supported, falling back to text extraction"
                )
                return await self._summarize_openai_text(system_prompt, user_prompt)
            raise LLMError(f"LLM API error: {error_msg}")

        if not response.choices:
            raise LLMError("LLM returned no choices")
        content = response.choices[0].message.content
        if not content:
            raise LLMError("LLM returned empty response")

        return self._parse_and_validate(content)

    async def _summarize_openai_text(
        self, system_prompt: str, user_prompt: str
    ) -> dict:
        """Fallback: call LLM without JSON mode and extract JSON from text."""
        try:
            response = await self._client.chat.completions.create(
                model=self._model,
                messages=[
                    {"role": "system", "content": system_prompt},
                    {"role": "user", "content": user_prompt},
                ],
                temperature=0.3,
                max_tokens=2000,
                timeout=120.0,
            )
        except Exception as e:
            raise LLMError(f"LLM API error: {e}")

        if not response.choices:
            raise LLMError("LLM returned no choices")
        content = response.choices[0].message.content
        if not content:
            raise LLMError("LLM returned empty response")

        return self._parse_and_validate(content)

    async def _summarize_anthropic(
        self, system_prompt: str, user_prompt: str
    ) -> dict:
        """Send prompts via Anthropic API (Claude)."""
        try:
            response = await self._client.messages.create(
                model=self._model,
                system=system_prompt,
                messages=[{"role": "user", "content": user_prompt}],
                temperature=0.3,
                max_tokens=2000,
            )
        except Exception as e:
            raise LLMError(f"LLM API error: {e}")

        if not response.content:
            raise LLMError("LLM returned empty response")
        content = response.content[0].text
        if not content:
            raise LLMError("LLM returned empty response")

        return self._parse_and_validate(content)

    def _parse_and_validate(self, content: str) -> dict:
        """Parse JSON from LLM response and validate required fields."""
        try:
            data = json.loads(content)
        except json.JSONDecodeError:
            match = re.search(r"\{.*\}", content, re.DOTALL)
            if not match:
                raise LLMError(
                    f"Could not parse JSON from LLM response: {content[:200]}"
                )
            try:
                data = json.loads(match.group())
            except json.JSONDecodeError:
                raise LLMError(
                    f"Extracted text is not valid JSON: {match.group()[:200]}"
                )

        if not isinstance(data, dict):
            raise LLMError(f"LLM response is not a JSON object: {type(data)}")

        missing = {"summary", "technologies", "structure"} - set(data.keys())
        if missing:
            raise LLMError(f"LLM response missing required fields: {missing}")

        if not isinstance(data["summary"], str):
            raise LLMError("'summary' must be a string")
        if not isinstance(data["technologies"], list):
            raise LLMError("'technologies' must be a list")
        if not isinstance(data["structure"], str):
            raise LLMError("'structure' must be a string")

        data["technologies"] = [str(t) for t in data["technologies"]]

        return data

    async def close(self):
        if hasattr(self._client, "close"):
            await self._client.close()
