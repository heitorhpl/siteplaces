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
