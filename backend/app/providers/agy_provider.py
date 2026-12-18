"""Antigravity CLI (``agy``) provider implementation."""

from __future__ import annotations

import json
import os
import re
import subprocess
from pathlib import Path
from typing import Any, Dict, List, Optional

from app.paths import DATA_DIR
from . import errors as perr
from .base_provider import BaseProvider
from .types import GenerateResult, usage_from_texts


def _classify_exit_error(
    returncode: int, stdout: str, stderr: str
) -> perr.ProviderError:
    """Map non-zero ``agy`` exit output to a normalized provider error."""
    detail = (stderr or stdout).strip()[-2000:]
    lowered = detail.lower()
    if "quota" in lowered or "limit" in lowered or "429" in lowered:
        return perr.RateLimitError(f"agy quota or rate limit: {detail}")
    if (
        "login" in lowered
        or "sign in" in lowered
        or "unauthenticated" in lowered
        or "credential" in lowered
    ):
        return perr.AuthError(f"agy is not signed in: {detail}")
    return perr.ProviderError(f"agy exited with code {returncode}: {detail}")


class AgyProvider(BaseProvider):
    """Provider backed by the host ``agy`` CLI in read-only plan mode."""

    name = "agy"
    supports_usage = False
    retryable = False

    SUPPORTED_MODELS = [
        "gemini-4-hydrogen-medium",
        "gemini-4-hydrogen-high",
        "gemini-4-hydrogen-low",
        "gemini-4-neon-medium",
        "gemini-4-carbon-medium",
        "claude-sonnet-5-5-medium",
        "claude-opus-5-5-medium",
    ]

    DEFAULT_MODEL = "gemini-4-hydrogen-medium"
    MODEL_PATTERN = re.compile(r"^[a-z0-9][a-z0-9.-]*$")
    DEFAULT_TIMEOUT_SECONDS = 300

    def __init__(
        self,
        api_key: Optional[str] = None,
        config: Optional[Dict[str, Any]] = None,
    ) -> None:
        self.binary = Path(
            os.getenv("AGY_BIN") or (Path.home() / ".gemini/bin/agy")
        )
        self.workspace = Path(
            os.getenv("AGY_WORKSPACE") or (DATA_DIR / "agy-workspace")
        )
        timeout_raw = os.getenv("AGY_TIMEOUT_SECONDS")
        self.timeout_seconds = int(
            timeout_raw if timeout_raw else self.DEFAULT_TIMEOUT_SECONDS
        )
        if self.timeout_seconds < 1:
            raise ValueError("AGY_TIMEOUT_SECONDS must be >= 1.")

        # agy uses its own Google login, so api_key is ignored.
        super().__init__(None, config)

    def validate_config(self) -> bool:
        """Verify that ``self.binary`` exists and is executable."""
        if not (self.binary.is_file() and os.access(self.binary, os.X_OK)):
            raise ValueError(
                f"agy binary not found or not executable at '{self.binary}'. "
                "Set AGY_BIN to your agy executable and ensure you have run "
                "`agy login`."
            )
        return True

    def get_models(self) -> List[str]:
        """Return a copy of supported ``agy`` model names."""
        return self.SUPPORTED_MODELS.copy()

    def generate_response(
        self,
        prompt: str,
        system_message: Optional[str] = None,
        context: Optional[str] = None,
        model: Optional[str] = None,
        **kwargs: Any,
    ) -> GenerateResult:
        """Execute ``agy`` in plan mode and return the generated text."""
        model = model or self.config.get("model") or self.DEFAULT_MODEL
        if not self.MODEL_PATTERN.match(model):
            raise ValueError(f"Invalid agy model name: {model!r}")

        full_prompt = ""
        if system_message:
            full_prompt += f"{system_message}\n\n"
        if context:
            full_prompt += f"Context: {context}\n\n"
        full_prompt += f"Question: {prompt}"

        self.workspace.mkdir(parents=True, exist_ok=True)

        argv = [
            str(self.binary),
            "--model",
            model,
            "--mode",
            "plan",
            "--settings",
            json.dumps({"permissions": {"allow": []}}),
            "--print-timeout",
            f"{self.timeout_seconds}s",
            "-p",
            full_prompt,
        ]

        try:
            proc = subprocess.run(
                argv,
                cwd=self.workspace,
                stdin=subprocess.DEVNULL,
                capture_output=True,
                text=True,
                timeout=self.timeout_seconds + 15,
                check=False,
            )
        except subprocess.TimeoutExpired:
            raise perr.ProviderTimeoutError(
                f"agy exceeded {self.timeout_seconds}s"
            ) from None
        except (FileNotFoundError, PermissionError) as exc:
            raise perr.ProviderError(
                f"agy binary could not be started: {exc}"
            ) from exc

        if proc.returncode != 0:
            raise _classify_exit_error(
                proc.returncode, proc.stdout or "", proc.stderr or ""
            )

        text = (proc.stdout or "").strip()
        return GenerateResult(
            text=text,
            usage=usage_from_texts(full_prompt, text),
            estimated=True,
            provider=self.name,
            model_name=model,
        )
