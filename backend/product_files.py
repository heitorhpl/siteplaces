"""
Repositório de arquivos do produto — projeto em PDF, memorial descritivo,
tabela de preços, plantas, licenças. Fica preso ao produto imobiliário, porque
memorial de um empreendimento não serve para outro.

Cliente e Places sobem arquivos no mesmo lugar; o link de pasta externa
(`drive_folder_url` na ficha) continua valendo para quem prefere o Drive.
"""
from __future__ import annotations

import uuid
from urllib.parse import quote
from datetime import datetime, timezone
from typing import Any, Dict, List, Optional

from fastapi import APIRouter, Depends, File, Form, HTTPException, Response, UploadFile
from motor.motor_asyncio import AsyncIOMotorDatabase

from http_files import content_disposition

MAX_FILE_BYTES = 80 * 1024 * 1024

DOC_TYPES = [
    "Projeto arquitetônico", "Memorial descritivo", "Tabela de preços", "Plantas humanizadas",
    "Implantação", "Imagens 3D / perspectivas", "Estudo de viabilidade", "Licenças e aprovações",
    "Matrícula / documentação legal", "Manual do proprietário", "Apresentação comercial",
    "Book de acabamentos", "Contrato padrão de venda", "Cronograma de obra", "Outro",
]

MIME_BY_EXT = {
    "pdf": "application/pdf", "jpg": "image/jpeg", "jpeg": "image/jpeg", "png": "image/png",
    "webp": "image/webp", "xlsx": "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
    "docx": "application/vnd.openxmlformats-officedocument.wordprocessingml.document",
    "pptx": "application/vnd.openxmlformats-officedocument.presentationml.presentation",
    "dwg": "application/acad", "zip": "application/zip",
}


def _public(f: Dict[str, Any]) -> Dict[str, Any]:
    return {k: v for k, v in f.items() if k not in ("_id", "storage_path")}


async def _store(db: AsyncIOMotorDatabase, put_object, client_id: str, product_id: str,
                 file: UploadFile, doc_type: str, title: str, uploader: str) -> Dict[str, Any]:
    raw = await file.read()
    if len(raw) > MAX_FILE_BYTES:
        raise HTTPException(413, "Arquivo acima de 80MB.")
    ext = (file.filename or "arquivo").rsplit(".", 1)[-1].lower()
    mime = MIME_BY_EXT.get(ext, file.content_type or "application/octet-stream")
    file_id = f"pf_{uuid.uuid4().hex[:12]}"
    stored = put_object(f"places-cms/product-files/{file_id}.{ext}", raw, mime)
    doc = {
        "id": file_id, "client_id": client_id, "product_id": product_id,
        "title": title or file.filename, "doc_type": doc_type or "Outro",
        "filename": file.filename, "mime": mime, "size": len(raw),
        "storage_path": stored["path"], "is_deleted": False,
        "uploaded_by": uploader, "created_at": datetime.now(timezone.utc).isoformat(),
    }
    await db.cms_client_product_files.insert_one(dict(doc))
    return _public(doc)


def register_product_file_routes(router: APIRouter, db: AsyncIOMotorDatabase, client_dep, put_object, get_object):
    def _cid(user: Dict) -> str:
        cid = user.get("id") or user.get("client_id")
        if not cid:
            raise HTTPException(401, "Sessão de cliente inválida")
        return cid

    async def _own(client_id: str, product_id: str):
        prod = await db.cms_client_products.find_one(
            {"id": product_id, "client_id": client_id, "is_deleted": {"$ne": True}}, {"_id": 0, "id": 1}
        )
        if not prod:
            raise HTTPException(404, "Produto não encontrado")

    @router.get("/product-files/types")
    async def file_types(user: Dict = Depends(client_dep)):
        return {"types": DOC_TYPES}

    @router.get("/product-files/{product_id}")
    async def files_list(product_id: str, user: Dict = Depends(client_dep)):
        client_id = _cid(user)
        await _own(client_id, product_id)
        files = await db.cms_client_product_files.find(
            {"client_id": client_id, "product_id": product_id, "is_deleted": {"$ne": True}},
            {"_id": 0, "storage_path": 0},
        ).sort("created_at", -1).to_list(300)
        return {"files": files, "types": DOC_TYPES}

    @router.post("/product-files/{product_id}")
    async def files_upload(
        product_id: str,
        file: UploadFile = File(...),
        doc_type: str = Form("Outro"),
        title: str = Form(""),
        user: Dict = Depends(client_dep),
    ):
        client_id = _cid(user)
        await _own(client_id, product_id)
        return await _store(db, put_object, client_id, product_id, file, doc_type, title,
                            user.get("email") or "cliente")

    @router.get("/product-files/file/{file_id}/download")
    async def files_download(file_id: str, user: Dict = Depends(client_dep)):
        rec = await db.cms_client_product_files.find_one({"id": file_id, "client_id": _cid(user)}, {"_id": 0})
        if not rec or not rec.get("storage_path"):
            raise HTTPException(404, "Arquivo não encontrado")
        data, ctype = get_object(rec["storage_path"])
        return Response(content=data, media_type=rec.get("mime") or ctype,
                        headers={"Content-Disposition": content_disposition(rec.get("filename") or "arquivo")})

    @router.delete("/product-files/file/{file_id}")
    async def files_delete(file_id: str, user: Dict = Depends(client_dep)):
        r = await db.cms_client_product_files.update_one(
            {"id": file_id, "client_id": _cid(user)}, {"$set": {"is_deleted": True}}
        )
        if not r.matched_count:
            raise HTTPException(404, "Arquivo não encontrado")
        return {"ok": True}


def register_product_file_admin_routes(admin_router: APIRouter, db: AsyncIOMotorDatabase, admin_dep, put_object):
    @admin_router.get("/client-product-files")
    async def admin_files(product_id: str, user: Dict = Depends(admin_dep)):
        files = await db.cms_client_product_files.find(
            {"product_id": product_id, "is_deleted": {"$ne": True}}, {"_id": 0, "storage_path": 0}
        ).sort("created_at", -1).to_list(300)
        return {"files": files, "types": DOC_TYPES}

    @admin_router.post("/client-product-files")
    async def admin_upload(
        file: UploadFile = File(...),
        product_id: str = Form(...),
        doc_type: str = Form("Outro"),
        title: str = Form(""),
        user: Dict = Depends(admin_dep),
    ):
        prod = await db.cms_client_products.find_one({"id": product_id}, {"_id": 0, "client_id": 1})
        if not prod:
            raise HTTPException(404, "Produto não encontrado")
        return await _store(db, put_object, prod.get("client_id") or "", product_id, file, doc_type, title,
                            user.get("email") or "places")

    @admin_router.delete("/client-product-files/{file_id}")
    async def admin_delete(file_id: str, user: Dict = Depends(admin_dep)):
        await db.cms_client_product_files.update_one({"id": file_id}, {"$set": {"is_deleted": True}})
        return {"ok": True}
