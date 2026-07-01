// Serviços — schema separado em:
//   options       → OPÇÕES DE PRAZO (ex.: "6 meses", "12 meses", "24 meses")
//   remuneration  → OPÇÕES DE REMUNERAÇÃO (ex.: "Preço Fixo", "Fixo + variável", "Variável")
// Ambos editáveis via CMS.
export const MARQUEE_SERVICES = [
  "Desenvolvimento de Produto", "Placemaking", "Branding Imobiliário",
  "Estratégia / Campanha de Lançamento", "Estratégia / Campanha de Sustentação",
  "Publicidade", "Marketing Digital Imobiliário", "Conteúdo / Branded Content",
  "Campanha de Incentivo a Corretores", "Produção de Eventos e Ações",
];

export const PILLARS = [
  { n: "01", color: "#D4FF00", title: "Elaboração de Produto", subtitle: "O lugar antes do imóvel.", text: "Estudo de mercado, posicionamento de produto, mix ideal e tipologias. Atuação consultiva ao lado do incorporador, com urbanismo e engenharia no time." },
  { n: "02", color: "#00E59B", title: "Construção de Marca", subtitle: "Identidade que move desejo.", text: "Branding imobiliário com conceito próprio, naming, identidade visual, narrativa, manifesto e arquitetura de marca para cada empreendimento." },
  { n: "03", color: "#FF5E00", title: "Marketing Imobiliário", subtitle: "Estratégia, mídia e performance.", text: "Campanhas de lançamento e sustentação, publicidade on/off, conteúdo, branded content, performance digital e produção de eventos." },
  { n: "04", color: "#FFFFFF", title: "Incentivo Comercial", subtitle: "Corretor como defensor da marca.", text: "Campanhas de incentivo, treinamentos, SDR, nutrição de leads e força-tarefa para destravar estoque e acelerar ritmo de vendas." },
];

export const DEPARTMENTS = ["Atendimento", "Planejamento", "Criação", "Mídia", "Mídia Digital", "Produção", "Squad de Força-Tarefa"];
export const OPTIONS = ["6 meses", "12 meses", "24 meses"];
export const REMUNERATION = ["Preço Fixo", "Fixo + variável", "Variável"];

export const SERVICES = [
  { slug: "lancamento-full", title: "Projeto de Lançamento Full", benefit: "Visibilidade para Lançadora", desc: "Estratégia 360° para o lançamento de um novo empreendimento, do conceito à campanha de mídia. Branding, performance, publicidade off e on, conteúdo e gestão de leads.", departments: ["Atendimento", "Planejamento", "Criação", "Mídia", "Mídia Digital", "Produção"], options: ["12 meses", "24 meses"], remuneration: ["Preço Fixo", "Fixo + variável"], pillar: "Marketing Imobiliário" },
  { slug: "sustentacao-full", title: "Projeto de Sustentação Full", benefit: "Destrava Estoque", desc: "Manutenção e aceleração das vendas após o lançamento. Ativação contínua de marca, mídia e ações comerciais para destravar estoque e manter ritmo.", departments: ["Atendimento", "Planejamento", "Mídia Digital", "Criação"], options: ["12 meses", "24 meses"], remuneration: ["Fixo + variável", "Variável"], pillar: "Marketing Imobiliário" },
  { slug: "smart", title: "Projeto Smart", benefit: "Ritmo Acelerado", desc: "Pacote enxuto e ágil para empreendimentos de tíquete médio. Foco em performance digital e essenciais de marca.", departments: ["Atendimento", "Mídia Digital", "Criação"], options: ["6 meses", "12 meses"], remuneration: ["Preço Fixo"], pillar: "Marketing Imobiliário" },
  { slug: "branding", title: "Projeto Branding Imobiliário", benefit: "Marca Mais Forte", desc: "Construção do conceito do empreendimento: naming, narrativa, identidade visual, manifesto e arquitetura de marca.", departments: ["Planejamento", "Criação", "Produção"], options: ["6 meses"], remuneration: ["Preço Fixo"], pillar: "Construção de Marca" },
  { slug: "institucional", title: "Projeto Institucional", benefit: "Marca Mais Forte", desc: "Posicionamento e expressão da marca da incorporadora ou construtora, fortalecendo reputação e relacionamento com stakeholders.", departments: ["Atendimento", "Planejamento", "Criação", "Mídia"], options: ["12 meses", "24 meses"], remuneration: ["Preço Fixo"], pillar: "Construção de Marca" },
  { slug: "performance", title: "Projeto Performance Digital", benefit: "Lead na Base", desc: "Aquisição qualificada de leads via Google, Meta, Programática e portais imobiliários. Estrutura completa de tracking, CRM e otimização contínua.", departments: ["Mídia Digital", "Planejamento", "Atendimento"], options: ["6 meses", "12 meses"], remuneration: ["Fixo + variável"], pillar: "Marketing Imobiliário" },
  { slug: "publicitario-off", title: "Projeto Publicitário (Off)", benefit: "Alcance Massivo", desc: "Campanhas em mídia tradicional: outdoor, frontlight, painéis, rádio, TV regional e eventos.", departments: ["Mídia", "Criação", "Produção"], options: ["6 meses", "12 meses"], remuneration: ["Preço Fixo"], pillar: "Marketing Imobiliário" },
  { slug: "conteudo", title: "Projeto de Conteúdo", benefit: "Conteúdo Consistente", desc: "Branded content, redes sociais, podcasts, vídeos institucionais e narrativa contínua de marca.", departments: ["Criação", "Produção", "Planejamento"], options: ["6 meses", "12 meses"], remuneration: ["Preço Fixo"], pillar: "Construção de Marca" },
  { slug: "placemaking", title: "Projeto de Placemaking", benefit: "Lugar Convidativo", desc: "Construção de significado para o lugar: ativações, ambientação, eventos e ações que transformam o espaço em destino.", departments: ["Planejamento", "Criação", "Produção"], options: ["12 meses"], remuneration: ["Preço Fixo"], pillar: "Elaboração de Produto" },
  { slug: "gestao-crise", title: "Projeto de Gestão de Crise", benefit: "Ordem na Casa", desc: "Diagnóstico, contenção e plano de recuperação para empreendimentos em crise comercial ou reputacional.", departments: ["Planejamento", "Atendimento", "Squad de Força-Tarefa"], options: ["6 meses"], remuneration: ["Variável"], pillar: "Marketing Imobiliário" },
  { slug: "consultoria", title: "Consultoria Estratégica", benefit: "Prumo Certo", desc: "Diagnóstico, planejamento e direcionamento estratégico para incorporadoras e construtoras.", departments: ["Planejamento", "Atendimento"], options: ["6 meses"], remuneration: ["Preço Fixo"], pillar: "Elaboração de Produto" },
  { slug: "sdr", title: "SDR / Nutrição de Lead", benefit: "Mais Qualificação", desc: "Estrutura completa de pré-vendas e nutrição de leads com playbooks, automações e relatórios.", departments: ["Atendimento", "Mídia Digital"], options: ["12 meses"], remuneration: ["Fixo + variável"], pillar: "Incentivo Comercial" },
  { slug: "campanha-comercial", title: "Campanha Comercial", benefit: "Força de Vendas", desc: "Campanhas de incentivo a corretores e equipes comerciais, com mecânicas, premiações e produção completa.", departments: ["Criação", "Produção", "Planejamento"], options: ["6 meses", "12 meses"], remuneration: ["Preço Fixo"], pillar: "Incentivo Comercial" },
];
