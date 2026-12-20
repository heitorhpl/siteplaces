# AUDITORIA TÉCNICA E PLANO DE MIGRAÇÃO — EMERGENT → VERCEL
**Aplicação:** Places (site institucional + Área do Cliente + CMS)
**Produção:** https://agenciaplaces.com.br · **Preview:** ambiente Emergent (banco separado)
**Data da auditoria:** 08/12/2026 · **Natureza:** somente leitura — nenhum arquivo da aplicação, banco ou migração foi alterado nesta etapa.

> Os números de banco e arquivos abaixo foram medidos no **preview**. A produção tem banco próprio e volumes maiores; a contagem precisa ser refeita na produção com o procedimento do item 9.1.

---

## 1. ARQUITETURA

### 1.1 Stack
| Camada | Tecnologia | Versão |
|---|---|---|
| Frontend | React (CRA + CRACO) | react 19.0.0, react-dom 19.0.0, react-router-dom 7.15.0 |
| Build frontend | `craco build` (scripts: start/build/test) | @craco/craco |
| UI | Tailwind CSS + shadcn/ui (Radix 30 pacotes), framer-motion 11.18, lucide-react 0.516, recharts 3.6, sonner 2.0, @dnd-kit, TinyMCE, jsPDF | 68 dependências |
| Backend | FastAPI + Uvicorn (ASGI) | fastapi 0.110.1, uvicorn 0.25.0 |
| Runtime backend | Python | 3.11.18 |
| Banco | MongoDB via Motor (async) | motor 3.3.1, pymongo 4.6.3 |
| Análise de dados | pandas 3.0.3, numpy 2.4.6, openpyxl 3.1.5 | leitura de XLSX/CSV |
| Documentos | pypdf 7.3.0 (leitura), reportlab (PDF do fechamento), pillow 12.2 | |
| IA | `emergentintegrations` 0.2.0 (**biblioteca proprietária Emergent**) | Claude Sonnet 4.6/5.5 e GPT-6 Luna |
| HTTP | httpx 0.28.1, requests 2.34.2 | |
| Auth | PyJWT + bcrypt + passlib (cliente) · sessão Emergent Google (admin) | |
| Processos | supervisord (backend 8001, frontend 3000, mongod) | só no ambiente Emergent |

**Total: 129 pacotes Python e 68 pacotes npm.**

### 1.2 Estrutura de diretórios
```
/app
├── backend/            35 módulos Python
│   ├── server.py              (~2.060 linhas) app FastAPI, CMS genérico, storage, auth admin, SEO, leads, IA do site
│   ├── client_area.py         portal do cliente: login, conta, demandas, Hector, integrações, Órulo/FipeZap/IBGE
│   ├── intelligence.py        Funil & Dashboards: pools, uploads, dashboards, insights
│   ├── insight_engine.py      comitê multidisciplinar (panel-v2) de insights
│   ├── product_knowledge.py   DNA do produto, visão estratégica, personas, briefing, conhecimento global
│   ├── knowledge_retrieval.py RAG léxico (chunks + IDF)
│   ├── business_metrics.py    motor determinístico de indicadores (BI)
│   ├── monthly_close.py       fechamento mensal + PDF (reportlab)
│   ├── engagement.py          alertas/notificações + adoção
│   ├── recommendations.py     próximos movimentos (→ demanda)
│   ├── market_radar.py        radar consolidado
│   ├── ai_analyst.py          consulta inteligente
│   ├── ai_writer.py           wrapper Claude (Universal Key)
│   ├── emailer.py             Emergent Managed Email (Resend) + guardrails
│   ├── contracts.py, approvals.py, governance.py, product_files.py, products.py,
│   │   product_sheet.py, publications.py, research_reader.py, trends.py, hierarchy.py,
│   │   client_area_hub.py, demands_catalog.py, clickup.py, geo_cities.py, http_files.py
│   ├── migrations/, tests/, requirements.txt, pytest.ini, .env
├── frontend/
│   ├── src/App.js             site público (28 rotas)
│   ├── src/admin/             AdminApp.jsx (68 rotas) + 59 páginas de CMS
│   ├── src/cliente/           ClienteApp.jsx (25 rotas) + 23 páginas + components/
│   ├── src/components|lib|hooks|data|constants
│   └── package.json, craco.config.js, tailwind.config.js, .env
├── .emergent/                 emergent.yml, crons.yml, markers, system_deps.txt  ← específico da plataforma
├── memory/                    PRD.md, test_credentials.md, auditorias
└── tests/, test_reports/, design_guidelines.json
```

