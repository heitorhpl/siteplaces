"""Matriz de testes da migração Emergent → Vercel.

Precisa do servidor rodando com:
  STORAGE_BACKEND=s3 (bucket de teste: moto_server ou um bucket real)
  AUTH_PROVIDER=google GOOGLE_CLIENT_ID=... GOOGLE_CLIENT_SECRET=...
  VERCEL=1
e de MONGO_URL / DB_NAME apontando para o mesmo banco do servidor.
"""
import asyncio
import csv
import io
import json
import os
import subprocess
import sys
import time
import uuid
import zipfile
from datetime import datetime, timedelta, timezone

import httpx
import pytest
import requests

BASE_URL = os.environ.get("REACT_APP_BACKEND_URL", "http://127.0.0.1:8001").rstrip("/")
ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
sys.path.insert(0, os.path.join(ROOT, "backend"))

pytestmark = pytest.mark.skipif(os.environ.get("STORAGE_BACKEND") != "s3",
                                reason="matriz da migração roda só com STORAGE_BACKEND=s3")

PNG = (b"\x89PNG\r\n\x1a\n\x00\x00\x00\rIHDR\x00\x00\x00\x01\x00\x00\x00\x01\x08\x06\x00\x00\x00\x1f\x15\xc4\x89"
       b"\x00\x00\x00\rIDATx\x9cc\xf8\x0f\x00\x00\x01\x01\x00\x05\x18\xd8N\x00\x00\x00\x00IEND\xaeB`\x82")


@pytest.fixture(scope="module")
def admin(mongo_db):
    token = f"mig_admin_{uuid.uuid4().hex}"
    mongo_db.cms_users.update_one({"email": "heitor@agenciaplaces.com.br"},
                                  {"$set": {"email": "heitor@agenciaplaces.com.br", "role": "admin"}}, upsert=True)
    mongo_db.cms_sessions.insert_one({"session_token": token, "email": "heitor@agenciaplaces.com.br",
                                      "expires_at": (datetime.now(timezone.utc) + timedelta(days=1)).isoformat()})
    s = requests.Session()
    s.headers["Authorization"] = f"Bearer {token}"
    return s


# ---------------------------------------------------------------- armazenamento
def test_multipart_upload_and_media_redirect(admin):
    r = admin.post(f"{BASE_URL}/api/admin/upload", files={"file": ("pixel.png", PNG, "image/png")})
    assert r.status_code == 200, r.text
    rec = r.json()
    assert rec["storage_path"].startswith("places-cms/media/")
    m = requests.get(f"{BASE_URL}{rec['url']}", allow_redirects=False)
    assert m.status_code == 302
    assert "max-age" in m.headers.get("cache-control", "")
    final = requests.get(m.headers["location"])
    assert final.status_code == 200 and final.content == PNG


def test_direct_upload_flow(admin):
    big = os.urandom(5 * 1024 * 1024)  # acima do limite de 4,5 MB da Vercel
    r = admin.post(f"{BASE_URL}/api/admin/upload-url",
                   json={"filename": "video.mp4", "content_type": "video/mp4", "size": len(big)})
    assert r.status_code == 200, r.text
    plan = r.json()
    assert plan["direct"] is True
    put = requests.put(plan["upload"]["url"], data=big, headers=plan["upload"]["headers"])
    assert put.status_code == 200, put.text
    done = admin.post(f"{BASE_URL}/api/admin/upload-complete/{plan['id']}")
    assert done.status_code == 200, done.text
    assert done.json()["size"] == len(big)
    m = requests.get(f"{BASE_URL}/api/media/{plan['id']}")
    assert m.status_code == 200 and m.content == big
    again = admin.post(f"{BASE_URL}/api/admin/upload-complete/{plan['id']}")
    assert again.status_code == 404


def test_direct_upload_respects_limits(admin):
    r = admin.post(f"{BASE_URL}/api/admin/upload-url",
                   json={"filename": "foto.jpg", "content_type": "image/jpeg", "size": 30 * 1024 * 1024})
    assert r.status_code == 413


