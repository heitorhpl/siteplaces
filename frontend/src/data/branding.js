// Branding / theme defaults (overridden by CMS)
export const BRANDING = {
  brand_name: "places",
  brand_accent_char: ".", // dot after the wordmark
  brand_accent_color: "#FF5E00",
  logo_url: "", // empty = use textual wordmark
  logo_url_dark: "", // optional inverted logo for dark sections
  logo_height: 40,
  marquee_speed_seconds: 40, // lower = faster
  accent_yellow: "#D4FF00",
  accent_orange: "#FF5E00",
  accent_green: "#00E59B",
  favicon_url: "",
};

export const ANALYTICS = {
  ga4_id: "",          // e.g. G-XXXXXXXXXX
  gtm_id: "",          // e.g. GTM-XXXXXXX
  meta_pixel_id: "",   // e.g. 1234567890
  tiktok_pixel_id: "",
  linkedin_partner_id: "",
  hotjar_id: "",
  clarity_id: "",
  custom_head_html: "",  // raw HTML appended to <head>
  custom_body_html: "",  // raw HTML appended at end of <body>
};

export const FOOTER_CONFIG = {
  labels: {
    menu: "Menu", offices: "Unidades", ecosystem: "Ecossistema",
    social: "Social", legal: "Política de Privacidade",
    rights: "Todos os direitos reservados.",
  },
  copyright_extra: "CNPJ 00.000.000/0001-00",
  tagline_override: "", // empty = use SITE.tagline
};

export const ECOSYSTEM = [
  { name: "Google Partner", url: "https://www.google.com/partners/" },
  { name: "Meta Business", url: "https://www.facebook.com/business" },
  { name: "ABMI", url: "" },
];

export const PRESENCE_EXTENDED = {
  active: ["GO", "MT", "DF", "SP", "RJ", "MG", "BA", "PR", "SC"],
  past: ["RS", "PE", "CE", "ES", "PA", "AM", "TO", "MS", "MA"],
  international: ["Argentina", "Paraguai", "Uruguai", "Portugal"],
};

export const UTM_TEMPLATES = [
  { name: "Instagram Stories — Lançamento", source: "instagram", medium: "social", campaign: "lancamento", content: "stories" },
  { name: "Meta Ads — Performance", source: "meta", medium: "paid-social", campaign: "performance", content: "feed" },
  { name: "Google Ads — Search", source: "google", medium: "cpc", campaign: "search", content: "brand" },
];
