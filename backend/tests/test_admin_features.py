"""Tests for new admin features: export/import, users CRUD, editor role gating, whitelist bootstrap."""
import os
import time
import pytest
import requests
from datetime import datetime, timedelta, timezone

BASE_URL = os.environ.get("REACT_APP_BACKEND_URL", "https://places-legacy-site.preview.emergentagent.com").rstrip("/")
ADMIN_EMAIL = "pedrohenrique@agenciaplaces.com.br"


# ---- Editor fixtures ----
@pytest.fixture
def editor_token(mongo_db):
    email = f"test_editor_{int(time.time())}@example.com"
    token = f"test_editor_session_{int(time.time())}"
    mongo_db.cms_users.insert_one({
        "user_id": f"editor-{int(time.time())}",
        "email": email,
        "name": "Test Editor",
        "role": "editor",
        "created_at": datetime.now(timezone.utc).isoformat(),
    })
    mongo_db.cms_sessions.insert_one({
        "session_token": token,
        "email": email,
        "expires_at": (datetime.now(timezone.utc) + timedelta(days=1)).isoformat(),
        "created_at": datetime.now(timezone.utc).isoformat(),
    })
    yield {"token": token, "email": email}
    mongo_db.cms_sessions.delete_one({"session_token": token})
    mongo_db.cms_users.delete_one({"email": email})


@pytest.fixture
def norole_token(mongo_db):
    """Session for a user that exists in cms_sessions but has no role row in cms_users."""
    email = f"test_norole_{int(time.time())}@example.com"
    token = f"test_norole_session_{int(time.time())}"
    mongo_db.cms_sessions.insert_one({
        "session_token": token,
        "email": email,
        "expires_at": (datetime.now(timezone.utc) + timedelta(days=1)).isoformat(),
        "created_at": datetime.now(timezone.utc).isoformat(),
    })
    yield {"token": token, "email": email}
    mongo_db.cms_sessions.delete_one({"session_token": token})


# ---- Whitelist bootstrap / auth regression ----

def test_auth_me_admin_with_role(auth_client):
    r = auth_client.get(f"{BASE_URL}/api/auth/me")
    assert r.status_code == 200, r.text
    j = r.json()
    assert j.get("email") == ADMIN_EMAIL
    assert j.get("role") == "admin"


def test_admin_cases_post_still_works_for_admin(auth_client, mongo_db):
    slug = f"test-admin-post-{int(time.time())}"
    r = auth_client.post(f"{BASE_URL}/api/admin/cases", json={"slug": slug, "title": "Auth Migration OK"})
    assert r.status_code == 200, r.text
    item_id = r.json()["id"]
    mongo_db.cms_cases.delete_one({"id": item_id})


def test_kv_i18n_put_works_for_admin(auth_client):
    r = auth_client.put(f"{BASE_URL}/api/content/kv/i18n", json={"value": {"pt": {"smoke": "ok"}, "en": {"smoke": "ok"}, "es": {"smoke": "ok"}}})
    assert r.status_code == 200, r.text


def test_norole_user_blocked_from_content_edit(norole_token):
    headers = {"Authorization": f"Bearer {norole_token['token']}"}
    r = requests.post(f"{BASE_URL}/api/admin/cases", json={"slug": "norole-x", "title": "x"}, headers=headers)
    assert r.status_code == 403, r.text


# ---- Export / Import ----

def test_admin_export_no_auth_returns_401(api_client):
    r = api_client.get(f"{BASE_URL}/api/admin/export")
    assert r.status_code == 401


def test_admin_export_with_admin_returns_snapshot(auth_client):
    r = auth_client.get(f"{BASE_URL}/api/admin/export")
    assert r.status_code == 200, r.text
    j = r.json()
    assert "kv" in j and isinstance(j["kv"], dict)
    assert "collections" in j and isinstance(j["collections"], dict)
    assert "exported_at" in j
    assert j.get("by") == ADMIN_EMAIL


