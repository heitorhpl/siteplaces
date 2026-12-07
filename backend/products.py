"""
Produtos do cliente — cada cliente (incorporadora) tem mais de um produto:
empreendimentos, marca institucional, linhas de serviço. TODA a Inteligência
(pool de arquivos, dashboards, insights, pesquisas e tendências) é escopada
por produto, porque funil de lançamento não se mistura com funil de remanescente.

Usa a MESMA coleção de produtos do CMS (`cms_client_products`), que já alimenta
Projetos e Documentos — assim o funil fica amarrado ao empreendimento real.
"""
from __future__ import annotations

import uuid
from datetime import datetime, timezone
from typing import Any, Dict, List, Optional

from fastapi import APIRouter, Depends, HTTPException
from motor.motor_asyncio import AsyncIOMotorDatabase

PRODUCT_STAGES = [
    {"id": "pre_lancamento", "label": "Pré-lançamento"},
    {"id": "lancamento", "label": "Lançamento"},
    {"id": "vendas", "label": "Vendas em andamento"},
    {"id": "remanescente", "label": "Remanescente"},
    {"id": "entregue", "label": "Entregue"},
]

SCOPED_COLLECTIONS = ("ci_sources", "ci_rows", "ci_research", "ci_insights", "ci_trend_readings")

ALLOWED_FIELDS = ("name", "developer", "type", "city", "typologies", "sizes", "vgv", "period", "photo", "stage", "notes",
                  "status", "segment", "uf", "region", "address", "suites", "parking", "units", "towers", "floors",
                  "units_per_floor", "price_range", "ticket", "entry_range", "payment_terms", "sales_channels", "crm",
                  "purpose", "target_audience", "differentials", "leisure", "sustainability", "construction_status",
                  "construction_pct", "delivery_period", "builder", "drive_folder_url", "clickup_list_id")


def _clean(payload: Dict[str, Any]) -> tuple[Dict[str, Any], List[str]]:
    """Separa o que preencher do que limpar: campo enviado vazio significa que o
    cliente apagou a informação, e precisa sair da ficha de verdade."""
    out: Dict[str, Any] = {}
    unset: List[str] = []
    for k in ALLOWED_FIELDS:
        if k not in payload:
            continue
        v = payload.get(k)
        if v in (None, "") or (isinstance(v, list) and not v):
            unset.append(k)
            continue
        out[k] = v if not isinstance(v, list) else [str(x) for x in v if str(x).strip()]
    return out, unset


async def ensure_default_product(db: AsyncIOMotorDatabase, client_id: str) -> Optional[str]:
    """Migra o que foi enviado antes do escopo por produto existir, para nenhum
    arquivo antigo sumir da tela."""
    orphan = await db.ci_sources.count_documents(
        {"client_id": client_id, "product_id": {"$in": [None, ""]}, "is_deleted": {"$ne": True}}
    ) + await db.ci_research.count_documents(
        {"client_id": client_id, "product_id": {"$in": [None, ""]}, "is_deleted": {"$ne": True}}
    )
    if not orphan:
        return None
    target = await db.cms_client_products.find_one(
        {"client_id": client_id, "is_deleted": {"$ne": True}}, {"_id": 0}, sort=[("created_at", 1)]
    )
    if not target:
        target = {
            "id": f"prod_{uuid.uuid4().hex[:12]}",
            "client_id": client_id,
            "name": "Carteira geral",
            "type": "Carteira / multi-produto",
            "stage": "vendas",
            "notes": "Produto criado automaticamente para abrigar os arquivos enviados antes da separação por produto.",
            "is_deleted": False,
            "created_at": datetime.now(timezone.utc).isoformat(),
        }
        await db.cms_client_products.insert_one(dict(target))
    for coll in SCOPED_COLLECTIONS:
        await db[coll].update_many(
            {"client_id": client_id, "product_id": {"$in": [None, ""]}},
            {"$set": {"product_id": target["id"]}},
        )
    return target["id"]


