/**
 * Central i18n / locale configuration for Places multi-region.
 *
 * This module is the ONLY source of truth for:
 *  - supported locales (BCP-47 codes)
 *  - short codes used by the legacy `useLang()` context (pt / en / es)
 *  - URL prefixes (pt-br, pt-pt, es-py)
 *  - market codes (BR / PT / PY) — sent to CRM
 *  - localized page-slug maps (route equivalence used by hreflang/switcher)
 *
 * IMPORTANT: does NOT remove or replace any existing i18n logic — only
 * augments the current `useLang()` provider. Legacy pages that call
 * `useLang().lang` still receive "pt" / "en" / "es".
 */

export const LOCALES = [
  { code: "pt-BR", short: "pt", prefix: "pt-br", market: "BR", country: "Brasil",   country_es: "Brasil",   country_en: "Brazil",   flag: "🇧🇷", ogLocale: "pt_BR", htmlLang: "pt-BR" },
  { code: "pt-PT", short: "pt", prefix: "pt-pt", market: "PT", country: "Portugal", country_es: "Portugal", country_en: "Portugal", flag: "🇵🇹", ogLocale: "pt_PT", htmlLang: "pt-PT" },
  { code: "es-PY", short: "es", prefix: "es-py", market: "PY", country: "Paraguay", country_es: "Paraguay", country_en: "Paraguay", flag: "🇵🇾", ogLocale: "es_PY", htmlLang: "es-PY" },
];

export const DEFAULT_LOCALE = LOCALES[0];        // pt-BR is the site default
export const LOCALE_CODES = LOCALES.map((l) => l.code);
export const LOCALE_PREFIXES = LOCALES.map((l) => l.prefix);

export function findLocaleByPrefix(prefix) {
  return LOCALES.find((l) => l.prefix === (prefix || "").toLowerCase()) || null;
}

export function findLocaleByShort(short) {
  // Ambiguous: pt-BR and pt-PT both share short "pt" — the caller usually
  // has a URL prefix to disambiguate; we return the FIRST match for legacy
  // useLang() fallbacks.
  return LOCALES.find((l) => l.short === short) || DEFAULT_LOCALE;
}

/**
 * Localized page slugs. Each key is a "route id" (locale-agnostic), values map
 * a locale prefix to the actual URL segment used in that market.
 *
 * Missing entries fall back to the DEFAULT_LOCALE variant.
 */
export const ROUTE_MAP = {
  home:         { "pt-br": "",                                  "pt-pt": "",                                             "es-py": "" },
  sobre:        { "pt-br": "sobre",                             "pt-pt": "sobre",                                        "es-py": "sobre" },
  servicos:     { "pt-br": "servicos",                          "pt-pt": "servicos",                                     "es-py": "servicios" },
  branding:     { "pt-br": "branding-imobiliario",              "pt-pt": "branding-imobiliario",                         "es-py": "branding-inmobiliario" },
  marketing:    { "pt-br": "marketing-para-incorporadoras",     "pt-pt": "marketing-para-promotores-imobiliarios",       "es-py": "marketing-para-desarrolladoras" },
  campanhas:    { "pt-br": "campanhas-imobiliarias",            "pt-pt": "campanhas-imobiliarias",                       "es-py": "campanas-inmobiliarias" },
  cases:        { "pt-br": "cases",                             "pt-pt": "projetos",                                     "es-py": "casos" },
  insights:     { "pt-br": "insights",                          "pt-pt": "insights",                                     "es-py": "insights" },
  carreiras:    { "pt-br": "carreiras",                         "pt-pt": "carreiras",                                    "es-py": "carreras" },
  contato:      { "pt-br": "contato",                           "pt-pt": "contacto",                                     "es-py": "contacto" },
  timeline38:   { "pt-br": "38-anos",                           "pt-pt": "38-anos",                                      "es-py": "38-anos" },
  privacidade:  { "pt-br": "privacidade",                       "pt-pt": "privacidade",                                  "es-py": "privacidad" },
};

/** Return the URL path for a given route+locale, e.g. localizedPath('cases', 'pt-pt') → '/pt-pt/projetos' */
export function localizedPath(routeId, prefix, extra = "") {
  const map = ROUTE_MAP[routeId];
  if (!map) return `/${prefix}${extra ? "/" + extra.replace(/^\/+/, "") : ""}`;
  const slug = map[prefix] ?? map[DEFAULT_LOCALE.prefix] ?? "";
  const clean = extra ? "/" + extra.replace(/^\/+/, "") : "";
  return slug ? `/${prefix}/${slug}${clean}` : `/${prefix}${clean}`;
}

/**
 * Given a full pathname (e.g. "/pt-pt/projetos/nome"), return the locale
 * object it belongs to, or null if none matches.
 */
export function detectLocaleFromPath(pathname = "/") {
  const first = pathname.replace(/^\/+/, "").split("/")[0].toLowerCase();
  return findLocaleByPrefix(first);
}

/**
 * Given a "route id" (e.g. 'cases') and the current pathname, generate the
 * equivalent path in each locale — used for hreflang alternates + language
 * switcher. Extra portion (e.g. slug of a case) is preserved AS-IS across
 * locales as a first approximation (TODO: per-locale slugs via CMS
 * translation_group_id in Phase 2).
 */
export function buildAlternates(routeId, extra = "") {
  const out = {};
  LOCALES.forEach((l) => { out[l.code] = localizedPath(routeId, l.prefix, extra); });
  return out;
}

/** Absolute URL helper — uses PUBLIC_SITE_URL env or falls back to window.location.origin. */
export function absoluteUrl(path = "/") {
  const base = (typeof window !== "undefined" ? window.location.origin : "") || process.env.REACT_APP_PUBLIC_SITE_URL || "";
  const p = path.startsWith("/") ? path : `/${path}`;
  return `${base}${p}`;
}
