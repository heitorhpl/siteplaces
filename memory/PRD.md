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

---

## Iteration 24-25 (fev/2026) — Insights ricos, Hero ilimitado, rotas admin e Chatbot Marina

### CMS Insights — blocos ricos dedicados (iter23-24)
- Bug crítico corrigido: `ContentBlocksEditor` era usado em `Insights.jsx` sem import → página crashava ao criar novo post.
- Novo componente **`/app/frontend/src/admin/components/InsightBlocksEditor.jsx`** com 6 tipos de bloco exclusivos para Insights (Cases mantido inalterado):
  - **richtext** (TinyMCE inline por bloco)
  - **youtube** (URL + legenda)
  - **image** (upload + alt + legenda + lightbox no público)
  - **colored_list** (paleta fixa Places: yellow #D4FF00, orange #FF5E00, black, dark, cream, soft)
  - **quote** (blockquote grande com autor)
  - **audio** (upload MP3/M4A/WAV + player HTML5)
- Renderer público: **`/app/frontend/src/components/places/InsightBlocks.jsx`** — chamado abaixo do body em `InsightDetail.jsx`.
- DnD para reordenar; slider de spacing por bloco.

### Hero da Home — títulos ilimitados (iter24)
- Removido cap de 4 títulos em `HeroCasesEditor.jsx`. Contador mostra `(N)` livre.
- Adicionados botões up/down para reordenar títulos rotativos.

### Correção de roteamento (iter24)
- Rota dinâmica `/:locale/*` era priorizada pelo scoring do react-router-v6 sobre `/admin/*` → URLs como `/admin/insights/new` eram redirecionadas para `/pt-br/admin/insights/new` (404).
- Corrigido: três rotas explícitas via `LOCALE_PREFIXES.map(...)` — `/pt-br/*`, `/pt-pt/*`, `/es-py/*`. `/admin/*` e `/cliente/*` voltaram a funcionar.

### Chatbot Marina — pré-atendimento estilo Emmy (iter25)
- **Objetivo**: balão flutuante que aparece após X segundos, captura nome + telefone, conversa com IA e encaminha ao WhatsApp com mensagem pré-preenchida.
- **Fluxo**: bolha (delay CMS) → clique → intro + roteiro fixo (nome, telefone) → salva lead automaticamente → conversa livre com Claude Sonnet 4.6 (Emergent LLM Key) → botão verde "Falar com consultor no WhatsApp" (após N trocas configuráveis) → `wa.me/{numero}?text={template}`.
- **Backend**:
  - `POST /api/chatbot/lead` (público) — cria em `cms_chatbot_leads`.
  - `POST /api/chatbot/chat` (público) — IA com histórico + fallback canned.
  - `GET|PATCH|DELETE /api/admin/chatbot-leads[/{id}]` (auth admin) — inbox + status + soft delete.
  - KV `chatbot_config` (adicionado a `KV_KEYS`) com defaults seeded.
- **Frontend público**: `ChatBubble.jsx` renderizado dentro do `Layout` (fica escondido em `hide_on_paths` — padrão `/contato` e localizados).
- **Admin**:
  - `/admin/chatbot` — editor de configuração (nome, avatar, delay, greeting, intro, roteiro fixo, system prompt IA, número WhatsApp, template de mensagem, CTA label, cta_after_turns, hide_on_paths). Prévia visual.
  - `/admin/chatbot-leads` — inbox com filtro por status, detalhe com conversa completa, botão copiar telefone / abrir WhatsApp, status editável (new/contacted/converted/lost), soft delete.
- **Persistência do balão**: `sessionStorage` — dismiss dura só a sessão; recarregar mantém dismiss; nova aba/browser reinicia.
- **Testes**: iteration_25.json — backend 9/9, frontend 100% dos fluxos críticos.

### Novas coleções MongoDB (iter25)
- `cms_chatbot_leads` (leads capturados pelo bot)

---

## Iteration 26-29 (fev/2026) — Cases CMS, Galeria, Vagas, Font-size, Tradução híbrida IA

### Cases CMS (iter26)
- **Olhinho na lista de cases** — toggle inline de `is_hidden` em `/admin/cases` sem entrar na edição.
- **Cores personalizáveis por seção** — situação/solução/estratégia/entregas/resultados + cor dos bullets de entregas.
- **Rich text** (TinyMCE) em todos os campos da ficha; sanitizado com DOMPurify no público; retrocompatível com texto puro.

### Galeria justificada + Bullets (iter27)
- Galeria estilo Behance/Unsplash — cada linha preenche 100%; itens preservam aspect natural (via `flex: <ratio> 1 <ratio*targetH>`).
- Ghost `flex:'999 0 0'` na última linha (iter28) — órfãos ficam no basis natural em vez de esticados.
- Bullets nos Insights públicos passam a aparecer (regras `.article-content ul/ol/li/::marker` — Tailwind Preflight zerava).
- Race condition do `InsightDetail` corrigida (fetch por slug + loading state).

### Vagas Abertas — bug crítico (iter28)
- Novo endpoint `GET /api/admin/collection/{coll}` (auth) — devolve TODOS os itens (incluindo fechados/ocultos) para o CMS ver.
- `is_open` no schema de jobs virou **checkbox boolean** (era textarea "true"/"false" string que o Mongo não matchava).
- Migração automática de valores legados ("true"/"false" string → bool).
- Carreiras público filtra `is_open === true || undefined` (aceita legado).

### Font-size (iter28)
- Toolbar `fontsize` no TinyMCE dos campos rich do case (10-32px).
- DOMPurify preserva `style: font-size / color / background-color / text-align / font-weight`.
- Escala global do CaseDetail reduzida: `text-lg` → `text-base md:text-[15px]`.

### Tradução híbrida PT→EN/ES via IA (iter28-29)
- **Backend**: novo `POST /api/admin/translate` (auth) que recebe `{fields, target_langs, context}` e retorna `{en:{}, es:{}}` via Claude / Emergent LLM Key. Preserva HTML.
- **Frontend admin**: `TranslationTabs` component reusável — 3 abas PT/EN/ES + botão "Traduzir com IA". Integrado em Cases, Insights e Collection (jobs).
- **Frontend público**: helper `pickLangObj(item, lang, fields)` sobrepõe traduções em cima do PT com fallback automático. Aplicado em CaseDetail, Cases (list), Insights (list), InsightDetail, Carreiras.
- **EN como locale real** (iter29): adicionado `en-US` no `LOCALES` + coluna EN no `ROUTE_MAP` (about/services/cases/insights/careers/contact) + `translatePath()` helper + Header `changeLang` navega para path traduzido em vez de só `setLang`. Rotas `/en/*` geradas automaticamente por `LOCALE_PREFIXES.map`.

### Testes finais (todos passando)
- iter26: cases CMS (backend 5/5 + frontend 100%)
- iter27: galeria + bullets (frontend 100%)
- iter28: 12/12 backend pytest — /admin/collection, /admin/translate, jobs boolean
- iter29: EN pipeline end-to-end (frontend 100% + TDZ bug em Cases.jsx corrigido)

### Coleções MongoDB adicionadas
- `cms_chatbot_leads` (iter25 — bot Marina)
- Campo `translations: {en, es}` em `cms_cases`, `cms_insights`, `cms_jobs`
- Campo `section_styles` em `cms_cases`
- Campo `is_hidden` em `cms_cases`


## Iteração 32 (2026-02-14) — CMS gaps + galeria full-bleed

### Galerias full-bleed edge-to-edge
- **Legacy gallery path** (`c.gallery` no `CaseDetail.jsx`): removido o wrapper `max-w-[1440px] mx-auto px-6 md:px-12`. Imagens agora ocupam 100% da largura do viewport.
- **ContentBlocks gallery**: container recebe `width:100vw; left:50%; margin-left:-50vw` para quebrar do container `max-w-[1440px]` do pai.
- **JustifiedGalleryItem**: cada item usa `flex: ${ratio*100} 1 ${ratio*targetH}px` + `aspectRatio: ratio` — linhas cheias esticam 100% sem gap direito; última linha órfã limitada por `maxHeight: 1.6*targetH`.
- Imagem interna passa a `object-cover` (box já tem `aspectRatio` correto → sem crop nem letterbox).

### Novos textos editáveis via CMS
- Adicionadas em `site.js` I18N pt/en/es:
  - `cta.seeAll` ("Ver tudo" / "See all" / "Ver todo")
  - `case.nextProjectsEyebrow` ("Próximos projetos")
  - `case.continueJourneyTitle` ("Continue a jornada.")
  - `case.continueJourneySeeAll` ("Ver tudo")
- `CaseDetail.jsx` passou a usar `t.case.ctaHeadline`, `t.cta.client`, `t.cta.allCases` (em vez do array local FICHA). Textos "Continue a jornada.", "Próximos projetos", "Ver tudo" e o CTA final agora saem do I18N.
- `Home.jsx`: botão "Ver tudo" da seção Cases passa a usar `t.cta.seeAll`.

### Botões CaseDetail padronizados
- CTA "Quero ser cliente" ganhou `border border-transparent` para casar exatamente com "Veja todos os cases" (`border border-white/30`). Ambos agora medem 57px de altura (0px de diferença).

### I18nEditor + LangProvider — deep-merge de defaults
- `lib/lang.jsx` faz `mergeI18n(I18N_DEFAULT, remoteI18n)` — novas chaves adicionadas em código nunca renderizam vazio, mesmo antes do KV ser resalvo.
- `admin/pages/I18nEditor.jsx` importa `I18N_DEFAULT` e mescla no load — o admin vê imediatamente as novas chaves como linhas editáveis (com PT default pre-preenchido).

### TaxonomiesEditor — assuntos de Insights
- Adicionadas duas novas seções ao `TaxonomiesEditor.jsx`:
  - `insight_topics` ("Assuntos dos Insights") — filtro público de Insights lê dessa lista.
  - `case_categories` ("Categorias de Case").
- Ambas usam o mesmo padrão de CRUD com reorder já existente.

### Testes iter32 (todos passando)
- Frontend regression 6/6: galeria full-bleed, CTA equal-height, i18n merge, textos via t.*, taxonomias.


## Iteração 33 (2026-02-14) — Mobile/Filtros/Carreiras

### Mobile: featured case com mesmo tamanho dos outros
- `Cases.jsx` linha ~171: `aspect-[16/9]` → `aspect-[4/3] md:aspect-[16/9]`. Em mobile o thumb do case destaque tem a mesma proporção 4:3 do grid → alturas casam visualmente. Em desktop (≥768px) mantém o 16:9 cinematográfico.

### Insights — layout de filtros
- Trocou `flex flex-wrap gap-3` por `grid grid-cols-2 md:grid-cols-4 gap-3`.
- Mobile: 2×2 (linha 1: Assunto + Autor · linha 2: **Ano + Palavra-chave**).
- Desktop: 4 colunas em linha única.
- Botão Limpar movido para fora da grid, em linha própria alinhada à direita.

### CareersConfigEditor (novo)
- `/app/frontend/src/admin/pages/CareersConfigEditor.jsx` — editor form-based dedicado (substitui o antigo raw-JSON KVEditor).
- Campos: hero_title / hero_highlight (parte laranja) / hero_subtitle, about_title + lista de parágrafos, culture_title + lista de bullets.
- Salva no mesmo `careers_config` KV → página `/carreiras` (que lê via `useLangKV`) atualiza imediatamente.
- Menu lateral `Config Carreiras` agora aponta para `/admin/careers-config` e nova rota registrada em `AdminApp.jsx`.

### Testes iter33 (todos passando)
- 3/3 checks: aspect ratio responsivo, grid de filtros, arquivos/rotas do editor.


## Iteração 34 (2026-02-14) — SEO técnico + SSG real via Puppeteer

### Sitemap e Robots corrigidos
- **Bug crítico**: `/api/sitemap.xml` retornava `<urlset></urlset>` vazio em produção porque `_is_production_env()` só olhava a env var `APP_ENV` (que estava "preview" no deploy). Agora detecta pelo `Host` header — se veio de `agenciaplaces.com.br`, é produção. Sitemap volta a ter 72+ URLs (todos cases + insights + páginas estáticas + hreflang pt/en/es).
- Base URL forçada a `https://agenciaplaces.com.br` quando o host é o custom domain (não depende mais de env `PUBLIC_SITE_URL`).
- Robots.txt do backend agora referencia AMBOS `/sitemap.xml` e `/api/sitemap.xml` com URLs absolutas.
- `public/robots.txt` estático atualizado para apontar sitemap absoluto.

### SSG (Static Site Generation) via Puppeteer
- Novo script `/app/frontend/scripts/prerender.mjs`. Roda como `postbuild` após `yarn build`.
- Usa `puppeteer-core` + Chrome do sistema (`/usr/bin/google-chrome`) — leve, sem download de Chromium.
- Sobe um Express local servindo o build, e visita cada rota com headless Chrome, aguarda `networkidle0` + 400ms, captura o `document.documentElement.outerHTML` já com react-helmet-async aplicado, e escreve como `build/<rota>/index.html`.
- Backup do SPA shell em `build/index.spa.html` para fallback de rotas dinâmicas não listadas.
- Rotas cobertas: 57 (home, sobre, cases, insights, servicos, carreiras, contato, 38-anos + variantes pt-br/en/es-py + slugs dinâmicos de todos os cases e insights via API).
- Tempo total: ~90s no ambiente atual.
- Failsafe: se Chrome falhar durante deploy, `process.exit(0)` — build ainda entrega SPA normal, nada quebra.

### index.html defaults limpos
- Removidos title/description/og:*/canonical do `public/index.html` — geravam duplicação com as tags que react-helmet-async escreve. Ficam apenas `<meta name="robots">` + `<noscript>` de fallback (com H1 + links pras rotas principais para crawlers sem JS).
- `<html lang>` mudou pra `pt-BR` (era `en`).

### SEO.jsx — títulos únicos por rota
- Default de `home_title_all_pages` invertido para `false` — cada rota agora tem título único.
- Fallback do `default_title` atualizado para "Places | Agência de Branding e Marketing Imobiliário desde 1991".
- Templates continuam configuráveis via `/admin/kv/seo`.

### Validação (57 rotas × curl sem JS)
- Home → título Places default (site padrão)
- `/cases/marina-pontal` → "Marina Pontal — Águas Empreendimentos | Places" (1790 chars de body, ficha técnica completa visível)
- `/insights/mercado-2026` → "Mercado imobiliário 2026: o que muda na decisão de compra | Places"
- Todas com 1 título, 1 canonical, 1 og:title, 1 JSON-LD — sem duplicação.

### Deps novas
- `puppeteer-core@^22.0.0` (dev)
- `express@^4.19.0` (dev, usado só pelo prerender)
- **Nota deploy**: se o build da Emergent não tiver `/usr/bin/google-chrome`, o prerender falha graciosamente e o site continua funcionando como SPA (o SEO recente do `index.html` + defaults do react-helmet no runtime ainda funcionam pro Googlebot, que executa JS).



## Iteração 35 (2026-02-15) — SSG **browser-free** (WhatsApp/LinkedIn OK sem Chromium)

### Problema
- O prerender via Puppeteer funcionava no preview (onde há Chrome no pod), mas **falhava silenciosamente no build de deploy da Emergent** — que não tem Chromium instalado. Resultado: site produção subia como SPA puro, WhatsApp/LinkedIn mostravam preview em branco.

### Solução: prerender sem browser
- `scripts/prerender.mjs` **reescrito do zero** — não usa mais Puppeteer nem Chrome.
- Fluxo: lê o shell `build/index.html`, faz `fetch` das KVs (`seo`, `branding`, `site`) + coleções (`cases`, `insights`) direto no backend, e para cada rota gera um `<head>` completo (title, description, canonical, hreflang, Open Graph, Twitter, JSON-LD) injetado antes do `</head>`. Escreve `build/<rota>/index.html`.
- **Vantagens**: (a) roda em qualquer ambiente Node, sem dependência de Chromium — funciona em CI/CD constrained; (b) ~5s pra 96 rotas (vs 90s antes); (c) determinístico; (d) `process.exit(0)` no catch → nunca quebra o build.
- Fallback grácil: se o backend está fora, ainda emite as rotas estáticas com os defaults do CMS `seo`.

### Cobertura
- 96 rotas emitidas quando o backend responde: 8 seções × 4 (raiz + 3 locales) + todos os cases e insights com prefixos `/pt-br`, `/en`, `/es-py`.
- Meta tags validadas: title único, canonical apontando pro domínio custom, `og:image` real do case/insight (não mais fallback), descrição de ~200 chars.

### Dependências removidas
- `puppeteer-core` e `express` **removidos** de `devDependencies` (não precisam mais).

### Manter válido
- `public/index.html` continua com fallback OG completo pra crawlers que acessem a raíz sem o snapshot pré-renderizado.
- Sitemap dinâmico backend (`/api/sitemap.xml`) segue como fonte pra Google Search Console.
- Runtime helmet (`SEO.jsx`) segue sobrescrevendo tags no client — só que agora o crawler já vê os valores certos ANTES do JS rodar.

### Ação necessária do usuário
- **Save to GitHub → Redeploy**. Após o novo deploy, testar `https://agenciaplaces.com.br/cases/edge-tower` no [Facebook Sharing Debugger](https://developers.facebook.com/tools/debug/) e no [LinkedIn Post Inspector](https://www.linkedin.com/post-inspector/) — vão mostrar o card correto imediatamente.

## Iteração 36 (2026-02-15) — Fix definitivo: **duplicação de meta tags eliminada**

### Diagnóstico
Investigação em produção com `curl -A "facebookexternalhit/1.1" https://agenciaplaces.com.br/cases/van-gogh-...` revelou:
- Header `x-rendered-by: crawler-renderer` → Emergent tem edge-SSG próprio que roda o SPA + react-helmet-async para todos os bot user-agents (WhatsApp, Facebook, LinkedIn, Twitter, etc).
- HTML retornado tinha DOIS `<title>`, DOIS `og:title`, DOIS `og:image`, DOIS `canonical`... — um do helmet + um da minha pré-renderização + um do fallback estático no shell.
- Resultado: WhatsApp/LinkedIn pegavam a tag "errada" (às vezes a fallback do shell, outras a do helmet).

### Solução
1. **Desabilitado `postbuild` prerender** (`package.json` — script `postbuild` removido). O prerender era redundante e causava duplicação sobre o edge-SSG da Emergent.
2. **Removidas tags SEO estáticas do `public/index.html`**: apagados `<title>`, `<meta name="description">`, `<meta name="robots">`, `<meta property="og:*">`, `<meta name="twitter:*">`, `<link rel="canonical">`, `<script application/ld+json>`. Comentário explicativo colocado no lugar.
3. **`SEO.jsx` ficou a única fonte** de tags SEO — helmet renderiza tudo em runtime, tanto no cliente quanto no edge-SSG da Emergent.
4. **Fix bônus em `SEO.jsx`**: `og:image` agora sempre absolutiza URLs relativas (ex: `/api/media/xxx` → `https://agenciaplaces.com.br/api/media/xxx`) — antes o WhatsApp rejeitava silenciosamente por não ser URL absoluta.

### Validação (preview + local)
Todas as rotas testadas retornam **1 título único, 1 og:title, 1 og:image, 1 canonical**:
| Rota | doc.title | og:image |
|---|---|---|
| `/` | Places · Real Estate Marketing Agency | og-default.jpg |
| `/sobre` | Sobre \| Places | og-default.jpg |
| `/cases` | Conheça nosso portfólio de cases. \| Places | og-default.jpg |
| `/cases/edge-tower` | Edge Tower — Edge Group \| Places | cover real do case |
| `/insights/proposta-de-valor` | A importância da Proposta de Valor... | cover real do insight |
| `/contato` | Venha tomar um café. \| Places | og-default.jpg |

### Arquivos alterados
- `/app/frontend/package.json` — removido `postbuild`
- `/app/frontend/public/index.html` — removidas tags SEO estáticas
- `/app/frontend/src/components/places/SEO.jsx` — absolutização de `og:image`
- `/app/frontend/scripts/prerender.mjs` — arquivo mantido no repo mas sem invocação (pode ser deletado a qualquer momento)

### Ação necessária do usuário
- **Save to GitHub → Redeploy**. Após o deploy, testar em: [Facebook Sharing Debugger](https://developers.facebook.com/tools/debug/), [LinkedIn Post Inspector](https://www.linkedin.com/post-inspector/), [Twitter Card Validator](https://cards-dev.twitter.com/validator), e enviar link real no WhatsApp — vão mostrar preview correto com título, descrição e imagem específicos da rota.


## Iteração 37 (2026-02-15) — Geo-SEO + Landing Page Generator (CMS)

### Fase A — Geo-SEO Nacional/Regional (dominância SERP local)
- **Cobertura**: 27 capitais do Brasil + 90+ cidades relevantes de cada UF (Sinop, Uberlândia, Anápolis, Santo André, Campinas, etc.) + Portugal (Lisboa, Porto, Algarve, Aveiro, Leiria + todos os distritos + Funchal/Açores) + Paraguai (Assunção + principais).
- **URLs (dois padrões por cidade)**:
  - `/marketing-imobiliario-{cidade}` — **canonical** (keyword-rich, peso máximo Google).
  - `/{cidade}` — curta (aponta `rel=canonical` pra keyword-rich, evita duplicidade).
- **Roteamento**: React Router 6 não parseia `:param` grudado em prefixo com `-`, então usamos único catch-all `/:citySlug` no fim do App.js + `GeoLanding` distingue os dois padrões via slug prefix.
- **Página**: reusa 100% do layout `<Home />` (com prop `skipSEO`) e injeta em runtime via helmet:
  - `<title>` = "Agência de Marketing Imobiliário em {Cidade}/{UF} | Places — 35 anos de mercado"
  - Meta description, robots, canonical, hreflang alternates
  - Open Graph + Twitter Cards por cidade
  - Meta `geo.region`, `geo.placename`, `geo.position`, `ICBM` (LatLng)
  - JSON-LD **ProfessionalService** com `areaServed`, `geo.GeoCoordinates`, `knowsAbout` (variações keyword-rich)
  - JSON-LD **BreadcrumbList**
  - H1 keyword-rich `sr-only` (invisível pro user, presente pro Google)
  - Badge visível "Atendimento local · {Cidade} / {UF}" acima do hero
- **Sitemap**: `/api/sitemap.xml` agora emite ~200 URLs de cidade (× 2 padrões) + ~28 static + cases + insights + LPs = 366+ URLs.
- **Arquivos**: `/app/frontend/src/data/cities.js`, `/app/frontend/src/pages/GeoLanding.jsx`, `/app/backend/geo_cities.py`, mudanças em `App.js`, `Home.jsx`, `server.py`.

### Fase B — Landing Pages CMS (drag-drop, 13 tipos de bloco)
- **Backend**: nova collection `cms_landing_pages` (usa endpoints admin dinâmicos `/admin/{coll}`). Endpoints públicos:
  - `GET /api/lp/{slug}` — só retorna se `published=true`.
  - `POST /api/lp/{slug}/submit` — captura submissão + espelha como Lead em `cms_leads`.
  - `GET /api/admin/lp-submissions/{slug}` — admin lista submissões.
- **13 tipos de bloco** (drag-drop reordenável, cada um com spacing_px + bg opcional):
  1. `hero` (imagem/video bg, overlay, título grande, CTA)
  2. `richtext` (TinyMCE, alinhamento, largura, bg)
  3. `image` (com legenda, alt, largura)
  4. `gallery` (grid configurável 2-6 colunas)
  5. `video` (YouTube/Vimeo/MP4)
  6. `features` (grid de benefícios com ícones lucide-react — pega qualquer nome)
  7. `testimonial` (múltiplos, com avatar/cargo)
  8. `form` (múltiplos por LP, IDs distintos, campos customizáveis: text/email/tel/textarea/select/checkbox)
  9. `cta` (múltiplos botões, estilos primary/yellow/orange/whatsapp/outline; **WhatsApp** com telefone + mensagem inicial)
  10. `spacer` (altura + bg)
  11. `divider` (linha/tracejada/grossa)
  12. `html` (sanitized DOMPurify, iframes permitidos)
  13. `stats` (números grandes com sufixo)
- **SEO por LP**: meta title/description/og_image + noindex toggle + canonical automático.
- **Tracking por LP**: Google Analytics (G-ID), Meta Pixel, GTM — injetados no `<head>` só quando configurados.
- **UTM auto-captura**: qualquer LP captura `utm_source/medium/campaign/content/term`, `gclid`, `fbclid` da querystring e envia junto com submission.
- **Publicação**: toggle "Publicada" (default false → rascunho invisível). LP rascunho retorna 404 pro público.
- **Admin**:
  - `/admin/landing-pages` — lista com status, ver-ao-vivo, copiar URL.
  - `/admin/landing-pages/:id` — editor completo (identificação + SEO + tracking + blocos drag-drop + submissões inline).
- **Arquivos**:
  - `/app/frontend/src/admin/components/LPBlocksEditor.jsx` (~500 LoC)
  - `/app/frontend/src/admin/pages/LandingPages.jsx`
  - `/app/frontend/src/pages/LandingPage.jsx` (renderer público, ~350 LoC)

### Validação
- 5 cidades testadas: Lisboa (PT), Goiânia (BR), Assunção (PY), Sinop (BR), Uberlândia (BR) → todas com title/canonical/og:title/geo.region/H1 corretos por cidade.
- LP demo criada e testada end-to-end: submit funcionou, salvou em `cms_lp_submissions` com UTM (`utm_source=teste`, `utm_campaign=validacao`) e espelhou em `cms_leads` com `source=lp:{slug}`.
- Sitemap: 366 URLs, incluindo `marketing-imobiliario-{cidade}` (canonical) + `/{cidade}` (curta) + LPs publicadas.

### Ação necessária do usuário
- **Save to GitHub → Redeploy** — sem redeploy, produção não tem essas rotas.
- **Google Search Console**: submeter sitemap `https://agenciaplaces.com.br/api/sitemap.xml` (já dinâmico).
- **Meta tags de verificação**: se quiser Google Business Profile por cidade, cadastrar cada uma no GBP e adicionar `verification` em SEO Global.

## Marca "places" nas Landing Pages (2026-02-13)

### Objetivo
Toda LP passa a exibir a marca no canto superior direito, com contraste configurável — atendendo ao pedido de "ter a marca da agência" já na LP.

### Implementação
- **Header sticky global** por LP (`lp.header`):
  - `enabled` (bool) — mostra a marca fixa no topo direito sobre todos os blocos.
  - `brand_color` — "white" (default) ou "black". Só a tipografia muda; o hexágono continua com a animação padrão (laranja → verde → amarelo).
  - `link` — para onde clica (default `/`).
  - Editor: `Marca no topo (sticky)` em `/admin/landing-pages/:id`.
- **Brand per-Hero** (`block.show_brand` + `block.brand_color`):
  - Toggle e cor por bloco Hero (via `LPBlocksEditor` → `HeroEditor`).
  - Novos Heroes já vêm com `show_brand: true, brand_color: "white"` por padrão.
  - Se o Header sticky global estiver ativo, o brand do Hero é ocultado automaticamente (evita duplicação).
- **Template Places Premium** — já vem com `header.enabled=true` e Hero com `show_brand=true`.

### Arquivos
- `/app/frontend/src/pages/LandingPage.jsx` — renderer com brand sticky + brand per-hero (usa `PlacesLogo`).
- `/app/frontend/src/admin/components/LPBlocksEditor.jsx` — toggle no HeroEditor.
- `/app/frontend/src/admin/pages/LandingPages.jsx` — painel "Marca no topo (sticky)" no editor de LP.
- `/app/frontend/src/data/lp_templates.js` — template com brand ligado por padrão.

## Fix — Thumbnail do autor em Insight Detail (2026-02-13)
- Antes: `<div className="w-10 h-10 rounded-full bg-neutral-300" />` — círculo cinza fixo.
- Depois: resolve `author_bios` (mesma fonte da bio no fim do post) → se tiver `photo`, mostra a foto; se não, mostra iniciais em círculo com gradiente laranja→amarelo (visual condizente com o resto da marca).
- Arquivo: `/app/frontend/src/pages/InsightDetail.jsx` (linhas ~74-83, 110-119).
- `data-testid`: `insight-author-thumb` (foto) / `insight-author-thumb-fallback` (iniciais).

## Traduzir Tudo (IA em massa) — 2026-02-13
Página `/admin/translate-all` (link "Traduzir Tudo (IA)" na sidebar). Roda um job em background que varre `cases + insights + jobs`, traduzindo campos `TRANSLATABLE_FIELDS_BE` do PT para EN/ES via `_translate_one_field` (Claude Sonnet, Emergent LLM Key).

- Default `only_missing=true` — pula campos já traduzidos (idempotente + econômico em créditos).
- Job singleton: só uma tradução em massa por vez (evita duplicação e reforça budget LLM).
- Progresso em `cms_translate_jobs` (total, done, errors[]). Frontend faz polling a cada 3s.
- Endpoints:
  - `POST /api/admin/translate-all` → dispara job em background.
  - `GET /api/admin/translate-all/status` → progresso + erros parciais.

## Geo-SEO Analytics — 2026-02-13
Página `/admin/geo-analytics` (link "Geo-SEO Analytics" na sidebar). Ranking das cidades que mais recebem tráfego + leads nas 366 URLs Geo-SEO (`/:cidade` + `/marketing-imobiliario-:cidade`).

- `GeoLanding` grava uma visita por sessão em `cms_geo_visits` (throttled via `sessionStorage`).
- Endpoint público `POST /api/geo/track` (fire-and-forget do frontend).
- Endpoint admin `GET /api/admin/geo-analytics?days=30` agrega visits (últimos N dias) + leads (junta com `cms_leads` onde `source` inicia com `geo:`).
- UI: 3 cards totais + tabela ranqueada com visits/leads/conv%/última visita + link pra abrir a página.

## Marca "places" customizável por LP — 2026-02-13
Além de `enabled/brand_color/link`, o campo `lp.header` agora aceita:
- `logo_speed_ms` — velocidade da animação do hexágono (ms). Vazio = padrão do site (1600ms).
- `logo_colors` — lista de cores separadas por vírgula (`#FF5E00, #00B247, #FFD400`). Vazio = paleta padrão laranja/verde/amarelo.
Passa como props para `PlacesLogo` (`speedMs`, `colors`) tanto no header sticky quanto no brand per-Hero. Útil pra LPs com identidade visual própria (co-branding, campanhas sazonais, incorporadoras com paleta específica).


## Iteração 38 (2026-06) — LP: estilo por dobra, blocos 100% editáveis, cases automáticos

### Ordenação dos Insights na Home
- `Home.jsx`: os 3 previews de Insights agora saem do **mais recente para o mais antigo** (mesma regra da página `/insights`: `year` desc + `created_at` como desempate). Antes era só `INSIGHTS.slice(0,3)` na ordem bruta do Mongo.

### Estilo por dobra (bloco) — cores + espaçamento + altura
Novo painel **"Estilo"** no header de cada bloco do `LPBlocksEditor` (colapsável, botão fica preto quando há customização). Campos gravados no bloco:
- Cores (color picker + hex): `bg_color`, `title_color`, `body_color`, `accent_color`, `btn_bg`, `btn_text`. Vazio = herda o design do template.
- Espaçamento/altura: `pad_top` (espaço acima), `pad_bottom` (espaço abaixo), `min_height` (0 = automática).
- `pad_top` mantém `spacing_px` em sincronia (retrocompatível com LPs antigas).
- Renderer (`LandingPage.jsx` → `blockWrap()`): converte em inline-style + CSS vars (`--lp-title`, `--lp-text`, `--lp-accent`, `--lp-btn-bg`, `--lp-btn-text`) e classes-marcador `.lp-c-title/.lp-c-text/.lp-c-accent/.lp-c-btn/.lp-minh` — regras em `index.css`. Bloco sem cor custom renderiza idêntico ao antes.

### 6 blocos que eram "travados" agora são editáveis
`multi_step_form`, `logos_band`, `faq`, `process_timeline`, `services_grouped`, `case_showcase` eram renderizados na LP pública mas **não tinham editor no CMS** (conteúdo vinha fixo do template). Foram criados editores completos com reorder (↑↓) e adicionados ao menu de "adicionar bloco" — total de **19 tipos**.

### Cases da LP com thumb importada do site
- `case_showcase` ganhou `case_slugs: []`. No CMS: grid visual com todos os cases reais (thumb + título + incorporadora), clique para marcar/desmarcar + reordenar.
- Renderer puxa do `useContent()`: **cover (thumb), título, incorporadora + cidade/UF, categorias, link `/pt-br/cases/{slug}`, resumo de situação/solução** (HTML stripado, 200 chars). 100% automático.
- `block.cases` (digitado à mão) segue como fallback de LPs antigas, com aviso no CMS.

### Hero da LP
- Campos novos editáveis: `eyebrow`, `cta_secondary_label/link`, `microproof`.
- **Selo Google Partner**: `show_google_partner` + `google_partner_label` + `google_partner_image` (upload opcional substitui o selo gerado em código, que usa o "G" oficial em 4 cores).
- Imagem de fundo do hero já existia (campo URL + upload) — label reforçada.
- Template Premium já vem com o selo ligado.

### Geo-SEO Analytics — agrupamento regional
Toggle **Por cidade / Por UF-distrito / Por país** (`GeoAnalytics.jsx`, agregação no client usando `data/cities.js`). Colunas somam visitas + leads e mostram quantas cidades compõem cada grupo.

### Traduzir Tudo — alerta de conclusão
`TranslateAll.jsx` detecta a transição `running → done/error` no polling e dispara **toast persistente + notificação nativa do navegador** (pede permissão ao iniciar o job). Sem provedor de e-mail por decisão do usuário.

### Auto-tradução ao publicar
`server.py`: `_maybe_auto_translate()` é chamado no `POST /admin/{coll}` e `PUT /admin/{coll}/{id}` para `cases` e `insights` visíveis (não `is_hidden`/`is_deleted`) → agenda `_auto_translate_doc()` em background, que traduz **só os campos ainda vazios** para EN/ES via Claude. Idempotente: item já traduzido não gera chamada LLM.

### Validação (preview)
- LP de teste renderizou: fundo #0B1020, títulos amarelos, texto azul, accent/botão magenta, altura mínima 400px, pads 20/20 — tudo aplicado corretamente.
- Selo Google Partner + marca com paleta custom no hero: OK.
- `case_showcase` importou 2 cases reais com thumb, incorporadora, cidade, categorias e textos: OK.
- CMS: painel Estilo (6 pickers + 3 sliders), 19 botões de bloco, seletor de 8 cases, prévia animada da marca: OK.
- Auto-tradução validada direto no serviço (`title` PT → EN/ES corretos).
- Geo Analytics: agrupamento por UF ("GO · Goiás") e por país: OK.

### Pendente de ação do usuário
- **Save to GitHub → Redeploy** para levar tudo pra produção.

### Fix — marca da LP: não-fixa + alinhamento pixel-perfect (2026-06)
- **Não é mais fixa**: o brand do topo saiu de `position: fixed` para `absolute` dentro do `.lp-root` (que virou `relative`). Rola junto com a página. Bônus: `fixed` calculava o container centralizado sobre a largura do *viewport* (incluindo barra de rolagem), o que já introduzia desvio.
- **Causa raiz do desalinhamento (16px)**: a `<section>` do hero é `flex`, então o container interno (`max-w-5xl mx-auto px-6 md:px-12`) encolhia para o **max-content (992px)** em vez de ocupar os 1024px do `max-w-5xl` — porque o `h1` tem `max-w-4xl` (896px) e ditava a largura. Corrigido com **`w-full`** no container do hero.
- **Medição pós-fix** (viewport 1920): `brand.left = 496` · `h1.left = 496` · `subtitle.left = 496` · `cta.left = 496` → **delta 0.00px**. Após rolar 1200px, `brand.top = -1200` (confirma que rola junto).
- Labels do CMS atualizadas: "Marca no topo (sticky)" → "Marca no topo da página".

### Iteração 39 (2026-06) — WhatsApp/bot nas LPs, repositório de leads, marcas de clientes

**WhatsApp do balãozinho editável (era travado no template)**
`LandingPages.jsx` não tinha editor para `sticky_cta` nem `exit_intent` — os valores só existiam no template Premium. Agora há 3 painéis novos no editor de LP:
- **Balãozinho WhatsApp + CTA fixo**: liga/desliga, número de destino (DDI+DDD), texto do botão mobile, mensagem inicial pré-preenchida e % de rolagem para aparecer.
- **Bot Marina nesta LP**: liga o mesmo widget da home por LP, com override opcional de número de WhatsApp, mensagem e delay (vazio = herda `/admin/chatbot`).
- **Pop-up de saída (exit intent)**: liga/desliga, título, subtítulo, texto do botão, delay e % de rolagem.

**Bot Marina nas LPs**
`ChatBubble` ganhou props `override` (merge sobre `chatbot_config`, ignorando campos vazios) e `offsetBottom` (sobe o widget quando há o balão de WhatsApp na mesma esquina — offset de 84px aplicado automaticamente). `hide_on_paths` global é ignorado quando há override (a LP decide). Renderizado em `LandingPage.jsx` quando `lp.chatbot.enabled`.

**Repositório de Leads (CMS)** — `/admin/leads`
Backend: `GET /api/admin/all-leads` + `GET /api/admin/all-leads.csv`. Normaliza e junta:
`cms_leads` (forms de LP, PDF lead-gate, Geo-SEO) + `leads` (contato institucional) + `cms_chatbot_leads` (bot, com conversa completa), e anexa o payload bruto de `cms_lp_submissions` (campos customizados de cada formulário) ao lead correspondente. Filtros: período (tudo/7/30/90), grupo de origem, busca textual. Export CSV respeita os filtros.
Frontend: `LeadsRepository.jsx` com chips de origem + contadores, busca com debounce, linha expansível (dados capturados, UTM, link da página, botão "Abrir WhatsApp"). Link na sidebar: **Repositório de Leads**.

**Marcas de clientes**
- **Home**: o logo tinha cap fixo de `max-h-10/12` (40–48px) dentro de uma célula de ~140px → parecia minúsculo. Agora escala por **% da altura da célula** (padrão 72%) com `object-contain`, o que também faz **upscale** de logos pequenos. Medição: caixa do logo passou de 48px para **170×82px**.
- Novos controles em **Hero & Cases · Layout** → seção "Home · Marcas de clientes": slider de tamanho do logo (30–95%), logos por página e segundos de rotação (`home_sections.clients_logo_scale / clients_page_size / clients_rotate_sec`).
- **LP — bloco "Faixa de logos"**: passa a **importar as marcas do site** (`use_site_clients`, ligado por padrão). Sem seleção = todas; com seleção (`client_names`) = só as escolhidas, na ordem. Também tem colunas por linha (3–8) e slider de tamanho. Logos manuais continuam disponíveis se o toggle estiver desligado. Detecta fundo escuro da dobra e inverte os logos para branco automaticamente.

**Validação**
- `/api/admin/all-leads` retornou 6 leads agrupados (`contato: 4, chatbot: 1, lp: 1`) com o campo customizado `empreendimento` preservado; CSV OK.
- LP de teste: 12 logos importados do site, bot Marina visível acima do balão de WhatsApp, `wa.me/5562988887777?text=Ola%20da%20LP` correto.
- CMS: painéis de WhatsApp/bot/exit-intent presentes, seletor com 12 marcas, Repositório de Leads com filtro por origem e detalhe expandido.

## Iteração 40 (2026-12) — Área de Inteligência na Área do Cliente

Decisões do usuário: Meta/Google Ads por upload agora (API depois) · todos os módulos de uma vez · cliente **e** equipe Places podem subir planilhas · IA = **GPT-6 Luna** (Universal Key) · planilha real de referência enviada (`BANANA MENINA - RELATORIO DE CLIENTES.xlsx`) · "dê um show em usabilidade".

### Backend — `/app/backend/intelligence.py` (novo, ~700 linhas)
Registrado em `server.py` via `register_intel_routes(client_router, db, make_get_current_client(db), put_object, get_object)` e `register_intel_admin_routes`.

Coleções: `ci_sources` (pool de arquivos), `ci_rows` (linhas normalizadas), `ci_insights` (cache por fingerprint).

- **Ingestão**: `.xlsx/.xls/.csv`, até 25MB, 50k linhas/arquivo. Arquivo original vai para o Emergent Object Storage (`places-cms/intel/{client_id}/{uuid}.ext`) → re-download byte a byte idêntico.
- **Detecção de cabeçalho** (`_detect_header`): planilhas de CRM reais vêm com título e linha vazia antes dos cabeçalhos. Pontua as 12 primeiras linhas (texto curto + unicidade + preenchimento da linha seguinte − penalidade por profundidade). Calibrado com o arquivo real do usuário (cabeçalho na linha 3). `_tidy` descarta colunas vazias, "Unnamed" e colunas de numeração sequencial.
- **Mapeamento semântico**: 28 campos canônicos com sinônimos (nome, documento, renda/salário, nascimento, estado_civil/DescEstCiv, bairro/setor, estado/uf, origem, convertido, motivo…). Fuzzy ordenado por tamanho de sinônimo, então "DATA DE NASCIMENTO" vira `nascimento` e não `data`. No arquivo real: 15/15 colunas mapeadas corretamente.
- **Dashboard adaptativo** (`build_dashboard`): perfila cada coluna (numeric/date/category/text + % preenchido) e **gera** KPIs e gráficos conforme o que existe — série temporal por mês, distribuições (pizza até 6 valores, barra acima disso), ticket médio por segmento, faixa etária nomeada, histogramas. Colunas-ruído (CEP, CPF, telefone, nascimento) ficam fora de linha do tempo e histograma. Retorna também `detected_columns` e `missing_recommended`.
- **Insights de IA**: `POST /intel/{module}/insights` → GPT-6 Luna (emergentintegrations) com schema JSON fixo: `headline`, `insights[{title,severity,confidence,metric,body,tip}]`, `experiments[{title,hypothesis,how}]`, `data_gaps[]`. Cache por `fingerprint` (hash das fontes ativas + nº de linhas) → mexeu no pool, os insights ficam `stale` e a UI avisa.
- **Dashboard Geral**: `GET /intel/overview` cruza os módulos → funil **leads → visitas → vendas** com taxa de passagem, CPL, CAC e as 3 taxas de conversão. Funil só aparece com 2+ etapas preenchidas.
- Guia de colunas por módulo + `GET /intel/template/{module}.csv`.

Rotas: `POST /intel/{module}/upload`, `GET /intel/{module}/sources`, `PATCH /intel/sources/{id}` (ativo/inativo), `DELETE /intel/sources/{id}`, `GET /intel/sources/{id}/download`, `GET /intel/{module}/dashboard`, `GET|POST /intel/{module}/insights`, `GET /intel/overview`, `GET /intel/guide/{module}`. Admin: `POST /api/admin/intel/{client_id}/{module}/upload`, `GET /api/admin/intel/{client_id}/sources`.

### Frontend
- `cliente/pages/Inteligencia.jsx` — 6 abas (Dashboard Geral, Compradores, Sustentação, Leads, Visitas, Pesquisas externas). Rota `/cliente/inteligencia` + item "Inteligência" na sidebar.
- `components/intel/SourcePool.jsx` — drag-and-drop multi-arquivo, cartão por fonte com **toggle ativo/inativo**, linhas/colunas/tamanho, re-download do original, remoção, selo "enviado pela Places", e modal "Guia de colunas recomendadas" (fecha com ESC) + download do modelo .csv.
- `components/intel/DynamicDashboard.jsx` — KPIs + gráficos Recharts montados a partir do spec do backend, chips com as colunas lidas e alerta âmbar das colunas ausentes. Legenda clicável esconde séries.
- `components/intel/InsightsPanel.jsx` — cards de insight com severidade, confiança, métrica e **dica acionável**; seção "Próximos testes de marketing"; "O que elevaria a precisão"; aviso de análise desatualizada; botão Exportar PDF.
- `components/intel/FunnelChart.jsx` — funil animado com taxa de passagem, etapa clicável.
- `components/intel/reportPdf.js` — jsPDF + autotable: capa Places, fontes usadas, KPIs, funil, **gráficos da tela convertidos de SVG para imagem**, insights com dica, testes de marketing e lacunas de dados.
- `admin/pages/IntelUpload.jsx` — `/admin/intel-upload`: equipe Places sobe planilha escolhendo cliente + módulo.
- Dependências novas: `jspdf`, `jspdf-autotable` (frontend) · `openpyxl` (backend).

### Validação (preview, cliente `cliente.demo@places.com.br`)
- Planilha real (164 linhas, cabeçalho na 3ª linha): 15 colunas mapeadas, KPIs idade média 45,4 e renda média R$ 15,3 mil, 8 gráficos.
- IA gerou 5 insights com números reais ("Salário preenchido em 48% dos registros", "159 de 164 em GO"), 3 testes de marketing e 5 lacunas.
- Download devolveu arquivo **idêntico** ao original (cmp OK). Toggle off → dashboard vazio; toggle on → volta.
- Upload pela UI, guia de colunas, PDF baixado (`places-inteligencia-compradores-2026-12-07.pdf`), upload pelo admin em nome do cliente: todos OK.
- Funil com dados de teste: 420 leads → 138 visitas (32,9%) → 164 vendas; CPL R$ 93,18; CAC R$ 238,63.

### Observação
Ficaram no pool do cliente demo, para o usuário explorar: `ref.xlsx` (arquivo real enviado), `leads.csv` e `visitas.csv` (**dados sintéticos de teste** — podem ser removidos com um clique no próprio pool).

### Backlog desta área
- P1: integração direta com Meta Ads e Google Ads (precisa de token de cada conta de anúncio).
- P2: cruzamento entre módulos no mesmo insight (ex: motivo de não compra × canal de origem).
- P2: agendar reanálise automática quando uma fonte nova entra.

### Ajuste — reatividade total do painel (mesma iteração)
Pedido: "subi um arquivo a mais, já recalibra; se for o caso surge mais um gráfico, já altera os insights — no máximo com um breve carregamento. E esses arquivos ficam fixos no pool."
- `runInsights(module, force, auto)`: a IA passou a rodar **sozinha** sempre que o fingerprint do pool muda (upload, remoção, ativar/desativar). O botão virou "Reanalisar" (força manualmente).
- `loadModule(module, soft)`: recarga `soft` mantém o painel na tela enquanto recalcula (sem piscar esqueleto), com a faixa "Recalibrando o painel com o pool atual de arquivos…".
- `InsightsPanel` mostra "A IA está relendo os dados com o pool atual…" durante a releitura.
- Identificadores (nome, e-mail, telefone, CPF, endereço, comentário) deixaram de virar gráfico de distribuição.
- **Teste real medido**: pool com 1 arquivo (164 linhas) → 3 KPIs, 8 gráficos, 7 colunas recomendadas faltando. Subindo uma 2ª planilha com colunas comerciais (96 linhas) → 260 linhas, **5 KPIs** (surgiram Volume total e Ticket médio), **22 gráficos** (surgiram evolução de vendas, ticket médio por empreendimento/tipologia/forma de pagamento/origem/corretor) e **0 colunas faltando**. Removendo o arquivo, volta a 8 gráficos e 3 KPIs, com insights regerados automaticamente (stale = false).

## Iteração 41 (2026-12) — Plataforma de B.I.: funil completo, cruzamentos e Leitura de Pesquisa

### Funil de 5 etapas (menu em formato de funil)
`FUNNEL_ORDER = audiencia → contatos → leads → visitas → compradores`, mais `sustentacao` e `pesquisas` fora do funil.
- **Audiência geral**: alcance, impressões, cliques, frequência, investimento por canal.
- **Contatos gerais**: cadastros sem interesse real (volume bruto).
- **Leads no CRM**: cards gerados pelo atendimento por IA (interesse real).
- **Visitas agendadas**: agendamento, comparecimento/no-show, conversão.
- **Compradores**: quem assinou.
`FunnelNav.jsx` desenha o menu como funil (cada etapa 11% mais estreita), com volume por etapa e marcação de "sem dados".

### "Usamos esta etapa para aferir…" (`PURPOSE` no backend + `PurposeCard`)
Cada seção abre com papel no funil, o que é a etapa e 4–5 leituras que ela permite. Inclui o Dashboard Geral.

### Compradores — camada profunda (`_buyer_deep_dive`)
Novos campos canônicos e análises, todos condicionais à existência da coluna:
- Entrada paga (média, total, % sobre o valor) e **faixas de entrada** (até 5%, 5–10%, 10–20%, 20–30%, +30%).
- Parcela média, maior parcela da carteira, **"em que parcela cada comprador está"** (concentração e risco de inadimplência).
- % de **fluxo de pagamento aprovado**.
- **Morar ou investir**, **primeira ou segunda moradia**, **com ou sem filhos**.
- **VGV gerado por canal de mídia** (venda, não só lead).
- Leitura do documento: **PF × PJ**, **região fiscal de emissão do CPF** (9º dígito — dado derivado do próprio número, revela migração), CPFs com dígito inválido e documentos duplicados.
- **Receita Federal**: não existe base pública de CPF (LGPD). Implementado o que é legítimo e offline (validação + região fiscal + duplicidade). Enriquecimento via provedor pago (Serasa/BigData Corp/Assertiva) fica pendente da chave do cliente.

### Números + percentuais em TODOS os indicadores
`_with_pct()` anexa `pct` (e `total`) a toda série do backend; gráficos de média usam `pctMode: "index"` (% da média geral). No frontend: tooltip customizado (valor + %), `LabelList` com valor acima da barra e % dentro, rótulo e legenda da pizza com valor e %.

### Dashboard Geral — cruzamento real
`GET /intel/overview` agora percorre as 5 etapas: funil com taxa sobre a etapa anterior, **CPL, custo por visita, CAC, ROAS, VGV** e as 5 taxas de passagem (audiência→contato, contato→lead, lead→visita, visita→venda, lead→venda).
`POST|GET /intel/cross-insights` → insights **de cruzamento** (schema próprio, campo `crosses`) que procuram padrões que nenhuma etapa isolada mostra. Rodam automaticamente quando o fingerprint do funil muda.

### Leitura de Pesquisa (`research_reader.py` + `LeituraPesquisa.jsx`)
Módulo fora do funil. Drag-and-drop de **PDF** com origem pré-configurada (Brain, Data Store, Core, outra). Extrai texto com `pypdf` (até 90k caracteres), guarda o original no Object Storage e manda para GPT-6 Luna com um schema que devolve: título, headline, resumo executivo, **metodologia e vieses identificados**, indicadores com leitura, **gráficos** (viram Recharts), o que o material afirma, **o que o material NÃO disse (conjecturas com raciocínio, implicação e confiança)**, contradições, oportunidades escondidas, riscos subestimados, **perguntas que a pesquisa deveria ter feito** e recomendação Places para 30 dias. Export em PDF próprio (`researchPdf.js`).
Rotas: `POST /research/upload`, `GET /research/docs|sources`, `POST /research/{id}/read`, `GET /research/{id}/download`, `DELETE /research/{id}`.

### Integrações por etapa (`CONNECTORS`)
Cada etapa lista as fontes que aceita (Meta Ads, Google Ads, TikTok, Órulo/ZAP/VivaReal, CV CRM, Facilita, Salesforce, Anapro, ERP UAU, Sienge, Mega, Zendesk, Movidesk, Brain/Data Store/Core) com o caminho atual por planilha e o encaixe pronto para API.

### Menu da Área do Cliente em 5 categorias
**Conta** (Visão Geral, Documentos & Contrato, Financeiro, Demandas, Arquivo de Entregas) · **Inteligência** (Funil & Dashboards, Leitura de Pesquisa) · **Projetos** (Projetos & Campanhas, Acompanhamento) · **Mercado** (Radar Órulo, Radar FipeZap, IBGE Demográfico) · **Avaliação** (Pesquisas Talkie). Grupos sem item visível somem; feature flags preservados.

### Validação (preview)
- Funil renderizado com 5 etapas, volumes e taxas (420 leads → 138 visitas 32,86% → 164 compradores). KPIs: CPL R$ 93,18 · custo por visita R$ 283,59 · CAC R$ 238,63.
- Rótulos de % conferidos no DOM: `100 · 61%`, `58 · 35,4%`, `84 · 53,2%`, `19,9%` etc.
- Leitura de Pesquisa com PDF real: 8 indicadores, 5 gráficos, **6 conjecturas** (ex.: "A afirmação de demanda reprimida não está demonstrada", "Instagram funciona como etapa de validação, não só vitrine"), contradições e 3 perguntas faltantes.
- Menu com os 5 grupos renderizando.

### Backlog
- P1: conexão direta Meta Ads / Google Ads e CRM/ERP (depende de credencial por cliente).
- P1: provedor pago de dados por CPF (depende de contrato do cliente).
- P2: OCR para PDFs digitalizados (hoje exige PDF com texto).

---

## Rodada 07/12/2026 — Produto como eixo, tendências WGSN e Publicações Exclusivas

### 1. Produto (empreendimento) define tudo — `backend/products.py`
Cada cliente tem N produtos e **toda** a Inteligência passou a ser escopada por `product_id`: pool de arquivos, dashboards, funil, insights, pesquisas e tendências. Reaproveita a coleção já existente do CMS (`cms_client_products`), então o funil fica amarrado ao empreendimento real de Projetos/Documentos.
- Rotas: `GET/POST/PATCH/DELETE /api/client/intel/products`, `GET /intel/products/stages`, admin `GET /admin/intel/{client_id}/products`.
- `ensure_default_product()` migra o que foi enviado antes do escopo existir (cria "Carteira geral" se o cliente não tiver produto) — nenhum arquivo antigo some.
- Remover produto é soft delete e tira os arquivos do cálculo, sem apagar nada.
- Frontend: `lib/products.js` (hook `useProducts`, produto ativo persistido em localStorage), `components/intel/ProductSwitcher.jsx` (troca, cria e edita produto), interceptor em `lib/api.js` que injeta `product_id` em `/intel`, `/research` e `/trends`.
- Sem produto, a Inteligência mostra estado vazio pedindo para definir o primeiro.

### 2. PDF onde antes só entrava planilha
`POST /intel/{module}/upload` aceita `.pdf`: vira fonte `kind="pdf"`, texto extraído com `pypdf` em `ci_docs_text`, aparece no pool como "documento · lido pela IA" e entra no contexto dos insights (`documentos_anexos`) sem poluir as tabelas. Vale também no upload da equipe Places (`/admin/intel/{client}/{module}/upload`, agora com `product_id` obrigatório).

### 3. Tendências WGSN — `backend/trends.py` + `pages/Tendencias.jsx`
Catálogo curado por ano a partir do Future Consumer da WGSN, com tese do ano, contextualização imobiliária e, por perfil, drivers e "o que muda no seu produto":
- **2027**: Privacy Keepers · Conventionalists · New Independents · Energisers.
- **2028**: The Restorers · The Ascendants · The Keepers · The Challengers.
`POST /trends/cross` cruza as tendências escolhidas com o funil real do produto via GPT-6 Luna e devolve headline, contexto de mercado, **alinhamentos e tensões com evidência numérica do cliente**, insights, movimentos de produto/discurso/mídia, watchlist e lacunas de dados. Cache por fingerprint em `ci_trend_readings`.

### 4. Pesquisas externas com metodologia explícita
`KNOWN_SOURCES` agora traz Brain (quali-quant), Data Store (quantitativa), Core (quali com levantamento de mercado), **Talkie (quali e cultural)**, WGSN (tendências) e Outra — a metodologia aparece no chip e vai no prompt, para a leitura respeitar a natureza do estudo (não tratar percentual de amostra qualitativa como estatística).

### 5. Publicações Exclusivas — `backend/publications.py` + `pages/Publicacoes.jsx`
A Places publica PDFs para todos os clientes ou para um específico (CMS: `/admin/publications`, página `PublicationsEditor.jsx`). O cliente vê a listagem com selo "novo", **badge de não lidas no menu** e aviso (toast "Ver agora") ao logar. Leitura marcada no download. Rotas: `/publications`, `/publications/unread`, `/publications/{id}/read|download`.

### 6. Mais indicadores no Dashboard Geral, sempre com número e percentual
Audiência impactada · Leads totais captados · Leads enviados ao CRM · Leads que agendaram visita · Leads convertidos em venda · Ticket médio de venda · VGV realizado · Investimento em mídia · CPL · Custo por visita · CAC · ROAS. Cada KPI carrega `hint` com a leitura percentual sobre a etapa anterior — e **omite o percentual quando as bases são de períodos diferentes** em vez de mostrar número acima de 100%. No módulo, marcos do próprio arquivo viram KPI (enviado ao CRM, agendou visita, compareceu) com número e % da base. Sinônimos novos de coluna: `crm_enviado`, `agendou_visita`, `lead_convertido`.

### 7. Correção global de estilo
`accent-orange` e `accent-yellow` não existiam como cores do Tailwind, então todo botão `bg-gradient-to-r from-accent-orange to-accent-yellow` (18 arquivos, incluindo DEMANDAR e Hector) renderizava transparente. Adicionadas em `tailwind.config.js`.

### Validação (preview, 07/12/2026)
- `/intel/products` devolve os produtos com contagem de fontes; migração atribuiu as 3 fontes legadas ao Aurora Bueno.
- Escopo conferido: Aurora (compradores 164 / leads 420 / visitas 138) vs Serena Villas Marista vazio em todos os módulos.
- Upload de PDF: `kind=pdf`, 1.379 caracteres, aparece em `dashboard.docs`.
- `POST /trends/cross` (2028): 3 alinhamentos, 3 tensões, 6 insights citando números reais ("conversão de 9,5% entre 420 leads", "parcela alta em 24 de 103 visitas").
- Insights de compradores: 6 itens com o PDF de apoio no contexto.
- Testing agent (iteration_36): todos os fluxos de UI passaram em desktop e mobile; apontamentos de UI corrigidos nesta rodada (gradiente, contagem de fontes após upload, layout mobile do seletor, percentual acima de 100%, copy da Leitura de Pesquisa).

### Backlog atualizado
- P1: conexão direta Meta Ads / Google Ads e CRM/ERP por cliente (depende de credencial).
- P1: provedor pago de dados por CPF (Serasa, BigData Corp, Assertiva).
- P1: anos novos de WGSN (2029+) entrando pelo próprio PDF do relatório.
- P2: OCR para PDFs digitalizados.
- P2: comparar dois produtos lado a lado no mesmo funil.

### Correção 07/12/2026 (tarde) — dinamismo real dos gráficos + cascata geográfica
Reclamação procedente: a planilha tinha SETOR, CEP, ENDEREÇO e E-MAIL e nenhum gráfico saía deles (10 gráficos em compradores). Causas: (a) coluna com muitos valores distintos virava `kind="text"` e era descartada — SETOR tinha 112 bairros em 164 linhas; (b) `cep`, `endereco` e `email` estavam na lista de identificadores ignorados.
- `_profile_column`: novo tipo `category_wide` (texto que se repete vira Top 15 em vez de ser jogado fora).
- `_geo_cascade()`: cascata **Estado → Cidade → Bairro/Setor** (novo tipo de gráfico `cascade`, drill-down clicável com volume e % dentro do nível acima), Top 15 de bairros, microrregiões por prefixo de CEP, KPIs de bairro líder, nº de bairros, concentração dos 5 maiores e CEPs válidos. Tabela pública de faixas de CEP por UF (`CEP_RANGES`) infere o estado pelo número e cruza com a UF declarada → KPI **"Cadastros com UF divergente do CEP"**.
- `_derived_charts()`: e-mail vira perfil digital (provedor × domínio próprio), endereço vira padrão urbano (condomínio/avenida/quadra-lote), nascimento ou idade vira **geração** (Boomer, X, Millennial, Z — ponte direta com WGSN) e toda base ganha o gráfico de **cobertura por coluna**.
- Frontend: `components/intel/CascadeChart.jsx` com breadcrumb, barras proporcionais e voltar nível.
- Resultado medido: compradores foi de 10 → **15 gráficos** e de 3 → 8 KPIs; cascata GO (159 · 97%) → Goiânia (77 · 48,4%) → 40 bairros. Leads e visitas também ganharam perfil de e-mail e cobertura.

### Ajuste 07/12/2026 — produtos empilhados
O seletor de produto deixou de ser dropdown: agora são **boxes empilhados** sempre visíveis, o selecionado com selo "em análise", e o clique troca dashboard, funil, insights e pesquisas inteiros. Editar/remover aparecem no hover de cada box.

## Rodada 07/12/2026 (noite) — Demandar, Produtos, Drive e ClickUp

### Categoria "Demandar" (nova, no menu do cliente)
8 entradas na ordem de frequência real, cada uma com formulário próprio e enxuto, com o máximo de campo em lista de seleção — `backend/demands_catalog.py` (`GET /api/client/demand-types`) e `pages/Demandar.jsx` (rota `/cliente/demandar/:kind`):
Demandar Peça · Demandar Reunião · Demandar Estratégia · Demandar Mídia · Demandar Branding/Conceito · Demandar Cotação (Produção) · Dar Feedback · Fazer Reclamação — mais "Minhas Demandas" (histórico).
Cada tipo carrega o seu departamento e frente de trabalho; o que é escolhido vira `custom_fields` e aparece tanto no card da demanda quanto na tarefa aberta no ClickUp. `DemandCreate` passou a aceitar `kind`. A pílula flutuante DEMANDAR saiu (duplicava o menu e cobria o rodapé); os botões DEMANDAR agora levam direto a Demandar Peça.

### Conta › Produtos — ficha completíssima, tudo por seleção
`backend/product_sheet.py` define a ficha inteira (fonte única): 6 seções e 38 campos — 14 select, 11 multiselect, 6 select-criável, 6 texto, 1 textarea. Seções: Identificação · O produto · Comercial · Posicionamento · Obra e prazos · Operação com a Places. Página `pages/Produtos.jsx` com abas **Ativos / Inativos**, barra de "ficha % completa", ativar/inativar sem apagar e ficha em modal. Componente novo `components/Field.jsx` (select, multiselect com checkbox, select-criável com datalist, data, textarea) — reutilizado por Demandar e pela ficha. Valor legado fora da lista é preservado como opção extra; campo esvaziado agora é removido de verdade (`$unset`). No CMS, `ClientProductsEditor` ganhou situação, momento, pasta do Drive e lista do ClickUp.

### Arquivo de Entregas = pasta do Google Drive por produto
`pages/Arquivo.jsx` virou uma grade por produto: produto com `drive_folder_url` abre a pasta compartilhada; sem link, mostra o atalho para preencher na ficha. As pastas antigas da agência continuam listadas abaixo.

### Relatório de Entregas + Acompanhamento via ClickUp
`backend/clickup.py`: `GET /clickup/status`, `/clickup/tasks` e `/deliveries/report` (entregue + em andamento + fila, por frente e por mês, com número e percentual). Token lido de `CLICKUP_API_TOKEN` **ou** do que a Places já cadastrou no CMS (`client_integrations`), e a lista vem do `clickup_list_id` do produto. **Decisão do usuário: deixar pronto e ligar depois** — sem token, as telas mostram amostra de DEMONSTRAÇÃO explicitamente marcada (`live: false`). `pages/RelatorioEntregas.jsx` exporta o PDF (`lib/deliveriesPdf.js`, validado em 24,9KB) e `Acompanhamento` ganhou o bloco "Operação no ClickUp".

### Outros ajustes desta rodada
- "Sustentação" removido do funil (backend e frontend); "Pesquisas Talkie" migrou para a categoria Inteligência e a categoria Avaliação deixou de existir.
- Empresa do cliente agora aparece ao lado do Atendimento na Visão Geral e abaixo do nome na barra lateral.
- Minhas Demandas mostra tipo, produto e todos os campos escolhidos.

### Validação
Testing agent (iteration_37): fluxos aprovados em desktop e mobile — 8 formulários distintos, envio e persistência dos `custom_fields`, ficha com 6 seções salvando e % subindo, ativar/inativar, pasta do Drive abrindo, PDF do relatório válido, bloco do ClickUp e menu sem Sustentação. Os apontamentos (limpar campo, valor legado, status padrão, pílula flutuante, detalhes na demanda, hint das frentes) foram corrigidos e reconferidos.

### Pendente para ligar o ClickUp de verdade
Token da conta ClickUp da Places + `clickup_list_id` por produto. Enquanto não vier, tudo roda em demonstração marcada.

### Ajuste 07/12/2026 (noite 2) — Demandar no topo, novos tipos e ClickUp automático
- Catálogo de demandas passou a 10 tipos, na ordem de frequência: **Peça/Material** (rótulo corrigido) · Reunião · **Ação** (nova: ativação, plantão, feirão, disparo, força-tarefa) · **Campanha** (nova: conceito + peças + mídia num pacote) · Estratégia · Mídia · Branding/Conceito · Cotação (Produção) · Dar Feedback · Fazer Reclamação.
- A categoria **Demandar virou a primeira do menu**, com fonte 11px e rótulos em linha única (medido no DOM: os 10 cabem sem corte).
- Demanda cai no ClickUp automaticamente: o token vem de `CLICKUP_API_TOKEN` **ou** do CMS (Integrações Externas) e a lista vem do `clickup_list_id` do produto, com fallback para a lista padrão. A demanda guarda `clickup_status` (`criada`, `nao_configurado`, `erro_*`); a tela de sucesso mostra o link da tarefa ou avisa que o registro será manual, e o card em Minhas Demandas idem.
- CMS › Integrações Externas ganhou **Testar conexão** (`POST /api/admin/clickup/test`), que valida token e lista e devolve o nome da lista encontrada antes de salvar.
- O usuário pulou o cartão de chaves: a integração está pronta e pode ser ligada pelo próprio CMS.

---

## 08/12/2026 — Recorrência, fechamento mensal e motor de inteligência imobiliária

### 1. Pacote de recorrência (valor contínuo na plataforma)
Objetivo do usuário: dar motivo real para o cliente voltar à plataforma sem depender de demandar, baixar material ou ver boleto.

- **Fechamento mensal inteligente** (`backend/monthly_close.py`): consolida mês a mês investimento, aquisição, funil, VGV, metas, performance contratual, entregas da Places e mercado; compara com o mês anterior; a leitura executiva é escrita por **Claude Sonnet 5.5** apenas sobre números existentes (sem dado → declara a lacuna). Publica automático (escolha do usuário), histórico permanente, **PDF via reportlab** (`GET /api/client/reports/{id}/pdf`) e aviso ao cliente. Admin pode regerar/editar narrativa (`POST /api/admin/reports/generate`, `PUT /api/admin/reports/{id}`).
- **Central de alertas** (`backend/engagement.py`): alertas nascem de fato observado — aprovação parada >3 dias, boleto vencido, contrato a ≤75 dias do fim, CPL +25%, verba <60%, meta atrás da vigência, novas vendas. Idempotentes por `dedupe_key`, com deep link e preferências por categoria (plataforma e/ou e-mail).
- **Próximos movimentos** (`backend/recommendations.py`): recomendação com o que foi identificado, evidências, oportunidade, ação, área responsável, prioridade e status; aprovada **vira demanda** (`POST /recommendations/{id}/to-demand`, validado: `dem_29d04819e066`).
- **Radar de mercado** (`backend/market_radar.py`): consolida publicações, leituras de pesquisa, tendências WGSN, Talkie e insights no contexto dos produtos da conta (14 itens na base demo).
- **Consulta inteligente** (`backend/ai_analyst.py`): o cliente pergunta sobre a própria operação; resposta cita fontes e avisa o que falta.
- **Adoção** (`cms_activity`): registro de página por usuário; visível ao cliente (escolha do usuário) e no CMS por cliente (`/api/admin/adoption/overview`).
- **E-mail transacional** (`backend/emailer.py`): Emergent Managed Resend, template fixo no servidor, guardrails de link/forms. ⚠️ No ambiente demo o envio é bloqueado pelo provedor porque `cliente.demo@places.com.br` não é entregável — com e-mail real funciona.
- **Crons da plataforma** (`.emergent/crons.yml`): `fechamento-mensal` (dia 1, 11h UTC) e `sinais-semanais` (segunda, 12h UTC) → `POST /api/cron/monthly-close` e `/api/cron/weekly-signals`, autenticados por `WEBHOOK_CRON_SECRET`, respondendo 2xx na hora e processando em background.
- **Visão Geral reorganizada**: `StrategyDeck` entra logo abaixo da faixa de resultado — fechamento, alertas, movimentos e radar primeiro; KPIs de serviço continuam, mas abaixo do resultado.
- Menu ganhou a categoria **Estratégia** (Fechamento Mensal · Próximos Movimentos · Radar de Mercado · Perguntar aos Dados · Central de Alertas com badge).

### 2. Motor de inteligência imobiliária (Funil & Dashboards)
Arquitetura preservada (etapas, pools, dashboards); o que mudou é **quem interpreta**.

- **Central de Inteligência do Produto** (`backend/product_knowledge.py` + CMS `ProductKnowledgeEditor.jsx` em `/admin/product-knowledge`): DNA estratégico (17 campos com taxonomias de classificação, padrão, vocação e diferenciais), **Visão Estratégica Places** (10 blocos + texto livre, visibilidade em 5 níveis e flag de uso pela IA), personas (planejada/pesquisa/observada), briefing por campanha e **inteligência global da Places**. Tudo versionado (`cms_knowledge_versions`) com autor e data.
- **Extração assistida**: `POST /admin/knowledge/product/{id}/extract` lê book e PDFs já cadastrados e sugere campos do DNA com o trecho que embasa — sugestão marcada como `extraido`, revisável e validável.
- **Recuperação contextual** (`backend/knowledge_retrieval.py`): documentos fatiados e indexados por produto (`cms_knowledge_chunks`), busca lexical ponderada por IDF, máximo 2 trechos por documento, sempre com rótulo de fonte. Determinístico, auditável e sem custo de embedding.
- **Comitê multidisciplinar** (`backend/insight_engine.py`, `engine: panel-v2`, Claude Sonnet 5.5): o cálculo continua determinístico (dashboard); a IA interpreta à luz de DNA + diretriz + visão + personas + campanha + documentos + análise anterior. Cada insight declara evidência, contexto do empreendimento, hipóteses, implicações, riscos, **recomendações por área** (Marketing, Mídia, Criação, Comercial, Produto, Relacionamento, Diretoria), fontes, nível de sustentação e limitação. Insight sem evidência é descartado antes da tela.
- **Pesquisa Talkie recomendada**: quando os dados não explicam, o motor propõe tema, público, modalidade e a decisão que a pesquisa destrava.
- **Memória analítica**: `ci_insight_runs` + `GET /intel/{module}/insight-history` — cada rodada guarda headline, diagnóstico, títulos e hipóteses para medir o que mudou.
- **Execução assíncrona**: a análise profunda leva ~2 min e estourava o limite de 60s do gateway. Agora o POST enfileira (`ci_insight_jobs`), o GET devolve `generating` e o front faz polling de 6s.
- **Fechamento mensal integrado**: o relatório herda o conhecimento do produto e as leituras do comitê no funil, sem reescrever análise.

### Validação desta rodada (dados reais da base demo)
- Fechamento mensal: 3 relatórios gerados com IA, comparativo, entregas, contrato e PDF; portal renderizando detalhe e exportação.
- Alertas: 4 gerados por regra (boleto vencido, aprovações paradas, meta × vigência), leitura e preferências gravando.
- Movimentos: geração por regra + IA, mudança de status e conversão em demanda confirmadas.
- Motor: mesmo conjunto de números em **vertical de alto padrão** × **loteamento econômico** produziu leituras estrategicamente diferentes; o motor apontou contradição de cadastro e mistura de produtos no pool (420 leads de 3 empreendimentos) em vez de validar KPI falso.
- UI: `intel-diagnostico`, `intel-alinhamento`, `intel-pesquisas`, `intel-conhecimento-usado` e expansão de evidências renderizando.

### Status honesto
- **Funcional**: fechamento mensal, alertas, movimentos, radar, consulta inteligente, adoção, motor panel-v2, central de conhecimento no CMS, extração assistida, memória analítica, crons declarados.
- **Depende de configuração externa**: e-mail real (destinatário entregável), ClickUp (token), Meta Ads / Google Ads / GA4 / CRM / ERP / Google Sheets (credenciais e autorização) — nada disso é afirmado como integrado.
- **Backlog P1**: conectores de mídia e CRM; inteligência territorial/socioeconômica via IBGE-SIDRA com data de referência explícita; etapas extras do funil (leads qualificados, visitas realizadas, propostas, reservas, não compradores, distratos, pós-venda) configuráveis por cliente; revisão humana do insight antes da publicação; exibir DNA/personas liberados no portal do cliente; painel de adoção dedicado no CMS.

### Ajuste 08/12/2026 (a pedido do usuário) — Estratégia removida do portal
O usuário avaliou que a seção não agregava valor. Removidos do portal do cliente: a categoria **Estratégia** do menu, o bloco de atalhos da Visão Geral (`StrategyDeck`) e as páginas `Fechamentos`, `Movimentos`, `Radar`, `Alertas` e `Analista` (arquivos apagados e rotas retiradas de `ClienteApp.jsx`). Os crons `fechamento-mensal` e `sinais-semanais` ficaram `enabled: false` para não avisar o cliente sobre uma página inexistente.
Os motores continuam no backend, sem superfície no portal: `monthly_close.py`, `engagement.py`, `recommendations.py`, `market_radar.py`, `ai_analyst.py` e as rotas admin equivalentes. A leitura de adoção (`/activity`) segue registrando uso, agora só como dado interno.
Também foi aumentado o respiro entre os links de Governança e o botão DEMANDAR: o `space-y-0.5` do `<nav>` vencia o `mt-*` por especificidade, então o espaçamento virou `padding` num wrapper com um divisor fino (gap medido: 61px).
**Mantido e em produção: o motor de inteligência do Funil & Dashboards (`panel-v2`), a Central de Inteligência do Produto no CMS e toda a camada de conhecimento.**
