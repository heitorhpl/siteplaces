"""
Governança — o que rege a relação entre a Places e o cliente: apresentações da
empresa, SLA, regras operacionais e cultura organizacional.

Cada seção é uma vitrine de blocos retangulares. Um bloco é um PDF (enviado no
CMS) ou um vídeo do YouTube (embed). A ordem dos blocos é definida pela Places
no CMS, arrastando — por isso cada item guarda `order`.
"""
from __future__ import annotations

import re
import uuid
from datetime import datetime, timezone
from typing import Any, Dict, List, Optional

from fastapi import APIRouter, Depends, File, Form, HTTPException, Response, UploadFile
from motor.motor_asyncio import AsyncIOMotorDatabase

from http_files import content_disposition

MAX_GOV_BYTES = 60 * 1024 * 1024

SECTIONS = [
    {"id": "apresentacoes", "label": "Apresentações da Empresa", "icon": "presentation",
     "intro": "Quem é a Places, como trabalhamos e o que já entregamos — material para levar à sua diretoria."},
    {"id": "sla", "label": "Service Level Agreement", "icon": "handshake",
     "intro": "Prazos, carências, escopo e o que está combinado entre as partes. Transparência de lado a lado."},
    {"id": "regras", "label": "Regras Operacionais", "icon": "route",
     "intro": "Como pedir, como aprovar, como o fluxo caminha. O manual prático do dia a dia."},
    {"id": "cultura", "label": "Cultura Organizacional", "icon": "sprout",
     "intro": "Princípios, jeito de pensar e o que esperamos de uma parceria longa."},
]
SECTION_IDS = {s["id"] for s in SECTIONS}

YT_RE = re.compile(r"(?:youtu\.be/|v=|embed/|shorts/|live/)([A-Za-z0-9_-]{6,})")


def youtube_id(url: str) -> str:
    m = YT_RE.search(url or "")
    return m.group(1) if m else ""


def _public(item: Dict[str, Any]) -> Dict[str, Any]:
    return {k: v for k, v in item.items() if k not in ("_id", "storage_path")}


def register_governance_routes(router: APIRouter, db: AsyncIOMotorDatabase, client_dep, get_object):
    def _cid(user: Dict) -> str:
        cid = user.get("id") or user.get("client_id")
        if not cid:
            raise HTTPException(401, "Sessão de cliente inválida")
        return cid

    @router.get("/governance/sections")
    async def gov_sections(user: Dict = Depends(client_dep)):
        counts = {}
        for s in SECTIONS:
            counts[s["id"]] = await db.cms_governance.count_documents(
                {"section": s["id"], "is_deleted": {"$ne": True},
                 "$or": [{"audience": "all"}, {"audience": _cid(user)}]}
            )
        return {"sections": [{**s, "items": counts[s["id"]]} for s in SECTIONS]}

    @router.get("/governance/{section}")
    async def gov_items(section: str, user: Dict = Depends(client_dep)):
        if section not in SECTION_IDS:
            raise HTTPException(404, "Seção inexistente")
        items = await db.cms_governance.find(
            {"section": section, "is_deleted": {"$ne": True},
             "$or": [{"audience": "all"}, {"audience": _cid(user)}]}, {"_id": 0}
        ).sort("order", 1).to_list(200)
        meta = next(s for s in SECTIONS if s["id"] == section)
        return {"section": meta, "items": [_public(i) for i in items]}

    @router.get("/governance/item/{item_id}/file")
    async def gov_file(item_id: str, user: Dict = Depends(client_dep)):
        item = await db.cms_governance.find_one(
            {"id": item_id, "is_deleted": {"$ne": True},
             "$or": [{"audience": "all"}, {"audience": _cid(user)}]}, {"_id": 0}
        )
        if not item or not item.get("storage_path"):
            raise HTTPException(404, "Documento não encontrado")
        data, ctype = get_object(item["storage_path"])
        return Response(content=data, media_type=ctype or "application/pdf",
                        headers={"Content-Disposition": content_disposition(item.get("filename") or "documento.pdf")})


