"""Login com Google para o painel (/admin) e para a área do cliente.

AUTH_PROVIDER
  emergent  login gerenciado da Emergent (comportamento original; padrão quando
            GOOGLE_CLIENT_ID não existe e AUTH_PROVIDER não foi definido).
  google    OAuth próprio no Google Cloud: GOOGLE_CLIENT_ID e GOOGLE_CLIENT_SECRET.
  none      sem login Google (o painel usa o código por e-mail, ver auth_email.py).
            URI de redirecionamento autorizado no Google Cloud:
            https://<domínio>/api/auth/google/callback

O frontend não muda de fluxo: manda o navegador para /api/auth/google/start,
volta para a página de origem com "#session_id=..." e troca esse id por uma
sessão em /api/auth/session (painel) ou /api/client/auth/google (cliente).
Com a Emergent o id vem do serviço deles; com o Google, do banco
(cms_auth_handoffs), válido por 10 minutos e uma única vez.
"""
from __future__ import annotations

import logging
import os
import secrets
from datetime import datetime, timedelta, timezone
from typing import Dict, Optional
from urllib.parse import urlencode, urlparse

import httpx
import requests
from fastapi import APIRouter, HTTPException, Query, Request
from fastapi.responses import RedirectResponse

logger = logging.getLogger(__name__)

EMERGENT_AUTH_URL = "https://demobackend.emergentagent.com/auth/v1/env/oauth/session-data"
EMERGENT_LOGIN_URL = "https://auth.emergentagent.com/"
GOOGLE_AUTH_URL = "https://accounts.google.com/o/oauth2/v2/auth"
GOOGLE_TOKEN_URL = "https://oauth2.googleapis.com/token"
GOOGLE_USERINFO_URL = "https://openidconnect.googleapis.com/v1/userinfo"
HANDOFF_TTL = timedelta(minutes=10)


def auth_provider() -> str:
    explicit = (os.environ.get("AUTH_PROVIDER") or "").strip().lower()
    if explicit:
        return explicit
    return "google" if os.environ.get("GOOGLE_CLIENT_ID") else "emergent"


def _public_base(request: Request) -> str:
    env = (os.environ.get("PUBLIC_API_URL") or "").rstrip("/")
    if env:
        return env
    proto = request.headers.get("x-forwarded-proto") or request.url.scheme or "https"
    host = request.headers.get("x-forwarded-host") or request.headers.get("host") or ""
    return f"{proto}://{host}"


def _allowed_redirect(url: str, request: Request) -> bool:
    """Só volta para origens do próprio site — nada de redirecionamento aberto."""
    try:
        target = urlparse(url)
    except ValueError:
        return False
    if target.scheme not in ("https", "http") or not target.hostname:
        return False
    host = target.hostname.lower()
    allowed = {urlparse(_public_base(request)).hostname or ""}
    for raw in (os.environ.get("PUBLIC_SITE_URL", ""), os.environ.get("ALLOWED_REDIRECT_ORIGINS", "")):
        for item in raw.split(","):
            h = urlparse(item.strip()).hostname if "://" in item else item.strip()
            if h:
                allowed.add(h.lower())
    for v in ("VERCEL_URL", "VERCEL_BRANCH_URL", "VERCEL_PROJECT_PRODUCTION_URL"):
        if os.environ.get(v):
            allowed.add(os.environ[v].lower())
    if host in allowed:
        return True
    if host in ("localhost", "127.0.0.1"):
        return True
    return host == "agenciaplaces.com.br" or host.endswith(".agenciaplaces.com.br")


