from fastapi import FastAPI, APIRouter, HTTPException, UploadFile, File, Request, Response, Header, Cookie, Depends, Query, BackgroundTasks
from dotenv import load_dotenv
from starlette.middleware.cors import CORSMiddleware
from motor.motor_asyncio import AsyncIOMotorClient
import os, logging, uuid, json, re, requests, asyncio
from pathlib import Path
from pydantic import BaseModel, Field, ConfigDict
from typing import List, Optional, Dict, Any
from datetime import datetime, timezone, timedelta

ROOT_DIR = Path(__file__).parent
load_dotenv(ROOT_DIR / '.env')

mongo_url = os.environ['MONGO_URL']
client = AsyncIOMotorClient(mongo_url)
db = client[os.environ['DB_NAME']]
EMERGENT_LLM_KEY = os.environ.get('EMERGENT_LLM_KEY')  # usado só pela integração Emergent
from llm import llm_key, media_key
from auth_google import fetch_session_data, register_google_auth_routes
from bg import spawn, AwaitBackgroundTasksMiddleware
ADMIN_EMAIL = os.environ.get('ADMIN_EMAIL', 'pedrohenrique@agenciaplaces.com.br').lower()
# Multi-admin whitelist. Bootstrap admins are auto-granted "admin" role on first login.
# Additional admins/editors can be granted later via /admin/users. Extra emails from env are
# comma-separated in ADMIN_EMAILS_EXTRA. Kept as a set for O(1) membership checks.
_extra_admins = [e.strip().lower() for e in os.environ.get('ADMIN_EMAILS_EXTRA', '').split(',') if e.strip()]
ADMIN_EMAILS = {
    ADMIN_EMAIL,
    "pedrohenrique@agenciaplaces.com.br",
    "heitor@agenciaplaces.com.br",
    "renzo@agenciaplaces.com.br",
    "enivan@agenciaplaces.com.br",
    *_extra_admins,
}
APP_NAME = "places-cms"

app = FastAPI(title="Places Agency API + CMS")
api_router = APIRouter(prefix="/api")
logging.basicConfig(level=logging.INFO, format='%(asctime)s - %(name)s - %(levelname)s - %(message)s')
logger = logging.getLogger(__name__)

# ============ STORAGE ============
# Backend escolhido por STORAGE_BACKEND (emergent | s3). Ver storage.py.
from storage import put_object, get_object, delete_object, presigned_put, head_object, public_media_response, backend_name as storage_backend


def init_storage():
    """Compatibilidade: código antigo testava init_storage() antes de apagar."""
    return storage_backend() != "none" or None


# ============ AUTH ============
async def get_current_user(request: Request, authorization: Optional[str] = Header(None), session_token: Optional[str] = Cookie(None)) -> Dict:
    """Returns the authenticated user (admin OR editor). Used for content edits."""
    token = session_token
    if not token and authorization and authorization.startswith("Bearer "):
        token = authorization[7:]
    if not token:
        raise HTTPException(401, "Not authenticated")
    sess = await db.cms_sessions.find_one({"session_token": token}, {"_id": 0})
    if not sess:
        raise HTTPException(401, "Invalid session")
    exp = sess.get("expires_at")
    if isinstance(exp, str):
        exp = datetime.fromisoformat(exp)
    if exp.tzinfo is None:
        exp = exp.replace(tzinfo=timezone.utc)
    if exp < datetime.now(timezone.utc):
        raise HTTPException(401, "Session expired")
    user = await db.cms_users.find_one({"email": sess["email"]}, {"_id": 0})
    if not user:
        # Bootstrap: any whitelisted email is auto-admin on first hit
        if sess.get("email", "").lower() in ADMIN_EMAILS:
            return {"email": sess["email"], "role": "admin"}
        raise HTTPException(403, "Not authorized")
    if user.get("role") not in ("admin", "editor"):
        raise HTTPException(403, "Insufficient role")
    return user


async def get_current_admin(user: Dict = Depends(get_current_user)) -> Dict:
    """Requires admin role specifically. Used for user management, import, dangerous ops."""
    email = user.get("email", "").lower()
    # Any whitelisted email is always admin even before any user row exists
    if email in ADMIN_EMAILS:
        return user
    if user.get("role") != "admin":
        raise HTTPException(403, "Admin role required")
    return user


# ============ LEADS (contact form + regional metadata) ============
@api_router.post("/leads")
async def submit_lead(payload: Dict):
    """Persist a contact-form lead with locale/market/UTMs. Data is stored in the
    `leads` collection for later CRM export — no auth is required (public endpoint)."""
    payload = payload or {}
    lead = {
        "id": str(uuid.uuid4()),
        "name": (payload.get("name") or "").strip()[:200],
        "email": (payload.get("email") or "").strip()[:200],
        "phone": (payload.get("phone") or "").strip()[:60],
        "company": (payload.get("company") or "").strip()[:200],
        "intent": (payload.get("intent") or "").strip()[:100],
        "service": (payload.get("service") or "").strip()[:200],
        "message": (payload.get("message") or "").strip()[:4000],
        "locale": (payload.get("locale") or "pt-BR")[:10],
        "market": (payload.get("market") or "BR")[:4],
        "page_url": (payload.get("page_url") or "")[:500],
        "landing_page": (payload.get("landing_page") or "")[:500],
        "utm_source": (payload.get("utm_source") or "")[:100],
        "utm_medium": (payload.get("utm_medium") or "")[:100],
        "utm_campaign": (payload.get("utm_campaign") or "")[:200],
        "utm_content": (payload.get("utm_content") or "")[:200],
        "utm_term": (payload.get("utm_term") or "")[:200],
        "submitted_at": payload.get("submitted_at") or datetime.now(timezone.utc).isoformat(),
        "created_at": datetime.now(timezone.utc).isoformat(),
    }
    if not lead["email"] and not lead["phone"]:
        raise HTTPException(400, "email or phone required")
    await db.leads.insert_one(lead)
    return {"ok": True, "id": lead["id"]}


@api_router.get("/admin/leads")
async def list_leads(user: Dict = Depends(get_current_admin), limit: int = 500):
    rows = await db.leads.find({}, {"_id": 0}).sort("created_at", -1).to_list(limit)
    return rows


# ============ REPOSITÓRIO UNIFICADO DE LEADS ============
# Junta num único lugar TODAS as capturas do site e das LPs:
#   · cms_leads            → formulários de LP, PDF lead-gate, páginas Geo-SEO
#   · leads                → formulário de contato institucional
#   · cms_chatbot_leads    → bot Marina (site e LPs)
#   · cms_lp_submissions   → payload bruto por formulário de LP (anexado ao row)
# Normaliza tudo para a mesma forma, permitindo filtro por origem/período/busca
# e export CSV — o time comercial trabalha numa só tela.

LEAD_SOURCE_GROUPS = {
    "lp": "Landing Pages",
    "chatbot": "Bot Marina",
    "contato": "Formulário de Contato",
    "pdf-gate": "Download de material",
    "geo": "Páginas Geo-SEO",
    "concierge": "Mordomo Places",
}


def _lead_group(source: str) -> str:
    base = (source or "").split(":", 1)[0].lower()
    return base if base in LEAD_SOURCE_GROUPS else "outros"


async def _collect_all_leads(days: int, source: str, q: str, limit: int) -> List[Dict[str, Any]]:
    since = (datetime.now(timezone.utc) - timedelta(days=days)).isoformat() if days else None
    rows: List[Dict[str, Any]] = []

    flt: Dict[str, Any] = {}
    if since:
        flt["created_at"] = {"$gte": since}

    # 1) cms_leads — LP forms, pdf-gate, geo
    async for d in db.cms_leads.find(flt, {"_id": 0}).sort("created_at", -1).limit(limit):
        src = d.get("source") or "outros"
        rows.append({
            "id": d.get("id"), "source": src, "group": _lead_group(src),
            "name": d.get("name") or "", "email": d.get("email") or "",
            "phone": d.get("phone") or "", "company": d.get("company") or "",
            "message": d.get("message") or "",
            "page_url": (d.get("extras") or {}).get("page_url") or "",
            "utm": d.get("utm") or {}, "extras": d.get("extras") or {},
            "created_at": d.get("created_at") or "", "origin_collection": "cms_leads",
        })

    # 2) leads — formulário de contato institucional
    async for d in db.leads.find(flt, {"_id": 0}).sort("created_at", -1).limit(limit):
        rows.append({
            "id": d.get("id"), "source": "contato", "group": "contato",
            "name": d.get("name") or "", "email": d.get("email") or "",
            "phone": d.get("phone") or "", "company": d.get("company") or "",
            "message": d.get("message") or "",
            "page_url": d.get("page_url") or d.get("landing_page") or "",
            "utm": {k: d.get(k) for k in ("utm_source", "utm_medium", "utm_campaign", "utm_content", "utm_term") if d.get(k)},
            "extras": {k: d.get(k) for k in ("intent", "service", "locale", "market") if d.get(k)},
            "created_at": d.get("created_at") or "", "origin_collection": "leads",
        })

    # 3) cms_chatbot_leads — bot Marina (site + LPs)
    chat_flt = dict(flt)
    chat_flt["is_deleted"] = {"$ne": True}
    async for d in db.cms_chatbot_leads.find(chat_flt, {"_id": 0}).sort("created_at", -1).limit(limit):
        page = d.get("page_url") or ""
        src = "chatbot:lp" if "/lp/" in page else "chatbot:site"
        rows.append({
            "id": d.get("id"), "source": src, "group": "chatbot",
            "name": d.get("name") or "", "email": "",
            "phone": d.get("phone") or "", "company": "",
            "message": d.get("interest") or "",
            "page_url": page,
            "utm": {}, "extras": {"status": d.get("status"), "conversation": d.get("conversation") or []},
            "created_at": d.get("created_at") or "", "origin_collection": "cms_chatbot_leads",
        })

    # Anexa o payload bruto de cada submissão de LP ao lead correspondente
    # (mesmo slug + mesmo minuto) — assim campos customizados aparecem inteiros.
    subs_flt = dict(flt)
    subs = await db.cms_lp_submissions.find(subs_flt, {"_id": 0}).sort("created_at", -1).to_list(limit)
    by_key = {}
    for s in subs:
        by_key[f"lp:{s.get('lp_slug')}|{(s.get('created_at') or '')[:16]}"] = s
    for r in rows:
        if r["group"] != "lp":
            continue
        s = by_key.get(f"{r['source']}|{(r['created_at'] or '')[:16]}")
        if s:
            r["form_id"] = s.get("form_id")
            r["extras"] = {**(s.get("values") or {}), **(r["extras"] or {})}
            r["referrer"] = s.get("referrer")

    if source:
        rows = [r for r in rows if r["group"] == source or r["source"] == source]
    if q:
        needle = q.lower()
        rows = [r for r in rows if needle in json.dumps(
            {k: r.get(k) for k in ("name", "email", "phone", "company", "message", "source", "extras")},
            default=str).lower()]

    rows.sort(key=lambda r: r.get("created_at") or "", reverse=True)
    return rows[:limit]


@api_router.get("/admin/all-leads")
async def admin_all_leads(days: int = 0, source: str = "", q: str = "", limit: int = 1000,
                          user: Dict = Depends(get_current_admin)):
    """Repositório único de leads (site + LPs + bot). `source` aceita grupo
    ("lp", "chatbot", "contato", "pdf-gate", "geo") ou a origem exata ("lp:slug")."""
    limit = max(1, min(limit, 5000))
    rows = await _collect_all_leads(max(0, min(days, 3650)), source.strip(), q.strip(), limit)
    counts: Dict[str, int] = {}
    for r in rows:
        counts[r["group"]] = counts.get(r["group"], 0) + 1
    return {"rows": rows, "total": len(rows), "counts": counts, "groups": LEAD_SOURCE_GROUPS}


@api_router.get("/admin/all-leads.csv")
async def admin_all_leads_csv(days: int = 0, source: str = "", q: str = "",
                              user: Dict = Depends(get_current_admin)):
    rows = await _collect_all_leads(max(0, min(days, 3650)), source.strip(), q.strip(), 5000)
    import csv, io
    buf = io.StringIO()
    cols = ["created_at", "source", "name", "email", "phone", "company", "message", "page_url", "utm", "extras"]
    w = csv.writer(buf)
    w.writerow(cols)
    for r in rows:
        w.writerow([
            r.get("created_at", ""), r.get("source", ""), r.get("name", ""), r.get("email", ""),
            r.get("phone", ""), r.get("company", ""), r.get("message", ""), r.get("page_url", ""),
            json.dumps(r.get("utm") or {}, ensure_ascii=False),
            json.dumps(r.get("extras") or {}, ensure_ascii=False, default=str),
        ])
    return Response(content=buf.getvalue(), media_type="text/csv",
                    headers={"Content-Disposition": "attachment; filename=leads-places.csv"})


