"""
Hierarquia da conta — é ela que organiza navegação, CMS e consultas:

    Cliente (empresa)
      ├── Usuários com acesso
      ├── Produtos (empreendimentos)
      │     └── Contratos do produto
      │           └── Ciclo (contrato inicial, renovação 1, renovação 2…)
      │                 └── Campanhas / projetos / ações
      └── Contratos institucionais (da incorporadora, sem produto)

Tudo que o cliente pede, aprova ou paga pendura em algum ponto dessa árvore, e
as telas usam esta rota para montar os seletores em cascata.
"""
from __future__ import annotations

from typing import Any, Dict, List, Optional

from fastapi import APIRouter, Depends, HTTPException
from motor.motor_asyncio import AsyncIOMotorDatabase

from contracts import contract_covers, contract_life, contract_products, cycle_label

CAMPAIGN_KINDS = ["Campanha", "Projeto", "Ação"]


async def build_hierarchy(db: AsyncIOMotorDatabase, client_id: str) -> Dict[str, Any]:
    base = {"client_id": client_id, "is_deleted": {"$ne": True}}
    account = await db.cms_clients_auth.find_one(
        {"id": client_id}, {"_id": 0, "password_hash": 0}
    ) or {}
    people = await db.cms_clients_auth.find(
        {"$or": [{"id": client_id}, {"parent_client_id": client_id}], "is_deleted": {"$ne": True}},
        {"_id": 0, "password_hash": 0},
    ).sort("created_at", 1).to_list(100)
    products = await db.cms_client_products.find(base, {"_id": 0}).sort("created_at", 1).to_list(300)
    contracts = await db.cms_client_contracts.find(base, {"_id": 0, "storage_path": 0}).to_list(200)
    campaigns = await db.cms_client_campaigns.find(base, {"_id": 0}).to_list(500)
    approvals = await db.cms_client_approvals.find(base, {"_id": 0, "storage_path": 0}).to_list(500)
    demands = await db.cms_client_demands.find(base, {"_id": 0}).to_list(500)
    files = await db.cms_client_product_files.find(base, {"_id": 0, "storage_path": 0}).to_list(500)

    for c in contracts:
        c["cycle_number"] = int(c.get("cycle_number") or 1)
        c["cycle"] = cycle_label(c["cycle_number"])
        c["life"] = contract_life(c)
        c["is_institutional"] = bool(c.get("is_institutional"))
        c["product_ids"] = contract_products(c)
        c["is_umbrella"] = (not c["product_ids"]) and not c["is_institutional"]

    def _campaigns_of(contract_id: str, product_id: str = "") -> List[Dict[str, Any]]:
        """Campanha vive dentro de um contrato. Sem contrato amarrado ela fica
        solta no produto — e aparece em `campaigns_unlinked`, não aqui."""
        out = []
        for cp in campaigns:
            if cp.get("contract_id") != contract_id:
                continue
            out.append({
                "id": cp["id"], "name": cp.get("name"), "kind": cp.get("kind") or "Campanha",
                "status": cp.get("status"), "period": cp.get("period"),
                "approvals": sum(1 for a in approvals if a.get("campaign_id") == cp["id"]),
                "demands": sum(1 for d in demands if d.get("campaign_id") == cp["id"]),
            })
        return out

    def _contract_node(c: Dict[str, Any], product_id: str = "") -> Dict[str, Any]:
        return {
            "id": c["id"], "cycle_number": c["cycle_number"], "cycle": c["cycle"],
            "number": c.get("number"), "scope": c.get("scope"), "status": c.get("status") or "Ativo",
            "start_date": c.get("start_date"), "end_date": c.get("end_date"),
            "monthly_value": c.get("monthly_value"), "renewal_of": c.get("renewal_of") or "",
            "is_umbrella": c["is_umbrella"], "is_institutional": c["is_institutional"],
            "life": c["life"], "product_ids": c["product_ids"],
            "campaigns": _campaigns_of(c["id"], product_id),
            "approvals": sum(1 for a in approvals if a.get("contract_id") == c["id"]),
        }

    product_nodes = []
    for p in products:
        covering = sorted(
            [c for c in contracts if contract_covers(c, p["id"])],
            key=lambda c: (c["cycle_number"], c.get("start_date") or ""),
        )
        active = next((c for c in covering if (c.get("status") or "Ativo") == "Ativo"), None)
        loose = [cp for cp in campaigns
                 if (cp.get("product_id") or "") == p["id"] and not cp.get("contract_id")]
        product_nodes.append({
            "id": p["id"], "name": p.get("name"), "status": p.get("status") or "Ativo",
            "stage": p.get("stage"), "city": p.get("city"), "type": p.get("type"), "photo": p.get("photo"),
            "contracts": [_contract_node(c, p["id"]) for c in covering],
            "current_cycle": (active or (covering[-1] if covering else None) or {}).get("cycle_number"),
            "cycles_total": len(covering),
            "campaigns_total": len({cp["id"] for cp in campaigns
                                    if (cp.get("product_id") or "") == p["id"]
                                    or any(cp.get("contract_id") == c["id"] for c in covering)}),
            "campaigns_unlinked": [{"id": cp["id"], "name": cp.get("name"), "kind": cp.get("kind") or "Campanha"} for cp in loose],
            "files": sum(1 for f in files if f.get("product_id") == p["id"]),
            "approvals_pending": sum(1 for a in approvals
                                     if a.get("product_id") == p["id"] and a.get("status") == "pendente"),
            "demands_open": sum(1 for d in demands
                                if d.get("product_id") == p["id"] and (d.get("status") or "open") == "open"),
        })

    institutional = [_contract_node(c) for c in contracts if c["is_institutional"]]

    return {
        "client": {
            "id": client_id, "company": account.get("company") or "",
            "responsible_am": account.get("responsible_am") or "",
            "client_since": account.get("client_since"),
        },
        "users": [{
            "name": u.get("name") or u.get("email"), "email": u.get("email"),
            "role": u.get("account_role") or ("Responsável pela conta" if u["id"] == client_id else "Usuário da conta"),
            "is_owner": u["id"] == client_id,
        } for u in people],
        "products": product_nodes,
        "institutional_contracts": institutional,
        "campaign_kinds": CAMPAIGN_KINDS,
        "totals": {
            "products": len(products),
            "products_active": sum(1 for p in products if (p.get("status") or "Ativo") == "Ativo"),
            "contracts": len(contracts),
            "campaigns": len(campaigns),
            "approvals_pending": sum(1 for a in approvals if a.get("status") == "pendente"),
            "demands_open": sum(1 for d in demands if (d.get("status") or "open") == "open"),
        },
    }


def register_hierarchy_routes(router: APIRouter, db: AsyncIOMotorDatabase, client_dep):
    @router.get("/hierarchy")
    async def client_hierarchy(user: Dict = Depends(client_dep)):
        cid = user.get("id") or user.get("client_id")
        if not cid:
            raise HTTPException(401, "Sessão de cliente inválida")
        return await build_hierarchy(db, cid)


def register_hierarchy_admin_routes(admin_router: APIRouter, db: AsyncIOMotorDatabase, admin_dep):
    @admin_router.get("/client-hierarchy")
    async def admin_hierarchy(client_id: str, user: Dict = Depends(admin_dep)):
        return await build_hierarchy(db, client_id)