### 1.3 Rotas e APIs
- **280 rotas de backend**, todas sob o prefixo `/api` (exigência do ingress Emergent).
- Agrupamentos principais: `/api/admin/*` (35+ rotas de CMS e operações administrativas), `/api/client/*` (portal: auth, demandas, financeiro, documentos, aprovações, governança, BI, intel, knowledge, reports, notifications, recommendations, radar, analyst), `/api/intel/*` (24), `/api/knowledge/*` (16), `/api/bi/*` (12), `/api/ai/*` (6: concierge, TTS, ícones, resumo de case), `/api/cron/*` (2), `/api/leads`, `/api/lp/*`, SEO (`/sitemap.xml`, `/robots.txt`).
- CMS genérico: `/api/admin/{coll}`, `/api/admin/{coll}/{item_id}`, `/api/admin/{coll}/reorder`, `/api/admin/collection/{coll}` — rotas dinâmicas por coleção.
- **Export/import já existentes:** `GET /api/admin/export` (snapshot do conteúdo CMS: KV + coleções, sem binários) e `POST /api/admin/import` (restaura e versiona antes). Úteis na migração, mas **não cobrem as coleções do portal do cliente nem da inteligência**.

### 1.4 Processos em background
| Processo | Implementação | Observação para Vercel |
|---|---|---|
| Geração de insights do funil (panel-v2) | `BackgroundTasks` + coleção `ci_insight_jobs`, polling de 6s no front | leva ~120s; em serverless precisa de fila ou `maxDuration` alto |
| Fechamento mensal (todos os clientes) | `BackgroundTasks` disparado por cron | idem |
| Sinais semanais (alertas + recomendações) | `BackgroundTasks` disparado por cron | idem |
| Crons | `.emergent/crons.yml` (2 jobs, hoje `enabled: false`) | não existe fora da Emergent |
| Cache de importação de planilha | **dicionário em memória** `_IMPORTS` em `business_metrics.py` (token de preview por 1h) | **quebra em serverless** — precisa ir para Mongo/Redis |
| Reindexação de documentos (RAG) | síncrona dentro da geração de insight | ok |

### 1.5 Configurações específicas do Emergent
1. `.emergent/emergent.yml`, `.emergent/crons.yml`, `.emergent/markers`, `.emergent/system_deps.txt`.
2. Supervisord com `emergent-env-exec` (injeção de variáveis gerenciadas).
3. Obrigatoriedade do prefixo `/api` e das portas 8001/3000 (ingress Kubernetes).
4. `REACT_APP_BACKEND_URL` apontando para o host Emergent/custom domain.
5. Regex de CORS liberando `*.emergent.host` e `*.emergentagent.com`.
6. Biblioteca `emergentintegrations` instalada por índice privado (`https://d33sy5i8bnduwe.cloudfront.net/simple/`).

---

## 2. BANCO DE DADOS

### 2.1 Tecnologia
MongoDB gerenciado pela Emergent, acessado por `MONGO_URL` + `DB_NAME` (preview: `test_database`). Driver assíncrono Motor. **Sem ORM** — documentos manipulados como dicionários, com `id` string (uuid/prefixado: `cli_`, `prod_`, `ctr_`, `camp_`, `fact_`, `mov_`, `ntf_`, `rep_`, `ver_`, `per_`, `gk_`).

### 2.2 Inventário (preview, 08/12/2026) — 61 coleções, 1.232 documentos, 1,04 MB de dados
**Site/CMS institucional:** `cms_kv` (36), `cms_versions` (92), `cms_history` (20), `cms_services` (14), `cms_cases` (8), `cms_team` (6), `cms_clients` (12), `cms_jobs` (4), `cms_applications` (1), `cms_media` (4), `cms_insights` (11), `cms_founders` (0), `cms_landing_pages` (0), `cms_lp_submissions` (0), `cms_leads` (0), `leads` (3), `cms_chatbot_leads` (0), `cms_concierge_logs` (5), `cms_geo_visits` (1), `cms_users` (4), `cms_sessions` (6).

**Área do Cliente:** `cms_clients_auth` (4 — contas e membros), `cms_client_sessions` (2), `cms_client_login_attempts` (2), `cms_client_products` (3), `cms_client_campaigns` (2), `cms_client_contracts` (2), `cms_client_billing` (10), `cms_client_documents` (32), `cms_client_financials` (18), `cms_client_demands` (4), `cms_client_approvals` (6), `cms_client_product_files` (3), `cms_client_archive` (4), `cms_client_timeline_events` (16), `cms_client_nps` (3), `cms_client_talkie` (2), `cms_client_hector_chats` (6), `cms_governance` (7).

