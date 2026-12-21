"""
Places Business Intelligence — a camada que liga investimento a resultado.

Fonte única de verdade: todo número entra como FATO (`cms_bi_facts`) com escopo
(produto · contrato · campanha), período, natureza (realizado/planejado/projetado)
e origem. Quando a mesma métrica chega por mais de uma origem, vence a de maior
confiança (ERP > CRM > plataformas de mídia > planilha > manual) e o conflito
fica registrado, em vez de somar duas vezes.

O investimento na agência NÃO é digitado: sai do contrato e dos boletos que já
existem na plataforma, rateado entre os produtos que o contrato cobre.

Nada é inventado: métrica sem dado suficiente volta como lacuna, com a lista do
que falta, e o ROI só aparece como ROI quando há receita real; senão vira
"retorno bruto sobre investimento", com a metodologia explícita.
"""
from __future__ import annotations

import io
import json
import uuid
from datetime import date, datetime, timezone
from typing import Any, Dict, List, Optional

import pandas as pd
from fastapi import APIRouter, Depends, File, Form, HTTPException, UploadFile
from motor.motor_asyncio import AsyncIOMotorDatabase

from contracts import contract_covers, contract_life, contract_products

SOURCE_RANK = {"erp": 5, "crm": 4, "meta_ads": 3, "google_ads": 3, "ga4": 3, "planilha": 2, "manual": 1, "contrato": 6}
SOURCE_LABEL = {
    "erp": "ERP", "crm": "CRM", "meta_ads": "Meta Ads", "google_ads": "Google Ads", "ga4": "Google Analytics 4",
    "planilha": "Planilha", "manual": "Lançamento manual", "contrato": "Contrato e boletos",
}
KINDS = ("realizado", "planejado", "projetado")

# Métricas de entrada: o que vem de planilha, integração ou digitação.
INPUTS: List[Dict[str, Any]] = [
    {"key": "investimento_midia", "label": "Investimento em mídia", "unit": "BRL", "group": "Marketing"},
    {"key": "investimento_producao", "label": "Investimento em produção e eventos", "unit": "BRL", "group": "Marketing"},
    {"key": "impressoes", "label": "Impressões", "unit": "int", "group": "Marketing"},
    {"key": "alcance", "label": "Alcance", "unit": "int", "group": "Marketing"},
    {"key": "cliques", "label": "Cliques", "unit": "int", "group": "Marketing"},
    {"key": "leads", "label": "Leads gerados", "unit": "int", "group": "Funil"},
    {"key": "leads_qualificados", "label": "Leads qualificados", "unit": "int", "group": "Funil"},
    {"key": "visitas", "label": "Visitas realizadas", "unit": "int", "group": "Funil"},
    {"key": "propostas", "label": "Propostas apresentadas", "unit": "int", "group": "Funil"},
    {"key": "reservas", "label": "Reservas", "unit": "int", "group": "Funil"},
    {"key": "vendas", "label": "Vendas realizadas", "unit": "int", "group": "Comercial"},
    {"key": "vendas_canceladas", "label": "Distratos e cancelamentos", "unit": "int", "group": "Comercial"},
    {"key": "unidades_vendidas", "label": "Unidades vendidas", "unit": "int", "group": "Imobiliário"},
    {"key": "vgv_bruto", "label": "VGV bruto realizado", "unit": "BRL", "group": "Imobiliário"},
    {"key": "vgv_liquido", "label": "VGV líquido realizado", "unit": "BRL", "group": "Imobiliário"},
    {"key": "receita", "label": "Receita reconhecida", "unit": "BRL", "group": "Financeiro"},
    {"key": "receita_recebida", "label": "Receita efetivamente recebida", "unit": "BRL", "group": "Financeiro"},
    {"key": "margem", "label": "Margem de contribuição", "unit": "BRL", "group": "Financeiro"},
]
INPUT_KEYS = {m["key"] for m in INPUTS}