@api_router.post("/auth/session")
async def auth_session(request: Request, response: Response):
    body = await request.json()
    session_id = body.get("session_id")
    if not session_id:
        raise HTTPException(400, "session_id required")
    data = await fetch_session_data(db, session_id)
    if not data:
        raise HTTPException(401, "Invalid session_id")
    return await grant_admin_session(response, email=(data.get("email") or "").lower(), name=data.get("name"),
                                     picture=data.get("picture"), user_id=data.get("id"),
                                     session_token=data["session_token"])


async def grant_admin_session(response: Response, *, email: str, name: Optional[str], picture: Optional[str],
                              user_id: Optional[str], session_token: str) -> Dict:
    """Confere se o e-mail pode entrar no painel e abre a sessão (cookie de 7 dias).
    Usado pelo login Google (/auth/session) e pelo login por código (/auth/email/verify)."""
    if email not in ADMIN_EMAILS:
        # Non-whitelist: must exist as user with a role granted by an admin
        existing = await db.cms_users.find_one({"email": email}, {"_id": 0})
        if not existing or existing.get("role") not in ("admin", "editor"):
            raise HTTPException(403, f"Email {email} não autorizado.")
    # Upsert user (bootstrap whitelist as admin role)
    role = "admin" if email in ADMIN_EMAILS else None
    existing = await db.cms_users.find_one({"email": email}, {"_id": 0})
    user_doc = {
        "user_id": user_id, "email": email, "name": name,
        "picture": picture, "updated_at": datetime.now(timezone.utc).isoformat(),
    }
    # Login por código não traz nome/foto: não apaga o que já existe.
    user_doc = {k: v for k, v in user_doc.items() if v is not None}
    if existing:
        # Keep existing role; only update profile fields
        await db.cms_users.update_one({"email": email}, {"$set": user_doc})
        # Existing user must already have a role granted by an admin
        if existing.get("role") not in ("admin", "editor"):
            # whitelist bootstrap
            if role == "admin":
                await db.cms_users.update_one({"email": email}, {"$set": {"role": "admin"}})
            else:
                raise HTTPException(403, "Aguardando autorização do administrador.")
    else:
        if role != "admin":
            raise HTTPException(403, f"Email {email} não autorizado. Peça ao administrador para criar seu acesso primeiro.")
        user_doc["role"] = "admin"
        user_doc["created_at"] = datetime.now(timezone.utc).isoformat()
        await db.cms_users.insert_one(user_doc)
    # Create session
    expires_at = datetime.now(timezone.utc) + timedelta(days=7)
    await db.cms_sessions.insert_one({
        "session_token": session_token, "email": email,
        "expires_at": expires_at.isoformat(), "created_at": datetime.now(timezone.utc).isoformat(),
    })
    response.set_cookie(
        key="session_token", value=session_token, httponly=True, secure=True,
        samesite="none", max_age=7*24*3600, path="/",
    )
    return {"email": email, "name": name, "picture": picture, "is_admin": True}


@api_router.get("/auth/me")
async def auth_me(user: Dict = Depends(get_current_user)):
    return user


@api_router.post("/auth/logout")
async def auth_logout(response: Response, session_token: Optional[str] = Cookie(None)):
    if session_token:
        await db.cms_sessions.delete_one({"session_token": session_token})
    response.delete_cookie("session_token", path="/")
    return {"ok": True}


# ============ KV CONTENT (single-doc) ============
KV_KEYS = ["site", "i18n", "stats", "timeline", "pillars", "reasons", "marquee", "case_categories", "insight_topics", "departments", "service_options", "remuneration_options", "client_categories", "home_sections", "branding", "analytics", "footer_config", "ecosystem", "presence_extended", "utm_templates", "sobre", "sobre_videos", "testimonials", "contact_extras", "we_are_thumbnails", "author_bios", "certifications", "seo", "popups", "concierge_questions", "verticals", "padroes", "case_projects", "team_roles", "countries", "brazil_states_map", "international_presence", "pillar_icons", "careers_config", "timeline_38", "cases_config", "chatbot_config", "insights_config"]


@api_router.get("/content/public-config")
async def public_config():
    """Public-safe runtime config consumed by the frontend on boot (analytics IDs, branding)."""
    out = {}
    for k in ("branding", "analytics", "footer_config", "ecosystem"):
        doc = await db.cms_kv.find_one({"key": k}, {"_id": 0})
        out[k] = doc.get("value") if doc else None
    return out


@api_router.get("/content/kv/{key}")
async def get_kv(key: str):
    if key not in KV_KEYS:
        raise HTTPException(404, "Unknown key")
    doc = await db.cms_kv.find_one({"key": key}, {"_id": 0})
    return doc.get("value") if doc else None

@api_router.put("/content/kv/{key}")
async def put_kv(key: str, payload: Dict[str, Any], user: Dict = Depends(get_current_user)):
    if key not in KV_KEYS:
        raise HTTPException(404, "Unknown key")
    if "value" not in payload:
        # Guard against callers that forget to wrap: `{"value": data}`. Storing `None` silently
        # would corrupt downstream readers (e.g. sitemap/robots that do `seo.get("site_url")`).
        raise HTTPException(400, "Payload must include a 'value' field")
    value = payload["value"]
    # Save version
    prev = await db.cms_kv.find_one({"key": key}, {"_id": 0})
    if prev:
        await db.cms_versions.insert_one({
            "id": str(uuid.uuid4()), "kind": "kv", "ref_key": key,
            "value": prev.get("value"), "editor": user.get("email"),
            "created_at": datetime.now(timezone.utc).isoformat(),
        })
    await db.cms_kv.update_one({"key": key}, {"$set": {"value": value, "updated_at": datetime.now(timezone.utc).isoformat(), "editor": user.get("email")}}, upsert=True)
    return {"ok": True}


# ============ COLLECTIONS (cases, insights, services, team, clients, history) ============
COLLECTIONS = {"cases", "insights", "services", "team", "founders", "clients", "history", "jobs", "careers_videos", "landing_pages"}

def _strip_id(d):
    d.pop("_id", None)
    return d

# Literal content routes MUST come before parameterized /content/{coll}
@api_router.get("/content/jobs")
async def public_jobs():
    return await db.cms_jobs.find(
        {"is_open": True, "is_deleted": {"$ne": True}}, {"_id": 0}
    ).sort("order", 1).to_list(200)


@api_router.get("/admin/collection/{coll}")
async def admin_list_all(coll: str, user: Dict = Depends(get_current_user)):
    """Admin list — returns ALL documents of a collection (including closed/hidden ones)
    so the CMS shows every item, unlike the public /content/{coll} which filters."""
    if coll not in COLLECTIONS:
        raise HTTPException(404, "Unknown collection")
    return await db[f"cms_{coll}"].find(
        {"is_deleted": {"$ne": True}}, {"_id": 0}
    ).sort("order", 1).to_list(1000)


@api_router.get("/content/careers-videos")
async def public_careers_videos():
    return await db.cms_careers_videos.find(
        {"is_deleted": {"$ne": True}}, {"_id": 0}
    ).sort("order", 1).to_list(200)


# ---- Landing Pages (LP CMS) — public read + form submission ----
@api_router.get("/lp/{slug}")
async def public_lp(slug: str):
    """Public LP fetch — only returns published, non-deleted pages."""
    lp = await db.cms_landing_pages.find_one(
        {"slug": slug, "published": True, "is_deleted": {"$ne": True}},
        {"_id": 0},
    )
    if not lp:
        raise HTTPException(404, "Landing page not found")
    return lp


class LPSubmission(BaseModel):
    form_id: Optional[str] = None  # multiple forms per LP → this identifies which
    values: Dict[str, Any] = {}
    utm: Optional[Dict[str, Any]] = None
    referrer: Optional[str] = None


@api_router.post("/lp/{slug}/submit")
async def submit_lp_form(slug: str, payload: LPSubmission, request: Request):
    """Capture LP form submission. Persists a `cms_lp_submissions` row AND
    forwards a lead-shaped copy to `cms_leads` so it shows in the standard
    lead pipeline. Never rejects due to soft-validation errors — we prefer to
    over-capture and let the sales team clean the data later."""
    lp = await db.cms_landing_pages.find_one(
        {"slug": slug, "is_deleted": {"$ne": True}},
        {"_id": 0, "id": 1, "slug": 1, "title": 1, "notify_emails": 1, "published": 1},
    )
    if not lp or not lp.get("published"):
        raise HTTPException(404, "Landing page not found")

    now = datetime.now(timezone.utc).isoformat()
    sub_id = str(uuid.uuid4())
    values = payload.values or {}
    doc = {
        "id": sub_id,
        "lp_id": lp["id"],
        "lp_slug": lp["slug"],
        "lp_title": lp.get("title", ""),
        "form_id": payload.form_id or "default",
        "values": values,
        "utm": payload.utm or {},
        "referrer": payload.referrer or request.headers.get("referer", ""),
        "user_agent": request.headers.get("user-agent", ""),
        "ip": (request.client.host if request.client else "") or "",
        "created_at": now,
    }
    await db.cms_lp_submissions.insert_one(doc)

    # Also mirror as a Lead row so the sales pipeline picks it up.
    await db.cms_leads.insert_one({
        "id": str(uuid.uuid4()),
        "source": f"lp:{lp['slug']}",
        "name": values.get("name") or values.get("nome") or "",
        "email": values.get("email") or "",
        "phone": values.get("phone") or values.get("telefone") or values.get("whatsapp") or "",
        "company": values.get("company") or values.get("empresa") or "",
        "message": values.get("message") or values.get("mensagem") or "",
        "extras": values,
        "utm": payload.utm or {},
        "created_at": now,
    })
    return {"ok": True, "id": sub_id}


@api_router.get("/admin/lp-submissions/{slug}")
async def admin_lp_submissions(slug: str, user: Dict = Depends(get_current_admin)):
    """Admin — list all submissions received by a given LP (most recent first)."""
    return await db.cms_lp_submissions.find(
        {"lp_slug": slug}, {"_id": 0}
    ).sort("created_at", -1).to_list(500)


# ---- PDF lead-gate (download form on Insight PDF blocks) ----
class PdfGateRequest(BaseModel):
    insight_slug: str
    block_id: Optional[str] = None
    file_url: str
    file_title: Optional[str] = ""
    name: str
    email: str
    phone: Optional[str] = ""
    utm: Optional[Dict[str, Any]] = None
    referrer: Optional[str] = None


def _resolve_absolute_url(url: str, request: Request) -> str:
    """Turn a /api/media/... path into a full https:// URL."""
    if not url:
        return ""
    if url.startswith("http://") or url.startswith("https://"):
        return url
    host = request.headers.get("x-forwarded-host") or request.headers.get("host") or "agenciaplaces.com.br"
    return f"https://{host}{url if url.startswith('/') else '/' + url}"


@api_router.post("/insights/pdf-gate")
async def insight_pdf_gate(payload: PdfGateRequest, request: Request):
    """Lead-gate for Insight PDF downloads.

    Captures the visitor's info into `cms_leads` (single pipeline shared with
    LP submissions and the contact form), then returns the absolute download
    URL so the frontend can unlock the download immediately. No email is sent —
    the value is the CMS lead + the on-page confirmation UX.
    """
    if not payload.email or not payload.name or not payload.file_url:
        raise HTTPException(400, "name, email, file_url are required")

    now = datetime.now(timezone.utc).isoformat()
    abs_file = _resolve_absolute_url(payload.file_url, request)

    # Persist as a Lead — appears in /admin/leads pipeline immediately.
    lead_id = str(uuid.uuid4())
    await db.cms_leads.insert_one({
        "id": lead_id,
        "source": f"pdf-gate:{payload.insight_slug}",
        "name": payload.name,
        "email": payload.email,
        "phone": payload.phone or "",
        "company": "",
        "message": f"Baixou o material: {payload.file_title or payload.file_url}",
        "extras": {
            "insight_slug": payload.insight_slug,
            "block_id": payload.block_id,
            "file_url": abs_file,
            "file_title": payload.file_title,
        },
        "utm": payload.utm or {},
        "referrer": payload.referrer or request.headers.get("referer", ""),
        "user_agent": request.headers.get("user-agent", ""),
        "ip": (request.client.host if request.client else "") or "",
        "created_at": now,
    })

    return {"ok": True, "lead_id": lead_id, "file_url": abs_file}


@api_router.get("/content/{coll}")
async def list_coll(coll: str):
    if coll not in COLLECTIONS:
        raise HTTPException(404, "Unknown collection")
    items = await db[f"cms_{coll}"].find({"is_deleted": {"$ne": True}}, {"_id": 0}).sort("order", 1).to_list(1000)
    return items

