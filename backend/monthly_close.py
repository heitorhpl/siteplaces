"""Fechamento mensal inteligente.

Todo mês a plataforma consolida sozinha o que aconteceu no período — resultado
comercial, VGV, investimento, aquisição, metas, contrato, entregas da Places e
movimento de mercado —, compara com o mês anterior e publica uma leitura
executiva escrita por IA em cima desses números (nunca sobre números inventados).

O relatório nasce publicado, com histórico permanente, exportação em PDF e
aviso ao cliente na plataforma e por e-mail.
"""
from __future__ import annotations

import io
import json
import uuid
from datetime import date, datetime, timedelta, timezone
from typing import Any, Dict, List, Optional
from urllib.parse import quote

from fastapi import APIRouter, Depends, HTTPException
from fastapi.responses import StreamingResponse
from motor.motor_asyncio import AsyncIOMotorDatabase

from ai_writer import ask_json, metrics_digest
from business_metrics import build_overview
from engagement import notify

HIGHLIGHT_KEYS = ["investimento_total", "investimento_midia", "leads", "cpl", "cac_total",
                  "conv_lead_venda", "vgv_realizado", "roas", "retorno_contrato", "ticket_medio"]


def _prev(period: str) -> str:
    y, m = int(period[:4]), int(period[5:7])
    return f"{y - 1}-12" if m == 1 else f"{y}-{m - 1:02d}"


def _label(period: str) -> str:
    meses = ["janeiro", "fevereiro", "março", "abril", "maio", "junho", "julho",
             "agosto", "setembro", "outubro", "novembro", "dezembro"]
    try:
        return f"{meses[int(period[5:7]) - 1]} de {period[:4]}"
    except (ValueError, IndexError):
        return period


def _now() -> str:
    return datetime.now(timezone.utc).isoformat()


async def _deliveries(db: AsyncIOMotorDatabase, client_id: str, period: str, product_id: str) -> Dict[str, Any]:
    base: Dict[str, Any] = {"client_id": client_id, "is_deleted": {"$ne": True}}
    if product_id:
        base["product_id"] = product_id
    rx = {"$regex": f"^{period}"}
    demandas = await db.cms_client_demands.count_documents({**base, "created_at": rx})
    entregues = await db.cms_client_demands.count_documents({**base, "status": {"$in": ["done", "concluida", "entregue"]},
                                                            "updated_at": rx})
    aprovadas = await db.cms_client_approvals.count_documents({**base, "status": "aprovado", "decided_at": rx})
    pendentes = await db.cms_client_approvals.count_documents({**base, "status": "pendente"})
    arquivo = await db.cms_client_archive.count_documents({**base, "created_at": rx})
    eventos = await db.cms_client_timeline_events.count_documents({**base, "date": rx})
    return {"demandas_abertas": demandas, "demandas_entregues": entregues, "aprovacoes_aprovadas": aprovadas,
            "aprovacoes_pendentes": pendentes, "pecas_arquivadas": arquivo, "marcos_cronograma": eventos}


async def _market(db: AsyncIOMotorDatabase, client_id: str) -> List[Dict[str, str]]:
    desde = (datetime.now(timezone.utc) - timedelta(days=45)).isoformat()
    out: List[Dict[str, str]] = []
    for doc in await db.ci_publications.find(
        {"is_deleted": {"$ne": True}, "created_at": {"$gte": desde}}, {"_id": 0, "title": 1, "summary": 1}
    ).sort("created_at", -1).to_list(5):
        out.append({"fonte": "Publicação Places", "titulo": doc.get("title") or "",
                    "resumo": (doc.get("summary") or "")[:280]})
    for doc in await db.ci_trend_readings.find(
        {"client_id": client_id, "is_deleted": {"$ne": True}}, {"_id": 0, "title": 1, "summary": 1}
    ).sort("created_at", -1).to_list(3):
        out.append({"fonte": "Tendências WGSN", "titulo": doc.get("title") or "",
                    "resumo": (doc.get("summary") or "")[:280]})
    for doc in await db.cms_client_talkie.find(
        {"client_id": client_id, "is_deleted": {"$ne": True}}, {"_id": 0, "title": 1, "insight": 1}
    ).sort("created_at", -1).to_list(3):
        out.append({"fonte": "Pesquisa Talkie", "titulo": doc.get("title") or "",
                    "resumo": (doc.get("insight") or "")[:280]})
    return out


