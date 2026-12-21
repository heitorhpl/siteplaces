"""Backup completo do site (banco + todos os arquivos do bucket).

POST /api/admin/backup/start   (admin logado no painel)

    1. Exporta todas as coleções do banco em JSON estendido do Mongo
       (preserva _id, datas e tipos) para backups/<data>/banco-de-dados.zip
       no próprio bucket. Ficam de fora só coleções temporárias e as sessões
       de login (tokens), que não devem circular num backup.
    2. Lista todos os objetos do bucket (menos a pasta backups/) e grava
       backups/<data>/manifest.json com caminho, tamanho e uma URL temporária
       (6 h) de cada arquivo.
    3. Responde com as URLs temporárias do manifest e do ZIP do banco.

O navegador usa o manifest para baixar os arquivos direto do bucket e montar
os ZIPs (os arquivos não passam pela função, que tem limite de 4,5 MB).
Só funciona com STORAGE_BACKEND=s3.
"""

from __future__ import annotations

import io
import json
import zipfile
from datetime import datetime, timezone
from typing import Dict, List, Optional

from fastapi import APIRouter, Cookie, Depends, Header, HTTPException, Request

import storage

URL_TTL = 6 * 3600
SKIP_COLLECTIONS = {
    "cms_sessions", "cms_client_sessions", "cms_auth_states", "cms_auth_handoffs", "cms_auth_codes",
    "cms_pending_uploads", "cms_bi_import_previews", "cms_migration_tokens", "cms_migration_jobs",
}


async def build_database_zip(db) -> tuple[bytes, Dict[str, int]]:
    from bson import json_util
    buf = io.BytesIO()
    summary: Dict[str, int] = {}
    with zipfile.ZipFile(buf, "w", zipfile.ZIP_DEFLATED) as zf:
        for name in sorted(await db.list_collection_names()):
            if name in SKIP_COLLECTIONS or name.startswith("system."):
                continue
            docs = [doc async for doc in db[name].find({})]
            zf.writestr(f"collections/{name}.json",
                        json_util.dumps(docs, json_options=json_util.CANONICAL_JSON_OPTIONS, indent=1))
            summary[name] = len(docs)
        zf.writestr("manifest.json", json.dumps({
            "generated_at": datetime.now(timezone.utc).isoformat(),
            "format": "MongoDB Extended JSON (canonical), um arquivo por coleção",
            "restore": "python scripts/migration_import.py --collections banco-de-dados.zip (ver LEIA-ME)",
            "collections": summary}, ensure_ascii=False, indent=2))
    return buf.getvalue(), summary


def list_bucket(prefix_skip: str = "backups/") -> List[Dict]:
    client = storage._s3_client()
    bucket = storage._bucket()
    out: List[Dict] = []
    token: Optional[str] = None
    while True:
        kw = {"Bucket": bucket, "MaxKeys": 1000}
        if token:
            kw["ContinuationToken"] = token
        page = client.list_objects_v2(**kw)
        for o in page.get("Contents", []):
            if o["Key"].startswith(prefix_skip):
                continue
            out.append({"path": o["Key"], "size": o.get("Size", 0)})
        if not page.get("IsTruncated"):
            break
        token = page.get("NextContinuationToken")
    return out


def register_backup_routes(api_router: APIRouter, db, current_user_fn, current_admin_fn):

    async def admin_dep(request: Request, authorization: Optional[str] = Header(None),
                        session_token: Optional[str] = Cookie(None)) -> Dict:
        user = await current_user_fn(request, authorization, session_token)
        return await current_admin_fn(user)

    @api_router.post("/admin/backup/start")
    async def backup_start(user: Dict = Depends(admin_dep)):
        if storage.backend_name() != "s3":
            raise HTTPException(400, "Backup completo só funciona com o armazenamento S3/R2")
        stamp = datetime.now(timezone.utc).strftime("%Y-%m-%d_%H%M")
        prefix = f"backups/{stamp}"

        db_zip, summary = await build_database_zip(db)
        db_path = f"{prefix}/banco-de-dados.zip"
        storage.put_object(db_path, db_zip, "application/zip")

        files = list_bucket()
        for f in files:
            f["url"] = storage.presigned_get(f["path"], expires=URL_TTL)
        manifest = {
            "generated_at": datetime.now(timezone.utc).isoformat(),
            "by": user.get("email"),
            "database": {"path": db_path, "size": len(db_zip), "collections": summary,
                         "url": storage.presigned_get(db_path, expires=URL_TTL)},
            "files_total": len(files),
            "bytes_total": sum(f["size"] for f in files),
            "files": files,
        }
        man_path = f"{prefix}/manifest.json"
        storage.put_object(man_path, json.dumps(manifest, ensure_ascii=False).encode(), "application/json")
        return {"stamp": stamp, "files_total": manifest["files_total"], "bytes_total": manifest["bytes_total"],
                "database_bytes": len(db_zip), "collections": len(summary),
                "manifest_url": storage.presigned_get(man_path, expires=URL_TTL)}
