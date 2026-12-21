"""Camada de IA com a mesma interface da biblioteca da Emergent.

O resto do código continua escrevendo
    LlmChat(api_key=..., session_id=..., system_message=...).with_model(provider, model)
    await chat.send_message(UserMessage(text=...))
e esta camada decide por onde a chamada sai.

AI_PROVIDER
  emergent  chave universal da Emergent (comportamento original). Padrão quando
            EMERGENT_LLM_KEY existe e AI_PROVIDER não foi definido.
  gateway   Vercel AI Gateway (uma chave só para Anthropic e OpenAI): AI_GATEWAY_API_KEY.
  direct    APIs oficiais: ANTHROPIC_API_KEY e/ou OPENAI_API_KEY. Se só houver
            uma das chaves, a chamada do outro provedor vai para ela.

AI_MODEL_MAP (opcional, JSON) troca nomes de modelo, ex.:
  {"gpt-6-luna": "gpt-5.6-sol", "claude-sonnet-4-6": "claude-sonnet-5-5"}

Voz (TTS) e geração de imagem só existem pela Emergent ou pela OpenAI direta
(OPENAI_API_KEY).
"""
from __future__ import annotations

import base64
import json
import logging
import os
from dataclasses import dataclass
from typing import List, Optional

import httpx

logger = logging.getLogger(__name__)

ANTHROPIC_URL = "https://api.anthropic.com/v1/messages"
OPENAI_URL = "https://api.openai.com/v1"
GATEWAY_URL = os.environ.get("AI_GATEWAY_BASE_URL", "https://ai-gateway.vercel.sh/v1")
TIMEOUT = float(os.environ.get("AI_TIMEOUT_SECONDS", "120"))


def provider() -> str:
    explicit = (os.environ.get("AI_PROVIDER") or "").strip().lower()
    if explicit:
        return explicit
    if os.environ.get("EMERGENT_LLM_KEY"):
        return "emergent"
    if os.environ.get("AI_GATEWAY_API_KEY"):
        return "gateway"
    if os.environ.get("ANTHROPIC_API_KEY") or os.environ.get("OPENAI_API_KEY"):
        return "direct"
    return "none"


def llm_key() -> str:
    """Substitui os.environ.get("EMERGENT_LLM_KEY") nas checagens "tem IA?".
    Devolve a chave em uso ou "" quando não há IA configurada."""
    p = provider()
    if p == "emergent":
        return os.environ.get("EMERGENT_LLM_KEY", "")
    if p == "gateway":
        return os.environ.get("AI_GATEWAY_API_KEY", "")
    if p == "direct":
        return os.environ.get("ANTHROPIC_API_KEY") or os.environ.get("OPENAI_API_KEY") or ""
    return ""


def media_key() -> str:
    """Chave para voz e imagem (só Emergent ou OpenAI direta)."""
    if provider() == "emergent":
        return os.environ.get("EMERGENT_LLM_KEY", "")
    return os.environ.get("OPENAI_API_KEY", "")


def _map_model(model: str) -> str:
    raw = os.environ.get("AI_MODEL_MAP")
    if raw:
        try:
            return json.loads(raw).get(model, model)
        except ValueError:
            logger.warning("AI_MODEL_MAP não é JSON válido")
    return model


@dataclass
class UserMessage:
    text: str
    file_contents: Optional[list] = None


