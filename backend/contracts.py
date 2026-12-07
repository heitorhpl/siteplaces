"""
Contratos, boletos e notas fiscais.

O contrato é a espinha do relacionamento: dele saem o ciclo (1º contrato, 2º…),
a barra de vida que aparece na Visão Geral e a prateleira de boletos e notas do
Financeiro. Tudo é PDF enviado pela Places no CMS, arrastando.
"""
from __future__ import annotations

import uuid
from datetime import date, datetime, timezone
from typing import Any, Dict, List, Optional

from fastapi import APIRouter, Depends, File, Form, HTTPException, Response, UploadFile
from motor.motor_asyncio import AsyncIOMotorDatabase

from http_files import content_disposition

MAX_DOC_BYTES = 40 * 1024 * 1024

CYCLES = ["1º contrato", "2º contrato", "3º contrato", "4º contrato", "5º contrato ou mais"]
MAX_CYCLES = 12
CONTRACT_STATUS = ["Ativo", "Em renovação", "Encerrado", "Suspenso"]
BILLING_STATUS = ["Em aberto", "Pago", "Vencido", "Cancelado"]


def _parse(d: Any) -> Optional[date]:
    if not d:
        return None
    try:
        return datetime.fromisoformat(str(d)[:10]).date()
    except ValueError:
        return None


def cycle_label(n: Any) -> str:
    """Ciclo do contrato: o primeiro é o contrato inicial, os seguintes são renovações."""
    try:
        n = int(n)
    except (TypeError, ValueError):
        return ""
    return "Contrato inicial" if n <= 1 else f"Renovação {n - 1}"


def contract_products(contract: Dict[str, Any]) -> List[str]:
    """Produto e contrato são entidades separadas: um contrato pode cobrir vários
    produtos, e lista vazia significa guarda-chuva (cobre a carteira toda)."""
    ids = contract.get("product_ids")
    if ids:
        return [i for i in ids if i]
    legacy = contract.get("product_id")
    return [legacy] if legacy else []


def contract_covers(contract: Dict[str, Any], product_id: str) -> bool:
    """Contrato institucional é da incorporadora, não de um produto. Sem produtos
    e sem marca de institucional, vale como guarda-chuva da carteira toda."""
    ids = contract_products(contract)
    if ids:
        return product_id in ids
    return not contract.get("is_institutional")


def contract_life(contract: Dict[str, Any]) -> Dict[str, Any]:
    """Quanto do contrato já correu — é isso que vira a barrinha de vida."""
    start, end = _parse(contract.get("start_date")), _parse(contract.get("end_date"))
    if not start or not end or end <= start:
        return {"pct": None, "days_total": None, "days_left": None, "days_elapsed": None, "phase": "sem_datas"}
    today = date.today()
    total = (end - start).days
    elapsed = max(0, min(total, (today - start).days))
    left = (end - today).days
    pct = round(100 * elapsed / total)
    phase = "futuro" if today < start else ("encerrado" if today > end else ("reta_final" if left <= 60 else "vigente"))
    return {"pct": pct, "days_total": total, "days_elapsed": elapsed, "days_left": left, "phase": phase}


async def _contracts_for(db: AsyncIOMotorDatabase, client_id: str) -> List[Dict[str, Any]]:
    contracts = await db.cms_client_contracts.find(
        {"client_id": client_id, "is_deleted": {"$ne": True}}, {"_id": 0, "storage_path": 0}
    ).sort("start_date", -1).to_list(200)
    products = await db.cms_client_products.find(
        {"client_id": client_id, "is_deleted": {"$ne": True}}, {"_id": 0, "id": 1, "name": 1, "photo": 1, "stage": 1, "status": 1}
    ).to_list(200)
    by_id = {p["id"]: p for p in products}
    for c in contracts:
        ids = contract_products(c)
        c["product_ids"] = ids
        c["products"] = [{"id": i, "name": (by_id.get(i) or {}).get("name") or "produto removido"} for i in ids]
        c["is_umbrella"] = (not ids) and not c.get("is_institutional")
        c["is_institutional"] = bool(c.get("is_institutional"))
        c["product_name"] = (
            "Contrato institucional · incorporadora" if c["is_institutional"]
            else "Contrato guarda-chuva · carteira toda" if not ids
            else (c["products"][0]["name"] if len(ids) == 1 else f'{len(ids)} produtos')
        )
        c["product_photo"] = (by_id.get(ids[0]) or {}).get("photo") if ids else None
        c["life"] = contract_life(c)
        if c.get("cycle_number"):
            c["cycle_number"] = int(c["cycle_number"])
            c["cycle"] = cycle_label(c["cycle_number"])
        else:
            c["cycle_number"] = 1
            c["cycle"] = c.get("cycle") or cycle_label(1)
        docs = await db.cms_client_billing.find(
            {"contract_id": c["id"], "is_deleted": {"$ne": True}}, {"_id": 0, "storage_path": 0}
        ).sort("competence", 1).to_list(400)
        today = date.today().isoformat()
        for d in docs:
            if d.get("status") == "Em aberto" and d.get("due_date") and d["due_date"][:10] < today:
                d["status"] = "Vencido"
        c["boletos"] = [d for d in docs if d.get("kind") == "boleto"]
        c["notas"] = [d for d in docs if d.get("kind") == "nf"]
    return contracts