**Inteligência e BI:** `ci_sources` (7), `ci_rows` (722 — maior coleção), `ci_docs_text` (2), `ci_research` (1), `ci_research_text` (1), `ci_publications` (1), `ci_pub_reads` (1), `ci_trend_readings` (2), `ci_insights` (11), `ci_insight_runs` (4), `ci_insight_jobs` (1), `cms_bi_facts` (72), `cms_bi_config` (1), `cms_knowledge_chunks` (1), `cms_product_dna` (2), `cms_strategic_vision` (1), `cms_personas`*, `cms_campaign_briefs`*, `cms_global_knowledge`*, `cms_knowledge_versions`*.

**Recorrência:** `cms_monthly_reports` (3), `cms_notifications` (6), `cms_notification_prefs` (1), `cms_recommendations` (8), `cms_activity` (30), `cms_cron_runs` (1).
*(\* criadas sob demanda; vazias no preview.)*

### 2.3 Relacionamentos (por campo, sem foreign keys)
```
cms_clients_auth.id ──┬── parent_client_id (usuários da mesma conta)
                      └── client_id em: products, campaigns, contracts, documents, demands,
                           approvals, archive, timeline_events, nps, talkie, billing,
                           financials, bi_facts, notifications, monthly_reports,
                           recommendations, activity, ci_sources, ci_rows, ci_insights
cms_client_products.id ── product_id em: contracts, campaigns, product_files, bi_facts,
                           product_dna, strategic_vision, personas, ci_sources, insights
cms_client_contracts.id ── contract_id em: billing (boletos/NF), bi_facts, approvals, campaigns
cms_client_campaigns.id ── campaign_id em: bi_facts, approvals, campaign_briefs, insights
ci_sources.id ── source_id em: ci_rows, ci_docs_text, ci_research_text
cms_recommendations.id ── demand_id → cms_client_demands.recommendation_id (bidirecional)
```
**Soft delete** padronizado: `is_deleted: true` + `deleted_at` (filtros `{"is_deleted": {"$ne": True}}` em praticamente todas as consultas).

### 2.4 Índices
⚠️ **Nenhum índice customizado.** Todas as 61 coleções têm apenas o índice padrão `_id`. As consultas mais quentes filtram por `client_id`, `product_id`, `module`, `email`, `session_token` e `period`. Hoje funciona pelo volume baixo; em produção crescente, recomenda-se criar índices (item 9.6) — tarefa segura e reversível.

### 2.5 Regras de acesso
Não há regras no banco: todo o isolamento é **na aplicação**, por `client_id` derivado da sessão (cliente) ou pelo papel admin/editor. Qualquer migração precisa preservar essa lógica — o banco por si só não protege multi-tenant.

### 2.6 Exportação / importação
- Caminho oficial da plataforma: **Manage/Republish → Database → Go to database → Production → coleção → Advanced Options → Download Collection** (uma coleção por vez; `mongodump` externo é bloqueado, o cluster só aceita a rede interna da Emergent).
- Import no destino: `mongorestore`/Compass no seu Atlas.
- Alternativa de apoio: `GET /api/admin/export` cobre apenas KV + coleções do site (não cobre portal e inteligência).
- **Riscos:** (a) 61 coleções baixadas manualmente → risco de esquecer alguma; (b) datas gravadas como string ISO — preservar como string, não converter; (c) campos `storage_path` quebram se o bucket novo usar outro esquema de chaves; (d) `_id` ObjectId é preservado pelo dump, mas o código nunca depende dele (usa `id`), então re-import é seguro; (e) coleções de sessão (`cms_sessions`, `cms_client_sessions`) podem ser descartadas — forçam novo login.

---

## 3. CMS E ADMINISTRAÇÃO

### 3.1 Painéis
- **CMS institucional** (`/admin`, 68 rotas / 59 páginas): home, serviços, cases, time, clientes, vagas, candidaturas, insights, landing pages, mídia, SEO, traduções, leads, concierge, geo-analytics, versões/restauração, import/export, seed.
- **Painéis da Área do Cliente** no mesmo `/admin`: contas e usuários, produtos, campanhas, contratos (boletos/NF), documentos, financeiro, demandas, aprovações, arquivos de produto, arquivo de entregas, cronograma, NPS, Talkie, governança, hub de atualização e **Inteligência do Produto** (DNA, visão estratégica, personas, briefing, conhecimento global).