CONFIG_FIELDS = [
    {"key": "vgv_potencial", "label": "VGV total potencial", "unit": "BRL"},
    {"key": "unidades_total", "label": "Unidades totais", "unit": "int"},
    {"key": "unidades_estoque", "label": "Unidades em estoque", "unit": "int"},
    {"key": "meta_leads", "label": "Meta de leads", "unit": "int"},
    {"key": "meta_vendas", "label": "Meta de vendas", "unit": "int"},
    {"key": "meta_vgv", "label": "Meta de VGV", "unit": "BRL"},
    {"key": "verba_planejada", "label": "Verba de mídia planejada", "unit": "BRL"},
]

ALIASES = {
    "investimento_midia": ["investimento", "verba", "spend", "amount spent", "valor investido", "custo", "midia"],
    "impressoes": ["impressions", "impressao", "impressões"],
    "alcance": ["reach", "alcance"],
    "cliques": ["clicks", "cliques", "link clicks"],
    "leads": ["leads", "lead", "resultados", "cadastros", "contatos"],
    "leads_qualificados": ["lead qualificado", "mql", "sql", "qualificados"],
    "visitas": ["visita", "visitas", "atendimentos presenciais"],
    "propostas": ["proposta", "propostas"],
    "reservas": ["reserva", "reservas"],
    "vendas": ["venda", "vendas", "contratos assinados", "fechamentos"],
    "vendas_canceladas": ["distrato", "distratos", "cancelamento", "cancelamentos"],
    "unidades_vendidas": ["unidades vendidas", "unidades"],
    "vgv_bruto": ["vgv", "vgv bruto", "valor geral de vendas"],
    "vgv_liquido": ["vgv liquido", "vgv líquido"],
    "receita": ["receita", "faturamento", "revenue"],
    "receita_recebida": ["recebido", "receita recebida", "caixa"],
}


def _money(v: Any) -> float:
    if v in (None, ""):
        return 0.0
    if isinstance(v, (int, float)):
        return float(v)
    s = str(v).strip().replace("R$", "").replace(" ", "")
    if "," in s and "." in s:
        s = s.replace(".", "").replace(",", ".")
    elif "," in s:
        s = s.replace(",", ".")
    try:
        return float(s)
    except ValueError:
        return 0.0


def _months_between(a: Optional[str], b: Optional[str]) -> List[str]:
    try:
        start = datetime.fromisoformat(str(a)[:10]).date()
        end = datetime.fromisoformat(str(b)[:10]).date()
    except (TypeError, ValueError):
        return []
    out, cur = [], start.replace(day=1)
    while cur <= end and len(out) < 120:
        out.append(cur.strftime("%Y-%m"))
        cur = (cur.replace(day=28) + pd.Timedelta(days=5)).replace(day=1)
    return out


def _in_period(period: str, frm: str, to: str) -> bool:
    if not period:
        return True
    if frm and period < frm[:7]:
        return False
    if to and period > to[:7]:
        return False
    return True


class Scope:
    def __init__(self, product_id: str = "", contract_id: str = "", campaign_id: str = ""):
        self.product_id, self.contract_id, self.campaign_id = product_id or "", contract_id or "", campaign_id or ""

    def matches(self, fact: Dict[str, Any]) -> bool:
        if self.campaign_id:
            return fact.get("campaign_id") == self.campaign_id
        if self.contract_id:
            return fact.get("contract_id") == self.contract_id
        if self.product_id:
            return fact.get("product_id") == self.product_id
        return True

    def key(self) -> Dict[str, str]:
        return {"product_id": self.product_id, "contract_id": self.contract_id, "campaign_id": self.campaign_id}