def test_direct_upload_requires_auth():
    r = requests.post(f"{BASE_URL}/api/admin/upload-url", json={"filename": "a.png", "size": 1})
    assert r.status_code == 401


def test_upload_complete_without_object_fails(admin):
    r = admin.post(f"{BASE_URL}/api/admin/upload-url", json={"filename": "x.png", "content_type": "image/png", "size": 10})
    plan = r.json()
    done = admin.post(f"{BASE_URL}/api/admin/upload-complete/{plan['id']}")
    assert done.status_code == 400


def test_file_response_small_inline_large_redirect():
    from storage import file_response, put_object, INLINE_LIMIT
    put_object("places-cms/test/small.pdf", b"%PDF-small", "application/pdf")
    put_object("places-cms/test/large.pdf", b"0" * (INLINE_LIMIT + 10), "application/pdf")
    small = file_response("places-cms/test/small.pdf", filename="contrato ção.pdf", content_type="application/pdf")
    assert small.status_code == 200 and small.body == b"%PDF-small"
    assert "UTF-8''contrato%20%C3%A7%C3%A3o.pdf" in small.headers["content-disposition"]
    large = file_response("places-cms/test/large.pdf", filename="grande.pdf", inline=False)
    assert large.status_code == 307
    assert "response-content-disposition" in large.headers["location"].lower()


def test_audio_cache_invalidation_uses_storage(admin):
    from storage import put_object, head_object
    put_object("places-cms/audio/case-teste-pt.mp3", b"ID3", "audio/mpeg")
    r = admin.delete(f"{BASE_URL}/api/admin/audio-cache/case/teste")
    assert r.status_code == 200 and "pt" in r.json()["invalidated"]
    assert head_object("places-cms/audio/case-teste-pt.mp3") is None


# ---------------------------------------------------------------- login Google
def test_google_start_redirects_to_google(mongo_db):
    r = requests.get(f"{BASE_URL}/api/auth/google/start",
                     params={"redirect": "https://agenciaplaces.com.br/admin/callback"}, allow_redirects=False)
    assert r.status_code == 302
    loc = r.headers["location"]
    assert loc.startswith("https://accounts.google.com/")
    assert "redirect_uri=http%3A%2F%2F127.0.0.1%3A8001%2Fapi%2Fauth%2Fgoogle%2Fcallback" in loc
    state = loc.split("state=")[1].split("&")[0]
    assert mongo_db.cms_auth_states.find_one({"state": state})


@pytest.mark.parametrize("bad", ["https://evil.example.com/admin/callback", "javascript:alert(1)",
                                 "https://agenciaplaces.com.br.evil.com/x"])
def test_google_start_blocks_foreign_redirect(bad):
    r = requests.get(f"{BASE_URL}/api/auth/google/start", params={"redirect": bad}, allow_redirects=False)
    assert r.status_code == 400


def test_google_callback_rejects_unknown_state():
    r = requests.get(f"{BASE_URL}/api/auth/google/callback", params={"code": "x", "state": "nao-existe"},
                     allow_redirects=False)
    assert r.status_code == 400


def _handoff(mongo_db, email, minutes_ago=0):
    sid = uuid.uuid4().hex
    mongo_db.cms_auth_handoffs.insert_one({
        "session_id": sid, "id": "g-123", "email": email, "name": "Teste", "picture": None,
        "session_token": f"tok_{uuid.uuid4().hex}",
        "created_at": datetime.now(timezone.utc) - timedelta(minutes=minutes_ago)})
    return sid


def test_admin_session_from_google_handoff(mongo_db):
    sid = _handoff(mongo_db, "heitor@agenciaplaces.com.br")
    s = requests.Session()
    r = s.post(f"{BASE_URL}/api/auth/session", json={"session_id": sid})
    assert r.status_code == 200, r.text
    token = r.json().get("session_token") or s.cookies.get("session_token")
    me = requests.get(f"{BASE_URL}/api/auth/me", headers={"Authorization": f"Bearer {token}"})
    assert me.status_code == 200 and me.json()["email"] == "heitor@agenciaplaces.com.br"
    # uso único
    assert requests.post(f"{BASE_URL}/api/auth/session", json={"session_id": sid}).status_code == 401


