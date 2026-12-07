"""
Mapeamento de tendências WGSN × dados do cliente.

A WGSN publica, a cada ano, os perfis de consumidor do futuro (Future Consumer)
com dois anos de antecedência. Aqui esses perfis viram régua: a plataforma
cruza cada tendência com o que as planilhas do cliente mostram (compradores,
leads, visitas, pesquisas) e aponta onde o produto está alinhado, onde está em
tensão com o comportamento que vem — e o que fazer com isso no mercado
imobiliário.

Catálogo curado a partir dos relatórios Future Consumer 2027 e 2028 da WGSN.
Anos novos entram por aqui ou pelo PDF do próprio relatório, lido na
Leitura de Pesquisa.
"""
from __future__ import annotations

import hashlib
import json
import logging
import os
import re
import uuid
from datetime import datetime, timezone
from typing import Any, Dict, List, Optional

from fastapi import APIRouter, Depends, HTTPException
from motor.motor_asyncio import AsyncIOMotorDatabase

logger = logging.getLogger(__name__)

TREND_YEARS: List[Dict[str, Any]] = [
    {
        "year": 2027,
        "source": "WGSN Future Consumer 2027",
        "thesis": "O ano da coexistência de polaridades: online e offline, razão e espiritualidade, conforto e desconforto convivem no mesmo consumidor.",
        "context": "Para o mercado imobiliário brasileiro, 2027 chega com o comprador mais cético com excesso de estímulo e mais exigente por autonomia. Lançamento que grita desconto perde para produto que entrega controle, privacidade e previsibilidade.",
        "trends": [
            {
                "id": "privacy_keepers",
                "name": "Privacy Keepers",
                "pt": "Guardiões da privacidade",
                "summary": "Reagem à cultura da superexposição: protegem saúde mental, dados pessoais e repertório cultural. Ceticismo tecnológico vira forma de recuperar autonomia.",
                "drivers": ["Simplicidade", "Segurança", "Exclusividade", "Dado sob controle"],
                "real_estate": [
                    "Privacidade virando atributo de produto: menos unidades por andar, hall privativo, elevador com acesso restrito",
                    "Acústica e isolamento entre unidades como argumento de venda, não detalhe técnico",
                    "Portaria e controle de acesso explicados com transparência sobre o que é coletado",
                    "Campanha que pede menos dado no formulário converte mais nesse perfil",
                ],
                "data_hooks": ["motivo de compra", "faixa de renda", "canal de origem", "objeções sobre segurança e vizinhança"],
            },
            {
                "id": "conventionalists",
                "name": "Conventionalists",
                "pt": "Convencionalistas",
                "summary": "Rejeitam a cultura do esforço excessivo. Buscam ritmo mais lento, natureza e tradição como conforto num mundo imprevisível. Avaliam tudo por Return on Energy (ROE): vale a energia que custa?",
                "drivers": ["Ritmo lento", "Natureza", "Tradição", "Return on Energy"],
                "real_estate": [
                    "Áreas verdes e vista de verde deixam de ser lazer e viram saúde — precificar como tal",
                    "Plantas que reduzem manutenção e atrito do dia a dia (lavanderia funcional, depósito, entrada de serviço)",
                    "Bairro consolidado e tradicional ganha de bairro em formação para esse perfil",
                    "Jornada de compra curta: cada etapa a mais no funil custa energia e derruba conversão",
                ],
                "data_hooks": ["bairro", "idade", "tempo de decisão", "finalidade morar/investir"],
            },
            {
                "id": "new_independents",
                "name": "New Independents",
                "pt": "Novos independentes",
                "summary": "Desconfiam de mídia tradicional, governos e informação institucional. Apostam em autossuficiência e confiam em pares e criadores, não em marcas.",
                "drivers": ["Autossuficiência", "Prova social de pares", "Desconfiança institucional", "Conteúdo de criador"],
                "real_estate": [
                    "Depoimento de morador e visita guiada por cliente real supera peça institucional",
                    "Corretor como criador de conteúdo: a confiança migra da marca para a pessoa",
                    "Energia solar, reuso de água e carregador elétrico como autossuficiência, não como ESG",
                    "Transparência radical de obra (câmera ao vivo, cronograma público) reduz objeção de entrega",
                ],
                "data_hooks": ["canal de mídia", "campanha", "profissão", "origem do lead"],
            },
            {
                "id": "energisers",
                "name": "Energisers",
                "pt": "Energizadores",
                "summary": "Tratam entretenimento como direito e usam criatividade contra a seriedade do mundo. Céticos com IA, defendem a funtility — diversão com propósito — para processar o que é pesado.",
                "drivers": ["Diversão com propósito", "Criatividade", "Comunidade", "Ceticismo com IA"],
                "real_estate": [
                    "Lazer que cria encontro real (quadra, salão de jogos, coworking social) acima de SPA parado na planta",
                    "Evento no decorado funciona melhor que mídia paga para esse grupo",
                    "Tom de campanha com humor e cultura local performa acima do padrão aspiracional genérico",
                    "Atendimento por IA precisa se identificar como IA — esse perfil pune o disfarce",
                ],
                "data_hooks": ["idade", "filhos", "lazer mais valorizado", "canal de origem"],
            },
        ],
    },
    {
        "year": 2028,
        "source": "WGSN Future Consumer 2028",
        "thesis": "Mercado fragmentado por valores emocionais, não por demografia. O Índice de Trajetória Emocional da WGSN mostra estresse e medo em alta desde 2015 — e a esperança como única emoção em crescimento consistente.",
        "context": "No imobiliário, isso desloca o eixo do discurso: menos status, mais restauração e previsibilidade. Comprar imóvel volta a ser decisão de segurança emocional, e a marca que entrega calma ganha do que entrega barulho.",
        "trends": [
            {
                "id": "restorers",
                "name": "The Restorers",
                "pt": "Restauradores",
                "summary": "Buscam quietude: reequilíbrio e presença num mundo hiperdigital. Não são anti-tecnologia — querem tecnologia invisível ou intencional. Valorizam o tátil, a marca do feito à mão e pagam mais por ofício e procedência verificável.",
                "drivers": ["Quietude", "Materialidade", "Procedência", "Tecnologia invisível"],
                "real_estate": [
                    "Acabamento com matéria real (madeira, pedra, cimento queimado) vira argumento de preço",
                    "Projeto de iluminação e conforto térmico acima de automação exibida",
                    "Área de descompressão: terraço, jardim sensorial, espaço sem telas",
                    "Decorado silencioso, sem trilha alta e sem excesso de peça gráfica, converte melhor",
                ],
                "data_hooks": ["ticket", "faixa de renda", "finalidade", "atributo decisivo"],
            },
            {
                "id": "ascendants",
                "name": "The Ascendants",
                "pt": "Ascendentes",
                "summary": "Movidos por progresso e otimização, abraçam IA e são primeiros adotantes de neurotecnologia e vestíveis de foco e desempenho.",
                "drivers": ["Otimização", "Progresso", "IA como aliada", "Alta performance"],
                "real_estate": [
                    "Home office de verdade: planta com sala extra, infraestrutura de rede e fibra redundante",
                    "Academia e espaço de recuperação como infraestrutura de performance",
                    "Simulador de financiamento e proposta digital sem fricção: esse perfil abandona papel",
                    "Investidor dentro deste grupo responde a dado de rentabilidade, não a emoção",
                ],
                "data_hooks": ["profissão", "renda", "investir", "fluxo de pagamento"],
            },
            {
                "id": "keepers",
                "name": "The Keepers",
                "pt": "Protetores",
                "summary": "Protegem o círculo íntimo: família, privacidade e dados. Exigem transparência radical e produto confiável que resolve mais de uma função.",
                "drivers": ["Família", "Transparência radical", "Confiabilidade", "Multifuncionalidade"],
                "real_estate": [
                    "Comprador com filhos quer pediátrico do condomínio: brinquedoteca, segurança de circulação, escola próxima mapeada",
                    "Contrato e cronograma sem letra miúda — transparência vira conversão",
                    "Planta flexível que vira quarto, escritório ou espaço do pai idoso",
                    "Garantia e pós-obra comunicados na venda, não depois da chave",
                ],
                "data_hooks": ["filhos", "estado civil", "finalidade morar", "faixa etária"],
            },
            {
                "id": "challengers",
                "name": "The Challengers",
                "pt": "Contestadores",
                "summary": "Cobram marcas por verdade e autenticidade destemida, usam ironia como ferramenta e pressionam por mudança sistêmica.",
                "drivers": ["Verdade", "Accountability", "Autenticidade", "Pressão sistêmica"],
                "real_estate": [
                    "Promessa de entrega publicada e cumprida: atraso sem aviso vira crise pública",
                    "Perspectiva artística exagerada é punida — fotografia real do estágio da obra converte mais",
                    "Posicionamento sobre cidade, mobilidade e impacto do empreendimento tem retorno comercial",
                    "Reclamação em rede social respondida em horas é prevenção de funil, não SAC",
                ],
                "data_hooks": ["motivo de não compra", "nota de satisfação", "chamados de sustentação"],
            },
        ],
    },
]