def resolve_inputs(facts: List[Dict[str, Any]], scope: Scope, frm: str, to: str, kind: str = "realizado") -> Dict[str, Any]:
    """Consolida os fatos: por métrica e período vence a origem de maior confiança."""
    best: Dict[tuple, Dict[str, Any]] = {}
    conflicts: List[Dict[str, Any]] = []
    for f in facts:
        if f.get("kind", "realizado") != kind or not scope.matches(f):
            continue
        if not _in_period(f.get("period") or "", frm, to):
            continue
        k = (f["metric"], f.get("period") or "")
        cur = best.get(k)
        if not cur:
            best[k] = f
        elif SOURCE_RANK.get(f.get("source"), 0) > SOURCE_RANK.get(cur.get("source"), 0):
            conflicts.append({"metric": f["metric"], "period": k[1], "usado": f.get("source"), "ignorado": cur.get("source")})
            best[k] = f
        elif f.get("source") != cur.get("source"):
            conflicts.append({"metric": f["metric"], "period": k[1], "usado": cur.get("source"), "ignorado": f.get("source")})

    totals: Dict[str, float] = {}
    sources: Dict[str, set] = {}
    periods: Dict[str, set] = {}
    for (metric, period), f in best.items():
        totals[metric] = totals.get(metric, 0.0) + float(f.get("value") or 0)
        sources.setdefault(metric, set()).add(f.get("source") or "manual")
        if period:
            periods.setdefault(metric, set()).add(period)
    return {
        "totals": totals,
        "sources": {k: sorted(v) for k, v in sources.items()},
        "periods": {k: sorted(v) for k, v in periods.items()},
        "conflicts": conflicts,
    }


async def agency_investment(db: AsyncIOMotorDatabase, client_id: str, scope: Scope, frm: str, to: str) -> Dict[str, Any]:
    """Investimento na agência vindo do contrato e dos boletos já cadastrados.
    Rateio: contrato que cobre vários produtos divide o valor entre eles."""
    contracts = await db.cms_client_contracts.find(
        {"client_id": client_id, "is_deleted": {"$ne": True}}, {"_id": 0, "storage_path": 0}
    ).to_list(200)
    if scope.contract_id:
        contracts = [c for c in contracts if c["id"] == scope.contract_id]
    elif scope.product_id:
        contracts = [c for c in contracts if contract_covers(c, scope.product_id)]
    out = {"contratado": 0.0, "faturado": 0.0, "pago": 0.0, "vencido": 0.0, "a_vencer": 0.0,
           "contratos": [], "rateio": 1.0}
    for c in contracts:
        ids = contract_products(c)
        share = 1.0 / len(ids) if (ids and scope.product_id and len(ids) > 1) else 1.0
        months = _months_between(c.get("start_date"), c.get("end_date"))
        in_window = [m for m in months if _in_period(m, frm, to)]
        monthly = _money(c.get("monthly_value"))
        out["contratado"] += monthly * len(in_window) * share
        docs = await db.cms_client_billing.find(
            {"contract_id": c["id"], "kind": "boleto", "is_deleted": {"$ne": True}}, {"_id": 0}
        ).to_list(400)
        today = date.today().isoformat()
        for d in docs:
            ref = (d.get("due_date") or "")[:7] or (d.get("competence") or "")
            if ref and not _in_period(ref[:7], frm, to):
                continue
            val = _money(d.get("amount")) * share
            out["faturado"] += val
            status = d.get("status")
            if status == "Pago":
                out["pago"] += val
            elif d.get("due_date") and d["due_date"][:10] < today:
                out["vencido"] += val
            else:
                out["a_vencer"] += val
        life = contract_life(c)
        out["contratos"].append({
            "id": c["id"], "cycle": c.get("cycle"), "number": c.get("number"), "status": c.get("status"),
            "start_date": c.get("start_date"), "end_date": c.get("end_date"),
            "monthly_value": c.get("monthly_value"), "life": life, "share": share,
            "valor_global": monthly * len(months) * share,
        })
        out["rateio"] = share
    return out


