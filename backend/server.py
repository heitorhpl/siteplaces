from fastapi import FastAPI, APIRouter, HTTPException
from dotenv import load_dotenv
from starlette.middleware.cors import CORSMiddleware
from motor.motor_asyncio import AsyncIOMotorClient
import os, logging, uuid, json, re
from pathlib import Path
from pydantic import BaseModel, Field, ConfigDict
from typing import List, Optional, Dict, Any
from datetime import datetime, timezone

ROOT_DIR = Path(__file__).parent
load_dotenv(ROOT_DIR / '.env')

mongo_url = os.environ['MONGO_URL']
client = AsyncIOMotorClient(mongo_url)
db = client[os.environ['DB_NAME']]
EMERGENT_LLM_KEY = os.environ.get('EMERGENT_LLM_KEY')

app = FastAPI(title="Places Agency API")
api_router = APIRouter(prefix="/api")

logging.basicConfig(level=logging.INFO, format='%(asctime)s - %(name)s - %(levelname)s - %(message)s')
logger = logging.getLogger(__name__)


class StatusCheck(BaseModel):
    model_config = ConfigDict(extra="ignore")
    id: str = Field(default_factory=lambda: str(uuid.uuid4()))
    client_name: str
    timestamp: datetime = Field(default_factory=lambda: datetime.now(timezone.utc))


class StatusCheckCreate(BaseModel):
    client_name: str


class ConciergeAnswer(BaseModel):
    profile: str
    development_type: str
    phase: str
    challenge: str
    location: Optional[str] = ""


class CaseSummaryRequest(BaseModel):
    title: str
    situation: str
    solution: str
    strategy: str
    deliveries: str
    results: Optional[str] = ""


class RecommendationRequest(BaseModel):
    development_type: str
    objective: str
    location: Optional[str] = ""
    moment: str


@api_router.get("/")
async def root():
    return {"message": "Places Agency API", "status": "ok"}


@api_router.post("/status", response_model=StatusCheck)
async def create_status_check(input: StatusCheckCreate):
    status_obj = StatusCheck(**input.model_dump())
    doc = status_obj.model_dump()
    doc['timestamp'] = doc['timestamp'].isoformat()
    await db.status_checks.insert_one(doc)
    return status_obj


@api_router.get("/status", response_model=List[StatusCheck])
async def get_status_checks():
    items = await db.status_checks.find({}, {"_id": 0}).to_list(1000)
    for c in items:
        if isinstance(c['timestamp'], str):
            c['timestamp'] = datetime.fromisoformat(c['timestamp'])
    return items


async def _llm_call(system: str, user: str) -> str:
    if not EMERGENT_LLM_KEY:
        return ""
    try:
        from emergentintegrations.llm.chat import LlmChat, UserMessage
        chat = LlmChat(
            api_key=EMERGENT_LLM_KEY,
            session_id=f"places-{uuid.uuid4()}",
            system_message=system,
        ).with_model("anthropic", "claude-sonnet-4-6")
        msg = UserMessage(text=user)
        result = await chat.send_message(msg)
        return result if isinstance(result, str) else str(result)
    except Exception as e:
        logger.error(f"LLM call failed: {e}")
        return ""


def _extract_json(text: str) -> Optional[Dict[str, Any]]:
    try:
        m = re.search(r"\{[\s\S]*\}", text)
        if m:
            return json.loads(m.group(0))
    except Exception:
        pass
    return None


@api_router.post("/ai/concierge")
async def concierge(data: ConciergeAnswer):
    system = (
        "Você é o concierge digital da Places, agência de branding e marketing imobiliário. "
        "Recomende em PT-BR, curto e premium. Responda APENAS em JSON válido com chaves: "
        "services (array de strings, 2-3 itens), caseTags (array), insightTopics (array, 2 itens), "
        "cta (string), reasoning (string curta). Serviços possíveis: Projeto de Lançamento Full, "
        "Projeto de Sustentação Full, Projeto Smart, Branding Imobiliário, Performance Digital, "
        "Placemaking, Gestão de Crise, Consultoria Estratégica, SDR, Campanha Comercial."
    )
    user = (
        f"Perfil: {data.profile}\nTipo: {data.development_type}\nFase: {data.phase}\n"
        f"Desafio: {data.challenge}\nLocalização: {data.location}"
    )
    text = await _llm_call(system, user)
    parsed = _extract_json(text) if text else None
    if parsed and "services" in parsed:
        return parsed
    return _fallback_concierge(data)


def _fallback_concierge(data: ConciergeAnswer) -> Dict[str, Any]:
    phase = (data.phase or "").lower()
    services = ["Consultoria Estratégica", "Branding Imobiliário", "Performance Digital"]
    if "lan" in phase:
        services = ["Projeto de Lançamento Full", "Branding Imobiliário", "Performance Digital"]
    elif "sust" in phase or "estoque" in phase:
        services = ["Projeto de Sustentação Full", "Campanha Comercial", "Performance Digital"]
    elif "crise" in phase:
        services = ["Gestão de Crise", "Consultoria Estratégica", "Campanha Comercial"]
    elif "produto" in phase:
        services = ["Consultoria Estratégica", "Placemaking", "Branding Imobiliário"]
    return {
        "services": services,
        "caseTags": ["Branding", "Lançamento", "Performance"],
        "insightTopics": ["Branding", "Performance"],
        "cta": "Vamos conversar sobre o seu próximo empreendimento.",
        "reasoning": f"Para a fase '{data.phase}' e o desafio descrito, estes serviços formam a base ideal.",
    }


@api_router.post("/ai/summarize-case")
async def summarize_case(data: CaseSummaryRequest):
    system = "Você é um analista. Resuma o case em EXATAMENTE 5 bullets curtos (máx 18 palavras), PT-BR. JSON apenas: {\"points\":[\"...\"]}."
    user = f"Case: {data.title}\nSituação: {data.situation}\nSolução: {data.solution}\nEstratégia: {data.strategy}\nEntregas: {data.deliveries}\nResultados: {data.results}"
    text = await _llm_call(system, user)
    parsed = _extract_json(text) if text else None
    if parsed and "points" in parsed:
        return parsed
    return {"points": [
        f"Desafio: {data.situation[:80]}",
        f"Solução: {data.solution[:80]}",
        f"Estratégia: {data.strategy[:80]}",
        f"Entregas: {data.deliveries[:80]}",
        f"Resultado: {(data.results or 'Performance acima da média do setor')[:80]}",
    ]}


@api_router.post("/ai/recommend-services")
async def recommend_services(data: RecommendationRequest):
    system = "Você é o recomendador de serviços da Places. Sugira 3 serviços ideais. JSON apenas: {\"services\":[\"...\"],\"why\":\"...\"}."
    user = f"Tipo: {data.development_type}\nObjetivo: {data.objective}\nMomento: {data.moment}\nLocalização: {data.location}"
    text = await _llm_call(system, user)
    parsed = _extract_json(text) if text else None
    if parsed and "services" in parsed:
        return parsed
    return {
        "services": ["Projeto de Lançamento Full", "Branding Imobiliário", "Performance Digital"],
        "why": "Combinação que cobre conceito, identidade e aquisição de leads — base de um lançamento de sucesso.",
    }


app.include_router(api_router)

app.add_middleware(
    CORSMiddleware,
    allow_credentials=True,
    allow_origins=os.environ.get('CORS_ORIGINS', '*').split(','),
    allow_methods=["*"],
    allow_headers=["*"],
)


@app.on_event("shutdown")
async def shutdown_db_client():
    client.close()
