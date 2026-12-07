"""
Painel de atualização da Área do Cliente — a visão da Places sobre o que cada
cliente enxerga hoje: produtos, contratos, governança, aprovações, publicações,
demandas e arquivos. Serve para a equipe ver num lugar só o que falta alimentar.
"""
from __future__ import annotations

from datetime import date, datetime, timezone
from typing import Any, Dict, List

from fastapi import APIRouter, Depends
from motor.motor_asyncio import AsyncIOMotorDatabase

from contracts import contract_life, contract_products


def register_client_hub_routes(admin_router: APIRouter, db: AsyncIOMotorDatabase, admin_dep):
    @admin_router.get("/client-area-overview")
    async def overview(client_id: str, user: Dict = Depends(admin_dep)):
        base = {"client_id": client_id, "is_deleted": {"$ne": True}}

        products = await db.cms_client_products.find(base, {"_id": 0}).to_list(300)
        actives = [p for p in products if (p.get("status") or "Ativo") == "Ativo"]
        contracts = await db.cms_client_contracts.find(base, {"_id": 0, "storage_path": 0}).to_list(200)
        approvals = await db.cms_client_approvals.find(base, {"_id": 0, "storage_path": 0}).to_list(500)
        demands = await db.cms_client_demands.find(base, {"_id": 0}).to_list(500)
        files = await db.cms_client_product_files.find(base, {"_id": 0, "storage_path": 0}).to_list(500)
        gov = await db.cms_governance.find(
            {"is_deleted": {"$ne": True}, "$or": [{"audience": "all"}, {"audience": client_id}]}, {"_id": 0, "storage_path": 0}
        ).to_list(300)
        pubs = await db.ci_publications.count_documents(
            {"is_deleted": {"$ne": True}, "$or": [{"audience": "all"}, {"audience": client_id}]}
        )
        sources = await db.ci_sources.count_documents({**base, "active": True})
        members = await db.cms_clients_auth.count_documents({"parent_client_id": client_id, "is_deleted": {"$ne": True}})

        # Produtos ativos sem contrato que os cubra — a pendência que mais dói.
        uncovered = [p["name"] for p in actives
                     if not any((not contract_products(c)) or p["id"] in contract_products(c) for c in contracts)]
        expiring = []
        for c in contracts:
            life = contract_life(c)
            if (c.get("status") or "Ativo") == "Ativo" and life.get("days_left") is not None and 0 <= life["days_left"] <= 60:
                expiring.append({"cycle": c.get("cycle"), "number": c.get("number"),
                                 "days_left": life["days_left"], "end_date": c.get("end_date")})
        no_files = [p["name"] for p in actives if not any(f.get("product_id") == p["id"] for f in files)]

        gov_by_section = {}
        for g in gov:
            gov_by_section[g["section"]] = gov_by_section.get(g["section"], 0) + 1

        return {
            "counts": {
                "products_active": len(actives),
                "products_total": len(products),
                "contracts": len(contracts),
                "contracts_active": sum(1 for c in contracts if (c.get("status") or "Ativo") == "Ativo"),
                "approvals_pending": sum(1 for a in approvals if a.get("status") == "pendente"),
                "approvals_total": len(approvals),
                "demands_open": sum(1 for d in demands if (d.get("status") or "open") == "open"),
                "demands_total": len(demands),
                "product_files": len(files),
                "publications": pubs,
                "intel_sources": sources,
                "account_users": members + 1,
                "governance": sum(gov_by_section.values()),
            },
            "governance_by_section": gov_by_section,
            "pending": {
                "products_without_contract": uncovered,
                "contracts_expiring": expiring,
                "products_without_files": no_files,
                "clickup_unsynced": sum(1 for d in demands if d.get("clickup_status") not in (None, "criada")),
            },
        }
