"""Export em lote para migração (Emergent → Vercel) e índices do banco.

Rotas (somente admin do painel, autenticado pelo cookie de sessão):

  GET  /api/admin/migration/manifest
       Coleções do banco com contagem, total de arquivos referenciados e
       backend de armazenamento em uso.
  GET  /api/admin/migration/collections.zip
       Todas as coleções em JSON estendido do Mongo (preserva _id, datas e
       tipos), um arquivo por coleção. Sessões temporárias de login ficam de fora.
  GET  /api/admin/migration/files.zip?offset=0&limit=50
       Os arquivos do armazenamento, em lotes, com o mesmo caminho que o banco
       usa (ex.: places-cms/media/<id>.jpg). Repita aumentando offset até
       "X-Migration-Remaining: 0".
  GET  /api/admin/migration/file-list
       Lista completa dos caminhos de arquivo (para conferência).
  POST /api/admin/migration/ensure-indexes
       Cria os índices (idempotente).

O script scripts/migration_import.py lê esses ZIPs e grava no destino.
"""
from __future__ import annotations

import io
import json
import logging
import tempfile
import zipfile
from datetime import datetime, timezone
from typing import Any, Dict, List, Tuple

from fastapi import APIRouter, Depends, Query
from fastapi.responses import StreamingResponse

logger = logging.getLogger(__name__)

# Coleções só de passagem: não faz sentido levar.
TRANSIENT = {"cms_auth_states", "cms_auth_handoffs", "cms_auth_codes", "cms_pending_uploads", "cms_bi_import_previews"}

