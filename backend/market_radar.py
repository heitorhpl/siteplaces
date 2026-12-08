"""Radar de inteligência de mercado.

Consolida o que já existe e é autorizado para o cliente — publicações da Places,
leituras de pesquisa, tendências WGSN, pesquisas Talkie e insights registrados —
numa linha única, contextualizada pelos produtos da conta. Nada aqui é feed
genérico de notícia: cada item aponta a fonte, a data e onde aprofundar.
"""
from __future__ import annotations

from datetime import datetime, timedelta, timezone
from typing import Any, Dict, List

from fastapi import APIRouter, Depends, HTTPException
from motor.motor_asyncio import AsyncIOMotorDatabase

SOURCES = {
    "publicacao": {"label": "Publicação exclusiva", "link": "/cliente/publicacoes"},
    "pesquisa": {"label": "Leitura de pesquisa", "link": "/cliente/leitura-pesquisa"},
    "tendencia": {"label": "Tendências WGSN", "link": "/cliente/tendencias"},
    "talkie": {"label": "Pesquisa Talkie", "link": "/cliente/talkie"},
    "insight": {"label": "Insight da Places", "link": "/cliente/inteligencia"},
    "mercado": {"label": "Indicadores de mercado", "link": "/cliente/radar-fipezap"},
}


def _item(kind: str, title: Any, summary: Any, when: Any, context: Any = "", link: str = "") -> Dict[str, Any]:
    meta = SOURCES.get(kind, {"label": kind, "link": "/cliente"})
    if isinstance(summary, dict):
        summary = summary.get("resumo") or summary.get("summary") or summary.get("text") or ""
    if isinstance(summary, (list, tuple)):
        summary = " · ".join(str(s) for s in summary)
    return {"kind": kind, "source_label": meta["label"], "title": str(title or "Sem título"),
            "summary": str(summary or "")[:400], "at": str(when or ""), "context": str(context or ""),
            "link": link or meta["link"]}


async def build_radar(db: AsyncIOMotorDatabase, client_id: str, days: int = 120) -> Dict[str, Any]:
    desde = (datetime.now(timezone.utc) - timedelta(days=days)).isoformat()
    produtos = await db.cms_client_products.find(
        {"client_id": client_id, "is_deleted": {"$ne": True}}, {"_id": 0, "name": 1, "city": 1, "type": 1, "stage": 1}
    ).to_list(100)
    cidades = sorted({p.get("city") for p in produtos if p.get("city")})
    items: List[Dict[str, Any]] = []

    for d in await db.ci_publications.find(
        {"is_deleted": {"$ne": True}}, {"_id": 0}
    ).sort("created_at", -1).to_list(12):
        items.append(_item("publicacao", d.get("title"), d.get("summary") or d.get("description") or "",
                           d.get("created_at") or "", context=d.get("category") or ""))

    for d in await db.ci_research.find(
        {"client_id": client_id, "is_deleted": {"$ne": True}}, {"_id": 0}
    ).sort("created_at", -1).to_list(10):
        items.append(_item("pesquisa", d.get("title") or d.get("filename"),
                           (d.get("summary") or d.get("executive_summary") or ""),
                           d.get("created_at") or ""))

    for d in await db.ci_trend_readings.find(
        {"client_id": client_id, "is_deleted": {"$ne": True}}, {"_id": 0}
    ).sort("created_at", -1).to_list(10):
        items.append(_item("tendencia", d.get("title") or d.get("trend") or "Leitura de tendência",
                           d.get("summary") or d.get("reading") or "", d.get("created_at") or "",
                           context=d.get("product_name") or ""))

    for d in await db.cms_client_talkie.find(
        {"client_id": client_id, "is_deleted": {"$ne": True}}, {"_id": 0}
    ).sort("created_at", -1).to_list(10):
        items.append(_item("talkie", d.get("title"), d.get("insight") or d.get("summary") or "",
                           d.get("created_at") or ""))

    for d in await db.ci_insights.find(
        {"client_id": client_id, "is_deleted": {"$ne": True}}, {"_id": 0}
    ).sort("created_at", -1).to_list(8):
        items.append(_item("insight", d.get("title") or "Insight dos dados",
                           d.get("text") or d.get("summary") or "", d.get("created_at") or "",
                           context=d.get("product_name") or ""))

    items.sort(key=lambda x: x["at"], reverse=True)
    novos = [i for i in items if i["at"] >= desde]
    return {
        "items": items[:60], "new_count": len(novos), "window_days": days,
        "products": [{"name": p.get("name"), "city": p.get("city"), "type": p.get("type"), "stage": p.get("stage")}
                     for p in produtos],
        "cities": cidades,
        "external": [
            {"id": "fipezap", "label": "Índice FipeZap", "note": "preço médio do m² e variação por cidade",
             "link": "/cliente/radar-fipezap"},
            {"id": "orulo", "label": "Radar Órulo", "note": "oferta concorrente por região", "link": "/cliente/radar-orulo"},
            {"id": "ibge", "label": "IBGE demográfico", "note": "renda, domicílios e perfil populacional", "link": "/cliente/ibge"},
        ],
        "sources": SOURCES,
    }


def register_radar_routes(router: APIRouter, db: AsyncIOMotorDatabase, client_dep):
    @router.get("/radar")
    async def radar(days: int = 120, user: Dict = Depends(client_dep)):
        cid = user.get("id") or user.get("client_id")
        if not cid:
            raise HTTPException(401, "Sessão de cliente inválida")
        return await build_radar(db, cid, min(max(days, 30), 365))