def derive(inputs: Dict[str, float], agency: Dict[str, Any], cfg: Dict[str, Any],
           planned: Dict[str, float]) -> Dict[str, Any]:
    """Indicadores derivados, cada um com a fórmula explícita. Sem denominador, vira lacuna."""
    g = lambda k: float(inputs.get(k) or 0)
    q = lambda a, b: (a / b) if b else None
    metrics: List[Dict[str, Any]] = []
    gaps: List[str] = []

    def add(key, label, value, unit, formula, group, note=""):
        if value is None:
            gaps.append(label)
            return
        metrics.append({"key": key, "label": label, "unit": unit, "formula": formula, "group": group,
                        "note": note, "value": round(value) if unit == "int" else round(value, 2)})

    midia, producao = g("investimento_midia"), g("investimento_producao")
    agencia = agency.get("pago") or agency.get("faturado") or agency.get("contratado") or 0.0
    total = midia + producao + agencia
    leads, lq = g("leads"), g("leads_qualificados")
    visitas, propostas, vendas = g("visitas"), g("propostas"), g("vendas")
    vendas_liq = vendas - g("vendas_canceladas")
    vgv, receita, unidades, margem = g("vgv_bruto"), g("receita"), g("unidades_vendidas"), g("margem")
    prod_midia = midia + producao

    add("investimento_midia", "Investimento em mídia", midia or None, "BRL",
        "soma dos lançamentos de mídia no período", "Investimento")
    add("investimento_agencia", "Investimento na agência", agencia or None, "BRL",
        "boletos do contrato no período; na falta deles, mensalidade × meses de vigência", "Investimento",
        f"rateio do contrato aplicado: {round((agency.get('rateio') or 1) * 100)}%")
    add("investimento_producao", "Produção, eventos e ações", producao or None, "BRL",
        "soma dos lançamentos de produção", "Investimento")
    add("investimento_total", "Investimento total", total or None, "BRL",
        "mídia + produção + contrato da agência", "Investimento")
    add("verba_realizada_pct", "Verba de mídia realizada", q(100 * midia, planned.get("investimento_midia") or 0),
        "%", "investimento realizado ÷ verba planejada", "Investimento")

    add("cpm", "CPM", q(1000 * midia, g("impressoes")) if midia else None, "BRL",
        "investimento ÷ impressões × 1.000", "Aquisição")
    add("cpc", "CPC", q(midia, g("cliques")) if midia else None, "BRL", "investimento ÷ cliques", "Aquisição")
    add("ctr", "CTR", q(100 * g("cliques"), g("impressoes")), "%", "cliques ÷ impressões", "Aquisição")
    add("frequencia", "Frequência", q(g("impressoes"), g("alcance")), "x", "impressões ÷ alcance", "Aquisição")
    add("cpl", "CPL", q(midia, leads) if midia else None, "BRL", "investimento em mídia ÷ leads", "Aquisição")
    add("cpl_qualificado", "Custo por lead qualificado", q(midia, lq) if midia else None, "BRL",
        "investimento em mídia ÷ leads qualificados", "Aquisição")
    add("custo_por_visita", "Custo por visita", q(prod_midia, visitas) if prod_midia else None, "BRL",
        "(mídia + produção) ÷ visitas", "Aquisição")

    add("conv_lead_visita", "Lead → visita", q(100 * visitas, leads), "%", "visitas ÷ leads", "Funil")
    add("conv_visita_proposta", "Visita → proposta", q(100 * propostas, visitas), "%", "propostas ÷ visitas", "Funil")
    add("conv_proposta_venda", "Proposta → venda", q(100 * vendas, propostas), "%", "vendas ÷ propostas", "Funil")
    add("conv_lead_venda", "Lead → venda", q(100 * vendas, leads), "%", "vendas ÷ leads", "Funil")
    add("qualificacao", "Taxa de qualificação", q(100 * lq, leads), "%", "leads qualificados ÷ leads", "Funil")
    if vendas > 0 and g("vendas_canceladas") > 0:
        add("distrato_pct", "Distratos sobre vendas", q(100 * g("vendas_canceladas"), vendas), "%",
            "distratos ÷ vendas brutas", "Funil")

    add("cac_midia", "CAC de mídia", q(midia, vendas_liq) if midia else None, "BRL",
        "investimento em mídia ÷ vendas líquidas", "Retorno")
    add("cac_total", "CAC total de marketing", q(total, vendas_liq) if total else None, "BRL",
        "(mídia + produção + contrato) ÷ vendas líquidas", "Retorno")

    base = receita if receita > 0 else vgv
    base_label = "receita reconhecida" if receita > 0 else "VGV bruto realizado"
    nota = "" if receita > 0 else "sem receita informada, o cálculo usa o VGV realizado"
    add("roas", "ROAS", q(base, midia) if base else None, "x",
        f"{base_label} ÷ investimento em mídia", "Retorno", nota)
    if margem > 0 and total > 0:
        add("roi_operacao", "ROI da operação", q(100 * (margem - total), total), "%",
            "(margem de contribuição − investimento total) ÷ investimento total", "Retorno")
    else:
        add("roi_operacao", "Retorno bruto sobre o investimento", q(base, total) if base else None, "x",
            f"{base_label} ÷ investimento total", "Retorno",
            "sem margem de contribuição não há ROI real: este é o retorno bruto")
    add("retorno_contrato", "Retorno sobre o contrato", q(base, agencia) if base else None, "x",
        f"{base_label} ÷ investimento no contrato no período", "Retorno")
    add("invest_sobre_vgv", "Investimento sobre o VGV", q(100 * total, vgv) if total else None, "%",
        "investimento total ÷ VGV bruto realizado", "Retorno")

    pot, tot_un = _money(cfg.get("vgv_potencial")), _money(cfg.get("unidades_total"))
    add("vgv_realizado", "VGV bruto realizado", vgv or None, "BRL", "soma do VGV das vendas do período", "Imobiliário")
    add("ticket_medio", "Ticket médio", q(vgv, unidades) if vgv else None, "BRL",
        "VGV bruto ÷ unidades vendidas", "Imobiliário")
    add("vgv_realizado_pct", "VGV sobre o potencial", q(100 * vgv, pot) if vgv else None, "%",
        "VGV realizado ÷ VGV potencial do produto", "Imobiliário")
    add("vso", "VSO — vendas sobre oferta", q(100 * unidades, tot_un) if unidades else None, "%",
        "unidades vendidas ÷ unidades ofertadas", "Imobiliário")
    add("invest_por_unidade", "Investimento por unidade", q(total, unidades) if total else None, "BRL",
        "investimento total ÷ unidades vendidas", "Imobiliário")
    if tot_un > 0 and unidades > 0:
        add("estoque_restante", "Unidades em estoque", max(0.0, tot_un - unidades), "int",
            "unidades ofertadas − unidades vendidas", "Imobiliário")

    for mkey, ikey, label in (("meta_leads", "leads", "Meta de leads"),
                              ("meta_vendas", "vendas", "Meta de vendas"),
                              ("meta_vgv", "vgv_bruto", "Meta de VGV")):
        alvo = _money(cfg.get(mkey))
        if alvo > 0:
            add(f"{mkey}_pct", f"{label} atingida", q(100 * g(ikey), alvo), "%",
                f"realizado ÷ {label.lower()}", "Metas")

    return {"metrics": metrics, "gaps": sorted(set(gaps))}


