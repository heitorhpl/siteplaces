"""
Client Area — API completa para portal do cliente.

Rotas prefixadas com /api/client/*
Dual-auth:
  1. JWT custom (email/senha) — clientes cadastrados pelo admin no CMS
  2. Emergent Google Auth — clientes com cadastro prévio (email whitelisted)

MongoDB collections usadas:
  cms_clients_auth           — usuários (cliente)
  cms_client_sessions        — sessões Google auth (compartilhada com admin)
  cms_client_login_attempts  — brute-force protection
  cms_client_products        — imóveis (produtos imobiliários)
  cms_client_campaigns       — campanhas por produto
  cms_client_documents       — repositório de documentos
  cms_client_financials      — histórico financeiro (pagamentos, vendas, investimento)
  cms_client_demands         — briefings enviados via botão DEMANDAR
  cms_client_briefing_types  — CMS: departamentos, frentes, tipos de peça (dinâmico)
  cms_client_timeline_events — eventos da linha do tempo por campanha
  cms_client_hector_chats    — histórico do bot Hector
  cms_client_integrations    — configuração das integrações externas
"""
from fastapi import APIRouter, HTTPException, Request, Response, Depends, Cookie, Header, Query, UploadFile, File
from typing import Optional, Dict, Any, List
from pydantic import BaseModel, Field
from datetime import datetime, timezone, timedelta
from motor.motor_asyncio import AsyncIOMotorDatabase
import os, uuid, bcrypt, jwt, re, requests, logging

logger = logging.getLogger(__name__)

router = APIRouter(prefix="/api/client")

JWT_ALGORITHM = "HS256"
ACCESS_TOKEN_TTL_MIN = 60 * 24 * 7  # 7 days
EMERGENT_AUTH_URL = "https://demobackend.emergentagent.com/auth/v1/env/oauth/session-data"


def _secret() -> str:
    return os.environ["CLIENT_JWT_SECRET"]


# ================ HASHING / TOKENS ================
def hash_password(password: str) -> str:
    return bcrypt.hashpw(password.encode("utf-8"), bcrypt.gensalt()).decode("utf-8")


def verify_password(plain: str, hashed: str) -> bool:
    try:
        return bcrypt.checkpw(plain.encode("utf-8"), hashed.encode("utf-8"))
    except Exception:
        return False


def create_access_token(user_id: str, email: str) -> str:
    payload = {
        "sub": user_id, "email": email,
        "exp": datetime.now(timezone.utc) + timedelta(minutes=ACCESS_TOKEN_TTL_MIN),
        "type": "client_access",
    }
    return jwt.encode(payload, _secret(), algorithm=JWT_ALGORITHM)


# ================ AUTH DEPS ================
async def effective_identity(db: AsyncIOMotorDatabase, user: Dict) -> Dict:
    """Usuário convidado para a conta da empresa enxerga os dados da conta, mas
    continua assinando com o próprio nome — aprovação e demanda têm dono."""
    parent_id = user.get("parent_client_id")
    if not parent_id:
        return user
    parent = await db.cms_clients_auth.find_one(
        {"id": parent_id, "is_deleted": {"$ne": True}}, {"_id": 0, "password_hash": 0}
    )
    if not parent:
        return user
    return {
        **parent,
        "email": user["email"],
        "name": user.get("name") or parent.get("name"),
        "picture": user.get("picture") or parent.get("picture"),
        "account_role": user.get("account_role") or "Usuário da conta",
        "member_id": user["id"],
        "is_member": True,
    }


async def get_current_client_from_db(db: AsyncIOMotorDatabase, request: Request) -> Dict:
    # 1) JWT cookie
    token = request.cookies.get("client_access_token")
    if not token:
        auth = request.headers.get("Authorization", "")
        if auth.startswith("Bearer "):
            token = auth[7:]
    if token:
        try:
            payload = jwt.decode(token, _secret(), algorithms=[JWT_ALGORITHM])
            if payload.get("type") == "client_access":
                user = await db.cms_clients_auth.find_one(
                    {"id": payload["sub"], "is_active": {"$ne": False}}, {"_id": 0, "password_hash": 0}
                )
                if user:
                    return await effective_identity(db, user)
        except jwt.ExpiredSignatureError:
            raise HTTPException(401, "Sessão expirada")
        except jwt.InvalidTokenError:
            pass  # fall through to google session

    # 2) Google session cookie (shared with admin cookie name to allow SSO if user has both)
    google_token = request.cookies.get("client_session_token")
    if google_token:
        sess = await db.cms_client_sessions.find_one({"session_token": google_token}, {"_id": 0})
        if sess:
            exp = sess.get("expires_at")
            if isinstance(exp, str):
                exp = datetime.fromisoformat(exp)
            if exp.tzinfo is None:
                exp = exp.replace(tzinfo=timezone.utc)
            if exp > datetime.now(timezone.utc):
                user = await db.cms_clients_auth.find_one(
                    {"email": sess["email"].lower(), "is_active": {"$ne": False}}, {"_id": 0, "password_hash": 0}
                )
                if user:
                    return await effective_identity(db, user)

    raise HTTPException(401, "Não autenticado")


def make_get_current_client(db: AsyncIOMotorDatabase):
    async def dep(request: Request) -> Dict:
        return await get_current_client_from_db(db, request)
    return dep


# ================ PYDANTIC MODELS ================
class ClientRegister(BaseModel):
    email: str
    password: Optional[str] = None
    name: str = ""
    company: str = ""  # incorporadora
    phone: str = ""
    responsible_am: str = ""  # atendimento responsável
    client_since: Optional[str] = None  # ISO date
    is_active: bool = True


class ClientLogin(BaseModel):
    email: str
    password: str


class ClientUpdate(BaseModel):
    name: Optional[str] = None
    company: Optional[str] = None
    phone: Optional[str] = None
    responsible_am: Optional[str] = None
    client_since: Optional[str] = None
    is_active: Optional[bool] = None
    new_password: Optional[str] = None
    features: Optional[Dict[str, bool]] = None


class GoogleSessionRequest(BaseModel):
    session_id: str


class DemandCreate(BaseModel):
    kind: Optional[str] = None
    campaign_id: Optional[str] = None
    contract_id: Optional[str] = None
    product_id: Optional[str] = None
    department: str = ""
    work_front: str = ""
    piece_type: str = ""
    objectives: str = ""
    formats: str = ""
    budget: str = ""
    prohibitions: str = ""
    obligations: str = ""
    references: str = ""
    structure: str = ""
    description: str = ""
    desired_deadline: Optional[str] = None
    custom_fields: Dict[str, Any] = Field(default_factory=dict)


class HectorMessage(BaseModel):
    message: str
    session_id: Optional[str] = None


# ================ HELPERS ================
def _now_iso() -> str:
    return datetime.now(timezone.utc).isoformat()


