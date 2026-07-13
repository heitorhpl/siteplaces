# SEO Internacional — Places

## Ambiente
- **Preview** (`APP_ENV=preview` — default): robots.txt = `User-agent:*\nDisallow:/`, sitemap vazio. **Não indexável.**
- **Produção** (`APP_ENV=production` na .env de deploy): robots.txt aberto + sitemap com todas as URLs regionais.

## Domínio
Definido em `PUBLIC_SITE_URL` (backend/.env) + `REACT_APP_PUBLIC_SITE_URL` (frontend/.env). Fallback: CMS `seo.site_url` → origin.

## Rotas regionais
- `/pt-br/*` → Brasil (padrão, `x-default`)
- `/pt-pt/*` → Portugal
- `/es-py/*` → Paraguay
- `/` → 301 → `/pt-br/`
- URLs legadas (`/cases`, `/sobre` etc) → 301 → `/pt-br/<mesmo path>`

## Slugs localizados
| Route ID | pt-br | pt-pt | es-py |
|---|---|---|---|
| home | / | / | / |
| sobre | sobre | sobre | sobre |
| servicos | servicos | servicos | servicios |
| cases | cases | projetos | casos |
| carreiras | carreiras | carreiras | carreras |
| contato | contato | contacto | contacto |
| branding | branding-imobiliario | branding-imobiliario | branding-inmobiliario |
| marketing | marketing-para-incorporadoras | marketing-para-promotores-imobiliarios | marketing-para-desarrolladoras |
| campanhas | campanhas-imobiliarias | campanhas-imobiliarias | campanas-inmobiliarias |
| privacidade | privacidade | privacidade | privacidad |

Fonte única: `/app/frontend/src/lib/locales.js` (`ROUTE_MAP`).

## Hreflang
Cada página emite:
```html
<link rel="alternate" hreflang="pt-BR" href="{base}/pt-br{path}"/>
<link rel="alternate" hreflang="pt-PT" href="{base}/pt-pt{path}"/>
<link rel="alternate" hreflang="es-PY" href="{base}/es-py{path}"/>
<link rel="alternate" hreflang="x-default" href="{base}/pt-br{path}"/>
```
Reciprocidade garantida — o mesmo tripleto é reemitido em cada versão.

## Canonical
Auto-referencial + regional. Nunca inclui `?utm_*` ou `#fragment`, nunca aponta para o domínio de preview.

## HTML lang / OG locale
- `<html lang="pt-BR|pt-PT|es-PY">` conforme URL
- `og:locale=pt_BR|pt_PT|es_PY`

## Sitemaps
- `/api/sitemap.xml` (index + urlset unificado)
- Cada URL emite `xhtml:link rel=alternate` para as 3 versões + x-default
- Só entram URLs de páginas publicadas, sem UTMs, sem redirects, sem noindex
- Cases com `is_hidden` ou `noindex` são omitidos

## Formulário → CRM
`POST /api/leads` recebe: name, email, phone, company, message + `locale`, `market`, `page_url`, `landing_page`, `utm_*`. Persiste em `db.leads`. Export via `GET /api/admin/leads`.

## Search Console (produção)
1. Adicionar propriedade de domínio (não URL prefix) para `PUBLIC_SITE_URL`.
2. Enviar sitemap: `{PUBLIC_SITE_URL}/api/sitemap.xml`.
3. Inspecionar 1 URL de cada locale (Home + 1 case + Contato).
4. Testar hreflang com https://technicalseo.com/tools/hreflang/.
5. Monitorar "Cobertura" por país + páginas excluídas por noindex/redirect.