def _compare(cur: List[Dict[str, Any]], prev: List[Dict[str, Any]]) -> List[Dict[str, Any]]:
    pm = {m["key"]: m for m in prev}
    out = []
    for m in cur:
        if m["key"] not in HIGHLIGHT_KEYS:
            continue
        before = pm.get(m["key"], {}).get("value")
        delta = None
        if before:
            delta = round((m["value"] / before - 1) * 100, 1)
        out.append({"key": m["key"], "label": m["label"], "unit": m["unit"], "value": m["value"],
                    "previous": before, "delta_pct": delta})
    return out


async def build_report(db: AsyncIOMotorDatabase, client_id: str, period: str,
                       product_id: str = "") -> Dict[str, Any]:
    atual = await build_overview(db, client_id, product_id=product_id, frm=period, to=period)
    anterior = await build_overview(db, client_id, product_id=product_id, frm=_prev(period), to=_prev(period))
    entregas = await _deliveries(db, client_id, period, product_id)
    mercado = await _market(db, client_id)

    produto = None
    if product_id:
        produto = await db.cms_client_products.find_one({"id": product_id}, {"_id": 0, "name": 1})
    conta = await db.cms_clients_auth.find_one({"id": client_id}, {"_id": 0, "company": 1, "name": 1}) or {}

    # O fechamento herda o conhecimento do produto e as leituras do comitê no funil:
    # nada de reescrever análise, tudo de consolidar o que já foi apurado.
    from product_knowledge import knowledge_bundle
    bundle = await knowledge_bundle(db, client_id, product_id, audience="cliente")
    bundle_ctx = {"empreendimento": bundle["product"], "personas": bundle["personas"][:4],
                  "diretrizes_visiveis": (bundle.get("vision") or {}).get("blocos") if (bundle.get("vision") or {}).get("pode_ser_citada_ao_cliente") else None}
    runs = await db.ci_insights.find(
        {"client_id": client_id, **({"product_id": product_id} if product_id else {}), "engine": "panel-v2"},
        {"_id": 0, "module": 1, "headline": 1, "diagnostico": 1, "insights": 1, "created_at": 1},
    ).sort("created_at", -1).to_list(8)
    funil_ctx = "\n".join(
        f"- [{r.get('module')}] {r.get('headline', '')} | {(r.get('diagnostico') or '')[:400]} | "
        f"pontos: {'; '.join(i.get('title', '') for i in (r.get('insights') or [])[:4])}"
        for r in runs
    )

    comparativo = _compare(atual["metrics"], anterior["metrics"])
    contratos = [{"ciclo": c.get("cycle"), "numero": c.get("number"), "vigencia_pct": (c.get("life") or {}).get("pct"),
                  "inicio": c.get("start_date"), "fim": c.get("end_date")} for c in atual["agency"]["contratos"]]

    contexto = (
        f"Cliente: {conta.get('company') or conta.get('name') or 'conta'}\n"
        f"Escopo: {produto['name'] if produto else 'toda a carteira'}\n"
        f"Período: {_label(period)}\n\n"
        f"CONHECIMENTO DO EMPREENDIMENTO (fato, diretriz e hipótese separados):\n"
        f"{json.dumps(bundle_ctx, ensure_ascii=False, default=str)[:9000]}\n\n"
        f"LEITURAS DO COMITÊ DE INTELIGÊNCIA NO FUNIL:\n{funil_ctx or 'nenhuma análise de funil disponível'}\n\n"
        f"INDICADORES DO MÊS:\n{metrics_digest(atual['metrics']) or 'sem indicadores calculáveis'}\n\n"
        f"COMPARATIVO COM O MÊS ANTERIOR (variação %):\n"
        + ("\n".join(f"- {c['label']}: {c['delta_pct']}%" for c in comparativo if c["delta_pct"] is not None)
           or "sem base de comparação")
        + f"\n\nALINHAMENTO: vigência {atual['alignment'].get('contrato_pct')}% | "
          f"verba {atual['alignment'].get('investimento_pct')}% | meta {atual['alignment'].get('meta_pct')}%\n"
          f"\nENTREGAS DA PLACES NO MÊS: {entregas}\n"
          f"\nDADOS QUE FALTAM: {', '.join(atual['gaps']) or 'nenhum'}\n"
          f"\nMERCADO E PESQUISAS RECENTES:\n"
        + ("\n".join(f"- [{m['fonte']}] {m['titulo']}: {m['resumo']}" for m in mercado) or "sem material novo")
    )

    narrativa = await ask_json(
        "Você é analista sênior de inteligência de marketing e vendas do mercado imobiliário brasileiro, "
        "escrevendo o fechamento mensal para a diretoria de uma incorporadora. Escreva em português do Brasil, "
        "tom executivo, direto e sem adjetivos vazios. Use APENAS os números fornecidos; nunca invente dado. "
        "Quando um dado faltar, diga o que falta para concluir. Não confunda faturamento, receita, VGV e lucro; "
        "não chame retorno bruto de ROI. Estrutura do JSON: "
        '{"resumo": "2 a 4 frases", "destaques": ["..."], "gargalos": ["..."], '
        '"recomendacoes": ["..."], "mercado": ["..."]}. Máximo 5 itens por lista.',
        contexto, session_id=f"fechamento-{client_id}-{period}",
        fallback=None,
    )
    if not isinstance(narrativa, dict):
        narrativa = {
            "resumo": (f"Fechamento de {_label(period)} consolidado automaticamente a partir dos dados disponíveis "
                       "na plataforma. A leitura analítica não pôde ser gerada neste ciclo."),
            "destaques": [f"{c['label']}: variação de {c['delta_pct']}% sobre o mês anterior"
                          for c in comparativo if c.get("delta_pct")][:5],
            "gargalos": [f"Sem dado suficiente para {g}" for g in atual["gaps"][:5]],
            "recomendacoes": [], "mercado": [f"{m['fonte']}: {m['titulo']}" for m in mercado[:3]],
        }

    doc = {
        "id": f"rep_{uuid.uuid4().hex[:12]}", "client_id": client_id, "product_id": product_id or "",
        "product_name": (produto or {}).get("name", ""), "period": period, "period_label": _label(period),
        "title": f"Fechamento de {_label(period)}" + (f" · {produto['name']}" if produto else ""),
        "status": "publicado", "generated_at": _now(), "published_at": _now(),
        "metrics": atual["metrics"], "gaps": atual["gaps"], "alignment": atual["alignment"],
        "inputs": atual["inputs"], "agency": {k: v for k, v in atual["agency"].items() if k != "contratos"},
        "contracts": contratos, "comparison": comparativo, "deliveries": entregas, "market": mercado,
        "narrative": narrativa, "demo_data": atual.get("demo", False),
        "ai": bool(narrativa.get("resumo")) and "não pôde ser gerada" not in narrativa.get("resumo", ""),
    }
    await db.cms_monthly_reports.update_one(
        {"client_id": client_id, "product_id": product_id or "", "period": period},
        {"$set": doc}, upsert=True,
    )
    saved = await db.cms_monthly_reports.find_one(
        {"client_id": client_id, "product_id": product_id or "", "period": period}, {"_id": 0}
    )
    await notify(
        db, client_id, category="fechamento", severity="info", email=True,
        dedupe_key=f"fechamento:{product_id or 'carteira'}:{period}",
        title=f"Fechamento de {_label(period)} disponível",
        body="O consolidado do mês com resultados, investimento, metas e recomendações já está na plataforma.",
        link="/cliente/fechamentos", cta="Ler o fechamento",
    )
    return saved or doc


