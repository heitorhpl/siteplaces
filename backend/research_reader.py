"""
Leitura de Pesquisa — módulo fora do funil.

Recebe o PDF de uma pesquisa (Brain, Data Store, Core, Brain/Inteligência de
Mercado, ou qualquer estudo) e devolve uma leitura minuciosa: resumo executivo,
metodologia, indicadores extraídos (que viram gráficos), o que o material
afirma, e — o ponto central — **as conjecturas e leituras que o material NÃO
fez**: implicações comerciais, contradições internas, vieses de amostra,
oportunidades escondidas e as perguntas que a pesquisa deveria ter feito.
"""
from __future__ import annotations

import io
import json
import logging
import os
import re
import uuid
from datetime import datetime, timezone
from typing import Any, Dict, List, Optional

from fastapi import APIRouter, Depends, File, HTTPException, Query, Response, UploadFile
from motor.motor_asyncio import AsyncIOMotorDatabase

from http_files import content_disposition

logger = logging.getLogger(__name__)

MAX_PDF_BYTES = 40 * 1024 * 1024
MAX_CHARS = 90_000

KNOWN_SOURCES = [
    {"id": "brain", "label": "Brain Inteligência Estratégica", "method": "Quali-quant",
     "hint": "Pesquisa quali-quant: demanda habitacional, sondagem e intenção de compra com amostra estatística + leitura qualitativa."},
    {"id": "datastore", "label": "Data Store", "method": "Quantitativa",
     "hint": "Pesquisa quantitativa: oferta, absorção, estoque e preço por região, em série histórica."},
    {"id": "core", "label": "Core Inteligência", "method": "Qualitativa + levantamento de mercado",
     "hint": "Pesquisa qualitativa com levantamento de mercado: produto, posicionamento e concorrência."},
    {"id": "talkie", "label": "Talkie", "method": "Qualitativa e cultural",
     "hint": "Pesquisa qualitativa e cultural: discurso, comportamento e sentido — por que o público decide como decide."},
    {"id": "wgsn", "label": "WGSN (tendências)", "method": "Tendência / futuro",
     "hint": "Relatórios Future Consumer: perfis de consumidor e tendências de comportamento para os próximos anos."},
    {"id": "outra", "label": "Outra empresa / pesquisa interna", "method": "A definir",
     "hint": "Qualquer PDF de pesquisa, inclusive estudos feitos pela própria incorporadora."},
]

READER_SYSTEM = (
    "Você é o head de inteligência de mercado da Places, 38 anos de marketing imobiliário, "
    "especialista em ler pesquisa de mercado melhor do que quem a escreveu. Você NÃO resume: "
    "você interpreta, cruza, encontra o que ficou implícito e aponta o que o relatório deixou "
    "de perguntar. Regras: (1) trabalhe apenas com o conteúdo do documento, nunca invente números; "
    "(2) sempre cite os números do próprio material; (3) quando fizer uma conjectura, deixe claro "
    "que é uma inferência e em qual dado ela se apoia; (4) português do Brasil, tom executivo e "
    "direto; (5) responda APENAS com JSON válido."
)

READER_SCHEMA = """Responda com este JSON exato:
{
  "title": "título da pesquisa como aparece no documento",
  "source_guess": "empresa que produziu, se identificável",
  "headline": "a leitura central em uma frase, com números",
  "executive_summary": "3 a 5 frases que entregam o essencial a um diretor com 60 segundos",
  "methodology": {"sample": "amostra", "period": "período", "geography": "recorte geográfico", "limitations": "limitações e vieses que você identificou"},
  "key_numbers": [{"label": "indicador", "value": "número como está no material", "reading": "o que ele significa na prática"}],
  "charts": [
    {"title": "título do gráfico", "type": "bar | pie", "unit": "percent | int",
     "data": [{"name": "categoria", "value": 00.0}]}
  ],
  "stated_findings": ["o que o material afirma explicitamente"],
  "unstated_insights": [
    {"title": "a leitura que o material NÃO fez", "reasoning": "o raciocínio e os dados que sustentam",
     "implication": "o que isso muda na estratégia comercial ou de mídia", "confidence": 0-100}
  ],
  "contradictions": ["contradições internas ou dados que não se sustentam"],
  "opportunities": [{"title": "oportunidade escondida no dado", "action": "o que fazer com ela"}],
  "risks": [{"title": "risco que o material subestima", "mitigation": "como mitigar"}],
  "missing_questions": ["perguntas que esta pesquisa deveria ter feito e não fez"],
  "places_recommendation": "o que a Places recomenda fazer nos próximos 30 dias com base nesta leitura"
}
Gere de 5 a 10 key_numbers, de 2 a 6 charts (só com números que estão no documento),
de 4 a 8 unstated_insights e de 3 a 6 missing_questions."""