@api_router.get("/content/{coll}/{item_id}")
async def get_item(coll: str, item_id: str):
    if coll not in COLLECTIONS:
        raise HTTPException(404, "Unknown collection")
    item = await db[f"cms_{coll}"].find_one({"id": item_id, "is_deleted": {"$ne": True}}, {"_id": 0})
    if not item:
        # Try slug
        item = await db[f"cms_{coll}"].find_one({"slug": item_id, "is_deleted": {"$ne": True}}, {"_id": 0})
    if not item:
        raise HTTPException(404, "Not found")
    return item

# ============ MEDIA UPLOAD (static routes registered BEFORE /admin/{coll}) ============
@api_router.post("/admin/upload")
async def upload_file(file: UploadFile = File(...), user: Dict = Depends(get_current_user)):
    ext = (file.filename.rsplit(".", 1)[-1] if "." in (file.filename or "") else "bin").lower()
    file_id = str(uuid.uuid4())
    path = f"{APP_NAME}/media/{file_id}.{ext}"
    data = await file.read()
    # Different limits per media class — videos need more headroom.
    ct = file.content_type or "application/octet-stream"
    is_video = ct.startswith("video/") or ext in {"mp4", "mov", "webm", "m4v", "avi", "mkv"}
    max_bytes = 100 * 1024 * 1024 if is_video else 25 * 1024 * 1024
    if len(data) > max_bytes:
        raise HTTPException(413, f"Max {max_bytes // (1024*1024)}MB per file (this is {'video' if is_video else 'image/doc'})")
    put_object(path, data, ct)
    rec = {
        "id": file_id, "storage_path": path, "filename": file.filename,
        "content_type": ct, "size": len(data), "is_deleted": False,
        "uploader": user.get("email"), "created_at": datetime.now(timezone.utc).isoformat(),
    }
    await db.cms_media.insert_one(rec)
    rec.pop("_id", None)
    rec["url"] = f"/api/media/{file_id}"
    return rec


class UploadUrlIn(BaseModel):
    filename: str
    content_type: Optional[str] = None
    size: int = 0


@api_router.post("/admin/upload-url")
async def upload_url(payload: UploadUrlIn, user: Dict = Depends(get_current_user)):
    """Envio direto do navegador ao bucket (backend s3). Sem isso, arquivo acima
    de 4,5 MB não passa pela função da Vercel. Devolve {direct: false} quando o
    backend não permite; aí o painel usa o /admin/upload de sempre."""
    fname = payload.filename or "arquivo"
    ext = (fname.rsplit(".", 1)[-1] if "." in fname else "bin").lower()
    ct = payload.content_type or "application/octet-stream"
    is_video = ct.startswith("video/") or ext in {"mp4", "mov", "webm", "m4v", "avi", "mkv"}
    max_bytes = 100 * 1024 * 1024 if is_video else 25 * 1024 * 1024
    if payload.size > max_bytes:
        raise HTTPException(413, f"Max {max_bytes // (1024*1024)}MB per file (this is {'video' if is_video else 'image/doc'})")
    file_id = str(uuid.uuid4())
    path = f"{APP_NAME}/media/{file_id}.{ext}"
    signed = presigned_put(path, ct)
    if not signed:
        return {"direct": False}
    await db.cms_pending_uploads.insert_one({
        "id": file_id, "storage_path": path, "filename": fname, "content_type": ct,
        "uploader": user.get("email"), "created_at": datetime.now(timezone.utc),
    })
    return {"direct": True, "id": file_id, "upload": signed}


@api_router.post("/admin/upload-complete/{file_id}")
async def upload_complete(file_id: str, user: Dict = Depends(get_current_user)):
    pending = await db.cms_pending_uploads.find_one({"id": file_id}, {"_id": 0})
    if not pending:
        raise HTTPException(404, "Envio não encontrado ou expirado")
    head = head_object(pending["storage_path"])
    if not head:
        raise HTTPException(400, "O arquivo não chegou ao armazenamento")
    rec = {
        "id": file_id, "storage_path": pending["storage_path"], "filename": pending["filename"],
        "content_type": pending["content_type"], "size": head["size"], "is_deleted": False,
        "uploader": user.get("email"), "created_at": datetime.now(timezone.utc).isoformat(),
    }
    await db.cms_media.insert_one(rec)
    await db.cms_pending_uploads.delete_one({"id": file_id})
    rec.pop("_id", None)
    rec["url"] = f"/api/media/{file_id}"
    return rec


@api_router.post("/admin/seed")
async def seed_content(payload: Dict[str, Any], user: Dict = Depends(get_current_admin)):
    """Bulk import from frontend static data. Idempotent — only seeds if collection empty."""
    out = {}
    for key in KV_KEYS:
        if key in payload and not await db.cms_kv.find_one({"key": key}):
            await db.cms_kv.update_one({"key": key}, {"$set": {"value": payload[key], "updated_at": datetime.now(timezone.utc).isoformat(), "editor": user.get("email")}}, upsert=True)
            out[key] = "seeded"
    for coll in COLLECTIONS:
        if coll in payload and await db[f"cms_{coll}"].count_documents({}) == 0:
            for idx, item in enumerate(payload[coll]):
                item["id"] = item.get("id") or str(uuid.uuid4())
                item["order"] = idx
                item["is_deleted"] = False
                item["created_at"] = datetime.now(timezone.utc).isoformat()
                await db[f"cms_{coll}"].insert_one(item)
            out[coll] = f"seeded {len(payload[coll])} items"
    return out


# --- New admin endpoints declared BEFORE dynamic /admin/{coll} routes to avoid shadowing ---
@api_router.get("/admin/export")
async def export_content(user: Dict = Depends(get_current_admin)):
    """Full snapshot of all CMS content (excluding sessions, versions, media binaries)."""
    out = {"exported_at": datetime.now(timezone.utc).isoformat(), "by": user.get("email"), "kv": {}, "collections": {}}
    for key in KV_KEYS:
        doc = await db.cms_kv.find_one({"key": key}, {"_id": 0})
        if doc:
            out["kv"][key] = doc.get("value")
    for coll in COLLECTIONS:
        items = await db[f"cms_{coll}"].find({"is_deleted": {"$ne": True}}, {"_id": 0}).sort("order", 1).to_list(2000)
        out["collections"][coll] = items
    return out


@api_router.post("/admin/import")
async def import_content(payload: Dict[str, Any], user: Dict = Depends(get_current_admin)):
    """Replace KV + collections with payload. Snapshots current state first."""
    snapshot = await export_content(user)
    await db.cms_versions.insert_one({
        "id": str(uuid.uuid4()), "kind": "import-backup", "ref_key": "full",
        "value": snapshot, "editor": user.get("email"),
        "created_at": datetime.now(timezone.utc).isoformat(),
    })
    counts = {"kv": 0, "collections": {}}
    for key, value in (payload.get("kv") or {}).items():
        if key in KV_KEYS:
            await db.cms_kv.update_one({"key": key}, {"$set": {"value": value, "updated_at": datetime.now(timezone.utc).isoformat(), "editor": user.get("email")}}, upsert=True)
            counts["kv"] += 1
    for coll, items in (payload.get("collections") or {}).items():
        if coll not in COLLECTIONS:
            continue
        await db[f"cms_{coll}"].delete_many({})
        for idx, item in enumerate(items or []):
            item.pop("_id", None)
            item["id"] = item.get("id") or str(uuid.uuid4())
            item["order"] = item.get("order", idx)
            item["is_deleted"] = item.get("is_deleted", False)
            await db[f"cms_{coll}"].insert_one(item)
        counts["collections"][coll] = len(items or [])
    return {"ok": True, "counts": counts}


class UserCreate(BaseModel):
    email: str
    name: Optional[str] = ""
    role: str = "editor"


@api_router.get("/admin/users")
async def list_users(user: Dict = Depends(get_current_admin)):
    items = await db.cms_users.find({}, {"_id": 0}).sort("created_at", -1).to_list(200)
    return items


@api_router.post("/admin/users")
async def create_user(payload: UserCreate, user: Dict = Depends(get_current_admin)):
    email = payload.email.lower().strip()
    if not email or "@" not in email:
        raise HTTPException(400, "Email inválido")
    if payload.role not in ("admin", "editor"):
        raise HTTPException(400, "Role inválido")
    existing = await db.cms_users.find_one({"email": email}, {"_id": 0})
    if existing:
        await db.cms_users.update_one({"email": email}, {"$set": {"role": payload.role, "name": payload.name or existing.get("name"), "updated_at": datetime.now(timezone.utc).isoformat()}})
    else:
        await db.cms_users.insert_one({
            "user_id": f"user_{uuid.uuid4().hex[:12]}", "email": email,
            "name": payload.name, "role": payload.role, "picture": None,
            "created_at": datetime.now(timezone.utc).isoformat(),
            "invited_by": user.get("email"),
        })
    out = await db.cms_users.find_one({"email": email}, {"_id": 0})
    return out


@api_router.delete("/admin/users/{email}")
async def delete_user(email: str, user: Dict = Depends(get_current_admin)):
    email = email.lower().strip()
    if email in ADMIN_EMAILS:
        raise HTTPException(400, "Admins do whitelist não podem ser removidos por esta rota.")
    await db.cms_users.delete_one({"email": email})
    return {"ok": True}


# Media DELETE must be registered BEFORE /admin/{coll}/{item_id}
@api_router.delete("/admin/media/{file_id}")
async def delete_media(file_id: str, user: Dict = Depends(get_current_user)):
    await db.cms_media.update_one({"id": file_id}, {"$set": {"is_deleted": True}})
    return {"ok": True}


# ============ CONCIERGE LEADS (CMS inbox) — declared BEFORE dynamic /admin/{coll} routes ============
@api_router.get("/admin/concierge-logs")
async def list_concierge_logs(
    user: Dict = Depends(get_current_user),
    status: Optional[str] = None,
    q: Optional[str] = None,
    limit: int = 200,
):
    query: Dict[str, Any] = {"is_deleted": {"$ne": True}}
    if status and status != "all":
        query["status"] = status
    if q:
        rx = {"$regex": re.escape(q[:100]), "$options": "i"}
        query["$or"] = [
            {"challenge": rx}, {"location": rx}, {"profile": rx},
            {"development_type": rx}, {"phase": rx},
            {"contact_name": rx}, {"contact_email": rx}, {"contact_phone": rx},
        ]
    items = await db.cms_concierge_logs.find(query, {"_id": 0}).sort("created_at", -1).limit(limit).to_list(limit)
    return items


@api_router.get("/admin/concierge-logs/stats")
async def concierge_stats(user: Dict = Depends(get_current_user)):
    pipeline = [
        {"$match": {"is_deleted": {"$ne": True}}},
        {"$group": {"_id": {"$ifNull": ["$status", "new"]}, "n": {"$sum": 1}}},
    ]
    by_status = {row["_id"] or "new": row["n"] async for row in db.cms_concierge_logs.aggregate(pipeline)}
    total = sum(by_status.values())
    pipeline_phase = [
        {"$match": {"is_deleted": {"$ne": True}}},
        {"$group": {"_id": "$phase", "n": {"$sum": 1}}},
        {"$sort": {"n": -1}}, {"$limit": 10},
    ]
    by_phase = [row async for row in db.cms_concierge_logs.aggregate(pipeline_phase)]
    return {"total": total, "by_status": by_status, "by_phase": [{"phase": r["_id"] or "—", "count": r["n"]} for r in by_phase]}


@api_router.get("/admin/concierge-logs.csv")
async def export_concierge_csv(user: Dict = Depends(get_current_user)):
    items = await db.cms_concierge_logs.find({"is_deleted": {"$ne": True}}, {"_id": 0}).sort("created_at", -1).to_list(5000)
    import csv, io
    buf = io.StringIO()
    cols = ["created_at", "status", "profile", "development_type", "phase", "location", "challenge", "contact_name", "contact_email", "contact_phone", "services", "cta", "source", "notes"]
    w = csv.writer(buf)
    w.writerow(cols)
    for it in items:
        row = []
        for c in cols:
            v = it.get(c, "")
            if isinstance(v, list):
                v = "; ".join(map(str, v))
            row.append(v)
        w.writerow(row)
    return Response(
        content=buf.getvalue(),
        media_type="text/csv",
        headers={"Content-Disposition": "attachment; filename=concierge-leads.csv"},
    )