def register_contract_routes(router: APIRouter, db: AsyncIOMotorDatabase, client_dep, get_object):
    def _cid(user: Dict) -> str:
        cid = user.get("id") or user.get("client_id")
        if not cid:
            raise HTTPException(401, "Sessão de cliente inválida")
        return cid

    @router.get("/contracts")
    async def contracts_list(user: Dict = Depends(client_dep), product_id: Optional[str] = None):
        contracts = await _contracts_for(db, _cid(user))
        if product_id:
            contracts = [c for c in contracts if contract_covers(c, product_id)]
        return {"contracts": contracts}

    @router.get("/contracts/lifecycle")
    async def contracts_lifecycle(user: Dict = Depends(client_dep)):
        """Produtos ativos + ciclo contratual, para a faixa larga da Visão Geral."""
        client_id = _cid(user)
        products = await db.cms_client_products.find(
            {"client_id": client_id, "is_deleted": {"$ne": True}}, {"_id": 0}
        ).sort("created_at", 1).to_list(200)
        contracts = await db.cms_client_contracts.find(
            {"client_id": client_id, "is_deleted": {"$ne": True}}, {"_id": 0, "storage_path": 0}
        ).to_list(200)
        rows = []
        for p in products:
            if (p.get("status") or "Ativo") != "Ativo":
                continue
            mine = [c for c in contracts if contract_covers(c, p["id"])]
            dedicated = [c for c in mine if contract_products(c)]
            active = next((c for c in (dedicated or mine) if (c.get("status") or "Ativo") == "Ativo"), None) \
                or ((dedicated or mine)[0] if mine else None)
            rows.append({
                "product_id": p["id"], "name": p.get("name"), "stage": p.get("stage"),
                "city": p.get("city"), "photo": p.get("photo"), "type": p.get("type"),
                "contract": ({
                    "id": active["id"], "cycle": active.get("cycle"), "number": active.get("number"),
                    "start_date": active.get("start_date"), "end_date": active.get("end_date"),
                    "status": active.get("status"), "monthly_value": active.get("monthly_value"),
                    "scope": active.get("scope"),
                    "is_umbrella": not contract_products(active),
                } if active else None),
                "life": contract_life(active) if active else {"pct": None, "phase": "sem_contrato"},
                "cycles_total": len(dedicated or mine),
            })
        return {"products": rows}

    @router.get("/contracts/file/{doc_id}")
    async def contract_file(doc_id: str, user: Dict = Depends(client_dep)):
        client_id = _cid(user)
        rec = await db.cms_client_contracts.find_one({"id": doc_id, "client_id": client_id}, {"_id": 0}) or \
            await db.cms_client_billing.find_one({"id": doc_id, "client_id": client_id}, {"_id": 0})
        if not rec or not rec.get("storage_path"):
            raise HTTPException(404, "Arquivo não encontrado")
        data, ctype = get_object(rec["storage_path"])
        return Response(content=data, media_type=ctype or "application/pdf",
                        headers={"Content-Disposition": content_disposition(rec.get("filename") or "documento.pdf")})


