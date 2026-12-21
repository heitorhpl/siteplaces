"""Envio de e-mail transacional.

EMAIL_PROVIDER
  emergent  integração gerenciada da Emergent (comportamento original; padrão
            quando EMERGENT_EMAIL_KEY existe e EMAIL_PROVIDER não foi definido).
  resend    API do Resend: RESEND_API_KEY e EMAIL_FROM_ADDRESS (endereço de um
            domínio verificado no Resend, ex. nao-responda@agenciaplaces.com.br).

Só sai e-mail de evento da própria conta: fechamento publicado, alerta crítico,
aprovação pendente. Destinatário sempre vem do banco; corpo sempre de template
do servidor.
"""
from __future__ import annotations

import ipaddress
import logging
import os
import re
from html import escape
from html.parser import HTMLParser
from typing import Optional
from urllib.parse import urlparse

import httpx
from dotenv import load_dotenv

load_dotenv()
logger = logging.getLogger(__name__)

EMAIL_BASE_URL = "https://integrations.emergentagent.com"
EMAIL_KEY = os.environ.get("EMERGENT_EMAIL_KEY", "")
EMAIL_FROM_NAME = os.environ.get("EMAIL_FROM_NAME", "Places")
EMAIL_REPLY_TO = os.environ.get("EMAIL_REPLY_TO")
APP_URL = os.environ.get("PUBLIC_SITE_URL", "https://agenciaplaces.com.br").rstrip("/")
RESEND_URL = os.environ.get("RESEND_API_URL", "https://api.resend.com/emails")


def email_provider() -> str:
    explicit = (os.environ.get("EMAIL_PROVIDER") or "").strip().lower()
    if explicit:
        return explicit
    if EMAIL_KEY:
        return "emergent"
    if os.environ.get("RESEND_API_KEY"):
        return "resend"
    return "none"


async def _send_resend(to: str, subject: str, html: str, reply_to: Optional[str]) -> Optional[str]:
    key = os.environ.get("RESEND_API_KEY", "")
    sender = os.environ.get("EMAIL_FROM_ADDRESS", "")
    if not key or not sender:
        logger.warning("RESEND_API_KEY/EMAIL_FROM_ADDRESS ausente: e-mail não enviado para %s", to)
        return None
    payload = {"from": f"{EMAIL_FROM_NAME} <{sender}>", "to": [to], "subject": subject, "html": html}
    if reply_to or EMAIL_REPLY_TO:
        payload["reply_to"] = reply_to or EMAIL_REPLY_TO
    try:
        async with httpx.AsyncClient(timeout=30) as client:
            resp = await client.post(RESEND_URL, headers={"Authorization": f"Bearer {key}"}, json=payload)
        resp.raise_for_status()
        return resp.json().get("id")
    except httpx.HTTPStatusError as e:
        logger.error("Falha no envio (Resend): %s %s", e.response.status_code, e.response.text[:300])
        return None
    except Exception as e:  # noqa: BLE001
        logger.error("Erro no envio (Resend): %s", e)
        return None

_SHORTENERS = ("bit.ly", "tinyurl.com", "t.co", "is.gd", "cutt.ly", "goo.gl", "rebrand.ly")
_CRED_ASK = ("reply with your password", "reply with the code", "send your password", "cvv",
             "envie sua senha", "informe sua senha", "responda com sua senha", "seed phrase",
             "recovery phrase", "confirme os dados do seu cartão", "número do cartão")
_HOSTISH = re.compile(r"\b(?:https?://)?((?:[a-z0-9-]+\.)+[a-z]{2,})", re.I)


def _host_ok(host: str) -> bool:
    if not host or "xn--" in host:
        return False
    try:
        ipaddress.ip_address(host)
        return False
    except ValueError:
        pass
    return not any(host == s or host.endswith("." + s) for s in _SHORTENERS)


def _same_site(shown: str, real: str) -> bool:
    return shown == real or real.endswith("." + shown) or shown.endswith("." + real)


class _EmailScan(HTMLParser):
    def __init__(self):
        super().__init__()
        self.tags, self.urls, self.anchors = set(), [], []
        self._href, self._text = None, []

    def handle_starttag(self, tag, attrs):
        self.tags.add(tag.lower())
        self.urls += [v for k, v in attrs if k.lower() in ("href", "src") and v]
        if tag.lower() == "a":
            self._href = dict((k.lower(), v) for k, v in attrs).get("href")
            self._text = []

    def handle_data(self, data):
        if self._href is not None:
            self._text.append(data)

    def handle_endtag(self, tag):
        if tag.lower() == "a" and self._href is not None:
            self.anchors.append((self._href, "".join(self._text)))
            self._href, self._text = None, []