async def list_products(db: AsyncIOMotorDatabase, client_id: str) -> List[Dict[str, Any]]:
    await ensure_default_product(db, client_id)
    products = await db.cms_client_products.find(
        {"client_id": client_id, "is_deleted": {"$ne": True}}, {"_id": 0}
    ).sort("created_at", 1).to_list(200)
    for p in products:
        p["sources"] = await db.ci_sources.count_documents(
            {"client_id": client_id, "product_id": p["id"], "is_deleted": {"$ne": True}, "active": True}
        )
        p["research"] = await db.ci_research.count_documents(
            {"client_id": client_id, "product_id": p["id"], "is_deleted": {"$ne": True}}
        )
    return products


def register_product_routes(router: APIRouter, db: AsyncIOMotorDatabase, client_dep):
    """Monta /api/client/intel/products/* (o /products puro já é do CMS)."""

    def _cid(user: Dict) -> str:
        cid = user.get("id") or user.get("client_id")
        if not cid:
            raise HTTPException(401, "Sessão de cliente inválida")
        return cid

    @router.get("/intel/products/stages")
    async def products_stages(user: Dict = Depends(client_dep)):
        return {"stages": PRODUCT_STAGES}

    @router.get("/intel/products")
    async def products_list(user: Dict = Depends(client_dep)):
        return await list_products(db, _cid(user))

    @router.post("/intel/products")
    async def products_create(payload: Dict, user: Dict = Depends(client_dep)):
        data, _unset = _clean(payload)
        if not data.get("name"):
            raise HTTPException(400, "Dê um nome ao produto (ex: Residencial Jardim Europa).")
        doc = {
            "id": f"prod_{uuid.uuid4().hex[:12]}",
            "client_id": _cid(user),
            "stage": "lancamento",
            "status": "Ativo",
            **data,
            "is_deleted": False,
            "created_by": user.get("email") or "cliente",
            "created_at": datetime.now(timezone.utc).isoformat(),
        }
        await db.cms_client_products.insert_one(dict(doc))
        doc.pop("_id", None)
        return {**doc, "sources": 0, "research": 0}

    @router.patch("/intel/products/{product_id}")
    async def products_update(product_id: str, payload: Dict, user: Dict = Depends(client_dep)):
        prod = await db.cms_client_products.find_one({"id": product_id, "client_id": _cid(user)}, {"_id": 0})
        if not prod:
            raise HTTPException(404, "Produto não encontrado")
        data, unset = _clean(payload)
        update: Dict[str, Any] = {"$set": {
            **data, "updated_by": user.get("email") or "cliente",
            "updated_at": datetime.now(timezone.utc).isoformat(),
        }}
        if unset:
            update["$unset"] = {k: "" for k in unset}
        await db.cms_client_products.update_one({"id": product_id}, update)
        return {**{k: v for k, v in prod.items() if k not in unset}, **data}

    @router.delete("/intel/products/{product_id}")
    async def products_delete(product_id: str, user: Dict = Depends(client_dep)):
        client_id = _cid(user)
        prod = await db.cms_client_products.find_one({"id": product_id, "client_id": client_id}, {"_id": 0})
        if not prod:
            raise HTTPException(404, "Produto não encontrado")
        await db.cms_client_products.update_one({"id": product_id}, {"$set": {"is_deleted": True}})
        # Os arquivos saem do cálculo junto com o produto (nada é apagado de fato).
        await db.ci_sources.update_many(
            {"client_id": client_id, "product_id": product_id}, {"$set": {"is_deleted": True, "active": False}}
        )
        await db.ci_research.update_many(
            {"client_id": client_id, "product_id": product_id}, {"$set": {"is_deleted": True}}
        )
        return {"ok": True}


def register_product_admin_routes(admin_router: APIRouter, db: AsyncIOMotorDatabase, admin_dep):
    @admin_router.get("/intel/{client_id}/products")
    async def admin_products(client_id: str, user: Dict = Depends(admin_dep)):
        return await list_products(db, client_id)
