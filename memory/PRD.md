# Places — Site Institucional & Portal do Cliente

## Ecossistema
Site institucional premium + Portal do Cliente completo. Stack: React 19, Tailwind, Framer Motion, Lenis, FastAPI, MongoDB. Emergent LLM Key (Claude Sonnet 4.6, OpenAI TTS, Nano Banana). Emergent Google Auth. i18n PT/EN/ES.

## Site Público
Home (hero rotativo), Sobre (mapa BR dinâmico + Atuação Internacional expansível + pictogramas + 3 seções de selos), Serviços (com "Ideal para quem" configurável), Cases (grid 2/3/4), Case interno, Insights, Contato, Privacidade.

## Portal do Cliente `/cliente`
- **Auth dual**: JWT (email/senha) + Emergent Google Auth
- **Dashboard revamped**: KPIs de Serviço vs KPIs de Performance (visualmente separados), NPS Pendente (card piscando), filtros com Data Range picker, pertinência departamento→KPI
- **Projetos & Campanhas**: ficha técnica completa
- **Documentos**: árvore Cliente→Produto→Campanha com 14 categorias
- **Financeiro**: extrato + investimentos por canal
- **Acompanhamento**: timeline com pontos de aprovação
- **Demandas**: briefings + status
- **Arquivo de Entregas** (feature-toggle): pastas do servidor
- **Radar Órulo** (feature-toggle): inteligência de lançamentos
- **Radar FipeZap** (feature-toggle): índice de preços
- **IBGE Demográfico** (feature-toggle): dados populacionais oficiais
- **Pesquisas Talkie** (feature-toggle): pesquisas de mercado
- **NPS** (feature-toggle): pesquisas piscando + histórico
- **Botão DEMANDAR flutuante**: sempre visível bottom-left
- **Bot Hector flutuante** (feature-toggle): Claude Sonnet 4.6

## CMS `/admin`
### Configurações & Layout
- Config gerais, Marca, Analytics, SEO Global, Popups (imagem/vídeo), Hero & Cases Layout (títulos rotativos + cases_per_row), Mapa Brasil (números vêm do Histórico), Atuação Internacional (com produtos expansíveis), Reconhecimentos/Parcerias/Certificações

### Área do Cliente
- Clientes (Login + feature toggles por conta)
- Produtos, Campanhas, Documentos, Financeiro, Timeline, Demandas
- Config Briefing (reorderable), Integrações Externas
- **NPS**, **Talkie**, **Arquivo de Entregas** (novos)

### Conteúdo
- Cases, Insights, Serviços, Equipe, Clientes, Histórico, etc.
- Todas listas de taxonomia com **ReorderList** (up/down/delete)

## Backend — endpoints principais
### `/api/client/*` (auth via cookie)
- auth/login, auth/google, auth/logout, auth/me
- dashboard, products, campaigns, documents, financials
- timeline/{id}, timeline/{id}/approve
- demands (POST cria ClickUp task se configurado)
- briefing-config
- integrations/{meta|google|clickup}
- **features** — retorna toggles habilitados
- **orulo, fipezap, ibge, talkie, archive** — novos
- **nps** GET/POST/{id}/respond
- hector — bot Claude

### `/api/admin/*`
CRUD para clients-auth, client-products, client-campaigns, client-documents, client-financials, client-timeline, client-demands, **client-nps**, **client-talkie**, **client-archive**.

## MongoDB — novas coleções (esta sessão)
`cms_client_nps`, `cms_client_talkie`, `cms_client_archive`

## Test Credentials
- Cliente demo: `cliente.demo@places.com.br` / `Demo@2026`
- **Todos os features habilitados**. Dados seedados: 2 produtos, 2 campanhas, 32 docs, 18 financeiros, 16 eventos timeline, 3 NPS (1 aberto), 2 Talkie, 4 pastas archive.

## Testes
- Backend: 34/35 pytest passed (iteration_16)
- Portal cliente e2e validado: login, dashboard novo (KPI Serviço vs Performance), NPS pendente piscando, todas as 5 novas seções (Órulo, FipeZap, IBGE, Talkie, Arquivo)
- Bug fix crítico: `useEffect(fnReturningPromise)` corrigido em 5 arquivos (React 19 rejeita)

## Backlog / Futuro
- Real OAuth flow para Google Ads/Analytics + Órulo credentials
- FipeZap API paga (aguardando contrato)
- Talkie import automatizado
- ClickUp webhook para atualizar status de demandas em tempo real
- Slack/email notification quando cliente envia demanda
- Dashboard admin de NPS agregado (média por período, distribution)
- Refatoração: dividir server.py em módulos routes/
