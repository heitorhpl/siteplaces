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

Módulos: audiencia · contatos · leads · visitas · compradores · pesquisas (+ geral)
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
from fastapi import APIRouter, BackgroundTasks, Depends, File, Form, HTTPException, Query, Response, UploadFile
from motor.motor_asyncio import AsyncIOMotorDatabase

from http_files import content_disposition

logger = logging.getLogger(__name__)

# Etapas do funil, da base para o topo da conversão. A ordem aqui é a ordem
# do funil na interface.
FUNNEL_ORDER = ["audiencia", "contatos", "leads", "visitas", "compradores"]

MODULES = {
    "audiencia": "Audiência geral",
    "contatos": "Contatos gerais",
    "leads": "Leads no CRM",
    "visitas": "Visitas agendadas",
    "compradores": "Compradores",
    "pesquisas": "Pesquisas externas",
}

# "Usamos esta categoria para aferir sobre isso, isso e aquilo" — exibido no
# topo de cada seção para o cliente entender o papel da etapa no funil.
PURPOSE = {
    "geral": {
        "role": "Visão consolidada — o funil inteiro",
        "what": "Cruza todas as etapas: audiência alcançada, contatos gerais, leads no CRM, visitas agendadas e compradores, somando ainda pós-venda e pesquisas externas.",
        "measures": [
            "Onde o funil vaza: qual passagem entre etapas perde mais gente",
            "CPL, custo por visita, CAC e ROAS calculados com dados reais",
            "Se o canal que traz audiência é o mesmo que entrega venda",
            "Se a objeção da pesquisa externa aparece no fluxo de pagamento dos compradores",
            "Descasamento entre o público-alvo da campanha e o comprador real",
        ],
    },
    "audiencia": {
        "role": "Topo do funil — quem foi alcançado",
        "what": "O público que as campanhas tocaram: alcance, impressões, cliques, frequência e investimento por canal.",
        "measures": [
            "Quanto público cada canal realmente entrega por real investido",
            "Se a frequência está saturando o público (mesma pessoa vendo demais)",
            "Qual criativo/campanha converte atenção em clique",
            "A base de comparação para o CPL: audiência → contato → lead",
        ],
    },
    "contatos": {
        "role": "Base do funil — volume bruto",
        "what": "Cadastros gerais que ainda não demonstraram interesse real: formulários, listas, promoções, captações de evento.",
        "measures": [
            "Quanto do volume captado é só volume (sem intenção)",
            "Quais canais trazem cadastro barato mas sem qualidade",
            "Qualidade de preenchimento (telefone e e-mail válidos)",
            "O filtro entre cadastro geral e lead de verdade",
        ],
    },
    "leads": {
        "role": "Meio do funil — interesse real",
        "what": "Leads que viraram card no CRM, normalmente qualificados pelo atendimento por IA: já demonstraram intenção.",
        "measures": [
            "Taxa de qualificação: do cadastro geral ao card no CRM",
            "Velocidade e qualidade do atendimento por etapa do CRM",
            "Custo por lead qualificado por canal e campanha",
            "Onde o lead trava antes de agendar visita",
        ],
    },
    "visitas": {
        "role": "Fundo do funil — intenção comprovada",
        "what": "Visitas agendadas e realizadas no stand ou decorado: presença física é o maior sinal de compra.",
        "measures": [
            "Comparecimento: quanto do agendado vira visita de fato",
            "Conversão visita → venda por corretor e por empreendimento",
            "Objeções levantadas por quem visitou e não comprou",
            "Qual canal gera visita, e não apenas lead",
        ],
    },
    "compradores": {
        "role": "Conversão — quem assinou",
        "what": "Perfil completo de quem comprou: demografia, renda, finalidade, condição de pagamento e canal de origem.",
        "measures": [
            "Quem é o comprador real versus o público-alvo da campanha",
            "Ticket, entrada, parcela e saúde do fluxo de pagamento",
            "Morar ou investir, primeira ou segunda moradia, com ou sem filhos",
            "Qual canal de mídia entregou venda, não só lead",
            "Clusters de profissão, bairro e faixa de renda para novos públicos",
        ],
    },
    "pesquisas": {
        "role": "Dados externos — a verdade de fora",
        "what": "Pesquisas com quem visitou e não comprou e estudos de terceiros: Brain (quali-quant), Data Store (quantitativa), Core (quali com levantamento de mercado), Talkie (quali e cultural) e WGSN (tendências).",
        "measures": [
            "Por que não fechou: preço, parcela, localização, planta ou prazo",
            "Para qual concorrente o cliente foi, e por qual motivo",
            "Percepção de marca e de produto versus o que a campanha promete",
            "Ticket pretendido do mercado versus ticket praticado",
            "Leitura cultural do discurso: o que o público diz sem dizer",
        ],
    },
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
    "valor_entrada": ["valor_entrada", "entrada", "entrada_paga", "sinal", "valor_sinal", "entrada_valor"],
    "fluxo_pagamento": ["fluxo_pagamento", "fluxo", "status_pagamento", "situacao_pagamento", "fluxo_aprovado", "analise_credito", "status_credito"],
    "parcelas": ["parcelas", "qtd_parcelas", "numero_parcelas", "n_parcelas", "parcelas_pagas", "parcela_atual", "qtde_parcelas"],
    "parcela_valor": ["valor_parcela", "parcela_valor", "valor_da_parcela", "mensalidade", "prestacao"],
    "finalidade": ["finalidade", "objetivo", "proposito", "uso", "morar_ou_investir", "perfil_compra", "intencao"],
    "segunda_moradia": ["segunda_moradia", "segunda_residencia", "primeira_moradia", "tipo_moradia", "vai_morar", "moradia"],
    "filhos": ["filhos", "tem_filhos", "qtd_filhos", "numero_filhos", "dependentes"],
    "canal_midia": ["canal_midia", "midia", "canal_de_midia", "veiculo", "plataforma", "utm_medium"],
    "campanha_criativo": ["criativo", "anuncio_nome", "ad_name", "peca"],
    "impressoes": ["impressoes", "impressions", "visualizacoes", "exibicoes"],
    "alcance": ["alcance", "reach", "pessoas_alcancadas"],
    "cliques": ["cliques", "clicks", "clique_no_link", "link_clicks"],
    "frequencia": ["frequencia", "frequency"],
    "agendada": ["agendada", "data_agendamento", "visita_agendada", "agendamento", "agendou_visita", "visita_marcada"],
    "compareceu": ["compareceu", "comparecimento", "presenca", "realizada", "no_show"],
    "convertido": ["convertido", "converteu", "comprou", "venda", "fechou", "ganho", "lead_convertido", "venda_realizada", "convertido_em_venda"],
    "crm_enviado": ["enviado_crm", "enviado_ao_crm", "integrado_crm", "card_crm", "id_crm", "lead_crm", "no_crm", "enviado_para_crm"],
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
        {"col": "Valor de Entrada", "why": "Entrada média paga e faixa de entrada sobre o valor do imóvel."},
        {"col": "Valor da Parcela", "why": "Parcela média da carteira e comprometimento de renda."},
        {"col": "Parcelas", "why": "Em que parcela cada comprador está — concentração e risco da carteira."},
        {"col": "Fluxo de Pagamento", "why": "Percentual de fluxos aprovados na análise de crédito."},
        {"col": "Finalidade (morar/investir)", "why": "Separa morador de investidor — muda a mensagem de campanha."},
        {"col": "Segunda Moradia", "why": "Residência principal ou segundo endereço."},
        {"col": "Filhos", "why": "Composição familiar define planta ideal e argumento de venda."},
        {"col": "Canal de Mídia", "why": "VGV real gerado por canal, não apenas lead."},
        {"col": "CPF/CNPJ", "why": "PF x PJ, duplicidade, validade e região fiscal de emissão do CPF."},
    ],
    "audiencia": [
        {"col": "Data", "why": "Curva de entrega da campanha no tempo."},
        {"col": "Canal / Plataforma", "why": "Meta, Google, portais — de onde vem a audiência."},
        {"col": "Campanha", "why": "Performance por campanha."},
        {"col": "Criativo / Anúncio", "why": "Qual peça prende atenção."},
        {"col": "Impressões", "why": "Volume de exibições entregue."},
        {"col": "Alcance", "why": "Pessoas únicas atingidas."},
        {"col": "Cliques", "why": "Atenção que virou intenção (CTR)."},
        {"col": "Frequência", "why": "Se o mesmo público está saturando."},
        {"col": "Investimento", "why": "Custo por mil, por clique e por lead."},
        {"col": "Empreendimento", "why": "Isola a leitura por produto."},
    ],
    "contatos": [
        {"col": "Nome", "why": "Identificação e deduplicação da base."},
        {"col": "E-mail / Telefone", "why": "Qualidade do preenchimento e possibilidade de reativação."},
        {"col": "Data", "why": "Quando o cadastro entrou."},
        {"col": "Origem / Canal", "why": "Qual canal traz volume sem intenção."},
        {"col": "Campanha", "why": "Qual ação gerou o cadastro."},
        {"col": "Empreendimento", "why": "Interesse declarado, mesmo sem qualificação."},
        {"col": "Status", "why": "Se virou lead no CRM ou ficou na base fria."},
        {"col": "Cidade", "why": "Raio de captação do cadastro."},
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
        {"col": "Enviado ao CRM (sim/não)", "why": "Separa lead digital captado de lead que virou card no CRM."},
        {"col": "Agendou visita (sim/não)", "why": "Fecha a passagem lead → visita dentro do próprio arquivo."},
        {"col": "Convertido (sim/não)", "why": "Fecha o funil lead → venda."},
    ],
    "visitas": [
        {"col": "Data do Agendamento", "why": "Quando a visita foi marcada — base do comparecimento."},
        {"col": "Compareceu (sim/não)", "why": "Taxa de no-show: quanto do agendado vira visita de fato."},
        {"col": "Horário", "why": "Melhor janela de agendamento para o stand."},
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
    # Texto que se repete (bairro, profissão livre, corretor) ainda é
    # distribuição: vira Top N em vez de ser descartado.
    if nunique < max(2, len(col) * 0.85):
        return {"key": key, "label": label, "canonical": canonical, "kind": "category_wide", "filled": filled,
                "unique": nunique}
    return {"key": key, "label": label, "canonical": canonical, "kind": "text", "filled": filled, "unique": nunique}


def _with_pct(data: List[Dict[str, Any]]) -> List[Dict[str, Any]]:
    """Todo indicador carrega número E percentual — exigência do cliente."""
    total = sum(float(d.get("value") or 0) for d in data) or 1.0
    for d in data:
        d["pct"] = round(100 * float(d.get("value") or 0) / total, 1)
        d["total"] = total
    return data


def _dist(df: pd.DataFrame, key: str, limit: int = 12) -> List[Dict[str, Any]]:
    vc = df[key].dropna().astype(str).str.strip().value_counts()
    top = vc.head(limit)
    out = [{"name": str(k)[:40], "value": int(v)} for k, v in top.items()]
    rest = int(vc.iloc[limit:].sum()) if len(vc) > limit else 0
    if rest:
        out.append({"name": "Outros", "value": rest})
    return _with_pct(out)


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
    return _with_pct(out[-24:])


TRUE_WORDS = {"sim", "s", "true", "1", "yes", "y", "ganho", "ganha", "convertido", "comprou", "fechado", "fechou", "venda", "vendido"}


def _truthy_count(series: pd.Series) -> int:
    return int(series.dropna().astype(str).str.strip().str.lower().isin(TRUE_WORDS).sum())


def _cpf_uf(cpf: str) -> Optional[str]:
    """9º dígito do CPF indica a região fiscal de emissão (dado público,
    derivado do próprio número — não há consulta a base protegida)."""
    digits = re.sub(r"\D", "", str(cpf or ""))
    if len(digits) != 11:
        return None
    region = {
        "0": "RS", "1": "DF/GO/MS/MT/TO", "2": "AC/AM/AP/PA/RO/RR", "3": "CE/MA/PI",
        "4": "AL/PB/PE/RN", "5": "BA/SE", "6": "MG", "7": "ES/RJ", "8": "SP", "9": "PR/SC",
    }
    return region.get(digits[8])


def _cpf_valid(cpf: str) -> Optional[bool]:
    digits = re.sub(r"\D", "", str(cpf or ""))
    if len(digits) != 11 or len(set(digits)) == 1:
        return None if len(digits) != 11 else False
    for i in (9, 10):
        total = sum(int(digits[n]) * ((i + 1) - n) for n in range(i))
        check = (total * 10) % 11 % 10
        if check != int(digits[i]):
            return False
    return True


def _doc_kind(doc: str) -> Optional[str]:
    digits = re.sub(r"\D", "", str(doc or ""))
    if len(digits) == 11:
        return "Pessoa física (CPF)"
    if len(digits) == 14:
        return "Pessoa jurídica (CNPJ)"
    return None


# Faixas de CEP por UF (tabela pública dos Correios) — permite inferir o estado
# a partir do próprio número e cruzar com a UF declarada no cadastro.
CEP_RANGES = [
    (1000, 19999, "SP"), (20000, 28999, "RJ"), (29000, 29999, "ES"), (30000, 39999, "MG"),
    (40000, 48999, "BA"), (49000, 49999, "SE"), (50000, 56999, "PE"), (57000, 57999, "AL"),
    (58000, 58999, "PB"), (59000, 59999, "RN"), (60000, 63999, "CE"), (64000, 64999, "PI"),
    (65000, 65999, "MA"), (66000, 68899, "PA"), (68900, 68999, "AP"), (69000, 69299, "AM"),
    (69300, 69399, "RR"), (69400, 69899, "AM"), (69900, 69999, "AC"), (70000, 72799, "DF"),
    (72800, 72999, "GO"), (73000, 73699, "DF"), (73700, 76799, "GO"), (77000, 77999, "TO"),
    (78000, 78899, "MT"), (79000, 79999, "MS"), (80000, 87999, "PR"), (88000, 89999, "SC"),
    (90000, 99999, "RS"),
]


def _cep_digits(value: Any) -> Optional[str]:
    digits = re.sub(r"\D", "", str(value or ""))
    return digits.zfill(8) if 7 <= len(digits) <= 8 else None


def _cep_uf(value: Any) -> Optional[str]:
    digits = _cep_digits(value)
    if not digits:
        return None
    prefix = int(digits[:5])
    return next((uf for lo, hi, uf in CEP_RANGES if lo <= prefix <= hi), None)


def _geo_cascade(df: pd.DataFrame, by_canon: Dict[str, Any], kpis: List, charts: List) -> None:
    """Cascateamento geográfico: Estado → Cidade → Bairro/Setor, completado pelo
    CEP quando o cadastro não traz o estado. Onde o comprador mora é a variável
    que mais explica mídia, preço e produto."""
    def col(canon):
        p = by_canon.get(canon)
        return df[p["key"]].astype(str).str.strip() if p and p["key"] in df.columns else None

    estado = col("estado")
    cidade = col("cidade")
    bairro = col("bairro")
    cep_p = by_canon.get("cep")
    cep_series = df[cep_p["key"]] if cep_p and cep_p["key"] in df.columns else None

    # Estado derivado do CEP preenche o que falta e denuncia cadastro divergente.
    cep_uf = cep_series.map(_cep_uf) if cep_series is not None else None
    if cep_uf is not None and estado is not None:
        comparable = pd.DataFrame({"declarado": estado.str.upper().str[:2], "cep": cep_uf}).dropna()
        comparable = comparable[comparable["declarado"] != ""]
        divergent = int((comparable["declarado"] != comparable["cep"]).sum())
        if len(comparable):
            kpis.append({
                "label": "Cadastros com UF divergente do CEP", "value": divergent, "format": "int",
                "icon": "map-pin", "tone": "rose" if divergent else "emerald",
                "hint": f"{round(100 * divergent / len(comparable), 1)}% dos {len(comparable)} cadastros com CEP válido".replace(".", ","),
            })
    if estado is None and cep_uf is not None:
        estado = cep_uf

    levels, series = [], []
    for label, s in (("Estado", estado), ("Cidade", cidade), ("Bairro / Setor", bairro)):
        if s is not None and s.replace("", pd.NA).notna().any():
            levels.append(label)
            series.append(s.replace("", pd.NA).fillna("Não informado"))
    if len(series) >= 2:
        frame = pd.concat(series, axis=1)
        frame.columns = [f"n{i}" for i in range(len(series))]

        def build(sub: pd.DataFrame, depth: int) -> List[Dict[str, Any]]:
            vc = sub[f"n{depth}"].value_counts()
            total = int(vc.sum()) or 1
            out = []
            for name, count in vc.head(40).items():
                node = {"name": str(name)[:48], "value": int(count), "pct": round(100 * int(count) / total, 1)}
                if depth + 1 < len(series):
                    node["children"] = build(sub[sub[f"n{depth}"] == name], depth + 1)
                out.append(node)
            return out

        charts.append({
            "id": "geo_cascade", "type": "cascade", "title": "Onde moram — cascata geográfica",
            "subtitle": "Clique para descer de " + " → ".join(levels).lower() + ". Cada nível mostra volume e percentual dentro do nível acima.",
            "levels": levels, "data": build(frame, 0), "valueFormat": "int",
        })

    if bairro is not None:
        vc = bairro.replace("", pd.NA).dropna().value_counts()
        if len(vc):
            charts.append({
                "id": "dist_bairro_top", "type": "bar", "title": "Bairros que mais compram",
                "subtitle": f"Top 15 de {len(vc)} bairros presentes na base — concentração de demanda por região",
                "data": _with_pct([{"name": str(k)[:40], "value": int(v)} for k, v in vc.head(15).items()]),
                "valueFormat": "int",
            })
            kpis.append({
                "label": "Bairro que mais compra", "value": int(vc.iloc[0]), "format": "int", "icon": "map-pin", "tone": "cyan",
                "hint": f"{str(vc.index[0])[:32]} · {round(100 * int(vc.iloc[0]) / int(vc.sum()), 1)}% da base".replace(".", ","),
            })
            kpis.append({
                "label": "Bairros diferentes na base", "value": int(len(vc)), "format": "int", "icon": "map-pin", "tone": "yellow",
                "hint": f"os 5 maiores concentram {round(100 * int(vc.head(5).sum()) / int(vc.sum()), 1)}%".replace(".", ","),
            })

    if cep_series is not None:
        digits = cep_series.map(_cep_digits).dropna()
        if len(digits):
            kpis.append({
                "label": "CEPs válidos no cadastro", "value": int(len(digits)), "format": "int", "icon": "map-pin", "tone": "cyan",
                "hint": f"{round(100 * len(digits) / max(1, len(df)), 1)}% da base — o resto não permite geolocalizar".replace(".", ","),
            })
            micro = digits.str[:5].map(lambda p: f"{p[:5]}-xxx")
            vc = micro.value_counts()
            if len(vc) > 1:
                charts.append({
                    "id": "cep_micro", "type": "bar", "title": "Microrregiões postais (prefixo do CEP)",
                    "subtitle": "Agrupamento por faixa de CEP — recorte mais fino que bairro, serve de raio para mídia geolocalizada",
                    "data": _with_pct([{"name": str(k), "value": int(v)} for k, v in vc.head(15).items()]),
                    "valueFormat": "int",
                })


EMAIL_PROVIDERS = {
    "gmail.com": "Gmail", "hotmail.com": "Hotmail", "outlook.com": "Outlook", "live.com": "Outlook",
    "yahoo.com.br": "Yahoo", "yahoo.com": "Yahoo", "icloud.com": "iCloud", "me.com": "iCloud",
    "bol.com.br": "BOL", "uol.com.br": "UOL", "terra.com.br": "Terra", "globo.com": "Globo",
}

STREET_TYPES = [
    ("condom", "Condomínio"), ("residencial", "Residencial fechado"), ("avenida", "Avenida"), ("av.", "Avenida"),
    ("alameda", "Alameda"), ("travessa", "Travessa"), ("rodovia", "Rodovia"), ("praça", "Praça"),
    ("quadra", "Quadra / lote"), ("qd", "Quadra / lote"), ("rua", "Rua"),
]


def _derived_charts(df: pd.DataFrame, by_canon: Dict[str, Any], profiles: List[Dict[str, Any]], kpis: List, charts: List) -> None:
    """Colunas que pareciam inúteis viram leitura: e-mail revela perfil digital,
    endereço revela padrão urbano, nascimento revela geração."""
    email_p = by_canon.get("email")
    if email_p and email_p["key"] in df.columns:
        mails = df[email_p["key"]].dropna().astype(str).str.lower().str.strip()
        mails = mails[mails.str.contains("@")]
        if len(mails):
            domains = mails.str.split("@").str[-1]
            kinds = domains.map(lambda d: EMAIL_PROVIDERS.get(d, "Domínio próprio / corporativo"))
            vc = kinds.value_counts()
            charts.append({
                "id": "email_provider", "type": "pie" if len(vc) <= 6 else "bar", "title": "Perfil digital pelo e-mail",
                "subtitle": "Provedor usado por cada comprador — domínio próprio indica empresário e investidor; Hotmail e BOL indicam faixa etária mais alta",
                "data": _with_pct([{"name": str(k), "value": int(v)} for k, v in vc.items()]), "valueFormat": "int",
            })
            kpis.append({
                "label": "E-mails no cadastro", "value": int(len(mails)), "format": "int", "icon": "database", "tone": "cyan",
                "hint": f"{round(100 * len(mails) / max(1, len(df)), 1)}% da base é contatável por e-mail".replace(".", ","),
            })

    end_p = by_canon.get("endereco")
    if end_p and end_p["key"] in df.columns:
        ends = df[end_p["key"]].dropna().astype(str).str.lower()
        if len(ends):
            def kind(v):
                for needle, label in STREET_TYPES:
                    if needle in v:
                        return label
                return "Outros"
            vc = ends.map(kind).value_counts()
            if len(vc) > 1:
                charts.append({
                    "id": "logradouro_tipo", "type": "pie" if len(vc) <= 6 else "bar", "title": "Padrão urbano do endereço atual",
                    "subtitle": "Tipo de logradouro onde o comprador mora hoje — quem sai de condomínio fechado compra por motivos diferentes de quem sai de rua aberta",
                    "data": _with_pct([{"name": str(k), "value": int(v)} for k, v in vc.items()]), "valueFormat": "int",
                })

    # Geração: pela data de nascimento ou, na falta dela, pela idade.
    nasc_p = by_canon.get("nascimento")
    years = None
    if nasc_p and nasc_p["key"] in df.columns:
        dates = pd.to_datetime(df[nasc_p["key"]], errors="coerce", dayfirst=True, format="mixed")
        if dates.notna().any():
            years = dates.dt.year.dropna()
    if years is None:
        idade_p = by_canon.get("idade")
        if idade_p and idade_p["key"] in df.columns:
            ages = _to_number(df[idade_p["key"]]).dropna()
            if len(ages):
                years = (datetime.now(timezone.utc).year - ages).round()
    if years is not None and len(years):
        bands = [(1900, 1945, "Silenciosa (até 1945)"), (1946, 1964, "Baby Boomer (1946–64)"),
                 (1965, 1980, "Geração X (1965–80)"), (1981, 1996, "Millennial (1981–96)"),
                 (1997, 2012, "Geração Z (1997–2012)"), (2013, 2100, "Geração Alpha (2013+)")]
        data = [{"name": lbl, "value": int(((years >= lo) & (years <= hi)).sum())} for lo, hi, lbl in bands]
        data = [d for d in data if d["value"]]
        if data:
            charts.append({
                "id": "geracao", "type": "bar", "title": "Geração dos compradores",
                "subtitle": "Recorte geracional — é por aqui que as tendências de comportamento (WGSN) encostam nos seus dados",
                "data": _with_pct(data), "valueFormat": "int",
            })

    # Cobertura: o quanto cada coluna está realmente preenchida.
    coverage = [{"name": p["label"][:28], "value": int(p.get("filled", 0))} for p in profiles if p["kind"] != "empty"]
    if len(coverage) >= 3:
        coverage.sort(key=lambda d: d["value"])
        charts.append({
            "id": "cobertura_dados", "type": "bar", "title": "Cobertura dos dados por coluna",
            "subtitle": "Percentual preenchido de cada campo — coluna vazia é insight que você está deixando na mesa",
            "data": [{**d, "pct": d["value"]} for d in coverage], "valueFormat": "percent", "pctMode": "index",
        })


def _buyer_deep_dive(df: pd.DataFrame, by_canon: Dict[str, Any], kpis: List, charts: List) -> None:
    """Camada analítica exclusiva de Compradores: condição de pagamento,
    finalidade de uso, composição familiar, canal de mídia e leitura do
    documento. Cada bloco só entra se a coluna existir na planilha."""
    def num(canon):
        p = by_canon.get(canon)
        return _to_number(df[p["key"]]).dropna() if p and p["key"] in df.columns else pd.Series(dtype=float)

    valor = num("valor")
    entrada = num("valor_entrada")
    parcela = num("parcela_valor")
    parcelas = num("parcelas")

    if len(entrada):
        kpis.append({"label": "Entrada média paga", "value": float(entrada.mean()), "format": "currency", "icon": "banknote", "tone": "emerald"})
        kpis.append({"label": "Entrada total recebida", "value": float(entrada.sum()), "format": "currency", "icon": "wallet", "tone": "yellow"})
        if len(valor) and valor.mean():
            kpis.append({"label": "Entrada sobre o valor", "value": round(100 * entrada.mean() / valor.mean(), 1), "format": "percent", "icon": "percent", "tone": "cyan"})
            bands = [(0, 5, "até 5%"), (5, 10, "5–10%"), (10, 20, "10–20%"), (20, 30, "20–30%"), (30, 101, "acima de 30%")]
            ratio = (entrada / valor.reindex(entrada.index)).dropna() * 100
            data = [{"name": lbl, "value": int(((ratio > lo) & (ratio <= hi)).sum())} for lo, hi, lbl in bands]
            charts.append({"id": "entrada_faixa", "type": "bar", "title": "Percentual de entrada pago",
                           "subtitle": "Quantos compradores em cada faixa de entrada sobre o valor do imóvel",
                           "data": _with_pct([d for d in data if d["value"]]), "valueFormat": "int"})

    if len(parcela):
        kpis.append({"label": "Parcela média", "value": float(parcela.mean()), "format": "currency", "icon": "calculator", "tone": "orange"})
        kpis.append({"label": "Maior parcela da carteira", "value": float(parcela.max()), "format": "currency", "icon": "trending-up", "tone": "rose"})

    if len(parcelas):
        kpis.append({"label": "Parcela média em curso", "value": float(parcelas.mean()), "format": "decimal", "icon": "clock", "tone": "cyan"})
        counts = parcelas.round().astype(int).value_counts().sort_index()
        charts.append({
            "id": "parcelas_dist", "type": "bar", "title": "Em que parcela cada comprador está",
            "subtitle": "Quantos compradores estão pagando cada parcela — mostra concentração de carteira e risco de inadimplência",
            "data": _with_pct([{"name": f"{int(k)}ª", "value": int(v)} for k, v in counts.items()][:30]),
            "valueFormat": "int",
        })

    fluxo = by_canon.get("fluxo_pagamento")
    if fluxo and fluxo["key"] in df.columns:
        aprovados = _truthy_count(df[fluxo["key"]]) or int(df[fluxo["key"]].astype(str).str.lower().str.contains("aprov").sum())
        kpis.append({"label": "Fluxo de pagamento aprovado", "value": round(100 * aprovados / max(1, len(df)), 1), "format": "percent", "icon": "target", "tone": "emerald"})

    # Morar x investir, moradia e filhos — perfil de uso do imóvel
    for canon, title, subtitle in (
        ("finalidade", "Morar ou investir", "Finalidade declarada da compra — muda completamente a mensagem de campanha"),
        ("segunda_moradia", "Primeira ou segunda moradia", "Se o imóvel será a residência principal ou um segundo endereço"),
        ("filhos", "Composição familiar", "Com ou sem filhos — define planta ideal e argumento de venda"),
    ):
        p = by_canon.get(canon)
        if p and p["key"] in df.columns and df[p["key"]].notna().any():
            data = _dist(df, p["key"], 8)
            if data:
                charts.append({"id": f"perfil_{canon}", "type": "pie" if len(data) <= 6 else "bar",
                               "title": title, "subtitle": subtitle, "data": data, "valueFormat": "int"})

    canal = by_canon.get("canal_midia") or by_canon.get("origem")
    if canal and canal["key"] in df.columns and len(valor):
        grp = pd.DataFrame({"k": df[canal["key"]].astype(str).str.strip(), "v": _to_number(df[by_canon["valor"]["key"]])}).dropna()
        if not grp.empty:
            total_vgv = float(grp["v"].sum()) or 1.0
            agg = grp.groupby("k")["v"].sum().sort_values(ascending=False).head(12)
            charts.append({
                "id": "vgv_por_canal", "type": "bar", "title": "VGV gerado por canal de mídia",
                "subtitle": "Quanto de venda cada canal realmente entregou — não apenas lead",
                "data": [{"name": str(k)[:40], "value": float(v), "pct": round(100 * float(v) / total_vgv, 1)} for k, v in agg.items()],
                "valueFormat": "currency",
            })

    # Leitura do documento: PF x PJ, validade e região fiscal de emissão do CPF
    doc_p = by_canon.get("documento")
    if doc_p and doc_p["key"] in df.columns:
        docs = df[doc_p["key"]].dropna().astype(str)
        kinds = [k for k in (_doc_kind(d) for d in docs) if k]
        if kinds:
            data = _with_pct([{"name": k, "value": int(v)} for k, v in pd.Series(kinds).value_counts().items()])
            charts.append({"id": "doc_tipo", "type": "pie", "title": "Pessoa física x pessoa jurídica",
                           "subtitle": "Compra no CPF ou no CNPJ — indica investidor e planejamento tributário",
                           "data": data, "valueFormat": "int"})
        ufs = [u for u in (_cpf_uf(d) for d in docs) if u]
        if ufs:
            vc = pd.Series(ufs).value_counts().head(10)
            charts.append({"id": "cpf_uf", "type": "bar", "title": "Região fiscal de emissão do CPF",
                           "subtitle": "Derivado do próprio número do CPF (dado público): revela migração — comprador que tirou documento em outro estado",
                           "data": _with_pct([{"name": str(k), "value": int(v)} for k, v in vc.items()]), "valueFormat": "int"})
        valid = [v for v in (_cpf_valid(d) for d in docs) if v is not None]
        if valid:
            invalid = valid.count(False)
            if invalid:
                kpis.append({"label": "CPFs com dígito inválido", "value": invalid, "format": "int", "icon": "target", "tone": "rose"})
        dup = int(docs.str.replace(r"\D", "", regex=True).duplicated().sum())
        if dup:
            kpis.append({"label": "Documentos duplicados", "value": dup, "format": "int", "icon": "database", "tone": "rose"})


def build_dashboard(df: pd.DataFrame, columns: List[Dict[str, str]], module: str) -> Dict[str, Any]:
    """Monta KPIs + gráficos a partir do que EXISTE nos dados (nada fixo)."""
    profiles = [_profile_column(df, c["key"], c["label"], c.get("canonical", "")) for c in columns if c["key"] in df.columns]
    by_canon = {p["canonical"]: p for p in profiles if p.get("canonical")}
    kpis: List[Dict[str, Any]] = [{"label": "Registros analisados", "value": int(len(df)), "format": "int", "icon": "database", "tone": "orange"}]
    charts: List[Dict[str, Any]] = []

    # --- KPIs canônicos (só aparecem se a coluna existir) ---
    valor = by_canon.get("valor")
    if valor and valor["kind"] == "numeric":
        is_sale = module == "compradores"
        kpis.append({"label": "VGV realizado" if is_sale else "Volume total", "value": valor["sum"], "format": "currency", "icon": "banknote", "tone": "yellow"})
        kpis.append({"label": "Ticket médio" if not is_sale else "Preço médio de venda", "value": valor["mean"], "format": "currency", "icon": "trending-up", "tone": "emerald"})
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
        kpis.append({"label": "Conversões", "value": conversions, "format": "int", "icon": "target", "tone": "emerald",
                     "hint": f"{rate}% da base deste módulo".replace(".", ",")})
        kpis.append({"label": "Taxa de conversão", "value": rate, "format": "percent", "icon": "percent", "tone": "orange"})

    # Marcos do funil dentro do próprio arquivo: número e percentual da base.
    for canon, label in (("crm_enviado", "Leads enviados ao CRM"),
                         ("agendada", "Agendaram visita"),
                         ("compareceu", "Compareceram à visita")):
        p = by_canon.get(canon)
        if not p or p["key"] not in df.columns:
            continue
        hits = _truthy_count(df[p["key"]])
        if not hits:
            continue
        kpis.append({"label": label, "value": hits, "format": "int", "icon": "target", "tone": "cyan",
                     "hint": f"{round(100 * hits / max(1, len(df)), 1)}% dos registros do arquivo".replace(".", ",")})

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

    # Geografia em cascata (estado → cidade → bairro) antes das distribuições
    # simples, para o loop não repetir a mesma história em três gráficos.
    _geo_cascade(df, by_canon, kpis, charts)

    for p in profiles:
        if p["kind"] not in ("category", "category_wide") or p.get("unique", 0) < 2:
            continue
        if p.get("canonical") in IDENTIFIERS:
            continue
        # O cascateamento geográfico já conta essa história melhor.
        if p.get("canonical") in ("bairro", "cidade", "estado") and any(c["id"] == "geo_cascade" for c in charts):
            continue
        wide = p["kind"] == "category_wide"
        data = _dist(df, p["key"], 15 if wide else 12)
        if not data:
            continue
        chart_type = "pie" if p.get("unique", 0) <= 6 else "bar"
        charts.append({
            "id": f"dist_{p['key']}", "type": chart_type,
            "title": f"Top 15 · {p['label']}" if wide else p["label"],
            "subtitle": f"Distribuição · {p['unique']} valores distintos · {p['filled']}% preenchido",
            "data": data, "valueFormat": "int", "canonical": p.get("canonical", ""),
        })
        # Cruzamento valor × categoria (ticket médio por segmento)
        if valor and valor["kind"] == "numeric" and p.get("unique", 0) <= 12:
            nums = _to_number(df[valor["key"]])
            grouped = pd.DataFrame({"k": df[p["key"]].astype(str).str.strip(), "v": nums}).dropna()
            if not grouped.empty:
                agg = grouped.groupby("k")["v"].mean().sort_values(ascending=False).head(10)
                overall = float(grouped["v"].mean()) or 1.0
                charts.append({
                    "id": f"avg_{p['key']}", "type": "bar", "title": f"Ticket médio por {p['label']}",
                    "subtitle": f"Média do valor em cada segmento · média geral {overall:,.0f}".replace(",", "."),
                    "data": [{"name": str(k)[:40], "value": float(v), "pct": round(100 * float(v) / overall, 1)} for k, v in agg.items()],
                    "valueFormat": "currency", "pctMode": "index",
                })

    idade_p = by_canon.get("idade")
    if idade_p and idade_p["kind"] == "numeric":
        ages = _to_number(df[idade_p["key"]]).dropna()
        bands = [(0, 25, "até 25"), (26, 35, "26–35"), (36, 45, "36–45"), (46, 55, "46–55"), (56, 65, "56–65"), (66, 200, "66+")]
        data = [{"name": lbl, "value": int(((ages >= lo) & (ages <= hi)).sum())} for lo, hi, lbl in bands]
        charts.append({
            "id": "faixa_etaria", "type": "bar", "title": "Faixa etária",
            "subtitle": "Quantos compradores em cada faixa de idade",
            "data": _with_pct([d for d in data if d["value"]]), "valueFormat": "int",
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
                "data": _with_pct([{"name": f"{int(iv.left)}–{int(iv.right)}", "value": int(v)} for iv, v in counts.items()]),
                "valueFormat": "int",
            })

    if module == "compradores":
        _buyer_deep_dive(df, by_canon, kpis, charts)

    # Derivações que transformam coluna "inútil" em leitura (e-mail, endereço,
    # nascimento, cobertura). Vale para todos os módulos.
    _derived_charts(df, by_canon, profiles, kpis, charts)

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


CROSS_SCHEMA = """Você está lendo TODAS as etapas do funil juntas. Procure padrões que
nenhuma etapa isolada revela: desperdício entre etapas, canal que gera audiência mas não venda,
perfil que entra no CRM mas nunca visita, objeção da pesquisa externa que aparece no fluxo de
pagamento dos compradores, descasamento entre público-alvo da campanha e comprador real.
Responda com este JSON exato:
{
  "headline": "diagnóstico do funil inteiro em uma frase, com números",
  "insights": [
    {"title": "...", "severity": "oportunidade | atencao | critico | tendencia", "confidence": 0-100,
     "metric": "números das etapas envolvidas", "crosses": ["Etapa A", "Etapa B"],
     "body": "o padrão de cruzamento encontrado, com números das duas pontas",
     "tip": "ação concreta para os próximos 7 dias"}
  ],
  "experiments": [{"title": "...", "hypothesis": "...", "how": "..."}],
  "data_gaps": ["o que falta para fechar a leitura do funil"]
}
Gere entre 5 e 8 insights, todos de CRUZAMENTO entre etapas diferentes."""


async def generate_insights(db: AsyncIOMotorDatabase, client_id: str, module: str, summary: Dict[str, Any], fingerprint: str, force: bool = False, cross: bool = False, product_id: Optional[str] = None) -> Dict[str, Any]:
    scope = {"client_id": client_id, "module": module, "fingerprint": fingerprint}
    if product_id:
        scope["product_id"] = product_id
    cached = await db.ci_insights.find_one(scope, {"_id": 0})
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
        f"MÓDULO: {'FUNIL COMPLETO (cruzamento de todas as etapas)' if cross else MODULES.get(module, module)}\n"
        f"RESUMO ESTATÍSTICO DAS PLANILHAS ATIVAS:\n{json.dumps(summary, ensure_ascii=False, default=str)[:14000]}\n\n"
        f"{CROSS_SCHEMA if cross else INSIGHT_SCHEMA}"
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
        "product_id": product_id,
        "module": module,
        "fingerprint": fingerprint,
        "headline": parsed.get("headline", ""),
        "insights": parsed.get("insights", [])[:8],
        "experiments": parsed.get("experiments", [])[:5],
        "data_gaps": parsed.get("data_gaps", [])[:8],
        "created_at": datetime.now(timezone.utc).isoformat(),
        "model": "gpt-6-luna",
    }
    await db.ci_insights.update_one(scope, {"$set": dict(doc)}, upsert=True)
    doc.pop("_id", None)
    return doc