### 3.2 Armazenamento de conteúdo
- Blocos de página: `cms_kv` (chave → JSON).
- Listas ordenáveis: coleções `cms_*` com campo `order`.
- Versionamento: `cms_versions` (snapshots) + `cms_history` (trilha) + `cms_knowledge_versions` (DNA/visão/briefing, com autor e versão).
- Binários: **nunca no Mongo** — vão para o Object Storage, o banco guarda `storage_path`, `filename`, `content_type`.

### 3.3 Usuários e permissões
- `cms_users` (4) com papéis `admin` e `editor`; whitelist por env `ADMIN_EMAIL` + `ADMIN_EMAILS_EXTRA` (qualquer e-mail da whitelist vira admin no primeiro acesso, mesmo sem registro).
- `get_current_user` (admin **ou** editor) e `get_current_admin` (só admin: usuários, import, operações destrutivas).

### 3.4 Operações CRUD
Criação, edição, reordenação (drag-and-drop), soft delete e restauração de versão em todas as coleções do CMS; upload/remoção de mídia; import/export de conteúdo; seed de demonstração.

### 3.5 Dependências proprietárias no CMS
`POST /api/admin/upload` e `/api/admin/media` gravam no **Emergent Object Storage**; `POST /api/admin/translate*`, `/api/ai/*` (concierge, TTS, ícone, resumo) usam a **Universal Key**; login do admin usa a **sessão Google da Emergent**.

---

## 4. AUTENTICAÇÃO E SEGURANÇA

| Item | Como é hoje | Dependência |
|---|---|---|
| Login do CMS | OAuth Google da Emergent: front recebe `session_id` → backend troca em `https://demobackend.emergentagent.com/auth/v1/env/oauth/session-data` → grava `cms_sessions` → cookie `session_token` (7 dias) | **Proprietária** |
| Login do cliente (e-mail/senha) | bcrypt + JWT HS256 assinado com `CLIENT_JWT_SECRET`, cookie `client_access_token` (httpOnly, Secure, SameSite=None) | Própria |
| Login do cliente (Google) | Mesmo endpoint Emergent; auto-provisiona conta se o e-mail não existir; cookie `client_session_token` em `cms_client_sessions` | **Proprietária** |
| Usuários da mesma conta | `parent_client_id` + `account_role`; o backend resolve o titular a cada request | Própria |
| Recuperação de senha | **Não existe fluxo self-service**: a senha é definida/trocada pelo CMS | — |
| Proteção de rotas | Dependências FastAPI (`Depends`) por rota; sem middleware global | Própria |
| Tentativas de login | `cms_client_login_attempts` (trilha) | Própria |
| Crons | Bearer com `WEBHOOK_CRON_SECRET` + `hmac.compare_digest` + idempotência por `X-Webhook-Id` | Própria |
| E-mail | Guardrails anti-phishing em `emailer.py` (sem formulários, só https, âncora coerente com o host) | Própria |
| Isolamento multi-tenant | Sempre por `client_id` da sessão | Própria |

---

## 5. INTEGRAÇÕES EXTERNAS

