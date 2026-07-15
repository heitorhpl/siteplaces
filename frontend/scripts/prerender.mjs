/**
 * Post-build SSG prerender for Places — BROWSER-FREE.
 *
 * Runs after `yarn build` (via `postbuild` in package.json). For every
 * public route it writes a static `build/<route>/index.html` whose <head>
 * contains route-specific SEO meta tags (title, description, canonical,
 * Open Graph, Twitter, JSON-LD).
 *
 * This is what WhatsApp / LinkedIn / Facebook / X preview crawlers read —
 * they DO NOT execute JavaScript, so putting the SPA shell alone is not
 * enough. This script injects the meta tags at build time.
 *
 * Design goals:
 *  - Zero external browser dependency (Chromium not required) → works in
 *    ANY deploy environment, including bare Node.js CI.
 *  - Idempotent, deterministic, fast (finishes in <5s for ~100 routes).
 *  - Fails soft: if the backend is unreachable we still emit static routes
 *    with the CMS-default meta tags and never break the build.
 */

import fs from "node:fs/promises";
import path from "node:path";
import { fileURLToPath } from "node:url";

const __dirname = path.dirname(fileURLToPath(import.meta.url));
const BUILD_DIR = path.resolve(__dirname, "..", "build");
const BACKEND = (process.env.PRERENDER_BACKEND_URL || process.env.REACT_APP_BACKEND_URL || "").replace(/\/$/, "");
const PUBLIC_SITE_URL = (process.env.PUBLIC_SITE_URL || "https://agenciaplaces.com.br").replace(/\/$/, "");
const FALLBACK_OG = `${PUBLIC_SITE_URL}/og-default.jpg`;

const LOCALES = [
  { prefix: "pt-br", htmlLang: "pt-BR", ogLocale: "pt_BR" },
  { prefix: "en",    htmlLang: "en",    ogLocale: "en_US" },
  { prefix: "es-py", htmlLang: "es-PY", ogLocale: "es_PY" },
];

// -------- HTTP helpers --------
async function fetchJson(url) {
  if (!BACKEND) return null;
  try {
    const r = await fetch(url, { headers: { "accept": "application/json" } });
    if (!r.ok) return null;
    return await r.json();
  } catch (_e) { return null; }
}