# ---------------------------------------------------------------- helpers de dados
def _scope(client_id: str, module: Optional[str] = None, product_id: Optional[str] = None, **extra) -> Dict[str, Any]:
    """Filtro base: cliente + produto. Todo dado de inteligência vive dentro de
    um produto (empreendimento), porque funil de produtos diferentes não se
    soma."""
    q: Dict[str, Any] = {"client_id": client_id, "is_deleted": {"$ne": True}}
    if module:
        q["module"] = module
    if product_id and product_id != "all":
        q["product_id"] = product_id
    q.update(extra)
    return q


async def _active_sources(db: AsyncIOMotorDatabase, client_id: str, module: str, product_id: Optional[str] = None) -> List[Dict[str, Any]]:
    return await db.ci_sources.find(
        _scope(client_id, module, product_id, active=True, kind={"$ne": "pdf"}), {"_id": 0}
    ).sort("created_at", 1).to_list(100)


async def _doc_sources(db: AsyncIOMotorDatabase, client_id: str, module: str, product_id: Optional[str] = None) -> List[Dict[str, Any]]:
    """PDFs anexados ao mesmo pool: não viram linha de tabela, viram contexto
    de leitura para a IA."""
    return await db.ci_sources.find(
        _scope(client_id, module, product_id, active=True, kind="pdf"), {"_id": 0}
    ).sort("created_at", 1).to_list(50)


