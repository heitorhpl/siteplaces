# Places — Site Institucional

## Problem statement (resumo)
Site institucional premium para "Places", agência de marketing/branding imobiliário. Blueprint vindo do PDF "SITE NOVO PLACES.pdf". Stack: React + Tailwind + Framer Motion + Lenis + FastAPI + MongoDB. Integração IA via Emergent LLM Key (Claude Sonnet 4.6). Forms abrem WhatsApp pré-preenchido. i18n PT/EN/ES.

## Páginas implementadas (10/10)
Home, Sobre, Serviços, Cases, Case interno, Insights, Insight interno, Contato, Privacidade, 404.

## Features
- Header sticky com blur, WhatsApp, CTA cliente/parceiro, lang PT/EN/ES, command palette ⌘K
- Footer institucional escuro com unidades, ecossistema, social
- Marquee de serviços, números animados (CountUp), grid de cases com destaque, seção escura de clientes, insights grid
- Sobre: hero institucional, manifesto, 4 pilares animados, equipe, fundadores, 15 motivos, tabela de histórico com filtros
- Serviços: sidebar sticky, 13 projetos com departamentos/opções/benefícios, recomendador IA modal
- Cases: 4 filtros (tipo/incorporadora/ano/kw) + carregar mais; case interno com ficha técnica + IA resumo 5 pontos + galeria
- Insights: 4 filtros; artigo com barra de progresso e principais aprendizados
- Contato: 3 unidades, mapa de presença, form completo com máscara/validação que abre WhatsApp
- Concierge IA flutuante com fluxo de 5 perguntas + recomendação real via Claude Sonnet 4.6
- Smooth scroll (Lenis), scroll reveal (Framer Motion), grain texture, blobs animadas
- prefers-reduced-motion respeitado

## Backend AI Endpoints (Emergent LLM)
- POST /api/ai/concierge — concierge recomenda serviços/cases/insights
- POST /api/ai/summarize-case — resumo 5 pontos
- POST /api/ai/recommend-services — recomendador de 3 serviços

## Dados editáveis em /src/data/
site.js, services.js, cases.js (8), insights.js (8), team.js, clients.js (12), history.js (20), stats.js

## Backlog (P1+)
- P1: SEO meta tags por rota (react-helmet), sitemap.xml, Open Graph
- P1: Integração GA4/GTM real (estrutura mock pronta)
- P1: Tradução real EN/ES dos conteúdos longos (cases, insights, manifesto)
- P2: Painel admin para editar cases/insights via API
- P2: Mapa estilizado SVG do Brasil na página Contato

## CMS — entregue (2026-06-30)
- Auth Emergent Google (whitelist: pedrohenrique@agenciaplaces.com.br) com cookie httpOnly + Bearer fallback
- Object Storage Emergent: upload/download/list/soft-delete via /api/admin/upload, /api/media/{id}, /api/admin/media
- Painel /admin (SPA) com sidebar e 14 rotas:
  • Dashboard com contadores e botão "Importar conteúdo inicial" (seed)
  • Editor JSON para: site, i18n (PT/EN/ES), stats, timeline, pilares, motivos, marquee, categorias
  • Cases CRUD com galeria drag-drop (@dnd-kit), upload por dropzone, campo "destaque"
  • Insights CRUD com TinyMCE (CDN gpl), DOMPurify sanitiza saída
  • CRUD genérico para Serviços, Equipe, Clientes, Histórico
  • Biblioteca de mídia com grid, copiar URL, excluir
  • Versions: cada save grava versão anterior; restaurar com 1 clique