| # | Integração | Endpoint | Variáveis | Status hoje | Reconexão na migração |
|---|---|---|---|---|---|
| 1 | **Emergent Universal Key (IA)** — Claude Sonnet 4.6/5.5 e GPT-6 Luna, usada em `ai_writer`, `insight_engine`, `intelligence`, `client_area` (Hector), `trends`, `research_reader`, `server` (concierge/TTS/ícones) | via lib `emergentintegrations` | `EMERGENT_LLM_KEY` | **Ativa** | Funciona fora da Emergent em plano pago (proxy LiteLLM), **mas a lib é proprietária**: trocar por SDKs oficiais (anthropic/openai) ou LiteLLM. Esforço: médio, ~8 pontos de chamada |
| 2 | **Emergent Object Storage** (S3-compatível/Tigris) | `integrations.emergentagent.com/objstore/api/v1/storage` | `EMERGENT_LLM_KEY` (init da chave de storage) | **Ativa** | Substituir por S3/R2 + boto3 (já instalado). Baixar o acervo pela própria API do app |
| 3 | **Emergent Managed Email (Resend)** | `integrations.emergentagent.com/api/v1/email/send` | `EMERGENT_EMAIL_KEY`, `EMAIL_FROM_NAME`, `EMAIL_REPLY_TO` | **Ativa** (bloqueia só destinatário de teste) | Conta própria Resend/SendGrid + domínio verificado |
| 4 | **Emergent Google Auth** | `demobackend.emergentagent.com/auth/v1/env/oauth/session-data` | — | **Ativa** | Google OAuth próprio (`GOOGLE_CLIENT_ID`/`SECRET`) + redirect URIs do novo domínio |
| 5 | **ClickUp** (demandas) | `api.clickup.com/api/v2` | `CLICKUP_API_TOKEN`, `CLICKUP_DEFAULT_LIST_ID` | **Preparada, sem credencial** — telas operam com amostra | Só configurar token |
| 6 | **Meta/Facebook Ads** | `graph.facebook.com/v20.0/act_{id}/insights` | token e `ad_account_id` em `cms_kv` (integrações) | **Preparada, não conectada** | Exige app Meta + token de longa duração |
| 7 | **Órulo** (oferta concorrente) | `api.orulo.com.br/v2/buildings` | credencial em `cms_kv`; feature flag por cliente | **Preparada, com fallback demonstrativo** | Credencial do cliente |
| 8 | **IBGE localidades** | `servicodosdados.ibge.gov.br/api/v1/localidades/...` | nenhuma (pública) | **Ativa** | Nada a fazer |
| 9 | **FipeZap** | módulo com flag por cliente; dados vindos de cadastro/estimativa | — | **Parcial** | Checar licença se for usar fonte oficial |
| 10 | **Google Drive** | link de pasta por produto | — | **Link apenas** (sem OAuth) | Opcional: OAuth próprio |
| 11 | **Crons da plataforma** | `/api/cron/monthly-close`, `/api/cron/weekly-signals` | `WEBHOOK_CRON_SECRET` | Declarados, hoje **desligados** | Vercel Cron / cron-job.org / QStash |
| 12 | **Google Analytics / GTM** | — | — | **Não encontrado no código** | Instalar se desejado |
| 13 | **WhatsApp / gateway de pagamento / CRM / ERP** | — | — | **Inexistentes** | Nada a migrar |

---

## 6. ARQUIVOS E STORAGE
- Tudo que é binário vive no **Emergent Object Storage**; o banco guarda `storage_path` + `filename` + `content_type` e o download passa **sempre pelo backend** (`Content-Disposition` com `filename*=UTF-8''`), nunca por URL pública.
- Objetos referenciados no preview (38): `cms_client_billing` 10 (boletos/NF), `ci_sources` 7 (planilhas/PDFs do pool), `cms_client_approvals` 6 (peças/orçamentos), `cms_governance` 5, `cms_media` 4 (mídia do site), `cms_client_product_files` 3 (book/memoriais), `cms_client_contracts` 1, `ci_publications` 1, `ci_research` 1. **Na produção o volume é maior — recontar.**
- Estáticos do site: `frontend/public` + imagens externas (Unsplash/Pexels) referenciadas por URL.
- PDFs gerados em tempo real (fechamento mensal, relatórios) **não são persistidos** — não há o que migrar.
- Sem dependência de disco local: nada é gravado em filesystem (compatível com serverless).

---

## 7. VARIÁVEIS DE AMBIENTE

### Backend (`backend/.env`)
| Variável | Finalidade | Onde é usada | Tipo |
|---|---|---|---|
| `MONGO_URL` | conexão MongoDB | `server.py` e todos os módulos | **secreta** |
| `DB_NAME` | nome do banco | idem | config |
| `CORS_ORIGINS` | origens extras liberadas | `server.py` | config |
| `CLIENT_JWT_SECRET` | assinatura do JWT do portal | `client_area.py` | **secreta** |
| `ADMIN_EMAIL` | admin raiz do CMS | `server.py` | config |
| `ADMIN_EMAILS_EXTRA` | admins adicionais | `server.py` | config |
| `APP_ENV` | ambiente (cookies/flags) | `server.py`, `client_area.py` | config |
| `PUBLIC_SITE_URL` | URL canônica (SEO, e-mails) | `server.py`, `emailer.py` | pública |
| `EMERGENT_LLM_KEY` | IA + init do Object Storage | 7 módulos | **secreta** |
| `EMERGENT_EMAIL_KEY` | envio de e-mail | `emailer.py` | **secreta** |
| `EMAIL_FROM_NAME` / `EMAIL_REPLY_TO` | remetente | `emailer.py` | config |
| `WEBHOOK_CRON_SECRET` | autenticação dos crons | `server.py` | **secreta** |
| `CLICKUP_API_TOKEN` / `CLICKUP_DEFAULT_LIST_ID` | ClickUp | `clickup.py` | **secreta** / config |

