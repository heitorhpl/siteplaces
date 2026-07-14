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
  { key: "carreiras", path: "/carreiras" },
  { key: "contato", path: "/contato" },
];

// Translations dictionary
export const I18N = {
  pt: {
    nav: { sobre: "Sobre", cases: "Cases", servicos: "Serviços", insights: "Insights", carreiras: "Carreiras", contato: "Contato" },
    cta: { client: "Quero ser cliente", partner: "Quero ser parceiro", clientArea: "Área do Cliente", whatsapp: "WhatsApp", approach: "Entenda nossa abordagem", legacy: "Conheça nosso legado", allCases: "Veja todos os cases", allClients: "Ver todo o histórico de clientes", allInsights: "Ver todas as publicações", knowMore: "Quero saber mais", search: "Procurar", clear: "Limpar filtros", send: "Enviar", seeCase: "Ver case", loadMore: "Carregar mais", meetTeam: "Conhecer o time", consultancy: "Agendar Consultoria Grátis", consultancyMessage: "Olá Places! Quero agendar uma consultoria gratuita para meu empreendimento.", seeAll: "Ver tudo" },
    hero: { headline: "Seu empreendimento imobiliário com narrativa potente e solução completa para ganhar o mercado.", subheadline: "Aliando dados, visão de mercado, estratégia e criatividade, damos forma a produtos, significado a lugares, alma a marcas, expressão a campanhas e magnetismo a anúncios." },
    sections: { weAre: "We are PLACERS", manifesto: "Manifesto", legacy: "Não chegamos ontem. Não iremos embora amanhã.", cases: "Cases em destaque", clients: "Marcas que fizeram história com a gente", insights: "Insights", ctaFinal: "Pronto para começar?", testimonialsTitle: "Depoimentos", testimonialsHeadline: "O que dizem os parceiros que escolheram a Places.", ourHQ: "Nossa sede", ourHQHeadline: "Te esperamos para um café.", weAreHeadline: "Aliando dados, mercado, estratégia e criatividade.", certificationsTitle: "Certificações", certificationsSubtitle: "Reconhecimentos e parcerias oficiais." },
    pages: { casesTitle: "Conheça nosso portfólio de cases.", casesEyebrow: "Cases", insightsTitle: "Se inspire com nossos insights.", insightsEyebrow: "Insights", servicosTitle: "Soluções de ponta a ponta para o incorporador.", servicosEyebrow: "Serviços", servicosSubtitle: "Uma gama de projetos que cobre desde o desenvolvimento do produto até a sustentação comercial — sempre alinhados ao método Construção de Valor do Lugar.", servicosRecommender: "Não sabe qual contratar? Pergunte à IA", contatoTitle: "Venha tomar um café.", contatoEyebrow: "Contato", contatoSubtitle: "Vamos tornar o seu produto imobiliário mais forte para o mercado?", relatedArticles: "Artigos relacionados", talkToUs: "Vamos conversar?", notFoundTitle: "Esse lugar ainda não existe.", privacyTitle: "Política de Privacidade" },
    legacy: { vgl: "VGL", states: "Estados", launches: "Lançamentos", years: "Anos de CNPJ" },
    contact: { hero: "Venha tomar um café.", subhero: "Vamos tornar o seu produto imobiliário mais forte para o mercado?", whereWeAre: "Onde estamos", whereWeWere: "Onde já fomos", international: "Internacional", whatsappDirect: "WhatsApp direto" },
    footer: { menu: "Menu", offices: "Unidades", ecosystem: "Ecossistema", legal: "Política de Privacidade", rights: "Todos os direitos reservados" },
    insight: { authorBy: "Escrito por", viewProfile: "Ver perfil no LinkedIn", share: "Compartilhar", copy: "Copiar", related: "Artigos relacionados", langFilter: "Idioma", langAll: "Todos", keyLearnings: "Principais aprendizados" },
    case: { situation: "Situação", solution: "Solução", strategy: "Estratégia", deliveries: "Entregas", results: "Resultados", factSheet: "Ficha técnica", project: "Empreendimento", developer: "Incorporadora", direction: "Direção", type: "Tipo", categories: "Categorias", location: "Localização", typologies: "Tipologias", sizes: "Metragens", period: "Período", services: "Serviços", summarize: "Resumir este case em 5 pontos", listen: "Ouça este case", listenSub: "Narração em {lang} · voz feminina", ctaHeadline: "Quero um projeto assim.", nextProjectsEyebrow: "Próximos projetos", continueJourneyTitle: "Continue a jornada.", continueJourneySeeAll: "Ver tudo" },
    service: { departments: "Departamentos", termOptions: "Opções de Prazo", remunerationOptions: "Opções de Remuneração", idealFor: "Ideal Para" },
    concierge: { title: "Mordomo Places", tagline: "Encontre o serviço ideal em 5 perguntas", questions: { profile: "Você é incorporadora, loteadora, construtora, imobiliária ou parceiro?", devType: "Qual tipo de empreendimento?", phase: "Em qual fase está hoje?", challenge: "Qual o maior desafio agora?", location: "Em qual cidade/estado?" }, resultHeader: "Recomendação do Mordomo", suggestedServices: "Serviços sugeridos", contactPrompt: "Quer que a gente entre em contato?", contactSub: "Deixe seu contato e um especialista da Places retorna em até 24h.", contactSubmit: "Quero ser contatado", contactSent: "Recebemos seu contato. Em breve falaremos com você. ✓", talkPlaces: "Falar com a Places", seeCases: "Ver cases relacionados", restart: "Refazer perguntas" },
  },
  en: {
    nav: { sobre: "About", cases: "Cases", servicos: "Services", insights: "Insights", carreiras: "Careers", contato: "Contact" },
    cta: { client: "Become a client", partner: "Become a partner", clientArea: "Client Area", whatsapp: "WhatsApp", approach: "Our approach", legacy: "Our legacy", allCases: "See all cases", allClients: "All clients", allInsights: "All articles", knowMore: "Learn more", search: "Search", clear: "Clear filters", send: "Send", seeCase: "View case", loadMore: "Load more", meetTeam: "Meet the team", consultancy: "Book a Free Consultation", consultancyMessage: "Hi Places! I'd like to book a free consultation for my project.", seeAll: "See all" },
    hero: { headline: "Your real estate development with a powerful narrative and a complete solution to win the market.", subheadline: "Combining data, market vision, strategy and creativity, we give shape to products, meaning to places, soul to brands and magnetism to ads." },
    sections: { weAre: "We are PLACERS", manifesto: "Manifesto", legacy: "We didn't arrive yesterday. We won't leave tomorrow.", cases: "Featured cases", clients: "Brands that made history with us", insights: "Insights", ctaFinal: "Ready to start?", testimonialsTitle: "Testimonials", testimonialsHeadline: "What partners who chose Places have to say.", ourHQ: "Our HQ", ourHQHeadline: "Come have a coffee with us.", weAreHeadline: "Combining data, market, strategy and creativity.", certificationsTitle: "Certifications", certificationsSubtitle: "Official recognitions and partnerships." },
    pages: { casesTitle: "Explore our case portfolio.", casesEyebrow: "Cases", insightsTitle: "Get inspired by our insights.", insightsEyebrow: "Insights", servicosTitle: "End-to-end solutions for developers.", servicosEyebrow: "Services", servicosSubtitle: "A full range of projects covering product development to commercial support — always aligned with the Place Value Construction method.", servicosRecommender: "Not sure which one? Ask AI", contatoTitle: "Come have a coffee.", contatoEyebrow: "Contact", contatoSubtitle: "Shall we make your real estate product stronger?", relatedArticles: "Related articles", talkToUs: "Let's talk?", notFoundTitle: "This place doesn't exist yet.", privacyTitle: "Privacy Policy" },
    legacy: { vgl: "GSV", states: "States", launches: "Launches", years: "Years in business" },
    contact: { hero: "Come have a coffee.", subhero: "Shall we make your real estate product stronger?", whereWeAre: "Where we are", whereWeWere: "Where we've been", international: "International", whatsappDirect: "WhatsApp direct" },
    footer: { menu: "Menu", offices: "Offices", ecosystem: "Ecosystem", legal: "Privacy Policy", rights: "All rights reserved" },
    insight: { authorBy: "Written by", viewProfile: "View profile on LinkedIn", share: "Share", copy: "Copy", related: "Related articles", langFilter: "Language", langAll: "All", keyLearnings: "Key learnings" },
    case: { situation: "Situation", solution: "Solution", strategy: "Strategy", deliveries: "Deliveries", results: "Results", factSheet: "Fact sheet", project: "Project", developer: "Developer", direction: "Direction", type: "Type", categories: "Categories", location: "Location", typologies: "Typologies", sizes: "Sizes", period: "Period", services: "Services", summarize: "Summarize this case in 5 points", listen: "Listen to this case", listenSub: "Narration in {lang} · female voice", ctaHeadline: "I want a project like this.", nextProjectsEyebrow: "Next projects", continueJourneyTitle: "Continue the journey.", continueJourneySeeAll: "See all" },
    service: { departments: "Departments", termOptions: "Term Options", remunerationOptions: "Compensation Options", idealFor: "Ideal For" },
    concierge: { title: "Places Butler", tagline: "Find the right service in 5 questions", questions: { profile: "Are you a developer, land developer, constructor, real estate agency or partner?", devType: "What kind of development?", phase: "What stage are you at today?", challenge: "What's the biggest challenge right now?", location: "In which city/state?" }, resultHeader: "Butler's recommendation", suggestedServices: "Suggested services", contactPrompt: "Want us to reach out?", contactSub: "Leave your contact info and a Places specialist will follow up within 24h.", contactSubmit: "Contact me", contactSent: "We got your contact info. Talk soon. ✓", talkPlaces: "Talk to Places", seeCases: "See related cases", restart: "Restart questions" },
  },
  es: {
    nav: { sobre: "Sobre", cases: "Casos", servicos: "Servicios", insights: "Insights", carreiras: "Carreras", contato: "Contacto" },
    cta: { client: "Quiero ser cliente", partner: "Quiero ser socio", clientArea: "Área del Cliente", whatsapp: "WhatsApp", approach: "Nuestro enfoque", legacy: "Nuestro legado", allCases: "Ver todos los casos", allClients: "Todos los clientes", allInsights: "Todas las publicaciones", knowMore: "Saber más", search: "Buscar", clear: "Limpiar", send: "Enviar", seeCase: "Ver caso", loadMore: "Cargar más", meetTeam: "Conocer al equipo", consultancy: "Agenda tu consultoría gratis", consultancyMessage: "¡Hola Places! Quiero agendar una consultoría gratuita para mi proyecto.", seeAll: "Ver todo" },
    hero: { headline: "Tu desarrollo inmobiliario con una narrativa potente y solución completa para ganar el mercado.", subheadline: "Aliando datos, visión de mercado, estrategia y creatividad, damos forma a productos, sentido a lugares, alma a marcas y magnetismo a anuncios." },
    sections: { weAre: "Somos PLACERS", manifesto: "Manifiesto", legacy: "No llegamos ayer. No nos iremos mañana.", cases: "Casos destacados", clients: "Marcas que hicieron historia con nosotros", insights: "Insights", ctaFinal: "¿Listo para empezar?", testimonialsTitle: "Testimonios", testimonialsHeadline: "Lo que dicen los socios que eligieron a Places.", ourHQ: "Nuestra sede", ourHQHeadline: "Te esperamos para un café.", weAreHeadline: "Uniendo datos, mercado, estrategia y creatividad.", certificationsTitle: "Certificaciones", certificationsSubtitle: "Reconocimientos y alianzas oficiales." },
    pages: { casesTitle: "Conoce nuestro portafolio de casos.", casesEyebrow: "Casos", insightsTitle: "Inspírate con nuestros insights.", insightsEyebrow: "Insights", servicosTitle: "Soluciones de punta a punta para el desarrollador.", servicosEyebrow: "Servicios", servicosSubtitle: "Una gama completa de proyectos que cubre desde el desarrollo del producto hasta el sostenimiento comercial — siempre alineados al método Construcción de Valor del Lugar.", servicosRecommender: "¿No sabes cuál? Pregúntale a la IA", contatoTitle: "Ven a tomar un café.", contatoEyebrow: "Contacto", contatoSubtitle: "¿Hacemos tu producto inmobiliario más fuerte?", relatedArticles: "Artículos relacionados", talkToUs: "¿Hablamos?", notFoundTitle: "Este lugar aún no existe.", privacyTitle: "Política de Privacidad" },
    legacy: { vgl: "VBV", states: "Estados", launches: "Lanzamientos", years: "Años de actividad" },
    contact: { hero: "Ven a tomar un café.", subhero: "¿Hacemos tu producto inmobiliario más fuerte?", whereWeAre: "Dónde estamos", whereWeWere: "Dónde estuvimos", international: "Internacional", whatsappDirect: "WhatsApp directo" },
    footer: { menu: "Menú", offices: "Oficinas", ecosystem: "Ecosistema", legal: "Política de Privacidad", rights: "Todos los derechos reservados" },
    insight: { authorBy: "Escrito por", viewProfile: "Ver perfil en LinkedIn", share: "Compartir", copy: "Copiar", related: "Artículos relacionados", langFilter: "Idioma", langAll: "Todos", keyLearnings: "Aprendizajes clave" },
    case: { situation: "Situación", solution: "Solución", strategy: "Estrategia", deliveries: "Entregas", results: "Resultados", factSheet: "Ficha técnica", project: "Proyecto", developer: "Desarrolladora", direction: "Dirección", type: "Tipo", categories: "Categorías", location: "Ubicación", typologies: "Tipologías", sizes: "Metrajes", period: "Período", services: "Servicios", summarize: "Resumir este caso en 5 puntos", listen: "Escucha este caso", listenSub: "Narración en {lang} · voz femenina", ctaHeadline: "Quiero un proyecto así.", nextProjectsEyebrow: "Próximos proyectos", continueJourneyTitle: "Continúa el recorrido.", continueJourneySeeAll: "Ver todo" },
    service: { departments: "Departamentos", termOptions: "Opciones de Plazo", remunerationOptions: "Opciones de Remuneración", idealFor: "Ideal Para" },
    concierge: { title: "Mayordomo Places", tagline: "Encuentra el servicio ideal en 5 preguntas", questions: { profile: "¿Eres desarrolladora, urbanizadora, constructora, inmobiliaria o socio?", devType: "¿Qué tipo de desarrollo?", phase: "¿En qué fase estás hoy?", challenge: "¿Cuál es el mayor desafío ahora?", location: "¿En qué ciudad/estado?" }, resultHeader: "Recomendación del Mayordomo", suggestedServices: "Servicios sugeridos", contactPrompt: "¿Quieres que te contactemos?", contactSub: "Deja tu contacto y un especialista de Places responderá en menos de 24h.", contactSubmit: "Quiero ser contactado", contactSent: "Recibimos tu contacto. Pronto hablaremos contigo. ✓", talkPlaces: "Hablar con Places", seeCases: "Ver casos relacionados", restart: "Reiniciar preguntas" },
  },
};
