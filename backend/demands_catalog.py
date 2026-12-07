"""
Catálogo dos pedidos da Área do Cliente.

Cada tipo de demanda tem o seu formulário próprio e enxuto, com o máximo de
campo em lista de seleção — o cliente escolhe, não digita. A ordem reflete a
frequência real: peça e reunião primeiro.
"""
from __future__ import annotations

from typing import Any, Dict, List

from fastapi import APIRouter, Depends

URGENCIA = {"key": "urgencia", "label": "Urgência", "type": "select", "required": True,
            "options": ["Normal (dentro do prazo de carência)", "Prioritária (justificar)", "Urgente (hoje/amanhã)"]}

DEMAND_TYPES: List[Dict[str, Any]] = [
    {
        "id": "peca", "label": "Demandar Peça/Material", "icon": "image", "order": 1,
        "department": "Produção", "work_front": "Produção",
        "intro": "Peça avulsa ou kit: post, story, anúncio, impresso, vídeo. Quanto mais específico, menos idas e vindas.",
        "fields": [
            {"key": "piece_type", "label": "Tipo de peça", "type": "select", "required": True, "options": [
                "Post feed (imagem única)", "Carrossel", "Story", "Reels / vídeo curto", "Vídeo institucional",
                "Anúncio Meta", "Anúncio Google", "E-mail marketing", "Landing page", "Banner de portal",
                "Outdoor / front-light", "Tapume / placa de obra", "Folder impresso", "Flyer", "Apresentação comercial",
                "Brinde / material de stand", "Papelaria", "Outro",
            ]},
            {"key": "quantidade", "label": "Quantidade", "type": "select", "options": ["1", "2 a 3", "4 a 6", "7 a 10", "mais de 10"]},
            {"key": "objetivo", "label": "Objetivo da peça", "type": "select", "required": True, "options": [
                "Gerar lead", "Agendar visita", "Divulgar lançamento", "Sustentar vendas", "Divulgar condição comercial",
                "Reforço de marca", "Comunicar etapa de obra", "Anunciar evento", "Reposicionar produto",
            ]},
            {"key": "formatos", "label": "Formatos necessários", "type": "multiselect", "options": [
                "Feed 1:1", "Feed 4:5", "Story 9:16", "Reels 9:16", "Paisagem 16:9", "Impresso A4",
                "Impresso A3", "Grande formato", "Web 1920x1080", "Personalizado",
            ]},
            {"key": "canais", "label": "Onde vai ser veiculada", "type": "multiselect", "options": [
                "Instagram", "Facebook", "Google", "YouTube", "TikTok", "WhatsApp", "Portais imobiliários",
                "E-mail", "Site / LP", "Mídia exterior", "Material de stand", "Impresso",
            ]},
            {"key": "tom", "label": "Tom da comunicação", "type": "select", "options": [
                "Institucional", "Comercial / oferta", "Aspiracional", "Informativo", "Celebrativo", "Urgência",
            ]},
            {"key": "oferta", "label": "Tem condição comercial a destacar?", "type": "select", "options": [
                "Não", "Entrada facilitada", "Desconto à vista", "Bônus de decoração", "Parcelas reduzidas",
                "Últimas unidades", "Pré-lançamento com preço de tabela antigo",
            ]},
            URGENCIA,
            {"key": "desired_deadline", "label": "Data desejada", "type": "date"},
            {"key": "description", "label": "Detalhes e referências", "type": "textarea",
             "placeholder": "Links de referência, texto obrigatório, proibições, aprovações já dadas…"},
        ],
    },
    {
        "id": "reuniao", "label": "Demandar Reunião", "icon": "calendar", "order": 2,
        "department": "Atendimento", "work_front": "Reunião",
        "intro": "Alinhamento com o time da Places. Diga a pauta e quem precisa estar.",
        "fields": [
            {"key": "assunto", "label": "Pauta principal", "type": "select", "required": True, "options": [
                "Alinhamento de campanha", "Apresentação de estratégia", "Resultado de mídia", "Aprovação de peças",
                "Planejamento de lançamento", "Revisão de verba", "Pesquisa / inteligência de mercado",
                "Problema a resolver", "Alinhamento de obra e comunicação", "Outro",
            ]},
            {"key": "formato", "label": "Formato", "type": "select", "required": True, "options": [
                "Online (Google Meet)", "Presencial na Places", "Presencial no cliente", "Presencial no stand", "Telefone",
            ]},
            {"key": "duracao", "label": "Duração estimada", "type": "select", "options": ["30 minutos", "1 hora", "1h30", "2 horas", "meio período"]},
            {"key": "participantes_places", "label": "Quem da Places precisa estar", "type": "multiselect", "options": [
                "Atendimento", "Planejamento / Estratégia", "Mídia", "Criação / Branding", "Produção", "Inteligência de dados", "Direção",
            ]},
            {"key": "janela", "label": "Melhor janela", "type": "select", "options": [
                "Manhã (8h–12h)", "Tarde (13h–18h)", "Início da semana", "Fim da semana", "Qualquer horário",
            ]},
            URGENCIA,
            {"key": "desired_deadline", "label": "Data pretendida", "type": "date"},
            {"key": "description", "label": "Contexto da pauta", "type": "textarea"},
        ],
    },
    {
        "id": "acao", "label": "Demandar Ação", "icon": "zap", "order": 3,
        "department": "Atendimento", "work_front": "Ação",
        "intro": "Uma ação pontual dentro da campanha: ativação no stand, disparo, promoção relâmpago, força-tarefa de vendas.",
        "fields": [
            {"key": "tipo_acao", "label": "Tipo de ação", "type": "select", "required": True, "options": [
                "Ativação no stand", "Plantão especial de vendas", "Feirão / mutirão", "Promoção relâmpago",
                "Disparo de WhatsApp para base", "Disparo de e-mail para base", "Ação com corretores parceiros",
                "Ação de indicação (member get member)", "Evento de entrega de chaves", "Visita guiada à obra",
                "Ação em condomínio / empresa", "Ação com influenciador", "Outro",
            ]},
            {"key": "objetivo_acao", "label": "Objetivo da ação", "type": "select", "required": True, "options": [
                "Gerar leads novos", "Reaquecer base antiga", "Acelerar fechamento", "Esgotar últimas unidades",
                "Lotar o stand no fim de semana", "Engajar corretores", "Gerar conteúdo e prova social",
            ]},
            {"key": "publico_acao", "label": "Público da ação", "type": "multiselect", "options": [
                "Leads que não responderam", "Leads que visitaram e não compraram", "Clientes atuais",
                "Corretores parceiros", "Vizinhança do empreendimento", "Público frio de mídia paga", "Base de CRM completa",
            ]},
            {"key": "apoio", "label": "O que a Places precisa providenciar", "type": "multiselect", "options": [
                "Peças de divulgação", "Impulsionamento", "Roteiro e script", "Material impresso",
                "Brindes", "Fotógrafo / videomaker", "Apoio de equipe no local", "Convite digital",
            ]},
            {"key": "periodo_acao", "label": "Quando acontece", "type": "select", "options": [
                "Este fim de semana", "Próxima semana", "Daqui a 15 dias", "Daqui a 30 dias", "Data ainda a definir",
            ]},
            URGENCIA,
            {"key": "desired_deadline", "label": "Data da ação", "type": "date"},
            {"key": "description", "label": "Como a ação funciona", "type": "textarea"},
        ],
    },
    {
        "id": "campanha", "label": "Demandar Campanha", "icon": "rocket", "order": 4,
        "department": "Estratégia", "work_front": "Campanha",
        "intro": "Campanha completa: conceito, peças, mídia e desdobramentos num pacote só.",
        "fields": [
            {"key": "tipo_campanha", "label": "Tipo de campanha", "type": "select", "required": True, "options": [
                "Lançamento", "Pré-lançamento / teaser", "Sustentação de vendas", "Remanescente / últimas unidades",
                "Campanha de obra e evolução", "Campanha institucional da incorporadora", "Data comemorativa",
                "Reposicionamento de produto", "Campanha de entrega",
            ]},
            {"key": "duracao_campanha", "label": "Duração prevista", "type": "select", "options": [
                "15 dias", "30 dias", "60 dias", "90 dias", "6 meses", "contínua",
            ]},
            {"key": "entregaveis", "label": "Entregáveis esperados", "type": "multiselect", "options": [
                "Conceito e assinatura", "Key visual", "Kit de redes sociais", "Vídeo manifesto", "Landing page",
                "Mídia paga", "Mídia exterior", "Material de stand", "E-mail marketing", "Material para corretores",
                "Assessoria de imprensa", "Plano de influenciadores",
            ]},
            {"key": "meta_campanha", "label": "Meta da campanha", "type": "select", "options": [
                "Volume de leads", "Volume de visitas", "Vendas no período", "VGV no período",
                "Reconhecimento de marca", "Esgotar estoque", "Formar lista de espera",
            ]},
            {"key": "verba_campanha", "label": "Verba prevista", "type": "select", "options": [
                "até R$ 30 mil", "R$ 30 a 80 mil", "R$ 80 a 150 mil", "R$ 150 a 300 mil",
                "acima de R$ 300 mil", "definir com a Places",
            ]},
            {"key": "concorrentes", "label": "Concorrentes diretos a considerar", "type": "textarea"},
            URGENCIA,
            {"key": "desired_deadline", "label": "Data de início desejada", "type": "date"},
            {"key": "description", "label": "Contexto da campanha", "type": "textarea"},
        ],
    },
    {
        "id": "estrategia", "label": "Demandar Estratégia", "icon": "compass", "order": 5,
        "department": "Estratégia", "work_front": "Estratégia",
        "intro": "Planejamento: posicionamento, plano de lançamento, revisão de rota, estudo de concorrência.",
        "fields": [
            {"key": "escopo", "label": "O que precisa ser planejado", "type": "select", "required": True, "options": [
                "Plano de lançamento completo", "Plano de sustentação", "Revisão de rota (vendas abaixo da meta)",
                "Posicionamento do produto", "Estudo de concorrência", "Plano de comunicação de obra",
                "Estratégia de pré-lançamento", "Plano para remanescente", "Estratégia de evento",
            ]},
            {"key": "horizonte", "label": "Horizonte do plano", "type": "select", "options": ["30 dias", "60 dias", "90 dias", "6 meses", "12 meses"]},
            {"key": "meta", "label": "Meta a atingir", "type": "select", "options": [
                "Volume de leads", "Volume de visitas", "Velocidade de vendas (VSO)", "VGV no período",
                "Redução de CAC", "Esgotar remanescente", "Construir marca",
            ]},
            {"key": "entraves", "label": "Entraves percebidos", "type": "multiselect", "options": [
                "Preço acima do mercado", "Localização questionada", "Prazo de entrega longo", "Produto pouco diferenciado",
                "Concorrência agressiva", "Equipe de vendas desalinhada", "Verba insuficiente", "Crédito/financiamento difícil",
            ]},
            URGENCIA,
            {"key": "desired_deadline", "label": "Data desejada", "type": "date"},
            {"key": "description", "label": "Contexto e dados que já tem", "type": "textarea"},
        ],
    },
    {
        "id": "midia", "label": "Demandar Mídia", "icon": "megaphone", "order": 6,
        "department": "Mídia", "work_front": "Mídia",
        "intro": "Campanha paga, redistribuição de verba, novo canal ou ajuste de segmentação.",
        "fields": [
            {"key": "acao", "label": "O que precisa", "type": "select", "required": True, "options": [
                "Nova campanha", "Aumentar verba", "Reduzir verba", "Trocar criativos", "Ajustar segmentação",
                "Testar novo canal", "Pausar campanha", "Campanha de evento / data específica",
            ]},
            {"key": "canais", "label": "Canais", "type": "multiselect", "options": [
                "Meta Ads", "Google Search", "Google Performance Max", "YouTube", "TikTok", "LinkedIn",
                "Portais imobiliários", "Waze", "Programática", "Rádio", "TV", "Mídia exterior", "Influenciadores",
            ]},
            {"key": "objetivo_midia", "label": "Objetivo", "type": "select", "options": [
                "Lead (formulário)", "Conversa no WhatsApp", "Tráfego para LP", "Agendamento de visita",
                "Alcance / reconhecimento", "Visualização de vídeo", "Remarketing",
            ]},
            {"key": "verba", "label": "Verba prevista", "type": "select", "options": [
                "até R$ 5 mil", "R$ 5 a 15 mil", "R$ 15 a 30 mil", "R$ 30 a 60 mil", "R$ 60 a 120 mil", "acima de R$ 120 mil", "definir com a Places",
            ]},
            {"key": "periodo", "label": "Período de veiculação", "type": "select", "options": [
                "Imediato / 7 dias", "15 dias", "30 dias", "60 dias", "90 dias", "contínuo",
            ]},
            {"key": "praca", "label": "Praça", "type": "multiselect", "options": [
                "Cidade do empreendimento", "Região metropolitana", "Estado inteiro", "Capital + interior",
                "Raio em torno do stand", "Público nacional", "Exterior (brasileiros fora)",
            ]},
            URGENCIA,
            {"key": "desired_deadline", "label": "Início desejado", "type": "date"},
            {"key": "description", "label": "Observações", "type": "textarea"},
        ],
    },
    {
        "id": "branding", "label": "Demandar Branding/Conceito", "icon": "sparkles", "order": 7,
        "department": "Branding", "work_front": "Branding",
        "intro": "Criação de marca, conceito de campanha, naming e identidade do produto.",
        "fields": [
            {"key": "entrega", "label": "O que precisa ser criado", "type": "select", "required": True, "options": [
                "Naming do empreendimento", "Marca / logotipo", "Conceito de campanha", "Assinatura / slogan",
                "Identidade visual completa", "Manual de marca", "Redesign de marca existente",
                "Narrativa do produto (storytelling)", "Nome e conceito de fase/etapa",
            ]},
            {"key": "territorio", "label": "Território criativo desejado", "type": "multiselect", "options": [
                "Sofisticado / minimalista", "Natureza e bem-estar", "Urbano e vibrante", "Tradicional e sólido",
                "Jovem e descolado", "Tecnológico", "Familiar e acolhedor", "Investimento e racionalidade",
            ]},
            {"key": "aplicacoes", "label": "Onde será aplicado", "type": "multiselect", "options": [
                "Digital", "Impresso", "Tapume / obra", "Stand e decorado", "Mídia exterior", "Documentos e contratos", "Sinalização",
            ]},
            {"key": "restricoes", "label": "Restrições", "type": "multiselect", "options": [
                "Manter marca da incorporadora", "Respeitar paleta existente", "Não usar nomes em inglês",
                "Evitar referência religiosa", "Precisa funcionar em 1 cor", "Registro no INPI necessário",
            ]},
            URGENCIA,
            {"key": "desired_deadline", "label": "Data desejada", "type": "date"},
            {"key": "description", "label": "Contexto, histórico e referências", "type": "textarea"},
        ],
    },
    {
        "id": "cotacao", "label": "Demandar Cotação (Produção)", "icon": "calculator", "order": 8,
        "department": "Produção", "work_front": "Produção",
        "intro": "Orçamento de produção: gráfica, foto, vídeo, stand, brinde, evento.",
        "fields": [
            {"key": "servico", "label": "Serviço a cotar", "type": "select", "required": True, "options": [
                "Impressão gráfica", "Produção de vídeo", "Ensaio fotográfico", "Imagem 3D / perspectiva",
                "Tour virtual 360", "Drone", "Stand de vendas", "Decoração de apartamento modelo",
                "Tapume / comunicação visual de obra", "Brindes", "Evento / coquetel", "Locução / trilha", "Tradução",
            ]},
            {"key": "quantidade_cot", "label": "Quantidade / escala", "type": "select", "options": [
                "Pequena (até 100 un.)", "Média (100 a 1.000 un.)", "Grande (acima de 1.000 un.)",
                "Serviço único", "Contrato recorrente",
            ]},
            {"key": "prazo_cot", "label": "Prazo de entrega necessário", "type": "select", "options": [
                "até 7 dias", "15 dias", "30 dias", "45 dias", "60 dias ou mais",
            ]},
            {"key": "orcamento_alvo", "label": "Teto de orçamento", "type": "select", "options": [
                "até R$ 2 mil", "R$ 2 a 10 mil", "R$ 10 a 30 mil", "R$ 30 a 80 mil", "acima de R$ 80 mil", "sem teto definido",
            ]},
            {"key": "fornecedor", "label": "Fornecedor", "type": "select", "options": [
                "Places indica", "Tenho fornecedor preferido", "Comparar no mínimo 3 propostas",
            ]},
            URGENCIA,
            {"key": "desired_deadline", "label": "Data limite da cotação", "type": "date"},
            {"key": "description", "label": "Especificações técnicas", "type": "textarea"},
        ],
    },
    {
        "id": "consultoria", "label": "Demandar Consultoria", "icon": "graduation-cap", "order": 9,
        "department": "Estratégia", "work_front": "Consultoria",
        "intro": "Hora de conselho, não de peça: precificação, produto, discurso de vendas, treinamento de equipe, leitura de cenário.",
        "fields": [
            {"key": "tema", "label": "Tema da consultoria", "type": "select", "required": True, "options": [
                "Precificação e tabela de vendas", "Definição de produto e tipologias", "Discurso e argumentário de vendas",
                "Treinamento da equipe de vendas", "Estruturação do funil comercial", "Escolha de CRM e processos",
                "Leitura de cenário e timing de lançamento", "Avaliação de terreno / viabilidade de comunicação",
                "Estruturação de marketing interno", "Governança da parceria agência-incorporadora",
                "Análise de concorrência", "Reposicionamento da incorporadora", "Outro",
            ]},
            {"key": "formato_consultoria", "label": "Formato desejado", "type": "select", "options": [
                "Sessão única de 2h", "Ciclo de encontros semanais", "Imersão de um dia",
                "Diagnóstico com entrega de documento", "Acompanhamento mensal", "Workshop com a equipe",
            ]},
            {"key": "participantes_consultoria", "label": "Quem participa pelo cliente", "type": "multiselect", "options": [
                "Diretoria", "Sócios", "Gerência comercial", "Equipe de vendas", "Marketing interno",
                "Incorporação / produto", "Financeiro", "Imobiliárias parceiras",
            ]},
            {"key": "decisao", "label": "Que decisão depende disso", "type": "select", "options": [
                "Lançar ou adiar", "Definir preço", "Mudar o produto", "Trocar a estratégia de vendas",
                "Reestruturar a equipe", "Investir mais em mídia", "Mudar o posicionamento", "Ainda explorando",
            ]},
            {"key": "material_disponivel", "label": "Material que você já tem para a análise", "type": "multiselect", "options": [
                "Tabela de vendas", "Base de leads", "Relatórios de CRM", "Pesquisa de mercado",
                "Estudo de viabilidade", "Dados de concorrência", "Histórico de campanhas", "Nada ainda",
            ]},
            URGENCIA,
            {"key": "desired_deadline", "label": "Data pretendida", "type": "date"},
            {"key": "description", "label": "Contexto e pergunta central", "type": "textarea"},
        ],
    },
    {
        "id": "feedback", "label": "Dar Feedback", "icon": "message-circle", "order": 10,
        "department": "Atendimento", "work_front": "Atendimento",
        "intro": "O que funcionou, o que pode melhorar. Feedback vira ajuste de processo.",
        "fields": [
            {"key": "sobre", "label": "Sobre o que", "type": "select", "required": True, "options": [
                "Peça entregue", "Campanha de mídia", "Atendimento", "Prazo de entrega", "Estratégia apresentada",
                "Reunião", "Relatório / dados", "Produção / fornecedor", "A parceria como um todo",
            ]},
            {"key": "sentimento", "label": "Avaliação", "type": "select", "required": True, "options": [
                "Excelente — superou o esperado", "Bom", "Dentro do esperado", "Abaixo do esperado", "Ruim",
            ]},
            {"key": "destaque", "label": "O que merece destaque", "type": "multiselect", "options": [
                "Qualidade criativa", "Agilidade", "Clareza na comunicação", "Resultado comercial",
                "Proatividade", "Domínio técnico", "Relacionamento",
            ]},
            {"key": "melhorar", "label": "O que pode melhorar", "type": "multiselect", "options": [
                "Prazo", "Alinhamento prévio", "Quantidade de ajustes", "Transparência de dados",
                "Frequência de contato", "Adequação ao público", "Clareza do orçamento",
            ]},
            {"key": "description", "label": "Quer detalhar?", "type": "textarea"},
        ],
    },
    {
        "id": "reclamacao", "label": "Fazer Reclamação", "icon": "alert-triangle", "order": 11,
        "department": "Atendimento", "work_front": "Atendimento",
        "intro": "Registro formal. Entra com prioridade e vai para a direção da agência.",
        "fields": [
            {"key": "motivo", "label": "Motivo", "type": "select", "required": True, "options": [
                "Prazo não cumprido", "Qualidade abaixo do combinado", "Erro em peça publicada",
                "Falta de retorno", "Cobrança indevida", "Problema com fornecedor",
                "Campanha com desempenho ruim", "Informação divergente", "Postura da equipe", "Outro",
            ]},
            {"key": "gravidade", "label": "Gravidade", "type": "select", "required": True, "options": [
                "Baixa — registro para ajuste", "Média — precisa de resposta", "Alta — impacta vendas agora",
                "Crítica — exposição pública ou prejuízo financeiro",
            ]},
            {"key": "impacto", "label": "Impacto observado", "type": "multiselect", "options": [
                "Perda de leads", "Atraso no lançamento", "Retrabalho da equipe de vendas",
                "Custo extra", "Imagem da marca", "Relação com a incorporadora", "Nenhum impacto direto ainda",
            ]},
            {"key": "providencia", "label": "O que espera como providência", "type": "select", "options": [
                "Correção imediata", "Refação sem custo", "Explicação formal", "Reunião com a direção",
                "Ajuste de processo", "Compensação comercial",
            ]},
            URGENCIA,
            {"key": "description", "label": "Relato", "type": "textarea", "required": True},
        ],
    },
]


def demand_type(kind: str) -> Dict[str, Any]:
    return next((d for d in DEMAND_TYPES if d["id"] == kind), None)


def register_demand_catalog_routes(router: APIRouter, client_dep):
    @router.get("/demand-types")
    async def demand_types(user: Dict = Depends(client_dep)):
        return {"types": sorted(DEMAND_TYPES, key=lambda d: d["order"])}
