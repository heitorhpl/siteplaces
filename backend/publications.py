"""
Publicações Exclusivas — a Places publica PDFs (estudos, relatórios de
tendência, panoramas de mercado) para os clientes. O cliente vê a listagem na
área logada, baixa, e recebe aviso de não lidos ao entrar.

Audiência: `client_id` específico ou "all" (todos os clientes).
"""
from __future__ import annotations

import uuid
from datetime import datetime, timezone
from typing import Any, Dict, List, Optional

from fastapi import APIRouter, Depends, File, Form, HTTPException, Response, UploadFile
from motor.motor_asyncio import AsyncIOMotorDatabase

from http_files import content_disposition

MAX_PUB_BYTES = 60 * 1024 * 1024

CATEGORIES = [
    {"id": "tendencias", "label": "Tendências"},
    {"id": "mercado", "label": "Panorama de mercado"},
    {"id": "pesquisa", "label": "Pesquisa"},
    {"id": "cases", "label": "Cases e benchmarks"},
    {"id": "guia", "label": "Guia prático"},
]


def register_publication_routes(router: APIRouter, db: AsyncIOMotorDatabase, client_dep, get_object):
    def _cid(user: Dict) -> str:
        cid = user.get("id") or user.get("client_id")
        if not cid:
            raise HTTPException(401, "Sessão de cliente inválida")
        return cid

    async def _visible(client_id: str) -> List[Dict[str, Any]]:
        pubs = await db.ci_publications.find(
            {"is_deleted": {"$ne": True}, "$or": [{"audience": "all"}, {"audience": client_id}]}, {"_id": 0}
        ).sort("created_at", -1).to_list(200)
        reads = await db.ci_pub_reads.find({"client_id": client_id}, {"_id": 0, "publication_id": 1}).to_list(500)
        read_ids = {r["publication_id"] for r in reads}
        for p in pubs:
            p["read"] = p["id"] in read_ids
        return pubs

    @router.get("/publications")
    async def publications_list(user: Dict = Depends(client_dep)):
        return await _visible(_cid(user))

    @router.get("/publications/unread")
    async def publications_unread(user: Dict = Depends(client_dep)):
        pubs = await _visible(_cid(user))
        unread = [p for p in pubs if not p["read"]]
        return {"unread": len(unread), "latest": unread[0] if unread else None}

    @router.post("/publications/{pub_id}/read")
    async def publications_read(pub_id: str, user: Dict = Depends(client_dep)):
        client_id = _cid(user)
        await db.ci_pub_reads.update_one(
            {"client_id": client_id, "publication_id": pub_id},
            {"$set": {"read_at": datetime.now(timezone.utc).isoformat()}},
            upsert=True,
        )
        return {"ok": True}

    @router.get("/publications/{pub_id}/download")
    async def publications_download(pub_id: str, user: Dict = Depends(client_dep)):
        client_id = _cid(user)
        pub = await db.ci_publications.find_one(
            {"id": pub_id, "is_deleted": {"$ne": True}, "$or": [{"audience": "all"}, {"audience": client_id}]}, {"_id": 0}
        )
        if not pub:
            raise HTTPException(404, "Publicação não encontrada")
        await db.ci_pub_reads.update_one(
            {"client_id": client_id, "publication_id": pub_id},
            {"$set": {"read_at": datetime.now(timezone.utc).isoformat()}}, upsert=True,
        )
        data, ctype = get_object(pub["storage_path"])
        return Response(content=data, media_type="application/pdf",
                        headers={"Content-Disposition": content_disposition(pub["filename"], inline=False)})


def register_publication_admin_routes(admin_router: APIRouter, db: AsyncIOMotorDatabase, admin_dep, put_object):
    @admin_router.get("/publications/meta")
    async def pub_meta(user: Dict = Depends(admin_dep)):
        return {"categories": CATEGORIES}

    @admin_router.get("/publications")
    async def pub_list(user: Dict = Depends(admin_dep)):
        pubs = await db.ci_publications.find({"is_deleted": {"$ne": True}}, {"_id": 0}).sort("created_at", -1).to_list(300)
        for p in pubs:
            p["reads"] = await db.ci_pub_reads.count_documents({"publication_id": p["id"]})
        return pubs

    @admin_router.post("/publications")
    async def pub_create(
        file: UploadFile = File(...),
        title: str = Form(...),
        summary: str = Form(""),
        category: str = Form("mercado"),
        audience: str = Form("all"),
        user: Dict = Depends(admin_dep),
    ):
        if not (file.filename or "").lower().endswith(".pdf"):
            raise HTTPException(400, "Envie um PDF.")
        raw = await file.read()
        if len(raw) > MAX_PUB_BYTES:
            raise HTTPException(413, "PDF acima de 60MB.")
        pub_id = str(uuid.uuid4())
        stored = put_object(f"places-cms/publications/{pub_id}.pdf", raw, "application/pdf")
        doc = {
            "id": pub_id, "title": title, "summary": summary, "category": category,
            "audience": audience or "all", "filename": file.filename,
            "storage_path": stored["path"], "size": len(raw), "is_deleted": False,
            "published_by": user.get("email") or "places",
            "created_at": datetime.now(timezone.utc).isoformat(),
        }
        await db.ci_publications.insert_one(dict(doc))
        doc.pop("_id", None)
        return doc

    @admin_router.delete("/publications/{pub_id}")
    async def pub_delete(pub_id: str, user: Dict = Depends(admin_dep)):
        await db.ci_publications.update_one({"id": pub_id}, {"$set": {"is_deleted": True}})
        return {"ok": True}
