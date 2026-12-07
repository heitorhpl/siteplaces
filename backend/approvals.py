"""
Aprovações — a Places sobe o que precisa de aval (peça em JPG, orçamento, texto,
vídeo, plano de mídia) e qualquer usuário da conta aprova ou reprova. Enquanto
ninguém decide fica PENDENTE; depois passa a "Aprovado por Fulano".

Organização: a mesma peça pode ser lida por ano, por contrato/ciclo, por
campanha/projeto, por tipo ou por status — por isso cada item carrega todas as
chaves e o cliente escolhe o agrupamento na tela.
"""
from __future__ import annotations

import uuid
from urllib.parse import quote
from datetime import datetime, timezone
from typing import Any, Dict, List, Optional

from fastapi import APIRouter, Depends, File, Form, HTTPException, Response, UploadFile
from motor.motor_asyncio import AsyncIOMotorDatabase

from http_files import content_disposition

MAX_APPROVAL_BYTES = 40 * 1024 * 1024

CATEGORIES = [
    {"id": "peca", "label": "Peça / criativo", "icon": "image"},
    {"id": "orcamento", "label": "Orçamento", "icon": "receipt"},
    {"id": "texto", "label": "Texto / copy", "icon": "type"},
    {"id": "video", "label": "Vídeo / roteiro", "icon": "clapperboard"},
    {"id": "midia", "label": "Plano de mídia", "icon": "target"},
    {"id": "estrategia", "label": "Estratégia / apresentação", "icon": "compass"},
    {"id": "outro", "label": "Outro material", "icon": "file"},
]
CATEGORY_IDS = {c["id"] for c in CATEGORIES}

MIME_BY_EXT = {
    "jpg": "image/jpeg", "jpeg": "image/jpeg", "png": "image/png", "webp": "image/webp",
    "gif": "image/gif", "pdf": "application/pdf", "txt": "text/plain", "doc": "application/msword",
    "docx": "application/vnd.openxmlformats-officedocument.wordprocessingml.document",
    "mp4": "video/mp4",
}


def _public(a: Dict[str, Any]) -> Dict[str, Any]:
    return {k: v for k, v in a.items() if k not in ("_id", "storage_path")}


def register_approval_routes(router: APIRouter, db: AsyncIOMotorDatabase, client_dep, get_object):
    def _cid(user: Dict) -> str:
        cid = user.get("id") or user.get("client_id")
        if not cid:
            raise HTTPException(401, "Sessão de cliente inválida")
        return cid

    @router.get("/approvals")
    async def approvals_list(user: Dict = Depends(client_dep), status: Optional[str] = None):
        client_id = _cid(user)
        q: Dict[str, Any] = {"client_id": client_id, "is_deleted": {"$ne": True}}
        if status:
            q["status"] = status
        items = await db.cms_client_approvals.find(q, {"_id": 0, "storage_path": 0}).sort("created_at", -1).to_list(500)
        products = await db.cms_client_products.find(
            {"client_id": client_id, "is_deleted": {"$ne": True}}, {"_id": 0, "id": 1, "name": 1}
        ).to_list(200)
        contracts = await db.cms_client_contracts.find(
            {"client_id": client_id, "is_deleted": {"$ne": True}}, {"_id": 0, "id": 1, "cycle": 1, "number": 1}
        ).to_list(200)
        pnames = {p["id"]: p["name"] for p in products}
        cnames = {c["id"]: f'{c.get("cycle") or "Contrato"}{" · " + c["number"] if c.get("number") else ""}' for c in contracts}
        camps = await db.cms_client_campaigns.find(
            {"client_id": client_id, "is_deleted": {"$ne": True}}, {"_id": 0, "id": 1, "name": 1, "kind": 1}
        ).to_list(300)
        camp_names = {c["id"]: c["name"] for c in camps}
        for a in items:
            a["product_name"] = pnames.get(a.get("product_id") or "", "")
            a["contract_name"] = cnames.get(a.get("contract_id") or "", "")
            a["campaign"] = camp_names.get(a.get("campaign_id") or "", a.get("campaign") or "")
        return {
            "items": items,
            "categories": CATEGORIES,
            "counts": {
                "pendente": sum(1 for a in items if a.get("status") == "pendente"),
                "aprovado": sum(1 for a in items if a.get("status") == "aprovado"),
                "reprovado": sum(1 for a in items if a.get("status") == "reprovado"),
            },
        }

    @router.get("/approvals/{item_id}/file")
    async def approval_file(item_id: str, user: Dict = Depends(client_dep)):
        rec = await db.cms_client_approvals.find_one({"id": item_id, "client_id": _cid(user)}, {"_id": 0})
        if not rec or not rec.get("storage_path"):
            raise HTTPException(404, "Arquivo não encontrado")
        data, ctype = get_object(rec["storage_path"])
        return Response(content=data, media_type=rec.get("mime") or ctype,
                        headers={"Content-Disposition": content_disposition(rec.get("filename") or "arquivo")})

    @router.post("/approvals/{item_id}/decide")
    async def approval_decide(item_id: str, payload: Dict[str, Any], user: Dict = Depends(client_dep)):
        rec = await db.cms_client_approvals.find_one({"id": item_id, "client_id": _cid(user)}, {"_id": 0})
        if not rec:
            raise HTTPException(404, "Item não encontrado")
        approved = bool(payload.get("approved"))
        decision = {
            "status": "aprovado" if approved else "reprovado",
            "decided_by": user.get("name") or user.get("email"),
            "decided_by_email": user.get("email"),
            "decided_at": datetime.now(timezone.utc).isoformat(),
            "decision_notes": payload.get("notes") or "",
        }
        await db.cms_client_approvals.update_one({"id": item_id}, {"$set": decision})
        return {**_public(rec), **decision}


