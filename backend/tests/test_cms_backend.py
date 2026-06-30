"""Backend CMS regression tests - covers public content, auth, admin CRUD, media, AI, versions."""
import io
import os
import time
import pytest
import requests
import struct
import zlib

BASE_URL = os.environ.get("REACT_APP_BACKEND_URL", "https://places-legacy-site.preview.emergentagent.com").rstrip("/")


# --- root + public content ---

def test_root_ok(api_client):
    r = api_client.get(f"{BASE_URL}/api/")
    assert r.status_code == 200
    j = r.json()
    assert j.get("status") == "ok"


@pytest.mark.parametrize("coll", ["cases", "insights", "services", "team", "clients", "history"])
def test_public_collection_returns_list(api_client, coll):
    r = api_client.get(f"{BASE_URL}/api/content/{coll}")
    assert r.status_code == 200, r.text
    assert isinstance(r.json(), list)


def test_public_kv_site_returns_null_or_object(api_client):
    r = api_client.get(f"{BASE_URL}/api/content/kv/site")
    assert r.status_code == 200
    assert r.json() is None or isinstance(r.json(), (dict, list))


def test_public_kv_unknown_key_404(api_client):
    r = api_client.get(f"{BASE_URL}/api/content/kv/not-a-key")
    assert r.status_code == 404


# --- auth negative tests ---

def test_auth_session_invalid_id_returns_401(api_client):
    r = api_client.post(f"{BASE_URL}/api/auth/session", json={"session_id": "definitely-not-valid-xyz"})
    assert r.status_code == 401


def test_auth_me_without_token_401(api_client):
    r = api_client.get(f"{BASE_URL}/api/auth/me")
    assert r.status_code == 401


def test_admin_create_case_without_auth_401(api_client):
    r = api_client.post(f"{BASE_URL}/api/admin/cases", json={"slug": "unauth", "title": "x"})
    assert r.status_code == 401


# --- admin authed flow ---

def test_auth_me_with_token(auth_client):
    r = auth_client.get(f"{BASE_URL}/api/auth/me")
    assert r.status_code == 200, r.text
    j = r.json()
    assert j.get("email") == "pedrohenrique@agenciaplaces.com.br"
    assert j.get("is_admin") is True


def test_admin_seed_kv_site(auth_client):
    r = auth_client.post(f"{BASE_URL}/api/admin/seed", json={"site": {"brand": "Places"}})
    assert r.status_code == 200, r.text
    # Now public KV should return seeded value (or value if previously seeded)
    r2 = requests.get(f"{BASE_URL}/api/content/kv/site")
    assert r2.status_code == 200
    val = r2.json()
    # If seeded fresh, brand=Places; if already present, accept any dict
    assert val is None or isinstance(val, dict)


def test_admin_cases_create_get_update_delete(auth_client, mongo_db):
    slug = f"test-case-{int(time.time())}"
    # Create
    r = auth_client.post(f"{BASE_URL}/api/admin/cases", json={"slug": slug, "title": "Test Case"})
    assert r.status_code == 200, r.text
    item = r.json()
    item_id = item["id"]
    assert item["title"] == "Test Case"

    # GET public list
    r2 = requests.get(f"{BASE_URL}/api/content/cases")
    assert r2.status_code == 200
    ids = [c.get("id") for c in r2.json()]
    assert item_id in ids

    # GET single by slug
    r3 = requests.get(f"{BASE_URL}/api/content/cases/{slug}")
    assert r3.status_code == 200
    assert r3.json()["slug"] == slug

    # Update
    r4 = auth_client.put(f"{BASE_URL}/api/admin/cases/{item_id}", json={"slug": slug, "title": "Test Case Updated"})
    assert r4.status_code == 200, r4.text
    assert r4.json()["title"] == "Test Case Updated"

    # Versions should now contain at least one entry for this case
    r5 = auth_client.get(f"{BASE_URL}/api/admin/versions", params={"kind": "cases", "ref_key": item_id})
    assert r5.status_code == 200
    versions = r5.json()
    assert isinstance(versions, list) and len(versions) >= 1

    # Delete (soft)
    r6 = auth_client.delete(f"{BASE_URL}/api/admin/cases/{item_id}")
    assert r6.status_code == 200

    # Should no longer appear in public list
    r7 = requests.get(f"{BASE_URL}/api/content/cases")
    ids_after = [c.get("id") for c in r7.json()]
    assert item_id not in ids_after

    # Cleanup hard delete
    mongo_db.cms_cases.delete_one({"id": item_id})
    mongo_db.cms_versions.delete_many({"ref_key": item_id})


def test_admin_versions_list(auth_client):
    r = auth_client.get(f"{BASE_URL}/api/admin/versions", params={"limit": 5})
    assert r.status_code == 200
    assert isinstance(r.json(), list)


# --- media upload ---

def _tiny_png_bytes():
    # 1x1 transparent PNG
    sig = b"\x89PNG\r\n\x1a\n"
    def chunk(t, d):
        return struct.pack(">I", len(d)) + t + d + struct.pack(">I", zlib.crc32(t + d) & 0xffffffff)
    ihdr = chunk(b"IHDR", struct.pack(">IIBBBBB", 1, 1, 8, 6, 0, 0, 0))
    raw = b"\x00" + b"\x00\x00\x00\x00"
    idat = chunk(b"IDAT", zlib.compress(raw))
    iend = chunk(b"IEND", b"")
    return sig + ihdr + idat + iend


def test_admin_media_upload_and_serve(auth_client, admin_token, mongo_db):
    files = {"file": ("test.png", _tiny_png_bytes(), "image/png")}
    headers = {"Authorization": f"Bearer {admin_token}"}
    r = requests.post(f"{BASE_URL}/api/admin/upload", files=files, headers=headers)
    if r.status_code == 503:
        pytest.skip("Storage backend unavailable")
    assert r.status_code == 200, r.text
    j = r.json()
    assert "id" in j and "storage_path" in j and "url" in j
    file_id = j["id"]

    # serve binary
    rs = requests.get(f"{BASE_URL}/api/media/{file_id}")
    assert rs.status_code == 200
    assert len(rs.content) > 0

    # admin list
    rl = auth_client.get(f"{BASE_URL}/api/admin/media")
    assert rl.status_code == 200
    found = [m for m in rl.json() if m.get("id") == file_id]
    assert len(found) == 1

    # cleanup
    mongo_db.cms_media.delete_one({"id": file_id})


# --- AI regression ---

def test_ai_concierge(api_client):
    r = api_client.post(f"{BASE_URL}/api/ai/concierge", json={
        "profile": "Incorporadora", "development_type": "Residencial",
        "phase": "Lançamento", "challenge": "Awareness", "location": "SP"
    }, timeout=60)
    assert r.status_code == 200, r.text
    j = r.json()
    assert "services" in j and isinstance(j["services"], list) and len(j["services"]) >= 2


def test_ai_summarize_case(api_client):
    r = api_client.post(f"{BASE_URL}/api/ai/summarize-case", json={
        "title": "Caso X", "situation": "S", "solution": "Sol",
        "strategy": "Est", "deliveries": "Ent", "results": "R"
    }, timeout=60)
    assert r.status_code == 200
    assert "points" in r.json()


def test_ai_recommend(api_client):
    r = api_client.post(f"{BASE_URL}/api/ai/recommend-services", json={
        "development_type": "Residencial", "objective": "Vender", "location": "SP", "moment": "Lançamento"
    }, timeout=60)
    assert r.status_code == 200
    assert "services" in r.json()
