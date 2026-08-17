/**
 * Geo-SEO — cidades atendidas.
 * ------------------------------------------------------------------
 * Cada objeto vira DUAS rotas públicas no /:citySlug e /marketing-imobiliario-:citySlug
 * e um urlset no sitemap. O componente GeoLanding lê essa lista e injeta H1/
 * <title>/description/canonical + LocalBusiness JSON-LD por cidade.
 *
 * Regras dos campos:
 *   - slug: kebab-case sem acento, sem espaços, sem "-de-", "-do-", "-da-".
 *   - name: nome oficial (com acentos).
 *   - state: sigla UF (ou distrito PT / departamento PY).
 *   - state_name: nome extenso do estado/distrito.
 *   - country: "BR" | "PT" | "PY".
 *   - region: macrorregião IBGE para pt-BR ou "Portugal"/"Paraguay".
 *   - capital: true se for capital.
 *   - latitude / longitude: coordenadas centrais (LocalBusiness geo).
 */

/** Helper to build one entry — reduces boilerplate. */
const c = (slug, name, state, state_name, country, region, capital, latitude, longitude) => ({
  slug, name, state, state_name, country, region, capital, latitude, longitude,
});

// ------------ Brasil: 27 capitais + principais cidades por estado ------------
const BR_CAPITALS = [
  c("aracaju",          "Aracaju",         "SE", "Sergipe",             "BR", "Nordeste",     true, -10.9472, -37.0731),
  c("belem",            "Belém",           "PA", "Pará",                "BR", "Norte",        true, -1.4558,  -48.4902),
  c("belo-horizonte",   "Belo Horizonte",  "MG", "Minas Gerais",        "BR", "Sudeste",      true, -19.9167, -43.9345),
  c("boa-vista",        "Boa Vista",       "RR", "Roraima",             "BR", "Norte",        true,  2.8235,  -60.6758),
  c("brasilia",         "Brasília",        "DF", "Distrito Federal",    "BR", "Centro-Oeste", true, -15.7939, -47.8828),
  c("campo-grande",     "Campo Grande",    "MS", "Mato Grosso do Sul",  "BR", "Centro-Oeste", true, -20.4697, -54.6201),
  c("cuiaba",           "Cuiabá",          "MT", "Mato Grosso",         "BR", "Centro-Oeste", true, -15.6014, -56.0979),
  c("curitiba",         "Curitiba",        "PR", "Paraná",              "BR", "Sul",          true, -25.4284, -49.2733),
  c("florianopolis",    "Florianópolis",   "SC", "Santa Catarina",      "BR", "Sul",          true, -27.5949, -48.5482),
  c("fortaleza",        "Fortaleza",       "CE", "Ceará",               "BR", "Nordeste",     true, -3.7319,  -38.5267),
  c("goiania",          "Goiânia",         "GO", "Goiás",               "BR", "Centro-Oeste", true, -16.6869, -49.2648),
  c("joao-pessoa",      "João Pessoa",     "PB", "Paraíba",             "BR", "Nordeste",     true, -7.1195,  -34.8450),
  c("macapa",           "Macapá",          "AP", "Amapá",               "BR", "Norte",        true,  0.0349,  -51.0694),
  c("maceio",           "Maceió",          "AL", "Alagoas",             "BR", "Nordeste",     true, -9.6659,  -35.7350),
  c("manaus",           "Manaus",          "AM", "Amazonas",            "BR", "Norte",        true, -3.1190,  -60.0217),
  c("natal",            "Natal",           "RN", "Rio Grande do Norte", "BR", "Nordeste",     true, -5.7945,  -35.2110),
  c("palmas",           "Palmas",          "TO", "Tocantins",           "BR", "Norte",        true, -10.1837, -48.3336),
  c("porto-alegre",     "Porto Alegre",    "RS", "Rio Grande do Sul",   "BR", "Sul",          true, -30.0346, -51.2177),
  c("porto-velho",      "Porto Velho",     "RO", "Rondônia",            "BR", "Norte",        true, -8.7612,  -63.9004),
  c("recife",           "Recife",          "PE", "Pernambuco",          "BR", "Nordeste",     true, -8.0476,  -34.8770),
  c("rio-branco",       "Rio Branco",      "AC", "Acre",                "BR", "Norte",        true, -9.9754,  -67.8249),
  c("rio-de-janeiro",   "Rio de Janeiro",  "RJ", "Rio de Janeiro",      "BR", "Sudeste",      true, -22.9068, -43.1729),
  c("salvador",         "Salvador",        "BA", "Bahia",               "BR", "Nordeste",     true, -12.9714, -38.5014),
  c("sao-luis",         "São Luís",        "MA", "Maranhão",            "BR", "Nordeste",     true, -2.5297,  -44.3028),
  c("sao-paulo",        "São Paulo",       "SP", "São Paulo",           "BR", "Sudeste",      true, -23.5505, -46.6333),
  c("teresina",         "Teresina",        "PI", "Piauí",               "BR", "Nordeste",     true, -5.0892,  -42.8019),
  c("vitoria",          "Vitória",         "ES", "Espírito Santo",      "BR", "Sudeste",      true, -20.3155, -40.3128),
];