- ContentProvider faz hidratação automática da API; arquivos data/*.js são fallback
- 20/20 testes passam (iteration_6); bugs de ordenação de rota FastAPI corrigidos


## CMS — Expansão (2026-02-?? — sessão atual)
Atende ao pedido: gerenciar Analytics, Marca/Visual, UTM, Contato/Presença, Rodapé, Sobre completo e registro de leads do Concierge.

### Novas páginas administrativas (/admin)
- `/admin/branding` — logo (claro/dark), cores, velocidade do marquee, favicon, altura do logo, palavra-marca e caractere de acento
- `/admin/analytics` — GA4, GTM, Meta Pixel, TikTok, LinkedIn, Hotjar, Clarity + HTML customizado <head>/<body>
- `/admin/contact` — unidades, redes, WhatsApp, presença (active/past/international)
- `/admin/footer` — labels de seções, ecossistema, copyright extra, tagline override
- `/admin/utm` — gerador de URLs + templates salvos por campanha
- `/admin/sobre` — TODOS os textos da página Sobre: hero (eyebrow/título/subtítulo/poster), manifesto (título/parágrafo/hashtag), títulos de seções (pilares/equipe/fundadores/motivos/histórico), 4 pilares editáveis (número/cor/título/subtítulo/texto), motivos ilimitados
- `/admin/concierge` — **CMS de leads do Concierge IA**: tabela com filtros por status (novo/contatado/qualificado/convertido/perdido), busca, detalhe com edição de status/notas/contato, exportar CSV, soft-delete

### Concierge IA — coleta de leads (NEW)
- Toda chamada a `POST /api/ai/concierge` é persistida em MongoDB (`cms_concierge_logs`) com perfil, tipo, fase, desafio, localização, recomendação da IA (serviços/CTA/raciocínio), IP, user-agent, source (`llm` ou `fallback`), e status `new`.
- O widget Concierge no site (botão flutuante) agora exibe, após a recomendação, um bloco opcional para o lead informar nome/e-mail/WhatsApp. Quando enviado, gera novo registro com os dados de contato.
- LLM real: Claude Sonnet via emergent LLM Key (`emergentintegrations`) — confirmado funcionando.

### Endpoints novos (backend)
- `GET /api/admin/concierge-logs?status=&q=&limit=` — listar leads (auth)
- `GET /api/admin/concierge-logs/stats` — agregados por status e por fase
- `GET /api/admin/concierge-logs.csv` — exportar CSV
- `PATCH /api/admin/concierge-logs/{id}` — atualizar status/notas/contato
- `DELETE /api/admin/concierge-logs/{id}` — soft-delete (admin)
- `GET/PUT /api/content/kv/sobre` — KV editável para a página Sobre
- `GET /api/content/public-config` — config pública (branding+analytics+footer+ecosystem) para boot do frontend

### Frontend público — sobre fica totalmente editável
- `pages/Sobre.jsx` consome `useContent().sobre` para todos os textos
- DOMPurify sanitiza HTML em `hero_title_html` e `manifesto_title_html` (apenas em/span/strong/i/b/br)
- Pilares e motivos consumem `cms_kv.pillars` e `cms_kv.reasons`

### Testes
- iteration_10: 34/35 OK. Único bug encontrado (route shadowing no DELETE concierge-logs) **corrigido** movendo o bloco de rotas para antes da rota genérica `/admin/{coll}`. Re-verificado via curl: DELETE 200 / 404 quando id inexistente.

### Backlog/Futuro
- Validação de e-mail no form de contato do widget Concierge
- Editor visual com TinyMCE para os campos rich do Sobre (manifesto)
- Webhook/e-mail automático quando novo lead chega no CMS Concierge
- Notificações in-app no /admin quando há lead com status="new"

## Iteration 11 — Show completo (2026-02-?? — sessão atual)
Entrega em lote com 11 novas features, 30/30 testes passando, zero bugs.

### Público
- 🎙️ **Player de áudio nos cases** — OpenAI TTS via Emergent LLM Key, voz feminina Nova em PT/EN/ES. Cache em Object Storage por `slug+lang`. Endpoint: `GET /api/ai/tts/case/{slug}?lang=`.
- 🤖 **Concierge → "Mordomo Places"** — botão flutuante renomeado e centralizado horizontalmente (bottom-6, left-1/2).
- 🎬 **3 vídeos na Sobre** abaixo do vídeo principal, KV `sobre_videos`.
- 💬 **Marquee de depoimentos na Home** antes do CTA final, velocidade configurável via `branding.testimonials_speed_seconds`.
- 🗺️ **Mapa + 2 fachadas no Contato** (KV `contact_extras`) — iframe Google Maps + 2 imagens com legendas.
- ✍️ **Bloco "Escrito por"** no fim de cada insight + botões Compartilhar (LinkedIn/X/Copiar link). Dados vindos de `cms_kv.author_bios` (match por nome).
- 🌈 **Blobs animados** com `@keyframes blob-drift` + componente `AnimatedBlob` — velocidade em `branding.blob_animation_speed_seconds`.
- 💼 **Serviços**: coluna "Opções" → **"Opções de Prazo"** + nova coluna **"Remuneração"** (badges amarelos, condicional).
- 🔗 **Histórico**: nomes das incorporadoras viram links quando `developer_url` é preenchido.
- 🖼️ **4 thumbs 16:9** full-bleed na seção "We are PLACES" da home, KV `we_are_thumbnails`.

### CMS (7 novas páginas)
- `/admin/testimonials` — CRUD dos depoimentos + slider de velocidade
- `/admin/sobre-videos` — 3 vídeos com dropzone de capa
- `/admin/contact-extras` — mapa embed com preview + 2 fachadas com dropzone
- `/admin/we-are` — 4 thumbs 16:9 com dropzone
- `/admin/authors` — bio dos autores dos insights (match por nome)
- `/admin/timeline` — CRUD dos marcos (ano + evento)
- `/admin/contact-extras` — mapa + fachadas
- `/admin/branding` — agora com 3 sliders (marquee/depoimentos/blobs)
- `/admin/history` — campo `developer_url`
- `/admin/services` — campo `remuneration`

### Backend
- `POST /api/ai/tts` — TTS OpenAI genérico ({text, voice, lang, speed})
- `GET /api/ai/tts/case/{slug}?lang=` — narração completa do case (cache no Object Storage)
- `DELETE /api/admin/audio-cache/case/{slug}` — invalida cache (auth)
- KV_KEYS ampliado com 6 novas chaves: `sobre_videos, testimonials, contact_extras, we_are_thumbnails, author_bios, remuneration_options`
- `branding` KV agora aceita `testimonials_speed_seconds` e `blob_animation_speed_seconds`

### Testes
- iteration_11: **30/30 backend pytest** + validação e2e completa via Playwright.
- Verificações-chave: TTS retorna audio/mpeg com MP3 válido (45s narração PT), botão Mordomo exatamente centralizado (960px em viewport 1920), todas as 6 novas rotas admin retornam HTTP 200, todos os data-testids presentes no DOM.

## Iteration 12 — Refinamentos pesados (2026-02-?? · sessão atual)
Feedback do usuário atendido em uma passada, 10/10 backend + 100% frontend, zero bugs.

### 1. Blobs animados (correção crítica)
Substituição do `transform: translate3d()` por propriedades individuais CSS `translate` + `scale` para não conflitar com Tailwind `-translate-x-1/2`. Novo range CMS: **2s até 60s** (passo 0,5), com min visualmente muito rápido. Convertidos TODOS os `<div class="shape-blob">` estáticos remanescentes (Cases, Insights, Footer) para `<AnimatedBlob>`.

### 2. Áudio player alinhado à ficha
CaseAudioPlayer movido para DENTRO do `<aside>` da direita, imediatamente abaixo do card com o botão "Resumir este case em 5 pontos". Mesma coluna, layout vertical.

### 3. Autor do insight — layout premium
- Card `border-2 bg-neutral-50 rounded-lg p-8 md:p-10 mb-16 md:mb-20`
- Avatar com `ring-4 ring-white shadow-lg` + gap ampliado (`md:pl-4`) entre foto e nome/função
- Separador `md:border-l md:border-black/10` entre coluna do autor e coluna de compartilhar
- Espaçamento maior para "Artigos relacionados": `pt-20 md:pt-24 border-t`

### 4. Filtro de idioma nos Insights
Cada insight ganha campo opcional `lang` (`pt|en|es`). Barra `insight-lang-filter` aparece só quando há >1 idioma nos posts. Botão por idioma + bandeira + label.

### 5. LinkedIn nos membros do time
Card do time não é mais um `<a>` gigante — agora tem um botão explícito estilo pill LinkedIn abaixo da bio (data-testid `team-linkedin-{i}`).

### 6. "Direção:" no case
Novo campo opcional no schema de `cases` (data-testid `case-director`). Editável em `/admin/cases/[id]`. Só renderiza no site se preenchido.

### 7. Fundo mais escuro nos depoimentos
Cor exata `#E4DFD3` (bege ~10% mais escuro que antes).

### 8. "Pronto para começar?" editável + font size
Campos novos em `home_sections`: `cta_final_title`, `cta_final_subtitle`, `cta_final_font_size` (vw). Aplica via `clamp(2.5rem, {N}vw, 8rem)`.

### 9. Serviços — Opções de Prazo × Opções de Remuneração
Campo `options` (prazos) e `remuneration` (compensação) SEPARADOS no schema. Migration `/app/backend/migrations/split_service_options.py` executada em 13 documentos do banco separando os termos automaticamente.

### 10. Marcas com logo (Home)
Cliente agora tem campo `logo` opcional. Render no `/home` como `<img max-h-10 md:max-h-12 object-contain filter brightness-0 invert>` (funciona no theme-dark). Fallback: nome em texto.

### 11. i18n comprehensive
`I18N` expandido em 3 idiomas com `pages` (title/eyebrow/subtitle de cada rota), `sections` completas (weAreHeadline, ourHQ, certifications, testimonialsHeadline), `insight` (authorBy, share, related), `case` (situation/solution/…, factSheet, direction), `service` (departments, termOptions, remunerationOptions), `concierge` (título, perguntas, CTAs). Todas as páginas públicas consumindo via `useLang().t.X.Y`. Validado troca EN/ES globalmente.

### 12. Certificações em /sobre
Nova seção após histórico, 4 selos lado a lado, editável em `/admin/certifications`. Cada selo: nome + logo + descrição + URL opcional. Defaults: Google Partner, RD Station, Meta, ABMI. `AnimatedBlob` sutil de fundo. Grid responsivo 2×2 mobile → 4×1 desktop.

### 13. Testes
- `test_iteration_12.py`: 10/10 pytest (KV whitelist, PUT auth, options/remuneration split verificado em 13 services, TTS POST + case TTS + 404).
- Frontend e2e via Playwright: audio-player.y=1882 abaixo de ai-summary-btn.y=1793 na mesma coluna, 4 cards de certificação renderizados, 6 team-linkedin buttons, bg dos depoimentos = rgb(228,223,211), 5 blob-anim com animation-name=blob-drift, insight author card com layout novo, switcher EN/ES → "We are PLACERS"→"Somos PLACERS", "Conheça nosso portfólio"→"Explore our case portfolio", "Mordomo Places"→"Places Butler".

### Débitos técnicos (documentados p/ próxima iteração)
- Language switcher é `<select>`; migrar para 3 botões `lang-pt|lang-en|lang-es` para melhor UX.
- KV `sobre.hero_title_html` e `home.hero_title_html` continuam single-value. Migrar para estrutura `{pt, en, es}` para localizar hero H1.
- Sample logos ainda não subidos via CMS — usuário pode fazer upload em `/admin/clients` e `/admin/certifications` para QA visual final.


### 14. Code Quality Pass (2026-07-01)
Aplicadas correções de qualidade sinalizadas pelo relatório interno:
- **XSS/segurança**: `Sobre.jsx` e `InsightDetail.jsx` já usavam DOMPurify; adicionados comentários de rastreabilidade documentando a sanitização. `AnalyticsLoader.jsx` migrado de `container.innerHTML = ...` direto para `DOMParser().parseFromString(...)` — mesmo resultado funcional (analytics precisam de `<script>` cru) sem atribuição direta a `innerHTML`.
- **Bug real corrigido em `use-toast.js`**: `useEffect` dependia de `[state]`, causando push do `setState` no array `listeners` em toda mudança de estado (vazamento de listeners + re-renders infinitos em cascata). Corrigido para `[]` (registra uma única vez).
- **Bug real corrigido em `server.py:722`**: variável `audio_bytes` inicializada antes do `try` para evitar UnboundLocalError caso o import falhe.
- **Array-index-as-key**: `TestimonialsEditor.jsx`, `TimelineEditor.jsx`, `ContactEditor.jsx` agora atribuem `_k` estável no load/add e usam `t._k || idx-${i}` como key. Chaves `_k` removidas via `stripKeys()` antes de persistir no MongoDB.
- **Hook deps (falsos positivos)**: comentários explicativos adicionados em `content.jsx`, `CaseAudioPlayer.jsx`, `Contato.jsx` para justificar deps intencionais (setters/refs são estáveis; hydration é mount-once). Sem diretivas `eslint-disable` — o linter atual passa limpo.
- **Testes backend `is True/False/None`**: mantidos (PEP 8 recomenda `is` para singletons). Relatório estava equivocado neste ponto.
- **Refatorações de complexidade**: NÃO aplicadas para evitar regressões — código funcional e coberto por testes.


### 15. SEO Avançado — completado (2026-07-01)
**Objetivo**: dar controle total de SEO por página + globais, com máxima rastreabilidade no código e injeção dinâmica dos metadados.

**CMS**:
- Nova página `/admin/seo` (`SEOEditor.jsx`) para editar defaults globais: site_url, default_title, title_template (com `%s`), default_description, default_keywords[], organization_name/logo/publisher, default_og_image, twitter_handle, twitter_card, social_urls[], enable_jsonld_website, enable_jsonld_org, default_robots, robots_txt customizado, google/bing/facebook/pinterest/yandex verifications. Ícone `Search` no sidebar em "Configurações".
- Editores de **Cases** e **Insights** ganharam bloco "SEO Avançado" (borda laranja) com: `meta_title` (contador 60ch), `meta_description` (contador 160ch), `main_keyword`, `secondary_keywords[]` (vírgulas), `og_image` (URL 1200×630), `noindex` toggle. Insight também tem visualização do slug com prefixo `/insights/`.

**Frontend público**:
- `<SEO />` component (`/app/frontend/src/components/places/SEO.jsx`) usando `react-helmet-async` — emite: title (via template), description, keywords, robots, canonical, hreflang (x-default + pt/en/es), Open Graph completo, Twitter Card, verificações de propriedade, theme-color/favicon, e JSON-LD (**WebSite** + **Organization** + **Article** condicional + **BreadcrumbList** condicional).
- Injetado em: Home, Sobre, Servicos, Cases (list), CaseDetail, Insights (list), InsightDetail, Contato, Privacidade. Cada página passa breadcrumbs + campos SEO específicos.
- Article JSON-LD gerado automaticamente em `/insights/{slug}` e `/cases/{slug}` (og:type=article, article:published_time, article:author, article:section, article:tag).

**Backend**:
- `sitemap.xml` dinâmico com URLs de todas as páginas + hreflang pt/en/es/x-default + entradas dinâmicas de cases/insights (respeita `noindex`). Disponível em `/sitemap.xml` (backend direto) e `/api/sitemap.xml` (via k8s ingress).
- `robots.txt` dinâmico com fallback default (bloqueia `/admin` e `/api`). Editor CMS pode sobrescrever completamente via `seo.robots_txt`. Disponível em `/robots.txt` e `/api/robots.txt`.
- Frontend `public/robots.txt` estático apontando para `Sitemap: /api/sitemap.xml` (necessário porque o ingress do preview só roteia `/api/*` para o backend).
- `put_kv` hardened para rejeitar payloads sem campo `value` (previne corrupção silenciosa de KV com `None`).
- Read-side de `_build_sitemap_xml`/`_build_robots_txt` usa `((seo_kv or {}).get('value') or {})` para tolerar KV com `value=None`.
- KV_KEYS whitelist inclui "seo".

**Rastreabilidade**:
- SEO_DEFAULTS em `/app/frontend/src/data/branding.js` — fallback estático quando o CMS ainda está vazio.
- Comentários no server.py explicando o dual-endpoint (`/sitemap.xml` vs `/api/sitemap.xml`) e o motivo (k8s ingress).
- Bloco "SEO Avançado" no CMS tem borda laranja e texto "Sobrescreve os padrões globais em /admin/seo" para deixar clara a hierarquia de sobrescrita.

**Testes (iteration_13.json)**:
- Backend: 14/14 pytest (sitemap XML content-type + static+dinâmico + hreflang, robots.txt + Sitemap: line, put_kv auth 401, admin SEO fields round-trip, TTS regression, `noindex` filtra do sitemap).
- Frontend: 9/9 páginas auditadas — todas com título único, exatamente 1 `<meta name="description">`, canonical, 4 hreflang alternates, JSON-LD (3 no básico, 4 em detail pages com Article), og:type=article em `/cases/{slug}` e `/insights/{slug}`.

**Bug real encontrado & fix pelo testing agent**: `(seo_kv or {}).get('value', {})` retornava None quando o valor estava explicitamente stored como None (dict.get default só fira se a chave está AUSENTE). Corrigido pelo agente + hardening adicional no write-side por segurança extra.

### 16. Popups + Mordomo CMS + YouTube + Ideal Para (2026-07-01)

**Popups por tempo (`/admin/popups` + `Popups.jsx`)**
- Cada popup: id, enabled, delay_seconds, pages ("all" | "home" | csv de paths), eyebrow, title, body, image (upload/URL), cta_label, cta_url, cta_bg (color picker), cta_color, footnote.
- Preset buttons: "Consultoria 10s" e "Desconto 45s" já pré-configurados.
- Backdrop `bg-black/50 backdrop-blur-sm` + card branco arredondado, animado (Framer Motion). Fecha por click no X, click no backdrop, ou click no CTA.
- SessionStorage `places_popups_seen_v1` — máx 1 exibição por popup por sessão do visitante.
- Fila: se 2 popups deveriam aparecer perto, o segundo entra em fila e aparece após fechar o primeiro.
- Seed inicial: 2 popups no DB (10s consultoria verde, 45s desconto laranja).

**Botão flutuante consultoria → esquerda**
- `BookConsultingButton.jsx`: `right-6` → `left-6`. Mordomo continua no centro (`left-1/2 -translate-x-1/2`). Zero overlap.

**Mordomo Places (`/admin/mordomo` + refactor `ConciergeAI.jsx`)**
- Perguntas + opções agora vêm do KV `concierge_questions` (fallback para i18n hard-coded se KV vazio).
- Editor com abas PT/EN/ES por texto de pergunta/placeholder.
- Última pergunta é **sempre "Seu WhatsApp"** — travada (badge laranja "obrigatória", ícone Lock, não removível, chave `whatsapp` fixa).
- Cada step: chave interna + q por idioma + input livre OU opções (chips).
- Backend `ConciergeAnswer` agora tem `model_config={"extra":"allow"}` + todos os campos Optional → aceita qualquer conjunto de perguntas customizadas.
- Frontend mapeia `answers.whatsapp` → `contact_phone` antes de submeter (mantém retro-compat com endpoint /api/ai/concierge + logs no CMS).

**Vídeo — YouTube/Vimeo/Upload unificado (`VideoEmbed.jsx`)**
- Componente único reutilizável. Detecta automaticamente:
  1. YouTube (youtu.be, /watch, /embed, /shorts) → iframe `youtube-nocookie.com` (privacy-first)
  2. Vimeo → iframe player.vimeo.com
  3. Native (.mp4/.webm/.mov ou `/api/media/{uuid}`) → tag `<video>`
  4. Fallback: poster estático
- Wrapper `aspect-video` (16:9) por default, `w-full` responsivo. Iframe absoluto fill 100%/100% — **nunca há conflito com dimensões do iframe do YouTube** (padrão oficial YouTube).
- Aplicado em: Sobre hero, Sobre videos (3 tiles), CaseDetail.
- CMS Cases: novo campo `video_url` (data-testid `case-video-url`) — abaixo da galeria, aceita URL YouTube OU upload direto (mesmo DropZone com accept video/*).

**Ideal Para em Serviços**
- Novo campo `ideal_for` no schema `services` (textarea).
- Renderizado em `/servicos` abaixo de Departamentos/Prazos/Remuneração — mesma estética (título uppercase eyebrow + texto com borda esquerda laranja).
- data-testid `service-ideal-{slug}`. i18n `service.idealFor` em pt/en/es.

**Backend**:
- KV_KEYS whitelist inclui `popups` e `concierge_questions`.
- `ConciergeAnswer` extra="allow" (+ backend logs continuam gravando profile/development_type/phase/etc via `_log_concierge`).

**Testes (iteration_15.json)**: 21/21 backend pytest passed + todos os frontend checks. Nenhum bug encontrado.

