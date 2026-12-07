"""
Inteligência Places — ingestão de planilhas → dashboard adaptativo → insights de IA.

Fluxo:
  1. Upload (drag-and-drop) de .xlsx/.xls/.csv → guardado no Object Storage
     (re-download do original garantido) e as linhas normalizadas vão para
     `ci_rows`.
  2. O "pool de fontes" (`ci_sources`) diz quais arquivos alimentam o módulo
     agora. Ligar/desligar/remover recalcula tudo na hora.
  3. O dashboard é MONTADO A PARTIR DOS DADOS: cada coluna é perfilada
     (numérica / categórica / data / texto) e vira KPI, série temporal,
     distribuição ou ranking. Nada é fixo.
  4. Insights + dicas acionáveis via GPT-6 Luna, com cache por fingerprint
     (muda a fonte → muda o fingerprint → recalcula).

Módulos: compradores · sustentacao · leads · visitas · pesquisas (+ geral)
"""
from __future__ import annotations

import hashlib
import io
import json
import logging
import os
import re
import unicodedata
import uuid
from datetime import datetime, timezone
from typing import Any, Dict, List, Optional

import numpy as np
import pandas as pd
from fastapi import APIRouter, Depends, File, Form, HTTPException, Query, Response, UploadFile
from motor.motor_asyncio import AsyncIOMotorDatabase

logger = logging.getLogger(__name__)

MODULES = {
    "compradores": "Compradores",
    "sustentacao": "Sustentação",
    "leads": "Leads",
    "visitas": "Visitas",
    "pesquisas": "Pesquisas externas",
}

MAX_UPLOAD_BYTES = 25 * 1024 * 1024
MAX_ROWS_PER_SOURCE = 50_000

# ---------------------------------------------------------------- normalização
def _slug(text: Any) -> str:
    s = unicodedata.normalize("NFKD", str(text or "")).encode("ascii", "ignore").decode()
    s = re.sub(r"[^a-zA-Z0-9]+", "_", s).strip("_").lower()
    return s


# Sinônimos aceitos por coluna canônica. A leitura tolera variação de nome,
# acento, maiúscula e separador — "Valor da Venda", "valor_venda" e "VALOR
# VENDA" caem todos em `valor`.
SYNONYMS: Dict[str, List[str]] = {
    "nome": ["nome", "nome_completo", "cliente", "comprador", "lead", "contato", "nome_do_cliente", "razao_social", "cliente_nome"],
    "email": ["email", "e_mail", "mail", "email_do_cliente"],
    "telefone": ["telefone", "celular", "whatsapp", "fone", "tel", "contato_telefone"],
    "documento": ["cpf", "cnpj", "cpf_cnpj", "documento", "doc"],
    "data": ["data", "data_venda", "data_compra", "data_visita", "data_lead", "data_cadastro", "criado_em", "created_at", "data_contato", "data_resposta", "data_da_venda", "data_do_contrato"],
    "empreendimento": ["empreendimento", "produto", "projeto", "obra", "imovel", "residencial", "torre"],
    "valor": ["valor", "valor_venda", "valor_compra", "valor_unidade", "preco", "vgv", "ticket", "valor_contrato", "valor_total", "valor_da_venda"],
    "renda": ["renda", "renda_familiar", "renda_mensal", "faixa_de_renda", "faixa_renda", "salario", "salarios", "remuneracao"],
    "idade": ["idade", "anos"],
    "nascimento": ["data_nascimento", "nascimento", "dt_nascimento", "data_de_nascimento", "dt_nasc"],
    "genero": ["genero", "sexo"],
    "estado_civil": ["estado_civil", "civil", "descestciv", "desc_est_civ", "est_civil"],
    "profissao": ["profissao", "ocupacao", "cargo", "atividade"],
    "cidade": ["cidade", "municipio", "localidade"],
    "estado": ["estado", "uf", "unidade_federativa"],
    "bairro": ["bairro", "regiao", "zona", "setor"],
    "endereco": ["endereco", "logradouro", "rua"],
    "cep": ["cep", "codigo_postal"],
    "origem": ["origem", "canal", "fonte", "midia", "source", "utm_source", "como_conheceu", "canal_de_origem"],
    "campanha": ["campanha", "campaign", "utm_campaign", "anuncio"],
    "status": ["status", "situacao", "etapa", "estagio", "fase"],
    "corretor": ["corretor", "vendedor", "consultor", "responsavel", "atendente"],
    "tipologia": ["tipologia", "tipo", "planta", "metragem", "dormitorios", "quartos", "area"],
    "forma_pagamento": ["forma_pagamento", "pagamento", "modalidade", "financiamento", "condicao_pagamento"],
    "investimento": ["investimento", "custo", "verba", "gasto", "spend", "valor_investido", "cpl"],
    "convertido": ["convertido", "converteu", "comprou", "venda", "fechou", "ganho"],
    "motivo": ["motivo", "motivo_nao_compra", "motivo_desistencia", "objecao", "razao", "motivo_perda"],
    "nota": ["nota", "score", "avaliacao", "nps", "pontuacao"],
    "comentario": ["comentario", "observacao", "feedback", "obs", "descricao", "resposta"],
    "chamado": ["chamado", "ticket", "protocolo", "ocorrencia", "demanda", "solicitacao"],
    "categoria": ["categoria", "tipo_chamado", "assunto", "classificacao", "segmento"],
    "tempo_resposta": ["tempo_resposta", "sla", "tempo_atendimento", "horas", "tempo_medio"],
}

_SYN_INDEX = {syn: canon for canon, syns in SYNONYMS.items() for syn in syns}


