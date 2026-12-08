"""Próximos movimentos estratégicos.

Cada recomendação diz o que foi identificado, quais dados sustentam, qual é o
problema ou a oportunidade, a ação sugerida, o responsável, a prioridade e o
status. Nascem de três origens: regra sobre os dados da plataforma, leitura de
IA e a própria equipe da Places. Aprovada, vira demanda para a agência.
"""
from __future__ import annotations

import uuid
from datetime import date, datetime, timedelta, timezone
from typing import Any, Dict, List

from fastapi import APIRouter, Depends, HTTPException
from motor.motor_asyncio import AsyncIOMotorDatabase

from ai_writer import ask_json, metrics_digest
from business_metrics import build_overview
from engagement import notify

STATUSES = ["nova", "em análise", "aprovada", "em execução", "concluída", "descartada"]
PRIORITIES = ["alta", "média", "baixa"]
OWNERS = ["Places · Estratégia", "Places · Mídia", "Places · Criação", "Places · Produção",
          "Cliente · Comercial", "Cliente · Incorporação", "Cliente · Marketing"]
ORIGINS = {"dados": "Regra sobre os dados", "ia": "Leitura de IA", "places": "Equipe da Places"}


def _now() -> str:
    return datetime.now(timezone.utc).isoformat()


def _month() -> str:
    return date.today().strftime("%Y-%m")


def _rec(client_id: str, **kw) -> Dict[str, Any]:
    return {
        "id": f"mov_{uuid.uuid4().hex[:12]}", "client_id": client_id,
        "product_id": kw.get("product_id", ""), "contract_id": kw.get("contract_id", ""),
        "campaign_id": kw.get("campaign_id", ""), "title": kw["title"], "finding": kw["finding"],
        "evidence": kw.get("evidence", []), "opportunity": kw.get("opportunity", ""),
        "action": kw.get("action", ""), "owner": kw.get("owner", OWNERS[0]),
        "priority": kw.get("priority", "média") if kw.get("priority") in PRIORITIES else "média",
        "status": "nova", "origin": kw.get("origin", "dados"), "period": _month(),
        "dedupe_key": kw.get("dedupe_key", kw["title"]),
        "created_at": _now(), "created_by": kw.get("created_by", "plataforma"),
        "history": [], "demand_id": "",
    }


async def _save(db: AsyncIOMotorDatabase, doc: Dict[str, Any]) -> bool:
    exists = await db.cms_recommendations.find_one(
        {"client_id": doc["client_id"], "dedupe_key": doc["dedupe_key"], "is_deleted": {"$ne": True}},
        {"_id": 0, "id": 1},
    )
    if exists:
        return False
    await db.cms_recommendations.insert_one(dict(doc))
    return True


