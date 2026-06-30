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

// Sobre page editable copy (overridden by CMS).
export const SOBRE = {
  hero_eyebrow: "Sobre · The Real Estate Legacy",
  hero_title_html: "Um legado <em class=\"not-italic text-accent-orange\">imobiliário</em>.",
  hero_subtitle: "Construído por mais de três décadas ao lado das maiores incorporadoras do Brasil — com método próprio, time multidisciplinar e parceria oficial Google.",
  hero_video_poster: "https://images.unsplash.com/photo-1613490493576-7fde63acd811?crop=entropy&cs=srgb&fm=jpg&q=85&w=1600",
  hero_video_url: "",
  manifesto_title_html: "O imóvel na planta é, antes de tudo, <span class=\"text-accent-orange\">sonho</span>, projeção e percepção de valor.",
  manifesto_paragraph: "Por isso, nosso método combina ciência e arte: dados de mercado para reduzir o risco, e narrativa de marca para gerar o desejo.",
  manifesto_hashtag: "#ApaixonadosPorImobiliario",
  pillars_eyebrow: "Nosso Método",
  pillars_title: "Quatro pilares da Construção de Valor do Lugar.",
  team_title: "O time.",
  team_footnote: "+22 colaboradores em Goiânia, Cuiabá e Brasília.",
  founders_title: "Fundadores",
  reasons_title: "Por que escolher a Places?",
  history_title: "Histórico de projetos.",
  history_subtitle: "Mais de 300 lançamentos em 17 estados. Filtre por ano ou busque por palavra-chave.",
};