def extract_pdf_text(raw: bytes) -> str:
    from pypdf import PdfReader
    reader = PdfReader(io.BytesIO(raw))
    parts: List[str] = []
    for page in reader.pages:
        try:
            parts.append(page.extract_text() or "")
        except Exception:
            continue
    text = re.sub(r"\n{3,}", "\n\n", "\n".join(parts)).strip()
    return text[:MAX_CHARS]


async def read_research(text: str, filename: str, source: str, product: Optional[Dict[str, Any]] = None) -> Dict[str, Any]:
    key = os.environ.get("EMERGENT_LLM_KEY")
    if not key:
        raise HTTPException(503, "Motor de IA indisponível.")
    from emergentintegrations.llm.chat import LlmChat, UserMessage

    chat = LlmChat(
        api_key=key,
        session_id=f"research-{uuid.uuid4().hex[:10]}",
        system_message=READER_SYSTEM,
    ).with_model("openai", "gpt-6-luna")

    known = next((s for s in KNOWN_SOURCES if s["id"] == source), None)
    prompt = (
        f"ARQUIVO: {filename}\n"
        f"FONTE INFORMADA: {known['label'] if known else source}\n"
        f"NATUREZA DA PESQUISA: {known['method'] if known else 'não informada'} — {known['hint'] if known else ''}\n"
        f"Leia respeitando a natureza do estudo: em pesquisa quantitativa cobre representatividade e margem de erro; "
        f"em pesquisa qualitativa ou cultural cobre saturação, discurso e contexto, e não trate percentual de poucos "
        f"respondentes como estatística.\n"
        + (f"PRODUTO DO CLIENTE A QUE ESTA LEITURA SE APLICA: {json.dumps(product, ensure_ascii=False, default=str)}\n" if product else "")
        + f"\nCONTEÚDO EXTRAÍDO DO PDF:\n\"\"\"\n{text}\n\"\"\"\n\n{READER_SCHEMA}"
    )
    raw = await chat.send_message(UserMessage(text=prompt))
    match = re.search(r"\{.*\}", (raw or "").strip(), re.S)
    if not match:
        raise HTTPException(502, "A IA não conseguiu estruturar esta pesquisa. Tente novamente.")
    try:
        return json.loads(match.group(0))
    except Exception:
        raise HTTPException(502, "A IA retornou um JSON inválido. Tente novamente.")