# (coleção, chaves, opções). Nenhum índice único em coleção antiga: dado
# duplicado em produção faria a criação falhar. Únicos só nas coleções novas.
INDEXES: List[Tuple[str, List[Tuple[str, int]], Dict[str, Any]]] = [
    ("cms_sessions", [("session_token", 1)], {}),
    ("cms_client_sessions", [("session_token", 1)], {}),
    ("cms_users", [("email", 1)], {}),
    ("cms_kv", [("key", 1)], {}),
    ("cms_media", [("id", 1)], {}),
    ("cms_media", [("is_deleted", 1), ("created_at", -1)], {}),
    ("cms_versions", [("kind", 1), ("ref_key", 1), ("created_at", -1)], {}),
    ("cms_leads", [("created_at", -1)], {}),
    ("cms_leads", [("source", 1)], {}),
    ("cms_chatbot_leads", [("id", 1)], {}),
    ("cms_concierge_logs", [("id", 1)], {}),
    ("cms_concierge_logs", [("created_at", -1)], {}),
    ("cms_geo_visits", [("created_at", -1)], {}),
    ("cms_translate_jobs", [("status", 1), ("started_at", -1)], {}),
    ("cms_clients_auth", [("id", 1)], {}),
    ("cms_clients_auth", [("email", 1)], {}),
    ("cms_clients_auth", [("parent_client_id", 1)], {}),
    ("cms_client_login_attempts", [("identifier", 1)], {}),
    ("cms_client_products", [("id", 1)], {}),
    ("cms_client_products", [("client_id", 1)], {}),
    ("cms_client_product_files", [("id", 1)], {}),
    ("cms_client_product_files", [("product_id", 1)], {}),
    ("cms_client_product_files", [("client_id", 1)], {}),
    ("cms_client_contracts", [("id", 1)], {}),
    ("cms_client_contracts", [("client_id", 1)], {}),
    ("cms_client_billing", [("id", 1)], {}),
    ("cms_client_billing", [("client_id", 1)], {}),
    ("cms_client_approvals", [("id", 1)], {}),
    ("cms_client_approvals", [("client_id", 1)], {}),
    ("cms_client_demands", [("id", 1)], {}),
    ("cms_client_demands", [("client_id", 1)], {}),
    ("cms_client_campaigns", [("id", 1)], {}),
    ("cms_client_campaigns", [("client_id", 1)], {}),
    ("cms_client_timeline_events", [("campaign_id", 1)], {}),
    ("cms_client_documents", [("client_id", 1)], {}),
    ("cms_client_financials", [("client_id", 1)], {}),
    ("cms_client_nps", [("client_id", 1)], {}),
    ("cms_client_talkie", [("client_id", 1)], {}),
    ("cms_client_archive", [("client_id", 1)], {}),
    ("cms_client_hector_chats", [("client_id", 1), ("session_id", 1)], {}),
    ("cms_activity", [("client_id", 1), ("created_at", -1)], {}),
    ("cms_analyst_chats", [("client_id", 1), ("session_id", 1)], {}),
    ("cms_bi_facts", [("client_id", 1), ("metric", 1), ("period", 1)], {}),
    ("cms_bi_config", [("client_id", 1)], {}),
    ("cms_governance", [("id", 1)], {}),
    ("cms_global_knowledge", [("id", 1)], {}),
    ("cms_cron_runs", [("run_id", 1)], {}),
    ("ci_sources", [("id", 1)], {}),
    ("ci_sources", [("client_id", 1), ("module", 1)], {}),
    ("ci_rows", [("source_id", 1)], {}),
    ("ci_docs_text", [("source_id", 1)], {}),
    ("ci_insights", [("client_id", 1), ("module", 1), ("fingerprint", 1)], {}),
    ("ci_insight_jobs", [("key", 1)], {}),
    ("ci_insight_jobs", [("client_id", 1), ("module", 1), ("product_id", 1)], {}),
    ("ci_insight_runs", [("client_id", 1), ("module", 1)], {}),
    ("ci_publications", [("id", 1)], {}),
    ("ci_pub_reads", [("client_id", 1), ("publication_id", 1)], {}),
    ("ci_research", [("id", 1)], {}),
    ("ci_research", [("client_id", 1)], {}),
    ("ci_research_text", [("doc_id", 1)], {}),
    ("ci_trend_readings", [("client_id", 1)], {}),
    # coleções novas da migração (únicas + expiração automática)
    ("cms_auth_states", [("state", 1)], {"unique": True}),
    ("cms_auth_states", [("created_at", 1)], {"expireAfterSeconds": 900}),
    ("cms_auth_handoffs", [("session_id", 1)], {"unique": True}),
    ("cms_auth_handoffs", [("created_at", 1)], {"expireAfterSeconds": 900}),
    ("cms_pending_uploads", [("id", 1)], {"unique": True}),
    ("cms_pending_uploads", [("created_at", 1)], {"expireAfterSeconds": 86400}),
    ("cms_auth_codes", [("email", 1), ("used", 1), ("created_at", -1)], {}),
    ("cms_auth_codes", [("expires_at", 1)], {"expireAfterSeconds": 86400}),
    ("cms_bi_import_previews", [("token", 1)], {"unique": True}),
    ("cms_bi_import_previews", [("created_at", 1)], {"expireAfterSeconds": 3600}),
]

# Mesmo conjunto de COLLECTIONS em server.py (há um teste que confere).
CONTENT_COLLECTIONS = ["careers_videos", "cases", "clients", "founders", "history", "insights",
                       "jobs", "landing_pages", "services", "team"]

# Coleções de conteúdo do CMS (cms_<coll>): id, slug e ordem de exibição.
CONTENT_INDEXES = [([("id", 1)], {}), ([("slug", 1)], {}), ([("is_deleted", 1), ("order", 1)], {})]


async def ensure_indexes(db, content_collections: List[str] = ()) -> Dict[str, Any]:
    created, failed = 0, []
    specs = list(INDEXES) + [(f"cms_{c}", k, o) for c in content_collections for k, o in CONTENT_INDEXES]
    for coll, keys, opts in specs:
        try:
            await db[coll].create_index(keys, background=True, **opts)
            created += 1
        except Exception as e:  # noqa: BLE001
            failed.append({"collection": coll, "keys": keys, "error": str(e)[:200]})
            logger.warning("Índice %s %s falhou: %s", coll, keys, e)
    return {"ok": not failed, "indexes": created, "failed": failed}


async def storage_paths(db) -> List[str]:
    """Todo caminho de arquivo citado em qualquer coleção (campo storage_path)."""
    paths = set()
    for name in await db.list_collection_names():
        if name in TRANSIENT or name.startswith("system."):
            continue
        try:
            for p in await db[name].distinct("storage_path"):
                if isinstance(p, str) and p:
                    paths.add(p)
        except Exception:  # noqa: BLE001
            continue
    return sorted(paths)