def register_governance_admin_routes(admin_router: APIRouter, db: AsyncIOMotorDatabase, admin_dep, put_object):
    async def _next_order(section: str) -> int:
        last = await db.cms_governance.find_one({"section": section}, {"_id": 0, "order": 1}, sort=[("order", -1)])
        return int((last or {}).get("order") or 0) + 1

    @admin_router.get("/governance")
    async def gov_admin_list(section: Optional[str] = None, user: Dict = Depends(admin_dep)):
        q: Dict[str, Any] = {"is_deleted": {"$ne": True}}
        if section:
            q["section"] = section
        items = await db.cms_governance.find(q, {"_id": 0, "storage_path": 0}).sort("order", 1).to_list(400)
        return {"sections": SECTIONS, "items": items}

    @admin_router.post("/governance/pdf")
    async def gov_add_pdf(
        file: UploadFile = File(...),
        section: str = Form(...),
        title: str = Form(...),
        summary: str = Form(""),
        tag: str = Form(""),
        audience: str = Form("all"),
        user: Dict = Depends(admin_dep),
    ):
        if section not in SECTION_IDS:
            raise HTTPException(400, "Seção inválida")
        if not (file.filename or "").lower().endswith(".pdf"):
            raise HTTPException(400, "Envie um PDF.")
        raw = await file.read()
        if len(raw) > MAX_GOV_BYTES:
            raise HTTPException(413, "PDF acima de 60MB.")
        item_id = str(uuid.uuid4())
        stored = put_object(f"places-cms/governance/{item_id}.pdf", raw, "application/pdf")
        doc = {
            "id": item_id, "section": section, "kind": "pdf", "title": title, "summary": summary,
            "tag": tag, "audience": audience or "all", "filename": file.filename,
            "storage_path": stored["path"], "size": len(raw), "order": await _next_order(section),
            "is_deleted": False, "created_at": datetime.now(timezone.utc).isoformat(),
        }
        await db.cms_governance.insert_one(dict(doc))
        return _public(doc)

    @admin_router.post("/governance/video")
    async def gov_add_video(payload: Dict[str, Any], user: Dict = Depends(admin_dep)):
        section = payload.get("section")
        if section not in SECTION_IDS:
            raise HTTPException(400, "Seção inválida")
        vid = youtube_id(payload.get("video_url", ""))
        if not vid:
            raise HTTPException(400, "Link do YouTube não reconhecido.")
        doc = {
            "id": str(uuid.uuid4()), "section": section, "kind": "video",
            "title": payload.get("title") or "Vídeo", "summary": payload.get("summary", ""),
            "tag": payload.get("tag", ""), "audience": payload.get("audience") or "all",
            "video_url": payload["video_url"], "video_id": vid,
            "order": await _next_order(section), "is_deleted": False,
            "created_at": datetime.now(timezone.utc).isoformat(),
        }
        await db.cms_governance.insert_one(dict(doc))
        return _public(doc)

    @admin_router.patch("/governance/{item_id}")
    async def gov_update(item_id: str, payload: Dict[str, Any], user: Dict = Depends(admin_dep)):
        upd = {k: v for k, v in payload.items() if k in ("title", "summary", "tag", "audience", "section", "video_url")}
        if "video_url" in upd:
            vid = youtube_id(upd["video_url"])
            if not vid:
                raise HTTPException(400, "Link do YouTube não reconhecido.")
            upd["video_id"] = vid
        if not upd:
            raise HTTPException(400, "Nada para atualizar")
        r = await db.cms_governance.update_one({"id": item_id}, {"$set": upd})
        if not r.matched_count:
            raise HTTPException(404, "Item não encontrado")
        return {"ok": True}

    @admin_router.post("/governance/reorder")
    async def gov_reorder(payload: Dict[str, Any], user: Dict = Depends(admin_dep)):
        """Recebe a ordem final dos ids da seção, como ficou depois de arrastar."""
        ids: List[str] = payload.get("ids") or []
        for i, item_id in enumerate(ids):
            await db.cms_governance.update_one({"id": item_id}, {"$set": {"order": i + 1}})
        return {"ok": True, "count": len(ids)}

    @admin_router.delete("/governance/{item_id}")
    async def gov_delete(item_id: str, user: Dict = Depends(admin_dep)):
        await db.cms_governance.update_one({"id": item_id}, {"$set": {"is_deleted": True}})
        return {"ok": True}