def canonical_name(raw: str) -> Optional[str]:
    key = _slug(raw)
    if not key:
        return None
    if key in _SYN_INDEX:
        return _SYN_INDEX[key]
    # Fuzzy: sinônimos longos primeiro, senão "DATA DE NASCIMENTO" cairia em
    # "data" em vez de "nascimento". Sinônimos curtos (<4) só por match exato.
    for syn in sorted(_SYN_INDEX, key=len, reverse=True):
        if len(syn) < 4:
            continue
        if key.startswith(syn) or key.endswith(syn) or f"_{syn}_" in f"_{key}_":
            return _SYN_INDEX[syn]
    return None


# Colunas recomendadas por módulo — vira o "Guia de colunas" na interface e o
# template .csv para download.
RECOMMENDED: Dict[str, List[Dict[str, str]]] = {
    "compradores": [
        {"col": "Nome", "why": "Identifica o comprador e permite deduplicar registros."},
        {"col": "Data da Compra", "why": "Monta a série temporal de vendas e a sazonalidade."},
        {"col": "Empreendimento", "why": "Compara performance entre produtos."},
        {"col": "Valor da Venda", "why": "Ticket médio, VGV e distribuição de faixa de preço."},
        {"col": "Tipologia", "why": "Mostra qual planta vende mais e com qual ticket."},
        {"col": "Forma de Pagamento", "why": "Revela dependência de financiamento e perfil de crédito."},
        {"col": "Idade", "why": "Perfil etário — base para segmentação de mídia."},
        {"col": "Renda Familiar", "why": "Faixa de renda real do comprador vs público-alvo da campanha."},
        {"col": "Estado Civil", "why": "Define o recorte de criativos e canais."},
        {"col": "Profissão", "why": "Clusters profissionais recorrentes = novos públicos."},
        {"col": "Cidade / Bairro", "why": "Mapa de origem do comprador e raio de captação."},
        {"col": "Origem / Como conheceu", "why": "Atribui a venda ao canal de marketing."},
        {"col": "Corretor", "why": "Performance por time de vendas."},
    ],
    "sustentacao": [
        {"col": "Protocolo / Chamado", "why": "Volume real de atendimentos."},
        {"col": "Data", "why": "Curva de chamados por período."},
        {"col": "Categoria / Assunto", "why": "Concentra os temas que mais geram demanda."},
        {"col": "Empreendimento", "why": "Isola problemas por produto/obra."},
        {"col": "Status", "why": "Backlog aberto vs resolvido."},
        {"col": "Tempo de Resposta (h)", "why": "SLA médio e gargalos de atendimento."},
        {"col": "Nota de Satisfação", "why": "Correlaciona SLA com satisfação."},
        {"col": "Comentário", "why": "Alimenta a análise qualitativa da IA."},
    ],
    "leads": [
        {"col": "Nome", "why": "Identificação e deduplicação."},
        {"col": "E-mail / Telefone", "why": "Mede a qualidade do preenchimento do formulário."},
        {"col": "Data", "why": "Volume de leads por dia/mês."},
        {"col": "Origem / Canal", "why": "Meta, Google, orgânico, indicação — base do CPL."},
        {"col": "Campanha", "why": "Performance por campanha e criativo."},
        {"col": "Empreendimento", "why": "Demanda por produto."},
        {"col": "Status", "why": "Qualificação: novo, contatado, qualificado, descartado."},
        {"col": "Investimento / Custo", "why": "Calcula CPL e CAC reais."},
        {"col": "Convertido (sim/não)", "why": "Fecha o funil lead → venda."},
    ],
    "visitas": [
        {"col": "Data da Visita", "why": "Fluxo de visitas no stand por período."},
        {"col": "Empreendimento", "why": "Qual stand recebe mais gente."},
        {"col": "Origem", "why": "Canal que gera visita, não só lead."},
        {"col": "Corretor", "why": "Taxa de conversão por corretor."},
        {"col": "Convertido (sim/não)", "why": "Conversão visita → venda."},
        {"col": "Nota / Avaliação", "why": "Qualidade percebida do atendimento."},
        {"col": "Motivo de não compra", "why": "Principal objeção levantada na visita."},
    ],
    "pesquisas": [
        {"col": "Data", "why": "Quando a pesquisa foi respondida."},
        {"col": "Empreendimento", "why": "Separa percepção por produto."},
        {"col": "Motivo de não compra", "why": "O dado mais valioso: por que não fechou."},
        {"col": "Nota", "why": "Satisfação/NPS de quem visitou."},
        {"col": "Comentário", "why": "Texto livre que a IA resume em padrões."},
        {"col": "Concorrente escolhido", "why": "Para onde o cliente foi, e por quê."},
        {"col": "Faixa de Renda", "why": "Cruza objeção de preço com poder de compra."},
    ],
}


# ---------------------------------------------------------------- parsing
def _detect_header(raw_df: pd.DataFrame) -> int:
    """Acha a linha que é de fato o cabeçalho.

    Planilhas reais de CRM vêm com título ("CRM - BANANA MENINA"), linha em
    branco e só então os nomes das colunas. Sem isso o leitor cairia em
    'Unnamed: 0'. Pontua as 12 primeiras linhas por: nº de células de texto
    curto preenchidas + bônus quando a linha seguinte tem conteúdo.
    """
    best, best_score = 0, -1.0
    limit = min(12, len(raw_df))
    for i in range(limit):
        row = raw_df.iloc[i]
        cells = [str(v).strip() for v in row.tolist() if v is not None and str(v).strip() and str(v).strip().lower() != "nan"]
        if len(cells) < 2:
            continue
        texty = sum(1 for c in cells if not re.fullmatch(r"[-+]?[\d.,]+", c) and len(c) <= 40)
        uniq = len(set(c.lower() for c in cells))
        nxt = raw_df.iloc[i + 1] if i + 1 < len(raw_df) else None
        next_filled = int(nxt.notna().sum()) if nxt is not None else 0
        score = texty * 1.0 + uniq * 0.5 + min(next_filled, 20) * 0.3 - i * 0.6
        if score > best_score:
            best, best_score = i, score
    return best