@api_router.patch("/admin/concierge-logs/{log_id}")
async def update_concierge_log(log_id: str, payload: Dict[str, Any], user: Dict = Depends(get_current_user)):
    allowed = {k: payload[k] for k in ("status", "notes", "contact_name", "contact_email", "contact_phone") if k in payload}
    if not allowed:
        raise HTTPException(400, "Nothing to update")
    allowed["updated_at"] = datetime.now(timezone.utc).isoformat()
    allowed["editor"] = user.get("email")
    r = await db.cms_concierge_logs.update_one({"id": log_id}, {"$set": allowed})
    if not r.matched_count:
        raise HTTPException(404, "Lead not found")
    return {"ok": True}


@api_router.delete("/admin/concierge-logs/{log_id}")
async def delete_concierge_log(log_id: str, user: Dict = Depends(get_current_admin)):
    r = await db.cms_concierge_logs.update_one({"id": log_id}, {"$set": {"is_deleted": True, "deleted_at": datetime.now(timezone.utc).isoformat()}})
    if not r.matched_count:
        raise HTTPException(404, "Lead not found")
    return {"ok": True}


# ============ AI TRANSLATION (CMS content EN/ES from PT source) ============
class TranslateIn(BaseModel):
    fields: Dict[str, Any]                    # {field_name: value} — value may be str, list[str] or HTML str
    target_langs: List[str]                   # subset of ["en","es"]
    context: Optional[str] = "case"           # "case" | "insight" | "job" | "generic" — hints tone/vocab
    preserve_html: bool = True                # if True, HTML tags/attrs are preserved verbatim


LANG_LABEL = {"en": "English (US)", "es": "Spanish (LatAm — Paraguay flavour)"}


async def _translate_one_field(value: Any, target_short: str, context_hint: str, preserve_html: bool) -> Any:
    """Translate a single field via Claude (Emergent LLM Key). Returns the same
    structural shape as the input (list stays a list). Best-effort — returns the
    original value on LLM failure so the admin flow never breaks."""
    if value is None or value == "" or value == []:
        return value
    # Lists translate item-by-item to keep order + array shape.
    if isinstance(value, list):
        out = []
        for it in value:
            out.append(await _translate_one_field(it, target_short, context_hint, preserve_html))
        return out
    if not isinstance(value, str):
        return value

    tgt = LANG_LABEL.get(target_short, target_short)
    html_note = (
        "The input MAY contain HTML tags — preserve every tag, attribute and inline style EXACTLY as-is; "
        "translate ONLY the visible text between tags. NEVER add tags that weren't in the input."
        if preserve_html else ""
    )
    system = (
        f"You are a professional translator for Places, a Brazilian real-estate marketing agency (38 years, "
        f"markets: Brazil / Portugal / Paraguay). Translate the given text from Brazilian Portuguese into {tgt}. "
        f"Rules: (1) Keep proper names (Places, Aldeia do Vale, Level Home Resort, etc.) UNCHANGED. "
        f"(2) Use natural, professional real-estate vocabulary. (3) Never invent facts, dates or prices. "
        f"(4) Never explain — output ONLY the translation. {html_note}"
    )
    text = await _llm_call(system, value)
    if not text:
        return value
    # Strip common conversational fluff Claude sometimes prepends
    text = re.sub(r"^(?:sure!?|here'?s the translation:?|translation:?)\s*", "", text.strip(), flags=re.IGNORECASE).strip()
    return text or value


@api_router.post("/admin/translate")
async def admin_translate(data: TranslateIn, user: Dict = Depends(get_current_user)):
    """Translate a bag of PT source fields into EN/ES in one round-trip.
    Response shape: {"en": {field: translated, ...}, "es": {field: ...}}
    Only requested target_langs are returned. Best-effort; fields whose LLM call
    fails silently keep the original PT value so the admin can retry per-field."""
    if not data.fields:
        raise HTTPException(400, "fields required")
    valid = [l for l in (data.target_langs or []) if l in ("en", "es")]
    if not valid:
        raise HTTPException(400, "target_langs must include at least one of en/es")
    out: Dict[str, Dict[str, Any]] = {}
    for tgt in valid:
        out[tgt] = {}
        for k, v in data.fields.items():
            out[tgt][k] = await _translate_one_field(v, tgt, data.context or "generic", data.preserve_html)
    return out




# ============ AI TRANSLATION — MASS "Translate All" ============
# Iterates over CMS collections (cases, insights, jobs) and, for each doc,
# translates the standard TRANSLATABLE_FIELDS from PT into EN + ES using the
# same _translate_one_field pipeline. Runs in the background so the admin
# doesn't wait; progress is written to `cms_translate_jobs` (singleton doc).
#
# By default `only_missing=True` — skips fields that already have a
# non-empty translation, so re-running is cheap and idempotent (won't waste
# LLM credits re-translating already-translated content).

TRANSLATABLE_FIELDS_BE = {
    "cases":    ["title", "subtitle", "concept", "cover_alt",
                 "situation", "solution", "strategy", "deliveries", "results"],
    "insights": ["title", "summary", "body", "excerpt"],
    "jobs":     ["title", "location", "department", "employment_type",
                 "overview", "responsibilities", "requirements", "extras"],
}


class TranslateAllIn(BaseModel):
    collections: Optional[List[str]] = None    # default = all keys of TRANSLATABLE_FIELDS_BE
    target_langs: Optional[List[str]] = None   # default ["en","es"]
    only_missing: bool = True                  # skip fields already translated
    preserve_html: bool = True


async def _run_translate_all(job_id: str, colls: List[str], langs: List[str], only_missing: bool, preserve_html: bool):
    """Background task — iterates docs and translates missing fields.
    Best-effort: any single-field failure keeps the PT source and continues."""
    try:
        # Compute totals for progress bar
        total_units = 0
        for coll in colls:
            fields = TRANSLATABLE_FIELDS_BE.get(coll, [])
            n = await db[f"cms_{coll}"].count_documents({"is_deleted": {"$ne": True}})
            total_units += n * len(fields) * len(langs)
        await db.cms_translate_jobs.update_one(
            {"id": job_id},
            {"$set": {"total": total_units, "done": 0, "status": "running"}},
        )
        done = 0
        errors: List[str] = []
        for coll in colls:
            fields = TRANSLATABLE_FIELDS_BE.get(coll, [])
            cursor = db[f"cms_{coll}"].find({"is_deleted": {"$ne": True}}, {"_id": 0})
            async for doc in cursor:
                translations = doc.get("translations") or {}
                for lang in langs:
                    lang_dict = dict(translations.get(lang) or {})
                    changed = False
                    for f in fields:
                        pt_val = doc.get(f)
                        if pt_val in (None, "", []):
                            done += 1
                            continue
                        if only_missing and lang_dict.get(f):
                            done += 1
                            continue
                        try:
                            translated = await _translate_one_field(pt_val, lang, coll, preserve_html)
                            lang_dict[f] = translated
                            changed = True
                        except Exception as e:
                            errors.append(f"{coll}/{doc.get('slug') or doc.get('id')}/{lang}/{f}: {e}")
                        done += 1
                        # Persist progress every ~15 units to reduce write pressure
                        if done % 15 == 0:
                            await db.cms_translate_jobs.update_one(
                                {"id": job_id}, {"$set": {"done": done}}
                            )
                    if changed:
                        translations[lang] = lang_dict
                        await db[f"cms_{coll}"].update_one(
                            {"id": doc.get("id")},
                            {"$set": {"translations": translations,
                                      "updated_at": datetime.now(timezone.utc).isoformat()}},
                        )
        await db.cms_translate_jobs.update_one(
            {"id": job_id},
            {"$set": {"status": "done", "done": done, "errors": errors[-20:],
                      "finished_at": datetime.now(timezone.utc).isoformat()}},
        )
    except Exception as e:
        logger.exception("translate-all failed")
        await db.cms_translate_jobs.update_one(
            {"id": job_id},
            {"$set": {"status": "error", "error": str(e)[:500],
                      "finished_at": datetime.now(timezone.utc).isoformat()}},
        )


@api_router.post("/admin/translate-all")
async def admin_translate_all(payload: TranslateAllIn, user: Dict = Depends(get_current_admin)):
    """Kick off a background translate-all job. Only one job runs at a time.
    Client polls GET /admin/translate-all/status to see progress + finish."""
    active = await db.cms_translate_jobs.find_one({"status": "running"}, {"_id": 0})
    if active:
        # Num ambiente serverless a função pode ter sido encerrada no meio do
        # trabalho; um job "rodando" há mais de 20 min é tratado como interrompido.
        try:
            started = datetime.fromisoformat(active.get("started_at", ""))
            if started.tzinfo is None:
                started = started.replace(tzinfo=timezone.utc)
            if datetime.now(timezone.utc) - started > timedelta(minutes=20):
                await db.cms_translate_jobs.update_one({"id": active["id"]}, {"$set": {"status": "interrupted"}})
                active = None
        except (ValueError, TypeError):
            pass
    if active:
        return {"ok": False, "detail": "Já existe uma tradução em andamento.", "job": active}
    colls = [c for c in (payload.collections or list(TRANSLATABLE_FIELDS_BE.keys())) if c in TRANSLATABLE_FIELDS_BE]
    langs = [l for l in (payload.target_langs or ["en", "es"]) if l in ("en", "es")]
    if not colls or not langs:
        raise HTTPException(400, "collections/target_langs inválidos.")
    job_id = str(uuid.uuid4())
    await db.cms_translate_jobs.insert_one({
        "id": job_id, "status": "running", "total": 0, "done": 0,
        "collections": colls, "target_langs": langs, "only_missing": payload.only_missing,
        "started_at": datetime.now(timezone.utc).isoformat(),
        "editor": user.get("email"),
    })
    spawn(_run_translate_all(job_id, colls, langs, payload.only_missing, payload.preserve_html))
    return {"ok": True, "job_id": job_id}


@api_router.get("/admin/translate-all/status")
async def admin_translate_all_status(user: Dict = Depends(get_current_admin)):
    doc = await db.cms_translate_jobs.find_one({}, {"_id": 0}, sort=[("started_at", -1)])
    return doc or {"status": "idle"}


# ============ AUTO-TRANSLATE ON PUBLISH ============
# Quando um Case ou Insight é criado/atualizado e está visível ao público,
# dispara em background a tradução SÓ daquele item (campos ainda vazios) para
# EN/ES. Idempotente: se tudo já está traduzido, nenhuma chamada LLM acontece.

AUTO_TRANSLATE_COLLS = ("cases", "insights")


async def _auto_translate_doc(coll: str, item_id: str):
    """Preenche translations.en/es do doc com os campos PT que faltam."""
    try:
        fields = TRANSLATABLE_FIELDS_BE.get(coll, [])
        if not fields:
            return
        doc = await db[f"cms_{coll}"].find_one({"id": item_id}, {"_id": 0})
        if not doc or doc.get("is_deleted"):
            return
        translations = dict(doc.get("translations") or {})
        any_change = False
        for lang in ("en", "es"):
            lang_dict = dict(translations.get(lang) or {})
            lang_changed = False
            for f in fields:
                pt_val = doc.get(f)
                if pt_val in (None, "", []) or lang_dict.get(f):
                    continue
                try:
                    lang_dict[f] = await _translate_one_field(pt_val, lang, coll, True)
                    lang_changed = True
                except Exception as e:
                    logger.warning(f"auto-translate {coll}/{item_id}/{lang}/{f}: {e}")
            if lang_changed:
                translations[lang] = lang_dict
                any_change = True
        if any_change:
            await db[f"cms_{coll}"].update_one(
                {"id": item_id},
                {"$set": {"translations": translations,
                          "auto_translated_at": datetime.now(timezone.utc).isoformat()}},
            )
    except Exception:
        logger.exception(f"auto-translate failed for {coll}/{item_id}")


def _maybe_auto_translate(coll: str, doc: Dict[str, Any]):
    """Agenda a auto-tradução se o doc é traduzível e está público."""
    if coll not in AUTO_TRANSLATE_COLLS or not doc:
        return
    if doc.get("is_hidden") or doc.get("is_deleted"):
        return
    item_id = doc.get("id")
    if not item_id:
        return
    import asyncio
    spawn(_auto_translate_doc(coll, item_id))


# ============ GEO-SEO ANALYTICS ============
# Lightweight page-view tracker for GeoLanding pages (/:cidade,
# /marketing-imobiliario-:cidade) + admin aggregator. Persists a
# minimal row per visit in `cms_geo_visits`. Aggregation joins with
# `cms_leads` where source starts with "geo:" to surface which cities
# actually convert. Kept intentionally small to preserve LLM budget.

class GeoTrackIn(BaseModel):
    city_slug: str
    variant: Optional[str] = "short"            # "short" | "canonical"
    referrer: Optional[str] = ""
    utm_source: Optional[str] = ""
    utm_medium: Optional[str] = ""
    utm_campaign: Optional[str] = ""


