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
