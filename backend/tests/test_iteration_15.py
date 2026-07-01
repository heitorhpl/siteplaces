"""Iteration 15 backend tests: popups + concierge_questions KV whitelist,
Concierge endpoint accepting arbitrary keys, and video upload regression."""
import os
import uuid
import io
from datetime import datetime, timezone, timedelta

import pytest
import requests
from motor.motor_asyncio import AsyncIOMotorClient

from dotenv import load_dotenv
load_dotenv("/app/frontend/.env")
load_dotenv("/app/backend/.env")

BASE_URL = os.environ["REACT_APP_BACKEND_URL"].rstrip("/")
MONGO_URL = os.environ["MONGO_URL"]
DB_NAME = os.environ["DB_NAME"]


# ---------- fixtures ----------
@pytest.fixture(scope="module")
def admin_token():
    """Insert a fake cms_sessions row so /api/admin/* auth passes."""
    import asyncio
    token = f"TEST_SESSION_{uuid.uuid4()}"

    async def _insert():
        client = AsyncIOMotorClient(MONGO_URL)
        db = client[DB_NAME]
        await db.cms_sessions.insert_one({
            "session_token": token,
            "email": "pedrohenrique@agenciaplaces.com.br",
            "expires_at": (datetime.now(timezone.utc) + timedelta(days=7)).isoformat(),
            "created_at": datetime.now(timezone.utc).isoformat(),
        })
        client.close()

    asyncio.get_event_loop().run_until_complete(_insert())
    yield token

    async def _cleanup():
        client = AsyncIOMotorClient(MONGO_URL)
        db = client[DB_NAME]
        await db.cms_sessions.delete_one({"session_token": token})
        client.close()

    asyncio.get_event_loop().run_until_complete(_cleanup())


@pytest.fixture
def auth_cookies(admin_token):
    return {"session_token": admin_token}


# ---------- KV whitelist ----------
class TestKVWhitelist:
    def test_popups_kv_returns_200(self):
        r = requests.get(f"{BASE_URL}/api/content/kv/popups", timeout=15)
        assert r.status_code == 200, r.text
        data = r.json()
        # value might be array or None if not seeded — but must be a JSON response
        assert data is None or isinstance(data, list)
        if isinstance(data, list) and data:
            # Ensure default seeded popups have expected structure
            ids = [p.get("id") for p in data if isinstance(p, dict)]
            print(f"popup ids: {ids}, delays: {[p.get('delay_seconds') for p in data]}")

    def test_concierge_questions_kv_returns_200(self):
        r = requests.get(f"{BASE_URL}/api/content/kv/concierge_questions", timeout=15)
        assert r.status_code == 200, r.text
        data = r.json()
        assert data is None or isinstance(data, (list, dict))

    def test_put_popups_authenticated(self, auth_cookies):
        # Snapshot current
        cur = requests.get(f"{BASE_URL}/api/content/kv/popups", timeout=15).json()
        try:
            new_val = [{
                "id": "TEST_popup_1",
                "enabled": True,
                "delay_seconds": 10,
                "title": "Teste",
                "body": "Corpo",
                "cta_label": "OK",
                "cta_url": "https://example.com",
                "pages": "all",
            }]
            r = requests.put(
                f"{BASE_URL}/api/content/kv/popups",
                json={"value": new_val},
                cookies=auth_cookies,
                timeout=15,
            )
            assert r.status_code == 200, r.text
            assert r.json().get("ok") is True

            # Verify persisted
            got = requests.get(f"{BASE_URL}/api/content/kv/popups", timeout=15).json()
            assert isinstance(got, list) and got[0]["id"] == "TEST_popup_1"
        finally:
            # Restore
            requests.put(
                f"{BASE_URL}/api/content/kv/popups",
                json={"value": cur or []},
                cookies=auth_cookies,
                timeout=15,
            )

    def test_put_popups_requires_auth(self):
        r = requests.put(
            f"{BASE_URL}/api/content/kv/popups",
            json={"value": []},
            timeout=15,
        )
        assert r.status_code == 401

    def test_unknown_kv_returns_404(self):
        r = requests.get(f"{BASE_URL}/api/content/kv/no_such_key_xyz", timeout=15)
        assert r.status_code == 404


