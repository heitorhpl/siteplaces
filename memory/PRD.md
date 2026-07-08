# Places — Site Institucional

## Problem Statement
Site institucional premium para "Places", agência de marketing/branding imobiliário. Stack: React + Tailwind + Framer Motion + Lenis + FastAPI + MongoDB. Emergent LLM Key (Claude Sonnet 4.6 + TTS + Nano Banana). Emergent Google Auth para admins. i18n PT/EN/ES completo. Portal do cliente com dashboard, documentos, timeline, DEMANDAR, integrações Meta/Google/ClickUp e bot Hector.

## Páginas Públicas
Home (com hero rotativo), Sobre (com mapa BR + intl + pictogramas), Serviços, Cases (grid configurável 2/3/4), Case interno, Insights, Insight interno, Contato, Privacidade, 404.

## Portal do Cliente `/cliente`
- **Auth dual**: JWT (email/senha) + Emergent Google Auth (auto-provisiona conta)
- **Dashboard**: 8 KPI cards (campanhas, produtos, peças entregues, planejamentos, leads, reuniões, unidades vendidas, CPL) + filtros (campanha, departamento, período) + painel financeiro (pago/devido) + investimento por canal + widgets Meta Ads/Google Analytics
- **Projetos & Campanhas**: ficha técnica completa (VGV, tipologias, metragens, período)
- **Documentos**: árvore Cliente→Produto→Campanha com 14 categorias (Proposta, Contrato, Planejamento, Plano de Mídia, Boleto, NF, Boleto Fornecedor, NF Fornecedor, Peça, Reunião, Cotação, Orçamento)
- **Financeiro**: extrato completo com filtros por tipo/campanha, subcategorias de investimento
- **Acompanhamento**: linha do tempo por campanha com pontos de validação/aprovação (cliente aprova/reprova)
- **Demandas**: lista de briefings enviados com filtros por status
- **Botão DEMANDAR**: modal com briefing dinâmico (departamento, frente, tipo de peça com carência+prazo, budget, proibições, obrigatoriedades, referências, estrutura, descrição, prazo)
- **Bot Hector**: chat flutuante com Claude Sonnet 4.6 conhecendo cliente/produtos/campanhas

## CMS `/admin` — 30+ páginas
### Configurações
- Dashboard, Configurações gerais, Marca & Visual, Analytics & Pixels, SEO Global
- **Popups por tempo** (imagem OU vídeo YouTube/upload)
- **Hero & Cases Layout** (até 4 títulos rotativos + cases_per_row 2/3/4)
- **Mapa do Brasil** (radar dots por UF com número de projetos e cor)
- **Atuação Internacional** (bandeiras + países ISO)
- Mordomo Perguntas, Taxonomias, Contato & Presença, Rodapé, UTM Builder, Traduções

### Área do Cliente (novos)
- **Clientes (Login)** — CRUD com senha bcrypt + Google
- **Produtos Imobiliários** — ficha técnica
- **Campanhas por Produto** — período + status
- **Repositório Docs** — árvore com 14 categorias
- **Financeiro** — 6 tipos (payment/due/invested/leads/units_sold/cpl) + subcategorias
- **Linhas do Tempo** — eventos com requires_approval por campanha
- **Demandas Recebidas** — inbox de briefings + status update
- **Config Briefing** — departamentos, frentes, tipos de peça (carência + prazo)
- **Integrações Externas** — ClickUp, Meta Ads, Google Ads/Analytics + dados demo fallback

### Conteúdo
- Cases (drag-and-drop, ContentBlocks, taxonomies)
- Insights (TinyMCE + ContentBlocks)
- Serviços, Equipe, Clientes, Histórico
- Autores, Depoimentos, Certificações, Vídeos Sobre, etc.

### Sistema
- Mídia, Versões (com restauração), Usuários

## Backend AI (Emergent LLM)
- POST /api/ai/concierge — recomendação de serviços via Claude
- POST /api/ai/summarize-case — 5 bullets
- POST /api/ai/recommend-services — recomendador
- POST /api/ai/tts — TTS OpenAI
- GET /api/ai/tts/case/{slug}?lang= — narração cache
- **POST /api/client/hector** — bot com Claude Sonnet 4.6 personalizado

## Backend Client Area (`/api/client/*`)
- POST /auth/login (JWT + brute-force via X-Forwarded-For)
- POST /auth/google (session_id Emergent OAuth)
- POST /auth/logout, GET /auth/me
- GET /dashboard (filtros: campaign_id, department)
- GET /products, /campaigns, /documents, /financials
- GET /timeline/{campaign_id}
- POST /timeline/{event_id}/approve
- GET /briefing-config
- GET/POST /demands (ClickUp auto-create se configurado)
- GET /integrations/meta, /integrations/google, /integrations/clickup (com fallback demo)
- POST /hector

## Backend Admin Client CRUD (`/api/admin/*`)
- clients-auth, client-products, client-campaigns
- client-documents, client-financials, client-timeline, client-demands
- KV: client_briefing_config, client_integrations

## Database Collections (novas na sessão)
`cms_clients_auth`, `cms_client_sessions`, `cms_client_login_attempts`,
`cms_client_products`, `cms_client_campaigns`, `cms_client_documents`,
`cms_client_financials`, `cms_client_timeline_events`, `cms_client_demands`, `cms_client_hector_chats`

## KV Keys (novas)
`client_briefing_config, client_integrations, client_area_config, brazil_states_map, international_presence, pillar_icons`

## Integrações 3rd party
- **Emergent Google Auth** — CMS admin
- **Emergent LLM Key** — Claude Sonnet 4.6 (Concierge + Hector), OpenAI TTS
- **Emergent Object Storage** — mídia (imagens/vídeos/áudio)
- **ClickUp API** — cria task quando cliente envia demanda (aguardando token do cliente)
- **Meta Marketing API** — dashboard Meta Ads (aguardando access token)
- **Google Ads/GA4** — dashboard analytics (aguardando OAuth)

## Testes
- iteration_16: **34/35 pytest passed** (1 xfail rate-limit esperado)
- Bug crítico de routing admin corrigido pelo testing agent (dedicated /api/admin sub-router)
- 2 minor fixes aplicadas: X-Forwarded-For + 404 detail messages
- Frontend: portal cliente e2e validado (login → dashboard → todas as sub-páginas → Hector → Demandar)

## Test Credentials
- Admin: whitelist emails em `test_credentials.md`
- Cliente demo: `cliente.demo@places.com.br` / `Demo@2026`

## Backlog / Futuro
- Custom fields dinâmicos por Tipo de Peça no formulário DEMANDAR (backend suporta)
- Notificações in-app quando cliente aprova/reprova evento da timeline
- Anexos em demandas (upload de imagens/PDFs no briefing)
- Webhook Slack/e-mail quando nova demanda chega
- Real OAuth flow para Google Ads/Analytics
- Refatoração: dividir `server.py` (930 linhas) em módulos routes/