def test_admin_handoff_expired(mongo_db):
    sid = _handoff(mongo_db, "heitor@agenciaplaces.com.br", minutes_ago=30)
    assert requests.post(f"{BASE_URL}/api/auth/session", json={"session_id": sid}).status_code == 401


def test_admin_handoff_not_whitelisted(mongo_db):
    sid = _handoff(mongo_db, "estranho@gmail.com")
    assert requests.post(f"{BASE_URL}/api/auth/session", json={"session_id": sid}).status_code == 403


def test_client_google_handoff(mongo_db):
    email = f"cliente_{uuid.uuid4().hex[:6]}@exemplo.com"
    sid = _handoff(mongo_db, email)
    s = requests.Session()
    r = s.post(f"{BASE_URL}/api/client/auth/google", json={"session_id": sid})
    assert r.status_code == 200, r.text
    assert r.json()["user"]["email"] == email


# ---------------------------------------------------------------- estado fora da memória
def test_bi_import_preview_lives_in_db(mongo_db):
    import bcrypt
    cid = f"cli_{uuid.uuid4().hex[:12]}"
    email = f"{cid}@exemplo.com"
    mongo_db.cms_clients_auth.insert_one({
        "id": cid, "email": email, "name": "BI", "is_active": True, "is_deleted": False,
        "password_hash": bcrypt.hashpw(b"senha-teste-123", bcrypt.gensalt()).decode()})
    s = requests.Session()
    login = s.post(f"{BASE_URL}/api/client/auth/login", json={"email": email, "password": "senha-teste-123"})
    assert login.status_code == 200, login.text
    s.headers["Authorization"] = f"Bearer {login.json()['token']}"
    buf = io.StringIO()
    w = csv.writer(buf)
    w.writerow(["mes", "vendas"])
    w.writerow(["2026-01-01", "1000"])
    w.writerow(["2026-02-01", "2500"])
    prev = s.post(f"{BASE_URL}/api/client/bi/import/preview",
                  files={"file": ("vgv.csv", buf.getvalue().encode(), "text/csv")})
    assert prev.status_code == 200, prev.text
    token = prev.json()["token"]
    assert mongo_db.cms_bi_import_previews.find_one({"token": token})
    from business_metrics import INPUT_KEYS
    metric = sorted(INPUT_KEYS)[0]
    commit = s.post(f"{BASE_URL}/api/client/bi/import/commit",
                    json={"token": token, "mapping": {"vendas": metric}, "period_column": "mes"})
    assert commit.status_code == 200, commit.text
    assert commit.json()["facts"] == 2
    assert not mongo_db.cms_bi_import_previews.find_one({"token": token})


def test_translate_all_job_finishes(admin, mongo_db):
    mongo_db.cms_translate_jobs.delete_many({})
    r = admin.post(f"{BASE_URL}/api/admin/translate-all", json={"collections": ["jobs"], "target_langs": ["en"]})
    assert r.status_code == 200, r.text
    for _ in range(40):
        st = admin.get(f"{BASE_URL}/api/admin/translate-all/status").json()
        if st.get("status") != "running":
            break
        time.sleep(0.25)
    assert st.get("status") in ("done", "finished", "completed"), st


def test_stale_translate_job_is_released(admin, mongo_db):
    mongo_db.cms_translate_jobs.delete_many({})
    mongo_db.cms_translate_jobs.insert_one({"id": "velho", "status": "running",
                                            "started_at": (datetime.now(timezone.utc) - timedelta(hours=2)).isoformat()})
    r = admin.post(f"{BASE_URL}/api/admin/translate-all", json={"collections": ["jobs"], "target_langs": ["en"]})
    assert r.json().get("ok") is True
    assert mongo_db.cms_translate_jobs.find_one({"id": "velho"})["status"] == "interrupted"


# ---------------------------------------------------------------- export / import
def test_migration_requires_admin():
    for path in ("manifest", "collections.zip", "files.zip", "file-list"):
        assert requests.get(f"{BASE_URL}/api/admin/migration/{path}").status_code == 401