def parse_table(filename: str, raw: bytes) -> pd.DataFrame:
    name = (filename or "").lower()
    if name.endswith(".csv") or name.endswith(".txt"):
        last_err = None
        for sep in (None, ";", ",", "\t"):
            try:
                probe = pd.read_csv(io.BytesIO(raw), sep=sep, engine="python", header=None,
                                    encoding_errors="replace", nrows=15)
                hdr = _detect_header(probe)
                df = pd.read_csv(io.BytesIO(raw), sep=sep, engine="python", header=hdr, encoding_errors="replace")
                if df.shape[1] > 1 or sep is None:
                    return _tidy(df)
            except Exception as e:
                last_err = e
                continue
        raise HTTPException(400, f"Não consegui ler este CSV ({last_err}). Verifique o separador e o cabeçalho.")
    try:
        probe = pd.read_excel(io.BytesIO(raw), header=None, nrows=15)
        hdr = _detect_header(probe)
        return _tidy(pd.read_excel(io.BytesIO(raw), header=hdr))
    except HTTPException:
        raise
    except Exception as e:
        raise HTTPException(400, f"Não consegui ler esta planilha: {e}")


def _tidy(df: pd.DataFrame) -> pd.DataFrame:
    """Remove colunas/linhas totalmente vazias e colunas sem nome real."""
    df = df.dropna(axis=1, how="all").dropna(axis=0, how="all")
    keep = [c for c in df.columns if not (str(c).startswith("Unnamed:") and df[c].notna().sum() == 0)]
    df = df[keep]
    df.columns = [f"coluna_{i + 1}" if str(c).startswith("Unnamed:") else c for i, c in enumerate(df.columns)]
    # Coluna de numeração sequencial (1,2,3...) sem nome é ruído puro.
    for c in list(df.columns):
        if not str(c).startswith("coluna_"):
            continue
        nums = pd.to_numeric(df[c], errors="coerce").dropna()
        if len(nums) > 5 and nums.is_monotonic_increasing and float(nums.diff().dropna().eq(1).mean()) > 0.9:
            df = df.drop(columns=[c])
    return df


def _clean_value(v: Any) -> Any:
    if v is None or (isinstance(v, float) and (np.isnan(v) or np.isinf(v))):
        return None
    if isinstance(v, (np.integer,)):
        return int(v)
    if isinstance(v, (np.floating,)):
        return float(v)
    if isinstance(v, (pd.Timestamp, datetime)):
        return v.isoformat()
    if isinstance(v, (np.bool_, bool)):
        return bool(v)
    s = str(v).strip()
    return s or None


def dataframe_to_rows(df: pd.DataFrame) -> tuple[List[Dict[str, Any]], List[Dict[str, str]]]:
    """Normaliza cabeçalhos e devolve (linhas, mapa_de_colunas)."""
    cols: List[Dict[str, str]] = []
    rename: Dict[str, str] = {}
    seen: set = set()
    for c in df.columns:
        key = _slug(c) or f"col_{len(cols)}"
        base = key
        n = 2
        while key in seen:
            key = f"{base}_{n}"
            n += 1
        seen.add(key)
        rename[c] = key
        cols.append({"key": key, "label": str(c).strip(), "canonical": canonical_name(c) or ""})
    df = df.rename(columns=rename)
    df = df.head(MAX_ROWS_PER_SOURCE)
    rows = [{k: _clean_value(v) for k, v in rec.items()} for rec in df.to_dict(orient="records")]
    rows = [r for r in rows if any(v is not None for v in r.values())]
    return rows, cols


# ---------------------------------------------------------------- perfil/dashboard
BR_MONTHS = ["jan", "fev", "mar", "abr", "mai", "jun", "jul", "ago", "set", "out", "nov", "dez"]


def _to_number(series: pd.Series) -> pd.Series:
    """Converte '1.250.000,50' e 'R$ 320 mil' para número quando possível."""
    if pd.api.types.is_numeric_dtype(series):
        return pd.to_numeric(series, errors="coerce")
    s = series.astype(str).str.replace(r"[R$\s]", "", regex=True)
    has_comma_decimal = s.str.contains(r",\d{1,2}$", regex=True, na=False).mean() > 0.3
    if has_comma_decimal:
        s = s.str.replace(".", "", regex=False).str.replace(",", ".", regex=False)
    else:
        s = s.str.replace(",", "", regex=False)
    return pd.to_numeric(s, errors="coerce")


def _profile_column(df: pd.DataFrame, key: str, label: str, canonical: str) -> Dict[str, Any]:
    col = df[key].dropna()
    if col.empty:
        return {"key": key, "label": label, "canonical": canonical, "kind": "empty", "filled": 0}
    filled = round(100 * len(col) / max(1, len(df)))
    nunique = int(col.nunique())

    nums = _to_number(col)
    numeric_ratio = float(nums.notna().mean())
    if numeric_ratio > 0.75 and nunique > 4:
        return {
            "key": key, "label": label, "canonical": canonical, "kind": "numeric", "filled": filled,
            "sum": float(nums.sum()), "mean": float(nums.mean()), "median": float(nums.median()),
            "min": float(nums.min()), "max": float(nums.max()), "count": int(nums.notna().sum()),
        }

    dates = pd.to_datetime(col, errors="coerce", dayfirst=True, format="mixed")
    if float(dates.notna().mean()) > 0.7:
        return {"key": key, "label": label, "canonical": canonical, "kind": "date", "filled": filled,
                "min": str(dates.min().date()), "max": str(dates.max().date()), "count": int(dates.notna().sum())}

    if nunique <= max(25, len(df) * 0.4):
        return {"key": key, "label": label, "canonical": canonical, "kind": "category", "filled": filled,
                "unique": nunique}
    return {"key": key, "label": label, "canonical": canonical, "kind": "text", "filled": filled, "unique": nunique}


