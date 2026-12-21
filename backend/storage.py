"""Armazenamento de arquivos com backend escolhido por variável de ambiente.

STORAGE_BACKEND
  emergent  armazenamento gerenciado da Emergent (comportamento original).
            É o padrão quando EMERGENT_LLM_KEY existe e STORAGE_BACKEND não foi definido.
  s3        qualquer serviço compatível com S3 (AWS S3, Cloudflare R2, Backblaze B2...).
            Variáveis: S3_BUCKET, S3_ACCESS_KEY_ID, S3_SECRET_ACCESS_KEY,
            S3_REGION (padrão "auto"), S3_ENDPOINT_URL (obrigatório para R2/B2).

As chaves dos objetos (ex.: "places-cms/media/<uuid>.jpg") são as mesmas em
qualquer backend, então a migração copia os arquivos sem reescrever o banco.

Interface usada pelo resto do código:
  put_object(path, data, content_type) -> {"path": path, ...}
  get_object(path) -> (bytes, content_type)
  delete_object(path) -> bool
  presigned_get(path, filename=None, inline=True) -> url | None
  presigned_put(path, content_type) -> {"url":..., "headers":{...}} | None
"""
from __future__ import annotations

import logging
import os
from typing import Dict, Optional, Tuple

import requests
from fastapi import HTTPException

logger = logging.getLogger(__name__)

EMERGENT_STORAGE_URL = "https://integrations.emergentagent.com/objstore/api/v1/storage"


def backend_name() -> str:
    explicit = (os.environ.get("STORAGE_BACKEND") or "").strip().lower()
    if explicit:
        return explicit
    if os.environ.get("EMERGENT_LLM_KEY"):
        return "emergent"
    if os.environ.get("S3_BUCKET"):
        return "s3"
    return "none"


# ---------------------------------------------------------------- emergent
_emergent_key: Optional[str] = None


def _emergent_storage_key() -> Optional[str]:
    global _emergent_key
    if _emergent_key:
        return _emergent_key
    llm_key = os.environ.get("EMERGENT_LLM_KEY")
    if not llm_key:
        return None
    try:
        r = requests.post(f"{EMERGENT_STORAGE_URL}/init", json={"emergent_key": llm_key}, timeout=30)
        r.raise_for_status()
        _emergent_key = r.json()["storage_key"]
        return _emergent_key
    except Exception as e:  # noqa: BLE001
        logger.error("Storage init failed: %s", e)
        return None


def _emergent_put(path: str, data: bytes, content_type: str) -> Dict:
    key = _emergent_storage_key()
    if not key:
        raise HTTPException(503, "Storage unavailable")
    r = requests.put(f"{EMERGENT_STORAGE_URL}/objects/{path}",
                     headers={"X-Storage-Key": key, "Content-Type": content_type}, data=data, timeout=120)
    r.raise_for_status()
    out = r.json() if r.content else {}
    out.setdefault("path", path)
    return out


def _emergent_get(path: str) -> Tuple[bytes, str]:
    key = _emergent_storage_key()
    if not key:
        raise HTTPException(503, "Storage unavailable")
    r = requests.get(f"{EMERGENT_STORAGE_URL}/objects/{path}", headers={"X-Storage-Key": key}, timeout=60)
    r.raise_for_status()
    return r.content, r.headers.get("Content-Type", "application/octet-stream")


def _emergent_delete(path: str) -> bool:
    key = _emergent_storage_key()
    if not key:
        return False
    r = requests.delete(f"{EMERGENT_STORAGE_URL}/objects/{path}", headers={"X-Storage-Key": key}, timeout=30)
    return r.ok


# ---------------------------------------------------------------- s3
_s3 = None


def _s3_client():
    global _s3
    if _s3 is None:
        import boto3
        from botocore.config import Config
        _s3 = boto3.client(
            "s3",
            endpoint_url=os.environ.get("S3_ENDPOINT_URL") or None,
            aws_access_key_id=os.environ.get("S3_ACCESS_KEY_ID"),
            aws_secret_access_key=os.environ.get("S3_SECRET_ACCESS_KEY"),
            region_name=os.environ.get("S3_REGION") or "auto",
            config=Config(signature_version="s3v4", retries={"max_attempts": 3}),
        )
    return _s3


def _bucket() -> str:
    b = os.environ.get("S3_BUCKET")
    if not b:
        raise HTTPException(503, "Storage unavailable (S3_BUCKET ausente)")
    return b


def _s3_put(path: str, data: bytes, content_type: str) -> Dict:
    _s3_client().put_object(Bucket=_bucket(), Key=path, Body=data, ContentType=content_type)
    return {"path": path, "size": len(data), "content_type": content_type}


def _s3_get(path: str) -> Tuple[bytes, str]:
    try:
        obj = _s3_client().get_object(Bucket=_bucket(), Key=path)
    except Exception as e:  # noqa: BLE001
        code = getattr(e, "response", {}).get("Error", {}).get("Code", "")
        if code in ("NoSuchKey", "404", "NotFound"):
            raise requests.HTTPError(f"404 {path}")
        raise
    return obj["Body"].read(), obj.get("ContentType") or "application/octet-stream"