async def _docs_for_ai(db: AsyncIOMotorDatabase, docs: List[Dict[str, Any]]) -> List[Dict[str, Any]]:
    out = []
    for d in docs[:6]:
        blob = await db.ci_docs_text.find_one({"source_id": d["id"]}, {"_id": 0, "text": 1})
        out.append({
            "arquivo": d["filename"],
            "trecho": (blob or {}).get("text", "")[:6000],
        })
    return out


async def _load_df(db: AsyncIOMotorDatabase, client_id: str, module: str, product_id: Optional[str] = None) -> tuple[pd.DataFrame, List[Dict[str, str]], List[Dict[str, Any]]]:
    sources = await _active_sources(db, client_id, module, product_id)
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


def _summary_for_ai(dash: Dict[str, Any], sources: List[Dict[str, Any]], module: str, docs: Optional[List[Dict[str, Any]]] = None, product: Optional[Dict[str, Any]] = None) -> Dict[str, Any]:
    return {
        "produto": {k: v for k, v in (product or {}).items() if k in ("name", "type", "city", "stage", "typologies", "sizes", "vgv", "period")},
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
        "documentos_anexos": docs or [],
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

    async def _require_product(client_id: str, product_id: Optional[str]) -> str:
        """Nada entra no pool sem produto definido: cada empreendimento tem o
        seu funil, e misturar produtos corrompe toda a leitura."""
        from products import list_products
        if product_id and product_id != "all":
            prod = await db.cms_client_products.find_one(
                {"id": product_id, "client_id": client_id, "is_deleted": {"$ne": True}}, {"_id": 0}
            )
            if not prod:
                raise HTTPException(404, "Produto não encontrado.")
            return product_id
        products = await list_products(db, client_id)
        if len(products) == 1:
            return products[0]["id"]
        raise HTTPException(400, "Escolha o produto antes de enviar o arquivo.")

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
    async def intel_upload(module: str, file: UploadFile = File(...), product_id: Optional[str] = Query(None),
                           user: Dict = Depends(client_dep)):
        if module not in MODULES:
            raise HTTPException(404, "Módulo inválido")
        raw = await file.read()
        if len(raw) > MAX_UPLOAD_BYTES:
            raise HTTPException(413, "Arquivo acima de 25MB.")
        name = (file.filename or "").lower()
        if not re.search(r"\.(xlsx|xls|csv|txt|pdf)$", name):
            raise HTTPException(400, "Formatos aceitos: .xlsx, .xls, .csv ou .pdf")

        client_id = _cid(user)
        product_id = await _require_product(client_id, product_id)
        source_id = str(uuid.uuid4())
        ext = (file.filename or "x.csv").rsplit(".", 1)[-1].lower()
        is_pdf = name.endswith(".pdf")

        if is_pdf:
            from research_reader import extract_pdf_text
            text = extract_pdf_text(raw)
            if len(text) < 200:
                raise HTTPException(400, "Não consegui extrair texto deste PDF — ele parece ser só imagem (digitalizado).")
            rows, columns = [], []
        else:
            df = parse_table(file.filename, raw)
            if df.empty:
                raise HTTPException(400, "A planilha está vazia.")
            rows, columns = dataframe_to_rows(df)
            if not rows:
                raise HTTPException(400, "Nenhuma linha com conteúdo foi encontrada.")

        path = f"places-cms/intel/{client_id}/{source_id}.{ext}"
        stored = put_object(path, raw, file.content_type or "application/octet-stream")

        doc = {
            "id": source_id,
            "client_id": client_id,
            "product_id": product_id,
            "module": module,
            "kind": "pdf" if is_pdf else "table",
            "filename": file.filename,
            "storage_path": stored["path"],
            "content_type": file.content_type or "application/octet-stream",
            "size": len(raw),
            "rows": len(rows),
            "chars": len(text) if is_pdf else 0,
            "columns": columns,
            "active": True,
            "is_deleted": False,
            "uploaded_by": user.get("email") or "cliente",
            "created_at": datetime.now(timezone.utc).isoformat(),
        }
        await db.ci_sources.insert_one(dict(doc))
        if is_pdf:
            await db.ci_docs_text.insert_one({"id": str(uuid.uuid4()), "source_id": source_id, "client_id": client_id, "text": text})
        else:
            await db.ci_rows.insert_many([
                {"id": str(uuid.uuid4()), "source_id": source_id, "client_id": client_id,
                 "product_id": product_id, "module": module, "data": r}
                for r in rows
            ])
        doc.pop("_id", None)
        return doc

    @router.get("/intel/{module}/sources")
    async def intel_sources(module: str, product_id: Optional[str] = Query(None), user: Dict = Depends(client_dep)):
        return await db.ci_sources.find(
            _scope(_cid(user), module, product_id), {"_id": 0}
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
                        headers={"Content-Disposition": content_disposition(src["filename"], inline=False)})

    @router.get("/intel/{module}/dashboard")
    async def intel_dashboard(module: str, product_id: Optional[str] = Query(None), user: Dict = Depends(client_dep)):
        if module not in MODULES:
            raise HTTPException(404, "Módulo inválido")
        client_id = _cid(user)
        df, cols, sources = await _load_df(db, client_id, module, product_id)
        docs = await _doc_sources(db, client_id, module, product_id)
        if df.empty:
            return {"empty": True, "sources": sources, "docs": docs, "recommended": RECOMMENDED.get(module, []),
                    "fingerprint": "", "kpis": [], "charts": []}
        dash = build_dashboard(df, cols, module)
        dash["sources"] = sources
        dash["docs"] = docs
        dash["fingerprint"] = _fingerprint(sources + docs, dash["rows"])
        dash["empty"] = False
        dash.pop("profiles", None)
        return dash

    async def _run_insight_job(key: str, **kwargs):
        from insight_engine import generate_deep_insights
        try:
            out = await generate_deep_insights(db, **kwargs)
            await db.ci_insight_jobs.update_one(
                {"key": key}, {"$set": {"status": "error" if out.get("error") else "done",
                                        "error": out.get("error", ""),
                                        "finished_at": datetime.now(timezone.utc).isoformat()}})
        except Exception as exc:
            logger.exception("Falha na análise profunda")
            await db.ci_insight_jobs.update_one(
                {"key": key}, {"$set": {"status": "error", "error": str(exc)[:300],
                                        "finished_at": datetime.now(timezone.utc).isoformat()}})

    async def _job_state(client_id: str, module: str, product_id: Optional[str]) -> Dict[str, Any]:
        job = await db.ci_insight_jobs.find_one(
            {"client_id": client_id, "module": module, "product_id": product_id or ""}, {"_id": 0}
        )
        if not job:
            return {"generating": False, "job_error": ""}
        return {"generating": job.get("status") == "running", "job_error": job.get("error", "")}

    @router.post("/intel/{module}/insights")
    async def intel_insights(module: str, background: BackgroundTasks, payload: Optional[Dict] = None,
                             product_id: Optional[str] = Query(None), user: Dict = Depends(client_dep)):
        if module not in MODULES:
            raise HTTPException(404, "Módulo inválido")
        client_id = _cid(user)
        df, cols, sources = await _load_df(db, client_id, module, product_id)
        docs = await _doc_sources(db, client_id, module, product_id)
        if df.empty and not docs:
            raise HTTPException(400, "Nenhuma fonte ativa neste módulo.")
        product = await db.cms_client_products.find_one({"id": product_id, "client_id": client_id}, {"_id": 0}) if product_id and product_id != "all" else None
        dash = build_dashboard(df, cols, module) if not df.empty else {"rows": 0, "kpis": [], "charts": []}
        fp = _fingerprint(sources + docs, dash.get("rows", 0))
        summary = _summary_for_ai(dash, sources, module, await _docs_for_ai(db, docs), product)
        pid = (product_id or "") if product_id != "all" else ""
        key = f"{client_id}:{module}:{pid}:{fp}"
        await db.ci_insight_jobs.update_one({"key": key}, {"$set": {
            "key": key, "client_id": client_id, "module": module, "product_id": pid, "fingerprint": fp,
            "status": "running", "error": "", "started_at": datetime.now(timezone.utc).isoformat()}}, upsert=True)
        background.add_task(
            _run_insight_job, key, client_id=client_id, module=module,
            module_label=MODULES.get(module, module), summary=summary, fingerprint=fp, product_id=pid,
            campaign_id=str((payload or {}).get("campaign_id") or ""),
            force=bool((payload or {}).get("force")), get_object=get_object,
        )
        return {"status": "processing", "fingerprint": fp, "insights": []}

    @router.get("/intel/{module}/insight-history")
    async def intel_insight_history(module: str, product_id: Optional[str] = Query(None),
                                    user: Dict = Depends(client_dep)):
        """Memória analítica: o que foi lido antes, para medir o que mudou."""
        from insight_engine import insight_history
        return {"runs": await insight_history(db, _cid(user), module,
                                              (product_id or "") if product_id != "all" else "")}

    @router.get("/intel/{module}/insights")
    async def intel_insights_cached(module: str, product_id: Optional[str] = Query(None), user: Dict = Depends(client_dep)):
        client_id = _cid(user)
        df, cols, sources = await _load_df(db, client_id, module, product_id)
        docs = await _doc_sources(db, client_id, module, product_id)
        if df.empty and not docs:
            return {"insights": [], "stale": False}
        dash = build_dashboard(df, cols, module) if not df.empty else {"rows": 0}
        fp = _fingerprint(sources + docs, dash.get("rows", 0))
        scope = _scope(client_id, module, product_id)
        scope.pop("is_deleted", None)
        state = await _job_state(client_id, module, (product_id or "") if product_id != "all" else "")
        doc = await db.ci_insights.find_one({**scope, "fingerprint": fp}, {"_id": 0})
        if doc:
            return {**doc, "stale": False, **state}
        last = await db.ci_insights.find_one(scope, {"_id": 0}, sort=[("created_at", -1)])
        return {**(last or {"insights": []}), "stale": bool(last), **state}

    @router.get("/intel/overview")
    async def intel_overview(product_id: Optional[str] = Query(None), user: Dict = Depends(client_dep)):
        """Dashboard Geral — cruza TODAS as etapas: audiência → contatos →
        leads no CRM → visitas → compradores, mais sustentação e pesquisas."""
        client_id = _cid(user)
        out: Dict[str, Any] = {"modules": {}, "funnel": [], "kpis": [], "cross": [], "purpose": PURPOSE}
        dashes: Dict[str, Dict[str, Any]] = {}
        for module in MODULES:
            df, cols, sources = await _load_df(db, client_id, module, product_id)
            if df.empty:
                out["modules"][module] = {"rows": 0, "sources": 0, "label": MODULES[module], "in_funnel": module in FUNNEL_ORDER}
                continue
            dash = build_dashboard(df, cols, module)
            dashes[module] = dash
            out["modules"][module] = {
                "rows": dash["rows"], "sources": len(sources), "label": MODULES[module],
                "in_funnel": module in FUNNEL_ORDER,
                "kpis": dash["kpis"][:5], "conversions": dash.get("conversions", 0),
                "top_chart": next((c for c in dash["charts"] if c["type"] in ("pie", "bar")), None),
            }

        def rows_of(m):
            return out["modules"].get(m, {}).get("rows", 0)

        audiencia = rows_of("audiencia")
        # Em audiência, a métrica de topo é alcance/impressões, não nº de linhas.
        for key in ("Alcance total", "Impressões"):
            for k in dashes.get("audiencia", {}).get("kpis", []):
                if k["label"].lower().startswith(key.split()[0].lower()):
                    audiencia = max(audiencia, int(float(k["value"] or 0)))
        contatos, leads, visitas = rows_of("contatos"), rows_of("leads"), rows_of("visitas")
        vendas = rows_of("compradores") or out["modules"].get("visitas", {}).get("conversions", 0)

        stages = [
            ("Audiência alcançada", audiencia, "audiencia"),
            ("Contatos gerais", contatos, "contatos"),
            ("Leads no CRM", leads, "leads"),
            ("Visitas agendadas", visitas, "visitas"),
            ("Compradores", vendas, "compradores"),
        ]
        filled = [s for s in stages if s[1]]
        base = filled[0][1] if filled else 1
        if len(filled) >= 2:
            out["funnel"] = [
                {"stage": name, "value": value, "module": mod, "rate": round(100 * value / base, 2)}
                for name, value, mod in filled
            ]

        invest = 0.0
        for dash in dashes.values():
            for k in dash.get("kpis", []):
                if k["label"] == "Investimento total":
                    invest += float(k["value"] or 0)
        vgv, ticket = 0.0, 0.0
        for k in dashes.get("compradores", {}).get("kpis", []):
            if k["label"] in ("VGV realizado", "Volume total"):
                vgv = float(k["value"] or 0)
            if k["label"] in ("Preço médio de venda", "Ticket médio"):
                ticket = float(k["value"] or 0)

        def pct(part, whole):
            """Só devolve percentual quando a comparação faz sentido: base maior
            que a parte. Acima disso, os arquivos são de períodos diferentes e o
            número viraria mentira."""
            if not whole or part > whole:
                return None
            return f"{round(100 * part / whole, 1)}%".replace(".", ",")

        K = out["kpis"].append
        leads_totais = (contatos or 0) + (leads or 0)
        # Volumes de cada etapa, sempre com número E percentual da etapa anterior.
        if audiencia:
            K({"label": "Audiência impactada", "value": audiencia, "format": "int", "icon": "megaphone", "tone": "cyan",
               "hint": "público alcançado pelas campanhas no período"})
        if leads_totais:
            K({"label": "Leads totais captados", "value": leads_totais, "format": "int", "icon": "database", "tone": "orange",
               "hint": (f"{pct(leads_totais, audiencia)} da audiência impactada" if audiencia else "contatos gerais + leads no CRM")})
        if leads:
            K({"label": "Leads enviados ao CRM", "value": leads, "format": "int", "icon": "target", "tone": "yellow",
               "hint": pct(leads, leads_totais) and f"{pct(leads, leads_totais)} dos leads captados viraram card no CRM"})
        if visitas:
            K({"label": "Leads que agendaram visita", "value": visitas, "format": "int", "icon": "home", "tone": "cyan",
               "hint": pct(visitas, leads) and f"{pct(visitas, leads)} dos leads do CRM agendaram"})
        if vendas:
            conv_hint = " e ".join([h for h in (
                pct(vendas, leads) and f"{pct(vendas, leads)} dos leads do CRM",
                pct(vendas, visitas) and f"{pct(vendas, visitas)} das visitas",
            ) if h]) or "arquivos de períodos diferentes — comparar com cautela"
            K({"label": "Leads convertidos em venda", "value": vendas, "format": "int", "icon": "trending-up", "tone": "emerald",
               "hint": conv_hint})
        if ticket:
            K({"label": "Ticket médio de venda", "value": ticket, "format": "currency", "icon": "banknote", "tone": "yellow",
               "hint": "preço médio praticado nas vendas do período"})
        if vgv:
            K({"label": "VGV realizado", "value": vgv, "format": "currency", "icon": "banknote", "tone": "emerald",
               "hint": f"{vendas} venda(s) registrada(s)" if vendas else None})
        if invest:
            K({"label": "Investimento em mídia", "value": invest, "format": "currency", "icon": "megaphone", "tone": "rose",
               "hint": (f"{pct(invest, vgv)} do VGV realizado" if vgv else None)})
            if leads: K({"label": "CPL — custo por lead no CRM", "value": invest / leads, "format": "currency", "icon": "calculator", "tone": "cyan"})
            if visitas: K({"label": "Custo por visita agendada", "value": invest / visitas, "format": "currency", "icon": "home", "tone": "yellow"})
            if vendas: K({"label": "CAC — custo por venda", "value": invest / vendas, "format": "currency", "icon": "target", "tone": "orange"})
            if vgv: K({"label": "ROAS — retorno sobre mídia", "value": round(vgv / invest, 2), "format": "decimal", "icon": "trending-up", "tone": "emerald",
                       "hint": "reais de VGV para cada real investido"})
        for a, b, label in (
            ("audiencia", "contatos", "Audiência → contato"),
            ("contatos", "leads", "Contato → lead no CRM"),
            ("leads", "visitas", "Lead → visita"),
            ("visitas", "compradores", "Visita → venda"),
            ("leads", "compradores", "Lead → venda"),
        ):
            va = {"audiencia": audiencia, "contatos": contatos, "leads": leads, "visitas": visitas, "compradores": vendas}
            if va[a] and va[b]:
                out["cross"].append({"label": label, "value": round(100 * va[b] / va[a], 2), "format": "percent"})

        out["total_rows"] = sum(m.get("rows", 0) for m in out["modules"].values())
        out["fingerprint"] = hashlib.sha256(json.dumps(
            {"p": product_id or "all", **{m: v.get("rows", 0) for m, v in out["modules"].items()}}, sort_keys=True).encode()).hexdigest()
        return out

    @router.post("/intel/cross-insights")
    async def intel_overview_insights(background: BackgroundTasks, payload: Optional[Dict] = None,
                                      product_id: Optional[str] = Query(None),
                                      user: Dict = Depends(client_dep)):
        """Insights de CRUZAMENTO: a IA lê todas as etapas juntas e procura
        padrões que nenhum módulo isolado revela."""
        client_id = _cid(user)
        summary: Dict[str, Any] = {"etapas": {}, "funil": [], "taxas": [], "documentos": []}
        for module in MODULES:
            df, cols, _s = await _load_df(db, client_id, module, product_id)
            docs = await _doc_sources(db, client_id, module, product_id)
            if docs:
                summary["documentos"] += [{**d, "etapa": MODULES[module]} for d in await _docs_for_ai(db, docs)]
            if df.empty:
                continue
            dash = build_dashboard(df, cols, module)
            summary["etapas"][MODULES[module]] = {
                "papel_no_funil": PURPOSE.get(module, {}).get("role", ""),
                "registros": dash["rows"],
                "kpis": dash["kpis"],
                "distribuicoes": [{"titulo": c["title"], "dados": c["data"][:10]} for c in dash["charts"] if c["type"] in ("pie", "bar")][:8],
            }
        if not summary["etapas"]:
            raise HTTPException(400, "Nenhuma fonte ativa em nenhuma etapa do funil.")
        if product_id and product_id != "all":
            summary["produto"] = await db.cms_client_products.find_one({"id": product_id, "client_id": client_id}, {"_id": 0})
        ov = await intel_overview(product_id, user)  # reaproveita o cálculo do funil
        summary["funil"] = ov["funnel"]
        summary["taxas"] = ov["cross"]
        summary["kpis_gerais"] = ov["kpis"]
        fp = ov["fingerprint"]
        pid = (product_id or "") if product_id != "all" else ""
        key = f"{client_id}:geral:{pid}:{fp}"
        await db.ci_insight_jobs.update_one({"key": key}, {"$set": {
            "key": key, "client_id": client_id, "module": "geral", "product_id": pid, "fingerprint": fp,
            "status": "running", "error": "", "started_at": datetime.now(timezone.utc).isoformat()}}, upsert=True)
        background.add_task(
            _run_insight_job, key, client_id=client_id, module="geral",
            module_label="FUNIL COMPLETO (cruzamento de todas as etapas)", summary=summary, fingerprint=fp,
            product_id=pid, campaign_id=str((payload or {}).get("campaign_id") or ""),
            force=bool((payload or {}).get("force")), cross=True, get_object=get_object,
        )
        return {"status": "processing", "fingerprint": fp, "insights": []}

    @router.get("/intel/cross-insights")
    async def intel_overview_insights_cached(product_id: Optional[str] = Query(None), user: Dict = Depends(client_dep)):
        client_id = _cid(user)
        ov = await intel_overview(product_id, user)
        scope = _scope(client_id, "geral", product_id)
        state = await _job_state(client_id, "geral", (product_id or "") if product_id != "all" else "")
        doc = await db.ci_insights.find_one({**scope, "fingerprint": ov["fingerprint"]}, {"_id": 0})
        if doc:
            return {**doc, "stale": False, **state}
        last = await db.ci_insights.find_one(scope, {"_id": 0}, sort=[("created_at", -1)])
        return {**(last or {"insights": []}), "stale": bool(last), **state}

    @router.get("/intel/purpose")
    async def intel_purpose(user: Dict = Depends(client_dep)):
        return {"purpose": PURPOSE, "funnel_order": FUNNEL_ORDER, "modules": MODULES}



def register_intel_admin_routes(admin_router: APIRouter, db: AsyncIOMotorDatabase, admin_dep, put_object):
    """A equipe Places também pode subir planilhas em nome do cliente."""

    @admin_router.post("/intel/{client_id}/{module}/upload")
    async def admin_intel_upload(client_id: str, module: str, file: UploadFile = File(...),
                                 product_id: str = Form(...), user: Dict = Depends(admin_dep)):
        if module not in MODULES:
            raise HTTPException(404, "Módulo inválido")
        raw = await file.read()
        if len(raw) > MAX_UPLOAD_BYTES:
            raise HTTPException(413, "Arquivo acima de 25MB.")
        prod = await db.cms_client_products.find_one({"id": product_id, "client_id": client_id, "is_deleted": {"$ne": True}}, {"_id": 0})
        if not prod:
            raise HTTPException(404, "Produto não encontrado para este cliente.")
        name = (file.filename or "").lower()
        is_pdf = name.endswith(".pdf")
        text = ""
        if is_pdf:
            from research_reader import extract_pdf_text
            text = extract_pdf_text(raw)
            if len(text) < 200:
                raise HTTPException(400, "PDF sem texto extraível (parece digitalizado).")
            rows, columns = [], []
        else:
            df = parse_table(file.filename, raw)
            rows, columns = dataframe_to_rows(df)
            if not rows:
                raise HTTPException(400, "Nenhuma linha com conteúdo foi encontrada.")
        source_id = str(uuid.uuid4())
        ext = (file.filename or "x.csv").rsplit(".", 1)[-1].lower()
        stored = put_object(f"places-cms/intel/{client_id}/{source_id}.{ext}", raw, file.content_type or "application/octet-stream")
        doc = {
            "id": source_id, "client_id": client_id, "product_id": product_id, "module": module,
            "kind": "pdf" if is_pdf else "table", "filename": file.filename,
            "storage_path": stored["path"], "content_type": file.content_type or "application/octet-stream",
            "size": len(raw), "rows": len(rows), "chars": len(text), "columns": columns,
            "active": True, "is_deleted": False,
            "uploaded_by": f"places:{user.get('email')}", "created_at": datetime.now(timezone.utc).isoformat(),
        }
        await db.ci_sources.insert_one(dict(doc))
        if is_pdf:
            await db.ci_docs_text.insert_one({"id": str(uuid.uuid4()), "source_id": source_id, "client_id": client_id, "text": text})
        else:
            await db.ci_rows.insert_many([
                {"id": str(uuid.uuid4()), "source_id": source_id, "client_id": client_id,
                 "product_id": product_id, "module": module, "data": r}
                for r in rows
            ])
        doc.pop("_id", None)
        return doc

    @admin_router.get("/intel/{client_id}/sources")
    async def admin_intel_sources(client_id: str, user: Dict = Depends(admin_dep)):
        return await db.ci_sources.find({"client_id": client_id, "is_deleted": {"$ne": True}}, {"_id": 0}).sort("created_at", -1).to_list(300)