TRENDS_SYSTEM = (
    "Você é o head de planejamento estratégico da Places, agência de marketing imobiliário com 38 anos. "
    "Você cruza tendências de comportamento da WGSN com os dados reais do funil do cliente "
    "(audiência, contatos, leads no CRM, visitas, compradores, pesquisas e pós-venda). "
    "Regras: (1) toda afirmação sobre o cliente precisa citar um número que está nos dados enviados; "
    "(2) nunca invente dado — se faltar, diga que falta; (3) tendência sem lastro no dado deve ser marcada "
    "como hipótese a testar; (4) traduza tudo para decisão de produto, comunicação, mídia e vendas no "
    "mercado imobiliário brasileiro; (5) português do Brasil, tom executivo; (6) responda APENAS com JSON válido."
)

TRENDS_SCHEMA = """Responda com este JSON exato:
{
  "headline": "a leitura central do cruzamento em uma frase, com números do cliente",
  "market_context": "3 a 4 frases contextualizando as tendências do ano com o mercado imobiliário do cliente",
  "alignments": [
    {"trend": "nome da tendência", "evidence": "o número do cliente que sustenta", "reading": "por que isso é alinhamento", "confidence": 0-100}
  ],
  "tensions": [
    {"trend": "nome da tendência", "evidence": "o número do cliente que contraria", "risk": "o que se perde se nada mudar", "confidence": 0-100}
  ],
  "insights": [
    {"title": "...", "trend": "tendência de origem", "severity": "oportunidade | atencao | critico | tendencia",
     "confidence": 0-100, "body": "o cruzamento entre a tendência e o dado do cliente, com números",
     "tip": "ação concreta para os próximos 30 dias"}
  ],
  "product_moves": [{"title": "mudança de produto/planta/lazer", "action": "como executar"}],
  "comms_moves": [{"title": "mudança de discurso e peça", "action": "como executar"}],
  "media_moves": [{"title": "mudança de mídia e canal", "action": "como executar"}],
  "watchlist": ["sinal para monitorar nos próximos meses"],
  "data_gaps": ["o que falta nos dados para fechar a leitura"]
}
Gere de 2 a 5 alignments, de 2 a 5 tensions, de 5 a 8 insights e de 2 a 4 itens em cada bloco de moves."""