def _dist(df: pd.DataFrame, key: str, limit: int = 12) -> List[Dict[str, Any]]:
    vc = df[key].dropna().astype(str).str.strip().value_counts()
    top = vc.head(limit)
    out = [{"name": str(k)[:40], "value": int(v)} for k, v in top.items()]
    rest = int(vc.iloc[limit:].sum()) if len(vc) > limit else 0
    if rest:
        out.append({"name": "Outros", "value": rest})
    return out


def _timeseries(df: pd.DataFrame, date_key: str, value_key: Optional[str] = None) -> List[Dict[str, Any]]:
    dates = pd.to_datetime(df[date_key], errors="coerce", dayfirst=True, format="mixed")
    tmp = pd.DataFrame({"d": dates})
    if value_key:
        tmp["v"] = _to_number(df[value_key])
    tmp = tmp.dropna(subset=["d"])
    if tmp.empty:
        return []
    grp = tmp.groupby(tmp["d"].dt.to_period("M"))
    agg = grp["v"].sum() if value_key else grp.size()
    out = []
    for period, val in agg.items():
        out.append({"name": f"{BR_MONTHS[period.month - 1]}/{str(period.year)[2:]}", "value": float(val) if value_key else int(val)})
    return out[-24:]


TRUE_WORDS = {"sim", "s", "true", "1", "yes", "y", "ganho", "ganha", "convertido", "comprou", "fechado", "fechou", "venda", "vendido"}


def _truthy_count(series: pd.Series) -> int:
    return int(series.dropna().astype(str).str.strip().str.lower().isin(TRUE_WORDS).sum())