def register_contract_admin_routes(admin_router: APIRouter, db: AsyncIOMotorDatabase, admin_dep, put_object):
    @admin_router.get("/client-contracts/meta")
    async def contracts_meta(user: Dict = Depends(admin_dep)):
        return {
            "cycles": [{"value": n, "label": cycle_label(n)} for n in range(1, MAX_CYCLES + 1)],
            "status": CONTRACT_STATUS, "billing_status": BILLING_STATUS,
        }

    @admin_router.get("/client-contracts")
    async def contracts_admin_list(client_id: str, user: Dict = Depends(admin_dep)):
        return {"contracts": await _contracts_for(db, client_id)}

    @admin_router.post("/client-contracts")
    async def contract_create(payload: Dict[str, Any], user: Dict = Depends(admin_dep)):
        if not payload.get("client_id"):
            raise HTTPException(400, "Escolha o cliente.")
        doc = {
            "id": f"ctr_{uuid.uuid4().hex[:12]}",
            "client_id": payload["client_id"],
            "product_ids": [p for p in (payload.get("product_ids") or []) if p],
            "product_id": payload.get("product_id") or "",
            "cycle_number": int(payload.get("cycle_number") or 1),
            "cycle": cycle_label(payload.get("cycle_number") or 1),
            "renewal_of": payload.get("renewal_of") or "",
            "is_institutional": bool(payload.get("is_institutional")),
            "number": payload.get("number") or "",
            "scope": payload.get("scope") or "",
            "start_date": payload.get("start_date") or "",
            "end_date": payload.get("end_date") or "",
            "monthly_value": payload.get("monthly_value") or "",
            "status": payload.get("status") or "Ativo",
            "is_deleted": False,
            "created_at": datetime.now(timezone.utc).isoformat(),
            "created_by": user.get("email"),
        }
        await db.cms_client_contracts.insert_one(dict(doc))
        return {**doc, "life": contract_life(doc), "boletos": [], "notas": []}

    @admin_router.patch("/client-contracts/{contract_id}")
    async def contract_update(contract_id: str, payload: Dict[str, Any], user: Dict = Depends(admin_dep)):
        upd = {k: v for k, v in payload.items()
               if k in ("product_ids", "product_id", "cycle_number", "renewal_of", "is_institutional",
                        "number", "scope", "start_date", "end_date", "monthly_value", "status")}
        if "cycle_number" in upd:
            upd["cycle_number"] = int(upd["cycle_number"] or 1)
            upd["cycle"] = cycle_label(upd["cycle_number"])
        if not upd:
            raise HTTPException(400, "Nada para atualizar")
        r = await db.cms_client_contracts.update_one({"id": contract_id}, {"$set": upd})
        if not r.matched_count:
            raise HTTPException(404, "Contrato não encontrado")
        return {"ok": True}

    @admin_router.post("/client-contracts/{contract_id}/pdf")
    async def contract_pdf(contract_id: str, file: UploadFile = File(...), user: Dict = Depends(admin_dep)):
        contract = await db.cms_client_contracts.find_one({"id": contract_id}, {"_id": 0})
        if not contract:
            raise HTTPException(404, "Contrato não encontrado")
        raw = await file.read()
        if len(raw) > MAX_DOC_BYTES:
            raise HTTPException(413, "PDF acima de 40MB.")
        stored = put_object(f"places-cms/contracts/{contract_id}.pdf", raw, "application/pdf")
        await db.cms_client_contracts.update_one({"id": contract_id}, {"$set": {
            "storage_path": stored["path"], "filename": file.filename, "size": len(raw),
        }})
        return {"ok": True, "filename": file.filename}

    @admin_router.delete("/client-contracts/{contract_id}")
    async def contract_delete(contract_id: str, user: Dict = Depends(admin_dep)):
        await db.cms_client_contracts.update_one({"id": contract_id}, {"$set": {"is_deleted": True}})
        await db.cms_client_billing.update_many({"contract_id": contract_id}, {"$set": {"is_deleted": True}})
        return {"ok": True}

    @admin_router.post("/client-billing")
    async def billing_upload(
        file: UploadFile = File(...),
        contract_id: str = Form(...),
        kind: str = Form(...),
        competence: str = Form(""),
        due_date: str = Form(""),
        amount: str = Form(""),
        status: str = Form("Em aberto"),
        user: Dict = Depends(admin_dep),
    ):
        if kind not in ("boleto", "nf"):
            raise HTTPException(400, "Tipo deve ser boleto ou nf")
        contract = await db.cms_client_contracts.find_one({"id": contract_id}, {"_id": 0})
        if not contract:
            raise HTTPException(404, "Contrato não encontrado")
        raw = await file.read()
        if len(raw) > MAX_DOC_BYTES:
            raise HTTPException(413, "PDF acima de 40MB.")
        doc_id = f"bil_{uuid.uuid4().hex[:12]}"
        stored = put_object(f"places-cms/billing/{doc_id}.pdf", raw, "application/pdf")
        doc = {
            "id": doc_id, "client_id": contract["client_id"], "contract_id": contract_id,
            "kind": kind, "competence": competence or "", "due_date": due_date or "",
            "amount": amount or "", "status": status or "Em aberto",
            "filename": file.filename, "storage_path": stored["path"], "size": len(raw),
            "is_deleted": False, "created_at": datetime.now(timezone.utc).isoformat(),
        }
        await db.cms_client_billing.insert_one(dict(doc))
        doc.pop("storage_path", None)
        return doc

    @admin_router.patch("/client-billing/{doc_id}")
    async def billing_update(doc_id: str, payload: Dict[str, Any], user: Dict = Depends(admin_dep)):
        upd = {k: v for k, v in payload.items() if k in ("competence", "due_date", "amount", "status", "kind")}
        if not upd:
            raise HTTPException(400, "Nada para atualizar")
        await db.cms_client_billing.update_one({"id": doc_id}, {"$set": upd})
        return {"ok": True}

    @admin_router.delete("/client-billing/{doc_id}")
    async def billing_delete(doc_id: str, user: Dict = Depends(admin_dep)):
        await db.cms_client_billing.update_one({"id": doc_id}, {"$set": {"is_deleted": True}})
        return {"ok": True}