class LlmChat:
    def __init__(self, api_key: str = "", session_id: str = "", system_message: str = "", initial_messages: Optional[List[dict]] = None):
        self.api_key = api_key
        self.session_id = session_id
        self.system_message = system_message or ""
        self.provider_name = "anthropic"
        self.model = "claude-sonnet-4-6"
        self.max_tokens = int(os.environ.get("AI_MAX_TOKENS", "4096"))
        self.messages: List[dict] = list(initial_messages or [])

    def with_model(self, provider_name: str, model: str) -> "LlmChat":
        self.provider_name, self.model = provider_name, model
        return self

    def with_max_tokens(self, n: int) -> "LlmChat":
        self.max_tokens = n
        return self

    async def send_message(self, message: UserMessage) -> str:
        p = provider()
        if p == "emergent":
            from emergentintegrations.llm.chat import LlmChat as _E, UserMessage as _U
            chat = _E(api_key=os.environ["EMERGENT_LLM_KEY"], session_id=self.session_id,
                      system_message=self.system_message).with_model(self.provider_name, self.model)
            return await chat.send_message(_U(text=message.text))

        self.messages.append({"role": "user", "content": message.text})
        model = _map_model(self.model)
        if p == "gateway":
            reply = await self._openai_compatible(
                GATEWAY_URL, os.environ["AI_GATEWAY_API_KEY"], f"{self.provider_name}/{model}")
        elif p == "direct":
            use = self.provider_name
            has_a, has_o = bool(os.environ.get("ANTHROPIC_API_KEY")), bool(os.environ.get("OPENAI_API_KEY"))
            if use == "openai" and not has_o and has_a:
                use, model = "anthropic", _map_model(os.environ.get("AI_FALLBACK_ANTHROPIC_MODEL", "claude-sonnet-4-6"))
            elif use == "anthropic" and not has_a and has_o:
                use, model = "openai", _map_model(os.environ.get("AI_FALLBACK_OPENAI_MODEL", "gpt-6-luna"))
            if use == "anthropic":
                reply = await self._anthropic(model)
            else:
                reply = await self._openai_compatible(OPENAI_URL, os.environ["OPENAI_API_KEY"], model)
        else:
            raise RuntimeError("IA não configurada (defina AI_PROVIDER e a chave correspondente)")
        self.messages.append({"role": "assistant", "content": reply})
        return reply

    async def _anthropic(self, model: str) -> str:
        body = {"model": model, "max_tokens": self.max_tokens, "messages": self.messages}
        if self.system_message:
            body["system"] = self.system_message
        async with httpx.AsyncClient(timeout=TIMEOUT) as c:
            r = await c.post(ANTHROPIC_URL, json=body, headers={
                "x-api-key": os.environ["ANTHROPIC_API_KEY"], "anthropic-version": "2023-06-01"})
        r.raise_for_status()
        return "".join(b.get("text", "") for b in r.json().get("content", []) if b.get("type") == "text")

    async def _openai_compatible(self, base: str, key: str, model: str) -> str:
        msgs = ([{"role": "system", "content": self.system_message}] if self.system_message else []) + self.messages
        async with httpx.AsyncClient(timeout=TIMEOUT) as c:
            r = await c.post(f"{base}/chat/completions", json={"model": model, "messages": msgs},
                             headers={"Authorization": f"Bearer {key}"})
        r.raise_for_status()
        return r.json()["choices"][0]["message"]["content"] or ""


class OpenAITextToSpeech:
    def __init__(self, api_key: str = ""):
        self.api_key = api_key

    async def generate_speech(self, text: str, model: str = "tts-1", voice: str = "nova",
                              speed: float = 1.0, response_format: str = "mp3") -> bytes:
        if provider() == "emergent":
            from emergentintegrations.llm.openai import OpenAITextToSpeech as _E
            return await _E(api_key=os.environ["EMERGENT_LLM_KEY"]).generate_speech(
                text=text, model=model, voice=voice, speed=speed, response_format=response_format)
        key = os.environ.get("OPENAI_API_KEY")
        if not key:
            raise RuntimeError("Voz indisponível: defina OPENAI_API_KEY")
        async with httpx.AsyncClient(timeout=TIMEOUT) as c:
            r = await c.post(f"{OPENAI_URL}/audio/speech", headers={"Authorization": f"Bearer {key}"}, json={
                "model": model, "input": text, "voice": voice, "speed": speed, "response_format": response_format})
        r.raise_for_status()
        return r.content


class OpenAIImageGeneration:
    def __init__(self, api_key: str = ""):
        self.api_key = api_key

    async def generate_images(self, prompt: str, model: str = "gpt-image-1", number_of_images: int = 1,
                              quality: str = "low") -> List[bytes]:
        if provider() == "emergent":
            from emergentintegrations.llm.openai.image_generation import OpenAIImageGeneration as _E
            return await _E(api_key=os.environ["EMERGENT_LLM_KEY"]).generate_images(
                prompt=prompt, model=model, number_of_images=number_of_images, quality=quality)
        key = os.environ.get("OPENAI_API_KEY")
        if not key:
            raise RuntimeError("Geração de imagem indisponível: defina OPENAI_API_KEY")
        async with httpx.AsyncClient(timeout=TIMEOUT) as c:
            r = await c.post(f"{OPENAI_URL}/images/generations", headers={"Authorization": f"Bearer {key}"}, json={
                "model": model, "prompt": prompt, "n": number_of_images, "quality": quality})
        r.raise_for_status()
        out = []
        for d in r.json().get("data", []):
            if d.get("b64_json"):
                out.append(base64.b64decode(d["b64_json"]))
            elif d.get("url"):
                async with httpx.AsyncClient(timeout=TIMEOUT) as c:
                    out.append((await c.get(d["url"])).content)
        return out