const BR_MAIN_CITIES = [
  // AC
  c("cruzeiro-do-sul",     "Cruzeiro do Sul",     "AC", "Acre",             "BR", "Norte",        false, -7.6303,  -72.6716),
  // AL
  c("arapiraca",           "Arapiraca",           "AL", "Alagoas",          "BR", "Nordeste",     false, -9.7521,  -36.6611),
  c("palmeira-dos-indios", "Palmeira dos Índios", "AL", "Alagoas",          "BR", "Nordeste",     false, -9.4059,  -36.6266),
  // AM
  c("parintins",           "Parintins",           "AM", "Amazonas",         "BR", "Norte",        false, -2.6283,  -56.7361),
  c("itacoatiara",         "Itacoatiara",         "AM", "Amazonas",         "BR", "Norte",        false, -3.1431,  -58.4442),
  // AP
  c("santana",             "Santana",             "AP", "Amapá",            "BR", "Norte",        false,  -0.0583, -51.1811),
  // BA
  c("feira-de-santana",    "Feira de Santana",    "BA", "Bahia",            "BR", "Nordeste",     false, -12.2666, -38.9663),
  c("vitoria-da-conquista","Vitória da Conquista","BA", "Bahia",            "BR", "Nordeste",     false, -14.8620, -40.8443),
  c("ilheus",              "Ilhéus",              "BA", "Bahia",            "BR", "Nordeste",     false, -14.7935, -39.0463),
  c("juazeiro",            "Juazeiro",            "BA", "Bahia",            "BR", "Nordeste",     false, -9.4113,  -40.5029),
  c("camacari",            "Camaçari",            "BA", "Bahia",            "BR", "Nordeste",     false, -12.6996, -38.3242),
  // CE
  c("caucaia",             "Caucaia",             "CE", "Ceará",            "BR", "Nordeste",     false, -3.7361,  -38.6531),
  c("juazeiro-do-norte",   "Juazeiro do Norte",   "CE", "Ceará",            "BR", "Nordeste",     false, -7.2131,  -39.3169),
  c("sobral",              "Sobral",              "CE", "Ceará",            "BR", "Nordeste",     false, -3.6849,  -40.3496),
  c("maracanau",           "Maracanaú",           "CE", "Ceará",            "BR", "Nordeste",     false, -3.8767,  -38.6256),
  c("crato",               "Crato",               "CE", "Ceará",            "BR", "Nordeste",     false, -7.2337,  -39.4092),
  // DF (só Brasília)
  // ES
  c("vila-velha",          "Vila Velha",          "ES", "Espírito Santo",   "BR", "Sudeste",      false, -20.3417, -40.2861),
  c("serra",               "Serra",               "ES", "Espírito Santo",   "BR", "Sudeste",      false, -20.1289, -40.3078),
  c("cariacica",           "Cariacica",           "ES", "Espírito Santo",   "BR", "Sudeste",      false, -20.2634, -40.4165),
  c("cachoeiro-itapemirim","Cachoeiro de Itapemirim","ES","Espírito Santo", "BR", "Sudeste",      false, -20.8489, -41.1129),
  c("linhares",            "Linhares",            "ES", "Espírito Santo",   "BR", "Sudeste",      false, -19.3937, -40.0722),
  // GO
  c("anapolis",            "Anápolis",            "GO", "Goiás",            "BR", "Centro-Oeste", false, -16.3285, -48.9534),
  c("aparecida-de-goiania","Aparecida de Goiânia","GO", "Goiás",            "BR", "Centro-Oeste", false, -16.8168, -49.2437),
  c("rio-verde",           "Rio Verde",           "GO", "Goiás",            "BR", "Centro-Oeste", false, -17.7975, -50.9264),
  c("caldas-novas",        "Caldas Novas",        "GO", "Goiás",            "BR", "Centro-Oeste", false, -17.7444, -48.6252),
  c("luziania",            "Luziânia",            "GO", "Goiás",            "BR", "Centro-Oeste", false, -16.2523, -47.9503),
  // MA
  c("imperatriz",          "Imperatriz",          "MA", "Maranhão",         "BR", "Nordeste",     false, -5.5185,  -47.4777),
  c("caxias",              "Caxias",              "MA", "Maranhão",         "BR", "Nordeste",     false, -4.8586,  -43.3556),
  // MG
  c("uberlandia",          "Uberlândia",          "MG", "Minas Gerais",     "BR", "Sudeste",      false, -18.9186, -48.2772),
  c("uberaba",             "Uberaba",             "MG", "Minas Gerais",     "BR", "Sudeste",      false, -19.7483, -47.9319),
  c("juiz-de-fora",        "Juiz de Fora",        "MG", "Minas Gerais",     "BR", "Sudeste",      false, -21.7643, -43.3496),
  c("contagem",            "Contagem",            "MG", "Minas Gerais",     "BR", "Sudeste",      false, -19.9316, -44.0537),
  c("betim",               "Betim",               "MG", "Minas Gerais",     "BR", "Sudeste",      false, -19.9678, -44.1978),
  c("montes-claros",       "Montes Claros",       "MG", "Minas Gerais",     "BR", "Sudeste",      false, -16.7343, -43.8617),
  c("ipatinga",            "Ipatinga",            "MG", "Minas Gerais",     "BR", "Sudeste",      false, -19.4680, -42.5480),
  // MS
  c("dourados",            "Dourados",            "MS", "Mato Grosso do Sul","BR","Centro-Oeste", false, -22.2233, -54.8083),
  c("tres-lagoas",         "Três Lagoas",         "MS", "Mato Grosso do Sul","BR","Centro-Oeste", false, -20.7511, -51.6783),
  c("corumba",             "Corumbá",             "MS", "Mato Grosso do Sul","BR","Centro-Oeste", false, -19.0093, -57.6528),
  // MT
  c("sinop",               "Sinop",               "MT", "Mato Grosso",      "BR", "Centro-Oeste", false, -11.8639, -55.5028),
  c("varzea-grande",       "Várzea Grande",       "MT", "Mato Grosso",      "BR", "Centro-Oeste", false, -15.6467, -56.1326),
  c("rondonopolis",        "Rondonópolis",        "MT", "Mato Grosso",      "BR", "Centro-Oeste", false, -16.4708, -54.6356),
  c("caceres",             "Cáceres",             "MT", "Mato Grosso",      "BR", "Centro-Oeste", false, -16.0764, -57.6818),
  c("tangara-da-serra",    "Tangará da Serra",    "MT", "Mato Grosso",      "BR", "Centro-Oeste", false, -14.6229, -57.4933),
  // PA
  c("ananindeua",          "Ananindeua",          "PA", "Pará",             "BR", "Norte",        false, -1.3656,  -48.3722),
  c("santarem",            "Santarém",            "PA", "Pará",             "BR", "Norte",        false, -2.4432,  -54.7083),
  c("maraba",              "Marabá",              "PA", "Pará",             "BR", "Norte",        false, -5.3689,  -49.1174),
  // PB
  c("campina-grande",      "Campina Grande",      "PB", "Paraíba",          "BR", "Nordeste",     false, -7.2306,  -35.8811),
  c("santa-rita",          "Santa Rita",          "PB", "Paraíba",          "BR", "Nordeste",     false, -7.1141,  -34.9782),
  // PE
  c("olinda",              "Olinda",              "PE", "Pernambuco",       "BR", "Nordeste",     false, -8.0089,  -34.8553),
  c("jaboatao-guararapes", "Jaboatão dos Guararapes","PE","Pernambuco",     "BR", "Nordeste",     false, -8.1130,  -35.0154),
  c("caruaru",             "Caruaru",             "PE", "Pernambuco",       "BR", "Nordeste",     false, -8.2836,  -35.9762),
  c("petrolina",           "Petrolina",           "PE", "Pernambuco",       "BR", "Nordeste",     false, -9.3891,  -40.5030),
  // PI
  c("parnaiba",            "Parnaíba",            "PI", "Piauí",            "BR", "Nordeste",     false, -2.9059,  -41.7767),
  // PR
  c("londrina",            "Londrina",            "PR", "Paraná",           "BR", "Sul",          false, -23.3045, -51.1696),
  c("maringa",             "Maringá",             "PR", "Paraná",           "BR", "Sul",          false, -23.4205, -51.9331),
  c("cascavel",            "Cascavel",            "PR", "Paraná",           "BR", "Sul",          false, -24.9578, -53.4595),
  c("ponta-grossa",        "Ponta Grossa",        "PR", "Paraná",           "BR", "Sul",          false, -25.0994, -50.1583),
  c("foz-do-iguacu",       "Foz do Iguaçu",       "PR", "Paraná",           "BR", "Sul",          false, -25.5163, -54.5854),
  // RJ
  c("niteroi",             "Niterói",             "RJ", "Rio de Janeiro",   "BR", "Sudeste",      false, -22.8836, -43.1035),
  c("nova-iguacu",         "Nova Iguaçu",         "RJ", "Rio de Janeiro",   "BR", "Sudeste",      false, -22.7592, -43.4511),
  c("duque-de-caxias",     "Duque de Caxias",     "RJ", "Rio de Janeiro",   "BR", "Sudeste",      false, -22.7858, -43.3117),
  c("sao-goncalo",         "São Gonçalo",         "RJ", "Rio de Janeiro",   "BR", "Sudeste",      false, -22.8267, -43.0537),
  c("campos-goytacazes",   "Campos dos Goytacazes","RJ","Rio de Janeiro",   "BR", "Sudeste",      false, -21.7642, -41.3197),
  c("petropolis",          "Petrópolis",          "RJ", "Rio de Janeiro",   "BR", "Sudeste",      false, -22.5112, -43.1779),
  // RN
  c("mossoro",             "Mossoró",             "RN", "Rio Grande do Norte","BR","Nordeste",    false, -5.1875,  -37.3438),
  c("parnamirim",          "Parnamirim",          "RN", "Rio Grande do Norte","BR","Nordeste",    false, -5.9156,  -35.2621),
  // RO
  c("ji-parana",           "Ji-Paraná",           "RO", "Rondônia",         "BR", "Norte",        false, -10.8858, -61.9317),
  c("ariquemes",           "Ariquemes",           "RO", "Rondônia",         "BR", "Norte",        false, -9.9057,  -63.0333),
  // RR
  c("pacaraima",           "Pacaraima",           "RR", "Roraima",          "BR", "Norte",        false,  4.4770,  -61.1502),
  // RS
  c("caxias-do-sul",       "Caxias do Sul",       "RS", "Rio Grande do Sul","BR", "Sul",          false, -29.1678, -51.1794),
  c("pelotas",             "Pelotas",             "RS", "Rio Grande do Sul","BR", "Sul",          false, -31.7649, -52.3376),
  c("canoas",              "Canoas",              "RS", "Rio Grande do Sul","BR", "Sul",          false, -29.9214, -51.1834),
  c("santa-maria",         "Santa Maria",         "RS", "Rio Grande do Sul","BR", "Sul",          false, -29.6842, -53.8069),
  c("gramado",             "Gramado",             "RS", "Rio Grande do Sul","BR", "Sul",          false, -29.3781, -50.8760),
  // SC
  c("joinville",           "Joinville",           "SC", "Santa Catarina",   "BR", "Sul",          false, -26.3044, -48.8456),
  c("blumenau",            "Blumenau",            "SC", "Santa Catarina",   "BR", "Sul",          false, -26.9155, -49.0710),
  c("chapeco",             "Chapecó",             "SC", "Santa Catarina",   "BR", "Sul",          false, -27.1006, -52.6156),
  c("balneario-camboriu",  "Balneário Camboriú",  "SC", "Santa Catarina",   "BR", "Sul",          false, -26.9906, -48.6349),
  c("criciuma",            "Criciúma",            "SC", "Santa Catarina",   "BR", "Sul",          false, -28.6774, -49.3703),
  // SE
  c("nossa-senhora-socorro","Nossa Senhora do Socorro","SE","Sergipe",      "BR", "Nordeste",     false, -10.8547, -37.1263),
  c("lagarto",             "Lagarto",             "SE", "Sergipe",          "BR", "Nordeste",     false, -10.9172, -37.6497),
  // SP
  c("campinas",            "Campinas",            "SP", "São Paulo",        "BR", "Sudeste",      false, -22.9099, -47.0626),
  c("santo-andre",         "Santo André",         "SP", "São Paulo",        "BR", "Sudeste",      false, -23.6528, -46.5311),
  c("sao-bernardo-campo",  "São Bernardo do Campo","SP","São Paulo",        "BR", "Sudeste",      false, -23.6944, -46.5654),
  c("sao-jose-campos",     "São José dos Campos", "SP", "São Paulo",        "BR", "Sudeste",      false, -23.2237, -45.9009),
  c("ribeirao-preto",      "Ribeirão Preto",      "SP", "São Paulo",        "BR", "Sudeste",      false, -21.1704, -47.8103),
  c("sorocaba",            "Sorocaba",            "SP", "São Paulo",        "BR", "Sudeste",      false, -23.5015, -47.4526),
  c("santos",              "Santos",              "SP", "São Paulo",        "BR", "Sudeste",      false, -23.9535, -46.3320),
  c("guarulhos",           "Guarulhos",           "SP", "São Paulo",        "BR", "Sudeste",      false, -23.4538, -46.5333),
  c("osasco",              "Osasco",              "SP", "São Paulo",        "BR", "Sudeste",      false, -23.5324, -46.7917),
  c("bauru",               "Bauru",               "SP", "São Paulo",        "BR", "Sudeste",      false, -22.3145, -49.0605),
  // TO
  c("araguaina",           "Araguaína",           "TO", "Tocantins",        "BR", "Norte",        false, -7.1911,  -48.2072),
  c("gurupi",              "Gurupi",              "TO", "Tocantins",        "BR", "Norte",        false, -11.7288, -49.0684),
];