def register_google_auth_routes(api_router: APIRouter, db) -> None:
    @api_router.get("/auth/google/start")
    async def google_start(request: Request, redirect: str = Query(...)):
        if not _allowed_redirect(redirect, request):
            raise HTTPException(400, "Endereço de retorno não permitido")
        if auth_provider() == "none":
            raise HTTPException(404, "Login Google desativado")
        if auth_provider() == "emergent":
            return RedirectResponse(f"{EMERGENT_LOGIN_URL}?{urlencode({'redirect': redirect})}", status_code=302)
        client_id = os.environ.get("GOOGLE_CLIENT_ID")
        if not client_id:
            raise HTTPException(503, "Login Google não configurado")
        state = secrets.token_urlsafe(24)
        await db.cms_auth_states.insert_one({
            "state": state, "redirect": redirect, "created_at": datetime.now(timezone.utc)})
        params = {
            "client_id": client_id,
            "redirect_uri": f"{_public_base(request)}/api/auth/google/callback",
            "response_type": "code",
            "scope": "openid email profile",
            "state": state,
            "prompt": "select_account",
        }
        return RedirectResponse(f"{GOOGLE_AUTH_URL}?{urlencode(params)}", status_code=302)

    @api_router.get("/auth/google/callback")
    async def google_callback(request: Request, code: Optional[str] = None, state: Optional[str] = None,
                              error: Optional[str] = None):
        if not state:
            raise HTTPException(400, "state ausente")
        st = await db.cms_auth_states.find_one_and_delete({"state": state})
        if not st:
            raise HTTPException(400, "Login expirado. Tente de novo.")
        created = st["created_at"]
        if created.tzinfo is None:
            created = created.replace(tzinfo=timezone.utc)
        if datetime.now(timezone.utc) - created > HANDOFF_TTL:
            raise HTTPException(400, "Login expirado. Tente de novo.")
        redirect = st["redirect"]
        if error or not code:
            return RedirectResponse(redirect, status_code=302)
        async with httpx.AsyncClient(timeout=20) as c:
            tok = await c.post(GOOGLE_TOKEN_URL, data={
                "code": code,
                "client_id": os.environ["GOOGLE_CLIENT_ID"],
                "client_secret": os.environ["GOOGLE_CLIENT_SECRET"],
                "redirect_uri": f"{_public_base(request)}/api/auth/google/callback",
                "grant_type": "authorization_code",
            })
            if tok.status_code != 200:
                logger.error("Google token exchange failed: %s %s", tok.status_code, tok.text[:300])
                raise HTTPException(401, "Falha no login Google")
            info = await c.get(GOOGLE_USERINFO_URL,
                               headers={"Authorization": f"Bearer {tok.json()['access_token']}"})
        if info.status_code != 200:
            raise HTTPException(401, "Falha ao ler o perfil Google")
        prof = info.json()
        if not prof.get("email") or not prof.get("email_verified"):
            raise HTTPException(401, "E-mail Google não verificado")
        session_id = secrets.token_urlsafe(32)
        await db.cms_auth_handoffs.insert_one({
            "session_id": session_id,
            "id": prof.get("sub"),
            "email": prof["email"].lower(),
            "name": prof.get("name") or "",
            "picture": prof.get("picture"),
            "session_token": secrets.token_urlsafe(48),
            "created_at": datetime.now(timezone.utc),
        })
        return RedirectResponse(f"{redirect.split('#')[0]}#session_id={session_id}", status_code=302)


async def fetch_session_data(db, session_id: str) -> Optional[Dict]:
    """Troca o session_id do retorno do login pelos dados do usuário:
    {id, email, name, picture, session_token}. None se inválido."""
    if not session_id:
        return None
    if auth_provider() == "none":
        return None
    if auth_provider() == "emergent":
        r = requests.get(EMERGENT_AUTH_URL, headers={"X-Session-ID": session_id}, timeout=15)
        return r.json() if r.status_code == 200 else None
    doc = await db.cms_auth_handoffs.find_one_and_delete({"session_id": session_id}, {"_id": 0})
    if not doc:
        return None
    created = doc.pop("created_at")
    if created.tzinfo is None:
        created = created.replace(tzinfo=timezone.utc)
    if datetime.now(timezone.utc) - created > HANDOFF_TTL:
        return None
    doc.pop("session_id", None)
    return doc