@api_router.post("/geo/track")
async def geo_track(payload: GeoTrackIn, request: Request):
    """Public — logs a single GeoLanding page-view. Client-side throttles via
    sessionStorage so we don't double-count reloads."""
    slug = (payload.city_slug or "").strip().lower()
    if not slug or len(slug) > 80:
        return {"ok": False}
    doc = {
        "id": str(uuid.uuid4()),
        "city_slug": slug,
        "variant": payload.variant or "short",
        "referrer": (payload.referrer or "")[:400],
        "utm_source": payload.utm_source or "",
        "utm_medium": payload.utm_medium or "",
        "utm_campaign": payload.utm_campaign or "",
        "user_agent": request.headers.get("user-agent", "")[:300],
        "ip_hash": None,
        "visited_at": datetime.now(timezone.utc).isoformat(),
    }
    await db.cms_geo_visits.insert_one(doc)
    return {"ok": True}


@api_router.get("/admin/geo-analytics")
async def admin_geo_analytics(days: int = 30, user: Dict = Depends(get_current_admin)):
    """Aggregate top cities by visits + leads for the last `days` days."""
    days = max(1, min(days, 365))
    since = (datetime.now(timezone.utc) - timedelta(days=days)).isoformat()
    visits_pipe = [
        {"$match": {"visited_at": {"$gte": since}}},
        {"$group": {"_id": "$city_slug", "visits": {"$sum": 1},
                    "last_visit": {"$max": "$visited_at"}}},
        {"$sort": {"visits": -1}},
        {"$limit": 200},
    ]
    visits = await db.cms_geo_visits.aggregate(visits_pipe).to_list(200)
    # Leads originating from geo pages (source pattern "geo:<slug>" or referrer contains slug)
    leads_pipe = [
        {"$match": {"created_at": {"$gte": since}, "source": {"$regex": "^geo:"}}},
        {"$group": {"_id": "$source", "leads": {"$sum": 1}}},
    ]
    leads_raw = await db.cms_leads.aggregate(leads_pipe).to_list(500)
    leads_by_slug: Dict[str, int] = {}
    for row in leads_raw:
        src = row.get("_id") or ""
        slug = src.split(":", 1)[1] if ":" in src else src
        leads_by_slug[slug] = row.get("leads", 0)
    out = []
    for v in visits:
        slug = v.get("_id")
        out.append({
            "city_slug": slug,
            "visits": v.get("visits", 0),
            "leads": leads_by_slug.get(slug, 0),
            "last_visit": v.get("last_visit"),
        })
    totals = {
        "visits": sum(x["visits"] for x in out),
        "leads": sum(x["leads"] for x in out),
        "cities_with_traffic": len(out),
    }
    return {"period_days": days, "totals": totals, "rows": out}


# ============ CHATBOT (pré-atendimento — bolha flutuante estilo Emmy) ============
# Public endpoints for chatbot conversation + lead capture, plus admin CRUD for
# the CMS inbox. Config lives in KV key "chatbot_config".

class ChatbotLeadIn(BaseModel):
    name: str
    phone: str
    page_url: Optional[str] = ""
    conversation: Optional[List[Dict[str, Any]]] = []  # [{role:"bot"|"user", text:"..."}]
    interest: Optional[str] = ""

class ChatbotChatIn(BaseModel):
    name: Optional[str] = ""
    phone: Optional[str] = ""
    messages: List[Dict[str, str]]  # [{role:"user"|"assistant", content:"..."}]
    system_prompt: Optional[str] = ""


@api_router.post("/chatbot/lead")
async def chatbot_lead(data: ChatbotLeadIn, request: Request):
    """Persist a chatbot lead capture (name + phone + conversation history) into the CMS inbox."""
    lead_id = str(uuid.uuid4())
    client_host = request.client.host if request.client else None
    doc = {
        "id": lead_id,
        "name": (data.name or "").strip()[:200],
        "phone": (data.phone or "").strip()[:60],
        "interest": (data.interest or "").strip()[:400],
        "page_url": (data.page_url or "")[:500],
        "conversation": data.conversation or [],
        "ip": client_host,
        "user_agent": request.headers.get("user-agent", "")[:300],
        "status": "new",
        "notes": "",
        "created_at": datetime.now(timezone.utc).isoformat(),
        "is_deleted": False,
    }
    await db.cms_chatbot_leads.insert_one(doc)
    return {"ok": True, "id": lead_id}


@api_router.post("/chatbot/chat")
async def chatbot_chat(data: ChatbotChatIn):
    """Free-form chat with the Places pre-attendance bot (Claude via Emergent LLM Key).
    Falls back to a canned polite response if the LLM key is unavailable so the widget still works."""
    if not data.messages:
        raise HTTPException(400, "messages required")
    # Build a single user prompt from the conversation. We keep the last 8 turns to stay short.
    turns = data.messages[-8:]
    transcript = "\n".join([f"{'Cliente' if m.get('role') == 'user' else 'Marina'}: {m.get('content','')}" for m in turns])
    default_system = (
        "Você é Marina, uma consultora de pré-atendimento da Places (agência de marketing imobiliário com 38 anos "
        "de tradição, atuando em Brasil, Portugal e Paraguai). Você conversa com potenciais clientes que chegaram "
        "pelo site. Seja cordial, direta e humana — nunca escreva mais que 2 frases curtas por resposta. Descubra "
        "rapidamente: (1) tipo de projeto imobiliário (lançamento, sustentação, branding, performance), (2) urgência. "
        "Após 2-3 trocas, incentive o cliente a continuar a conversa com um consultor especialista via WhatsApp. "
        "Não invente informações comerciais (preços, prazos, contratos). Responda SEMPRE em português do Brasil."
    )
    system = (data.system_prompt or default_system).strip()
    user_prompt = f"{transcript}\n\nMarina:"
    text = await _llm_call(system, user_prompt)
    if not text:
        text = "Legal! Para eu te conectar com o consultor certo, me diz rapidinho: qual o tipo do seu projeto imobiliário?"
    # Trim trailing role prefix if the model echoed it back.
    text = re.sub(r"^\s*Marina\s*:\s*", "", text).strip()
    return {"reply": text[:1200]}


@api_router.get("/admin/chatbot-leads")
async def list_chatbot_leads(
    limit: int = 200,
    status: Optional[str] = None,
    user: Dict = Depends(get_current_user),
):
    query: Dict[str, Any] = {"is_deleted": {"$ne": True}}
    if status:
        query["status"] = status
    items = await db.cms_chatbot_leads.find(query, {"_id": 0}).sort("created_at", -1).limit(min(limit, 1000)).to_list(limit)
    return items


@api_router.patch("/admin/chatbot-leads/{lead_id}")
async def update_chatbot_lead(lead_id: str, payload: Dict[str, Any], user: Dict = Depends(get_current_user)):
    allowed = {k: v for k, v in payload.items() if k in ("status", "notes")}
    if not allowed:
        raise HTTPException(400, "No editable fields provided")
    r = await db.cms_chatbot_leads.update_one({"id": lead_id}, {"$set": allowed})
    if not r.matched_count:
        raise HTTPException(404, "Lead not found")
    return {"ok": True}


@api_router.delete("/admin/chatbot-leads/{lead_id}")
async def delete_chatbot_lead(lead_id: str, user: Dict = Depends(get_current_admin)):
    r = await db.cms_chatbot_leads.update_one(
        {"id": lead_id},
        {"$set": {"is_deleted": True, "deleted_at": datetime.now(timezone.utc).isoformat()}},
    )
    if not r.matched_count:
        raise HTTPException(404, "Lead not found")
    return {"ok": True}




@api_router.post("/admin/{coll}")
async def create_item(coll: str, payload: Dict[str, Any], user: Dict = Depends(get_current_user)):
    if coll not in COLLECTIONS:
        raise HTTPException(404, "Unknown collection")
    payload["id"] = payload.get("id") or str(uuid.uuid4())
    payload["created_at"] = datetime.now(timezone.utc).isoformat()
    payload["updated_at"] = payload["created_at"]
    payload["editor"] = user.get("email")
    payload["is_deleted"] = False
    if "order" not in payload:
        payload["order"] = await db[f"cms_{coll}"].count_documents({})
    await db[f"cms_{coll}"].insert_one(payload)
    _maybe_auto_translate(coll, payload)
    return _strip_id(payload)

# Literal admin route MUST come before parameterized /admin/{coll}/{item_id}
@api_router.put("/admin/applications/{aid}")
async def update_application(aid: str, payload: Dict, user: Dict = Depends(get_current_admin)):
    payload.pop("_id", None)
    payload["updated_at"] = datetime.now(timezone.utc).isoformat()
    r = await db.cms_applications.update_one({"id": aid}, {"$set": payload})
    if not r.matched_count:
        raise HTTPException(404)
    return await db.cms_applications.find_one({"id": aid}, {"_id": 0})


@api_router.put("/admin/{coll}/{item_id}")
async def update_item(coll: str, item_id: str, payload: Dict[str, Any], user: Dict = Depends(get_current_user)):
    if coll not in COLLECTIONS:
        raise HTTPException(404, "Unknown collection")
    prev = await db[f"cms_{coll}"].find_one({"id": item_id}, {"_id": 0})
    if not prev:
        raise HTTPException(404, "Not found")
    await db.cms_versions.insert_one({
        "id": str(uuid.uuid4()), "kind": coll, "ref_key": item_id,
        "value": prev, "editor": user.get("email"),
        "created_at": datetime.now(timezone.utc).isoformat(),
    })
    payload["updated_at"] = datetime.now(timezone.utc).isoformat()
    payload["editor"] = user.get("email")
    payload.pop("_id", None)
    await db[f"cms_{coll}"].update_one({"id": item_id}, {"$set": payload})
    out = await db[f"cms_{coll}"].find_one({"id": item_id}, {"_id": 0})
    # Auto-invalidate cached audio narration whenever a narrative field of a
    # case changes — otherwise visitors would keep hearing the old MP3 until
    # someone manually clicks "invalidate cache" in the CMS.
    if coll == "cases":
        AUDIO_FIELDS = {"title", "developer", "city", "situation", "solution", "strategy", "deliveries", "results"}
        changed = any(prev.get(k) != payload.get(k) for k in AUDIO_FIELDS if k in payload)
        if changed and out and out.get("slug"):
            try:
                slug = out["slug"]
                key = init_storage()
                if key:
                    for lang in ("pt", "en", "es"):
                        path = f"{APP_NAME}/audio/case-{slug}-{lang}.mp3"
                        try:
                            delete_object(path)
                        except Exception:
                            pass
            except Exception as e:
                logger.warning(f"Auto audio-cache invalidation failed: {e}")
    _maybe_auto_translate(coll, out)
    return out

@api_router.delete("/admin/{coll}/{item_id}")
async def delete_item(coll: str, item_id: str, user: Dict = Depends(get_current_user)):
    if coll not in COLLECTIONS:
        raise HTTPException(404, "Unknown collection")
    await db[f"cms_{coll}"].update_one({"id": item_id}, {"$set": {"is_deleted": True, "deleted_at": datetime.now(timezone.utc).isoformat(), "editor": user.get("email")}})
    return {"ok": True}

@api_router.post("/admin/{coll}/reorder")
async def reorder(coll: str, payload: Dict[str, Any], user: Dict = Depends(get_current_user)):
    if coll not in COLLECTIONS:
        raise HTTPException(404, "Unknown collection")
    ids = payload.get("ids", [])
    for idx, _id in enumerate(ids):
        await db[f"cms_{coll}"].update_one({"id": _id}, {"$set": {"order": idx}})
    return {"ok": True}


# ============ MEDIA LIST/SERVE ============
@api_router.get("/admin/media")
async def list_media(user: Dict = Depends(get_current_user)):
    items = await db.cms_media.find({"is_deleted": False}, {"_id": 0}).sort("created_at", -1).to_list(500)
    for it in items:
        it["url"] = f"/api/media/{it['id']}"
    return items

@api_router.get("/media/{file_id}")
async def serve_media(file_id: str):
    rec = await db.cms_media.find_one({"id": file_id, "is_deleted": False}, {"_id": 0})
    if not rec:
        raise HTTPException(404, "Not found")
    return public_media_response(rec["storage_path"], content_type=rec.get("content_type"))


# ============ VERSIONS ============
@api_router.get("/admin/versions")
async def list_versions(kind: Optional[str] = None, ref_key: Optional[str] = None, limit: int = 50, user: Dict = Depends(get_current_user)):
    q = {}
    if kind: q["kind"] = kind
    if ref_key: q["ref_key"] = ref_key
    items = await db.cms_versions.find(q, {"_id": 0}).sort("created_at", -1).limit(limit).to_list(limit)
    return items

