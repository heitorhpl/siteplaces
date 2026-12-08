"""Consulta inteligente sobre os dados da própria operação.

O cliente pergunta em linguagem natural; a resposta é montada apenas com o que
existe na conta dele (indicadores consolidados, contratos, entregas, pesquisas),
sempre dizendo quais fontes foram usadas e o que não dá para afirmar.
"""
from __future__ import annotations

import uuid
from datetime import datetime, timezone
from typing import Any, Dict, List

from fastapi import APIRouter, Depends, HTTPException
from motor.motor_asyncio import AsyncIOMotorDatabase

from ai_writer import ask_claude, metrics_digest
from business_metrics import build_overview
from hierarchy import build_hierarchy

SYSTEM = (
    "Você é o analista de dados da Places dentro da área do cliente de uma incorporadora. "
    "Responda em português do Brasil, com objetividade de reunião executiva. "
    "REGRAS INEGOCIÁVEIS: use exclusivamente os dados do CONTEXTO; se a resposta exigir um dado ausente, "
    "diga exatamente qual dado falta e como registrá-lo na plataforma; nunca estime sem avisar que é estimativa; "
    "não confunda faturamento, receita, VGV e lucro; não chame retorno bruto de ROI; "
    "ao citar um número, cite também a fórmula ou a origem. Feche com 'Fontes usadas:' listando o que embasou. "
    "Se a pergunta for sobre dado de terceiros ou mercado que você não recebeu, diga que a plataforma ainda não "
    "tem essa informação autorizada."
)

SUGGESTIONS = [
    "Qual foi o custo por lead no último mês e como ele se compara ao anterior?",
    "Quanto investimos no total e qual retorno isso gerou até agora?",
    "Em que etapa do funil estamos perdendo mais oportunidade?",
    "Como está o cumprimento da meta em relação ao tempo de contrato?",
    "O que falta de dado para medirmos o ROI de verdade?",
]


def _now() -> str:
    return datetime.now(timezone.utc).isoformat()


async def build_context(db: AsyncIOMotorDatabase, client_id: str, scope: Dict[str, str]) -> Dict[str, Any]:
    ov = await build_overview(db, client_id, product_id=scope.get("product_id", ""),
                              contract_id=scope.get("contract_id", ""),
                              campaign_id=scope.get("campaign_id", ""),
                              frm=scope.get("frm", ""), to=scope.get("to", ""))
    tree = await build_hierarchy(db, client_id)
    reports = await db.cms_monthly_reports.find(
        {"client_id": client_id, "status": "publicado", "is_deleted": {"$ne": True}},
        {"_id": 0, "period_label": 1, "narrative": 1},
    ).sort("period", -1).to_list(3)

    produtos = ", ".join(f"{p['name']} ({p.get('city') or 's/ cidade'}, ciclo {p.get('current_cycle') or 1})"
                         for p in tree["products"]) or "nenhum produto cadastrado"
    contratos = "; ".join(
        f"{c.get('cycle')} de {c.get('start_date')} a {c.get('end_date')}, "
        f"{round((c.get('life') or {}).get('pct') or 0)}% da vigência cumprida"
        for p in tree["products"] for c in p["contracts"]
    ) or "sem contrato cadastrado"
    fechamentos = "\n".join(f"- {r['period_label']}: {(r.get('narrative') or {}).get('resumo', '')[:400]}"
                            for r in reports) or "nenhum fechamento publicado ainda"

    texto = (
        f"EMPRESA: {tree['client'].get('company') or 'conta do cliente'}\n"
        f"PRODUTOS: {produtos}\nCONTRATOS: {contratos}\n"
        f"ESCOPO DA PERGUNTA: {scope or 'toda a carteira, todo o período'}\n\n"
        f"INDICADORES CONSOLIDADOS:\n{metrics_digest(ov['metrics']) or 'nenhum indicador calculável'}\n\n"
        f"DADOS BRUTOS USADOS: "
        + ("; ".join(f"{i['label']}={i['value']} (origem: {', '.join(i['sources']) or 'manual'})"
                     for i in ov["inputs"]) or "nenhum")
        + f"\n\nINVESTIMENTO NO CONTRATO: contratado {ov['agency']['contratado']}, faturado "
          f"{ov['agency']['faturado']}, pago {ov['agency']['pago']}, vencido {ov['agency']['vencido']}\n"
          f"ALINHAMENTO: {ov['alignment']}\n"
          f"INDICADORES SEM DADO SUFICIENTE: {', '.join(ov['gaps']) or 'nenhum'}\n"
          f"ENTREGAS E PENDÊNCIAS: {tree['totals']}\n\n"
          f"ÚLTIMOS FECHAMENTOS MENSAIS:\n{fechamentos}\n"
    )
    fontes = sorted({s for i in ov["inputs"] for s in i["sources"]} | ({"Contrato e boletos"} if ov["agency"]["faturado"] else set()))
    return {"text": texto, "sources": fontes, "gaps": ov["gaps"], "demo": ov.get("demo", False)}