async def generate_recommendations(db: AsyncIOMotorDatabase, client_id: str,
                                   product_id: str = "") -> Dict[str, Any]:
    """Regras sobre os dados + leitura de IA. Nada entra sem evidência anexada."""
    period = _month()
    ov = await build_overview(db, client_id, product_id=product_id, frm="", to="")
    m = {x["key"]: x for x in ov["metrics"]}
    novos = 0

    def ev(keys: List[str]) -> List[str]:
        return [f"{m[k]['label']}: {m[k]['value']} ({m[k]['formula']})" for k in keys if k in m]

    # 1) funil travado entre visita e proposta
    if m.get("conv_visita_proposta") and m["conv_visita_proposta"]["value"] < 25 and m.get("visitas_ok", True):
        novos += await _save(db, _rec(
            client_id, product_id=product_id, dedupe_key=f"funil-proposta:{period}:{product_id}",
            title="Conversão de visita em proposta abaixo do esperado",
            finding="O volume de visitas não está virando proposta na mesma proporção.",
            evidence=ev(["conv_visita_proposta", "visitas", "propostas"]),
            opportunity="Cada ponto percentual recuperado nessa etapa vale mais do que ampliar verba de topo.",
            action="Revisar roteiro de atendimento, material de apoio no stand e condições apresentadas na visita.",
            owner="Cliente · Comercial", priority="alta",
        ))
    # 2) CPL alto com verba sobrando
    if m.get("cpl") and m.get("verba_realizada_pct") and m["verba_realizada_pct"]["value"] < 70:
        novos += await _save(db, _rec(
            client_id, product_id=product_id, dedupe_key=f"verba-ociosa:{period}:{product_id}",
            title="Verba de mídia ociosa no ciclo",
            finding="Parte relevante da verba planejada ainda não foi investida dentro da vigência.",
            evidence=ev(["verba_realizada_pct", "investimento_midia", "cpl"]),
            opportunity="Redistribuir a verba restante com antecedência evita concentração ineficiente no fim do contrato.",
            action="Replanejar o calendário de mídia do período restante e testar novos canais com parte da verba.",
            owner="Places · Mídia", priority="alta",
        ))
    # 3) estoque e VSO
    if m.get("vso") and m["vso"]["value"] < 40 and m.get("estoque_restante"):
        novos += await _save(db, _rec(
            client_id, product_id=product_id, dedupe_key=f"vso:{period}:{product_id}",
            title="Velocidade de vendas exige plano de estoque",
            finding="A relação entre unidades vendidas e ofertadas indica absorção lenta.",
            evidence=ev(["vso", "estoque_restante", "ticket_medio"]),
            opportunity="Ação dirigida por tipologia costuma destravar estoque específico sem desconto linear.",
            action="Mapear tipologias encalhadas e desenhar ação comercial e de comunicação por recorte.",
            owner="Places · Estratégia", priority="média",
        ))
    # 4) lacunas de dados que impedem decisão
    if len(ov["gaps"]) >= 5:
        novos += await _save(db, _rec(
            client_id, product_id=product_id, dedupe_key=f"dados:{period}:{product_id}",
            title="Indicadores de retorno bloqueados por falta de dado",
            finding=f"{len(ov['gaps'])} indicadores não podem ser calculados com a base atual.",
            evidence=[", ".join(ov["gaps"][:8])],
            opportunity="Com receita, margem e vendas no mesmo lugar, o retorno do contrato passa a ser mensurável.",
            action="Integrar ou importar os dados comerciais e financeiros que faltam em Dados & Integrações.",
            owner="Places · Estratégia", priority="média",
        ))
    # 5) renovação à vista
    for c in ov["agency"]["contratos"]:
        pct = (c.get("life") or {}).get("pct")
        if pct and pct >= 75:
            novos += await _save(db, _rec(
                client_id, product_id=product_id, contract_id=c["id"],
                dedupe_key=f"renovacao:{c['id']}",
                title=f"Planejar o próximo ciclo do contrato {c.get('cycle') or ''}".strip(),
                finding=f"{round(pct)}% da vigência contratual já foi cumprida.",
                evidence=[f"Vigência: {c.get('start_date')} a {c.get('end_date')}",
                          *ev(["retorno_contrato", "investimento_agencia"])],
                opportunity="Renovação discutida com resultado na mesa muda a natureza da conversa.",
                action="Montar o balanço do ciclo e a proposta de plano para o período seguinte.",
                owner="Places · Estratégia", priority="alta",
            ))

    # 6) leitura de IA sobre o mesmo conjunto de números
    sugestoes = await ask_json(
        "Você é estrategista sênior de marketing imobiliário. A partir dos indicadores reais abaixo, proponha de 1 a 3 "
        "movimentos estratégicos. Use somente os números fornecidos como evidência e nunca invente dado. "
        'Responda JSON: [{"title":"","finding":"","evidence":[""],"opportunity":"","action":"",'
        f'"owner":"um de {OWNERS}","priority":"alta|média|baixa"}}]',
        f"INDICADORES:\n{metrics_digest(ov['metrics']) or 'sem indicadores'}\n\n"
        f"LACUNAS: {', '.join(ov['gaps']) or 'nenhuma'}",
        session_id=f"movimentos-{client_id}-{period}", fallback=[],
    )
    for s in (sugestoes or [])[:3]:
        if not isinstance(s, dict) or not s.get("title"):
            continue
        novos += await _save(db, _rec(
            client_id, product_id=product_id, origin="ia",
            dedupe_key=f"ia:{period}:{product_id}:{s['title'][:40]}",
            title=s["title"], finding=s.get("finding") or "", evidence=s.get("evidence") or [],
            opportunity=s.get("opportunity") or "", action=s.get("action") or "",
            owner=s["owner"] if s.get("owner") in OWNERS else "Places · Estratégia",
            priority=s.get("priority"),
        ))

    if novos:
        await notify(db, client_id, category="movimento", severity="info", email=True,
                     dedupe_key=f"movimentos:{period}:{novos}",
                     title=f"{novos} novo(s) movimento(s) estratégico(s) sugerido(s)",
                     body="Recomendações com os dados que as sustentam e ação proposta para decidir.",
                     link="/cliente/movimentos", cta="Ver recomendações")
    return {"novos": novos}