async def run_monthly_close(db: AsyncIOMotorDatabase, period: Optional[str] = None) -> Dict[str, Any]:
    """Roda o fechamento de todos os clientes ativos — chamado pelo cron."""
    if not period:
        first = date.today().replace(day=1)
        period = (first - timedelta(days=1)).strftime("%Y-%m")
    clients = await db.cms_clients_auth.find(
        {"parent_client_id": {"$exists": False}, "is_deleted": {"$ne": True}}, {"_id": 0, "id": 1}
    ).to_list(500)
    feitos = 0
    for c in clients:
        try:
            await build_report(db, c["id"], period)
            feitos += 1
        except Exception:
            continue
    return {"period": period, "clientes": feitos}


def _pdf(report: Dict[str, Any], company: str) -> bytes:
    from reportlab.lib import colors
    from reportlab.lib.pagesizes import A4
    from reportlab.lib.styles import ParagraphStyle, getSampleStyleSheet
    from reportlab.lib.units import mm
    from reportlab.platypus import KeepTogether, Paragraph, SimpleDocTemplate, Spacer, Table, TableStyle

    buf = io.BytesIO()
    doc = SimpleDocTemplate(buf, pagesize=A4, topMargin=18 * mm, bottomMargin=16 * mm,
                            leftMargin=18 * mm, rightMargin=18 * mm, title=report["title"])
    ss = getSampleStyleSheet()
    h1 = ParagraphStyle("h1", parent=ss["Title"], fontSize=20, leading=24, alignment=0,
                        textColor=colors.HexColor("#111111"))
    kicker = ParagraphStyle("kicker", parent=ss["Normal"], fontSize=8, textColor=colors.HexColor("#E2601A"),
                            spaceAfter=4)
    h2 = ParagraphStyle("h2", parent=ss["Heading2"], fontSize=11, textColor=colors.HexColor("#111111"),
                        spaceBefore=12, spaceAfter=4)
    body = ParagraphStyle("body", parent=ss["Normal"], fontSize=9.5, leading=14,
                          textColor=colors.HexColor("#2b2b2b"))
    small = ParagraphStyle("small", parent=body, fontSize=8, textColor=colors.HexColor("#777777"))

    story = [Paragraph("PLACES · ÁREA DO CLIENTE", kicker), Paragraph(report["title"], h1),
             Paragraph(f"{company} · gerado em {report['generated_at'][:10]}", small), Spacer(1, 8)]
    n = report.get("narrative") or {}
    if n.get("resumo"):
        story += [Paragraph("Resumo executivo", h2), Paragraph(n["resumo"], body)]

    def bullets(title: str, items: List[str]):
        if items:
            story.append(Paragraph(title, h2))
            for it in items:
                story.append(Paragraph(f"• {it}", body))

    bullets("Destaques do período", n.get("destaques") or [])
    bullets("Gargalos identificados", n.get("gargalos") or [])
    bullets("Recomendações para o próximo mês", n.get("recomendacoes") or [])
    bullets("Mercado e pesquisas", n.get("mercado") or [])

    rows = [["Indicador", "Resultado", "Mês anterior", "Variação"]]
    for c in report.get("comparison") or []:
        unit = {"BRL": "R$ ", "": ""}.get(c["unit"], "")
        suf = {"%": "%", "x": "x"}.get(c["unit"], "")
        rows.append([c["label"], f"{unit}{c['value']:,.2f}{suf}".replace(",", "."),
                     f"{unit}{c['previous']:,.2f}{suf}".replace(",", ".") if c.get("previous") else "—",
                     f"{c['delta_pct']}%" if c.get("delta_pct") is not None else "—"])
    if len(rows) > 1:
        t = Table(rows, colWidths=[70 * mm, 35 * mm, 35 * mm, 25 * mm])
        t.setStyle(TableStyle([
            ("BACKGROUND", (0, 0), (-1, 0), colors.HexColor("#111111")),
            ("TEXTCOLOR", (0, 0), (-1, 0), colors.white),
            ("FONTSIZE", (0, 0), (-1, -1), 8),
            ("BOTTOMPADDING", (0, 0), (-1, -1), 5), ("TOPPADDING", (0, 0), (-1, -1), 5),
            ("GRID", (0, 0), (-1, -1), 0.4, colors.HexColor("#dddddd")),
            ("ROWBACKGROUNDS", (0, 1), (-1, -1), [colors.white, colors.HexColor("#f6f6f6")]),
        ]))
        story += [Paragraph("Indicadores do período", h2), KeepTogether(t)]

    d = report.get("deliveries") or {}
    story += [Paragraph("Entregas da Places no mês", h2),
              Paragraph(f"Demandas abertas: {d.get('demandas_abertas', 0)} · entregues: "
                        f"{d.get('demandas_entregues', 0)} · aprovações concluídas: "
                        f"{d.get('aprovacoes_aprovadas', 0)} · peças arquivadas: {d.get('pecas_arquivadas', 0)}", body)]
    if report.get("gaps"):
        story += [Paragraph("O que falta para destravar indicadores", h2),
                  Paragraph(", ".join(report["gaps"]), small)]
    if report.get("demo_data"):
        story += [Spacer(1, 6), Paragraph("Atenção: este escopo contém dados demonstrativos de configuração.", small)]
    story += [Spacer(1, 10), Paragraph("Metodologia: cada indicador é calculado a partir dos dados consolidados na "
                                       "plataforma, com a fórmula indicada na página Resultados & Retorno. "
                                       "Retorno bruto não é ROI: o ROI só é apresentado quando há margem informada.",
                                       small)]
    doc.build(story)
    return buf.getvalue()


