"""Migração de ponta a ponta entre dois servidores (origem → destino).

Precisa de dois servidores rodando:
  origem  MIGRATION_SOURCE_URL  (DB_NAME=SOURCE_DB_NAME, bucket próprio)
  destino REACT_APP_BACKEND_URL (DB_NAME, bucket próprio)
"""
import os
import uuid
from datetime import datetime, timedelta, timezone
from urllib.parse import urlparse

import pytest
import requests
from pymongo import MongoClient

SRC = os.environ.get("MIGRATION_SOURCE_URL", "").rstrip("/")
DST = os.environ.get("REACT_APP_BACKEND_URL", "").rstrip("/")
pytestmark = pytest.mark.skipif(not SRC, reason="precisa de MIGRATION_SOURCE_URL")

PNG = (b"\x89PNG\r\n\x1a\n\x00\x00\x00\rIHDR\x00\x00\x00\x01\x00\x00\x00\x01\x08\x06\x00\x00\x00\x1f\x15\xc4\x89"
       b"\x00\x00\x00\rIDATx\x9cc\xf8\x0f\x00\x00\x01\x01\x00\x05\x18\xd8N\x00\x00\x00\x00IEND\xaeB`\x82")


def _admin(db, base):
    token = f"tok_{uuid.uuid4().hex}"
    db.cms_sessions.insert_one({"session_token": token, "email": "heitor@agenciaplaces.com.br",
                                "expires_at": (datetime.now(timezone.utc) + timedelta(days=1)).isoformat()})
    s = requests.Session()
    s.cookies.set("session_token", token, domain=urlparse(base).hostname)
    return s, token


@pytest.fixture(scope="module")
def dbs():
    c = MongoClient(os.environ["MONGO_URL"])
    src, dst = c[os.environ["SOURCE_DB_NAME"]], c[os.environ["DB_NAME"]]
    return src, dst


def _handoff(src_session, return_to):
    r = src_session.get(f"{SRC}/api/admin/migration/handoff", params={"return_to": return_to}, allow_redirects=False)
    assert r.status_code == 302, r.text
    loc = r.headers["location"]
    assert loc.startswith(return_to + "#migration_token=")
    return loc.split("migration_token=")[1]


def test_handoff_requires_cookie_and_allowed_target(dbs):
    src_db, _ = dbs
    r = requests.get(f"{SRC}/api/admin/migration/handoff", params={"return_to": f"{DST}/admin/migracao"},
                     allow_redirects=False)
    assert r.status_code == 401
    s, _ = _admin(src_db, SRC)
    bad = s.get(f"{SRC}/api/admin/migration/handoff", params={"return_to": "https://evil.example.com/x"},
                allow_redirects=False)
    assert bad.status_code == 400


def test_token_header_and_expiry(dbs):
    src_db, _ = dbs
    s, _ = _admin(src_db, SRC)
    token = _handoff(s, f"{DST}/admin/migracao")
    assert requests.get(f"{SRC}/api/admin/migration/manifest", headers={"X-Migration-Token": token}).status_code == 200
    assert requests.get(f"{SRC}/api/admin/migration/manifest", headers={"X-Migration-Token": "x" + token}).status_code == 401
    import hashlib
    src_db.cms_migration_tokens.update_one({"hash": hashlib.sha256(token.encode()).hexdigest()},
                                           {"$set": {"expires_at": datetime.now(timezone.utc) - timedelta(minutes=1)}})
    assert requests.get(f"{SRC}/api/admin/migration/manifest", headers={"X-Migration-Token": token}).status_code == 401
    assert not src_db.cms_migration_tokens.find_one({"hash": token})  # nunca guarda o token puro


def test_full_pull(dbs):
    src_db, dst_db = dbs
    src, _ = _admin(src_db, SRC)
    # conteúdo na origem: mídia + case + kv + lead + arquivo da área do cliente
    up = src.post(f"{SRC}/api/admin/upload", files={"file": ("foto.png", PNG, "image/png")})
    assert up.status_code == 200, up.text
    media_id = up.json()["id"]
    src_db.cms_cases.delete_many({"id": "case-pull"})
    src_db.cms_cases.insert_one({"id": "case-pull", "slug": "case-pull", "title": "Reserva do Horizonte",
                                 "cover": f"/api/media/{media_id}", "order": 1, "is_deleted": False})
    src_db.cms_kv.update_one({"key": "site"}, {"$set": {"value": {"tagline": "Narrativa potente"}}}, upsert=True)
    src_db.cms_leads.insert_one({"id": f"lead-{uuid.uuid4().hex[:6]}", "name": "Lead Teste"})

    # destino: já tem coisa velha que deve sumir, e o admin atual deve continuar logado
    dst_db.cms_cases.insert_one({"id": "case-velho", "title": "não deveria ficar"})
    dst, dst_token = _admin(dst_db, DST)

    token = _handoff(src, f"{DST}/admin/migracao")
    start = dst.post(f"{DST}/api/admin/migration/pull/start", json={"source": SRC, "token": token})
    assert start.status_code == 200, start.text
    job = start.json()["job_id"]
    assert "token" not in start.text.lower().replace("migration_token", "")

    cols = dst.post(f"{DST}/api/admin/migration/pull/collections", json={"job_id": job})
    assert cols.status_code == 200, cols.text

    offset, copied = 0, 0
    while True:
        f = dst.post(f"{DST}/api/admin/migration/pull/files", json={"job_id": job, "offset": offset, "limit": 2})
        assert f.status_code == 200, f.text
        assert not f.json()["failed"]
        copied += f.json()["copied"]
        if not f.json()["remaining"]:
            break
        offset = f.json()["next_offset"]
    assert copied == f.json()["total"]

    fin = dst.post(f"{DST}/api/admin/migration/pull/finish", json={"job_id": job})
    assert fin.status_code == 200, fin.text
    assert fin.json()["missing_total"] == 0
    assert fin.json()["indexes"]["failed"] == []

    # o admin do destino continua logado
    assert dst.get(f"{DST}/api/auth/me").status_code == 200
    # conteúdo chegou e o velho saiu
    assert requests.get(f"{DST}/api/content/cases/case-pull").json()["title"] == "Reserva do Horizonte"
    assert requests.get(f"{DST}/api/content/cases/case-velho").status_code == 404
    assert requests.get(f"{DST}/api/content/kv/site").json()["tagline"] == "Narrativa potente"
    assert dst_db.cms_leads.count_documents({"name": "Lead Teste"}) == src_db.cms_leads.count_documents({"name": "Lead Teste"})
    # mídia servida pelo destino a partir do bucket dele
    m = requests.get(f"{DST}/api/media/{media_id}")
    assert m.status_code == 200 and m.content == PNG
    # o token não fica guardado depois de terminar
    assert dst_db.cms_migration_jobs.find_one({"id": job})["token"] is None
    # contagens batem coleção a coleção
    for c in start.json()["manifest"]["collections"]:
        if c["exported"] and c["name"] not in ("cms_sessions", "cms_client_sessions"):
            assert dst_db[c["name"]].count_documents({}) == src_db[c["name"]].count_documents({}), c["name"]


def test_pull_requires_admin_on_destination():
    r = requests.post(f"{DST}/api/admin/migration/pull/start", json={"source": SRC, "token": "x"})
    assert r.status_code == 401
