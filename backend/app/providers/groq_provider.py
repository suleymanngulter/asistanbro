"""Groq provider implementation."""

import os
from typing import Dict, List, Optional, Any
from groq import Groq
from .base_provider import BaseProvider
from .types import GenerateResult, TokenUsage, usage_from_texts


class GroqProvider(BaseProvider):
    """Groq AI provider implementation."""

    name = "groq"
    supports_usage = True

    SUPPORTED_MODELS = [
        "llama-3.3-70b-versatile",
        "llama-3.1-70b-versatile",
        "llama-3.1-8b-instant",
        "mixtral-8x7b-32768",
        "gemma-7b-it"
    ]

    DEFAULT_MODEL = "llama-3.3-70b-versatile"

    def __init__(
        self,
        api_key: Optional[str] = None,
        config: Optional[Dict[str, Any]] = None,
    ):
        if api_key is None:
            api_key = os.getenv("GROQ_API_KEY")

        super().__init__(api_key, config)
        self.client = Groq(api_key=self.api_key) if self.api_key else None

    def validate_config(self) -> bool:
        if not self.api_key:
            raise ValueError(
                "Groq API key is required. Set GROQ_API_KEY environment variable "
                "or pass api_key parameter."
            )
        return True

    def get_models(self) -> List[str]:
        return self.SUPPORTED_MODELS.copy()

    def generate_response(
        self,
        prompt: str,
        system_message: Optional[str] = None,
        context: Optional[str] = None,
        model: Optional[str] = None,
        **kwargs
    ) -> GenerateResult:
        if not self.client:
            raise ValueError("Groq client not initialized. Check API key.")

        model = model or self.config.get("model") or self.DEFAULT_MODEL

        messages = []
        if system_message:
            messages.append({"role": "system", "content": system_message})

        user_content = prompt
        if context:
            user_content = f"Context: {context}\nQuestion: {prompt}"
        messages.append({"role": "user", "content": user_content})

        params = {
            "model": model,
            "messages": messages,
            **kwargs
        }
        if "temperature" not in params:
            params["temperature"] = self.config.get("temperature", 0.7)
        if "max_tokens" not in params:
            params["max_tokens"] = self.config.get("max_tokens", 2048)

        try:
            completion = self.client.chat.completions.create(**params)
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
        except Exception as e:
            raise Exception(f"Groq API error: {str(e)}")
