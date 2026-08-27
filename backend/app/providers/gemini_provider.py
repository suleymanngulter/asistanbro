"""Google Gemini provider implementation."""

import os
from typing import Dict, List, Optional, Any
from google import genai
from .base_provider import BaseProvider
from .types import GenerateResult, TokenUsage, usage_from_texts


class GeminiProvider(BaseProvider):
    """Google Gemini AI provider implementation."""

    name = "gemini"
    supports_usage = True

    SUPPORTED_MODELS = [
        "gemini-2.0-flash-exp",
        "gemini-1.5-pro",
        "gemini-1.5-flash",
        "gemini-1.0-pro"
    ]

    DEFAULT_MODEL = "gemini-1.5-flash"

    def __init__(
        self,
        api_key: Optional[str] = None,
        config: Optional[Dict[str, Any]] = None,
    ):
        if api_key is None:
            api_key = os.getenv("GEMINI_API_KEY")

        super().__init__(api_key, config)
        self.client = genai.Client(api_key=self.api_key) if self.api_key else None

    def validate_config(self) -> bool:
        if not self.api_key:
            raise ValueError(
                "Gemini API key is required. Set GEMINI_API_KEY environment "
                "variable or pass api_key parameter."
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
            raise ValueError("Gemini client not initialized. Check API key.")

        model = model or self.config.get("model") or self.DEFAULT_MODEL

        full_prompt = ""
        if system_message:
            full_prompt += f"{system_message}\n\n"
        if context:
            full_prompt += f"Context: {context}\n\n"
        full_prompt += f"Question: {prompt}"

        try:
            response = self.client.models.generate_content(
                model=model,
                contents=full_prompt,
                config=kwargs if kwargs else None,
            )
            text = response.text or ""
            meta = getattr(response, "usage_metadata", None)
            if meta is not None:
                prompt_tokens = int(
                    getattr(meta, "prompt_token_count", None)
                    or getattr(meta, "input_tokens", 0)
                    or 0
                )
                completion_tokens = int(
                    getattr(meta, "candidates_token_count", None)
                    or getattr(meta, "output_tokens", 0)
                    or 0
                )
                if prompt_tokens or completion_tokens:
                    return GenerateResult(
                        text=text,
                        usage=TokenUsage(prompt_tokens, completion_tokens),
                        estimated=False,
                        provider=self.name,
                        model_name=model,
                    )
            usage = usage_from_texts(full_prompt, text)
            return GenerateResult(
                text=text,
                usage=usage,
                estimated=True,
                provider=self.name,
                model_name=model,
            )
        except Exception as e:
            raise Exception(f"Gemini API error: {str(e)}")
