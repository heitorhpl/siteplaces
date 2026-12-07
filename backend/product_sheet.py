"""
Ficha do produto imobiliário — tudo por seleção.

O catálogo abaixo é a fonte única: define as seções da ficha, os campos e as
opções de cada campo. O frontend monta a ficha a partir daqui, então nada é
digitado à toa e o dado chega padronizado (o que mantém os gráficos somáveis
entre produtos).
"""
from __future__ import annotations

from typing import Any, Dict, List

from fastapi import APIRouter, Depends

UF_LIST = ["GO", "DF", "SP", "MG", "BA", "RJ", "PR", "SC", "RS", "MT", "MS", "TO", "PA", "CE", "PE", "ES", "AM", "MA", "PI", "RN", "PB", "AL", "SE", "RO", "AC", "AP", "RR"]

SHEET: List[Dict[str, Any]] = [
    {
        "id": "identificacao", "title": "Identificação", "icon": "building",
        "fields": [
            {"key": "name", "label": "Nome do produto", "type": "text", "required": True, "placeholder": "Residencial Jardim Europa"},
            {"key": "status", "label": "Situação", "type": "select", "options": ["Ativo", "Inativo"], "default": "Ativo"},
            {"key": "developer", "label": "Incorporadora / construtora", "type": "text"},
            {"key": "type", "label": "Tipo de produto", "type": "select", "options": [
                "Vertical Residencial", "Horizontal Residencial", "Loteamento", "Condomínio de Chácaras",
                "Comercial / Salas", "Galpão / Logístico", "Multiuso", "Hotelaria / Short stay",
                "Marca institucional", "Linha de serviço", "Carteira / multi-produto",
            ]},
            {"key": "segment", "label": "Padrão / segmento", "type": "select", "options": [
                "Econômico (MCMV)", "Médio", "Médio-alto", "Alto padrão", "Altíssimo padrão", "Comercial", "Investimento",
            ]},
            {"key": "stage", "label": "Momento comercial", "type": "select", "options": [
                "Pré-lançamento", "Lançamento", "Vendas em andamento", "Remanescente", "Entregue", "Encerrado",
            ]},
            {"key": "city", "label": "Cidade", "type": "select-creatable", "options": [
                "Goiânia/GO", "Aparecida de Goiânia/GO", "Senador Canedo/GO", "Trindade/GO", "Anápolis/GO",
                "Caldas Novas/GO", "Rio Verde/GO", "Catalão/GO", "Brasília/DF", "Uberlândia/MG", "Outra",
            ]},
            {"key": "uf", "label": "UF", "type": "select", "options": UF_LIST},
            {"key": "region", "label": "Região da cidade", "type": "select", "options": [
                "Centro", "Setor Bueno / Marista", "Jardim Goiás", "Setor Oeste", "Alphaville / Jardins",
                "Norte", "Sul", "Leste", "Oeste", "Região metropolitana", "Interior",
            ]},
            {"key": "address", "label": "Endereço do empreendimento", "type": "text"},
        ],
    },
    {
        "id": "produto", "title": "O produto", "icon": "layers",
        "fields": [
            {"key": "typologies", "label": "Tipologias", "type": "multiselect", "options": [
                "Studio", "1 quarto", "2 quartos", "3 quartos", "4 quartos", "5+ quartos",
                "Cobertura", "Garden", "Duplex", "Loja", "Sala comercial", "Lote",
            ]},
            {"key": "sizes", "label": "Faixas de metragem", "type": "multiselect", "options": [
                "até 40m²", "40–60m²", "60–80m²", "80–100m²", "100–150m²", "150–250m²", "acima de 250m²",
            ]},
            {"key": "suites", "label": "Suítes", "type": "multiselect", "options": ["sem suíte", "1 suíte", "2 suítes", "3 suítes", "4+ suítes"]},
            {"key": "parking", "label": "Vagas", "type": "multiselect", "options": ["sem vaga", "1 vaga", "2 vagas", "3 vagas", "4+ vagas"]},
            {"key": "units", "label": "Total de unidades", "type": "select-creatable", "options": ["até 50", "51 a 100", "101 a 200", "201 a 400", "acima de 400"]},
            {"key": "towers", "label": "Torres", "type": "select", "options": ["1", "2", "3", "4", "5 ou mais", "não se aplica"]},
            {"key": "floors", "label": "Pavimentos", "type": "select", "options": ["até 4", "5 a 10", "11 a 20", "21 a 30", "acima de 30", "não se aplica"]},
            {"key": "units_per_floor", "label": "Unidades por andar", "type": "select", "options": ["1", "2", "3", "4", "5 ou mais", "não se aplica"]},
        ],
    },
    {
        "id": "comercial", "title": "Comercial", "icon": "banknote",
        "fields": [
            {"key": "price_range", "label": "Faixa de preço", "type": "select", "options": [
                "até R$ 300 mil", "R$ 300 a 500 mil", "R$ 500 a 800 mil", "R$ 800 mil a R$ 1,2 mi",
                "R$ 1,2 a 2 mi", "R$ 2 a 4 mi", "acima de R$ 4 mi",
            ]},
            {"key": "ticket", "label": "Ticket médio", "type": "select-creatable", "options": [
                "R$ 250.000", "R$ 400.000", "R$ 600.000", "R$ 850.000", "R$ 1.200.000", "R$ 2.000.000",
            ]},
            {"key": "vgv", "label": "VGV", "type": "select-creatable", "options": [
                "até R$ 50 mi", "R$ 50 a 100 mi", "R$ 100 a 200 mi", "R$ 200 a 400 mi", "acima de R$ 400 mi",
            ]},
            {"key": "entry_range", "label": "Entrada praticada", "type": "select", "options": [
                "até 5%", "5 a 10%", "10 a 20%", "20 a 30%", "acima de 30%",
            ]},
            {"key": "payment_terms", "label": "Condições de pagamento", "type": "multiselect", "options": [
                "Financiamento bancário", "Direto com a construtora", "MCMV / Casa Verde e Amarela",
                "FGTS", "Parcelamento até as chaves", "Parcelas pós-chaves", "Permuta", "À vista com desconto",
            ]},
            {"key": "sales_channels", "label": "Canais de venda", "type": "multiselect", "options": [
                "Equipe própria", "Imobiliárias parceiras", "Stand / plantão", "Corretor autônomo",
                "Portais (ZAP, VivaReal, Órulo)", "WhatsApp / atendimento digital", "Showroom em shopping",
            ]},
            {"key": "crm", "label": "CRM utilizado", "type": "select", "options": [
                "CV CRM", "Facilita", "Salesforce", "Anapro", "Sienge", "UAU", "Mega", "HubSpot", "Planilha", "Outro",
            ]},
        ],
    },
    {
        "id": "posicionamento", "title": "Posicionamento", "icon": "target",
        "fields": [
            {"key": "purpose", "label": "Finalidade da compra", "type": "multiselect", "options": [
                "Moradia principal", "Segunda moradia", "Investimento para renda", "Investimento para revenda", "Uso misto",
            ]},
            {"key": "target_audience", "label": "Público-alvo", "type": "multiselect", "options": [
                "Primeiro imóvel", "Casal sem filhos", "Família com filhos pequenos", "Família com filhos adolescentes",
                "Casal maduro / ninho vazio", "Solteiro / morar sozinho", "Investidor pessoa física",
                "Investidor pessoa jurídica", "Profissional liberal", "Servidor público", "Agronegócio",
            ]},
            {"key": "differentials", "label": "Diferenciais de venda", "type": "multiselect", "options": [
                "Localização consolidada", "Vista permanente", "Metragem acima da concorrência", "Planta flexível",
                "Preço por m² competitivo", "Entrega rápida", "Marca da construtora", "Área verde no entorno",
                "Proximidade de escolas", "Proximidade de shopping", "Acesso a eixo viário", "Unidades por andar reduzidas",
            ]},
            {"key": "leisure", "label": "Lazer e infraestrutura", "type": "multiselect", "options": [
                "Piscina adulto", "Piscina infantil", "Academia", "Salão de festas", "Espaço gourmet", "Playground",
                "Brinquedoteca", "Quadra poliesportiva", "Quadra de beach tennis", "Coworking", "Pet place",
                "Sauna", "SPA", "Rooftop", "Cinema", "Bicicletário", "Lavanderia coletiva", "Portaria 24h",
            ]},
            {"key": "sustainability", "label": "Sustentabilidade e tecnologia", "type": "multiselect", "options": [
                "Energia solar", "Reuso de água", "Medição individualizada", "Carregador para elétricos",
                "Automação residencial", "Fechadura digital", "Infraestrutura de fibra", "Selo ambiental",
            ]},
        ],
    },
    {
        "id": "obra", "title": "Obra e prazos", "icon": "hard-hat",
        "fields": [
            {"key": "construction_status", "label": "Estágio da obra", "type": "select", "options": [
                "Na planta", "Fundação", "Estrutura", "Alvenaria", "Acabamento", "Obra concluída", "Entregue",
            ]},
            {"key": "construction_pct", "label": "Percentual executado", "type": "select", "options": [
                "0 a 10%", "10 a 25%", "25 a 50%", "50 a 75%", "75 a 90%", "90 a 100%",
            ]},
            {"key": "period", "label": "Período de lançamento", "type": "select-creatable", "options": ["2026", "2027", "2028", "2029", "2030"]},
            {"key": "delivery_period", "label": "Previsão de entrega", "type": "select-creatable", "options": ["2026", "2027", "2028", "2029", "2030", "2031"]},
            {"key": "builder", "label": "Construtora responsável", "type": "text"},
        ],
    },
    {
        "id": "operacao", "title": "Operação com a Places", "icon": "folder",
        "fields": [
            {"key": "drive_folder_url", "label": "Pasta do Google Drive (link compartilhado)", "type": "text",
             "placeholder": "https://drive.google.com/drive/folders/..."},
            {"key": "clickup_list_id", "label": "Lista do ClickUp (ID)", "type": "text", "placeholder": "901234567"},
            {"key": "notes", "label": "Observações", "type": "textarea"},
        ],
    },
]

FIELD_KEYS = [f["key"] for section in SHEET for f in section["fields"]]


def register_product_sheet_routes(router: APIRouter, client_dep):
    @router.get("/intel/products/sheet")
    async def product_sheet(user: Dict = Depends(client_dep)):
        return {"sections": SHEET}