def register_report_routes(router: APIRouter, db: AsyncIOMotorDatabase, client_dep):
    def cid_of(user: Dict) -> str:
        cid = user.get("id") or user.get("client_id")
        if not cid:
            raise HTTPException(401, "Sessão de cliente inválida")
        return cid

    @router.get("/reports")
    async def list_reports(product_id: str = "", user: Dict = Depends(client_dep)):
        q: Dict[str, Any] = {"client_id": cid_of(user), "status": "publicado", "is_deleted": {"$ne": True}}
        if product_id:
            q["product_id"] = product_id
        docs = await db.cms_monthly_reports.find(
            q, {"_id": 0, "metrics": 0, "inputs": 0}
        ).sort("period", -1).to_list(60)
        return {"items": docs}

    @router.get("/reports/{report_id}")
    async def get_report(report_id: str, user: Dict = Depends(client_dep)):
        doc = await db.cms_monthly_reports.find_one(
            {"id": report_id, "client_id": cid_of(user), "status": "publicado", "is_deleted": {"$ne": True}},
            {"_id": 0},
        )
        if not doc:
            raise HTTPException(404, "Fechamento não encontrado")
        return doc

    @router.get("/reports/{report_id}/pdf")
    async def report_pdf(report_id: str, user: Dict = Depends(client_dep)):
        doc = await db.cms_monthly_reports.find_one(
            {"id": report_id, "client_id": cid_of(user), "is_deleted": {"$ne": True}}, {"_id": 0}
        )
        if not doc:
            raise HTTPException(404, "Fechamento não encontrado")
        pdf = _pdf(doc, user.get("company") or "")
        nome = f"{doc['title']}.pdf".replace("/", "-")
        return StreamingResponse(
            io.BytesIO(pdf), media_type="application/pdf",
            headers={"Content-Disposition": "inline; filename*=UTF-8''" + quote(nome)},
        )


