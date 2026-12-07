"""
Integração ClickUp — Acompanhamento e Relatório de Entregas.

A Places trabalha as entregas em listas do ClickUp. Cada produto aponta para a
sua lista (`clickup_list_id` na ficha do produto). Enquanto o token não for
configurado (`CLICKUP_API_TOKEN`), as telas funcionam com uma amostra
explicitamente marcada como demonstração — nada é inventado como se fosse real.
"""
from __future__ import annotations

import os
from datetime import datetime, timedelta, timezone
from typing import Any, Dict, List, Optional

import httpx
from fastapi import APIRouter, Depends, HTTPException
from motor.motor_asyncio import AsyncIOMotorDatabase

CLICKUP_API = "https://api.clickup.com/api/v2"

# Agrupamento das entregas por frente, a partir das tags/listas do ClickUp.
FRONTS = ["Branding", "Estratégia", "Mídia", "Conteúdo", "Produção", "Site/LP", "Inteligência"]

DEMO_TASKS: List[Dict[str, Any]] = [
    {"name": "Campanha de lançamento — conceito e manifesto", "front": "Branding", "status": "entregue", "assignee": "Criação", "closed_at": "2026-11-12", "url": ""},
    {"name": "Kit de peças para portais (12 formatos)", "front": "Produção", "status": "entregue", "assignee": "Produção", "closed_at": "2026-11-20", "url": ""},
    {"name": "Landing page do empreendimento", "front": "Site/LP", "status": "entregue", "assignee": "Web", "closed_at": "2026-11-28", "url": ""},
    {"name": "Plano de mídia 90 dias", "front": "Mídia", "status": "entregue", "assignee": "Mídia", "closed_at": "2026-12-01", "url": ""},
    {"name": "Relatório de inteligência de compradores", "front": "Inteligência", "status": "entregue", "assignee": "Dados", "closed_at": "2026-12-03", "url": ""},
    {"name": "Vídeo de obra — dezembro", "front": "Produção", "status": "em_andamento", "assignee": "Produção", "due_at": "2026-12-18", "url": ""},
    {"name": "Carrossel de condição comercial", "front": "Conteúdo", "status": "em_andamento", "assignee": "Conteúdo", "due_at": "2026-12-12", "url": ""},
    {"name": "Teste A/B de criativos Meta", "front": "Mídia", "status": "em_andamento", "assignee": "Mídia", "due_at": "2026-12-15", "url": ""},
]


def _token() -> Optional[str]:
    return os.environ.get("CLICKUP_API_TOKEN") or None


async def _resolve_token(db: AsyncIOMotorDatabase) -> Optional[str]:
    """Token do ambiente ou o que a Places já cadastrou no CMS (mesmo usado
    para abrir tarefas a partir das demandas)."""
    if _token():
        return _token()
    integ = await db.cms_kv.find_one({"key": "client_integrations"}, {"_id": 0})
    return (((integ or {}).get("value") or {}).get("clickup") or {}).get("api_token") or None


def _norm_status(raw: str) -> str:
    low = (raw or "").lower()
    if any(w in low for w in ("complete", "entregue", "done", "aprovado", "closed", "finaliz")):
        return "entregue"
    if any(w in low for w in ("backlog", "to do", "aberto", "pendente", "novo")):
        return "pendente"
    return "em_andamento"


def _front_from(task: Dict[str, Any]) -> str:
    tags = " ".join(t.get("name", "") for t in (task.get("tags") or [])).lower()
    folder = ((task.get("folder") or {}).get("name") or "").lower()
    listname = ((task.get("list") or {}).get("name") or "").lower()
    haystack = f"{tags} {folder} {listname}"
    for front in FRONTS:
        if front.split("/")[0].lower() in haystack:
            return front
    return "Outros"