def _s3_delete(path: str) -> bool:
    _s3_client().delete_object(Bucket=_bucket(), Key=path)
    return True


# ---------------------------------------------------------------- public API
def put_object(path: str, data: bytes, content_type: str) -> Dict:
    b = backend_name()
    if b == "emergent":
        return _emergent_put(path, data, content_type)
    if b == "s3":
        return _s3_put(path, data, content_type)
    raise HTTPException(503, "Storage unavailable")


def get_object(path: str) -> Tuple[bytes, str]:
    b = backend_name()
    if b == "emergent":
        return _emergent_get(path)
    if b == "s3":
        return _s3_get(path)
    raise HTTPException(503, "Storage unavailable")


def delete_object(path: str) -> bool:
    b = backend_name()
    try:
        if b == "emergent":
            return _emergent_delete(path)
        if b == "s3":
            return _s3_delete(path)
    except Exception as e:  # noqa: BLE001
        logger.warning("delete_object(%s) failed: %s", path, e)
    return False


def presigned_get(path: str, filename: Optional[str] = None, inline: bool = True,
                  content_type: Optional[str] = None, expires: int = 3600) -> Optional[str]:
    """URL temporária para o navegador baixar direto do bucket.

    Só existe no backend s3. Serve para arquivos grandes não passarem pela
    função (a Vercel limita a resposta de uma função a 4,5 MB)."""
    if backend_name() != "s3":
        return None
    params = {"Bucket": _bucket(), "Key": path}
    if filename:
        from http_files import content_disposition
        params["ResponseContentDisposition"] = content_disposition(filename, inline=inline)
    if content_type:
        params["ResponseContentType"] = content_type
    return _s3_client().generate_presigned_url("get_object", Params=params, ExpiresIn=expires)


def presigned_put(path: str, content_type: str, expires: int = 900) -> Optional[Dict]:
    """URL temporária para o navegador enviar um arquivo direto ao bucket."""
    if backend_name() != "s3":
        return None
    url = _s3_client().generate_presigned_url(
        "put_object", Params={"Bucket": _bucket(), "Key": path, "ContentType": content_type}, ExpiresIn=expires)
    return {"url": url, "method": "PUT", "headers": {"Content-Type": content_type}}


def head_object(path: str) -> Optional[Dict]:
    """Tamanho e tipo de um objeto já enviado (s3). None se não existir."""
    if backend_name() != "s3":
        return None
    try:
        h = _s3_client().head_object(Bucket=_bucket(), Key=path)
    except Exception:  # noqa: BLE001
        return None
    return {"size": h.get("ContentLength", 0), "content_type": h.get("ContentType")}


# Respostas acima deste tamanho vão por URL assinada quando o backend permite.
INLINE_LIMIT = int(os.environ.get("STORAGE_INLINE_LIMIT_BYTES", str(4 * 1024 * 1024)))


def file_response(path: str, *, filename: Optional[str] = None, content_type: Optional[str] = None,
                  inline: bool = True, cache_control: Optional[str] = None):
    """Resposta HTTP de um arquivo guardado.

    No backend s3, arquivo maior que INLINE_LIMIT vira redirecionamento para
    uma URL assinada (a Vercel não devolve mais de 4,5 MB por função). Nos
    demais casos o conteúdo passa pela API, como sempre foi."""
    from fastapi.responses import RedirectResponse, Response
    if backend_name() == "s3":
        h = head_object(path)
        if h and h["size"] > INLINE_LIMIT:
            url = presigned_get(path, filename=filename, inline=inline, content_type=content_type)
            return RedirectResponse(url, status_code=307)
    data, ct = get_object(path)
    headers = {}
    if filename:
        from http_files import content_disposition
        headers["Content-Disposition"] = content_disposition(filename, inline=inline)
    if cache_control:
        headers["Cache-Control"] = cache_control
    return Response(content=data, media_type=content_type or ct, headers=headers)


def public_media_response(path: str, content_type: Optional[str] = None):
    """Mídia pública do site (<img>, <video>). No s3 vai sempre por URL
    assinada de 7 dias, e o próprio redirecionamento fica em cache por 1 dia."""
    from fastapi.responses import RedirectResponse
    if backend_name() == "s3":
        url = presigned_get(path, content_type=content_type, expires=7 * 24 * 3600)
        return RedirectResponse(url, status_code=302, headers={"Cache-Control": "public, max-age=86400"})
    return file_response(path, content_type=content_type, cache_control="public, max-age=86400")


def health() -> dict:
    """Confere o armazenamento de ponta a ponta (grava, lê e apaga um arquivo
    de 2 bytes). Não devolve nenhuma credencial."""
    b = backend_name()
    out = {"backend": b, "ok": False}
    if b == "none":
        out["error"] = "não configurado"
        return out
    path = "places-cms/_health/ping.txt"
    try:
        put_object(path, b"ok", "text/plain")
        data, _ = get_object(path)
        out["ok"] = data == b"ok"
        delete_object(path)
    except Exception as e:  # noqa: BLE001
        out["error"] = type(e).__name__
    return out