def _cookie_kwargs():
    return dict(httponly=True, secure=True, samesite="none", path="/", max_age=ACCESS_TOKEN_TTL_MIN * 60)


# ================ ADMIN-SIDE ROUTES (for CMS) ================
# These are registered on the *admin* router but exposed here for organization.
def register_admin_client_routes(admin_router: APIRouter, db: AsyncIOMotorDatabase, get_current_admin):
    @admin_router.get("/clients-auth")
    async def list_clients(user: Dict = Depends(get_current_admin)):
        items = await db.cms_clients_auth.find(
            {"is_deleted": {"$ne": True}}, {"_id": 0, "password_hash": 0}
        ).sort("created_at", -1).to_list(500)
        return items

    @admin_router.post("/clients-auth")
    async def create_client(payload: ClientRegister, user: Dict = Depends(get_current_admin)):
        email = payload.email.lower().strip()
        if not email or "@" not in email:
            raise HTTPException(400, "Email inválido")
        existing = await db.cms_clients_auth.find_one({"email": email}, {"_id": 0})
        if existing:
            raise HTTPException(400, "Email já cadastrado")
        doc = payload.model_dump()
        doc["email"] = email
        doc["id"] = f"cli_{uuid.uuid4().hex[:12]}"
        if payload.password:
            doc["password_hash"] = hash_password(payload.password)
        doc.pop("password", None)
        doc["created_at"] = _now_iso()
        doc["created_by"] = user.get("email")
        doc["is_active"] = payload.is_active
        doc["is_deleted"] = False
        await db.cms_clients_auth.insert_one(doc)
        out = {k: v for k, v in doc.items() if k not in ("_id", "password_hash")}
        return out

    @admin_router.put("/clients-auth/{client_id}")
    async def update_client(client_id: str, payload: ClientUpdate, user: Dict = Depends(get_current_admin)):
        updates = {k: v for k, v in payload.model_dump(exclude_none=True).items() if k != "new_password"}
        if payload.new_password:
            updates["password_hash"] = hash_password(payload.new_password)
        updates["updated_at"] = _now_iso()
        updates["updated_by"] = user.get("email")
        r = await db.cms_clients_auth.update_one({"id": client_id}, {"$set": updates})
        if not r.matched_count:
            raise HTTPException(404, "Cliente não encontrado")
        out = await db.cms_clients_auth.find_one({"id": client_id}, {"_id": 0, "password_hash": 0})
        return out

    @admin_router.get("/clients-auth/{client_id}/users")
    async def list_account_users(client_id: str, user: Dict = Depends(get_current_admin)):
        owner = await db.cms_clients_auth.find_one(
            {"id": client_id, "is_deleted": {"$ne": True}}, {"_id": 0, "password_hash": 0}
        )
        if not owner:
            raise HTTPException(404, "Conta não encontrada")
        members = await db.cms_clients_auth.find(
            {"parent_client_id": client_id, "is_deleted": {"$ne": True}}, {"_id": 0, "password_hash": 0}
        ).sort("created_at", 1).to_list(100)
        return {"owner": owner, "users": members}

    @admin_router.post("/clients-auth/{client_id}/users")
    async def add_account_user(client_id: str, payload: Dict[str, Any], user: Dict = Depends(get_current_admin)):
        owner = await db.cms_clients_auth.find_one({"id": client_id, "is_deleted": {"$ne": True}}, {"_id": 0})
        if not owner:
            raise HTTPException(404, "Conta não encontrada")
        email = (payload.get("email") or "").lower().strip()
        if not email or "@" not in email:
            raise HTTPException(400, "Email inválido")
        if await db.cms_clients_auth.find_one({"email": email, "is_deleted": {"$ne": True}}):
            raise HTTPException(400, "Este e-mail já tem acesso em alguma conta")
        doc = {
            "id": f"cli_{uuid.uuid4().hex[:12]}",
            "email": email,
            "name": payload.get("name") or "",
            "company": owner.get("company") or "",
            "phone": payload.get("phone") or "",
            "account_role": payload.get("account_role") or "Usuário da conta",
            "parent_client_id": client_id,
            "is_active": True, "is_deleted": False,
            "created_at": _now_iso(), "created_by": user.get("email"),
        }
        if payload.get("password"):
            doc["password_hash"] = hash_password(payload["password"])
        await db.cms_clients_auth.insert_one(dict(doc))
        return {k: v for k, v in doc.items() if k not in ("_id", "password_hash")}

    @admin_router.delete("/clients-auth/users/{member_id}")
    async def remove_account_user(member_id: str, user: Dict = Depends(get_current_admin)):
        await db.cms_clients_auth.update_one(
            {"id": member_id, "parent_client_id": {"$exists": True}},
            {"$set": {"is_deleted": True, "is_active": False, "deleted_at": _now_iso()}},
        )
        return {"ok": True}

    @admin_router.delete("/clients-auth/{client_id}")
    async def delete_client(client_id: str, user: Dict = Depends(get_current_admin)):
        await db.cms_clients_auth.update_one({"id": client_id}, {"$set": {"is_deleted": True, "deleted_at": _now_iso()}})
        return {"ok": True}

    # Products (imóveis) — CMS side, but scoped by client_id
    @admin_router.get("/client-products")
    async def list_products(client_id: Optional[str] = None, user: Dict = Depends(get_current_admin)):
        q = {"is_deleted": {"$ne": True}}
        if client_id:
            q["client_id"] = client_id
        return await db.cms_client_products.find(q, {"_id": 0}).sort("created_at", -1).to_list(500)

    @admin_router.post("/client-products")
    async def create_product(payload: Dict[str, Any], user: Dict = Depends(get_current_admin)):
        payload["id"] = payload.get("id") or f"prod_{uuid.uuid4().hex[:12]}"
        payload["created_at"] = _now_iso()
        payload["is_deleted"] = False
        await db.cms_client_products.insert_one(payload)
        payload.pop("_id", None)
        return payload

    @admin_router.put("/client-products/{pid}")
    async def update_product(pid: str, payload: Dict[str, Any], user: Dict = Depends(get_current_admin)):
        payload.pop("_id", None)
        payload["updated_at"] = _now_iso()
        r = await db.cms_client_products.update_one({"id": pid}, {"$set": payload})
        if not r.matched_count:
            raise HTTPException(404, "Produto não encontrado")
        return await db.cms_client_products.find_one({"id": pid}, {"_id": 0})

    @admin_router.delete("/client-products/{pid}")
    async def delete_product(pid: str, user: Dict = Depends(get_current_admin)):
        await db.cms_client_products.update_one({"id": pid}, {"$set": {"is_deleted": True}})
        return {"ok": True}

    # Campaigns
    @admin_router.get("/client-campaigns")
    async def list_campaigns(client_id: Optional[str] = None, product_id: Optional[str] = None, user: Dict = Depends(get_current_admin)):
        q = {"is_deleted": {"$ne": True}}
        if client_id: q["client_id"] = client_id
        if product_id: q["product_id"] = product_id
        return await db.cms_client_campaigns.find(q, {"_id": 0}).sort("created_at", -1).to_list(500)

    async def _validate_campaign_contract(payload: Dict[str, Any]):
        """Campanha vive dentro de um contrato que cubra o produto dela."""
        contract_id = payload.get("contract_id")
        if not contract_id:
            return
        from contracts import contract_covers
        contract = await db.cms_client_contracts.find_one({"id": contract_id, "is_deleted": {"$ne": True}}, {"_id": 0})
        if not contract:
            raise HTTPException(400, "Contrato não encontrado")
        product_id = payload.get("product_id")
        if product_id and not contract_covers(contract, product_id):
            raise HTTPException(400, "Este contrato não cobre o produto escolhido. Escolha o contrato do produto ou deixe a campanha sem contrato.")

    @admin_router.post("/client-campaigns")
    async def create_campaign(payload: Dict[str, Any], user: Dict = Depends(get_current_admin)):
        await _validate_campaign_contract(payload)
        payload["id"] = payload.get("id") or f"camp_{uuid.uuid4().hex[:12]}"
        payload["created_at"] = _now_iso()
        payload["is_deleted"] = False
        await db.cms_client_campaigns.insert_one(payload)
        payload.pop("_id", None)
        return payload

    @admin_router.put("/client-campaigns/{cid}")
    async def update_campaign(cid: str, payload: Dict[str, Any], user: Dict = Depends(get_current_admin)):
        await _validate_campaign_contract(payload)
        payload.pop("_id", None)
        payload["updated_at"] = _now_iso()
        r = await db.cms_client_campaigns.update_one({"id": cid}, {"$set": payload})
        if not r.matched_count:
            raise HTTPException(404, "Campanha não encontrada")
        return await db.cms_client_campaigns.find_one({"id": cid}, {"_id": 0})

    @admin_router.delete("/client-campaigns/{cid}")
    async def delete_campaign(cid: str, user: Dict = Depends(get_current_admin)):
        await db.cms_client_campaigns.update_one({"id": cid}, {"$set": {"is_deleted": True}})
        return {"ok": True}

    # Documents
    @admin_router.get("/client-documents")
    async def list_documents(client_id: Optional[str] = None, product_id: Optional[str] = None, campaign_id: Optional[str] = None, category: Optional[str] = None, user: Dict = Depends(get_current_admin)):
        q = {"is_deleted": {"$ne": True}}
        if client_id: q["client_id"] = client_id
        if product_id: q["product_id"] = product_id
        if campaign_id: q["campaign_id"] = campaign_id
        if category: q["category"] = category
        return await db.cms_client_documents.find(q, {"_id": 0}).sort("created_at", -1).to_list(1000)

    @admin_router.post("/client-documents")
    async def create_document(payload: Dict[str, Any], user: Dict = Depends(get_current_admin)):
        payload["id"] = payload.get("id") or f"doc_{uuid.uuid4().hex[:12]}"
        payload["created_at"] = _now_iso()
        payload["is_deleted"] = False
        await db.cms_client_documents.insert_one(payload)
        payload.pop("_id", None)
        return payload

    @admin_router.put("/client-documents/{did}")
    async def update_document(did: str, payload: Dict[str, Any], user: Dict = Depends(get_current_admin)):
        payload.pop("_id", None)
        payload["updated_at"] = _now_iso()
        r = await db.cms_client_documents.update_one({"id": did}, {"$set": payload})
        if not r.matched_count:
            raise HTTPException(404)
        return await db.cms_client_documents.find_one({"id": did}, {"_id": 0})

    @admin_router.delete("/client-documents/{did}")
    async def delete_document(did: str, user: Dict = Depends(get_current_admin)):
        await db.cms_client_documents.update_one({"id": did}, {"$set": {"is_deleted": True}})
        return {"ok": True}

    # Financial entries
    @admin_router.get("/client-financials")
    async def list_financials(client_id: Optional[str] = None, product_id: Optional[str] = None, campaign_id: Optional[str] = None, kind: Optional[str] = None, user: Dict = Depends(get_current_admin)):
        q = {"is_deleted": {"$ne": True}}
        if client_id: q["client_id"] = client_id
        if product_id: q["product_id"] = product_id
        if campaign_id: q["campaign_id"] = campaign_id
        if kind: q["kind"] = kind
        return await db.cms_client_financials.find(q, {"_id": 0}).sort("date", -1).to_list(2000)

    @admin_router.post("/client-financials")
    async def create_financial(payload: Dict[str, Any], user: Dict = Depends(get_current_admin)):
        payload["id"] = payload.get("id") or f"fin_{uuid.uuid4().hex[:12]}"
        payload["created_at"] = _now_iso()
        payload["is_deleted"] = False
        await db.cms_client_financials.insert_one(payload)
        payload.pop("_id", None)
        return payload

    @admin_router.put("/client-financials/{fid}")
    async def update_financial(fid: str, payload: Dict[str, Any], user: Dict = Depends(get_current_admin)):
        payload.pop("_id", None)
        payload["updated_at"] = _now_iso()
        r = await db.cms_client_financials.update_one({"id": fid}, {"$set": payload})
        if not r.matched_count:
            raise HTTPException(404)
        return await db.cms_client_financials.find_one({"id": fid}, {"_id": 0})

    @admin_router.delete("/client-financials/{fid}")
    async def delete_financial(fid: str, user: Dict = Depends(get_current_admin)):
        await db.cms_client_financials.update_one({"id": fid}, {"$set": {"is_deleted": True}})
        return {"ok": True}

    # Timeline events per campaign
    @admin_router.get("/client-timeline")
    async def list_timeline(campaign_id: str, user: Dict = Depends(get_current_admin)):
        return await db.cms_client_timeline_events.find({"campaign_id": campaign_id, "is_deleted": {"$ne": True}}, {"_id": 0}).sort("order", 1).to_list(200)

    @admin_router.post("/client-timeline")
    async def create_timeline_event(payload: Dict[str, Any], user: Dict = Depends(get_current_admin)):
        payload["id"] = payload.get("id") or f"tl_{uuid.uuid4().hex[:12]}"
        payload["created_at"] = _now_iso()
        payload["is_deleted"] = False
        if "order" not in payload:
            payload["order"] = await db.cms_client_timeline_events.count_documents({"campaign_id": payload.get("campaign_id"), "is_deleted": {"$ne": True}})
        await db.cms_client_timeline_events.insert_one(payload)
        payload.pop("_id", None)
        return payload

    @admin_router.put("/client-timeline/{tid}")
    async def update_timeline(tid: str, payload: Dict[str, Any], user: Dict = Depends(get_current_admin)):
        payload.pop("_id", None)
        payload["updated_at"] = _now_iso()
        r = await db.cms_client_timeline_events.update_one({"id": tid}, {"$set": payload})
        if not r.matched_count:
            raise HTTPException(404)
        return await db.cms_client_timeline_events.find_one({"id": tid}, {"_id": 0})

    @admin_router.delete("/client-timeline/{tid}")
    async def delete_timeline(tid: str, user: Dict = Depends(get_current_admin)):
        await db.cms_client_timeline_events.update_one({"id": tid}, {"$set": {"is_deleted": True}})
        return {"ok": True}

    # Demands (briefings) — list all (admin)
    @admin_router.get("/client-demands")
    async def list_demands(client_id: Optional[str] = None, status: Optional[str] = None, user: Dict = Depends(get_current_admin)):
        q = {"is_deleted": {"$ne": True}}
        if client_id: q["client_id"] = client_id
        if status: q["status"] = status
        return await db.cms_client_demands.find(q, {"_id": 0}).sort("created_at", -1).to_list(1000)

    @admin_router.put("/client-demands/{did}")
    async def update_demand(did: str, payload: Dict[str, Any], user: Dict = Depends(get_current_admin)):
        payload.pop("_id", None)
        payload["updated_at"] = _now_iso()
        r = await db.cms_client_demands.update_one({"id": did}, {"$set": payload})
        if not r.matched_count:
            raise HTTPException(404)
        return await db.cms_client_demands.find_one({"id": did}, {"_id": 0})

    # ===================================================================
    # NPS Surveys
    # ===================================================================
    @admin_router.get("/client-nps")
    async def list_nps(client_id: Optional[str] = None, user: Dict = Depends(get_current_admin)):
        q = {"is_deleted": {"$ne": True}}
        if client_id: q["client_id"] = client_id
        return await db.cms_client_nps.find(q, {"_id": 0}).sort("created_at", -1).to_list(500)

    @admin_router.post("/client-nps")
    async def create_nps(payload: Dict[str, Any], user: Dict = Depends(get_current_admin)):
        payload["id"] = payload.get("id") or f"nps_{uuid.uuid4().hex[:12]}"
        payload["created_at"] = _now_iso()
        payload["is_deleted"] = False
        payload["status"] = payload.get("status") or "open"  # open|closed
        await db.cms_client_nps.insert_one(payload)
        payload.pop("_id", None)
        return payload

    @admin_router.put("/client-nps/{nid}")
    async def update_nps(nid: str, payload: Dict[str, Any], user: Dict = Depends(get_current_admin)):
        payload.pop("_id", None)
        payload["updated_at"] = _now_iso()
        r = await db.cms_client_nps.update_one({"id": nid}, {"$set": payload})
        if not r.matched_count:
            raise HTTPException(404)
        return await db.cms_client_nps.find_one({"id": nid}, {"_id": 0})

    @admin_router.delete("/client-nps/{nid}")
    async def delete_nps(nid: str, user: Dict = Depends(get_current_admin)):
        await db.cms_client_nps.update_one({"id": nid}, {"$set": {"is_deleted": True}})
        return {"ok": True}

    # ===================================================================
    # Talkie surveys — imported into cms_client_talkie
    # ===================================================================
    @admin_router.get("/client-talkie")
    async def list_talkie(client_id: Optional[str] = None, user: Dict = Depends(get_current_admin)):
        q = {"is_deleted": {"$ne": True}}
        if client_id: q["client_id"] = client_id
        return await db.cms_client_talkie.find(q, {"_id": 0}).sort("created_at", -1).to_list(500)

    @admin_router.post("/client-talkie")
    async def create_talkie(payload: Dict[str, Any], user: Dict = Depends(get_current_admin)):
        payload["id"] = payload.get("id") or f"tk_{uuid.uuid4().hex[:12]}"
        payload["created_at"] = _now_iso()
        payload["is_deleted"] = False
        await db.cms_client_talkie.insert_one(payload)
        payload.pop("_id", None)
        return payload

    @admin_router.put("/client-talkie/{tid}")
    async def update_talkie(tid: str, payload: Dict[str, Any], user: Dict = Depends(get_current_admin)):
        payload.pop("_id", None)
        payload["updated_at"] = _now_iso()
        r = await db.cms_client_talkie.update_one({"id": tid}, {"$set": payload})
        if not r.matched_count:
            raise HTTPException(404)
        return await db.cms_client_talkie.find_one({"id": tid}, {"_id": 0})

    @admin_router.delete("/client-talkie/{tid}")
    async def delete_talkie(tid: str, user: Dict = Depends(get_current_admin)):
        await db.cms_client_talkie.update_one({"id": tid}, {"$set": {"is_deleted": True}})
        return {"ok": True}

    # Delivery Archive folders
    @admin_router.get("/client-archive")
    async def list_archive(client_id: Optional[str] = None, user: Dict = Depends(get_current_admin)):
        q = {"is_deleted": {"$ne": True}}
        if client_id: q["client_id"] = client_id
        return await db.cms_client_archive.find(q, {"_id": 0}).sort("created_at", -1).to_list(500)

    @admin_router.post("/client-archive")
    async def create_archive(payload: Dict[str, Any], user: Dict = Depends(get_current_admin)):
        payload["id"] = payload.get("id") or f"arc_{uuid.uuid4().hex[:12]}"
        payload["created_at"] = _now_iso()
        payload["is_deleted"] = False
        await db.cms_client_archive.insert_one(payload)
        payload.pop("_id", None)
        return payload

    @admin_router.put("/client-archive/{aid}")
    async def update_archive(aid: str, payload: Dict[str, Any], user: Dict = Depends(get_current_admin)):
        payload.pop("_id", None)
        payload["updated_at"] = _now_iso()
        r = await db.cms_client_archive.update_one({"id": aid}, {"$set": payload})
        if not r.matched_count:
            raise HTTPException(404)
        return await db.cms_client_archive.find_one({"id": aid}, {"_id": 0})

    @admin_router.delete("/client-archive/{aid}")
    async def delete_archive(aid: str, user: Dict = Depends(get_current_admin)):
        await db.cms_client_archive.update_one({"id": aid}, {"$set": {"is_deleted": True}})
        return {"ok": True}