### Frontend (`frontend/.env`)
| Variável | Finalidade | Tipo |
|---|---|---|
| `REACT_APP_BACKEND_URL` | base das chamadas de API | pública (vai no bundle) |
| `REACT_APP_PUBLIC_SITE_URL` | URL canônica no front | pública |

*(Valores não reproduzidos aqui. Recuperáveis em Republish → Secrets / System keys.)*

---

## 8. COMPATIBILIDADE COM VERCEL

### 8.1 Frontend — ✅ compatível
CRA/CRACO gera estático (`build/`). Basta `Root Directory = frontend`, build `yarn build`, output `build`. Rotas SPA exigem rewrite para `index.html`. As variáveis `REACT_APP_*` entram como env de build.

### 8.2 Backend — ⚠️ compatível com ajustes
A Vercel hoje **suporta FastAPI oficialmente** (um único Function para o app inteiro): limite de bundle Python de **500 MB** descompactado (Large Functions até 5 GB com `VERCEL_SUPPORT_LARGE_FUNCTIONS=1`), duração padrão **300 s** (Pro até 800 s). Pontos de atenção:

| Risco | Detalhe | Mitigação |
|---|---|---|
| **Tamanho do bundle** | pandas 3 + numpy 2.4 + pillow + reportlab + pypdf + google-* + boto3 ≈ 200–350 MB | limpar `requirements.txt` (há pacotes google-genai/generativeai possivelmente não usados), `excludeFiles`, e medir com `VERCEL_ANALYZE_BUILD_OUTPUT=1` |
| **Background tasks** | `BackgroundTasks` do FastAPI não tem garantia de execução após a resposta em serverless | manter o padrão de job + polling, mas disparar o processamento por **fila/cron externo** (QStash, Inngest) ou aumentar `maxDuration` e rodar síncrono |
| **Cache em memória** | `_IMPORTS` (preview de planilha) vive em RAM do processo | mover para coleção Mongo com TTL |
| **Cold start** | imports pesados (pandas/numpy) | manter Fluid Compute; considerar backend dedicado se a latência incomodar |
| **Conexões Mongo** | pool por invocação | cliente global reutilizado + `maxPoolSize` baixo; Atlas com acesso liberado para IPs da Vercel (ou 0.0.0.0/0 com usuário restrito) |
| **Cookies cross-site** | hoje `SameSite=None; Secure` com front e API no mesmo domínio | publicar a API em `api.agenciaplaces.com.br` (mesmo domínio-pai) para preservar cookie de sessão |
| **CORS** | regex só cobre emergent/agenciaplaces/localhost | acrescentar `*.vercel.app` |
| **Prefixo `/api`** | exigência Emergent, mas **ajuda**: casa com a convenção da Vercel | manter |
| **Uploads grandes** | limite de payload de Function (~4,5 MB por request) | manter/implementar upload em chunks, ou upload direto ao bucket com URL assinada |
| **Persistência de arquivos** | não há disco em serverless | já resolvido: nada é gravado localmente |
| **Webhooks** | crons autenticados por bearer | compatível |
| **WebSockets** | não usados | sem impacto |

### 8.3 Alternativa recomendada
Frontend na Vercel + **backend em host de processo contínuo** (Railway, Render, Fly.io) elimina de uma vez os riscos de bundle, cold start, background task e upload. Custa um serviço a mais e preserva o código praticamente como está.

---

## 9. PLANO DE MIGRAÇÃO (etapa por etapa)

**9.1 Inventário e export (sem downtime)**
1. Recontar coleções e objetos na **produção**.
2. Baixar as 61 coleções pelo painel (Database → Production → Download Collection).
3. Baixar o acervo do Object Storage via endpoints do próprio app (uma rota administrativa de export em lote pode ser criada para isso — **pendente da sua autorização**).
4. Copiar os secrets (Republish → Secrets / System keys).
5. `Save to GitHub` (inclui fonte e configs; **não** inclui `.env`, `node_modules` nem dados).

**9.2 Infraestrutura destino**
MongoDB Atlas (restore das coleções + criação dos índices), bucket S3/R2, conta Resend própria com domínio verificado, projeto Google Cloud (OAuth), chaves de IA (Universal Key externa em plano pago **ou** chaves próprias Anthropic/OpenAI), agendador externo.