@api_router.post("/admin/versions/{version_id}/restore")
async def restore_version(version_id: str, user: Dict = Depends(get_current_user)):
    v = await db.cms_versions.find_one({"id": version_id}, {"_id": 0})
    if not v:
        raise HTTPException(404, "Version not found")
    kind = v["kind"]; ref_key = v["ref_key"]; value = v["value"]
    if kind == "kv":
        await db.cms_kv.update_one({"key": ref_key}, {"$set": {"value": value, "updated_at": datetime.now(timezone.utc).isoformat(), "editor": user.get("email")}}, upsert=True)
    elif kind in COLLECTIONS:
        value.pop("_id", None)
        value["updated_at"] = datetime.now(timezone.utc).isoformat()
        await db[f"cms_{kind}"].update_one({"id": ref_key}, {"$set": value}, upsert=True)
    return {"ok": True}


# ============ AI Endpoints (unchanged) ============
class ConciergeAnswer(BaseModel):
    # All fields optional because CMS-driven concierge steps can have arbitrary keys.
    # Custom step keys land in the extra dict (model_config allow="allow").
    model_config = {"extra": "allow"}
    profile: Optional[str] = ""
    development_type: Optional[str] = ""
    phase: Optional[str] = ""
    challenge: Optional[str] = ""
    location: Optional[str] = ""
    contact_name: Optional[str] = ""
    contact_email: Optional[str] = ""
    contact_phone: Optional[str] = ""

class CaseSummaryRequest(BaseModel):
    title: str; situation: str; solution: str; strategy: str; deliveries: str; results: Optional[str] = ""

class RecommendationRequest(BaseModel):
    development_type: str; objective: str; location: Optional[str] = ""; moment: str


async def _llm_call(system: str, user: str) -> str:
    if not llm_key():
        return ""
    try:
        from llm import LlmChat, UserMessage
        chat = LlmChat(api_key=llm_key(), session_id=f"places-{uuid.uuid4()}", system_message=system).with_model("anthropic", "claude-sonnet-4-6")
        result = await chat.send_message(UserMessage(text=user))
        return result if isinstance(result, str) else str(result)
    except Exception as e:
        logger.error(f"LLM call failed: {e}")
        return ""

def _extract_json(text: str):
    try:
        m = re.search(r"\{[\s\S]*\}", text)
        if m: return json.loads(m.group(0))
    except Exception:
        return None

@api_router.get("/")
async def root():
    return {"message": "Places Agency API + CMS", "status": "ok"}


_health_cache: Dict[str, Any] = {}


@api_router.get("/health")
async def health():
    """Diagnóstico da migração: banco, armazenamento e provedores em uso.
    Sem dados nem credenciais. O teste do armazenamento fica em cache por 5 min."""
    import time
    from llm import provider as ai_provider
    from emailer import email_provider
    from auth_google import auth_provider
    from storage import health as storage_health
    db_status = {"ok": False}
    try:
        await db.command("ping")
        db_status = {"ok": True, "name": os.environ.get("DB_NAME")}
    except Exception as e:  # noqa: BLE001
        db_status["error"] = type(e).__name__
    cached = _health_cache.get("storage")
    if not cached or time.time() - cached[0] > 300:
        cached = (time.time(), await asyncio.to_thread(storage_health))
        _health_cache["storage"] = cached
    return {
        "database": db_status,
        "storage": cached[1],
        "ai": ai_provider(),
        "email": email_provider(),
        "auth": auth_provider(),
        "region": os.environ.get("VERCEL_REGION"),
    }

async def _log_concierge(data: ConciergeAnswer, result: Dict, request: Request, source: str):
    """Persist every concierge interaction for the CMS lead inbox."""
    try:
        client_host = request.client.host if request.client else None
        await db.cms_concierge_logs.insert_one({
            "id": str(uuid.uuid4()),
            "profile": data.profile,
            "development_type": data.development_type,
            "phase": data.phase,
            "challenge": data.challenge,
            "location": data.location or "",
            "services": result.get("services", []),
            "case_tags": result.get("caseTags", []),
            "insight_topics": result.get("insightTopics", []),
            "cta": result.get("cta", ""),
            "reasoning": result.get("reasoning", ""),
            "source": source,
            "ip": client_host,
            "user_agent": request.headers.get("user-agent", "")[:300],
            "contact_name": data.contact_name or "",
            "contact_email": data.contact_email or "",
            "contact_phone": data.contact_phone or "",
            "status": "new",
            "notes": "",
            "created_at": datetime.now(timezone.utc).isoformat(),
        })
    except Exception as e:
        logger.error(f"Concierge log save failed: {e}")


@api_router.post("/ai/concierge")
async def concierge(data: ConciergeAnswer, request: Request):
    system = "Você é o concierge digital da Places. Responda APENAS JSON com chaves: services (array 2-3), caseTags (array), insightTopics (array 2), cta (string), reasoning (string). Serviços possíveis: Projeto de Lançamento Full, Projeto de Sustentação Full, Projeto Smart, Branding Imobiliário, Performance Digital, Placemaking, Gestão de Crise, Consultoria Estratégica, SDR, Campanha Comercial."
    user = f"Perfil: {data.profile}\nTipo: {data.development_type}\nFase: {data.phase}\nDesafio: {data.challenge}\nLocalização: {data.location}"
    text = await _llm_call(system, user)
    parsed = _extract_json(text) if text else None
    if parsed and "services" in parsed:
        await _log_concierge(data, parsed, request, "llm")
        return parsed
    phase = (data.phase or "").lower()
    services = ["Consultoria Estratégica", "Branding Imobiliário", "Performance Digital"]
    if "lan" in phase: services = ["Projeto de Lançamento Full", "Branding Imobiliário", "Performance Digital"]
    elif "sust" in phase or "estoque" in phase: services = ["Projeto de Sustentação Full", "Campanha Comercial", "Performance Digital"]
    elif "crise" in phase: services = ["Gestão de Crise", "Consultoria Estratégica", "Campanha Comercial"]
    elif "produto" in phase: services = ["Consultoria Estratégica", "Placemaking", "Branding Imobiliário"]
    fallback = {"services": services, "caseTags": ["Branding", "Lançamento", "Performance"], "insightTopics": ["Branding", "Performance"], "cta": "Vamos conversar sobre o seu próximo empreendimento.", "reasoning": f"Para a fase '{data.phase}', estes serviços formam a base ideal."}
    await _log_concierge(data, fallback, request, "fallback")
    return fallback

@api_router.post("/ai/summarize-case")
async def summarize_case(data: CaseSummaryRequest):
    system = "Você é um analista. Resuma em EXATAMENTE 5 bullets curtos (máx 18 palavras), PT-BR. JSON apenas: {\"points\":[\"...\"]}."
    user = f"Case: {data.title}\nSituação: {data.situation}\nSolução: {data.solution}\nEstratégia: {data.strategy}\nEntregas: {data.deliveries}\nResultados: {data.results}"
    text = await _llm_call(system, user)
    parsed = _extract_json(text) if text else None
    if parsed and "points" in parsed:
        return parsed
    return {"points": [f"Desafio: {data.situation[:80]}", f"Solução: {data.solution[:80]}", f"Estratégia: {data.strategy[:80]}", f"Entregas: {data.deliveries[:80]}", f"Resultado: {(data.results or 'Performance acima da média do setor')[:80]}"]}

@api_router.post("/ai/recommend-services")
async def recommend_services(data: RecommendationRequest):
    system = "Você é o recomendador de serviços da Places. JSON apenas: {\"services\":[\"...\"],\"why\":\"...\"}."
    user = f"Tipo: {data.development_type}\nObjetivo: {data.objective}\nMomento: {data.moment}\nLocalização: {data.location}"
    text = await _llm_call(system, user)
    parsed = _extract_json(text) if text else None
    if parsed and "services" in parsed:
        return parsed
    return {"services": ["Projeto de Lançamento Full", "Branding Imobiliário", "Performance Digital"], "why": "Combinação que cobre conceito, identidade e aquisição de leads."}


# ============ TTS (Text-to-Speech) ============
class TTSRequest(BaseModel):
    text: str
    voice: Optional[str] = "nova"  # female voice: nova/shimmer/coral
    lang: Optional[str] = "pt"
    speed: Optional[float] = 1.0


def _voice_for_lang(lang: str, requested: str) -> str:
    """Map lang -> default female voice if user didn't pick explicitly."""
    return requested or "nova"


@api_router.post("/ai/tts")
async def tts_generate(payload: TTSRequest):
    if not media_key():
        raise HTTPException(503, "TTS not configured")
    text = (payload.text or "").strip()[:4000]
    if not text:
        raise HTTPException(400, "Empty text")
    try:
        from llm import OpenAITextToSpeech
        tts = OpenAITextToSpeech(api_key=media_key())
        audio_bytes = await tts.generate_speech(
            text=text,
            model="tts-1",
            voice=_voice_for_lang(payload.lang, payload.voice),
            speed=payload.speed or 1.0,
            response_format="mp3",
        )
        return Response(content=audio_bytes, media_type="audio/mpeg", headers={"Cache-Control": "public, max-age=3600"})
    except Exception as e:
        logger.error(f"TTS failed: {e}")
        raise HTTPException(502, f"TTS error: {e}")


@api_router.get("/ai/tts/case/{slug}")
async def tts_case(slug: str, lang: str = "pt"):
    """Generate (and cache) audio narration for a case. Cached in object storage by slug+lang."""
    cache_path = f"{APP_NAME}/audio/case-{slug}-{lang}.mp3"
    # Try cache hit
    try:
        data, ct = get_object(cache_path)
        if data:
            return Response(content=data, media_type="audio/mpeg", headers={"Cache-Control": "public, max-age=86400"})
    except Exception:
        pass

    case = await db.cms_cases.find_one({"slug": slug, "is_deleted": {"$ne": True}}, {"_id": 0})
    if not case:
        raise HTTPException(404, "Case not found")

    # Build narration text in the requested language
    intros = {
        "pt": f"Case {case.get('title','')} para {case.get('developer','')} em {case.get('city','')}.",
        "en": f"Case study: {case.get('title','')} for {case.get('developer','')} in {case.get('city','')}.",
        "es": f"Caso {case.get('title','')} para {case.get('developer','')} en {case.get('city','')}.",
    }
    labels = {
        "pt": {"situation": "Situação.", "solution": "Solução.", "strategy": "Estratégia.", "deliveries": "Entregas.", "results": "Resultados."},
        "en": {"situation": "Situation.", "solution": "Solution.", "strategy": "Strategy.", "deliveries": "Deliveries.", "results": "Results."},
        "es": {"situation": "Situación.", "solution": "Solución.", "strategy": "Estrategia.", "deliveries": "Entregas.", "results": "Resultados."},
    }
    lang_key = lang if lang in labels else "pt"
    lbl = labels[lang_key]
    parts = [intros[lang_key]]
    # Strip HTML tags (case fields go through TinyMCE and may contain markup)
    # so the TTS voice reads clean text — much faster and more natural.
    strip_html = re.compile(r"<[^>]+>")
    for k in ("situation", "solution", "strategy", "deliveries", "results"):
        raw = (case.get(k) or "").strip()
        if raw:
            clean = strip_html.sub(" ", raw)
            clean = re.sub(r"\s+", " ", clean).strip()
            parts.append(f"{lbl[k]} {clean}")
    # Cap at ~1800 chars → about 1 minute of speech. Keeps generation < 15s on
    # the first hit and total MP3 under 1.5 MB, which the browser can start
    # playing quickly. Fields that don't fit are simply omitted from the end.
    full_text = " ".join(parts)[:1800]
    if not full_text:
        raise HTTPException(400, "Case has no narratable content")

    audio_bytes: bytes = b""
    try:
        from llm import OpenAITextToSpeech
        tts = OpenAITextToSpeech(api_key=media_key())
        audio_bytes = await tts.generate_speech(text=full_text, model="tts-1", voice="nova", response_format="mp3")
    except Exception as e:
        logger.error(f"Case TTS failed for {slug}/{lang}: {e}")
        raise HTTPException(502, f"TTS error: {e}")

    # Cache in object storage (best-effort)
    try:
        put_object(cache_path, audio_bytes, "audio/mpeg")
    except Exception as e:
        logger.warning(f"Audio cache write failed: {e}")

    return Response(content=audio_bytes, media_type="audio/mpeg", headers={"Cache-Control": "public, max-age=86400"})


@api_router.delete("/admin/audio-cache/case/{slug}")
async def invalidate_case_audio(slug: str, user: Dict = Depends(get_current_user)):
    """Wipe cached audio so the next request regenerates it."""
    deleted = []
    for lang in ("pt", "en", "es"):
        path = f"{APP_NAME}/audio/case-{slug}-{lang}.mp3"
        try:
            key = init_storage()
            if not key:
                continue
            if delete_object(path):
                deleted.append(lang)
        except Exception:
            pass
    return {"ok": True, "invalidated": deleted}


