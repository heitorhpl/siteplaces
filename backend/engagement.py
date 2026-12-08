"""Central de alertas, notificações e leitura de adoção da plataforma.

Alerta só nasce de fato observado: aprovação parada, boleto vencido, verba fora
da curva, meta atrasada, contrato entrando na janela de renovação. Cada um
aponta para a página onde a decisão acontece — e não se repete no mesmo ciclo.
"""
from __future__ import annotations

import uuid
from datetime import date, datetime, timedelta, timezone
from typing import Any, Dict, List, Optional

from fastapi import APIRouter, Depends, HTTPException, Request
from motor.motor_asyncio import AsyncIOMotorDatabase

from business_metrics import build_overview
from emailer import notification_html, send_email

SEVERITIES = ("critico", "atencao", "info", "boa_noticia")
CATEGORIES = {
    "fechamento": "Fechamento mensal",
    "contrato": "Contrato e financeiro",
    "campanha": "Campanhas e investimento",
    "comercial": "Vendas e metas",
    "entrega": "Entregas e aprovações",
    "mercado": "Mercado e pesquisas",
    "movimento": "Recomendações estratégicas",
}
DEFAULT_PREFS = {"email": True, "email_categories": ["fechamento", "contrato", "movimento"],
                 "muted_categories": []}


def _now() -> str:
    return datetime.now(timezone.utc).isoformat()


def _month(offset: int = 0) -> str:
    d = date.today().replace(day=1)
    for _ in range(abs(offset)):
        d = (d - timedelta(days=1)).replace(day=1) if offset < 0 else (d.replace(day=28) + timedelta(days=5)).replace(day=1)
    return d.strftime("%Y-%m")


async def prefs_of(db: AsyncIOMotorDatabase, client_id: str) -> Dict[str, Any]:
    doc = await db.cms_notification_prefs.find_one({"client_id": client_id}, {"_id": 0}) or {}
    return {**DEFAULT_PREFS, **{k: v for k, v in doc.items() if k in DEFAULT_PREFS}}


async def notify(db: AsyncIOMotorDatabase, client_id: str, *, category: str, title: str, body: str,
                 link: str, severity: str = "info", dedupe_key: str = "", email: bool = False,
                 cta: str = "Abrir na plataforma") -> Optional[Dict[str, Any]]:
    """Cria a notificação (idempotente por `dedupe_key`) e, se fizer sentido, avisa por e-mail."""
    prefs = await prefs_of(db, client_id)
    if category in (prefs.get("muted_categories") or []):
        return None
    key = dedupe_key or f"{category}:{title}"
    existing = await db.cms_notifications.find_one({"client_id": client_id, "dedupe_key": key}, {"_id": 0})
    if existing:
        return existing
    doc = {
        "id": f"ntf_{uuid.uuid4().hex[:12]}", "client_id": client_id, "category": category,
        "title": title, "body": body, "link": link, "cta": cta,
        "severity": severity if severity in SEVERITIES else "info",
        "dedupe_key": key, "read_by": [], "created_at": _now(),
    }
    await db.cms_notifications.insert_one(dict(doc))

    if email and prefs.get("email") and category in (prefs.get("email_categories") or []):
        people = await db.cms_clients_auth.find(
            {"$or": [{"id": client_id}, {"parent_client_id": client_id}], "is_deleted": {"$ne": True}},
            {"_id": 0, "email": 1, "name": 1},
        ).to_list(50)
        for p in people:
            if p.get("email"):
                await send_email(to=p["email"], subject=f"{title} · Área do Cliente Places",
                                 html=notification_html(name=p.get("name") or "", title=title, body=body,
                                                        link_path=link, cta=cta))
    return doc