# ============ consolidação para as telas ============
async def _config_for(db: AsyncIOMotorDatabase, client_id: str, scope: Scope) -> Dict[str, Any]:
    """Parâmetros do escopo mais específico disponível, com herança do produto."""
    docs = await db.cms_bi_config.find({"client_id": client_id}, {"_id": 0}).to_list(200)
    values: Dict[str, Any] = {}
    for level in ({"product_id": "", "contract_id": "", "campaign_id": ""},
                  {"product_id": scope.product_id, "contract_id": "", "campaign_id": ""},
                  scope.key()):
        for d in docs:
            if all((d.get(k) or "") == v for k, v in level.items()):
                values.update({k: v for k, v in (d.get("values") or {}).items() if v not in ("", None)})
    return values


async def build_overview(db: AsyncIOMotorDatabase, client_id: str, product_id: str = "", contract_id: str = "",
                         campaign_id: str = "", frm: str = "", to: str = "") -> Dict[str, Any]:
    scope = Scope(product_id, contract_id, campaign_id)
    facts = await db.cms_bi_facts.find({"client_id": client_id, "is_deleted": {"$ne": True}}, {"_id": 0}).to_list(5000)
    real = resolve_inputs(facts, scope, frm, to, "realizado")
    plan = resolve_inputs(facts, scope, frm, to, "planejado")
    cfg = await _config_for(db, client_id, scope)
    agency = await agency_investment(db, client_id, scope, frm, to)

    planned = dict(plan["totals"])
    if not planned.get("investimento_midia") and _money(cfg.get("verba_planejada")):
        planned["investimento_midia"] = _money(cfg.get("verba_planejada"))

    out = derive(real["totals"], agency, cfg, planned)
    label_of = {m["key"]: m for m in INPUTS}
    inputs_view = [{
        "key": k, "label": label_of.get(k, {}).get("label", k), "unit": label_of.get(k, {}).get("unit", "int"),
        "value": v, "sources": [SOURCE_LABEL.get(s, s) for s in real["sources"].get(k, [])],
        "periods": real["periods"].get(k, []),
    } for k, v in sorted(real["totals"].items(), key=lambda kv: kv[0]) if v]

    lives = [c["life"].get("pct") for c in agency["contratos"] if (c.get("life") or {}).get("pct") is not None]
    metas = [m["value"] for m in out["metrics"] if m["group"] == "Metas"]
    verba = next((m["value"] for m in out["metrics"] if m["key"] == "verba_realizada_pct"), None)
    alignment = {
        "contrato_pct": round(sum(lives) / len(lives), 1) if lives else None,
        "investimento_pct": verba,
        "meta_pct": round(sum(metas) / len(metas), 1) if metas else None,
    }

    return {
        **out, "inputs": inputs_view, "agency": agency, "config": cfg, "alignment": alignment,
        "conflicts": real["conflicts"], "planned": planned,
        "scope": {**scope.key(), "frm": frm, "to": to},
        "demo": any("demonstrativ" in (f.get("source_ref") or "") for f in facts),
    }


