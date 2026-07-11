# Places — Site Institucional & Portal do Cliente

## Ecossistema
Site institucional premium + Portal do Cliente completo. Stack: React 19, Tailwind, Framer Motion, Lenis, FastAPI, MongoDB. Emergent LLM Key (Claude Sonnet 4.6, OpenAI TTS, Nano Banana). Emergent Google Auth. i18n PT/EN/ES.

## Site Público
Home (hero rotativo), Sobre (mapa BR dinâmico + Atuação Internacional expansível + pictogramas + 3 seções de selos), Serviços (com "Ideal para quem" configurável), **Cases (grid controlável 2/3/4/5/6 por linha + 6/12/24/48/96/192 por página, padrão desktop 4x12, com featured collapsível ao interagir)**, **Case interno com Próximos Projetos e background CMS**, Insights, **Carreiras (vagas + candidatura + vídeos)**, Contato **(com Timeline 38 Anos com ícones IA)**, Privacidade.

### Cases — comportamento (2026-02-11)
- Padrão desktop: **4 thumbs por linha, 12 por página**. Case destaque grande no topo (aspect 16:9).
- Ao clicar em qualquer opção de linha/página, o featured "encolhe" e vira o primeiro item do grid, permitindo ver a densidade real que o usuário escolheu.
- Botão "Restaurar destaque" volta ao layout padrão.
- Filtros e paginação são persistidos via `sessionStorage` — voltar do CaseDetail restaura tudo (inclusive scroll position).
- Mobile mantém a mesma lógica (grid single/dupla coluna já dá boa navegação).

### Clássicos Places
- Toggle **is_classic** por case no CMS.
- Quando ativado, thumb ganha uma **coroa hexagonal** (gradient laranja→amarelo) no canto superior direito.
- Hover exibe tooltip com o rótulo (editável em `home_sections.classic_label`, padrão "Clássicos Places").

### Timeline 38 Anos (na página /contato)
- Editor CMS `/admin/timeline-38` com drag-and-drop, campos Ano/Título/Descrição.
- Botão **"Gerar ícone"** por evento → chama `POST /api/ai/generate-icon` → OpenAI GPT-Image-1 via Emergent LLM Key → pictograma laranja minimalista.
- Renderização: linha vertical central, eventos alternando esquerda/direita, ícones + ano grandes.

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
- **Galeria mosaico estilo Behance** em ContentBlocks (proporção de largura preservada, apenas altura variando) — parcialmente iniciado
- **Vídeos do YouTube em linhas de 4** na Carreiras — validar responsividade
- **Rate-limit** no endpoint `/api/ai/generate-icon` para evitar bursts de custo
- Dividir `client_area.py` (monolítico ~1000 linhas) em módulos por domínio (nps, orulo, etc.)