# ---------- Concierge extra='allow' ----------
class TestConciergeFlexible:
    def test_concierge_accepts_full_legacy_payload(self):
        payload = {
            "profile": "Incorporadora",
            "development_type": "Vertical",
            "phase": "Lançamento",
            "challenge": "aumentar velocidade de vendas",
            "location": "Goiânia",
            "whatsapp": "+5562999999999",
            "contact_phone": "+5562999999999",
        }
        r = requests.post(f"{BASE_URL}/api/ai/concierge", json=payload, timeout=90)
        assert r.status_code == 200, r.text
        data = r.json()
        assert "services" in data and isinstance(data["services"], list)
        assert "cta" in data
        assert "reasoning" in data

    def test_concierge_accepts_minimal_extra_keys(self):
        # Only extra keys — no legacy fields — should still 200
        payload = {"whatsapp": "+5562111", "challenge": "teste"}
        r = requests.post(f"{BASE_URL}/api/ai/concierge", json=payload, timeout=90)
        assert r.status_code == 200, r.text
        data = r.json()
        assert isinstance(data.get("services"), list)

    def test_concierge_accepts_empty_body(self):
        r = requests.post(f"{BASE_URL}/api/ai/concierge", json={}, timeout=90)
        assert r.status_code == 200, r.text
        assert "services" in r.json()

    def test_concierge_accepts_arbitrary_keys(self):
        # Unknown extra keys should be silently allowed (model_config extra=allow)
        payload = {
            "custom_field_1": "value",
            "another_key": ["a", "b"],
            "challenge": "x",
        }
        r = requests.post(f"{BASE_URL}/api/ai/concierge", json=payload, timeout=90)
        assert r.status_code == 200, r.text


# ---------- Video upload regression ----------
class TestVideoUploadRegression:
    def test_video_upload_under_100mb(self, admin_token):
        # 2MB fake mp4 payload — must be accepted
        fake = b"\x00\x00\x00\x18ftypmp42" + b"0" * (2 * 1024 * 1024)
        files = {"file": ("TEST_iter15.mp4", io.BytesIO(fake), "video/mp4")}
        r = requests.post(
            f"{BASE_URL}/api/admin/upload",
            files=files,
            cookies={"session_token": admin_token},
            timeout=120,
        )
        assert r.status_code == 200, r.text
        body = r.json()
        assert body.get("content_type", "").startswith("video/")
        assert body.get("size") >= 2 * 1024 * 1024
        # Cleanup
        file_id = body["id"]
        requests.delete(
            f"{BASE_URL}/api/admin/upload/../media/{file_id}",  # bad — use proper endpoint
            cookies={"session_token": admin_token},
            timeout=15,
        )
        # Proper delete
        requests.delete(
            f"{BASE_URL}/api/admin/media/{file_id}",
            cookies={"session_token": admin_token},
            timeout=15,
        )

    def test_image_upload_over_25mb_rejected(self, admin_token):
        # 26MB fake PNG — should 413
        payload = b"\x89PNG\r\n\x1a\n" + b"0" * (26 * 1024 * 1024)
        files = {"file": ("TEST_iter15_big.png", io.BytesIO(payload), "image/png")}
        r = requests.post(
            f"{BASE_URL}/api/admin/upload",
            files=files,
            cookies={"session_token": admin_token},
            timeout=120,
        )
        assert r.status_code == 413, r.text


# ---------- ideal_for services patch ----------
class TestServicesIdealFor:
    def test_service_ideal_for_persists(self, admin_token):
        # Find a service
        items = requests.get(f"{BASE_URL}/api/content/services", timeout=15).json()
        if not items:
            pytest.skip("no services seeded")
        target = items[0]
        sid = target["id"]
        prev_ideal = target.get("ideal_for", "")
        try:
            new_payload = {**target, "ideal_for": "TEST_IDEAL Incorporadoras com foco em alto padrão"}
            new_payload.pop("_id", None)
            r = requests.put(
                f"{BASE_URL}/api/admin/services/{sid}",
                json=new_payload,
                cookies={"session_token": admin_token},
                timeout=30,
            )
            assert r.status_code == 200, r.text
            got = requests.get(f"{BASE_URL}/api/content/services/{sid}", timeout=15).json()
            assert got.get("ideal_for", "").startswith("TEST_IDEAL")
        finally:
            # Restore
            restore = {**target, "ideal_for": prev_ideal}
            restore.pop("_id", None)
            requests.put(
                f"{BASE_URL}/api/admin/services/{sid}",
                json=restore,
                cookies={"session_token": admin_token},
                timeout=30,
            )


# ---------- Public pages status check ----------
class TestPublicEndpoints:
    @pytest.mark.parametrize("path", ["site", "sobre", "i18n", "popups", "concierge_questions"])
    def test_kv_public_readable(self, path):
        r = requests.get(f"{BASE_URL}/api/content/kv/{path}", timeout=15)
        assert r.status_code == 200

    @pytest.mark.parametrize("coll", ["cases", "insights", "services", "team"])
    def test_collections_readable(self, coll):
        r = requests.get(f"{BASE_URL}/api/content/{coll}", timeout=15)
        assert r.status_code == 200
        assert isinstance(r.json(), list)