# ============ importação de planilha ============
# Prévia de importação fica no banco (cms_bi_import_previews, expira em 1 h):
# entre a prévia e a confirmação a requisição pode cair em outra instância.
IMPORT_TTL_SECONDS = 3600


def _norm(s: str) -> str:
    import unicodedata
    s = unicodedata.normalize("NFKD", str(s or "")).encode("ascii", "ignore").decode().lower().strip()
    return " ".join(s.split())


def _guess_metric(column: str) -> str:
    c = _norm(column)
    for key, words in ALIASES.items():
        for w in words:
            if _norm(w) == c:
                return key
    for key, words in ALIASES.items():
        for w in words:
            if _norm(w) in c:
                return key
    return ""


def _is_period_col(column: str, samples: List[Any]) -> bool:
    if any(w in _norm(column) for w in ("mes", "competencia", "periodo", "data", "month")):
        return True
    return bool(samples) and all(str(s)[:4].isdigit() and "-" in str(s)[:8] for s in samples if str(s).strip())


def _period_of(v: Any) -> str:
    s = str(v or "").strip()
    if not s:
        return ""
    try:
        return datetime.fromisoformat(s[:10]).strftime("%Y-%m")
    except ValueError:
        pass
    for fmt in ("%d/%m/%Y", "%m/%Y", "%Y-%m", "%b/%Y"):
        try:
            return datetime.strptime(s[:10], fmt).strftime("%Y-%m")
        except ValueError:
            continue
    return s[:7] if len(s) >= 7 and s[:4].isdigit() else ""


def _read_table(raw: bytes, filename: str) -> pd.DataFrame:
    if filename.lower().endswith(".csv"):
        for sep in (";", ",", "\t"):
            try:
                df = pd.read_csv(io.BytesIO(raw), sep=sep)
                if df.shape[1] > 1:
                    return df
            except Exception:
                continue
        return pd.read_csv(io.BytesIO(raw))
    return pd.read_excel(io.BytesIO(raw))