function esc(str = "") {
  return String(str)
    .replace(/&/g, "&amp;")
    .replace(/</g, "&lt;")
    .replace(/>/g, "&gt;")
    .replace(/"/g, "&quot;")
    .replace(/'/g, "&#39;");
}

function stripHtml(str = "") {
  return String(str)
    .replace(/<style[\s\S]*?<\/style>/gi, " ")
    .replace(/<script[\s\S]*?<\/script>/gi, " ")
    .replace(/<[^>]+>/g, " ")
    .replace(/\s+/g, " ")
    .trim();
}

function truncate(str = "", n = 200) {
  const s = String(str).trim();
  return s.length > n ? s.slice(0, n - 1).trim() + "…" : s;
}

// -------- Route → SEO metadata table --------
/**
 * Produce per-route SEO overrides. Values fall back to global CMS `seo` when
 * the route doesn't define its own copy — matching what the runtime <SEO />
 * component would render for a JS-enabled client.
 */
function buildRoutes({ seo, cases, insights }) {
  const g = seo || {};
  const homeTitle = g.home_title || g.default_title || "Places | Agência de Branding e Marketing Imobiliário desde 1991";
  const defDesc = g.default_description || "Agência de branding e marketing imobiliário com 35 anos de atuação em 17 estados do Brasil, R$15bi+ em VGV e mais de 300 lançamentos.";
  const defImage = g.default_og_image || FALLBACK_OG;
  const siteName = g.site_name || "Places";
  const template = g.title_template || "%s | Places";
  const mk = (t) => (t ? (template.includes("%s") ? template.replace("%s", t) : `${t} | ${siteName}`) : homeTitle);

  const staticRoutes = [
    // Home
    { path: "/",             title: homeTitle, description: defDesc, image: defImage, type: "website" },
    { path: "/sobre",        title: mk("Sobre nós"), description: "Conheça a Places — quase 4 décadas ajudando incorporadoras a construir marcas e vender empreendimentos.", image: defImage, type: "website" },
    { path: "/cases",        title: mk("Cases"), description: "Uma seleção de cases da Places: branding, campanhas e placemaking para empreendimentos imobiliários.", image: defImage, type: "website" },
    { path: "/insights",     title: mk("Insights"), description: "Artigos, entrevistas e análises sobre marketing e branding imobiliário.", image: defImage, type: "website" },
    { path: "/servicos",     title: mk("Serviços"), description: "Nosso ecossistema de serviços: branding, campanhas, placemaking, performance digital e IA.", image: defImage, type: "website" },
    { path: "/carreiras",    title: mk("Carreiras"), description: "Vagas abertas na Places. Junte-se ao time que constrói o legado imobiliário do Brasil.", image: defImage, type: "website" },
    { path: "/contato",      title: mk("Contato"), description: "Fale com a Places. Escritórios em Goiânia e presença em 17 estados.", image: defImage, type: "website" },
    { path: "/38-anos",      title: mk("38 anos"), description: "38 anos de história — a linha do tempo da Places, ano a ano.", image: defImage, type: "website" },
  ];

  // Cases detail routes
  const caseRoutes = [];
  for (const c of Array.isArray(cases) ? cases : []) {
    if (!c?.slug || c.is_hidden) continue;
    const parts = [c.concept, c.situation, c.solution, c.strategy, c.deliveries]
      .map(stripHtml).filter(Boolean).join(" — ");
    const desc = truncate(parts || defDesc, 200);
    const galleryFirst = Array.isArray(c.gallery) && c.gallery.length > 0
      ? (typeof c.gallery[0] === "string" ? c.gallery[0] : c.gallery[0]?.url || c.gallery[0]?.src)
      : null;
    const image = c.cover || c.cover_image || c.hero_image || galleryFirst || defImage;
    const cat = Array.isArray(c.categories) ? c.categories.join(", ") : (c.categories || c.category);
    caseRoutes.push({
      path: `/cases/${c.slug}`,
      title: mk(c.title || c.slug),
      description: desc,
      image,
      type: "article",
      article: { published: c.published_at || c.created_at, modified: c.updated_at, section: cat },
    });
  }

  // Insights detail routes
  const insightRoutes = [];
  for (const i of Array.isArray(insights) ? insights : []) {
    if (!i?.slug) continue;
    const desc = truncate(stripHtml(i.excerpt || i.summary || i.subtitle || i.body || defDesc), 200);
    const image = i.cover || i.cover_image || i.hero_image || defImage;
    insightRoutes.push({
      path: `/insights/${i.slug}`,
      title: mk(i.title || i.slug),
      description: desc,
      image,
      type: "article",
      article: { published: i.published_at || i.created_at, modified: i.updated_at, author: i.author, section: i.topic },
    });
  }

  // Compose full route list = base + all locale-prefixed variants for the
  // static section pages. Case/insight detail pages already exist under /pt-br
  // through client routing, so we emit those alternates too.
  const all = [];
  const pushWithLocales = (r) => {
    all.push(r);
    for (const l of LOCALES) {
      all.push({ ...r, path: `/${l.prefix}${r.path === "/" ? "" : r.path}`, locale: l });
    }
  };
  for (const r of staticRoutes) pushWithLocales(r);
  for (const r of caseRoutes) pushWithLocales(r);
  for (const r of insightRoutes) pushWithLocales(r);

  // De-dupe by path (in case a locale prefix collides)
  const seen = new Set();
  return all.filter((r) => (seen.has(r.path) ? false : (seen.add(r.path), true)));
}

// -------- <head> renderer --------
function renderHead(route, ctx) {
  const { seo = {}, branding = {}, site = {} } = ctx;
  const g = seo;
  const canonical = `${PUBLIC_SITE_URL}${route.path === "/" ? "/" : route.path}`;
  const image = route.image || g.default_og_image || FALLBACK_OG;
  const locale = route.locale || LOCALES[0];
  const twitter = g.twitter_handle || "@placesagencia";
  const orgName = g.organization_name || "Places";
  const siteName = g.site_name || "Places — Marketing Imobiliário";

  // hreflang alternates (regional versions of the same page)
  const strippedPath = route.path.replace(/^\/(pt-br|en|es-py)(?=\/|$)/, "") || "/";
  const alternates = LOCALES.map((l) =>
    `<link data-rh="true" rel="alternate" hreflang="${l.htmlLang}" href="${PUBLIC_SITE_URL}/${l.prefix}${strippedPath === "/" ? "" : strippedPath}">`
  ).join("\n        ");

  // JSON-LD blocks
  const websiteLd = {
    "@context": "https://schema.org",
    "@type": "WebSite",
    name: siteName,
    url: PUBLIC_SITE_URL,
    inLanguage: locale.htmlLang,
    potentialAction: {
      "@type": "SearchAction",
      target: `${PUBLIC_SITE_URL}/insights?kw={search_term_string}`,
      "query-input": "required name=search_term_string",
    },
  };
  const orgLd = {
    "@context": "https://schema.org",
    "@type": "Organization",
    name: orgName,
    url: PUBLIC_SITE_URL,
    logo: g.organization_logo || branding.logo_url || FALLBACK_OG,
    description: g.default_description,
    foundingDate: "1991",
    sameAs: (g.social_urls || [
      "https://www.instagram.com/placesagencia/",
      "https://www.linkedin.com/company/places-marketing/",
    ]).filter(Boolean),
  };
  const articleLd = route.article ? {
    "@context": "https://schema.org",
    "@type": "Article",
    headline: route.title,
    description: route.description,
    image: image ? [image] : undefined,
    datePublished: route.article.published,
    dateModified: route.article.modified || route.article.published,
    author: route.article.author ? { "@type": "Person", name: route.article.author } : undefined,
    publisher: { "@type": "Organization", name: orgName, logo: g.organization_logo ? { "@type": "ImageObject", url: g.organization_logo } : undefined },
    articleSection: route.article.section,
    mainEntityOfPage: canonical,
    inLanguage: locale.htmlLang,
  } : null;
  const lds = [websiteLd, orgLd, articleLd].filter(Boolean);

  return `
        <title data-rh="true">${esc(route.title)}</title>
        <meta data-rh="true" name="description" content="${esc(route.description)}">
        <meta data-rh="true" name="author" content="${esc(orgName)}">
        <meta data-rh="true" name="robots" content="${esc(g.default_robots || "index, follow, max-image-preview:large, max-snippet:-1, max-video-preview:-1")}">
        <link data-rh="true" rel="canonical" href="${esc(canonical)}">
        ${alternates}
        <link data-rh="true" rel="alternate" hreflang="x-default" href="${PUBLIC_SITE_URL}/">

        <!-- Open Graph (WhatsApp / LinkedIn / Facebook / Instagram) -->
        <meta data-rh="true" property="og:site_name" content="${esc(siteName)}">
        <meta data-rh="true" property="og:locale" content="${esc(locale.ogLocale)}">
        <meta data-rh="true" property="og:type" content="${esc(route.type || "website")}">
        <meta data-rh="true" property="og:title" content="${esc(route.title)}">
        <meta data-rh="true" property="og:description" content="${esc(route.description)}">
        <meta data-rh="true" property="og:url" content="${esc(canonical)}">
        <meta data-rh="true" property="og:image" content="${esc(image)}">
        <meta data-rh="true" property="og:image:secure_url" content="${esc(image)}">
        <meta data-rh="true" property="og:image:width" content="1200">
        <meta data-rh="true" property="og:image:height" content="630">
        <meta data-rh="true" property="og:image:alt" content="${esc(route.title)}">

        <!-- Twitter Card -->
        <meta data-rh="true" name="twitter:card" content="summary_large_image">
        <meta data-rh="true" name="twitter:site" content="${esc(twitter)}">
        <meta data-rh="true" name="twitter:title" content="${esc(route.title)}">
        <meta data-rh="true" name="twitter:description" content="${esc(route.description)}">
        <meta data-rh="true" name="twitter:image" content="${esc(image)}">

        ${lds.map((ld) => `<script data-rh="true" type="application/ld+json">${JSON.stringify(ld)}</script>`).join("\n        ")}`;
}

// -------- HTML mutation --------
/**
 * Take the SPA shell HTML and replace/augment the <head> block with the
 * route-specific SEO markup. We:
 *   1. Set the <html lang> attribute.
 *   2. Remove the shell's placeholder SEO tags (title, description, robots,
 *      canonical, all og:*, twitter:*, JSON-LD scripts). We KEEP fonts,
 *      viewport, favicon, analytics, posthog, etc.
 *   3. Insert the freshly rendered SEO block right before </head>.
 */
function applyHead(shell, headBlock, htmlLang) {
  // 1) <html lang>
  let out = shell.replace(/<html[^>]*>/i, `<html lang="${htmlLang}">`);

  // 2) Remove existing SEO tags to avoid duplicates. We keep everything else
  //    (fonts, favicon, viewport, analytics, posthog, emergent scripts).
  //    Any tag with data-rh (from a previous helmet SSR pass) is also nuked.
  const stripPatterns = [
    /<title[^>]*>[\s\S]*?<\/title>/gi,
    /<meta[^>]*\sdata-rh=(["'])[^"']*\1[^>]*>/gi,
    /<link[^>]*\sdata-rh=(["'])[^"']*\1[^>]*>/gi,
    /<script[^>]*\sdata-rh=(["'])[^"']*\1[\s\S]*?<\/script>/gi,
    /<meta\s+name=(["'])description\1[^>]*>/gi,
    /<meta\s+name=(["'])author\1[^>]*>/gi,
    /<meta\s+name=(["'])robots\1[^>]*>/gi,
    /<meta\s+name=(["'])keywords\1[^>]*>/gi,
    /<meta\s+name=(["'])twitter:[^"']+\1[^>]*>/gi,
    /<meta\s+property=(["'])og:[^"']+\1[^>]*>/gi,
    /<meta\s+property=(["'])article:[^"']+\1[^>]*>/gi,
    /<link\s+rel=(["'])canonical\1[^>]*>/gi,
    /<link\s+rel=(["'])alternate\1[^>]*hreflang[^>]*>/gi,
    /<script[^>]*type=(["'])application\/ld\+json\1[\s\S]*?<\/script>/gi,
  ];
  for (const rx of stripPatterns) out = out.replace(rx, "");

  // 3) Insert the fresh SEO block right before </head>
  out = out.replace(/<\/head>/i, `${headBlock}\n    </head>`);
  return out;
}

// -------- Main --------
async function main() {
  // Guard: build must exist.
  try { await fs.access(path.join(BUILD_DIR, "index.html")); }
  catch { console.log("[prerender] build/ not found — skipping."); return; }

  console.log(`[prerender] backend=${BACKEND || "(none)"}  site=${PUBLIC_SITE_URL}`);

  // Fetch CMS content (fails soft).
  const [seo, branding, site, cases, insights] = await Promise.all([
    fetchJson(`${BACKEND}/api/content/kv/seo`),
    fetchJson(`${BACKEND}/api/content/kv/branding`),
    fetchJson(`${BACKEND}/api/content/kv/site`),
    fetchJson(`${BACKEND}/api/content/cases`),
    fetchJson(`${BACKEND}/api/content/insights`),
  ]);
  const ctx = { seo: seo || {}, branding: branding || {}, site: site || {} };

  const shell = await fs.readFile(path.join(BUILD_DIR, "index.html"), "utf8");
  const routes = buildRoutes({ seo: ctx.seo, cases, insights });
  console.log(`[prerender] emitting ${routes.length} route snapshots…`);

  let ok = 0, fail = 0;
  for (const route of routes) {
    try {
      const locale = route.locale || LOCALES[0];
      const head = renderHead(route, ctx);
      const html = applyHead(shell, head, locale.htmlLang);
      const outFile = route.path === "/"
        ? path.join(BUILD_DIR, "index.html")
        : path.join(BUILD_DIR, route.path, "index.html");
      await fs.mkdir(path.dirname(outFile), { recursive: true });
      await fs.writeFile(outFile, html, "utf8");
      ok++;
    } catch (e) {
      fail++;
      console.warn(`  ✗ ${route.path}  →  ${e.message.slice(0, 120)}`);
    }
  }
  console.log(`[prerender] done — ${ok} ok, ${fail} failed.`);
}

main().catch((e) => {
  // Never fail the build because of prerender — the SPA still works.
  console.warn("[prerender] fatal:", e.message);
  process.exit(0);
});