# ============ STATUS ============
class StatusCheck(BaseModel):
    id: str = Field(default_factory=lambda: str(uuid.uuid4()))
    client_name: str
    timestamp: datetime = Field(default_factory=lambda: datetime.now(timezone.utc))

class StatusCheckCreate(BaseModel):
    client_name: str

@api_router.post("/status", response_model=StatusCheck)
async def create_status_check(input: StatusCheckCreate):
    obj = StatusCheck(**input.model_dump())
    d = obj.model_dump()
    d['timestamp'] = d['timestamp'].isoformat()
    await db.status_checks.insert_one(d)
    return obj

@api_router.get("/status", response_model=List[StatusCheck])
async def get_status_checks():
    items = await db.status_checks.find({}, {"_id": 0}).to_list(1000)
    for c in items:
        if isinstance(c['timestamp'], str):
            c['timestamp'] = datetime.fromisoformat(c['timestamp'])
    return items


# ============ CLIENT AREA (Portal do Cliente) ============
# Register client-facing routes (/api/client/*) and admin-side management routes.
from client_area import router as client_router, register_client_routes, register_admin_client_routes  # noqa
from fastapi import APIRouter as _APIRouter
_client_admin_router = _APIRouter(prefix="/api/admin")
register_client_routes(db)
register_admin_client_routes(_client_admin_router, db, get_current_admin)

# ============ INTELIGÊNCIA (área do cliente) ============
# Ingestão de planilhas → dashboard adaptativo → insights de IA (GPT-6 Luna).
from client_area import make_get_current_client  # noqa
from intelligence import register_intel_routes, register_intel_admin_routes  # noqa
from research_reader import register_research_routes  # noqa
from products import register_product_routes, register_product_admin_routes  # noqa
from product_sheet import register_product_sheet_routes  # noqa
from demands_catalog import register_demand_catalog_routes  # noqa
from clickup import register_clickup_routes, register_clickup_admin_routes  # noqa
from trends import register_trend_routes  # noqa
from publications import register_publication_routes, register_publication_admin_routes  # noqa
from governance import register_governance_routes, register_governance_admin_routes  # noqa
from contracts import register_contract_routes, register_contract_admin_routes  # noqa
from approvals import register_approval_routes, register_approval_admin_routes  # noqa
from product_files import register_product_file_routes, register_product_file_admin_routes  # noqa
from client_area_hub import register_client_hub_routes  # noqa
from hierarchy import register_hierarchy_routes, register_hierarchy_admin_routes  # noqa
from business_metrics import register_bi_routes, register_bi_admin_routes  # noqa
register_product_routes(client_router, db, make_get_current_client(db))
register_product_sheet_routes(client_router, make_get_current_client(db))
register_demand_catalog_routes(client_router, make_get_current_client(db))
register_clickup_routes(client_router, db, make_get_current_client(db))
register_clickup_admin_routes(_client_admin_router, db, get_current_admin)
register_intel_routes(client_router, db, make_get_current_client(db), put_object, get_object)
register_research_routes(client_router, db, make_get_current_client(db), put_object, get_object)
register_trend_routes(client_router, db, make_get_current_client(db))
register_publication_routes(client_router, db, make_get_current_client(db), get_object)
register_intel_admin_routes(_client_admin_router, db, get_current_admin, put_object)
register_product_admin_routes(_client_admin_router, db, get_current_admin)
register_publication_admin_routes(_client_admin_router, db, get_current_admin, put_object)
register_governance_routes(client_router, db, make_get_current_client(db), get_object)
register_governance_admin_routes(_client_admin_router, db, get_current_admin, put_object)
register_contract_routes(client_router, db, make_get_current_client(db), get_object)
register_contract_admin_routes(_client_admin_router, db, get_current_admin, put_object)
register_approval_routes(client_router, db, make_get_current_client(db), get_object)
register_approval_admin_routes(_client_admin_router, db, get_current_admin, put_object)
register_product_file_routes(client_router, db, make_get_current_client(db), put_object, get_object)
register_product_file_admin_routes(_client_admin_router, db, get_current_admin, put_object)
register_client_hub_routes(_client_admin_router, db, get_current_admin)
register_hierarchy_routes(client_router, db, make_get_current_client(db))
register_hierarchy_admin_routes(_client_admin_router, db, get_current_admin)
register_bi_routes(client_router, db, make_get_current_client(db))
register_bi_admin_routes(_client_admin_router, db, get_current_admin)

# ============ RECORRÊNCIA: fechamento, movimentos, radar, alertas e análise ============
from engagement import register_engagement_routes, register_engagement_admin_routes  # noqa
from monthly_close import register_report_routes, register_report_admin_routes, run_monthly_close  # noqa
from recommendations import (  # noqa
    register_recommendation_routes, register_recommendation_admin_routes, run_weekly_recommendations,
)
from market_radar import register_radar_routes  # noqa
from ai_analyst import register_analyst_routes  # noqa
register_engagement_routes(client_router, db, make_get_current_client(db))
register_engagement_admin_routes(_client_admin_router, db, get_current_admin)
register_report_routes(client_router, db, make_get_current_client(db))
register_report_admin_routes(_client_admin_router, db, get_current_admin)
register_recommendation_routes(client_router, db, make_get_current_client(db))
register_recommendation_admin_routes(_client_admin_router, db, get_current_admin)
register_radar_routes(client_router, db, make_get_current_client(db))
register_analyst_routes(client_router, db, make_get_current_client(db))

# ============ CENTRAL DE CONHECIMENTO DO PRODUTO (DNA, visão estratégica, personas) ============
from product_knowledge import register_knowledge_admin_routes, register_knowledge_client_routes  # noqa
register_knowledge_admin_routes(_client_admin_router, db, get_current_admin, get_object)
register_knowledge_client_routes(client_router, db, make_get_current_client(db))


# ============ CRONS DA PLATAFORMA ============
def _cron_authorized(authorization: Optional[str]) -> bool:
    import hmac
    secret = os.environ.get("WEBHOOK_CRON_SECRET") or ""
    if not secret or not authorization or not authorization.startswith("Bearer "):
        return False
    return hmac.compare_digest(authorization.split(" ", 1)[1].strip(), secret)


@api_router.post("/cron/monthly-close")
async def cron_monthly_close(background: BackgroundTasks, request: Request):
    # Cron endpoints must ack 2xx immediately; enqueue/background the actual work.
    if not _cron_authorized(request.headers.get("authorization")):
        raise HTTPException(401, "Não autorizado")
    run_id = request.headers.get("X-Webhook-Id") or ""
    if run_id and await db.cms_cron_runs.find_one({"run_id": run_id}):
        return {"status": "duplicado"}
    await db.cms_cron_runs.insert_one({"run_id": run_id or str(uuid.uuid4()), "job": "monthly-close",
                                       "at": datetime.now(timezone.utc).isoformat()})
    background.add_task(run_monthly_close, db, None)
    return {"status": "aceito"}


@api_router.post("/cron/weekly-signals")
async def cron_weekly_signals(background: BackgroundTasks, request: Request):
    # Cron endpoints must ack 2xx immediately; enqueue/background the actual work.
    if not _cron_authorized(request.headers.get("authorization")):
        raise HTTPException(401, "Não autorizado")
    run_id = request.headers.get("X-Webhook-Id") or ""
    if run_id and await db.cms_cron_runs.find_one({"run_id": run_id}):
        return {"status": "duplicado"}
    await db.cms_cron_runs.insert_one({"run_id": run_id or str(uuid.uuid4()), "job": "weekly-signals",
                                       "at": datetime.now(timezone.utc).isoformat()})
    background.add_task(run_weekly_recommendations, db)
    return {"status": "aceito"}


# Extend KV_KEYS whitelist with client-area keys
KV_KEYS.extend(["client_briefing_config", "client_integrations", "client_area_config", "careers_config", "history_timeline"])


# ============ CAREERS / VAGAS ============
class JobModel(BaseModel):
    title: str
    location: str = ""
    department: str = ""
    employment_type: str = "CLT"
    overview: str = ""
    responsibilities: List[str] = []
    requirements: List[str] = []
    extras: List[str] = []
    is_open: bool = True
    order: int = 0


class ApplicationModel(BaseModel):
    job_id: str
    job_title: str
    name: str
    birthdate: Optional[str] = None
    city_state: str = ""
    email: str = ""
    phone: str = ""
    linkedin: str
    portfolio: Optional[str] = ""
    salary_expectation: Optional[str] = ""
    availability: Optional[str] = ""
    message: Optional[str] = ""


@api_router.post("/content/apply")
async def apply_job(payload: ApplicationModel):
    doc = payload.model_dump()
    doc["id"] = f"app_{uuid.uuid4().hex[:12]}"
    doc["status"] = "received"
    doc["created_at"] = datetime.now(timezone.utc).isoformat()
    doc["is_deleted"] = False
    await db.cms_applications.insert_one(doc)
    doc.pop("_id", None)
    return {"ok": True, "id": doc["id"]}


@api_router.get("/admin/applications")
async def list_applications(user: Dict = Depends(get_current_admin)):
    return await db.cms_applications.find({"is_deleted": {"$ne": True}}, {"_id": 0}).sort("created_at", -1).to_list(1000)


# ============ AI PICTOGRAM (for 38 anos timeline) ============
@api_router.post("/ai/generate-icon")
async def generate_pictogram(payload: Dict, user: Dict = Depends(get_current_admin)):
    """Generate a minimalist pictogram icon for a timeline event via GPT Image 1 (Emergent LLM Key)."""
    prompt = (payload.get("prompt") or "").strip()
    if not prompt:
        raise HTTPException(400, "prompt required")
    try:
        from llm import OpenAIImageGeneration
        full_prompt = (
            "Minimalist single-color pictogram icon, flat design, thin bold lines, "
            "solid orange color (#FF5E00) on pure transparent background, "
            f"conceptually representing: {prompt}. "
            "Editorial, geometric, professional. No text, no letters, no words. "
            "Centered composition, square, high contrast, elegant, iconographic."
        )
        api_key = media_key()
        if not api_key:
            raise HTTPException(500, "Geração de imagem não configurada (OPENAI_API_KEY)")
        gen = OpenAIImageGeneration(api_key=api_key)
        images = await gen.generate_images(prompt=full_prompt, model="gpt-image-1", number_of_images=1, quality="low")
        if not images:
            raise HTTPException(500, "No image returned")
        img_bytes = images[0]
        file_id = str(uuid.uuid4())
        path = f"{APP_NAME}/media/{file_id}.png"
        put_object(path, img_bytes, "image/png")
        rec = {
            "id": file_id, "storage_path": path, "filename": f"ai_icon_{file_id[:8]}.png",
            "content_type": "image/png", "size": len(img_bytes), "is_deleted": False,
            "uploader": user.get("email"), "created_at": datetime.now(timezone.utc).isoformat(),
        }
        await db.cms_media.insert_one(rec)
        return {"url": f"/api/media/{file_id}", "id": file_id}
    except HTTPException:
        raise
    except Exception as e:
        logger.error(f"Icon gen failed: {e}")
        raise HTTPException(500, f"Icon generation failed: {str(e)[:200]}")


register_google_auth_routes(api_router, db)

from auth_email import register_email_code_routes  # noqa: E402
from emailer import send_email as _send_email, email_provider as _email_provider  # noqa: E402
from auth_google import auth_provider as _auth_provider  # noqa: E402


def _google_login_available() -> bool:
    p = _auth_provider()
    if p == "google":
        return bool(os.environ.get("GOOGLE_CLIENT_ID"))
    return p == "emergent"


register_email_code_routes(api_router, db, ADMIN_EMAILS, grant_admin_session, _send_email,
                           _email_provider, _google_login_available)

from migration import register_migration_routes  # noqa: E402
register_migration_routes(api_router, db, get_current_user, get_current_admin, get_object, sorted(COLLECTIONS))

from migration_pull import register_migration_pull_routes  # noqa: E402
register_migration_pull_routes(api_router, db, get_current_admin, put_object, sorted(COLLECTIONS))

from backup import register_backup_routes  # noqa: E402
register_backup_routes(api_router, db, get_current_user, get_current_admin)

app.include_router(_client_admin_router)
app.include_router(api_router)
app.include_router(client_router)


# ============ SEO — sitemap.xml & robots.txt ============
# Available at BOTH /sitemap.xml and /api/sitemap.xml (same for robots) — the ingress in this
# preview only routes /api/* to backend, so the /api variants are what actually reach the browser.
# The /sitemap.xml and /robots.txt at the root are handled via a Netlify-style _redirects file
# in the frontend `public/` folder, which proxies them to the /api/ variants at build time.