# ================ CLIENT ROUTES ================
def register_client_routes(db: AsyncIOMotorDatabase):
    """Register /api/client/* routes."""

    dep = make_get_current_client(db)

    @router.post("/auth/login")
    async def client_login(payload: ClientLogin, request: Request, response: Response):
        email = payload.email.lower().strip()
        # brute force check — use X-Forwarded-For (first hop) so K8s ingress doesn't split attempts
        fwd = request.headers.get("x-forwarded-for", "").split(",")[0].strip()
        ip = fwd or (request.client.host if request.client else "-")
        ident = f"{ip}:{email}"
        rec = await db.cms_client_login_attempts.find_one({"identifier": ident})
        if rec and rec.get("count", 0) >= 5:
            unlock = rec.get("locked_until")
            if unlock:
                if isinstance(unlock, str):
                    unlock = datetime.fromisoformat(unlock)
                if unlock.tzinfo is None:
                    unlock = unlock.replace(tzinfo=timezone.utc)
                if unlock > datetime.now(timezone.utc):
                    raise HTTPException(429, "Muitas tentativas. Tente novamente em alguns minutos.")

        user = await db.cms_clients_auth.find_one({"email": email, "is_active": {"$ne": False}, "is_deleted": {"$ne": True}}, {"_id": 0})
        if not user or not user.get("password_hash") or not verify_password(payload.password, user["password_hash"]):
            await db.cms_client_login_attempts.update_one(
                {"identifier": ident},
                {"$inc": {"count": 1}, "$set": {"locked_until": (datetime.now(timezone.utc) + timedelta(minutes=15)).isoformat()}},
                upsert=True,
            )
            raise HTTPException(401, "Email ou senha inválidos")

        # success — clear attempts
        await db.cms_client_login_attempts.delete_one({"identifier": ident})
        await db.cms_clients_auth.update_one({"id": user["id"]}, {"$set": {"last_login_at": _now_iso()}})

        token = create_access_token(user["id"], user["email"])
        response.set_cookie(key="client_access_token", value=token, **_cookie_kwargs())
        user.pop("password_hash", None)
        return {"user": user, "token": token}

    @router.post("/auth/google")
    async def client_google(payload: GoogleSessionRequest, request: Request, response: Response):
        r = requests.get(EMERGENT_AUTH_URL, headers={"X-Session-ID": payload.session_id}, timeout=15)
        if r.status_code != 200:
            raise HTTPException(401, "session_id inválido")
        data = r.json()
        email = (data.get("email") or "").lower()
        if not email:
            raise HTTPException(400, "Sem e-mail no perfil Google")

        user = await db.cms_clients_auth.find_one({"email": email, "is_deleted": {"$ne": True}}, {"_id": 0})
        if not user:
            # Auto-provisiona: cria conta cliente com dados do Google (senha vazia → só login via Google)
            new_id = f"cli_{uuid.uuid4().hex[:12]}"
            user = {
                "id": new_id, "email": email,
                "name": data.get("name") or "",
                "picture": data.get("picture"),
                "company": "", "phone": "",
                "created_at": _now_iso(), "is_active": True, "is_deleted": False,
                "provisioned_via": "google_auto",
            }
            await db.cms_clients_auth.insert_one({**user})

        await db.cms_clients_auth.update_one({"id": user["id"]}, {"$set": {"last_login_at": _now_iso(), "picture": data.get("picture")}})

        # Persist session (7d)
        expires_at = datetime.now(timezone.utc) + timedelta(days=7)
        await db.cms_client_sessions.insert_one({
            "session_token": data["session_token"], "email": email,
            "expires_at": expires_at.isoformat(), "created_at": _now_iso(),
        })
        response.set_cookie(key="client_session_token", value=data["session_token"], **_cookie_kwargs())
        user.pop("password_hash", None)
        return {"user": user}

    @router.post("/auth/logout")
    async def client_logout(response: Response, request: Request):
        google_token = request.cookies.get("client_session_token")
        if google_token:
            await db.cms_client_sessions.delete_one({"session_token": google_token})
        response.delete_cookie("client_access_token", path="/")
        response.delete_cookie("client_session_token", path="/")
        return {"ok": True}

    @router.get("/auth/me")
    async def client_me(user: Dict = Depends(dep)):
        return user

    @router.get("/account")
    async def client_account(user: Dict = Depends(dep)):
        """Quem mais tem acesso a esta conta — aparece na Visão Geral e no menu."""
        cid = user["id"]
        people = await db.cms_clients_auth.find(
            {"$or": [{"id": cid}, {"parent_client_id": cid}], "is_deleted": {"$ne": True}},
            {"_id": 0, "password_hash": 0},
        ).sort("created_at", 1).to_list(100)
        users = [{
            "name": p.get("name") or p.get("email"),
            "email": p.get("email"),
            "role": p.get("account_role") or ("Responsável pela conta" if p["id"] == cid else "Usuário da conta"),
            "is_owner": p["id"] == cid,
            "is_me": (p.get("email") or "").lower() == (user.get("email") or "").lower(),
            "last_login_at": p.get("last_login_at"),
        } for p in people]
        return {
            "company": user.get("company") or "",
            "responsible_am": user.get("responsible_am") or "",
            "client_since": user.get("client_since"),
            "users": users,
            "me": {"name": user.get("name"), "email": user.get("email"), "role": user.get("account_role") or "Responsável pela conta"},
        }

    # ---- Dashboard ----
    @router.get("/dashboard")
    async def client_dashboard(user: Dict = Depends(dep), campaign_id: Optional[str] = None, department: Optional[str] = None, period: Optional[str] = None):
        cid = user["id"]
        base_q = {"client_id": cid, "is_deleted": {"$ne": True}}
        if campaign_id:
            base_q["campaign_id"] = campaign_id

        # Aggregate stats from documents
        docs_q = {**base_q}
        if department: docs_q["department"] = department
        docs = await db.cms_client_documents.find(docs_q, {"_id": 0}).to_list(2000)

        def _count(cat):
            return sum(1 for d in docs if (d.get("category") or "").lower() == cat.lower())

        campaigns_total = await db.cms_client_campaigns.count_documents({**base_q})
        products_total = await db.cms_client_products.count_documents({"client_id": cid, "is_deleted": {"$ne": True}})

        # Financial aggregates
        fin_q = {**base_q}
        if department: fin_q["department"] = department
        fins = await db.cms_client_financials.find(fin_q, {"_id": 0}).to_list(5000)

        def _sum(kind: str, sub: Optional[str] = None):
            total = 0.0
            for f in fins:
                if (f.get("kind") or "").lower() != kind.lower(): continue
                if sub and (f.get("subcategory") or "").lower() != sub.lower(): continue
                try: total += float(f.get("amount") or 0)
                except (ValueError, TypeError): pass
            return total

        demands = await db.cms_client_demands.find({**base_q}, {"_id": 0}).to_list(2000)

        return {
            "counts": {
                "campaigns": campaigns_total,
                "products": products_total,
                "pieces_delivered": _count("Peça Entregue"),
                "plans": _count("Planejamento"),
                "leads": int(_sum("leads")),
                "budgets_prod": _count("Orçamento de Produção"),
                "budgets_prod_approved": _count("Orçamento Aprovado"),
                "media_quotes": _count("Cotação de Mídia"),
                "media_quotes_approved": _count("Cotação de Mídia Aprovada"),
                "meetings": _count("Reunião de Atendimento"),
                "demands_open": sum(1 for d in demands if (d.get("status") or "open") == "open"),
                "demands_done": sum(1 for d in demands if d.get("status") == "done"),
                "units_sold": int(_sum("units_sold")),
            },
            "financial": {
                "paid": _sum("payment"),
                "due": _sum("due"),
                "invested_media": _sum("invested", "midia"),
                "invested_paid_traffic": _sum("invested", "trafego_pago"),
                "invested_production_graphic": _sum("invested", "producao_grafica"),
                "invested_production_av": _sum("invested", "producao_av"),
                "invested_production_events": _sum("invested", "producao_eventos"),
                "invested_production_actions": _sum("invested", "producao_acoes"),
                "cpl_total": _sum("cpl"),
            },
            "user_summary": {
                "client_since": user.get("client_since"),
                "responsible_am": user.get("responsible_am"),
                "company": user.get("company"),
            },
        }

    @router.get("/products")
    async def client_products(user: Dict = Depends(dep)):
        return await db.cms_client_products.find({"client_id": user["id"], "is_deleted": {"$ne": True}}, {"_id": 0}).to_list(500)

    @router.get("/campaigns")
    async def client_campaigns(user: Dict = Depends(dep), product_id: Optional[str] = None,
                               contract_id: Optional[str] = None):
        q = {"client_id": user["id"], "is_deleted": {"$ne": True}}
        if product_id: q["product_id"] = product_id
        if contract_id: q["contract_id"] = contract_id
        return await db.cms_client_campaigns.find(q, {"_id": 0}).to_list(500)

    @router.get("/documents")
    async def client_documents(user: Dict = Depends(dep), product_id: Optional[str] = None, campaign_id: Optional[str] = None, category: Optional[str] = None):
        q = {"client_id": user["id"], "is_deleted": {"$ne": True}}
        if product_id: q["product_id"] = product_id
        if campaign_id: q["campaign_id"] = campaign_id
        if category: q["category"] = category
        return await db.cms_client_documents.find(q, {"_id": 0}).sort("created_at", -1).to_list(2000)

    @router.get("/financials")
    async def client_financials(user: Dict = Depends(dep), campaign_id: Optional[str] = None, department: Optional[str] = None):
        q = {"client_id": user["id"], "is_deleted": {"$ne": True}}
        if campaign_id: q["campaign_id"] = campaign_id
        if department: q["department"] = department
        return await db.cms_client_financials.find(q, {"_id": 0}).sort("date", -1).to_list(5000)

    @router.get("/timeline/{campaign_id}")
    async def client_timeline(campaign_id: str, user: Dict = Depends(dep)):
        # Sanity check ownership
        camp = await db.cms_client_campaigns.find_one({"id": campaign_id, "client_id": user["id"], "is_deleted": {"$ne": True}}, {"_id": 0})
        if not camp:
            raise HTTPException(404, "Campanha não encontrada")
        events = await db.cms_client_timeline_events.find({"campaign_id": campaign_id, "is_deleted": {"$ne": True}}, {"_id": 0}).sort("order", 1).to_list(200)
        return {"campaign": camp, "events": events}

    @router.post("/timeline/{event_id}/approve")
    async def client_approve_event(event_id: str, payload: Dict[str, Any], user: Dict = Depends(dep)):
        # Cliente aprova/reprova ponto de validação. Payload: {approved: bool, notes: str}
        ev = await db.cms_client_timeline_events.find_one({"id": event_id}, {"_id": 0})
        if not ev:
            raise HTTPException(404, "Evento não encontrado")
        # Confirm campaign belongs to this client
        c2 = await db.cms_client_campaigns.find_one({"id": ev.get("campaign_id"), "client_id": user["id"]})
        if not c2:
            raise HTTPException(403, "Evento não pertence ao cliente")
        approval = {
            "approval_status": "approved" if payload.get("approved") else "rejected",
            "approval_by": user["email"], "approval_at": _now_iso(),
            "approval_notes": payload.get("notes", ""),
        }
        await db.cms_client_timeline_events.update_one({"id": event_id}, {"$set": approval})
        return {"ok": True, **approval}

    # ---- Demands (briefing form) ----
    @router.get("/briefing-config")
    async def briefing_config():
        """Retorna departamentos, frentes de trabalho, tipos de peça, e campos customizados por tipo."""
        cfg = await db.cms_kv.find_one({"key": "client_briefing_config"}, {"_id": 0})
        return cfg.get("value") if cfg else {
            "departments": ["Atendimento", "Branding", "Estratégia", "Mídia", "Tráfego Pago", "Conteúdo/Rede Social", "Produção"],
            "work_fronts": ["Reunião", "Branding", "Estratégia", "Mídia", "Tráfego Pago", "Conteúdo", "Produção"],
            "piece_types": [
                {"key": "post_instagram", "label": "Post Instagram", "carencia_days": 2, "prazo_days": 5, "custom_fields": []},
                {"key": "campanha_lancamento", "label": "Campanha de Lançamento", "carencia_days": 5, "prazo_days": 30, "custom_fields": []},
            ],
            "carencia_days_default": 2,
        }

    @router.get("/demands")
    async def client_demands(user: Dict = Depends(dep), status: Optional[str] = None):
        q = {"client_id": user["id"], "is_deleted": {"$ne": True}}
        if status: q["status"] = status
        return await db.cms_client_demands.find(q, {"_id": 0}).sort("created_at", -1).to_list(1000)

    @router.post("/demands")
    async def client_create_demand(payload: DemandCreate, user: Dict = Depends(dep)):
        doc = payload.model_dump()
        doc["id"] = f"dem_{uuid.uuid4().hex[:12]}"
        doc["client_id"] = user["id"]
        doc["client_email"] = user["email"]
        doc["requested_by"] = user.get("name") or user.get("email")
        doc["status"] = "open"
        doc["created_at"] = _now_iso()
        doc["is_deleted"] = False

        # Try posting to ClickUp if integration configured
        try:
            from clickup import _resolve_token
            integ = await db.cms_kv.find_one({"key": "client_integrations"}, {"_id": 0})
            clickup_cfg = ((integ or {}).get("value") or {}).get("clickup") or {}
            token = await _resolve_token(db)
            # A lista do próprio produto manda; na falta dela, a lista padrão.
            list_id = ""
            if payload.product_id:
                prod = await db.cms_client_products.find_one(
                    {"id": payload.product_id, "client_id": user["id"]}, {"_id": 0, "clickup_list_id": 1}
                )
                list_id = (prod or {}).get("clickup_list_id") or ""
            list_id = list_id or clickup_cfg.get("list_id") or os.environ.get("CLICKUP_DEFAULT_LIST_ID") or ""
            if not token or not list_id:
                doc["clickup_status"] = "nao_configurado"
            else:
                from demands_catalog import demand_type
                dt = demand_type(payload.kind or "") or {}
                label = dt.get("label") or payload.department or "Demanda"
                subject = payload.piece_type or (payload.custom_fields or {}).get("assunto") or (payload.custom_fields or {}).get("motivo") or (payload.custom_fields or {}).get("escopo") or ""
                title = f"[{label}] {subject} — {user.get('company') or user.get('name') or user.get('email')}".replace(" —  —", " —")
                extra = "\n".join(f"**{k}:** {v if not isinstance(v, list) else ', '.join(v)}" for k, v in (payload.custom_fields or {}).items() if v)
                body = "\n".join([
                    f"**Cliente:** {user.get('company') or user.get('name')}",
                    f"**Tipo:** {label}",
                    f"**Frente:** {payload.work_front}",
                    extra,
                    f"**Descrição:** {payload.description}",
                ])
                r = requests.post(
                    f"https://api.clickup.com/api/v2/list/{list_id}/task",
                    headers={"Authorization": token, "Content-Type": "application/json"},
                    json={"name": title, "description": body},
                    timeout=15,
                )
                if r.ok:
                    doc["clickup_task_id"] = r.json().get("id")
                    doc["clickup_task_url"] = r.json().get("url")
                    doc["clickup_status"] = "criada"
                else:
                    doc["clickup_status"] = f"erro_{r.status_code}"
                    logger.warning(f"ClickUp create failed {r.status_code}: {r.text[:200]}")
        except Exception as e:
            doc["clickup_status"] = "erro"
            logger.warning(f"ClickUp create failed: {e}")

        await db.cms_client_demands.insert_one(doc)
        doc.pop("_id", None)
        return doc

    # ---- Product spec sheet ----
    @router.get("/products/{pid}")
    async def client_product(pid: str, user: Dict = Depends(dep)):
        prod = await db.cms_client_products.find_one({"id": pid, "client_id": user["id"], "is_deleted": {"$ne": True}}, {"_id": 0})
        if not prod:
            raise HTTPException(404)
        return prod

    # ---- Integrations (Meta/Google) — placeholder: return stored mock or fetched data ----
    @router.get("/integrations/meta")
    async def meta_stats(user: Dict = Depends(dep), campaign_id: Optional[str] = None):
        # If a real access token is stored in cms_kv.client_integrations.meta, try fetch. Otherwise, return mocked.
        integ = await db.cms_kv.find_one({"key": "client_integrations"}, {"_id": 0})
        meta = ((integ or {}).get("value") or {}).get("meta") or {}
        if meta.get("access_token") and meta.get("ad_account_id"):
            try:
                r = requests.get(
                    f"https://graph.facebook.com/v20.0/act_{meta['ad_account_id']}/insights",
                    params={"access_token": meta["access_token"], "fields": "impressions,clicks,spend,cpc,ctr"},
                    timeout=15,
                )
                if r.ok:
                    return {"source": "meta", "data": r.json()}
            except Exception as e:
                logger.warning(f"Meta fetch failed: {e}")
        # mock fallback (also served from CMS-set demo values)
        demo = ((integ or {}).get("value") or {}).get("meta_demo") or {
            "impressions": 245320, "clicks": 8712, "spend": 12800.55, "ctr": 3.55, "cpc": 1.47,
        }
        return {"source": "demo", "data": demo}

    @router.get("/integrations/google")
    async def google_stats(user: Dict = Depends(dep)):
        integ = await db.cms_kv.find_one({"key": "client_integrations"}, {"_id": 0})
        google = ((integ or {}).get("value") or {}).get("google") or {}
        demo = ((integ or {}).get("value") or {}).get("google_demo") or {
            "sessions": 18420, "users": 12310, "conversions": 245, "avg_engagement_time": 132,
        }
        # Placeholder for real GA4 fetch (requires OAuth flow)
        return {"source": "demo", "data": demo, "configured": bool(google.get("client_id"))}

    @router.get("/integrations/clickup")
    async def clickup_tasks(user: Dict = Depends(dep)):
        integ = await db.cms_kv.find_one({"key": "client_integrations"}, {"_id": 0})
        cfg = ((integ or {}).get("value") or {}).get("clickup") or {}
        if cfg.get("api_token") and cfg.get("list_id"):
            try:
                r = requests.get(
                    f"https://api.clickup.com/api/v2/list/{cfg['list_id']}/task",
                    headers={"Authorization": cfg["api_token"]},
                    params={"include_closed": "true"},
                    timeout=15,
                )
                if r.ok:
                    tasks = r.json().get("tasks", [])
                    return {"source": "clickup", "tasks": [{"id": t.get("id"), "name": t.get("name"), "status": (t.get("status") or {}).get("status"), "url": t.get("url"), "date_created": t.get("date_created")} for t in tasks[:50]]}
            except Exception as e:
                logger.warning(f"ClickUp fetch failed: {e}")
        # Fallback to demands
        demands = await db.cms_client_demands.find({"client_id": user["id"], "is_deleted": {"$ne": True}}, {"_id": 0}).sort("created_at", -1).to_list(50)
        return {"source": "local", "tasks": [{"id": d["id"], "name": f"{d.get('piece_type')} - {d.get('department')}", "status": d.get("status", "open"), "url": None, "date_created": d.get("created_at")} for d in demands]}

    # ---- Client features config ----
    @router.get("/features")
    async def client_features(user: Dict = Depends(dep)):
        """Return which optional sections are enabled for this client."""
        default = {"orulo": False, "talkie": False, "archive": True, "ibge": True, "fipezap": True, "hector": True, "nps": True}
        return { **default, **(user.get("features") or {}) }

    # ---- Radar de Mercado Órulo ----
    @router.get("/orulo")
    async def orulo_data(user: Dict = Depends(dep), city: Optional[str] = None):
        features = user.get("features") or {}
        if not features.get("orulo"):
            raise HTTPException(403, "Órulo não habilitado para esta conta")
        integ = await db.cms_kv.find_one({"key": "client_integrations"}, {"_id": 0})
        cfg = ((integ or {}).get("value") or {}).get("orulo") or {}
        if cfg.get("api_key") and city:
            try:
                r = requests.get(
                    "https://api.orulo.com.br/v2/buildings",
                    headers={"Authorization": f"Bearer {cfg['api_key']}"},
                    params={"city": city, "limit": 20},
                    timeout=15,
                )
                if r.ok:
                    return {"source": "orulo", "data": r.json()}
            except Exception as e:
                logger.warning(f"Orulo fetch failed: {e}")
        demo = ((integ or {}).get("value") or {}).get("orulo_demo") or {
            "city": city or "Goiânia/GO",
            "buildings_launched_12m": 87,
            "avg_price_per_sqm": 9450,
            "avg_absorption_rate": 68,
            "top_developers": [
                {"name": "MRV Engenharia", "buildings": 12},
                {"name": "Cyrela", "buildings": 8},
                {"name": "EZTEC", "buildings": 5},
            ],
            "market_temperature": "aquecido",
        }
        return {"source": "demo", "data": demo}

    # ---- Radar FipeZap ----
    @router.get("/fipezap")
    async def fipezap_data(user: Dict = Depends(dep), city: Optional[str] = None):
        features = user.get("features") or {}
        if not features.get("fipezap", True):
            raise HTTPException(403, "FipeZap não habilitado para esta conta")
        integ = await db.cms_kv.find_one({"key": "client_integrations"}, {"_id": 0})
        demo = ((integ or {}).get("value") or {}).get("fipezap_demo") or {
            "city": city or "Goiânia/GO",
            "index_current": 128.4,
            "variation_month": 0.85,
            "variation_12m": 6.4,
            "variation_5y": 42.8,
            "avg_price_sqm_venda": 8790,
            "avg_price_sqm_aluguel": 38.20,
            "top_neighborhoods": [
                {"name": "Setor Oeste", "sqm": 12400, "variation": 1.2},
                {"name": "Marista", "sqm": 11200, "variation": 0.9},
                {"name": "Bueno", "sqm": 9800, "variation": 0.7},
            ],
        }
        return {"source": "demo", "data": demo}

    # ---- IBGE Demográfico ----
    @router.get("/ibge")
    async def ibge_data(user: Dict = Depends(dep), uf: Optional[str] = None, municipio: Optional[str] = None):
        features = user.get("features") or {}
        if not features.get("ibge", True):
            raise HTTPException(403, "IBGE não habilitado")
        try:
            if uf:
                r = requests.get(f"https://servicodosdados.ibge.gov.br/api/v1/localidades/estados/{uf}/municipios", timeout=10)
                if r.ok:
                    munis = r.json()
                    return {"source": "ibge", "uf": uf, "municipios_count": len(munis), "municipios": munis[:50]}
        except Exception as e:
            logger.warning(f"IBGE fetch failed: {e}")
        demo = {
            "cidade": municipio or "Goiânia", "uf": uf or "GO",
            "populacao_estimada": 1555626, "densidade_hab_km2": 1776.7, "idh": 0.799,
            "renda_media_domicilios": 1876.55,
            "faixa_etaria": {"0-14": 19.2, "15-29": 24.1, "30-59": 43.5, "60+": 13.2},
            "escolaridade_superior_pct": 21.8,
        }
        return {"source": "demo", "data": demo}

    # ---- Talkie surveys ----
    @router.get("/talkie")
    async def talkie_surveys(user: Dict = Depends(dep)):
        features = user.get("features") or {}
        if not features.get("talkie"):
            raise HTTPException(403, "Talkie não habilitado")
        return await db.cms_client_talkie.find({"client_id": user["id"], "is_deleted": {"$ne": True}}, {"_id": 0}).sort("created_at", -1).to_list(100)

    # ---- Arquivo de Entregas ----
    @router.get("/archive")
    async def archive_folders(user: Dict = Depends(dep)):
        features = user.get("features") or {}
        if not features.get("archive", True):
            raise HTTPException(403, "Arquivo não habilitado")
        return await db.cms_client_archive.find({"client_id": user["id"], "is_deleted": {"$ne": True}}, {"_id": 0}).sort("created_at", -1).to_list(200)

    # ---- NPS ----
    @router.get("/nps")
    async def client_nps_list(user: Dict = Depends(dep)):
        return await db.cms_client_nps.find({"client_id": user["id"], "is_deleted": {"$ne": True}}, {"_id": 0}).sort("created_at", -1).to_list(200)

    @router.post("/nps/{nid}/respond")
    async def respond_nps(nid: str, payload: Dict[str, Any], user: Dict = Depends(dep)):
        nps = await db.cms_client_nps.find_one({"id": nid, "client_id": user["id"]})
        if not nps:
            raise HTTPException(404, "Pesquisa não encontrada")
        if nps.get("responded"):
            raise HTTPException(400, "Pesquisa já respondida")
        try: score = int(payload.get("score"))
        except (TypeError, ValueError): raise HTTPException(400, "Nota (0-10) obrigatória")
        if not (0 <= score <= 10):
            raise HTTPException(400, "Nota deve estar entre 0 e 10")
        await db.cms_client_nps.update_one({"id": nid}, {"$set": {
            "responded": True, "score": score,
            "comment": payload.get("comment", ""),
            "responded_at": _now_iso(),
            "responded_by": user["email"],
            "status": "closed",
        }})
        return {"ok": True}


    # ---- Hector Bot (Claude) ----
    @router.post("/hector")
    async def hector_chat(payload: HectorMessage, user: Dict = Depends(dep)):
        session_id = payload.session_id or f"hector-{user['id']}-{uuid.uuid4().hex[:8]}"
        system = (
            "Você é Hector, o assistente digital da agência Places. Você conhece profundamente marketing imobiliário, "
            "mercado imobiliário brasileiro, incorporação, lançamentos, branding, mídia paga, tráfego pago, produção "
            "publicitária e a metodologia da Places (Construção de Valor do Lugar). "
            "Fale com o cliente de forma clara, direta e cordial em PT-BR. Responda também sobre projetos, demandas, "
            "campanhas e serviços da agência quando o cliente perguntar. Seja conciso e útil."
        )
        # Fetch recent context for personalization
        prods = await db.cms_client_products.find({"client_id": user["id"], "is_deleted": {"$ne": True}}, {"_id": 0, "name": 1}).to_list(20)
        camps = await db.cms_client_campaigns.find({"client_id": user["id"], "is_deleted": {"$ne": True}}, {"_id": 0, "name": 1}).to_list(20)
        ctx = f"Cliente atual: {user.get('company') or user.get('name')} ({user['email']}). Produtos: {[p.get('name') for p in prods]}. Campanhas: {[c.get('name') for c in camps]}."
        user_msg = f"{ctx}\n\nPergunta: {payload.message}"

        try:
            from emergentintegrations.llm.chat import LlmChat, UserMessage
            emergent_key = os.environ.get("EMERGENT_LLM_KEY", "")
            if not emergent_key:
                return {"reply": "Hector está temporariamente indisponível. Tente novamente em instantes.", "session_id": session_id}
            chat = LlmChat(api_key=emergent_key, session_id=session_id, system_message=system).with_model("anthropic", "claude-sonnet-4-6")
            reply = await chat.send_message(UserMessage(text=user_msg))
            reply = reply if isinstance(reply, str) else str(reply)
        except Exception as e:
            logger.error(f"Hector LLM failed: {e}")
            reply = "Desculpe, tive um problema para responder agora. Tente novamente daqui a instantes."

        await db.cms_client_hector_chats.insert_one({
            "id": f"chat_{uuid.uuid4().hex[:12]}",
            "client_id": user["id"], "session_id": session_id,
            "user_message": payload.message, "assistant_reply": reply,
            "created_at": _now_iso(),
        })
        return {"reply": reply, "session_id": session_id}