async def generate_signals(db: AsyncIOMotorDatabase, client_id: str) -> List[Dict[str, Any]]:
    """Varredura dos dados do cliente em busca do que merece atenção agora."""
    created: List[Dict[str, Any]] = []
    stamp = _month()

    async def push(**kw):
        n = await notify(db, client_id, **kw)
        if n and n.get("created_at", "")[:10] == date.today().isoformat():
            created.append(n)

    # 1) aprovações paradas
    limite = (datetime.now(timezone.utc) - timedelta(days=3)).isoformat()
    paradas = await db.cms_client_approvals.count_documents(
        {"client_id": client_id, "status": "pendente", "is_deleted": {"$ne": True}, "created_at": {"$lt": limite}}
    )
    if paradas:
        await push(category="entrega", severity="atencao", dedupe_key=f"aprov:{stamp}:{paradas}",
                   title=f"{paradas} aprovação(ões) esperando há mais de 3 dias",
                   body="Peças e orçamentos parados seguram cronograma de veiculação e produção.",
                   link="/cliente/aprovacoes", cta="Ver aprovações")

    # 2) boletos vencidos e janela de renovação
    contratos = await db.cms_client_contracts.find(
        {"client_id": client_id, "is_deleted": {"$ne": True}}, {"_id": 0, "storage_path": 0}
    ).to_list(200)
    hoje = date.today().isoformat()
    for c in contratos:
        vencidos = await db.cms_client_billing.count_documents(
            {"contract_id": c["id"], "kind": "boleto", "is_deleted": {"$ne": True},
             "status": {"$ne": "Pago"}, "due_date": {"$lt": hoje}}
        )
        if vencidos:
            await push(category="contrato", severity="critico", email=True,
                       dedupe_key=f"boleto:{c['id']}:{stamp}",
                       title=f"{vencidos} boleto(s) vencido(s) no contrato {c.get('number') or c.get('cycle') or ''}".strip(),
                       body="O financeiro da Places já tem a segunda via disponível na própria plataforma.",
                       link="/cliente/financeiro", cta="Abrir financeiro")
        fim = (c.get("end_date") or "")[:10]
        if fim and (c.get("status") or "Ativo") == "Ativo":
            faltam = (datetime.fromisoformat(fim).date() - date.today()).days
            if 0 < faltam <= 75:
                await push(category="contrato", severity="atencao", email=True,
                           dedupe_key=f"renov:{c['id']}",
                           title=f"Contrato {c.get('cycle') or ''} encerra em {faltam} dias".strip(),
                           body="Boa hora para revisar resultados do ciclo e desenhar o próximo plano com a Places.",
                           link="/cliente/documentos", cta="Ver contrato")

    # 3) sinais de investimento, aquisição e meta
    atual = await build_overview(db, client_id, frm=stamp, to=stamp)
    anterior = await build_overview(db, client_id, frm=_month(-1), to=_month(-1))
    m_at = {m["key"]: m["value"] for m in atual["metrics"]}
    m_an = {m["key"]: m["value"] for m in anterior["metrics"]}

    if m_at.get("cpl") and m_an.get("cpl") and m_at["cpl"] > m_an["cpl"] * 1.25:
        alta = round((m_at["cpl"] / m_an["cpl"] - 1) * 100)
        await push(category="campanha", severity="atencao", dedupe_key=f"cpl:{stamp}",
                   title=f"Custo por lead subiu {alta}% em relação ao mês anterior",
                   body="Vale revisar criativos, segmentações e canais antes de ampliar verba.",
                   link="/cliente/bi", cta="Ver aquisição")
    if m_at.get("verba_realizada_pct") is not None and m_at.get("verba_realizada_pct", 0) < 60:
        await push(category="campanha", severity="atencao", dedupe_key=f"verba:{stamp}",
                   title=f"Só {round(m_at['verba_realizada_pct'])}% da verba de mídia foi investida neste mês",
                   body="Verba parada no meio do ciclo costuma virar corrida no fim do contrato.",
                   link="/cliente/bi", cta="Ver investimento")
    align = atual.get("alignment") or {}
    if (align.get("contrato_pct") or 0) > 70 and (align.get("meta_pct") is not None) and align["meta_pct"] < 60:
        await push(category="comercial", severity="critico", email=True, dedupe_key=f"meta:{stamp}",
                   title="Meta comercial atrás do tempo de contrato",
                   body=f"{round(align['contrato_pct'])}% da vigência já correu e {round(align['meta_pct'])}% da meta foi atingida.",
                   link="/cliente/bi", cta="Ver metas")
    if m_at.get("vgv_realizado") and not m_an.get("vgv_realizado"):
        await push(category="comercial", severity="boa_noticia", dedupe_key=f"vgv:{stamp}",
                   title="Novas vendas registradas no período",
                   body="O VGV realizado do mês já aparece nos indicadores de retorno.",
                   link="/cliente/bi", cta="Ver resultados")
    return created