async def _fetch_tasks(list_id: str, token: str) -> List[Dict[str, Any]]:
    async with httpx.AsyncClient(timeout=25) as client:
        resp = await client.get(
            f"{CLICKUP_API}/list/{list_id}/task",
            headers={"Authorization": token},
            params={"include_closed": "true", "subtasks": "false", "page": 0},
        )
    if resp.status_code == 401:
        raise HTTPException(502, "Token do ClickUp inválido ou sem acesso a esta lista.")
    if resp.status_code >= 400:
        raise HTTPException(502, f"ClickUp respondeu {resp.status_code}.")
    out = []
    for t in resp.json().get("tasks", []):
        closed = t.get("date_closed") or t.get("date_done")
        due = t.get("due_date")
        out.append({
            "name": t.get("name"),
            "front": _front_from(t),
            "status": _norm_status(((t.get("status") or {}).get("status")) or ""),
            "assignee": ", ".join(a.get("username", "") for a in (t.get("assignees") or [])) or "—",
            "closed_at": datetime.fromtimestamp(int(closed) / 1000, timezone.utc).date().isoformat() if closed else None,
            "due_at": datetime.fromtimestamp(int(due) / 1000, timezone.utc).date().isoformat() if due else None,
            "url": t.get("url") or "",
        })
    return out


def _report(tasks: List[Dict[str, Any]]) -> Dict[str, Any]:
    entregues = [t for t in tasks if t["status"] == "entregue"]
    andamento = [t for t in tasks if t["status"] == "em_andamento"]
    pendentes = [t for t in tasks if t["status"] == "pendente"]
    total = len(tasks) or 1

    by_front: Dict[str, Dict[str, int]] = {}
    for t in tasks:
        slot = by_front.setdefault(t["front"], {"entregue": 0, "em_andamento": 0, "pendente": 0})
        slot[t["status"]] += 1

    by_month: Dict[str, int] = {}
    for t in entregues:
        if t.get("closed_at"):
            by_month[t["closed_at"][:7]] = by_month.get(t["closed_at"][:7], 0) + 1

    return {
        "kpis": [
            {"label": "Entregas concluídas", "value": len(entregues), "format": "int", "icon": "target", "tone": "emerald",
             "hint": f"{round(100 * len(entregues) / total, 1)}% de tudo que entrou na operação".replace(".", ",")},
            {"label": "Em produção agora", "value": len(andamento), "format": "int", "icon": "clock", "tone": "yellow",
             "hint": f"{round(100 * len(andamento) / total, 1)}% do volume total".replace(".", ",")},
            {"label": "Na fila", "value": len(pendentes), "format": "int", "icon": "database", "tone": "cyan",
             "hint": f"{round(100 * len(pendentes) / total, 1)}% aguardando início".replace(".", ",")},
            {"label": "Frentes acionadas", "value": len(by_front), "format": "int", "icon": "megaphone", "tone": "orange",
             "hint": " · ".join(sorted(by_front)) or None},
        ],
        "by_front": [
            {"name": front, "value": sum(v.values()), "entregue": v["entregue"], "em_andamento": v["em_andamento"],
             "pendente": v["pendente"], "pct": round(100 * sum(v.values()) / total, 1)}
            for front, v in sorted(by_front.items(), key=lambda kv: -sum(kv[1].values()))
        ],
        "by_month": [{"name": m, "value": v, "pct": round(100 * v / max(1, len(entregues)), 1)} for m, v in sorted(by_month.items())],
        "delivered": sorted(entregues, key=lambda t: t.get("closed_at") or "", reverse=True),
        "in_progress": sorted(andamento, key=lambda t: t.get("due_at") or "zzz"),
        "pending": pendentes,
    }


