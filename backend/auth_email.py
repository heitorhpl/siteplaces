"""Login do painel admin por código enviado por e-mail (sem Google).

POST /api/auth/email/start   {email}        envia um código de 6 dígitos
POST /api/auth/email/verify  {email, code}  troca o código por uma sessão
GET  /api/auth/methods                      quais formas de login estão ativas

Regras:
- Só e-mails que já podem entrar no painel (lista de admins ou usuários com
  papel admin/editor) recebem código. A resposta é sempre a mesma, para não
  revelar quem tem acesso.
- O código vale 10 minutos, uma vez só, com no máximo 5 tentativas.
- No máximo 5 códigos por e-mail por hora.
- O banco guarda só o HMAC do código, nunca o código.
"""
from __future__ import annotations

import hashlib
import hmac
import logging
import os
import secrets
from datetime import datetime, timedelta, timezone
from html import escape
from typing import Callable, Dict, Set

from fastapi import APIRouter, HTTPException, Request, Response

logger = logging.getLogger(__name__)

CODE_TTL = timedelta(minutes=10)
MAX_ATTEMPTS = 5
MAX_CODES_PER_HOUR = 5


def _pepper() -> bytes:
    return (os.environ.get("AUTH_CODE_PEPPER") or os.environ.get("CLIENT_JWT_SECRET") or "places").encode()


def _digest(email: str, code: str) -> str:
    return hmac.new(_pepper(), f"{email}:{code}".encode(), hashlib.sha256).hexdigest()


def _aware(dt: datetime) -> datetime:
    return dt if dt.tzinfo else dt.replace(tzinfo=timezone.utc)


def _code_email_html(code: str, site_url: str) -> str:
    c = escape(code)
    return f"""<!doctype html><html><body style="margin:0;background:#f4f2ee;font-family:Arial,Helvetica,sans-serif;color:#111">
<table role="presentation" width="100%" cellpadding="0" cellspacing="0" style="padding:32px 0"><tr><td align="center">
<table role="presentation" width="480" cellpadding="0" cellspacing="0" style="background:#fff;border-radius:12px;padding:32px">
<tr><td style="font-size:20px;font-weight:bold;padding-bottom:16px">places</td></tr>
<tr><td style="font-size:15px;line-height:1.5;padding-bottom:20px">Use este código para entrar no painel do site da Places:</td></tr>
<tr><td style="font-size:34px;letter-spacing:8px;font-weight:bold;padding-bottom:20px">{c}</td></tr>
<tr><td style="font-size:13px;line-height:1.5;color:#555">O código vale por 10 minutos e só pode ser usado uma vez.
Se você não pediu este acesso, ignore este e-mail: sem o código ninguém entra.</td></tr>
<tr><td style="font-size:12px;color:#888;padding-top:24px">Places · {escape(site_url)}</td></tr>
</table></td></tr></table></body></html>"""


def register_email_code_routes(api_router: APIRouter, db, admin_emails: Set[str],
                               grant_session: Callable, send_email: Callable, email_provider: Callable,
                               google_available: Callable[[], bool]) -> None:

    async def _eligible(email: str) -> bool:
        if email in admin_emails:
            return True
        u = await db.cms_users.find_one({"email": email}, {"_id": 0, "role": 1})
        return bool(u and u.get("role") in ("admin", "editor"))

    @api_router.get("/auth/methods")
    async def auth_methods():
        return {"email_code": email_provider() != "none", "google": google_available()}

    @api_router.post("/auth/email/start")
    async def email_start(request: Request):
        body = await request.json()
        email = (body.get("email") or "").strip().lower()
        if "@" not in email or len(email) > 200:
            raise HTTPException(400, "Informe um e-mail válido")
        if email_provider() == "none":
            raise HTTPException(503, "Envio de e-mail não configurado")
        generic = {"ok": True, "message": "Se este e-mail tiver acesso ao painel, o código chega em instantes."}
        if not await _eligible(email):
            return generic
        now = datetime.now(timezone.utc)
        recent = await db.cms_auth_codes.count_documents(
            {"email": email, "created_at": {"$gte": now - timedelta(hours=1)}})
        if recent >= MAX_CODES_PER_HOUR:
            return generic
        code = f"{secrets.randbelow(10**6):06d}"
        await db.cms_auth_codes.update_many({"email": email, "used": False}, {"$set": {"used": True}})
        await db.cms_auth_codes.insert_one({
            "email": email, "digest": _digest(email, code), "attempts": 0, "used": False,
            "created_at": now, "expires_at": now + CODE_TTL})
        site = os.environ.get("PUBLIC_SITE_URL", "https://agenciaplaces.com.br").rstrip("/")
        sent = await send_email(to=email, subject=f"Código de acesso ao painel Places: {code}",
                                html=_code_email_html(code, site))
        if not sent:
            logger.error("Código de acesso não enviado para %s", email)
            raise HTTPException(502, "Não foi possível enviar o e-mail agora. Tente de novo.")
        return generic

    @api_router.post("/auth/email/verify")
    async def email_verify(request: Request, response: Response):
        body = await request.json()
        email = (body.get("email") or "").strip().lower()
        code = "".join(ch for ch in str(body.get("code") or "") if ch.isdigit())
        if not email or len(code) != 6:
            raise HTTPException(400, "Código inválido")
        doc = await db.cms_auth_codes.find_one({"email": email, "used": False}, sort=[("created_at", -1)])
        now = datetime.now(timezone.utc)
        if not doc or _aware(doc["expires_at"]) < now or doc.get("attempts", 0) >= MAX_ATTEMPTS:
            raise HTTPException(401, "Código expirado. Peça um novo.")
        if not hmac.compare_digest(doc["digest"], _digest(email, code)):
            await db.cms_auth_codes.update_one({"_id": doc["_id"]}, {"$inc": {"attempts": 1}})
            raise HTTPException(401, "Código incorreto")
        claimed = await db.cms_auth_codes.update_one({"_id": doc["_id"], "used": False}, {"$set": {"used": True}})
        if claimed.modified_count != 1:
            raise HTTPException(401, "Código já usado. Peça um novo.")
        return await grant_session(response, email=email, name=None, picture=None, user_id=None,
                                   session_token=secrets.token_urlsafe(48))