// ------------ Portugal: capital + distritos + cidades relevantes ------------
const PT_CITIES = [
  c("lisboa",       "Lisboa",       "LX", "Lisboa",         "PT", "Portugal", true,  38.7223,  -9.1393),
  c("porto",        "Porto",        "PO", "Porto",          "PT", "Portugal", false, 41.1579,  -8.6291),
  c("algarve",      "Algarve",      "FA", "Faro",           "PT", "Portugal", false, 37.0194,  -7.9304),
  c("aveiro",       "Aveiro",       "AV", "Aveiro",         "PT", "Portugal", false, 40.6405,  -8.6538),
  c("leiria",       "Leiria",       "LE", "Leiria",         "PT", "Portugal", false, 39.7477,  -8.8071),
  c("braga",        "Braga",        "BR", "Braga",          "PT", "Portugal", false, 41.5454,  -8.4265),
  c("coimbra",      "Coimbra",      "CO", "Coimbra",        "PT", "Portugal", false, 40.2033,  -8.4103),
  c("faro",         "Faro",         "FA", "Faro",           "PT", "Portugal", false, 37.0194,  -7.9304),
  c("viseu",        "Viseu",        "VI", "Viseu",          "PT", "Portugal", false, 40.6566,  -7.9122),
  c("evora",        "Évora",        "EV", "Évora",          "PT", "Portugal", false, 38.5713,  -7.9135),
  c("setubal",      "Setúbal",      "SE", "Setúbal",        "PT", "Portugal", false, 38.5244,  -8.8882),
  c("santarem",     "Santarém",     "SA", "Santarém",       "PT", "Portugal", false, 39.2367,  -8.6858),
  c("beja",         "Beja",         "BE", "Beja",           "PT", "Portugal", false, 38.0150,  -7.8632),
  c("braganca",     "Bragança",     "BG", "Bragança",       "PT", "Portugal", false, 41.8071,  -6.7591),
  c("castelo-branco","Castelo Branco","CB","Castelo Branco","PT", "Portugal", false, 39.8203,  -7.4913),
  c("guarda",       "Guarda",       "GU", "Guarda",         "PT", "Portugal", false, 40.5372,  -7.2683),
  c("portalegre",   "Portalegre",   "PT", "Portalegre",     "PT", "Portugal", false, 39.2969,  -7.4283),
  c("viana-do-castelo","Viana do Castelo","VC","Viana do Castelo","PT","Portugal",false,41.6947,-8.8314),
  c("vila-real",    "Vila Real",    "VR", "Vila Real",      "PT", "Portugal", false, 41.3006,  -7.7441),
  c("funchal",      "Funchal",      "MA", "Madeira",        "PT", "Portugal", false, 32.6669, -16.9241),
  c("ponta-delgada","Ponta Delgada","AC", "Açores",         "PT", "Portugal", false, 37.7412, -25.6756),
];