def build_dashboard(df: pd.DataFrame, columns: List[Dict[str, str]], module: str) -> Dict[str, Any]:
    """Monta KPIs + gráficos a partir do que EXISTE nos dados (nada fixo)."""
    profiles = [_profile_column(df, c["key"], c["label"], c.get("canonical", "")) for c in columns if c["key"] in df.columns]
    by_canon = {p["canonical"]: p for p in profiles if p.get("canonical")}
    kpis: List[Dict[str, Any]] = [{"label": "Registros analisados", "value": int(len(df)), "format": "int", "icon": "database", "tone": "orange"}]
    charts: List[Dict[str, Any]] = []

    # --- KPIs canônicos (só aparecem se a coluna existir) ---
    valor = by_canon.get("valor")
    if valor and valor["kind"] == "numeric":
        kpis.append({"label": "Volume total", "value": valor["sum"], "format": "currency", "icon": "banknote", "tone": "yellow"})
        kpis.append({"label": "Ticket médio", "value": valor["mean"], "format": "currency", "icon": "trending-up", "tone": "emerald"})
    for canon, label, fmt, icon in (
        ("idade", "Idade média", "decimal", "user"),
        ("renda", "Renda média", "currency", "wallet"),
        ("nota", "Nota média", "decimal", "star"),
        ("tempo_resposta", "Tempo médio de resposta", "decimal", "clock"),
        ("investimento", "Investimento total", "currency", "megaphone"),
    ):
        p = by_canon.get(canon)
        if p and p["kind"] == "numeric":
            value = p["sum"] if canon == "investimento" else p["mean"]
            kpis.append({"label": label, "value": value, "format": fmt, "icon": icon, "tone": "cyan"})

    conv = by_canon.get("convertido")
    conversions = _truthy_count(df[conv["key"]]) if conv and conv["key"] in df.columns else 0
    if conv:
        rate = round(100 * conversions / max(1, len(df)), 1)
        kpis.append({"label": "Conversões", "value": conversions, "format": "int", "icon": "target", "tone": "emerald"})
        kpis.append({"label": "Taxa de conversão", "value": rate, "format": "percent", "icon": "percent", "tone": "orange"})

    inv = by_canon.get("investimento")
    if inv and inv["kind"] == "numeric" and len(df):
        kpis.append({"label": "Custo por registro", "value": inv["sum"] / max(1, len(df)), "format": "currency", "icon": "calculator", "tone": "rose"})

    # --- Gráficos derivados do perfil das colunas ---
    # Data de nascimento/CEP/documento não servem de linha do tempo nem de histograma.
    NOISE = {"nascimento", "cep", "documento", "telefone"}
    # Identificadores nunca viram gráfico de distribuição (cada linha é única).
    IDENTIFIERS = {"nome", "email", "telefone", "documento", "endereco", "cep", "comentario", "chamado"}
    date_p = by_canon.get("data") or next((p for p in profiles if p["kind"] == "date" and p.get("canonical") not in NOISE), None)
    if date_p:
        charts.append({
            "id": f"ts_{date_p['key']}", "type": "area", "title": f"Evolução por mês · {date_p['label']}",
            "subtitle": "Volume de registros por mês", "data": _timeseries(df, date_p["key"]),
            "valueFormat": "int",
        })
        if valor and valor["kind"] == "numeric":
            charts.append({
                "id": f"ts_val_{valor['key']}", "type": "area", "title": f"{valor['label']} por mês",
                "subtitle": "Soma do valor por período", "data": _timeseries(df, date_p["key"], valor["key"]),
                "valueFormat": "currency",
            })

    for p in profiles:
        if p["kind"] != "category" or p.get("unique", 0) < 2:
            continue
        if p.get("canonical") in IDENTIFIERS:
            continue
        data = _dist(df, p["key"])
        if not data:
            continue
        chart_type = "pie" if p.get("unique", 0) <= 6 else "bar"
        charts.append({
            "id": f"dist_{p['key']}", "type": chart_type, "title": p["label"],
            "subtitle": f"Distribuição · {p['unique']} valores distintos · {p['filled']}% preenchido",
            "data": data, "valueFormat": "int", "canonical": p.get("canonical", ""),
        })
        # Cruzamento valor × categoria (ticket médio por segmento)
        if valor and valor["kind"] == "numeric" and p.get("unique", 0) <= 12:
            nums = _to_number(df[valor["key"]])
            grouped = pd.DataFrame({"k": df[p["key"]].astype(str).str.strip(), "v": nums}).dropna()
            if not grouped.empty:
                agg = grouped.groupby("k")["v"].mean().sort_values(ascending=False).head(10)
                charts.append({
                    "id": f"avg_{p['key']}", "type": "bar", "title": f"Ticket médio por {p['label']}",
                    "subtitle": "Média do valor em cada segmento",
                    "data": [{"name": str(k)[:40], "value": float(v)} for k, v in agg.items()],
                    "valueFormat": "currency",
                })

    idade_p = by_canon.get("idade")
    if idade_p and idade_p["kind"] == "numeric":
        ages = _to_number(df[idade_p["key"]]).dropna()
        bands = [(0, 25, "até 25"), (26, 35, "26–35"), (36, 45, "36–45"), (46, 55, "46–55"), (56, 65, "56–65"), (66, 200, "66+")]
        data = [{"name": lbl, "value": int(((ages >= lo) & (ages <= hi)).sum())} for lo, hi, lbl in bands]
        charts.append({
            "id": "faixa_etaria", "type": "bar", "title": "Faixa etária",
            "subtitle": "Quantos compradores em cada faixa de idade",
            "data": [d for d in data if d["value"]], "valueFormat": "int",
        })

    for p in profiles:
        if p.get("canonical") == "idade":
            continue
        if p["kind"] == "numeric" and p.get("canonical") not in NOISE and p.get("canonical") != "valor":
            series = _to_number(df[p["key"]]).dropna()
            if len(series) < 5 or series.nunique() < 4:
                continue
            try:
                binned = pd.cut(series, bins=min(8, series.nunique()))
            except Exception:
                continue
            counts = binned.value_counts().sort_index()
            charts.append({
                "id": f"hist_{p['key']}", "type": "bar", "title": f"Faixas de {p['label']}",
                "subtitle": "Quantos registros em cada faixa",
                "data": [{"name": f"{int(iv.left)}–{int(iv.right)}", "value": int(v)} for iv, v in counts.items()],
                "valueFormat": "int",
            })

    missing = []
    present_labels = {_slug(c["label"]) for c in columns} | {p.get("canonical") for p in profiles}
    for rec in RECOMMENDED.get(module, []):
        canon = canonical_name(rec["col"])
        if canon and canon in by_canon:
            continue
        if _slug(rec["col"]) in present_labels:
            continue
        missing.append(rec)

    return {
        "kpis": kpis,
        "charts": charts,
        "profiles": profiles,
        "detected_columns": [{"key": p["key"], "label": p["label"], "kind": p["kind"], "canonical": p.get("canonical", ""), "filled": p.get("filled", 0)} for p in profiles],
        "missing_recommended": missing,
        "rows": int(len(df)),
        "conversions": conversions,
    }


# ---------------------------------------------------------------- IA
INSIGHT_SYSTEM = (
    "Você é o analista sênior de inteligência de mercado imobiliário da Places, agência com 38 anos "
    "de marketing imobiliário. Recebe o resumo estatístico REAL de planilhas do cliente e devolve "
    "insights executivos e dicas acionáveis. Regras: (1) use SOMENTE os números fornecidos, nunca invente "
    "dados; (2) cite números concretos no texto; (3) cada insight tem uma dica tática executável em até "
    "7 dias pela equipe comercial ou pela agência; (4) português do Brasil, tom direto, sem jargão vazio; "
    "(5) responda APENAS com JSON válido."
)

INSIGHT_SCHEMA = """Responda com este JSON exato:
{
  "headline": "frase única que resume o estado geral dos dados",
  "insights": [
    {
      "title": "titulo curto e incisivo",
      "severity": "oportunidade | atencao | critico | tendencia",
      "confidence": 0-100,
      "metric": "o número principal que sustenta o insight (ex: 'Ticket médio R$ 487 mil')",
      "body": "2 a 4 frases explicando o padrão encontrado, com números",
      "tip": "ação concreta para os próximos 7 dias"
    }
  ],
  "experiments": [
    {"title": "nome do teste de marketing", "hypothesis": "o que se espera provar", "how": "como executar em 1 a 2 semanas"}
  ],
  "data_gaps": ["informações que faltam na planilha e aumentariam a precisão"]
}
Gere entre 4 e 7 insights e entre 2 e 4 testes de marketing."""