def register_clickup_admin_routes(admin_router: APIRouter, db: AsyncIOMotorDatabase, admin_dep):
    @admin_router.post("/clickup/test")
    async def clickup_test(payload: Dict, user: Dict = Depends(admin_dep)):
        """Valida token e lista antes de confiar na integração."""
        token = payload.get("api_token") or await _resolve_token(db)
        list_id = payload.get("list_id") or os.environ.get("CLICKUP_DEFAULT_LIST_ID") or ""
        if not token:
            return {"ok": False, "message": "Informe o API Token do ClickUp."}
        if not list_id:
            return {"ok": False, "message": "Informe o List ID onde as demandas devem virar tarefa."}
        async with httpx.AsyncClient(timeout=20) as client:
            resp = await client.get(f"{CLICKUP_API}/list/{list_id}", headers={"Authorization": token})
        if resp.status_code == 401:
            return {"ok": False, "message": "Token recusado pelo ClickUp (401). Gere outro em Settings › Apps › API Token."}
        if resp.status_code == 404:
            return {"ok": False, "message": "Lista não encontrada (404). O List ID vem da URL da lista: /list/{ID}."}
        if resp.status_code >= 400:
            return {"ok": False, "message": f"ClickUp respondeu {resp.status_code}."}
        data = resp.json()
        return {
            "ok": True,
            "message": f"Conectado à lista \"{data.get('name')}\" ({(data.get('space') or {}).get('name', 'espaço')}). As demandas já viram tarefa aqui.",
        }


def register_clickup_routes(router: APIRouter, db: AsyncIOMotorDatabase, client_dep):
    def _cid(user: Dict) -> str:
        cid = user.get("id") or user.get("client_id")
        if not cid:
            raise HTTPException(401, "Sessão de cliente inválida")
        return cid

    async def _product(client_id: str, product_id: Optional[str]) -> Optional[Dict[str, Any]]:
        if not product_id or product_id == "all":
            return None
        return await db.cms_client_products.find_one(
            {"id": product_id, "client_id": client_id, "is_deleted": {"$ne": True}}, {"_id": 0}
        )

    @router.get("/clickup/status")
    async def clickup_status(product_id: Optional[str] = None, user: Dict = Depends(client_dep)):
        prod = await _product(_cid(user), product_id)
        token = await _resolve_token(db)
        return {
            "connected": bool(token),
            "list_id": (prod or {}).get("clickup_list_id") or "",
            "product": (prod or {}).get("name") or "",
            "message": (
                "ClickUp conectado — acompanhando as entregas reais desta lista."
                if token and (prod or {}).get("clickup_list_id")
                else "ClickUp ainda não conectado. As telas abaixo mostram uma amostra de demonstração; assim que a Places ligar o acesso, os dados reais entram no lugar automaticamente."
            ),
        }

    async def _tasks_for(client_id: str, product_id: Optional[str]) -> tuple[List[Dict[str, Any]], bool]:
        prod = await _product(client_id, product_id)
        list_id = (prod or {}).get("clickup_list_id")
        token = await _resolve_token(db)
        if token and list_id:
            return await _fetch_tasks(list_id, token), True
        return DEMO_TASKS, False

    @router.get("/clickup/tasks")
    async def clickup_tasks(product_id: Optional[str] = None, user: Dict = Depends(client_dep)):
        tasks, live = await _tasks_for(_cid(user), product_id)
        return {"live": live, "tasks": tasks}

    @router.get("/deliveries/report")
    async def deliveries_report(product_id: Optional[str] = None, user: Dict = Depends(client_dep)):
        client_id = _cid(user)
        tasks, live = await _tasks_for(client_id, product_id)
        prod = await _product(client_id, product_id)
        client = await db.cms_clients_auth.find_one({"id": client_id}, {"_id": 0, "company": 1, "name": 1})
        return {
            "live": live,
            "product": (prod or {}).get("name") or "Todos os produtos",
            "client": (client or {}).get("company") or (client or {}).get("name") or "",
            "generated_at": datetime.now(timezone.utc).isoformat(),
            "period": {
                "from": (datetime.now(timezone.utc) - timedelta(days=365)).date().isoformat(),
                "to": datetime.now(timezone.utc).date().isoformat(),
            },
            **_report(tasks),
        }