def register_recommendation_routes(router: APIRouter, db: AsyncIOMotorDatabase, client_dep):
    def cid_of(user: Dict) -> str:
        cid = user.get("id") or user.get("client_id")
        if not cid:
            raise HTTPException(401, "Sessão de cliente inválida")
        return cid

    @router.get("/recommendations")
    async def list_recs(product_id: str = "", status: str = "", user: Dict = Depends(client_dep)):
        q: Dict[str, Any] = {"client_id": cid_of(user), "is_deleted": {"$ne": True}}
        if product_id:
            q["product_id"] = product_id
        if status:
            q["status"] = status
        docs = await db.cms_recommendations.find(q, {"_id": 0}).sort("created_at", -1).to_list(300)
        return {"items": docs, "statuses": STATUSES, "priorities": PRIORITIES, "owners": OWNERS,
                "origins": ORIGINS}

    @router.post("/recommendations/{rec_id}/status")
    async def set_status(rec_id: str, payload: Dict[str, Any], user: Dict = Depends(client_dep)):
        status = payload.get("status")
        if status not in STATUSES:
            raise HTTPException(400, "Status inválido")
        entry = {"status": status, "note": str(payload.get("note") or "")[:500],
                 "by": user.get("email") or "", "at": _now()}
        r = await db.cms_recommendations.update_one(
            {"id": rec_id, "client_id": cid_of(user)},
            {"$set": {"status": status, "updated_at": _now()}, "$push": {"history": entry}},
        )
        if not r.matched_count:
            raise HTTPException(404, "Recomendação não encontrada")
        return {"ok": True, "status": status}

    @router.post("/recommendations/{rec_id}/to-demand")
    async def to_demand(rec_id: str, payload: Dict[str, Any], user: Dict = Depends(client_dep)):
        cid = cid_of(user)
        rec = await db.cms_recommendations.find_one({"id": rec_id, "client_id": cid}, {"_id": 0})
        if not rec:
            raise HTTPException(404, "Recomendação não encontrada")
        if rec.get("demand_id"):
            raise HTTPException(400, "Esta recomendação já virou demanda")
        doc = {
            "id": f"dem_{uuid.uuid4().hex[:12]}", "client_id": cid, "client_email": user.get("email"),
            "requested_by": user.get("name") or user.get("email"), "status": "open",
            "kind": "estrategia", "department": "Estratégia", "work_front": "Estratégia",
            "piece_type": rec["title"][:120], "product_id": rec.get("product_id") or "",
            "contract_id": rec.get("contract_id") or "", "campaign_id": rec.get("campaign_id") or "",
            "description": "\n".join([
                f"Movimento estratégico aprovado pelo cliente: {rec['title']}",
                f"O que foi identificado: {rec.get('finding') or '—'}",
                f"Ação proposta: {rec.get('action') or '—'}",
                f"Responsável sugerido: {rec.get('owner') or '—'}",
                f"Dados que sustentam: {'; '.join(rec.get('evidence') or []) or '—'}",
                f"Observação do cliente: {str(payload.get('note') or '—')[:500]}",
            ]),
            "objectives": rec.get("opportunity") or "", "custom_fields": {"origem": "Próximos movimentos"},
            "created_at": _now(), "is_deleted": False, "clickup_status": "nao_configurado",
            "recommendation_id": rec_id,
        }
        await db.cms_client_demands.insert_one(dict(doc))
        await db.cms_recommendations.update_one(
            {"id": rec_id},
            {"$set": {"demand_id": doc["id"], "status": "em execução", "updated_at": _now()},
             "$push": {"history": {"status": "em execução", "note": "virou demanda para a agência",
                                   "by": user.get("email") or "", "at": _now()}}},
        )
        return {"ok": True, "demand_id": doc["id"]}

    @router.post("/recommendations/refresh")
    async def refresh(payload: Dict[str, Any] = None, user: Dict = Depends(client_dep)):
        return await generate_recommendations(db, cid_of(user), (payload or {}).get("product_id") or "")