// ------------ Paraguay ------------
const PY_CITIES = [
  c("assuncao",         "Assunção",           "AS", "Asunción",           "PY", "Paraguay", true,  -25.2637, -57.5759),
  c("ciudad-del-este",  "Ciudad del Este",    "AE", "Alto Paraná",        "PY", "Paraguay", false, -25.5163, -54.6111),
  c("encarnacion",      "Encarnación",        "IT", "Itapúa",             "PY", "Paraguay", false, -27.3306, -55.8664),
  c("san-lorenzo",      "San Lorenzo",        "CE", "Central",            "PY", "Paraguay", false, -25.3419, -57.5089),
  c("luque",            "Luque",              "CE", "Central",            "PY", "Paraguay", false, -25.2695, -57.4864),
  c("capiata",          "Capiatá",            "CE", "Central",            "PY", "Paraguay", false, -25.3549, -57.4460),
];

export const CITIES = [...BR_CAPITALS, ...BR_MAIN_CITIES, ...PT_CITIES, ...PY_CITIES];

export const findCityBySlug = (slug) => CITIES.find((x) => x.slug === (slug || "").toLowerCase()) || null;

/** Slugs válidos como Set — usado no roteamento para short-circuit em 1 lookup. */
export const CITY_SLUG_SET = new Set(CITIES.map((x) => x.slug));

export const CITIES_BY_COUNTRY = {
  BR: CITIES.filter((x) => x.country === "BR"),
  PT: CITIES.filter((x) => x.country === "PT"),
  PY: CITIES.filter((x) => x.country === "PY"),
};
