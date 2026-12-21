"""Importa no destino novo (Atlas + bucket) o que a rota de export gerou.

Uso:
  MONGO_URL=... DB_NAME=... STORAGE_BACKEND=s3 S3_BUCKET=... S3_ACCESS_KEY_ID=... \\
  S3_SECRET_ACCESS_KEY=... S3_ENDPOINT_URL=... \\
  python scripts/migration_import.py --collections places-collections-XXXX.zip \\
      --files places-files-00000.zip places-files-00050.zip ... [--replace] [--dry-run]

--collections  ZIP de /api/admin/migration/collections.zip
--files        um ou mais ZIPs de /api/admin/migration/files.zip
--replace      apaga o conteúdo de cada coleção no destino antes de inserir
               (sem ele, coleção que já tem documentos é pulada)
--dry-run      só mostra o que faria

No fim cria os índices e confere: contagem por coleção e todo storage_path do
banco existindo no armazenamento.
"""
from __future__ import annotations

import argparse
import asyncio
import json
import os
import sys
import zipfile

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(ROOT, "backend"))

from bson import json_util  # noqa: E402
from motor.motor_asyncio import AsyncIOMotorClient  # noqa: E402


def _guess_type(path: str) -> str:
    import mimetypes
    return mimetypes.guess_type(path)[0] or "application/octet-stream"


async def import_collections(db, zpath: str, replace: bool, dry: bool) -> dict:
    report = {}
    with zipfile.ZipFile(zpath) as zf:
        for name in sorted(n for n in zf.namelist() if n.startswith("collections/") and n.endswith(".json")):
            coll = name[len("collections/"):-len(".json")]
            docs = json_util.loads(zf.read(name).decode("utf-8"))
            existing = await db[coll].count_documents({})
            if existing and not replace:
                report[coll] = f"pulada ({existing} já no destino; use --replace)"
                continue
            if dry:
                report[coll] = f"inseriria {len(docs)}"
                continue
            if existing:
                await db[coll].delete_many({})
            for i in range(0, len(docs), 1000):
                if docs[i:i + 1000]:
                    await db[coll].insert_many(docs[i:i + 1000], ordered=False)
            report[coll] = len(docs)
    return report


def import_files(zpaths, dry: bool) -> dict:
    from storage import put_object, backend_name
    if backend_name() == "none" and not dry:
        raise SystemExit("Defina STORAGE_BACKEND e as credenciais do bucket antes de importar arquivos.")
    sent, types = 0, {}
    for zpath in zpaths:
        with zipfile.ZipFile(zpath) as zf:
            if "files-manifest.json" in zf.namelist():
                for f in json.loads(zf.read("files-manifest.json")).get("files", []):
                    types[f["path"]] = f.get("content_type")
            for name in zf.namelist():
                if not name.startswith("files/") or name.endswith("/"):
                    continue
                path = name[len("files/"):]
                if not dry:
                    put_object(path, zf.read(name), types.get(path) or _guess_type(path))
                sent += 1
                if sent % 50 == 0:
                    print(f"  {sent} arquivos…", flush=True)
    return {"arquivos": sent}


async def verify(db) -> dict:
    from migration import storage_paths
    from storage import backend_name, head_object, get_object
    paths = await storage_paths(db)
    missing = []
    for p in paths:
        if backend_name() == "s3":
            if not head_object(p):
                missing.append(p)
        else:
            try:
                get_object(p)
            except Exception:  # noqa: BLE001
                missing.append(p)
    return {"arquivos_referenciados": len(paths), "faltando": missing[:50], "total_faltando": len(missing)}


async def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--collections")
    ap.add_argument("--files", nargs="*", default=[])
    ap.add_argument("--replace", action="store_true")
    ap.add_argument("--dry-run", action="store_true")
    ap.add_argument("--skip-verify", action="store_true")
    a = ap.parse_args()

    db = AsyncIOMotorClient(os.environ["MONGO_URL"])[os.environ["DB_NAME"]]
    if a.collections:
        print("Coleções:")
        for k, v in (await import_collections(db, a.collections, a.replace, a.dry_run)).items():
            print(f"  {k}: {v}")
    if a.files:
        print("Arquivos:", import_files(a.files, a.dry_run))
    if not a.dry_run:
        from migration import ensure_indexes, CONTENT_COLLECTIONS
        print("Índices:", await ensure_indexes(db, CONTENT_COLLECTIONS))
        if not a.skip_verify:
            print("Conferência:", json.dumps(await verify(db), ensure_ascii=False, indent=2))


if __name__ == "__main__":
    asyncio.run(main())
