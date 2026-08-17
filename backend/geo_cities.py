"""
Geo-SEO cities — mirror of /app/frontend/src/data/cities.js (slug + name only).
Kept in sync manually because sitemap.xml + LP redirect logic need city slugs
server-side. Update BOTH files when adding/removing cities.
"""

# Only slugs are needed server-side. Full metadata lives in the JS file.
CITY_SLUGS = [
    # Brasil — capitais
    "aracaju", "belem", "belo-horizonte", "boa-vista", "brasilia", "campo-grande",
    "cuiaba", "curitiba", "florianopolis", "fortaleza", "goiania", "joao-pessoa",
    "macapa", "maceio", "manaus", "natal", "palmas", "porto-alegre", "porto-velho",
    "recife", "rio-branco", "rio-de-janeiro", "salvador", "sao-luis", "sao-paulo",
    "teresina", "vitoria",
    # Brasil — cidades relevantes
    "cruzeiro-do-sul", "arapiraca", "palmeira-dos-indios", "parintins", "itacoatiara",
    "santana", "feira-de-santana", "vitoria-da-conquista", "ilheus", "juazeiro",
    "camacari", "caucaia", "juazeiro-do-norte", "sobral", "maracanau", "crato",
    "vila-velha", "serra", "cariacica", "cachoeiro-itapemirim", "linhares", "anapolis",
    "aparecida-de-goiania", "rio-verde", "caldas-novas", "luziania", "imperatriz",
    "caxias", "uberlandia", "uberaba", "juiz-de-fora", "contagem", "betim",
    "montes-claros", "ipatinga", "dourados", "tres-lagoas", "corumba", "sinop",
    "varzea-grande", "rondonopolis", "caceres", "tangara-da-serra", "ananindeua",
    "santarem", "maraba", "campina-grande", "santa-rita", "olinda",
    "jaboatao-guararapes", "caruaru", "petrolina", "parnaiba", "londrina", "maringa",
    "cascavel", "ponta-grossa", "foz-do-iguacu", "niteroi", "nova-iguacu",
    "duque-de-caxias", "sao-goncalo", "campos-goytacazes", "petropolis", "mossoro",
    "parnamirim", "ji-parana", "ariquemes", "pacaraima", "caxias-do-sul", "pelotas",
    "canoas", "santa-maria", "gramado", "joinville", "blumenau", "chapeco",
    "balneario-camboriu", "criciuma", "nossa-senhora-socorro", "lagarto", "campinas",
    "santo-andre", "sao-bernardo-campo", "sao-jose-campos", "ribeirao-preto",
    "sorocaba", "santos", "guarulhos", "osasco", "bauru", "araguaina", "gurupi",
    # Portugal
    "lisboa", "porto", "algarve", "aveiro", "leiria", "braga", "coimbra", "faro",
    "viseu", "evora", "setubal", "santarem", "beja", "braganca", "castelo-branco",
    "guarda", "portalegre", "viana-do-castelo", "vila-real", "funchal", "ponta-delgada",
    # Paraguay
    "assuncao", "ciudad-del-este", "encarnacion", "san-lorenzo", "luque", "capiata",
]
