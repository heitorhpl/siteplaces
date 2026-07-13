"""Iteration 28 backend tests:
   - /admin/collection/{coll} (auth) — returns ALL items incl. closed/hidden
   - /content/jobs — filters by is_open=True (boolean)
   - Job CRUD via /admin/{coll} (generic) with boolean is_open
   - /admin/translate — Emergent LLM Key powered translator (auth)
"""
import os, requests, pytest, time
from pathlib import Path

def _load_base():
    v = os.environ.get('REACT_APP_BACKEND_URL')
    if v:
        return v.rstrip('/')
    for p in [Path('/app/frontend/.env'), Path('/app/backend/.env')]:
        if p.exists():
            for line in p.read_text().splitlines():
                if line.startswith('REACT_APP_BACKEND_URL='):
                    return line.split('=',1)[1].strip().rstrip('/')
    raise RuntimeError("REACT_APP_BACKEND_URL not found")

BASE = _load_base()
COOKIE = {"session_token": "TEST_SESSION_bc27f040c4be"}


@pytest.fixture(scope="module")
def created_ids():
    ids = []
    yield ids
    # cleanup
    for jid in ids:
        try:
            requests.delete(f"{BASE}/api/admin/jobs/{jid}", cookies=COOKIE, timeout=15)
        except Exception:
            pass


# ---------- 1. admin/collection auth guard ----------
def test_admin_collection_requires_auth():
    r = requests.get(f"{BASE}/api/admin/collection/jobs", timeout=15)
    assert r.status_code == 401, r.status_code

def test_admin_collection_unknown_coll_404():
    r = requests.get(f"{BASE}/api/admin/collection/unknown_thing", cookies=COOKIE, timeout=15)
    assert r.status_code == 404


# ---------- 2. Job creation + boolean is_open ----------
def test_create_open_job(created_ids):
    payload = {
        "title": "TEST_Analista de Marketing Sênior",
        "is_open": True,
        "location": "Goiânia/GO",
        "department": "Marketing",
        "employment_type": "CLT",
        "overview": "Liderar campanhas.",
        "responsibilities": ["Planejar", "Executar"],
        "requirements": ["5 anos exp"],
        "extras": ["Home office"],
    }
    r = requests.post(f"{BASE}/api/admin/jobs", cookies=COOKIE, json=payload, timeout=20)
    assert r.status_code == 200, r.text
    data = r.json()
    assert data["is_open"] is True
    assert isinstance(data["responsibilities"], list)
    created_ids.append(data["id"])


def test_create_closed_job(created_ids):
    r = requests.post(f"{BASE}/api/admin/jobs", cookies=COOKIE, json={
        "title": "TEST_Vaga Fechada",
        "is_open": False,
        "location": "Remoto",
        "department": "Ops",
        "employment_type": "PJ",
        "overview": "-",
        "responsibilities": [],
        "requirements": [],
        "extras": [],
    }, timeout=20)
    assert r.status_code == 200, r.text
    assert r.json()["is_open"] is False
    created_ids.append(r.json()["id"])


def test_public_jobs_only_open(created_ids):
    r = requests.get(f"{BASE}/api/content/jobs", timeout=15)
    assert r.status_code == 200
    jobs = r.json()
    ids = [j["id"] for j in jobs]
    assert created_ids[0] in ids, "open job missing from public list"
    assert created_ids[1] not in ids, "closed job leaked into public list"
    # boolean check
    for j in jobs:
        assert j.get("is_open") is True, f"is_open not boolean-true: {j.get('is_open')!r}"


def test_admin_collection_returns_all(created_ids):
    r = requests.get(f"{BASE}/api/admin/collection/jobs", cookies=COOKIE, timeout=15)
    assert r.status_code == 200
    ids = [j["id"] for j in r.json()]
    assert created_ids[0] in ids
    assert created_ids[1] in ids, "closed job missing from admin collection list"


def test_update_job_toggle_is_open(created_ids):
    jid = created_ids[1]
    r = requests.put(f"{BASE}/api/admin/jobs/{jid}", cookies=COOKIE, json={"is_open": True}, timeout=15)
    assert r.status_code == 200
    assert r.json()["is_open"] is True
    # revert
    requests.put(f"{BASE}/api/admin/jobs/{jid}", cookies=COOKIE, json={"is_open": False}, timeout=15)


# ---------- 3. Translate endpoint ----------
def test_translate_requires_auth():
    r = requests.post(f"{BASE}/api/admin/translate", json={
        "fields": {"title": "Olá"}, "target_langs": ["en"], "context": "generic"
    }, timeout=15)
    assert r.status_code == 401


def test_translate_no_targets_400():
    r = requests.post(f"{BASE}/api/admin/translate", cookies=COOKIE, json={
        "fields": {"title": "Olá"}, "target_langs": [], "context": "generic"
    }, timeout=15)
    assert r.status_code == 400


def test_translate_no_fields_400():
    r = requests.post(f"{BASE}/api/admin/translate", cookies=COOKIE, json={
        "fields": {}, "target_langs": ["en"], "context": "generic"
    }, timeout=15)
    assert r.status_code == 400


def test_translate_happy_path():
    r = requests.post(f"{BASE}/api/admin/translate", cookies=COOKIE, json={
        "fields": {"title": "O poder da narrativa imobiliária"},
        "target_langs": ["en", "es"],
        "context": "case",
    }, timeout=90)
    assert r.status_code == 200, r.text
    data = r.json()
    assert "en" in data and "es" in data
    assert isinstance(data["en"].get("title"), str) and len(data["en"]["title"]) > 3
    assert isinstance(data["es"].get("title"), str) and len(data["es"]["title"]) > 3
    # sanity: EN should not equal the source
    assert data["en"]["title"].lower() != "o poder da narrativa imobiliária"


def test_translate_preserves_list_shape():
    r = requests.post(f"{BASE}/api/admin/translate", cookies=COOKIE, json={
        "fields": {"responsibilities": ["Planejar campanhas", "Executar entregas"]},
        "target_langs": ["en"],
        "context": "job",
    }, timeout=90)
    assert r.status_code == 200, r.text
    out = r.json()["en"]["responsibilities"]
    assert isinstance(out, list) and len(out) == 2
    assert all(isinstance(x, str) and x for x in out)