**9.3 Adaptações de código (o que será reconstruído)**
| Item | Arquivo(s) | Natureza |
|---|---|---|
| Camada de storage | `server.py` (`STORAGE_URL`, put/get/delete) | trocar por boto3/S3 mantendo a mesma assinatura e os mesmos `storage_path` |
| Login Google (admin e cliente) | `server.py`, `client_area.py` | trocar o endpoint Emergent por OAuth próprio, mantendo `cms_sessions`/`cms_client_sessions` |
| IA | `ai_writer.py` + 6 módulos | trocar `emergentintegrations` por SDK oficial/LiteLLM |
| E-mail | `emailer.py` | trocar header `X-Email-Key` pela API Resend própria |
| Crons | `.emergent/crons.yml` | virar `vercel.json` cron ou agendador externo |
| Cache de importação | `business_metrics.py` | dicionário em memória → coleção com TTL |
| Entrypoint | novo `api/index.py` + `vercel.json` | expor `app` como Function |
| CORS/cookies | `server.py` | incluir domínios novos |

**9.4 Mantido sem alteração**
Todo o domínio de negócio: 280 rotas, CMS, portal, BI determinístico, motor de insights, conhecimento do produto, RAG léxico, fechamento mensal, aprovações, contratos, governança, hierarquia, soft delete, isolamento por `client_id`, e 100% do frontend (muda só a URL da API).

**9.5 Cutover**
Testar tudo na URL provisória da Vercel → reduzir TTL do DNS → **Manage Publishes → Domain → Unlink** na Emergent → apontar A/CNAME para a Vercel → validar SSL → rodar a matriz de testes (item 10) → só então `Unpublish` na Emergent.

**9.6 Pós-migração**
Criar índices (`client_id`, `product_id`, `module`+`fingerprint`, `email`, `session_token`, `period`), configurar backup do Atlas, monitorar cold start e custo de IA.

**9.7 Rollback**
Enquanto o app Emergent não for despublicado, o rollback é **repontar o DNS de volta** (5–15 min, até 48 h de propagação). Por isso: não despublicar antes de 7 dias de operação estável; manter o dump original intocado; se houver escrita nos dois ambientes, o banco diverge — por isso o cutover deve ser **unidirecional** e curto.

### Matriz de riscos
| Risco | Prob. | Impacto | Mitigação |
|---|---|---|---|
| Perder arquivos do Object Storage (sem export em massa documentado) | **Alta** | **Crítico** | export em lote pela API do app antes de qualquer desligamento |
| `emergentintegrations` indisponível fora da plataforma | Alta | Alto | reescrever chamadas de IA com SDK oficial |
| Background task morrendo em serverless | Alta | Alto | fila/cron externo ou backend dedicado |
| Bundle Python acima do limite | Média | Alto | limpar dependências, Large Functions, ou backend dedicado |
| Cookie de sessão quebrando entre domínios | Média | Alto | API em subdomínio do mesmo domínio-pai |
| Coleção esquecida no export | Média | Alto | conferência contra a lista das 61 deste documento |
| Divergência de dados durante o cutover | Média | Crítico | janela curta e unidirecional |
| E-mail caindo em spam no domínio novo | Média | Médio | SPF/DKIM/DMARC antes do cutover |
| Queda de qualidade da IA ao trocar de chave/modelo | Baixa | Médio | fixar os mesmos modelos e revalidar insights |

---