def test_migration_manifest(admin):
    r = admin.get(f"{BASE_URL}/api/admin/migration/manifest")
    assert r.status_code == 200
    j = r.json()
    assert j["storage_backend"] == "s3"
    names = {c["name"]: c for c in j["collections"]}
    assert names["cms_media"]["count"] >= 1
    assert j["files"] >= 1


def test_migration_roundtrip(admin, mongo_db, tmp_path):
    mongo_db.cms_cases.delete_many({"id": "case-mig"})
    mongo_db.cms_cases.insert_one({"id": "case-mig", "slug": "case-mig", "title": "Ção",
                                   "when": datetime(2026, 1, 2, tzinfo=timezone.utc), "order": 1})
    cz = admin.get(f"{BASE_URL}/api/admin/migration/collections.zip")
    assert cz.status_code == 200
    cpath = tmp_path / "collections.zip"
    cpath.write_bytes(cz.content)
    with zipfile.ZipFile(cpath) as zf:
        names = zf.namelist()
        assert "collections/cms_cases.json" in names
        assert not any("cms_auth_handoffs" in n for n in names)
        manifest = json.loads(zf.read("manifest.json"))
    files, offset = [], 0
    while True:
        fz = admin.get(f"{BASE_URL}/api/admin/migration/files.zip", params={"offset": offset, "limit": 3})
        assert fz.status_code == 200
        p = tmp_path / f"files-{offset}.zip"
        p.write_bytes(fz.content)
        files.append(str(p))
        assert fz.headers["X-Migration-Missing"] == "0"
        if fz.headers["X-Migration-Remaining"] == "0":
            break
        offset += 3

    target_db = f"mig_target_{uuid.uuid4().hex[:6]}"
    env = {**os.environ, "DB_NAME": target_db, "S3_BUCKET": "places-test-target"}
    import boto3
    boto3.client("s3", endpoint_url=os.environ["S3_ENDPOINT_URL"], aws_access_key_id="x",
                 aws_secret_access_key="x", region_name="us-east-1").create_bucket(Bucket="places-test-target")
    out = subprocess.run([sys.executable, os.path.join(ROOT, "scripts", "migration_import.py"),
                          "--collections", str(cpath), "--files", *files],
                         env=env, capture_output=True, text=True, timeout=300)
    assert out.returncode == 0, out.stderr
    assert '"total_faltando": 0' in out.stdout, out.stdout
    from pymongo import MongoClient
    tdb = MongoClient(os.environ["MONGO_URL"])[target_db]
    for coll, n in manifest["collections"].items():
        assert tdb[coll].count_documents({}) == n, coll
    case = tdb.cms_cases.find_one({"id": "case-mig"})
    assert case["title"] == "Ção" and isinstance(case["when"], datetime)
    # sem --replace, rodar de novo não duplica
    again = subprocess.run([sys.executable, os.path.join(ROOT, "scripts", "migration_import.py"),
                            "--collections", str(cpath), "--skip-verify"],
                           env=env, capture_output=True, text=True, timeout=300)
    assert again.returncode == 0 and "pulada" in again.stdout
    assert tdb.cms_cases.count_documents({"id": "case-mig"}) == 1
    MongoClient(os.environ["MONGO_URL"]).drop_database(target_db)


def test_ensure_indexes(admin, mongo_db):
    r = admin.post(f"{BASE_URL}/api/admin/migration/ensure-indexes")
    assert r.status_code == 200
    assert r.json()["failed"] == [], r.json()
    info = mongo_db.cms_auth_handoffs.index_information()
    assert any(v.get("expireAfterSeconds") == 900 for v in info.values())


def test_content_collections_match_server():
    from migration import CONTENT_COLLECTIONS
    import server
    assert set(CONTENT_COLLECTIONS) == set(server.COLLECTIONS)