def register_bi_routes(router: APIRouter, db: AsyncIOMotorDatabase, client_dep):
    def cid_of(user: Dict) -> str:
        cid = user.get("id") or user.get("client_id")
        if not cid:
            raise HTTPException(401, "Sessão de cliente inválida")
        return cid

    @router.get("/bi/catalog")
    async def bi_catalog(user: Dict = Depends(client_dep)):
        return {"inputs": INPUTS, "config_fields": CONFIG_FIELDS, "kinds": list(KINDS),
                "sources": [{"id": k, "label": v, "rank": SOURCE_RANK[k]} for k, v in SOURCE_LABEL.items()]}

    @router.get("/bi/facts")
    async def bi_facts(product_id: str = "", contract_id: str = "", campaign_id: str = "",
                       user: Dict = Depends(client_dep)):
        scope = Scope(product_id, contract_id, campaign_id)
        docs = await db.cms_bi_facts.find(
            {"client_id": cid_of(user), "is_deleted": {"$ne": True}}, {"_id": 0}
        ).sort("created_at", -1).to_list(2000)
        return {"facts": [d for d in docs if scope.matches(d)]}

    @router.post("/bi/facts")
    async def bi_add_fact(payload: Dict[str, Any], user: Dict = Depends(client_dep)):
        metric = payload.get("metric")
        if metric not in INPUT_KEYS:
            raise HTTPException(400, "Indicador desconhecido")
        doc = {
            "id": f"fact_{uuid.uuid4().hex[:12]}", "client_id": cid_of(user), "metric": metric,
            "value": _money(payload.get("value")), "period": (payload.get("period") or "")[:7],
            "kind": payload.get("kind") if payload.get("kind") in KINDS else "realizado",
            "source": payload.get("source") or "manual", "source_ref": payload.get("source_ref") or "",
            "product_id": payload.get("product_id") or "", "contract_id": payload.get("contract_id") or "",
            "campaign_id": payload.get("campaign_id") or "",
            "created_at": datetime.now(timezone.utc).isoformat(),
            "created_by": user.get("email") or "",
        }
        await db.cms_bi_facts.insert_one(dict(doc))
        return doc

    @router.delete("/bi/facts/{fact_id}")
    async def bi_del_fact(fact_id: str, user: Dict = Depends(client_dep)):
        await db.cms_bi_facts.update_one(
            {"id": fact_id, "client_id": cid_of(user)},
            {"$set": {"is_deleted": True, "deleted_at": datetime.now(timezone.utc).isoformat()}},
        )
        return {"ok": True}

    @router.put("/bi/config")
    async def bi_save_config(payload: Dict[str, Any], user: Dict = Depends(client_dep)):
        key = {"client_id": cid_of(user), "product_id": payload.get("product_id") or "",
               "contract_id": payload.get("contract_id") or "", "campaign_id": payload.get("campaign_id") or ""}
        values = {k: v for k, v in (payload.get("values") or {}).items()
                  if k in {f["key"] for f in CONFIG_FIELDS}}
        await db.cms_bi_config.update_one(
            key, {"$set": {**key, "values": values, "updated_at": datetime.now(timezone.utc).isoformat()}},
            upsert=True,
        )
        return {"ok": True, "values": values}

    @router.get("/bi/overview")
    async def bi_overview(product_id: str = "", contract_id: str = "", campaign_id: str = "",
                          frm: str = "", to: str = "", user: Dict = Depends(client_dep)):
        return await build_overview(db, cid_of(user), product_id, contract_id, campaign_id, frm, to)

    @router.post("/bi/import/preview")
    async def bi_import_preview(file: UploadFile = File(...), user: Dict = Depends(client_dep)):
        raw = await file.read()
        try:
            df = _read_table(raw, file.filename or "")
        except Exception:
            raise HTTPException(400, "Não consegui ler a planilha. Envie .xlsx, .xls ou .csv.")
        df = df.dropna(how="all").dropna(axis=1, how="all")
        if df.empty:
            raise HTTPException(400, "A planilha está vazia.")
        token = uuid.uuid4().hex[:16]
        records = json.loads(df.astype(object).where(pd.notna(df), None).to_json(orient="records", date_format="iso"))
        await db.cms_bi_import_previews.insert_one({
            "token": token, "client_id": cid_of(user), "records": records,
            "filename": file.filename, "created_at": datetime.now(timezone.utc)})
        columns = []
        for col in df.columns:
            sample = [str(v) for v in df[col].dropna().head(3).tolist()]
            columns.append({"column": str(col), "sample": sample, "metric": _guess_metric(str(col)),
                            "is_period": _is_period_col(str(col), sample)})
        return {"token": token, "rows": int(len(df)), "columns": columns}

    @router.post("/bi/import/commit")
    async def bi_import_commit(payload: Dict[str, Any], user: Dict = Depends(client_dep)):
        cid = cid_of(user)
        cached = await db.cms_bi_import_previews.find_one({"token": payload.get("token") or ""}, {"_id": 0})
        if cached:
            at = cached["created_at"]
            if at.tzinfo is None:
                at = at.replace(tzinfo=timezone.utc)
            if (datetime.now(timezone.utc) - at).total_seconds() > IMPORT_TTL_SECONDS:
                cached = None
        if not cached or cached["client_id"] != cid:
            raise HTTPException(400, "Importação expirada. Envie a planilha novamente.")
        mapping = {k: v for k, v in (payload.get("mapping") or {}).items() if v in INPUT_KEYS}
        if not mapping:
            raise HTTPException(400, "Indique ao menos uma coluna de indicador.")
        pcol = payload.get("period_column") or ""
        kind = payload.get("kind") if payload.get("kind") in KINDS else "realizado"
        scope_keys = {"product_id": payload.get("product_id") or "", "contract_id": payload.get("contract_id") or "",
                      "campaign_id": payload.get("campaign_id") or ""}
        agg: Dict[tuple, float] = {}
        for row in cached["records"]:
            period = _period_of(row.get(pcol)) if pcol else ""
            for col, metric in mapping.items():
                val = _money(row.get(col))
                if val:
                    agg[(metric, period)] = agg.get((metric, period), 0.0) + val
        if not agg:
            raise HTTPException(400, "Nenhum valor numérico encontrado nas colunas mapeadas.")
        now = datetime.now(timezone.utc).isoformat()
        ref = f"planilha: {cached['filename']}"
        for (metric, period), value in agg.items():
            # a mesma planilha reimportada substitui o próprio lançamento, não duplica
            await db.cms_bi_facts.update_one(
                {"client_id": cid, "metric": metric, "period": period, "kind": kind,
                 "source": "planilha", "source_ref": ref, **scope_keys},
                {"$set": {"id": f"fact_{uuid.uuid4().hex[:12]}", "client_id": cid, "metric": metric, "period": period,
                          "kind": kind, "source": "planilha", "source_ref": ref, **scope_keys,
                          "value": value, "created_at": now, "created_by": user.get("email") or "",
                          "is_deleted": False}},
                upsert=True,
            )
        await db.cms_bi_import_previews.delete_one({"token": payload["token"]})
        return {"facts": len(agg)}