async def generate_insights(db: AsyncIOMotorDatabase, client_id: str, module: str, summary: Dict[str, Any], fingerprint: str, force: bool = False) -> Dict[str, Any]:
    cached = await db.ci_insights.find_one({"client_id": client_id, "module": module, "fingerprint": fingerprint}, {"_id": 0})
    if cached and not force:
        return cached

    key = os.environ.get("EMERGENT_LLM_KEY")
    if not key:
        raise HTTPException(503, "Motor de IA indisponível (chave não configurada).")

    from emergentintegrations.llm.chat import LlmChat, UserMessage

    chat = LlmChat(
        api_key=key,
        session_id=f"intel-{client_id}-{module}-{fingerprint[:8]}",
        system_message=INSIGHT_SYSTEM,
    ).with_model("openai", "gpt-6-luna")

    prompt = (
        f"MÓDULO: {MODULES.get(module, module)}\n"
        f"RESUMO ESTATÍSTICO DAS PLANILHAS ATIVAS:\n{json.dumps(summary, ensure_ascii=False, default=str)[:14000]}\n\n"
        f"{INSIGHT_SCHEMA}"
    )
    raw = await chat.send_message(UserMessage(text=prompt))
    text = (raw or "").strip()
    match = re.search(r"\{.*\}", text, re.S)
    if not match:
        raise HTTPException(502, "A IA não retornou um resultado interpretável. Tente novamente.")
    try:
        parsed = json.loads(match.group(0))
    except Exception:
        raise HTTPException(502, "A IA retornou um JSON inválido. Tente novamente.")

    doc = {
        "id": str(uuid.uuid4()),
        "client_id": client_id,
        "module": module,
        "fingerprint": fingerprint,
        "headline": parsed.get("headline", ""),
        "insights": parsed.get("insights", [])[:8],
        "experiments": parsed.get("experiments", [])[:5],
        "data_gaps": parsed.get("data_gaps", [])[:8],
        "created_at": datetime.now(timezone.utc).isoformat(),
        "model": "gpt-6-luna",
    }
    await db.ci_insights.delete_many({"client_id": client_id, "module": module, "fingerprint": fingerprint})
    await db.ci_insights.insert_one(dict(doc))
    doc.pop("_id", None)
    return doc


# ---------------------------------------------------------------- helpers de dados
async def _active_sources(db: AsyncIOMotorDatabase, client_id: str, module: str) -> List[Dict[str, Any]]:
    return await db.ci_sources.find(
        {"client_id": client_id, "module": module, "is_deleted": {"$ne": True}, "active": True}, {"_id": 0}
    ).sort("created_at", 1).to_list(100)


async def _load_df(db: AsyncIOMotorDatabase, client_id: str, module: str) -> tuple[pd.DataFrame, List[Dict[str, str]], List[Dict[str, Any]]]:
    sources = await _active_sources(db, client_id, module)
    if not sources:
        return pd.DataFrame(), [], []
    ids = [s["id"] for s in sources]
    rows = await db.ci_rows.find({"source_id": {"$in": ids}}, {"_id": 0, "data": 1}).to_list(MAX_ROWS_PER_SOURCE * 4)
    df = pd.DataFrame([r["data"] for r in rows])
    cols: List[Dict[str, str]] = []
    seen = set()
    for s in sources:
        for c in s.get("columns", []):
            if c["key"] not in seen and c["key"] in df.columns:
                seen.add(c["key"])
                cols.append(c)
    return df, cols, sources


def _fingerprint(sources: List[Dict[str, Any]], rows: int) -> str:
    base = "|".join(sorted(f"{s['id']}:{s.get('rows', 0)}" for s in sources)) + f"#{rows}"
    return hashlib.sha256(base.encode()).hexdigest()


def _summary_for_ai(dash: Dict[str, Any], sources: List[Dict[str, Any]], module: str) -> Dict[str, Any]:
    return {
        "modulo": MODULES.get(module, module),
        "arquivos_ativos": [{"nome": s["filename"], "linhas": s.get("rows", 0)} for s in sources],
        "total_registros": dash.get("rows", 0),
        "colunas_detectadas": dash.get("detected_columns", []),
        "kpis": dash.get("kpis", []),
        "distribuicoes": [
            {"titulo": c["title"], "dados": c["data"][:12]}
            for c in dash.get("charts", []) if c["type"] in ("pie", "bar")
        ][:12],
        "series_temporais": [
            {"titulo": c["title"], "dados": c["data"][-18:]}
            for c in dash.get("charts", []) if c["type"] == "area"
        ][:4],
        "colunas_ausentes_recomendadas": [m["col"] for m in dash.get("missing_recommended", [])],
    }