# ============ adoção ============
async def adoption_summary(db: AsyncIOMotorDatabase, client_id: str, days: int = 30) -> Dict[str, Any]:
    desde = (datetime.now(timezone.utc) - timedelta(days=days)).isoformat()
    rows = await db.cms_activity.find(
        {"client_id": client_id, "at": {"$gte": desde}}, {"_id": 0}
    ).to_list(5000)
    by_page: Dict[str, int] = {}
    by_user: Dict[str, Dict[str, Any]] = {}
    by_day: Dict[str, int] = {}
    for r in rows:
        by_page[r.get("page") or "—"] = by_page.get(r.get("page") or "—", 0) + 1
        email = r.get("user_email") or "—"
        u = by_user.setdefault(email, {"email": email, "name": r.get("user_name") or email, "visits": 0, "last": ""})
        u["visits"] += 1
        u["last"] = max(u["last"], r.get("at") or "")
        by_day[(r.get("at") or "")[:10]] = by_day.get((r.get("at") or "")[:10], 0) + 1
    return {
        "days": days, "visits": len(rows), "active_days": len(by_day),
        "top_pages": sorted([{"page": k, "visits": v} for k, v in by_page.items()],
                            key=lambda x: -x["visits"])[:8],
        "users": sorted(by_user.values(), key=lambda u: -u["visits"]),
        "timeline": [{"day": k, "visits": v} for k, v in sorted(by_day.items())],
        "last_access": max([r.get("at") or "" for r in rows], default=""),
    }


def register_engagement_routes(router: APIRouter, db: AsyncIOMotorDatabase, client_dep):
    def cid_of(user: Dict) -> str:
        cid = user.get("id") or user.get("client_id")
        if not cid:
            raise HTTPException(401, "Sessão de cliente inválida")
        return cid

    @router.get("/notifications")
    async def list_notifications(unread_only: bool = False, user: Dict = Depends(client_dep)):
        cid = cid_of(user)
        me = user.get("email") or ""
        docs = await db.cms_notifications.find(
            {"client_id": cid, "is_deleted": {"$ne": True}}, {"_id": 0}
        ).sort("created_at", -1).to_list(200)
        for d in docs:
            d["read"] = me in (d.get("read_by") or [])
        items = [d for d in docs if not d["read"]] if unread_only else docs
        return {"items": items, "unread": sum(1 for d in docs if not d["read"]), "categories": CATEGORIES}

    @router.post("/notifications/{ntf_id}/read")
    async def read_notification(ntf_id: str, user: Dict = Depends(client_dep)):
        await db.cms_notifications.update_one(
            {"id": ntf_id, "client_id": cid_of(user)}, {"$addToSet": {"read_by": user.get("email") or ""}}
        )
        return {"ok": True}

    @router.post("/notifications/read-all")
    async def read_all(user: Dict = Depends(client_dep)):
        await db.cms_notifications.update_many(
            {"client_id": cid_of(user)}, {"$addToSet": {"read_by": user.get("email") or ""}}
        )
        return {"ok": True}

    @router.get("/notifications/prefs")
    async def get_prefs(user: Dict = Depends(client_dep)):
        return {**await prefs_of(db, cid_of(user)), "categories": CATEGORIES}

    @router.put("/notifications/prefs")
    async def set_prefs(payload: Dict[str, Any], user: Dict = Depends(client_dep)):
        cid = cid_of(user)
        clean = {
            "email": bool(payload.get("email")),
            "email_categories": [c for c in (payload.get("email_categories") or []) if c in CATEGORIES],
            "muted_categories": [c for c in (payload.get("muted_categories") or []) if c in CATEGORIES],
        }
        await db.cms_notification_prefs.update_one(
            {"client_id": cid}, {"$set": {"client_id": cid, **clean, "updated_at": _now()}}, upsert=True
        )
        return clean

    @router.post("/notifications/refresh")
    async def refresh_signals(user: Dict = Depends(client_dep)):
        novos = await generate_signals(db, cid_of(user))
        return {"novos": len(novos)}

    @router.post("/activity")
    async def log_activity(payload: Dict[str, Any], request: Request, user: Dict = Depends(client_dep)):
        await db.cms_activity.insert_one({
            "id": f"act_{uuid.uuid4().hex[:12]}", "client_id": cid_of(user),
            "user_email": user.get("email") or "", "user_name": user.get("name") or "",
            "page": str(payload.get("page") or "")[:120], "action": str(payload.get("action") or "view")[:40],
            "at": _now(),
        })
        return {"ok": True}

    @router.get("/adoption")
    async def my_adoption(days: int = 30, user: Dict = Depends(client_dep)):
        return await adoption_summary(db, cid_of(user), min(max(days, 7), 180))