def _stream_tempfile(tmp, filename: str, extra_headers: Dict[str, str]) -> StreamingResponse:
    tmp.seek(0)

    def it():
        try:
            while True:
                chunk = tmp.read(1024 * 1024)
                if not chunk:
                    break
                yield chunk
        finally:
            tmp.close()

    headers = {"Content-Disposition": f'attachment; filename="{filename}"', **extra_headers}
    return StreamingResponse(it(), media_type="application/zip", headers=headers)


def register_migration_routes(api_router: APIRouter, db, admin_dep, get_object, content_collections: List[str]):
    @api_router.get("/admin/migration/manifest")
    async def migration_manifest(user: Dict = Depends(admin_dep)):
        from storage import backend_name
        colls = []
        for name in sorted(await db.list_collection_names()):
            if name.startswith("system."):
                continue
            colls.append({"name": name, "count": await db[name].count_documents({}),
                          "exported": name not in TRANSIENT})
        paths = await storage_paths(db)
        return {"generated_at": datetime.now(timezone.utc).isoformat(), "storage_backend": backend_name(),
                "collections": colls, "files": len(paths)}

    @api_router.get("/admin/migration/file-list")
    async def migration_file_list(user: Dict = Depends(admin_dep)):
        return {"paths": await storage_paths(db)}

    @api_router.get("/admin/migration/collections.zip")
    async def migration_collections(user: Dict = Depends(admin_dep)):
        from bson import json_util
        tmp = tempfile.SpooledTemporaryFile(max_size=64 * 1024 * 1024)
        summary = {}
        with zipfile.ZipFile(tmp, "w", zipfile.ZIP_DEFLATED) as zf:
            for name in sorted(await db.list_collection_names()):
                if name in TRANSIENT or name.startswith("system."):
                    continue
                buf = io.StringIO()
                buf.write("[\n")
                n = 0
                async for doc in db[name].find({}):
                    if n:
                        buf.write(",\n")
                    buf.write(json_util.dumps(doc, json_options=json_util.CANONICAL_JSON_OPTIONS))
                    n += 1
                buf.write("\n]\n")
                zf.writestr(f"collections/{name}.json", buf.getvalue())
                summary[name] = n
            zf.writestr("manifest.json", json.dumps({
                "generated_at": datetime.now(timezone.utc).isoformat(), "by": user.get("email"),
                "collections": summary}, ensure_ascii=False, indent=2))
        stamp = datetime.now(timezone.utc).strftime("%Y%m%d-%H%M")
        return _stream_tempfile(tmp, f"places-collections-{stamp}.zip", {"X-Migration-Collections": str(len(summary))})

    @api_router.get("/admin/migration/files.zip")
    async def migration_files(offset: int = Query(0, ge=0), limit: int = Query(50, ge=1, le=500),
                              user: Dict = Depends(admin_dep)):
        paths = await storage_paths(db)
        batch = paths[offset:offset + limit]
        tmp = tempfile.SpooledTemporaryFile(max_size=64 * 1024 * 1024)
        ok, missing = [], []
        with zipfile.ZipFile(tmp, "w", zipfile.ZIP_STORED) as zf:
            for p in batch:
                try:
                    data, ctype = get_object(p)
                    zf.writestr(f"files/{p}", data)
                    ok.append({"path": p, "size": len(data), "content_type": ctype})
                except Exception as e:  # noqa: BLE001
                    missing.append({"path": p, "error": str(e)[:200]})
            zf.writestr("files-manifest.json", json.dumps(
                {"offset": offset, "limit": limit, "total": len(paths), "files": ok, "missing": missing},
                ensure_ascii=False, indent=2))
        remaining = max(0, len(paths) - offset - len(batch))
        return _stream_tempfile(tmp, f"places-files-{offset:05d}.zip", {
            "X-Migration-Total": str(len(paths)), "X-Migration-Remaining": str(remaining),
            "X-Migration-Missing": str(len(missing))})

    @api_router.post("/admin/migration/ensure-indexes")
    async def migration_ensure_indexes(user: Dict = Depends(admin_dep)):
        return await ensure_indexes(db, content_collections)
