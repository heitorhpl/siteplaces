// Global site data — editable single source of truth
export const SITE = {
  brand: "Places",
  tagline: "The Real Estate Legacy",
  hashtag: "#ApaixonadosPorImobiliario",
  whatsapp: "5562999999999", // E.164 without +
  whatsappLabel: "(62) 9 9999-9999",
  email: "pedrohenrique@agenciaplaces.com.br",
  units: [
    { city: "Goiânia", state: "GO", role: "Matriz", phone: "+55 62 9999-9999", address: "Av. T-1, 1500 — Setor Bueno, Goiânia/GO" },
    { city: "Cuiabá", state: "MT", role: "Unidade", phone: "+55 65 9999-9999", address: "Av. das Flores, 200 — Cuiabá/MT" },
    { city: "Brasília", state: "DF", role: "Unidade", phone: "+55 61 9999-9999", address: "SHIS QI 5 — Lago Sul, Brasília/DF" },
  ],
  presence: {
    active: ["GO", "MT", "DF", "SP", "RJ", "MG", "BA", "PR", "SC"],
    past: ["RS", "PE", "CE", "ES", "PA", "AM", "TO", "MS", "MA"],
    international: ["Argentina", "Paraguai", "Uruguai", "Portugal"],
  },
  socials: [
    { name: "Instagram", url: "https://instagram.com/agenciaplaces" },
    { name: "LinkedIn", url: "https://linkedin.com/company/agenciaplaces" },
    { name: "Behance", url: "https://behance.net/agenciaplaces" },
    { name: "YouTube", url: "https://youtube.com/@agenciaplaces" },
  ],
};

export const NAV = [
  { key: "sobre", path: "/sobre" },
  { key: "cases", path: "/cases" },
  { key: "servicos", path: "/servicos" },
  { key: "insights", path: "/insights" },
  { key: "contato", path: "/contato" },
];

// Translations dictionary
export const I18N = {
  pt: {
    nav: { sobre: "Sobre", cases: "Cases", servicos: "Serviços", insights: "Insights", contato: "Contato" },
    cta: { client: "Quero ser cliente", partner: "Quero ser parceiro", whatsapp: "WhatsApp", approach: "Entenda nossa abordagem", legacy: "Conheça nosso legado", allCases: "Veja todos os cases", allClients: "Ver todo o histórico de clientes", allInsights: "Ver todas as publicações", knowMore: "Quero saber mais", search: "Procurar", clear: "Limpar filtros", send: "Enviar", seeCase: "Ver case", loadMore: "Carregar mais" },
    hero: { headline: "Seu empreendimento imobiliário com narrativa potente e solução completa para ganhar o mercado.", subheadline: "Aliando dados, visão de mercado, estratégia e criatividade, damos forma a produtos, significado a lugares, alma a marcas, expressão a campanhas e magnetismo a anúncios." },
    sections: { weAre: "We are PLACERS", manifesto: "Manifesto", legacy: "Não chegamos ontem. Não iremos embora amanhã.", cases: "Cases em destaque", clients: "Marcas que fizeram história com a gente", insights: "Insights", ctaFinal: "Pronto para começar?" },
    legacy: { vgl: "VGL", states: "Estados", launches: "Lançamentos", years: "Anos de CNPJ" },
    contact: { hero: "Venha tomar um café.", subhero: "Vamos tornar o seu produto imobiliário mais forte para o mercado?", whereWeAre: "Onde estamos", whereWeWere: "Onde já fomos", international: "Internacional" },
    footer: { menu: "Menu", offices: "Unidades", ecosystem: "Ecossistema", legal: "Política de Privacidade", rights: "Todos os direitos reservados" },
  },
  en: {
    nav: { sobre: "About", cases: "Cases", servicos: "Services", insights: "Insights", contato: "Contact" },
    cta: { client: "Become a client", partner: "Become a partner", whatsapp: "WhatsApp", approach: "Our approach", legacy: "Our legacy", allCases: "See all cases", allClients: "All clients", allInsights: "All articles", knowMore: "Learn more", search: "Search", clear: "Clear filters", send: "Send", seeCase: "View case", loadMore: "Load more" },
    hero: { headline: "Your real estate development with a powerful narrative and a complete solution to win the market.", subheadline: "Combining data, market vision, strategy and creativity, we give shape to products, meaning to places, soul to brands and magnetism to ads." },
    sections: { weAre: "We are PLACERS", manifesto: "Manifesto", legacy: "We didn't arrive yesterday. We won't leave tomorrow.", cases: "Featured cases", clients: "Brands that made history with us", insights: "Insights", ctaFinal: "Ready to start?" },
    legacy: { vgl: "GSV", states: "States", launches: "Launches", years: "Years in business" },
    contact: { hero: "Come have a coffee.", subhero: "Shall we make your real estate product stronger?", whereWeAre: "Where we are", whereWeWere: "Where we've been", international: "International" },
    footer: { menu: "Menu", offices: "Offices", ecosystem: "Ecosystem", legal: "Privacy Policy", rights: "All rights reserved" },
  },
  es: {
    nav: { sobre: "Sobre", cases: "Casos", servicos: "Servicios", insights: "Insights", contato: "Contacto" },
    cta: { client: "Quiero ser cliente", partner: "Quiero ser socio", whatsapp: "WhatsApp", approach: "Nuestro enfoque", legacy: "Nuestro legado", allCases: "Ver todos los casos", allClients: "Todos los clientes", allInsights: "Todas las publicaciones", knowMore: "Saber más", search: "Buscar", clear: "Limpiar", send: "Enviar", seeCase: "Ver caso", loadMore: "Cargar más" },
    hero: { headline: "Tu desarrollo inmobiliario con una narrativa potente y solución completa para ganar el mercado.", subheadline: "Aliando datos, visión de mercado, estrategia y creatividad, damos forma a productos, sentido a lugares, alma a marcas y magnetismo a anuncios." },
    sections: { weAre: "Somos PLACERS", manifesto: "Manifiesto", legacy: "No llegamos ayer. No nos iremos mañana.", cases: "Casos destacados", clients: "Marcas que hicieron historia con nosotros", insights: "Insights", ctaFinal: "¿Listo para empezar?" },
    legacy: { vgl: "VBV", states: "Estados", launches: "Lanzamientos", years: "Años de actividad" },
    contact: { hero: "Ven a tomar un café.", subhero: "¿Hacemos tu producto inmobiliario más fuerte?", whereWeAre: "Dónde estamos", whereWeWere: "Dónde estuvimos", international: "Internacional" },
    footer: { menu: "Menú", offices: "Oficinas", ecosystem: "Ecosistema", legal: "Política de Privacidad", rights: "Todos los derechos reservados" },
  },
};
