"""Recuperação contextual de documentos (RAG léxico, determinístico e barato).

Em vez de despejar todo documento no modelo a cada análise, o conteúdo é
fatiado em trechos indexados por produto, com rótulo de fonte e vigência. A
busca é lexical ponderada por IDF: previsível, auditável, sem custo de
embedding e sem dependência externa. Cada trecho devolvido carrega a fonte,
para que o insight consiga dizer de onde tirou o que afirmou.
"""
from __future__ import annotations

import hashlib
import io
import math
import re
import unicodedata
from datetime import datetime, timezone
from typing import Any, Dict, List, Optional

from motor.motor_asyncio import AsyncIOMotorDatabase

CHUNK_CHARS = 1400
STOP = {
    "de", "da", "do", "das", "dos", "e", "o", "a", "os", "as", "um", "uma", "em", "no", "na", "nos", "nas",
    "para", "por", "com", "sem", "que", "se", "ao", "aos", "à", "às", "pelo", "pela", "é", "são", "ser",
    "mais", "menos", "muito", "como", "sobre", "entre", "ou", "mas", "já", "the", "of", "and",
}


def _norm(text: str) -> str:
    text = unicodedata.normalize("NFKD", text or "").encode("ascii", "ignore").decode().lower()
    return re.sub(r"[^a-z0-9\s]", " ", text)


def _tokens(text: str) -> List[str]:
    return [t for t in _norm(text).split() if len(t) > 2 and t not in STOP]


def _chunks(text: str) -> List[str]:
    out, buf = [], ""
    for para in re.split(r"\n{2,}", text):
        para = para.strip()
        if not para:
            continue
        if len(buf) + len(para) > CHUNK_CHARS:
            if buf:
                out.append(buf.strip())
            buf = para[:CHUNK_CHARS * 2]
        else:
            buf += "\n" + para
    if buf.strip():
        out.append(buf.strip())
    return [c for c in out if len(c) > 120][:120]


async def _pdf_text(get_object, path: str, pages: int = 30) -> str:
    raw, _ = get_object(path)
    from pypdf import PdfReader
    reader = PdfReader(io.BytesIO(raw))
    return "\n\n".join((p.extract_text() or "") for p in reader.pages[:pages])


async def index_product_documents(db: AsyncIOMotorDatabase, client_id: str, product_id: str,
                                  get_object=None) -> Dict[str, int]:
    """Indexa (de forma incremental) os documentos já cadastrados do produto."""
    indexed, skipped = 0, 0

    async def store(doc_id: str, label: str, level: str, text: str, meta: Dict[str, Any]):
        nonlocal indexed, skipped
        digest = hashlib.sha256(text.encode("utf-8", "ignore")).hexdigest()[:16]
        if await db.cms_knowledge_chunks.find_one({"doc_id": doc_id, "digest": digest}, {"_id": 0, "doc_id": 1}):
            skipped += 1
            return
        await db.cms_knowledge_chunks.delete_many({"doc_id": doc_id})
        parts = _chunks(text)
        if not parts:
            return
        await db.cms_knowledge_chunks.insert_many([{
            "doc_id": doc_id, "digest": digest, "client_id": client_id, "product_id": product_id,
            "level": level, "source_label": label, "chunk": i, "text": p,
            "tokens": list(set(_tokens(p))), "indexed_at": datetime.now(timezone.utc).isoformat(), **meta,
        } for i, p in enumerate(parts)])
        indexed += len(parts)

    for s in await db.ci_sources.find(
        {"client_id": client_id, "product_id": product_id, "kind": "pdf", "is_deleted": {"$ne": True}},
        {"_id": 0, "id": 1, "filename": 1, "module": 1},
    ).to_list(30):
        blob = await db.ci_docs_text.find_one({"source_id": s["id"]}, {"_id": 0, "text": 1})
        if blob and blob.get("text"):
            await store(f"intel:{s['id']}", s["filename"], "etapa", blob["text"],
                        {"module": s.get("module", ""), "visibility": "cliente"})

    if get_object:
        for f in await db.cms_client_product_files.find(
            {"product_id": product_id, "is_deleted": {"$ne": True}}, {"_id": 0}
        ).to_list(40):
            if not f.get("storage_path") or not str(f.get("filename", "")).lower().endswith(".pdf"):
                continue
            try:
                text = await _pdf_text(get_object, f["storage_path"])
            except Exception:
                continue
            if text.strip():
                await store(f"book:{f['id']}", f.get("title") or f["filename"], "produto", text,
                            {"doc_type": f.get("doc_type", ""), "visibility": "cliente"})

    return {"chunks_indexados": indexed, "documentos_ja_indexados": skipped}


async def retrieve(db: AsyncIOMotorDatabase, client_id: str, product_id: str, query: str,
                   limit: int = 7, module: str = "") -> List[Dict[str, Any]]:
    """Top trechos para a consulta, restritos ao cliente e ao produto."""
    terms = set(_tokens(query))
    if not terms:
        return []
    docs = await db.cms_knowledge_chunks.find(
        {"client_id": client_id, "product_id": product_id, "tokens": {"$in": list(terms)}},
        {"_id": 0, "text": 1, "source_label": 1, "tokens": 1, "level": 1, "module": 1, "doc_id": 1},
    ).to_list(600)
    if not docs:
        return []

    total = len(docs)
    df: Dict[str, int] = {}
    for d in docs:
        for t in set(d["tokens"]) & terms:
            df[t] = df.get(t, 0) + 1
    scored = []
    for d in docs:
        hit = set(d["tokens"]) & terms
        score = sum(math.log(1 + total / df[t]) for t in hit)
        if module and d.get("module") == module:
            score *= 1.15
        scored.append((score, d))
    scored.sort(key=lambda x: -x[0])

    out, seen = [], {}
    for score, d in scored:
        if seen.get(d["doc_id"], 0) >= 2:   # não deixa um único documento dominar o contexto
            continue
        seen[d["doc_id"]] = seen.get(d["doc_id"], 0) + 1
        out.append({"fonte": d["source_label"], "nivel": d["level"], "trecho": d["text"][:1500],
                    "relevancia": round(score, 2)})
        if len(out) >= limit:
            break
    return out
