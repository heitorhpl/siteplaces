"""Tarefas em segundo plano que sobrevivem ao modelo serverless.

No Emergent o servidor fica sempre de pé, então asyncio.create_task basta.
Na Vercel a função pode ser congelada assim que a resposta sai, e a tarefa
morre no meio. O middleware abaixo, ligado quando VERCEL=1 ou
AWAIT_BACKGROUND_TASKS=1, devolve a resposta normalmente e só encerra a
chamada depois que as tarefas criadas por spawn() terminam (até
BACKGROUND_TASKS_TIMEOUT segundos, padrão 280).
"""
from __future__ import annotations

import asyncio
import logging
import os
from contextvars import ContextVar
from typing import List, Optional

logger = logging.getLogger(__name__)

_pending: ContextVar[Optional[List[asyncio.Task]]] = ContextVar("_pending_bg_tasks", default=None)


def enabled() -> bool:
    return bool(os.environ.get("VERCEL")) or os.environ.get("AWAIT_BACKGROUND_TASKS") == "1"


def spawn(coro) -> asyncio.Task:
    task = asyncio.create_task(coro)
    lst = _pending.get()
    if lst is not None:
        lst.append(task)
    return task


class AwaitBackgroundTasksMiddleware:
    def __init__(self, app):
        self.app = app

    async def __call__(self, scope, receive, send):
        if scope.get("type") != "http" or not enabled():
            return await self.app(scope, receive, send)
        tasks: List[asyncio.Task] = []
        token = _pending.set(tasks)
        try:
            await self.app(scope, receive, send)
        finally:
            if tasks:
                timeout = float(os.environ.get("BACKGROUND_TASKS_TIMEOUT", "280"))
                done, pending = await asyncio.wait(tasks, timeout=timeout)
                if pending:
                    logger.warning("%d tarefa(s) em segundo plano não terminaram em %ss", len(pending), timeout)
            _pending.reset(token)
