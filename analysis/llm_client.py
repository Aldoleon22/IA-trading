from __future__ import annotations

import json
import time
from typing import Literal

import httpx

from utils.logger import get_logger

logger = get_logger(__name__)


class LLMClient:
    """Client HTTP asynchrone pour LLM local (Ollama ou LM Studio).

    Supporte:
    - Ollama (API streaming native)
    - LM Studio (API compatible OpenAI)
    """

    def __init__(
        self,
        provider: Literal["ollama", "lmstudio"] = "ollama",
        base_url: str = "http://localhost:11434",
        model: str = "mistral",
        temperature: float = 0.1,
        timeout: int = 600,
    ) -> None:
        self.provider = provider
        self.base_url = base_url.rstrip("/")
        self.model = model
        self.temperature = temperature
        self.timeout = timeout

    async def generate(self, prompt: str, system_prompt: str) -> str:
        """Envoie un prompt au LLM (Ollama ou LM Studio).

        Route vers la méthode appropriée selon le provider.
        """
        logger.info(
            "llm_request_sending",
            provider=self.provider,
            model=self.model,
            prompt_length=len(prompt),
        )

        start = time.time()

        try:
            if self.provider == "ollama":
                response_text = await self._generate_ollama(prompt, system_prompt)
            elif self.provider == "lmstudio":
                response_text = await self._generate_lmstudio(prompt, system_prompt)
            else:
                raise ValueError(f"Provider non supporté: {self.provider}")

            elapsed = time.time() - start
            logger.info(
                "llm_response_received",
                provider=self.provider,
                response_length=len(response_text),
                elapsed_seconds=round(elapsed, 1),
                model=self.model,
            )
            return response_text

        except httpx.TimeoutException as e:
            elapsed = time.time() - start
            logger.error(
                "llm_timeout",
                provider=self.provider,
                model=self.model,
                elapsed_seconds=round(elapsed),
                error=type(e).__name__,
            )
            raise RuntimeError(f"{self.provider} timeout after {elapsed:.0f}s") from e
        except Exception as e:
            logger.error(
                "llm_connection_error",
                provider=self.provider,
                error_type=type(e).__name__,
                error=str(e),
            )
            raise

    async def _generate_ollama(self, prompt: str, system_prompt: str) -> str:
        """Génère une réponse via l'API Ollama (streaming)."""
        payload = {
            "model": self.model,
            "prompt": prompt,
            "system": system_prompt,
            "stream": True,
            "options": {
                "temperature": self.temperature,
                "num_predict": 512,
                "num_ctx": 4096,
                "num_gpu": 99,
            },
            "format": "json",
        }

        response_text = ""

        async with httpx.AsyncClient(
            timeout=httpx.Timeout(self.timeout, connect=30)
        ) as client:
            async with client.stream(
                "POST",
                f"{self.base_url}/api/generate",
                json=payload,
            ) as response:
                response.raise_for_status()
                async for line in response.aiter_lines():
                    if not line.strip():
                        continue
                    try:
                        chunk = json.loads(line)
                        token = chunk.get("response", "")
                        response_text += token

                        if chunk.get("done", False):
                            break
                    except json.JSONDecodeError:
                        continue

        return response_text

    async def _generate_lmstudio(self, prompt: str, system_prompt: str) -> str:
        """Génère une réponse via l'API LM Studio (OpenAI-compatible)."""
        # Ajouter instruction JSON dans le system prompt
        json_system_prompt = (
            system_prompt + "\n\nIMPORTANT: Your response MUST be valid JSON only, "
            "without any markdown formatting, code blocks, or extra text."
        )

        payload = {
            "model": self.model,
            "messages": [
                {"role": "system", "content": json_system_prompt},
                {"role": "user", "content": prompt},
            ],
            "temperature": self.temperature,
            "max_tokens": 512,
            # Note: response_format n'est pas toujours supporté par LM Studio
            # On force le JSON via le prompt system au lieu
        }

        async with httpx.AsyncClient(
            timeout=httpx.Timeout(self.timeout, connect=30)
        ) as client:
            response = await client.post(
                f"{self.base_url}/v1/chat/completions",
                json=payload,
            )
            response.raise_for_status()
            data = response.json()

            # Extraire le contenu de la réponse OpenAI-style
            content = data["choices"][0]["message"]["content"]
            return content

    async def is_available(self) -> bool:
        """Vérifie si le LLM est accessible."""
        try:
            if self.provider == "ollama":
                return await self._check_ollama()
            elif self.provider == "lmstudio":
                return await self._check_lmstudio()
            else:
                return False
        except Exception as e:
            logger.error(
                "llm_not_available",
                provider=self.provider,
                error_type=type(e).__name__,
                error=str(e),
            )
            return False

    async def _check_ollama(self) -> bool:
        """Vérifie la disponibilité d'Ollama."""
        async with httpx.AsyncClient(timeout=10) as client:
            resp = await client.get(f"{self.base_url}/api/tags")
            resp.raise_for_status()
            models = resp.json().get("models", [])
            model_names = [m.get("name", "") for m in models]
            available = any(
                name.startswith(self.model) for name in model_names
            )
            if not available:
                logger.warning(
                    "model_not_found",
                    provider="ollama",
                    model=self.model,
                    available=model_names,
                )
            else:
                logger.info(
                    "llm_connected",
                    provider="ollama",
                    model=self.model,
                    available=model_names,
                )
            return available

    async def _check_lmstudio(self) -> bool:
        """Vérifie la disponibilité de LM Studio."""
        async with httpx.AsyncClient(timeout=10) as client:
            resp = await client.get(f"{self.base_url}/v1/models")
            resp.raise_for_status()
            data = resp.json()
            models = data.get("data", [])
            model_ids = [m.get("id", "") for m in models]

            if not models:
                logger.warning(
                    "no_models_loaded",
                    provider="lmstudio",
                    msg="Aucun modèle chargé dans LM Studio. Chargez un modèle depuis l'interface.",
                )
                return False

            logger.info(
                "llm_connected",
                provider="lmstudio",
                models_available=model_ids,
            )
            return True


# Alias pour compatibilité
OllamaClient = LLMClient
