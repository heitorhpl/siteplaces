"""Lado do destino da migração: o site novo puxa o export do site antigo.

Fluxo (página /admin/migracao do painel novo):
 1. O admin clica em "Conectar ao site antigo". O navegador vai para
    <origem>/api/admin/migration/handoff?return_to=<página>, autenticado
    pelo login do painel antigo, e volta com "#migration_token=...".
 2. POST /api/admin/migration/pull/start {source, token}
    Confere o token lendo o manifest da origem e guarda o job (24 h).
 3. POST /api/admin/migration/pull/collections {job_id}
    Baixa collections.zip da origem e substitui as coleções no banco novo.
    Sessões de login do painel novo são preservadas (as antigas são somadas).
 4. POST /api/admin/migration/pull/files {job_id, offset, limit}
    Copia um lote de arquivos para o armazenamento novo. A página repete até
    remaining = 0.
 5. POST /api/admin/migration/pull/finish {job_id}
    Cria os índices e confere se todo arquivo citado no banco existe.

Tudo de servidor para servidor: o token não aparece em log nem em resposta.
"""
from __future__ import annotations

import asyncio
import io
import logging
import uuid
import zipfile
from datetime import datetime, timezone
from typing import Dict
from urllib.parse import urlparse

import httpx
from fastapi import APIRouter, Depends, HTTPException

logger = logging.getLogger(__name__)

# Nunca substituídas: perderiam o login atual ou o próprio job.
KEEP_LOCAL = {"cms_auth_states", "cms_auth_handoffs", "cms_auth_codes", "cms_pending_uploads",
              "cms_bi_import_previews", "cms_migration_tokens", "cms_migration_jobs"}
MERGE = {"cms_sessions", "cms_client_sessions"}
TIMEOUT = httpx.Timeout(240.0, connect=20.0)


def _check_source(url: str) -> str:
    p = urlparse(url.strip())
    if not p.hostname:
        raise HTTPException(400, "Endereço do site antigo inválido")
    if p.hostname in ("127.0.0.1", "localhost"):  # testes locais
        return f"{p.scheme}://{p.netloc}"
    if p.scheme != "https":
        raise HTTPException(400, "Use o endereço https do site antigo")
    return f"https://{p.hostname}"


def register_migration_pull_routes(api_router: APIRouter, db, admin_dep, put_object, content_collections):
    async def _job(job_id: str) -> Dict:
        job = await db.cms_migration_jobs.find_one({"id": job_id})
        if not job:
            raise HTTPException(404, "Migração não encontrada ou expirada. Conecte de novo.")
        return job

    async def _get(job: Dict, path: str, **params) -> httpx.Response:
        async with httpx.AsyncClient(timeout=TIMEOUT, follow_redirects=False) as c:
            r = await c.get(f"{job['source']}/api/admin/migration/{path}", params=params,
                            headers={"X-Migration-Token": job["token"]})
        if r.status_code == 401:
            raise HTTPException(401, "O site antigo recusou o acesso (token expirado?). Conecte de novo.")
        if r.status_code != 200:
            raise HTTPException(502, f"Site antigo respondeu {r.status_code} em {path}")
        return r

    @api_router.post("/admin/migration/pull/start")
    async def pull_start(payload: Dict, user: Dict = Depends(admin_dep)):
        source = _check_source(payload.get("source") or "")
        token = (payload.get("token") or "").strip()
        if not token:
            raise HTTPException(400, "Token ausente")
        job = {"id": str(uuid.uuid4()), "source": source, "token": token, "by": user.get("email"),
               "created_at": datetime.now(timezone.utc), "status": "connected"}
        manifest = (await _get(job, "manifest")).json()
        job["manifest"] = manifest
        await db.cms_migration_jobs.insert_one(job)
        return {"job_id": job["id"], "source": source, "manifest": manifest}

    @api_router.post("/admin/migration/pull/collections")
    async def pull_collections(payload: Dict, user: Dict = Depends(admin_dep)):
        from bson import json_util
        job = await _job(payload.get("job_id") or "")
        r = await _get(job, "collections.zip")
        report = {}
        with zipfile.ZipFile(io.BytesIO(r.content)) as zf:
            for name in sorted(n for n in zf.namelist() if n.startswith("collections/") and n.endswith(".json")):
                coll = name[len("collections/"):-len(".json")]
                if coll in KEEP_LOCAL:
                    continue
                docs = json_util.loads(zf.read(name).decode("utf-8"))
                if coll in MERGE:
                    added = 0
                    for d in docs:
                        res = await db[coll].update_one({"_id": d["_id"]}, {"$setOnInsert": d}, upsert=True)
                        added += 1 if res.upserted_id is not None else 0
                    report[coll] = f"+{added}"
                    continue
                await db[coll].delete_many({})
                for i in range(0, len(docs), 1000):
                    if docs[i:i + 1000]:
                        await db[coll].insert_many(docs[i:i + 1000], ordered=False)
                report[coll] = len(docs)
        await db.cms_migration_jobs.update_one({"id": job["id"]}, {"$set": {
            "status": "collections_done", "collections": report}})
        return {"collections": report}

    @api_router.post("/admin/migration/pull/files")
    async def pull_files(payload: Dict, user: Dict = Depends(admin_dep)):
        import json as _json
        job = await _job(payload.get("job_id") or "")
        offset = max(0, int(payload.get("offset") or 0))
        limit = min(50, max(1, int(payload.get("limit") or 5)))
        r = await _get(job, "files.zip", offset=offset, limit=limit)
        copied, failed = 0, []
        with zipfile.ZipFile(io.BytesIO(r.content)) as zf:
            meta = _json.loads(zf.read("files-manifest.json"))
            types = {f["path"]: f.get("content_type") for f in meta.get("files", [])}
            for name in zf.namelist():
                if not name.startswith("files/") or name.endswith("/"):
                    continue
                path = name[len("files/"):]
                try:
                    await asyncio.to_thread(put_object, path, zf.read(name),
                                            types.get(path) or "application/octet-stream")
                    copied += 1
                except Exception as e:  # noqa: BLE001
                    failed.append({"path": path, "error": type(e).__name__})
        return {"copied": copied, "failed": failed, "missing_at_source": meta.get("missing", []),
                "total": int(r.headers.get("X-Migration-Total", meta.get("total", 0))),
                "remaining": int(r.headers.get("X-Migration-Remaining", 0)),
                "next_offset": offset + limit}

    @api_router.post("/admin/migration/pull/finish")
    async def pull_finish(payload: Dict, user: Dict = Depends(admin_dep)):
        from migration import ensure_indexes, storage_paths
        from storage import head_object, backend_name
        job = await _job(payload.get("job_id") or "")
        idx = await ensure_indexes(db, content_collections)
        missing = []
        if backend_name() == "s3":
            for p in await storage_paths(db):
                if not await asyncio.to_thread(head_object, p):
                    missing.append(p)
        await db.cms_migration_jobs.update_one({"id": job["id"]}, {"$set": {
            "status": "finished", "finished_at": datetime.now(timezone.utc), "token": None}})
        return {"indexes": idx, "missing_files": missing[:100], "missing_total": len(missing)}