def test_admin_import_no_auth_returns_401(api_client):
    r = api_client.post(f"{BASE_URL}/api/admin/import", json={"kv": {}})
    assert r.status_code == 401


def test_admin_import_creates_backup_and_replaces(auth_client, mongo_db):
    # Snapshot count of import-backup versions before
    before = mongo_db.cms_versions.count_documents({"kind": "import-backup"})
    # Fetch current to roundtrip
    snap = auth_client.get(f"{BASE_URL}/api/admin/export").json()
    payload = {"kv": snap.get("kv") or {}, "collections": snap.get("collections") or {}}
    r = auth_client.post(f"{BASE_URL}/api/admin/import", json=payload)
    assert r.status_code == 200, r.text
    j = r.json()
    assert j.get("ok") is True
    assert "counts" in j
    after = mongo_db.cms_versions.count_documents({"kind": "import-backup"})
    assert after == before + 1


# ---- Users CRUD ----

def test_list_users_admin(auth_client):
    r = auth_client.get(f"{BASE_URL}/api/admin/users")
    assert r.status_code == 200
    assert isinstance(r.json(), list)


def test_list_users_no_auth_401(api_client):
    r = api_client.get(f"{BASE_URL}/api/admin/users")
    assert r.status_code == 401


def test_create_editor_user_and_delete(auth_client, mongo_db):
    email = f"test_invited_{int(time.time())}@example.com"
    r = auth_client.post(f"{BASE_URL}/api/admin/users", json={"email": email, "name": "Invitee", "role": "editor"})
    assert r.status_code == 200, r.text
    body = r.json()
    assert body.get("email") == email
    assert body.get("role") == "editor"

    # Visible in list
    lr = auth_client.get(f"{BASE_URL}/api/admin/users")
    emails = [u.get("email") for u in lr.json()]
    assert email in emails

    # Delete
    dr = auth_client.delete(f"{BASE_URL}/api/admin/users/{email}")
    assert dr.status_code == 200
    # Cleanup safety
    mongo_db.cms_users.delete_one({"email": email})


def test_create_user_invalid_role_400(auth_client):
    r = auth_client.post(f"{BASE_URL}/api/admin/users", json={"email": "ok@x.com", "role": "superhacker"})
    assert r.status_code == 400


def test_create_user_invalid_email_400(auth_client):
    r = auth_client.post(f"{BASE_URL}/api/admin/users", json={"email": "not-an-email", "role": "editor"})
    assert r.status_code == 400


def test_cannot_delete_root_admin(auth_client):
    r = auth_client.delete(f"{BASE_URL}/api/admin/users/{ADMIN_EMAIL}")
    assert r.status_code == 400


# ---- Editor role gating ----

def test_editor_can_create_case(editor_token, mongo_db):
    headers = {"Authorization": f"Bearer {editor_token['token']}", "Content-Type": "application/json"}
    slug = f"editor-case-{int(time.time())}"
    r = requests.post(f"{BASE_URL}/api/admin/cases", json={"slug": slug, "title": "Editor created"}, headers=headers)
    assert r.status_code == 200, r.text
    item_id = r.json()["id"]
    mongo_db.cms_cases.delete_one({"id": item_id})


def test_editor_cannot_list_users(editor_token):
    headers = {"Authorization": f"Bearer {editor_token['token']}"}
    r = requests.get(f"{BASE_URL}/api/admin/users", headers=headers)
    assert r.status_code == 403


def test_editor_cannot_export(editor_token):
    headers = {"Authorization": f"Bearer {editor_token['token']}"}
    r = requests.get(f"{BASE_URL}/api/admin/export", headers=headers)
    assert r.status_code == 403


def test_editor_cannot_seed(editor_token):
    headers = {"Authorization": f"Bearer {editor_token['token']}", "Content-Type": "application/json"}
    r = requests.post(f"{BASE_URL}/api/admin/seed", json={}, headers=headers)
    assert r.status_code == 403