def _assert_safe_email(subject: str, html: str) -> None:
    scan = _EmailScan()
    scan.feed(html)
    if scan.tags & {"form", "input", "textarea", "select"}:
        raise ValueError("No forms or input fields in email (G2)")
    body = f"{subject}\n{html}".lower()
    for p in _CRED_ASK:
        if p in body:
            raise ValueError(f"Email asks the recipient for credentials: {p!r} (G2)")
    for url in scan.urls:
        low = url.strip().lower()
        if low.startswith(("mailto:", "tel:", "cid:", "#")):
            continue
        if not low.startswith("https://"):
            raise ValueError(f"Email links/assets must be absolute https: {url!r} (G3)")
        parsed = urlparse(low)
        if not _host_ok(parsed.hostname or "") or parsed.username is not None:
            raise ValueError(f"Shortened, numeric-host or credential-bearing URL: {url!r} (G3)")
    for href, text in scan.anchors:
        real = urlparse(href.strip().lower()).hostname or ""
        if not real:
            continue
        for m in _HOSTISH.finditer(text):
            if not _same_site(m.group(1).lower(), real):
                raise ValueError(f"Anchor text {m.group(1)!r} ≠ real link host {real!r} (G3)")


async def send_email(*, to: str, subject: str, html: str, reply_to: Optional[str] = None) -> Optional[str]:
    if email_provider() == "resend":
        _assert_safe_email(subject, html)
        return await _send_resend(to, subject, html, reply_to)
    if not EMAIL_KEY:
        logger.warning("EMERGENT_EMAIL_KEY ausente: e-mail não enviado para %s", to)
        return None
    _assert_safe_email(subject, html)
    payload = {"to": [to], "subject": subject, "html": html, "from_name": EMAIL_FROM_NAME}
    if reply_to or EMAIL_REPLY_TO:
        payload["contact_email"] = reply_to or EMAIL_REPLY_TO
    try:
        async with httpx.AsyncClient(timeout=30) as client:
            resp = await client.post(f"{EMAIL_BASE_URL}/api/v1/email/send",
                                     headers={"X-Email-Key": EMAIL_KEY}, json=payload)
        resp.raise_for_status()
        return resp.json().get("id")
    except httpx.HTTPStatusError as e:
        try:
            code = e.response.json().get("code", "")
            message = e.response.json().get("message", "")
        except ValueError:
            code, message = "", e.response.text
        if code in ("insufficient_credits", "integration_disabled", "daily_limit_reached"):
            logger.warning("E-mail pausado: %s (%s) %s", code, e.response.status_code, message)
            return None
        logger.error("Falha no envio de e-mail: %s %s", e.response.status_code, message)
        return None
    except Exception as e:
        logger.error("Erro no envio de e-mail: %s", e)
        return None


def notification_html(*, name: str, title: str, body: str, link_path: str, cta: str = "Abrir na plataforma") -> str:
    """Template fixo no servidor — nada do corpo vem de quem chama a API."""
    url = f"{APP_URL}{link_path if link_path.startswith('/') else '/' + link_path}"
    return (
        '<table role="presentation" width="100%" style="background:#0b0b0b;padding:28px 0">'
        '<tr><td align="center">'
        '<table role="presentation" width="560" style="background:#131313;border-radius:16px;'
        'font-family:Arial,Helvetica,sans-serif;color:#f5f5f5">'
        '<tr><td style="padding:26px 28px 6px">'
        f'<div style="font-size:11px;letter-spacing:3px;color:#ff6a00;text-transform:uppercase">'
        f'{escape(EMAIL_FROM_NAME)} · Área do Cliente</div>'
        f'<h1 style="font-size:21px;margin:10px 0 6px;color:#fff">{escape(title)}</h1>'
        f'<p style="font-size:14px;line-height:1.6;color:#c9c9c9">Olá, {escape(name or "tudo bem")}.</p>'
        f'<p style="font-size:14px;line-height:1.6;color:#c9c9c9">{escape(body)}</p>'
        f'<p style="margin:22px 0"><a href="{escape(url)}" '
        'style="background:#ff6a00;color:#000;text-decoration:none;font-weight:bold;font-size:14px;'
        f'padding:12px 22px;border-radius:999px;display:inline-block">{escape(cta)}</a></p>'
        f'<p style="font-size:11px;color:#777;line-height:1.5">Enviado por {escape(EMAIL_FROM_NAME)}. '
        'Nunca pedimos senha, código de acesso ou dados de cartão por e-mail.</p>'
        '</td></tr></table></td></tr></table>'
    )