# ---------------------------------------------------------------- rotas
def register_intel_routes(router: APIRouter, db: AsyncIOMotorDatabase, client_dep, put_object, get_object):
    """Monta /api/client/intel/* no router da área do cliente."""

    def _cid(user: Dict) -> str:
        # Isolamento por cliente: todo documento de inteligência é gravado e
        # lido com este id. Sem id, nada é lido/escrito (evita qualquer
        # possibilidade de dados de clientes diferentes caírem no mesmo pool).
        cid = user.get("id") or user.get("client_id")
        if not cid:
            raise HTTPException(401, "Sessão de cliente inválida")
        return cid

    @router.get("/intel/guide/{module}")
    async def intel_guide(module: str, user: Dict = Depends(client_dep)):
        if module not in RECOMMENDED:
            raise HTTPException(404, "Módulo inválido")
        return {"module": module, "label": MODULES[module], "recommended": RECOMMENDED[module]}

    @router.get("/intel/template/{module}.csv")
    async def intel_template(module: str, user: Dict = Depends(client_dep)):
        if module not in RECOMMENDED:
            raise HTTPException(404, "Módulo inválido")
        header = [r["col"] for r in RECOMMENDED[module]]
        csv = ";".join(header) + "\n" + ";".join("" for _ in header) + "\n"
        return Response(content=csv, media_type="text/csv",
                        headers={"Content-Disposition": f"attachment; filename=modelo-{module}-places.csv"})

    @router.post("/intel/{module}/upload")
    async def intel_upload(module: str, file: UploadFile = File(...), user: Dict = Depends(client_dep)):
        if module not in MODULES:
            raise HTTPException(404, "Módulo inválido")
        raw = await file.read()
        if len(raw) > MAX_UPLOAD_BYTES:
            raise HTTPException(413, "Arquivo acima de 25MB.")
        if not re.search(r"\.(xlsx|xls|csv|txt)$", (file.filename or "").lower()):
            raise HTTPException(400, "Formatos aceitos: .xlsx, .xls ou .csv")

        df = parse_table(file.filename, raw)
        if df.empty:
            raise HTTPException(400, "A planilha está vazia.")
        rows, columns = dataframe_to_rows(df)
        if not rows:
            raise HTTPException(400, "Nenhuma linha com conteúdo foi encontrada.")

        client_id = _cid(user)
        source_id = str(uuid.uuid4())
        ext = (file.filename or "x.csv").rsplit(".", 1)[-1].lower()
        path = f"places-cms/intel/{client_id}/{source_id}.{ext}"
        stored = put_object(path, raw, file.content_type or "application/octet-stream")

        doc = {
            "id": source_id,
            "client_id": client_id,
            "module": module,
            "filename": file.filename,
            "storage_path": stored["path"],
            "content_type": file.content_type or "application/octet-stream",
            "size": len(raw),
            "rows": len(rows),
            "columns": columns,
            "active": True,
            "is_deleted": False,
            "uploaded_by": user.get("email") or "cliente",
            "created_at": datetime.now(timezone.utc).isoformat(),
        }
        await db.ci_sources.insert_one(dict(doc))
        await db.ci_rows.insert_many([
            {"id": str(uuid.uuid4()), "source_id": source_id, "client_id": client_id, "module": module, "data": r}
            for r in rows
        ])
        doc.pop("_id", None)
        return doc

    @router.get("/intel/{module}/sources")
    async def intel_sources(module: str, user: Dict = Depends(client_dep)):
        return await db.ci_sources.find(
            {"client_id": _cid(user), "module": module, "is_deleted": {"$ne": True}}, {"_id": 0}
        ).sort("created_at", -1).to_list(200)

    @router.patch("/intel/sources/{source_id}")
    async def intel_toggle(source_id: str, payload: Dict, user: Dict = Depends(client_dep)):
        src = await db.ci_sources.find_one({"id": source_id, "client_id": _cid(user)}, {"_id": 0})
        if not src:
            raise HTTPException(404, "Fonte não encontrada")
        await db.ci_sources.update_one({"id": source_id}, {"$set": {"active": bool(payload.get("active", True))}})
        return {"ok": True}

    @router.delete("/intel/sources/{source_id}")
    async def intel_delete(source_id: str, user: Dict = Depends(client_dep)):
        src = await db.ci_sources.find_one({"id": source_id, "client_id": _cid(user)}, {"_id": 0})
        if not src:
            raise HTTPException(404, "Fonte não encontrada")
        await db.ci_sources.update_one({"id": source_id}, {"$set": {"is_deleted": True, "active": False}})
        await db.ci_rows.delete_many({"source_id": source_id})
        return {"ok": True}

    @router.get("/intel/sources/{source_id}/download")
    async def intel_download(source_id: str, user: Dict = Depends(client_dep)):
        src = await db.ci_sources.find_one({"id": source_id, "client_id": _cid(user)}, {"_id": 0})
        if not src:
            raise HTTPException(404, "Fonte não encontrada")
        data, ctype = get_object(src["storage_path"])
        return Response(content=data, media_type=src.get("content_type") or ctype,
                        headers={"Content-Disposition": f'attachment; filename="{src["filename"]}"'})

    @router.get("/intel/{module}/dashboard")
    async def intel_dashboard(module: str, user: Dict = Depends(client_dep)):
        if module not in MODULES:
            raise HTTPException(404, "Módulo inválido")
        df, cols, sources = await _load_df(db, _cid(user), module)
        if df.empty:
            return {"empty": True, "sources": sources, "recommended": RECOMMENDED.get(module, []),
                    "fingerprint": "", "kpis": [], "charts": []}
        dash = build_dashboard(df, cols, module)
        dash["sources"] = sources
        dash["fingerprint"] = _fingerprint(sources, dash["rows"])
        dash["empty"] = False
        dash.pop("profiles", None)
        return dash

    @router.post("/intel/{module}/insights")
    async def intel_insights(module: str, payload: Optional[Dict] = None, user: Dict = Depends(client_dep)):
        if module not in MODULES:
            raise HTTPException(404, "Módulo inválido")
        client_id = _cid(user)
        df, cols, sources = await _load_df(db, client_id, module)
        if df.empty:
            raise HTTPException(400, "Nenhuma fonte ativa neste módulo.")
        dash = build_dashboard(df, cols, module)
        fp = _fingerprint(sources, dash["rows"])
        summary = _summary_for_ai(dash, sources, module)
        return await generate_insights(db, client_id, module, summary, fp, force=bool((payload or {}).get("force")))

    @router.get("/intel/{module}/insights")
    async def intel_insights_cached(module: str, user: Dict = Depends(client_dep)):
        df, cols, sources = await _load_df(db, _cid(user), module)
        if df.empty:
            return {"insights": [], "stale": False}
        dash = build_dashboard(df, cols, module)
        fp = _fingerprint(sources, dash["rows"])
        doc = await db.ci_insights.find_one({"client_id": _cid(user), "module": module, "fingerprint": fp}, {"_id": 0})
        if doc:
            return {**doc, "stale": False}
        last = await db.ci_insights.find_one({"client_id": _cid(user), "module": module}, {"_id": 0}, sort=[("created_at", -1)])
        return {**(last or {"insights": []}), "stale": bool(last)}

    @router.get("/intel/overview")
    async def intel_overview(user: Dict = Depends(client_dep)):
        """Dashboard Geral — funil leads → visitas → conversões cruzando os módulos."""
        client_id = _cid(user)
        out: Dict[str, Any] = {"modules": {}, "funnel": [], "kpis": []}
        totals = {}
        for module in MODULES:
            df, cols, sources = await _load_df(db, client_id, module)
            if df.empty:
                out["modules"][module] = {"rows": 0, "sources": 0, "label": MODULES[module]}
                continue
            dash = build_dashboard(df, cols, module)
            out["modules"][module] = {
                "rows": dash["rows"], "sources": len(sources), "label": MODULES[module],
                "kpis": dash["kpis"][:4], "conversions": dash.get("conversions", 0),
                "top_chart": next((c for c in dash["charts"] if c["type"] in ("pie", "bar")), None),
            }
            totals[module] = dash

        leads = out["modules"].get("leads", {}).get("rows", 0)
        visitas = out["modules"].get("visitas", {}).get("rows", 0)
        vendas = out["modules"].get("compradores", {}).get("rows", 0)
        conv_visitas = out["modules"].get("visitas", {}).get("conversions", 0)
        if vendas == 0 and conv_visitas:
            vendas = conv_visitas
        stages = [("Leads captados", leads), ("Visitas realizadas", visitas), ("Vendas fechadas", vendas)]
        base = leads or visitas or vendas or 1
        out["funnel"] = [
            {"stage": name, "value": value, "rate": round(100 * value / base, 1) if value else 0.0}
            for name, value in stages if value or name == "Leads captados"
        ]
        if sum(1 for _, v in stages if v) < 2:
            # Um estágio sozinho não é funil — evita mostrar "100%" sem contexto.
            out["funnel"] = []
        invest = 0.0
        for dash in totals.values():
            for k in dash.get("kpis", []):
                if k["label"] == "Investimento total":
                    invest += float(k["value"] or 0)
        if invest:
            out["kpis"].append({"label": "Investimento total", "value": invest, "format": "currency", "icon": "megaphone", "tone": "rose"})
            if leads:
                out["kpis"].append({"label": "CPL — custo por lead", "value": invest / leads, "format": "currency", "icon": "calculator", "tone": "cyan"})
            if vendas:
                out["kpis"].append({"label": "CAC — custo por venda", "value": invest / vendas, "format": "currency", "icon": "target", "tone": "orange"})
        if leads and vendas:
            out["kpis"].append({"label": "Conversão lead → venda", "value": round(100 * vendas / leads, 2), "format": "percent", "icon": "percent", "tone": "emerald"})
        if visitas and leads:
            out["kpis"].append({"label": "Conversão lead → visita", "value": round(100 * visitas / leads, 2), "format": "percent", "icon": "trending-up", "tone": "yellow"})
        if visitas and vendas:
            out["kpis"].append({"label": "Conversão visita → venda", "value": round(100 * vendas / visitas, 2), "format": "percent", "icon": "home", "tone": "cyan"})
        out["total_rows"] = sum(m.get("rows", 0) for m in out["modules"].values())
        return out


