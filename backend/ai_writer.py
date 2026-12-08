"""Texto analítico com Claude Sonnet 5.5 pela chave universal da Emergent.

Regra da casa: a IA só comenta número que recebeu. Sem chave ou sem dado, o
módulo devolve vazio e quem chamou escreve a versão determinística.
"""
from __future__ import annotations

import json
import logging
import os
from typing import Any, Dict, List, Optional

from dotenv import load_dotenv

load_dotenv()
logger = logging.getLogger(__name__)

MODEL = ("anthropic", "claude-sonnet-5-5")


async def ask_claude(system: str, prompt: str, session_id: str, max_tokens: int = 2200) -> str:
    key = os.environ.get("EMERGENT_LLM_KEY")
    if not key:
        return ""
    try:
        from emergentintegrations.llm.chat import LlmChat, UserMessage
        chat = LlmChat(api_key=key, session_id=session_id, system_message=system).with_model(*MODEL)
        resp = await chat.send_message(UserMessage(text=prompt))
        return (resp or "").strip()
    except Exception as exc:  # a análise é complemento: falhou, segue sem ela
        logger.warning("IA indisponível (%s)", exc)
        return ""


async def ask_json(system: str, prompt: str, session_id: str, fallback: Any = None) -> Any:
    """Mesma chamada, esperando JSON. Resposta inválida devolve o fallback."""
    raw = await ask_claude(
        system + "\n\nResponda SOMENTE com JSON válido, sem comentários nem cercas de código.",
        prompt, session_id,
    )
    if not raw:
        return fallback
    txt = raw.strip()
    if txt.startswith("```"):
        txt = txt.strip("`")
        txt = txt[txt.find("\n") + 1:] if "\n" in txt else txt
    start = min([i for i in (txt.find("{"), txt.find("[")) if i >= 0] or [-1])
    if start > 0:
        txt = txt[start:]
    try:
        return json.loads(txt)
    except ValueError:
        logger.warning("IA devolveu JSON inválido")
        return fallback


def metrics_digest(metrics: List[Dict[str, Any]], keys: Optional[List[str]] = None) -> str:
    """Resumo textual dos indicadores para servir de contexto à IA."""
    out = []
    for m in metrics:
        if keys and m["key"] not in keys:
            continue
        unit = {"BRL": "R$", "%": "%", "x": "x"}.get(m["unit"], "")
        val = f"{m['value']:,.2f}".replace(",", "X").replace(".", ",").replace("X", ".")
        out.append(f"- {m['label']}: {unit} {val} ({m['formula']})")
    return "\n".join(out)