def register_approval_admin_routes(admin_router: APIRouter, db: AsyncIOMotorDatabase, admin_dep, put_object):
    @admin_router.get("/client-approvals/meta")
    async def approvals_meta(user: Dict = Depends(admin_dep)):
        return {"categories": CATEGORIES}

    @admin_router.get("/client-approvals")
    async def approvals_admin_list(client_id: str, user: Dict = Depends(admin_dep)):
        items = await db.cms_client_approvals.find(
            {"client_id": client_id, "is_deleted": {"$ne": True}}, {"_id": 0, "storage_path": 0}
        ).sort("created_at", -1).to_list(500)
        return {"items": items}

    @admin_router.post("/client-approvals")
    async def approval_create(
        file: UploadFile = File(...),
        client_id: str = Form(...),
        title: str = Form(""),
        category: str = Form("peca"),
        product_id: str = Form(""),
        contract_id: str = Form(""),
        campaign_id: str = Form(""),
        campaign: str = Form(""),
        notes: str = Form(""),
        ref_date: str = Form(""),
        user: Dict = Depends(admin_dep),
    ):
        if category not in CATEGORY_IDS:
            raise HTTPException(400, "Categoria inválida")
        raw = await file.read()
        if len(raw) > MAX_APPROVAL_BYTES:
            raise HTTPException(413, "Arquivo acima de 40MB.")
        ext = (file.filename or "arquivo").rsplit(".", 1)[-1].lower()
        mime = MIME_BY_EXT.get(ext, file.content_type or "application/octet-stream")
        item_id = f"apr_{uuid.uuid4().hex[:12]}"
        stored = put_object(f"places-cms/approvals/{item_id}.{ext}", raw, mime)
        ref = ref_date or datetime.now(timezone.utc).date().isoformat()
        doc = {
            "id": item_id, "client_id": client_id, "title": title or file.filename,
            "category": category, "product_id": product_id or "", "contract_id": contract_id or "",
            "campaign_id": campaign_id or "", "campaign": campaign or "", "notes": notes or "", "ref_date": ref, "year": ref[:4],
            "filename": file.filename, "mime": mime, "size": len(raw), "storage_path": stored["path"],
            "status": "pendente", "is_deleted": False,
            "sent_by": user.get("email"), "created_at": datetime.now(timezone.utc).isoformat(),
        }
        await db.cms_client_approvals.insert_one(dict(doc))
        return _public(doc)

    @admin_router.delete("/client-approvals/{item_id}")
    async def approval_delete(item_id: str, user: Dict = Depends(admin_dep)):
        await db.cms_client_approvals.update_one({"id": item_id}, {"$set": {"is_deleted": True}})
        return {"ok": True}