def register_report_admin_routes(admin_router: APIRouter, db: AsyncIOMotorDatabase, admin_dep):
    @admin_router.get("/reports")
    async def admin_list(client_id: str, user: Dict = Depends(admin_dep)):
        docs = await db.cms_monthly_reports.find(
            {"client_id": client_id, "is_deleted": {"$ne": True}}, {"_id": 0, "metrics": 0, "inputs": 0}
        ).sort("period", -1).to_list(120)
        return {"items": docs}

    @admin_router.post("/reports/generate")
    async def admin_generate(payload: Dict[str, Any], user: Dict = Depends(admin_dep)):
        client_id = payload.get("client_id")
        if not client_id:
            raise HTTPException(400, "Informe o cliente")
        period = payload.get("period") or (date.today().replace(day=1) - timedelta(days=1)).strftime("%Y-%m")
        return await build_report(db, client_id, period[:7], payload.get("product_id") or "")

    @admin_router.put("/reports/{report_id}")
    async def admin_update(report_id: str, payload: Dict[str, Any], user: Dict = Depends(admin_dep)):
        patch: Dict[str, Any] = {"updated_at": _now(), "edited_by": user.get("email") or "places"}
        if isinstance(payload.get("narrative"), dict):
            patch["narrative"] = payload["narrative"]
        if payload.get("status") in ("publicado", "rascunho"):
            patch["status"] = payload["status"]
        await db.cms_monthly_reports.update_one({"id": report_id}, {"$set": patch})
        return await db.cms_monthly_reports.find_one({"id": report_id}, {"_id": 0, "metrics": 0, "inputs": 0})

    @admin_router.delete("/reports/{report_id}")
    async def admin_delete(report_id: str, user: Dict = Depends(admin_dep)):
        await db.cms_monthly_reports.update_one({"id": report_id}, {"$set": {"is_deleted": True, "deleted_at": _now()}})
        return {"ok": True}