# ---------------------------------------------------------------- IA e e-mail (unitários)
def test_llm_provider_selection(monkeypatch):
    import llm
    for k in ("AI_PROVIDER", "EMERGENT_LLM_KEY", "AI_GATEWAY_API_KEY", "ANTHROPIC_API_KEY", "OPENAI_API_KEY"):
        monkeypatch.delenv(k, raising=False)
    assert llm.provider() == "none" and llm.llm_key() == ""
    monkeypatch.setenv("ANTHROPIC_API_KEY", "a")
    assert llm.provider() == "direct" and llm.llm_key() == "a"
    monkeypatch.setenv("EMERGENT_LLM_KEY", "e")
    assert llm.provider() == "emergent"
    monkeypatch.setenv("AI_PROVIDER", "direct")
    assert llm.provider() == "direct"


def test_llm_anthropic_direct(monkeypatch):
    import llm
    seen = {}

    def handler(req):
        seen["url"], seen["body"], seen["key"] = str(req.url), json.loads(req.content), req.headers.get("x-api-key")
        return httpx.Response(200, json={"content": [{"type": "text", "text": "olá"}]})

    real = httpx.AsyncClient
    monkeypatch.setattr(llm.httpx, "AsyncClient", lambda **kw: real(transport=httpx.MockTransport(handler), **kw))
    monkeypatch.setenv("AI_PROVIDER", "direct")
    monkeypatch.setenv("ANTHROPIC_API_KEY", "sk-ant")
    monkeypatch.delenv("OPENAI_API_KEY", raising=False)
    monkeypatch.setenv("AI_MODEL_MAP", json.dumps({"claude-sonnet-4-6": "claude-sonnet-5-5"}))
    out = asyncio.run(llm.LlmChat(system_message="sys").with_model("anthropic", "claude-sonnet-4-6")
                      .send_message(llm.UserMessage(text="oi")))
    assert out == "olá"
    assert seen["url"] == llm.ANTHROPIC_URL and seen["key"] == "sk-ant"
    assert seen["body"]["model"] == "claude-sonnet-5-5" and seen["body"]["system"] == "sys"
    # chamada "openai" sem chave da OpenAI cai no Anthropic
    out2 = asyncio.run(llm.LlmChat().with_model("openai", "gpt-6-luna").send_message(llm.UserMessage(text="x")))
    assert out2 == "olá"


def test_llm_gateway(monkeypatch):
    import llm
    seen = {}

    def handler(req):
        seen["url"], seen["body"] = str(req.url), json.loads(req.content)
        return httpx.Response(200, json={"choices": [{"message": {"content": "ok"}}]})

    real = httpx.AsyncClient
    monkeypatch.setattr(llm.httpx, "AsyncClient", lambda **kw: real(transport=httpx.MockTransport(handler), **kw))
    monkeypatch.setenv("AI_PROVIDER", "gateway")
    monkeypatch.setenv("AI_GATEWAY_API_KEY", "gw")
    monkeypatch.delenv("AI_MODEL_MAP", raising=False)
    out = asyncio.run(llm.LlmChat(system_message="s").with_model("openai", "gpt-6-luna")
                      .send_message(llm.UserMessage(text="x")))
    assert out == "ok" and seen["url"].endswith("/chat/completions")
    assert seen["body"]["model"] == "openai/gpt-6-luna" and seen["body"]["messages"][0]["role"] == "system"


def test_email_resend(monkeypatch):
    import emailer
    seen = {}

    def handler(req):
        seen["body"], seen["auth"] = json.loads(req.content), req.headers.get("authorization")
        return httpx.Response(200, json={"id": "re_1"})

    real = httpx.AsyncClient
    monkeypatch.setattr(emailer.httpx, "AsyncClient", lambda **kw: real(transport=httpx.MockTransport(handler), **kw))
    monkeypatch.setenv("EMAIL_PROVIDER", "resend")
    monkeypatch.setenv("RESEND_API_KEY", "re_key")
    monkeypatch.setenv("EMAIL_FROM_ADDRESS", "nao-responda@agenciaplaces.com.br")
    monkeypatch.setattr(emailer, "APP_URL", "https://agenciaplaces.com.br")
    html = emailer.notification_html(name="Ana", title="Teste", body="Corpo", link_path="/cliente")
    assert asyncio.run(emailer.send_email(to="ana@exemplo.com", subject="Oi", html=html)) == "re_1"
    assert seen["auth"] == "Bearer re_key"
    assert seen["body"]["from"].endswith("<nao-responda@agenciaplaces.com.br>")
    with pytest.raises(ValueError):
        asyncio.run(emailer.send_email(to="a@b.com", subject="x", html="<form></form>"))