def register_intel_admin_routes(admin_router: APIRouter, db: AsyncIOMotorDatabase, admin_dep, put_object):
    """A equipe Places também pode subir planilhas em nome do cliente."""

    @admin_router.post("/intel/{client_id}/{module}/upload")
    async def admin_intel_upload(client_id: str, module: str, file: UploadFile = File(...), user: Dict = Depends(admin_dep)):
        if module not in MODULES:
            raise HTTPException(404, "Módulo inválido")
        raw = await file.read()
        if len(raw) > MAX_UPLOAD_BYTES:
            raise HTTPException(413, "Arquivo acima de 25MB.")
        df = parse_table(file.filename, raw)
        rows, columns = dataframe_to_rows(df)
        if not rows:
            raise HTTPException(400, "Nenhuma linha com conteúdo foi encontrada.")
        source_id = str(uuid.uuid4())
        ext = (file.filename or "x.csv").rsplit(".", 1)[-1].lower()
        stored = put_object(f"places-cms/intel/{client_id}/{source_id}.{ext}", raw, file.content_type or "application/octet-stream")
        doc = {
            "id": source_id, "client_id": client_id, "module": module, "filename": file.filename,
            "storage_path": stored["path"], "content_type": file.content_type or "application/octet-stream",
            "size": len(raw), "rows": len(rows), "columns": columns, "active": True, "is_deleted": False,
            "uploaded_by": f"places:{user.get('email')}", "created_at": datetime.now(timezone.utc).isoformat(),
        }
        await db.ci_sources.insert_one(dict(doc))
        await db.ci_rows.insert_many([
            {"id": str(uuid.uuid4()), "source_id": source_id, "client_id": client_id, "module": module, "data": r}
            for r in rows
        ])
        doc.pop("_id", None)
        return doc

    @admin_router.get("/intel/{client_id}/sources")
    async def admin_intel_sources(client_id: str, user: Dict = Depends(admin_dep)):
        return await db.ci_sources.find({"client_id": client_id, "is_deleted": {"$ne": True}}, {"_id": 0}).sort("created_at", -1).to_list(300)