def register_bi_admin_routes(admin_router: APIRouter, db: AsyncIOMotorDatabase, admin_dep):
    @admin_router.get("/bi/overview")
    async def admin_overview(client_id: str, product_id: str = "", contract_id: str = "", campaign_id: str = "",
                             frm: str = "", to: str = "", user: Dict = Depends(admin_dep)):
        return await build_overview(db, client_id, product_id, contract_id, campaign_id, frm, to)

    @admin_router.get("/bi/facts")
    async def admin_facts(client_id: str, user: Dict = Depends(admin_dep)):
        docs = await db.cms_bi_facts.find(
            {"client_id": client_id, "is_deleted": {"$ne": True}}, {"_id": 0}
        ).sort("created_at", -1).to_list(2000)
        return {"facts": docs}

    @admin_router.post("/bi/facts")
    async def admin_add_fact(payload: Dict[str, Any], user: Dict = Depends(admin_dep)):
        if payload.get("metric") not in INPUT_KEYS or not payload.get("client_id"):
            raise HTTPException(400, "Cliente e indicador são obrigatórios")
        doc = {
            "id": f"fact_{uuid.uuid4().hex[:12]}", "client_id": payload["client_id"], "metric": payload["metric"],
            "value": _money(payload.get("value")), "period": (payload.get("period") or "")[:7],
            "kind": payload.get("kind") if payload.get("kind") in KINDS else "realizado",
            "source": payload.get("source") or "manual", "source_ref": payload.get("source_ref") or "",
            "product_id": payload.get("product_id") or "", "contract_id": payload.get("contract_id") or "",
            "campaign_id": payload.get("campaign_id") or "",
            "created_at": datetime.now(timezone.utc).isoformat(), "created_by": user.get("email") or "places",
        }
        await db.cms_bi_facts.insert_one(dict(doc))
        return doc

    @admin_router.delete("/bi/facts/{fact_id}")
    async def admin_del_fact(fact_id: str, user: Dict = Depends(admin_dep)):
        await db.cms_bi_facts.update_one(
            {"id": fact_id}, {"$set": {"is_deleted": True, "deleted_at": datetime.now(timezone.utc).isoformat()}}
        )
        return {"ok": True}