LOCALES_META = [
    {"code": "pt-BR", "prefix": "pt-br", "market": "BR", "cases_slug": "cases",    "contact_slug": "contato",  "services_slug": "servicos",  "careers_slug": "carreiras", "privacy_slug": "privacidade"},
    {"code": "pt-PT", "prefix": "pt-pt", "market": "PT", "cases_slug": "projetos", "contact_slug": "contacto", "services_slug": "servicos",  "careers_slug": "carreiras", "privacy_slug": "privacidade"},
    {"code": "es-PY", "prefix": "es-py", "market": "PY", "cases_slug": "casos",    "contact_slug": "contacto", "services_slug": "servicios", "careers_slug": "carreras",  "privacy_slug": "privacidad"},
]


def _is_production_env(request: Request = None) -> bool:
    """Return True when running in the production environment.
    Detection order:
      1. APP_ENV env var explicitly set to 'production' → always trust it.
      2. Otherwise, inspect the request's Host header (or PUBLIC_SITE_URL) —
         if it matches the Places custom production domain, treat as prod.
      3. Fallback: preview.
    This way the sitemap starts working the moment the custom domain is
    connected, without requiring a manual env change on the deploy panel.
    """
    if (os.environ.get("APP_ENV") or "").lower() == "production":
        return True
    prod_hosts = ("agenciaplaces.com.br", "www.agenciaplaces.com.br")
    if request is not None:
        host = (request.headers.get("host") or "").lower()
        if any(host == h or host.endswith("." + h) for h in prod_hosts):
            return True
    site_url = (os.environ.get("PUBLIC_SITE_URL") or "").lower()
    return any(h in site_url for h in prod_hosts)


async def _build_sitemap_xml(request: Request) -> str:
    """Multi-region sitemap: emits every public URL under /pt-br/, /pt-pt/, /es-py/,
    plus hreflang alternates and x-default for each. The base URL comes from
    PUBLIC_SITE_URL env → CMS seo.site_url → the request's origin (last resort).
    Preview environments are excluded — the endpoint returns an empty sitemap
    when APP_ENV != 'production' so the temporary domain never gets indexed."""
    seo_kv = await db.cms_kv.find_one({"key": "seo"}, {"_id": 0, "value": 1})
    seo = ((seo_kv or {}).get("value") or {}) if seo_kv else {}
    # Base URL preference order (production-first):
    #   1. Request Host header when it's the Places production custom domain →
    #      guarantees the sitemap always advertises the canonical www-less URL
    #      even if PUBLIC_SITE_URL wasn't updated after the domain was linked.
    #   2. PUBLIC_SITE_URL env var (typically set to the Emergent hostname).
    #   3. cms.seo.site_url document field.
    #   4. Request base_url as last resort.
    prod_hosts = ("agenciaplaces.com.br", "www.agenciaplaces.com.br")
    req_host = (request.headers.get("host") or "").lower()
    if any(req_host == h or req_host.endswith("." + h) for h in prod_hosts):
        # Production always over HTTPS.
        base = "https://agenciaplaces.com.br"
    else:
        env_base = (os.environ.get("PUBLIC_SITE_URL") or "").rstrip("/")
        base = env_base or (seo.get("site_url") or "").rstrip("/") or str(request.base_url).rstrip("/").replace("/api", "")
    now = datetime.now(timezone.utc).strftime("%Y-%m-%d")

    if not _is_production_env(request):
        # Preview / staging — return a minimal empty sitemap so crawlers get nothing to index.
        return '<?xml version="1.0" encoding="UTF-8"?>\n<urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9"></urlset>'

    def build_url(prefix: str, tail: str) -> str:
        return f"{base}/{prefix}{('/' + tail) if tail else ''}"

    # Cross-locale alternates for a given "route id" — each entry maps
    # locale code → path (relative to base).
    def alts_for(route_paths: Dict[str, str]) -> str:
        parts = []
        for L in LOCALES_META:
            path = route_paths.get(L["code"])
            if not path:
                continue
            parts.append(f'<xhtml:link rel="alternate" hreflang="{L["code"]}" href="{base}{path}"/>')
        # x-default → BR variant
        br_path = route_paths.get("pt-BR")
        if br_path:
            parts.append(f'<xhtml:link rel="alternate" hreflang="x-default" href="{base}{br_path}"/>')
        return "".join(parts)

    urls: List[str] = []

    # Static pages — one URL per locale + inter-locale hreflang alternates
    STATIC_ROUTES = [
        # (route_id, prio, freq, per-locale-tail)
        ("home",       1.0, "weekly",  {"pt-BR": "",         "pt-PT": "",         "es-PY": ""}),
        ("sobre",      0.8, "monthly", {"pt-BR": "sobre",    "pt-PT": "sobre",    "es-PY": "sobre"}),
        ("servicos",   0.8, "monthly", {"pt-BR": "servicos", "pt-PT": "servicos", "es-PY": "servicios"}),
        ("cases",      0.9, "weekly",  {"pt-BR": "cases",    "pt-PT": "projetos", "es-PY": "casos"}),
        ("insights",   0.7, "weekly",  {"pt-BR": "insights", "pt-PT": "insights", "es-PY": "insights"}),
        ("carreiras",  0.6, "monthly", {"pt-BR": "carreiras","pt-PT": "carreiras","es-PY": "carreras"}),
        ("contato",    0.7, "monthly", {"pt-BR": "contato",  "pt-PT": "contacto", "es-PY": "contacto"}),
        ("38-anos",    0.6, "yearly",  {"pt-BR": "38-anos",  "pt-PT": "38-anos",  "es-PY": "38-anos"}),
    ]
    for _rid, prio, freq, tails in STATIC_ROUTES:
        route_paths = {code: f"/{next(l['prefix'] for l in LOCALES_META if l['code']==code)}/{t}".rstrip("/") for code, t in tails.items()}
        for code, path in route_paths.items():
            urls.append(
                f"<url><loc>{base}{path}</loc><lastmod>{now}</lastmod>"
                f"<changefreq>{freq}</changefreq><priority>{prio}</priority>{alts_for(route_paths)}</url>"
            )

    # Cases — until per-locale slugs are wired in the CMS, we use the BR slug
    # under each region's cases-path (Phase 2 will add translation_group_id).
    async for c in db.cms_cases.find({"is_deleted": {"$ne": True}, "is_hidden": {"$ne": True}}, {"_id": 0, "slug": 1, "updated_at": 1, "noindex": 1}):
        if not c.get("slug") or c.get("noindex"):
            continue
        lm = (c.get("updated_at") or "")[:10] or now
        route_paths = {L["code"]: f"/{L['prefix']}/{L['cases_slug']}/{c['slug']}" for L in LOCALES_META}
        for _code, path in route_paths.items():
            urls.append(
                f"<url><loc>{base}{path}</loc><lastmod>{lm}</lastmod>"
                f"<changefreq>monthly</changefreq><priority>0.7</priority>{alts_for(route_paths)}</url>"
            )

    async for i in db.cms_insights.find({"is_deleted": {"$ne": True}}, {"_id": 0, "slug": 1, "updated_at": 1, "noindex": 1}):
        if not i.get("slug") or i.get("noindex"):
            continue
        lm = (i.get("updated_at") or "")[:10] or now
        route_paths = {L["code"]: f"/{L['prefix']}/insights/{i['slug']}" for L in LOCALES_META}
        for _code, path in route_paths.items():
            urls.append(
                f"<url><loc>{base}{path}</loc><lastmod>{lm}</lastmod>"
                f"<changefreq>monthly</changefreq><priority>0.6</priority>{alts_for(route_paths)}</url>"
            )

    # ---- GEO-SEO: landings por cidade ----
    # Duas URLs por cidade (curta + keyword-rich). A keyword-rich é o canonical,
    # a curta declara <link rel=canonical> apontando pra ela — evita duplicação.
    try:
        from geo_cities import CITY_SLUGS as _CITY_SLUGS
    except Exception:
        _CITY_SLUGS = []
    for cslug in _CITY_SLUGS:
        # canonical (keyword-rich)
        urls.append(
            f"<url><loc>{base}/marketing-imobiliario-{cslug}</loc>"
            f"<lastmod>{now}</lastmod><changefreq>monthly</changefreq><priority>0.8</priority></url>"
        )
        # curta (aponta rel=canonical pra keyword-rich internamente; incluída
        # aqui pra descoberta mais rápida do Google, mas com prio menor).
        urls.append(
            f"<url><loc>{base}/{cslug}</loc>"
            f"<lastmod>{now}</lastmod><changefreq>monthly</changefreq><priority>0.6</priority></url>"
        )

    # ---- LP CMS: landings pages publicadas ----
    async for lp in db.cms_landing_pages.find({"is_deleted": {"$ne": True}, "published": True, "noindex": {"$ne": True}}, {"_id": 0, "slug": 1, "updated_at": 1}):
        if not lp.get("slug"):
            continue
        lm = (lp.get("updated_at") or "")[:10] or now
        urls.append(
            f"<url><loc>{base}/lp/{lp['slug']}</loc>"
            f"<lastmod>{lm}</lastmod><changefreq>weekly</changefreq><priority>0.7</priority></url>"
        )

    return (
        '<?xml version="1.0" encoding="UTF-8"?>\n'
        '<urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9" '
        'xmlns:xhtml="http://www.w3.org/1999/xhtml">\n'
        + "\n".join(urls) + "\n</urlset>"
    )


async def _build_robots_txt(request: Request) -> str:
    """Preview / staging environments return a hard block; production returns the
    real robots.txt from CMS (or a safe default with all sitemaps referenced)."""
    seo_kv = await db.cms_kv.find_one({"key": "seo"}, {"_id": 0, "value": 1})
    seo = ((seo_kv or {}).get("value") or {}) if seo_kv else {}
    prod_hosts = ("agenciaplaces.com.br", "www.agenciaplaces.com.br")
    req_host = (request.headers.get("host") or "").lower()
    if any(req_host == h or req_host.endswith("." + h) for h in prod_hosts):
        base = "https://agenciaplaces.com.br"
    else:
        env_base = (os.environ.get("PUBLIC_SITE_URL") or "").rstrip("/")
        base = env_base or (seo.get("site_url") or "").rstrip("/") or str(request.base_url).rstrip("/").replace("/api", "")

    if not _is_production_env(request):
        return "User-agent: *\nDisallow: /\n"

    return seo.get("robots_txt") or (
        "User-agent: *\n"
        "Allow: /\n"
        "Disallow: /admin\n"
        "Disallow: /api\n"
        "Disallow: /cliente\n\n"
        f"Sitemap: {base}/sitemap.xml\n"
        f"Sitemap: {base}/api/sitemap.xml\n"
    )


@app.get("/sitemap.xml", include_in_schema=False)
async def sitemap_xml(request: Request):
    return Response(content=await _build_sitemap_xml(request), media_type="application/xml")


@app.get("/api/sitemap.xml", include_in_schema=False)
async def sitemap_xml_api(request: Request):
    """/api-prefixed variant — this is the one that reaches the browser through the k8s ingress."""
    return Response(content=await _build_sitemap_xml(request), media_type="application/xml")


@app.get("/robots.txt", include_in_schema=False)
async def robots_txt(request: Request):
    return Response(content=await _build_robots_txt(request), media_type="text/plain")


@app.get("/api/robots.txt", include_in_schema=False)
async def robots_txt_api(request: Request):
    """/api-prefixed variant — reachable through the k8s ingress in preview."""
    return Response(content=await _build_robots_txt(request), media_type="text/plain")


app.add_middleware(
    CORSMiddleware,
    allow_credentials=True,
    # CORS_ORIGINS env: comma-separated list of explicit origins that get
    # allowed IN ADDITION TO the regex below. When `allow_credentials=True`,
    # the response MUST echo back the exact Origin (not `*`) or the browser
    # rejects the request. The regex covers the Places production domain, all
    # Emergent-managed subdomains (preview + deploy) and local dev — so the
    # Google Auth callback works out-of-the-box after any custom-domain change.
    allow_origins=[o.strip() for o in os.environ.get('CORS_ORIGINS', '').split(',') if o.strip() and o.strip() != '*'],
    allow_origin_regex=r"^https?://(localhost(:\d+)?|127\.0\.0\.1(:\d+)?|(.+\.)?agenciaplaces\.com\.br|(.+\.)?emergent\.host|(.+\.)?emergentagent\.com)$",
    allow_methods=["*"],
    allow_headers=["*"],
)

app.add_middleware(AwaitBackgroundTasksMiddleware)

@app.on_event("startup")
async def startup_event():
    init_storage()
    logger.info("App started")

@app.on_event("shutdown")
async def shutdown_db_client():
    client.close()