## 10. MATRIZ DE TESTES DE INTEGRIDADE (original × migrado)
| # | Fluxo | Como validar | Critério |
|---|---|---|---|
| 1 | Site público e SEO | 28 rotas, `/sitemap.xml`, `/robots.txt` | mesmo conteúdo e status 200 |
| 2 | Formulário de contato | envio → `leads` | registro gravado com UTMs |
| 3 | Login do CMS (Google) | entrar em `/admin` | sessão criada, papel correto |
| 4 | CRUD do CMS | criar/editar/reordenar/excluir em cada coleção | item persistido, ordem mantida, soft delete |
| 5 | Versionamento | restaurar versão | conteúdo anterior volta |
| 6 | Upload de mídia | subir imagem e PDF | arquivo abre pelo backend com nome UTF-8 |
| 7 | Login do cliente (senha) | e-mail/senha | cookie JWT, acesso só aos próprios dados |
| 8 | Login do cliente (Google) | SSO | entra na conta correta (titular ou membro) |
| 9 | Multiusuário | usuário com `parent_client_id` | vê os dados do titular, com papel |
| 10 | Isolamento | tentar acessar `client_id` alheio | 403/404 |
| 11 | Demandas | abrir demanda | registro + status (ClickUp quando configurado) |
| 12 | Aprovações | aprovar peça | status, `decided_by`, arquivo abrindo |
| 13 | Contratos e boletos | abrir financeiro | boletos/NF, vigência e valores iguais |
| 14 | Repositório de produto | baixar book | arquivo íntegro |
| 15 | Governança | abrir PDF e vídeo | ordem e embed preservados |
| 16 | Pool de inteligência | subir XLSX/CSV/PDF | linhas parseadas igual ao original |
| 17 | Dashboards do funil | comparar KPIs por etapa | valores idênticos |
| 18 | Insights panel-v2 | gerar insight | evidências, fontes, sustentação e limitação presentes |
| 19 | Conhecimento do produto | editar DNA/visão | versão nova registrada com autor |
| 20 | Extração do book | rodar extração | campos sugeridos com trecho de apoio |
| 21 | BI/indicadores | `/bi/overview` | mesmos indicadores e mesmas lacunas |
| 22 | Fechamento mensal | gerar e exportar | PDF íntegro, comparativo igual |
| 23 | Alertas e preferências | rodar varredura | mesmos alertas, sem duplicar |
| 24 | Recomendações → demanda | aprovar e converter | demanda criada e vínculo salvo |
| 25 | E-mail transacional | disparar aviso | e-mail entregue no domínio novo |
| 26 | Crons | chamar com e sem bearer | 200 autenticado / 401 sem |
| 27 | IA do site | concierge, TTS, tradução | resposta equivalente |
| 28 | Órulo / FipeZap / IBGE | abrir páginas | dados ou fallback coerente |
| 29 | Exportações CSV | leads, concierge | mesmas colunas e linhas |
| 30 | Contagem de registros | por coleção | **igual à origem, documento a documento** |

---

## 11. RELATÓRIO FINAL

### Arquitetura atual
```
Navegador → Ingress Emergent (k8s) ─┬→ :3000 React (CRA)
                                    └→ :8001 FastAPI ─┬→ MongoDB gerenciado Emergent
                                                      ├→ Emergent Object Storage (arquivos)
                                                      ├→ Emergent Universal Key (Claude/GPT)
                                                      ├→ Emergent Managed Email (Resend)
                                                      ├→ Emergent Google Auth (sessões)
                                                      ├→ ClickUp / Órulo / Meta / IBGE
                                                      └→ Crons .emergent/crons.yml
```

### Arquitetura proposta
```
Navegador → Vercel (frontend estático, domínio agenciaplaces.com.br)
          → api.agenciaplaces.com.br  (FastAPI: Vercel Function OU Railway/Render)
                 ├→ MongoDB Atlas (próprio)
                 ├→ S3 / Cloudflare R2 (arquivos)
                 ├→ Anthropic/OpenAI diretos ou Universal Key externa
                 ├→ Resend próprio (domínio verificado)
                 ├→ Google OAuth próprio
                 ├→ ClickUp / Órulo / Meta / IBGE (iguais)
                 └→ Vercel Cron ou QStash → /api/cron/*
```

### Dependências do Emergent (o que obrigatoriamente muda)
1. `emergentintegrations` (IA) · 2. Object Storage · 3. Managed Email · 4. Google Auth · 5. MongoDB gerenciado · 6. Crons da plataforma · 7. Supervisord/ingress (prefixo `/api`, portas) · 8. `.emergent/*`.

### Serviços a contratar/configurar
MongoDB Atlas · S3 ou R2 · Resend (ou equivalente) · Google Cloud OAuth · chaves de IA · agendador externo · Vercel (e, se optar, Railway/Render para o backend).

### Checklist de homologação
- [ ] 61 coleções exportadas e conferidas por contagem
- [ ] Acervo do Object Storage baixado e recarregado com os mesmos `storage_path`
- [ ] Secrets recriados no destino
- [ ] Índices criados no Atlas
- [ ] OAuth Google funcionando nos dois perfis (admin e cliente)
- [ ] Cookies de sessão preservados entre front e API
- [ ] E-mail autenticado (SPF/DKIM/DMARC) e entregando
- [ ] IA respondendo com os mesmos modelos
- [ ] Crons autenticados e agendados
- [ ] 30 testes da matriz aprovados
- [ ] 7 dias de operação estável antes de despublicar na Emergent

### Critério de sucesso
Nenhuma funcionalidade foi classificada como descartável nesta auditoria. Tudo que existe hoje está mapeado para **manter**, **adaptar** ou **substituir por equivalente** — nada para remover sem sua autorização.

---

**Status:** auditoria concluída, nenhuma alteração executada. Aguardando sua aprovação para iniciar qualquer modificação (inclusive a rota de export em lote dos arquivos, que recomendo como primeiro passo técnico).