def catalog_year(year: int) -> Optional[Dict[str, Any]]:
    return next((y for y in TREND_YEARS if int(y["year"]) == int(year)), None)


def register_trend_routes(router: APIRouter, db: AsyncIOMotorDatabase, client_dep):
    """Monta /api/client/trends/* — depende dos helpers de Inteligência."""
    from intelligence import MODULES, PURPOSE, build_dashboard, _load_df, _doc_sources

    def _cid(user: Dict) -> str:
        cid = user.get("id") or user.get("client_id")
        if not cid:
            raise HTTPException(401, "Sessão de cliente inválida")
        return cid

    @router.get("/trends/catalog")
    async def trends_catalog(user: Dict = Depends(client_dep)):
        return {"years": TREND_YEARS}

    async def _client_summary(client_id: str, product_id: Optional[str]) -> Dict[str, Any]:
        summary: Dict[str, Any] = {"etapas": {}, "documentos": []}
        for module in MODULES:
            df, cols, _s = await _load_df(db, client_id, module, product_id)
            if df.empty:
                continue
            dash = build_dashboard(df, cols, module)
            summary["etapas"][MODULES[module]] = {
                "papel_no_funil": PURPOSE.get(module, {}).get("role", ""),
                "registros": dash["rows"],
                "kpis": dash["kpis"],
                "distribuicoes": [{"titulo": c["title"], "dados": c["data"][:10]} for c in dash["charts"] if c["type"] in ("pie", "bar")][:8],
            }
            for d in await _doc_sources(db, client_id, module, product_id):
                summary["documentos"].append({"arquivo": d["filename"], "etapa": MODULES[module]})
        return summary

    @router.post("/trends/cross")
    async def trends_cross(payload: Dict, user: Dict = Depends(client_dep)):
        client_id = _cid(user)
        year = int(payload.get("year") or 0)
        cat = catalog_year(year)
        if not cat:
            raise HTTPException(404, "Ano de tendências não encontrado no catálogo.")
        chosen = payload.get("trends") or [t["id"] for t in cat["trends"]]
        trends = [t for t in cat["trends"] if t["id"] in chosen] or cat["trends"]
        product_id = payload.get("product_id")
        if not product_id or product_id == "all":
            raise HTTPException(400, "Escolha o produto antes de cruzar as tendências.")

        data = await _client_summary(client_id, product_id)
        if not data["etapas"]:
            raise HTTPException(400, "Nenhuma fonte ativa neste produto. Suba uma planilha no funil antes de cruzar tendências.")

        product = await db.cms_client_products.find_one({"id": product_id, "client_id": client_id}, {"_id": 0})
        fp = hashlib.sha256(json.dumps({
            "y": year, "t": sorted(chosen), "p": product_id,
            "rows": {k: v["registros"] for k, v in data["etapas"].items()},
        }, sort_keys=True, default=str).encode()).hexdigest()

        cached = await db.ci_trend_readings.find_one(
            {"client_id": client_id, "product_id": product_id, "fingerprint": fp}, {"_id": 0}
        )
        if cached and not payload.get("force"):
            return cached

        key = os.environ.get("EMERGENT_LLM_KEY")
        if not key:
            raise HTTPException(503, "Motor de IA indisponível (chave não configurada).")
        from emergentintegrations.llm.chat import LlmChat, UserMessage

        chat = LlmChat(
            api_key=key,
            session_id=f"trends-{client_id}-{year}-{fp[:8]}",
            system_message=TRENDS_SYSTEM,
        ).with_model("openai", "gpt-6-luna")

        prompt = (
            f"PRODUTO DO CLIENTE: {json.dumps(product or {}, ensure_ascii=False, default=str)}\n\n"
            f"TENDÊNCIAS {cat['source']} — tese do ano: {cat['thesis']}\n"
            f"Contexto imobiliário do ano: {cat['context']}\n"
            f"{json.dumps(trends, ensure_ascii=False)[:9000]}\n\n"
            f"DADOS REAIS DO FUNIL DESTE PRODUTO:\n{json.dumps(data, ensure_ascii=False, default=str)[:12000]}\n\n"
            f"{TRENDS_SCHEMA}"
        )
        raw = await chat.send_message(UserMessage(text=prompt))
        match = re.search(r"\{.*\}", (raw or "").strip(), re.S)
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
            "year": year,
            "trends": chosen,
            "fingerprint": fp,
            "source": cat["source"],
            "reading": parsed,
            "model": "gpt-6-luna",
            "created_at": datetime.now(timezone.utc).isoformat(),
        }
        await db.ci_trend_readings.update_one(
            {"client_id": client_id, "product_id": product_id, "fingerprint": fp},
            {"$set": dict(doc)}, upsert=True,
        )
        doc.pop("_id", None)
        return doc

    @router.get("/trends/readings")
    async def trends_readings(product_id: Optional[str] = None, year: Optional[int] = None, user: Dict = Depends(client_dep)):
        q: Dict[str, Any] = {"client_id": _cid(user)}
        if product_id and product_id != "all":
            q["product_id"] = product_id
        if year:
            q["year"] = int(year)
        return await db.ci_trend_readings.find(q, {"_id": 0}).sort("created_at", -1).to_list(30)