def register_analyst_routes(router: APIRouter, db: AsyncIOMotorDatabase, client_dep):
    def cid_of(user: Dict) -> str:
        cid = user.get("id") or user.get("client_id")
        if not cid:
            raise HTTPException(401, "Sessão de cliente inválida")
        return cid

    @router.get("/analyst/suggestions")
    async def suggestions(user: Dict = Depends(client_dep)):
        return {"questions": SUGGESTIONS}

    @router.get("/analyst/history")
    async def history(session_id: str, user: Dict = Depends(client_dep)):
        docs = await db.cms_analyst_chats.find(
            {"client_id": cid_of(user), "session_id": session_id}, {"_id": 0}
        ).sort("at", 1).to_list(100)
        return {"messages": docs}

    @router.post("/analyst/ask")
    async def ask(payload: Dict[str, Any], user: Dict = Depends(client_dep)):
        cid = cid_of(user)
        question = str(payload.get("question") or "").strip()
        if not question:
            raise HTTPException(400, "Escreva a pergunta")
        session_id = str(payload.get("session_id") or f"an_{uuid.uuid4().hex[:10]}")
        scope = {k: str(payload.get(k) or "") for k in ("product_id", "contract_id", "campaign_id", "frm", "to")}
        ctx = await build_context(db, cid, {k: v for k, v in scope.items() if v})

        prior = await db.cms_analyst_chats.find(
            {"client_id": cid, "session_id": session_id}, {"_id": 0, "role": 1, "content": 1}
        ).sort("at", 1).to_list(12)
        conversa = "\n".join(f"{'Cliente' if m['role'] == 'user' else 'Analista'}: {m['content'][:600]}"
                             for m in prior)

        answer = await ask_claude(
            SYSTEM,
            f"CONTEXTO DA CONTA:\n{ctx['text']}\n\n"
            + (f"CONVERSA ANTERIOR:\n{conversa}\n\n" if conversa else "")
            + f"PERGUNTA: {question}",
            session_id=f"analyst-{cid}-{session_id}",
        )
        if not answer:
            answer = ("A análise automática está indisponível neste momento. Os indicadores com dados suficientes "
                      "continuam disponíveis em Resultados & Retorno, com a fórmula de cada um.")

        now = _now()
        await db.cms_analyst_chats.insert_many([
            {"id": f"msg_{uuid.uuid4().hex[:12]}", "client_id": cid, "session_id": session_id,
             "role": "user", "content": question, "by": user.get("email") or "", "at": now},
            {"id": f"msg_{uuid.uuid4().hex[:12]}", "client_id": cid, "session_id": session_id,
             "role": "assistant", "content": answer, "sources": ctx["sources"], "at": now},
        ])
        return {"session_id": session_id, "answer": answer, "sources": ctx["sources"],
                "gaps": ctx["gaps"], "demo": ctx["demo"]}