def register_recommendation_admin_routes(admin_router: APIRouter, db: AsyncIOMotorDatabase, admin_dep):
    @admin_router.get("/recommendations")
    async def admin_list(client_id: str, user: Dict = Depends(admin_dep)):
        docs = await db.cms_recommendations.find(
            {"client_id": client_id, "is_deleted": {"$ne": True}}, {"_id": 0}
        ).sort("created_at", -1).to_list(300)
        return {"items": docs, "statuses": STATUSES, "priorities": PRIORITIES, "owners": OWNERS}

    @admin_router.post("/recommendations")
    async def admin_create(payload: Dict[str, Any], user: Dict = Depends(admin_dep)):
        if not payload.get("client_id") or not payload.get("title"):
            raise HTTPException(400, "Cliente e título são obrigatórios")
        doc = _rec(payload["client_id"], origin="places", created_by=user.get("email") or "places",
                   dedupe_key=f"places:{uuid.uuid4().hex[:8]}",
                   **{k: payload.get(k) or ("" if k != "evidence" else [])
                      for k in ("product_id", "contract_id", "campaign_id", "finding", "evidence",
                                "opportunity", "action", "owner", "priority")},
                   title=payload["title"])
        await db.cms_recommendations.insert_one(dict(doc))
        await notify(db, payload["client_id"], category="movimento", severity="info", email=True,
                     dedupe_key=f"mov-places:{doc['id']}", title="Nova recomendação estratégica da Places",
                     body=doc["title"], link="/cliente/movimentos", cta="Ver recomendação")
        return doc

    @admin_router.put("/recommendations/{rec_id}")
    async def admin_update(rec_id: str, payload: Dict[str, Any], user: Dict = Depends(admin_dep)):
        patch = {k: v for k, v in payload.items()
                 if k in ("title", "finding", "evidence", "opportunity", "action", "owner", "priority",
                          "status", "product_id", "contract_id", "campaign_id")}
        patch["updated_at"] = _now()
        await db.cms_recommendations.update_one({"id": rec_id}, {"$set": patch})
        return await db.cms_recommendations.find_one({"id": rec_id}, {"_id": 0})

    @admin_router.delete("/recommendations/{rec_id}")
    async def admin_delete(rec_id: str, user: Dict = Depends(admin_dep)):
        await db.cms_recommendations.update_one({"id": rec_id}, {"$set": {"is_deleted": True, "deleted_at": _now()}})
        return {"ok": True}

    @admin_router.post("/recommendations/generate")
    async def admin_generate(payload: Dict[str, Any], user: Dict = Depends(admin_dep)):
        if not payload.get("client_id"):
            raise HTTPException(400, "Informe o cliente")
        return await generate_recommendations(db, payload["client_id"], payload.get("product_id") or "")


async def run_weekly_recommendations(db: AsyncIOMotorDatabase) -> Dict[str, Any]:
    """Varredura semanal de todos os clientes ativos — chamada pelo cron."""
    from engagement import generate_signals
    clients = await db.cms_clients_auth.find(
        {"parent_client_id": {"$exists": False}, "is_deleted": {"$ne": True}}, {"_id": 0, "id": 1}
    ).to_list(500)
    recs = alerts = 0
    for c in clients:
        try:
            recs += (await generate_recommendations(db, c["id"]))["novos"]
            alerts += len(await generate_signals(db, c["id"]))
        except Exception:
            continue
    return {"clientes": len(clients), "recomendacoes": recs, "alertas": alerts}