def test_defaults_preserve_emergent_behaviour(monkeypatch):
    """Sem as variáveis novas, no Emergent tudo continua indo para a Emergent."""
    import llm, storage, emailer, auth_google
    for k in ("AI_PROVIDER", "STORAGE_BACKEND", "EMAIL_PROVIDER", "AUTH_PROVIDER", "GOOGLE_CLIENT_ID",
              "AI_GATEWAY_API_KEY", "ANTHROPIC_API_KEY", "OPENAI_API_KEY", "S3_BUCKET", "RESEND_API_KEY"):
        monkeypatch.delenv(k, raising=False)
    monkeypatch.setenv("EMERGENT_LLM_KEY", "sk-emergent")
    monkeypatch.setattr(emailer, "EMAIL_KEY", "em-key")
    assert llm.provider() == "emergent" and llm.llm_key() == "sk-emergent"
    assert llm.media_key() == "sk-emergent"
    assert storage.backend_name() == "emergent"
    assert emailer.email_provider() == "emergent"
    assert auth_google.auth_provider() == "emergent"


def test_emergent_login_start(monkeypatch):
    """Com AUTH_PROVIDER=emergent, /auth/google/start manda para o login da Emergent."""
    from fastapi import APIRouter, FastAPI
    from fastapi.testclient import TestClient
    import auth_google
    monkeypatch.setenv("AUTH_PROVIDER", "emergent")
    app = FastAPI()
    r = APIRouter(prefix="/api")
    auth_google.register_google_auth_routes(r, db=None)
    app.include_router(r)
    res = TestClient(app).get("/api/auth/google/start",
                              params={"redirect": "https://agenciaplaces.com.br/cliente/callback"},
                              follow_redirects=False)
    assert res.status_code == 302
    assert res.headers["location"].startswith("https://auth.emergentagent.com/?redirect=https%3A%2F%2Fagenciaplaces")


def test_health_reports_without_secrets():
    r = requests.get(f"{BASE_URL}/api/health")
    assert r.status_code == 200
    j = r.json()
    assert j["database"]["ok"] is True and j["storage"] == {"backend": "s3", "ok": True}
    body = r.text.lower()
    for secret in (os.environ.get("S3_SECRET_ACCESS_KEY", "zzz-none"), "mongodb://", "secret"):
        if secret and secret != "x":
            assert secret.lower() not in body


# ---------------------------------------------------------------- login por código no e-mail
SENT = "/tmp/fakeresend/sent.jsonl"
email_code = pytest.mark.skipif(not os.environ.get("RESEND_API_URL"), reason="precisa do Resend falso (RESEND_API_URL)")


def _last_code(to):
    import re as _re
    with open(SENT) as f:
        msgs = [json.loads(line) for line in f if line.strip()]
    mine = [m for m in msgs if m["to"] == [to]]
    assert mine, "nenhum e-mail enviado"
    return _re.search(r"(\d{6})", mine[-1]["subject"]).group(1), len(mine)


@email_code
def test_auth_methods():
    j = requests.get(f"{BASE_URL}/api/auth/methods").json()
    assert j == {"email_code": True, "google": True}


@email_code
def test_email_code_login_flow(mongo_db):
    email = "heitor@agenciaplaces.com.br"
    mongo_db.cms_auth_codes.delete_many({"email": email})
    r = requests.post(f"{BASE_URL}/api/auth/email/start", json={"email": email})
    assert r.status_code == 200 and r.json()["ok"]
    code, _ = _last_code(email)
    doc = mongo_db.cms_auth_codes.find_one({"email": email, "used": False})
    assert code not in json.dumps(doc, default=str)  # só o HMAC fica no banco
    wrong = "000000" if code != "000000" else "111111"
    assert requests.post(f"{BASE_URL}/api/auth/email/verify", json={"email": email, "code": wrong}).status_code == 401
    s = requests.Session()
    ok = s.post(f"{BASE_URL}/api/auth/email/verify", json={"email": email, "code": code})
    assert ok.status_code == 200, ok.text
    assert ok.json()["email"] == email
    token = ok.cookies.get("session_token")
    me = requests.get(f"{BASE_URL}/api/auth/me", headers={"Authorization": f"Bearer {token}"})
    assert me.status_code == 200 and me.json()["email"] == email
    again = requests.post(f"{BASE_URL}/api/auth/email/verify", json={"email": email, "code": code})
    assert again.status_code == 401


