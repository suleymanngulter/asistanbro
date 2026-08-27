"""OpenRouter provider implementation."""

import os
from typing import Dict, List, Optional, Any
from openai import OpenAI
from .base_provider import BaseProvider
from .types import GenerateResult, TokenUsage, usage_from_texts


class OpenRouterProvider(BaseProvider):
    name = "openrouter"
    supports_usage = True
    SUPPORTED_MODELS = ["stealth/ox-alpha"]
    DEFAULT_MODEL = "stealth/ox-alpha"
    BASE_URL = "https://openrouter.ai/api/v1"

    def __init__(self, api_key=None, config=None):
        if api_key is None:
            api_key = os.getenv("OPENROUTER_API_KEY")
        super().__init__(api_key, config)
        self.client = (
            OpenAI(base_url=self.BASE_URL, api_key=self.api_key)
            if self.api_key
            else None
        )

    def validate_config(self) -> bool:
        if not self.api_key:
            raise ValueError("OPENROUTER_API_KEY is required.")
        return True

    def get_models(self) -> List[str]:
        return self.SUPPORTED_MODELS.copy()

    def generate_response(
        self,
        prompt,
        system_message=None,
        context=None,
        model=None,
        **kwargs,
    ) -> GenerateResult:
        if not self.client:
            raise ValueError("OpenRouter client not initialized. Check API key.")

        model = model or self.config.get("model") or self.DEFAULT_MODEL
        messages = []
        if system_message:
            messages.append({"role": "system", "content": system_message})
        user_content = (
            f"Context: {context}\nQuestion: {prompt}" if context else prompt
        )
        messages.append({"role": "user", "content": user_content})

        completion = self.client.chat.completions.create(
            model=model,
            messages=messages,
            temperature=kwargs.get(
                "temperature", self.config.get("temperature", 0.7)
            ),
            max_tokens=kwargs.get(
                "max_tokens", self.config.get("max_tokens", 2048)
            ),
        )
        text = completion.choices[0].message.content or ""
        if getattr(completion, "usage", None):
            usage = TokenUsage(
                prompt_tokens=int(completion.usage.prompt_tokens or 0),
                completion_tokens=int(completion.usage.completion_tokens or 0),
            )
            return GenerateResult(
                text=text,
                usage=usage,
                estimated=False,
                provider=self.name,
                model_name=model,
            )
        usage = usage_from_texts(user_content, text)
        return GenerateResult(
            text=text,
            usage=usage,
            estimated=True,
            provider=self.name,
            model_name=model,
        )