def register_engagement_admin_routes(admin_router: APIRouter, db: AsyncIOMotorDatabase, admin_dep):
    @admin_router.get("/adoption")
    async def admin_adoption(client_id: str, days: int = 30, user: Dict = Depends(admin_dep)):
        return await adoption_summary(db, client_id, min(max(days, 7), 180))

    @admin_router.get("/adoption/overview")
    async def admin_adoption_overview(days: int = 30, user: Dict = Depends(admin_dep)):
        desde = (datetime.now(timezone.utc) - timedelta(days=days)).isoformat()
        clients = await db.cms_clients_auth.find(
            {"parent_client_id": {"$exists": False}, "is_deleted": {"$ne": True}},
            {"_id": 0, "id": 1, "company": 1, "name": 1, "email": 1},
        ).to_list(300)
        out = []
        for c in clients:
            rows = await db.cms_activity.count_documents({"client_id": c["id"], "at": {"$gte": desde}})
            last = await db.cms_activity.find({"client_id": c["id"]}, {"_id": 0, "at": 1}).sort("at", -1).to_list(1)
            out.append({"client_id": c["id"], "company": c.get("company") or c.get("name") or c.get("email"),
                        "visits": rows, "last_access": (last[0]["at"] if last else ""),
                        "engajamento": "alto" if rows >= 30 else "médio" if rows >= 8 else "baixo" if rows else "sem acesso"})
        return {"days": days, "clients": sorted(out, key=lambda x: -x["visits"])}

    @admin_router.post("/signals/run")
    async def admin_run_signals(client_id: str, user: Dict = Depends(admin_dep)):
        return {"novos": len(await generate_signals(db, client_id))}

    @admin_router.get("/notifications")
    async def admin_notifications(client_id: str, user: Dict = Depends(admin_dep)):
        docs = await db.cms_notifications.find(
            {"client_id": client_id, "is_deleted": {"$ne": True}}, {"_id": 0}
        ).sort("created_at", -1).to_list(200)
        return {"items": docs}

    @admin_router.delete("/notifications/{ntf_id}")
    async def admin_del_notification(ntf_id: str, user: Dict = Depends(admin_dep)):
        await db.cms_notifications.update_one({"id": ntf_id}, {"$set": {"is_deleted": True, "deleted_at": _now()}})
        return {"ok": True}