@email_code
def test_email_code_unknown_email_gets_same_answer_and_no_mail(mongo_db):
    email = f"estranho_{uuid.uuid4().hex[:6]}@gmail.com"
    r = requests.post(f"{BASE_URL}/api/auth/email/start", json={"email": email})
    assert r.status_code == 200 and r.json()["ok"]
    assert not mongo_db.cms_auth_codes.find_one({"email": email})
    with open(SENT) as f:
        assert email not in f.read()


@email_code
def test_email_code_attempt_limit(mongo_db):
    email = "renzo@agenciaplaces.com.br"
    mongo_db.cms_auth_codes.delete_many({"email": email})
    requests.post(f"{BASE_URL}/api/auth/email/start", json={"email": email})
    code, _ = _last_code(email)
    wrong = "000000" if code != "000000" else "111111"
    for _ in range(5):
        requests.post(f"{BASE_URL}/api/auth/email/verify", json={"email": email, "code": wrong})
    r = requests.post(f"{BASE_URL}/api/auth/email/verify", json={"email": email, "code": code})
    assert r.status_code == 401


@email_code
def test_email_code_expired(mongo_db):
    email = "enivan@agenciaplaces.com.br"
    mongo_db.cms_auth_codes.delete_many({"email": email})
    requests.post(f"{BASE_URL}/api/auth/email/start", json={"email": email})
    code, _ = _last_code(email)
    mongo_db.cms_auth_codes.update_many({"email": email}, {"$set": {
        "expires_at": datetime.now(timezone.utc) - timedelta(minutes=1)}})
    r = requests.post(f"{BASE_URL}/api/auth/email/verify", json={"email": email, "code": code})
    assert r.status_code == 401


@email_code
def test_email_code_rate_limit(mongo_db):
    email = "pedrohenrique@agenciaplaces.com.br"
    mongo_db.cms_auth_codes.delete_many({"email": email})
    for _ in range(7):
        assert requests.post(f"{BASE_URL}/api/auth/email/start", json={"email": email}).status_code == 200
    assert mongo_db.cms_auth_codes.count_documents({"email": email}) == 5


@email_code
def test_new_code_invalidates_previous(mongo_db):
    email = "heitor@agenciaplaces.com.br"
    mongo_db.cms_auth_codes.delete_many({"email": email})
    requests.post(f"{BASE_URL}/api/auth/email/start", json={"email": email})
    first, _ = _last_code(email)
    requests.post(f"{BASE_URL}/api/auth/email/start", json={"email": email})
    second, _ = _last_code(email)
    if first != second:
        assert requests.post(f"{BASE_URL}/api/auth/email/verify", json={"email": email, "code": first}).status_code == 401
    assert requests.post(f"{BASE_URL}/api/auth/email/verify", json={"email": email, "code": second}).status_code == 200


def test_google_disabled_when_auth_provider_none(monkeypatch):
    from fastapi import APIRouter, FastAPI
    from fastapi.testclient import TestClient
    import auth_google
    monkeypatch.setenv("AUTH_PROVIDER", "none")
    app = FastAPI()
    r = APIRouter(prefix="/api")
    auth_google.register_google_auth_routes(r, db=None)
    app.include_router(r)
    res = TestClient(app).get("/api/auth/google/start", params={"redirect": "https://agenciaplaces.com.br/admin/callback"},
                              follow_redirects=False)
    assert res.status_code == 404
    assert asyncio.run(auth_google.fetch_session_data(None, "qualquer")) is None
