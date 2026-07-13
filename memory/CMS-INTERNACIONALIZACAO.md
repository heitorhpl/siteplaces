# CMS Internacionalização (Fase 2 — em progresso)

## Status atual
**Fase 1 (concluída)**: fundação estrutural i18n + SEO regional. Rotas `/pt-br/`, `/pt-pt/`, `/es-py/` funcionando; hreflang + canonical corretos; formulário estampa locale/market/UTMs; robots + sitemap regionais; preview bloqueado à indexação.

**Fase 2 (próxima)**: CMS multilíngue por conteúdo — `translation_group_id`, abas Brasil/Portugal/Paraguay dentro de cada Case/Insight/Serviço, status de tradução (`draft/needs_review/translated/published/outdated`), slug localizado + redirect 301 automático.

**Fase 3 (backlog)**: páginas editoriais regionais (`branding-imobiliario`, `marketing-para-promotores-imobiliarios`, `campanhas-imobiliarias`) com conteúdo próprio PT-PT + ES-PY; 404 localizado.

**Fase 4 (backlog)**: scripts de validação automática (hreflang recíproco, canonical sem UTM, sitemap limpo, cobertura de tradução), checklist de deploy.

## KV i18n existente
- `/admin/kv/i18n` — traduções globais (nav, CTAs, sections). Estrutura: `{ pt: {...}, en: {...}, es: {...} }`. A Fase 2 vai remapear para `{ "pt-BR": {...}, "pt-PT": {...}, "es-PY": {...} }` mantendo backwards-compat via `LOCALE_SHORT_MAP`.

## Modelo de dados (Fase 2 preview)
Cada Case/Insight/Serviço passará a ter:
```js
{
  id,                        // preservado
  translation_group_id,      // ← NOVO — mesmo entre versões regionais equivalentes
  locale: "pt-BR",           // ← NOVO — default legado = pt-BR
  status: "published",       // ← NOVO — draft|needs_review|translated|published|outdated
  slug,                      // localizável
  title, subtitle, ...       // todos localizáveis
  is_hidden, is_deleted,     // preservados
}
```
Migração idempotente: registros existentes ganham `locale: "pt-BR"` + `translation_group_id = id` (auto-preencher) na primeira leitura pós-deploy.