def register_research_routes(router: APIRouter, db: AsyncIOMotorDatabase, client_dep, put_object, get_object):
    def _cid(user: Dict) -> str:
        cid = user.get("id") or user.get("client_id")
        if not cid:
            raise HTTPException(401, "Sessão de cliente inválida")
        return cid

    @router.get("/research/sources")
    async def research_sources(user: Dict = Depends(client_dep)):
        return {"sources": KNOWN_SOURCES}

    @router.post("/research/upload")
    async def research_upload(file: UploadFile = File(...), product_id: Optional[str] = Query(None),
                              user: Dict = Depends(client_dep)):
        if not (file.filename or "").lower().endswith(".pdf"):
            raise HTTPException(400, "Envie o PDF da pesquisa.")
        raw = await file.read()
        if len(raw) > MAX_PDF_BYTES:
            raise HTTPException(413, "PDF acima de 40MB.")
        text = extract_pdf_text(raw)
        if len(text) < 400:
            raise HTTPException(400, "Não consegui extrair texto deste PDF — ele parece ser só imagem (digitalizado). Envie a versão em texto.")

        client_id = _cid(user)
        if not product_id or product_id == "all":
            from products import list_products
            products = await list_products(db, client_id)
            if len(products) != 1:
                raise HTTPException(400, "Escolha o produto antes de enviar a pesquisa.")
            product_id = products[0]["id"]
        doc_id = str(uuid.uuid4())
        stored = put_object(f"places-cms/research/{client_id}/{doc_id}.pdf", raw, "application/pdf")
        doc = {
            "id": doc_id, "client_id": client_id, "product_id": product_id, "filename": file.filename,
            "storage_path": stored["path"], "size": len(raw), "chars": len(text),
            "is_deleted": False, "status": "pending",
            "created_at": datetime.now(timezone.utc).isoformat(),
            "uploaded_by": user.get("email") or "cliente",
        }
        await db.ci_research.insert_one(dict(doc))
        await db.ci_research_text.insert_one({"id": str(uuid.uuid4()), "doc_id": doc_id, "text": text})
        doc.pop("_id", None)
        return doc

    @router.get("/research/docs")
    async def research_docs(product_id: Optional[str] = Query(None), user: Dict = Depends(client_dep)):
        q: Dict[str, Any] = {"client_id": _cid(user), "is_deleted": {"$ne": True}}
        if product_id and product_id != "all":
            q["product_id"] = product_id
        return await db.ci_research.find(q, {"_id": 0}).sort("created_at", -1).to_list(100)

    @router.post("/research/{doc_id}/read")
    async def research_read(doc_id: str, payload: Optional[Dict] = None, user: Dict = Depends(client_dep)):
        client_id = _cid(user)
        doc = await db.ci_research.find_one({"id": doc_id, "client_id": client_id}, {"_id": 0})
        if not doc:
            raise HTTPException(404, "Pesquisa não encontrada")
        if doc.get("reading") and not (payload or {}).get("force"):
            return doc
        blob = await db.ci_research_text.find_one({"doc_id": doc_id}, {"_id": 0, "text": 1})
        if not blob:
            raise HTTPException(400, "Texto do PDF não encontrado. Reenvie o arquivo.")
        reading = await read_research(
            blob["text"], doc["filename"], (payload or {}).get("source") or "outra",
            await db.cms_client_products.find_one({"id": doc.get("product_id"), "client_id": client_id}, {"_id": 0}),
        )
        await db.ci_research.update_one({"id": doc_id}, {"$set": {
            "reading": reading, "status": "done", "model": "gpt-6-luna",
            "source": (payload or {}).get("source") or "outra",
            "read_at": datetime.now(timezone.utc).isoformat(),
        }})
        return {**doc, "reading": reading, "status": "done"}

    @router.get("/research/{doc_id}/download")
    async def research_download(doc_id: str, user: Dict = Depends(client_dep)):
        doc = await db.ci_research.find_one({"id": doc_id, "client_id": _cid(user)}, {"_id": 0})
        if not doc:
            raise HTTPException(404, "Pesquisa não encontrada")
        data, ctype = get_object(doc["storage_path"])
        return Response(content=data, media_type="application/pdf",
                        headers={"Content-Disposition": content_disposition(doc["filename"], inline=False)})

    @router.delete("/research/{doc_id}")
    async def research_delete(doc_id: str, user: Dict = Depends(client_dep)):
        doc = await db.ci_research.find_one({"id": doc_id, "client_id": _cid(user)}, {"_id": 0})
        if not doc:
            raise HTTPException(404, "Pesquisa não encontrada")
        await db.ci_research.update_one({"id": doc_id}, {"$set": {"is_deleted": True}})
        return {"ok": True}
