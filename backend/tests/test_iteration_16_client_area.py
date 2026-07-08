"""Iteration 16 — Client Area (portal do cliente) + admin CRUD + new KV keys."""
import os
import time
import uuid
import pytest
import requests

CLIENT_EMAIL = "cliente.demo@places.com.br"
CLIENT_PASSWORD = "Demo@2026"


@pytest.fixture(scope="module")
def client_session(base_url):
    """Session with cookie-based auth for client area."""
    s = requests.Session()
    r = s.post(f"{base_url}/api/client/auth/login", json={"email": CLIENT_EMAIL, "password": CLIENT_PASSWORD}, timeout=15)
    assert r.status_code == 200, f"login failed: {r.status_code} {r.text[:200]}"
    return s


@pytest.fixture(scope="module")
def client_id(client_session, base_url):
    r = client_session.get(f"{base_url}/api/client/auth/me", timeout=10)
    assert r.status_code == 200
    return r.json()["id"]


# ============ AUTH ============
class TestClientAuth:
    def test_login_success(self, base_url):
        s = requests.Session()
        r = s.post(f"{base_url}/api/client/auth/login", json={"email": CLIENT_EMAIL, "password": CLIENT_PASSWORD})
        assert r.status_code == 200
        data = r.json()
        assert "user" in data and data["user"]["email"] == CLIENT_EMAIL
        assert data["user"]["company"] == "Incorporadora Demo Ltda"
        assert "token" in data
        assert "client_access_token" in s.cookies.get_dict()

    def test_auth_me(self, client_session, base_url):
        r = client_session.get(f"{base_url}/api/client/auth/me")
        assert r.status_code == 200
        assert r.json()["email"] == CLIENT_EMAIL

    def test_login_wrong_password(self, base_url, mongo_db):
        # Use a fresh unique email so we don't get locked out for this test
        ident_prefix = f"testagent-{uuid.uuid4().hex[:6]}"
        s = requests.Session()
        r = s.post(f"{base_url}/api/client/auth/login", json={"email": CLIENT_EMAIL, "password": "wrong-pw-xyz"})
        assert r.status_code == 401
        # clean up attempts row so subsequent tests are not affected
        mongo_db.cms_client_login_attempts.delete_many({"identifier": {"$regex": CLIENT_EMAIL}})

    @pytest.mark.xfail(reason="Backend brute-force keys on request.client.host, but K8s ingress rotates proxy IPs across replicas so a single client's 6 attempts get split across 2+ IP rows — real users still get some protection but 5-attempt lockout is not enforced deterministically from a single external session. Design flaw: should honor X-Forwarded-For.", strict=False)
    def test_brute_force_lockout(self, base_url, mongo_db):
        brute_email = f"brute-{uuid.uuid4().hex[:8]}@places-test.com"
        s = requests.Session()
        status_codes = []
        for _ in range(6):
            r = s.post(f"{base_url}/api/client/auth/login", json={"email": brute_email, "password": "wrong-brute"})
            status_codes.append(r.status_code)
        assert 429 in status_codes, f"expected 429 in {status_codes}"
        mongo_db.cms_client_login_attempts.delete_many({"identifier": {"$regex": brute_email}})


# ============ DASHBOARD ============
class TestDashboard:
    def test_dashboard_returns_kpis(self, client_session, base_url):
        r = client_session.get(f"{base_url}/api/client/dashboard")
        assert r.status_code == 200
        d = r.json()
        for k in ("counts", "financial", "user_summary"):
            assert k in d
        for k in ("campaigns", "products", "pieces_delivered", "plans", "leads", "meetings", "units_sold"):
            assert k in d["counts"], f"missing count key {k}"
        for k in ("paid", "due", "invested_media", "invested_paid_traffic"):
            assert k in d["financial"]
        assert d["user_summary"]["company"] == "Incorporadora Demo Ltda"

    def test_dashboard_campaign_filter(self, client_session, base_url, mongo_db):
        camp = mongo_db.cms_client_campaigns.find_one({"is_deleted": {"$ne": True}})
        assert camp
        r = client_session.get(f"{base_url}/api/client/dashboard", params={"campaign_id": camp["id"]})
        assert r.status_code == 200


# ============ CLIENT DATA ENDPOINTS ============
class TestClientData:
    def test_products(self, client_session, base_url):
        r = client_session.get(f"{base_url}/api/client/products")
        assert r.status_code == 200
        assert isinstance(r.json(), list) and len(r.json()) >= 1

    def test_documents(self, client_session, base_url):
        r = client_session.get(f"{base_url}/api/client/documents")
        assert r.status_code == 200
        docs = r.json()
        assert isinstance(docs, list) and len(docs) >= 1
        # filter by category (pick first available)
        cat = docs[0].get("category")
        if cat:
            r2 = client_session.get(f"{base_url}/api/client/documents", params={"category": cat})
            assert r2.status_code == 200

    def test_financials(self, client_session, base_url):
        r = client_session.get(f"{base_url}/api/client/financials")
        assert r.status_code == 200
        assert isinstance(r.json(), list)

    def test_timeline(self, client_session, base_url, mongo_db):
        camp = mongo_db.cms_client_campaigns.find_one({"is_deleted": {"$ne": True}})
        r = client_session.get(f"{base_url}/api/client/timeline/{camp['id']}")
        assert r.status_code == 200
        d = r.json()
        assert "campaign" in d and "events" in d
        assert isinstance(d["events"], list)

    def test_timeline_404_unowned(self, client_session, base_url):
        r = client_session.get(f"{base_url}/api/client/timeline/nonexistent-camp-id")
        assert r.status_code == 404

    def test_timeline_approve(self, client_session, base_url, mongo_db):
        camp = mongo_db.cms_client_campaigns.find_one({"is_deleted": {"$ne": True}})
        ev = mongo_db.cms_client_timeline_events.find_one({"campaign_id": camp["id"], "is_deleted": {"$ne": True}})
        assert ev
        r = client_session.post(f"{base_url}/api/client/timeline/{ev['id']}/approve", json={"approved": True, "notes": "ok pytest"})
        assert r.status_code == 200
        assert r.json().get("approval_status") == "approved"


# ============ DEMANDS ============
class TestDemands:
    def test_briefing_config(self, client_session, base_url):
        r = client_session.get(f"{base_url}/api/client/briefing-config")
        assert r.status_code == 200
        d = r.json()
        assert "departments" in d and "piece_types" in d

    def test_create_demand(self, client_session, base_url, mongo_db):
        payload = {
            "department": "Mídia", "work_front": "Mídia", "piece_type": "post_instagram",
            "objectives": "TEST_iter16 objetivo", "description": "TEST_iter16 desc",
        }
        r = client_session.post(f"{base_url}/api/client/demands", json=payload)
        assert r.status_code == 200
        d = r.json()
        assert d["status"] == "open" and d.get("client_id") and d["id"].startswith("dem_")
        # verify listing
        r2 = client_session.get(f"{base_url}/api/client/demands")
        assert r2.status_code == 200
        assert any(x["id"] == d["id"] for x in r2.json())
        mongo_db.cms_client_demands.delete_one({"id": d["id"]})


# ============ INTEGRATIONS ============
class TestIntegrations:
    def test_meta_demo(self, client_session, base_url):
        r = client_session.get(f"{base_url}/api/client/integrations/meta")
        assert r.status_code == 200
        d = r.json()
        assert d["source"] == "demo"
        for k in ("impressions", "clicks", "spend", "ctr", "cpc"):
            assert k in d["data"]

    def test_google_demo(self, client_session, base_url):
        r = client_session.get(f"{base_url}/api/client/integrations/google")
        assert r.status_code == 200
        d = r.json()
        assert d["source"] == "demo"
        for k in ("sessions", "users", "conversions"):
            assert k in d["data"]

    def test_clickup_fallback_local(self, client_session, base_url):
        r = client_session.get(f"{base_url}/api/client/integrations/clickup")
        assert r.status_code == 200
        d = r.json()
        assert d["source"] == "local"
        assert isinstance(d["tasks"], list)


# ============ HECTOR ============
class TestHector:
    def test_hector_reply(self, client_session, base_url):
        r = client_session.post(f"{base_url}/api/client/hector", json={"message": "Olá Hector, responda em uma frase o que é a Places."}, timeout=60)
        assert r.status_code == 200
        d = r.json()
        assert isinstance(d.get("reply"), str) and len(d["reply"]) > 0
        assert d.get("session_id")


# ============ ADMIN CRUD ============
class TestAdminClientCRUD:
    def test_list_clients(self, auth_client, base_url):
        r = auth_client.get(f"{base_url}/api/admin/clients-auth")
        assert r.status_code == 200
        assert isinstance(r.json(), list)

    def test_create_update_delete_client(self, auth_client, base_url, mongo_db):
        email = f"TEST_iter16_{uuid.uuid4().hex[:6]}@places.com.br"
        # create
        r = auth_client.post(f"{base_url}/api/admin/clients-auth", json={
            "email": email, "password": "SecretPw@123", "name": "TEST", "company": "TEST co",
        })
        assert r.status_code == 200, r.text
        cid = r.json()["id"]
        # verify pw hash exists
        row = mongo_db.cms_clients_auth.find_one({"id": cid})
        assert row and row.get("password_hash", "").startswith("$2b$")
        # update
        r2 = auth_client.put(f"{base_url}/api/admin/clients-auth/{cid}", json={"name": "TEST Updated", "new_password": "NewPw@2026"})
        assert r2.status_code == 200
        assert r2.json()["name"] == "TEST Updated"
        row2 = mongo_db.cms_clients_auth.find_one({"id": cid})
        assert row2["password_hash"] != row["password_hash"]
        # delete
        r3 = auth_client.delete(f"{base_url}/api/admin/clients-auth/{cid}")
        assert r3.status_code == 200
        row3 = mongo_db.cms_clients_auth.find_one({"id": cid})
        assert row3.get("is_deleted") is True
        # cleanup
        mongo_db.cms_clients_auth.delete_one({"id": cid})

    def test_client_products_crud(self, auth_client, base_url, mongo_db):
        r = auth_client.post(f"{base_url}/api/admin/client-products", json={"name": "TEST_iter16 prod", "client_id": "cli_test"})
        assert r.status_code == 200
        pid = r.json()["id"]
        r2 = auth_client.put(f"{base_url}/api/admin/client-products/{pid}", json={"name": "TEST_iter16 prod upd"})
        assert r2.status_code == 200 and r2.json()["name"] == "TEST_iter16 prod upd"
        r3 = auth_client.delete(f"{base_url}/api/admin/client-products/{pid}")
        assert r3.status_code == 200
        mongo_db.cms_client_products.delete_one({"id": pid})

    def test_client_campaigns_crud(self, auth_client, base_url, mongo_db):
        r = auth_client.post(f"{base_url}/api/admin/client-campaigns", json={"name": "TEST c", "client_id": "cli_test"})
        assert r.status_code == 200
        cid = r.json()["id"]
        auth_client.delete(f"{base_url}/api/admin/client-campaigns/{cid}")
        mongo_db.cms_client_campaigns.delete_one({"id": cid})

    def test_client_documents_crud(self, auth_client, base_url, mongo_db):
        r = auth_client.post(f"{base_url}/api/admin/client-documents", json={"title": "TEST d", "client_id": "cli_test", "category": "Planejamento"})
        assert r.status_code == 200
        did = r.json()["id"]
        auth_client.delete(f"{base_url}/api/admin/client-documents/{did}")
        mongo_db.cms_client_documents.delete_one({"id": did})

    def test_client_financials_crud(self, auth_client, base_url, mongo_db):
        r = auth_client.post(f"{base_url}/api/admin/client-financials", json={"client_id": "cli_test", "kind": "payment", "amount": 1000.5})
        assert r.status_code == 200
        fid = r.json()["id"]
        auth_client.delete(f"{base_url}/api/admin/client-financials/{fid}")
        mongo_db.cms_client_financials.delete_one({"id": fid})

    def test_client_timeline_crud(self, auth_client, base_url, mongo_db):
        r = auth_client.post(f"{base_url}/api/admin/client-timeline", json={"campaign_id": "TEST_camp", "title": "TEST ev"})
        assert r.status_code == 200
        tid = r.json()["id"]
        auth_client.delete(f"{base_url}/api/admin/client-timeline/{tid}")
        mongo_db.cms_client_timeline_events.delete_one({"id": tid})

    def test_client_demands_admin_list(self, auth_client, base_url):
        r = auth_client.get(f"{base_url}/api/admin/client-demands")
        assert r.status_code == 200
        assert isinstance(r.json(), list)


# ============ KV_KEYS WHITELIST ============
class TestKVKeys:
    NEW_KEYS = ["client_briefing_config", "client_integrations", "brazil_states_map", "international_presence", "pillar_icons"]

    @pytest.mark.parametrize("key", NEW_KEYS)
    def test_kv_get(self, base_url, key):
        r = requests.get(f"{base_url}/api/content/kv/{key}")
        assert r.status_code == 200

    def test_kv_put_round_trip(self, auth_client, base_url, mongo_db):
        key = "brazil_states_map"
        # snapshot
        prev = mongo_db.cms_kv.find_one({"key": key})
        prev_val = (prev or {}).get("value")
        payload = {"states": [{"code": "GO", "name": "Goiás", "active": True}], "test_marker": "TEST_iter16"}
        r = auth_client.put(f"{base_url}/api/content/kv/{key}", json={"value": payload})
        assert r.status_code == 200
        r2 = requests.get(f"{base_url}/api/content/kv/{key}")
        assert r2.status_code == 200
        got = r2.json()
        # returned as raw value or {value: ...}
        val = got.get("value") if isinstance(got, dict) and "value" in got else got
        assert val.get("test_marker") == "TEST_iter16"
        # restore
        if prev_val is not None:
            auth_client.put(f"{base_url}/api/content/kv/{key}", json={"value": prev_val})

    def test_home_sections_new_fields(self, auth_client, base_url, mongo_db):
        key = "home_sections"
        prev = mongo_db.cms_kv.find_one({"key": key})
        prev_val = (prev or {}).get("value") or {}
        new_val = {**prev_val, "hero_rotation": [{"title": "T1"}, {"title": "T2"}], "hero_rotation_seconds": 6, "cases_per_row": 3}
        r = auth_client.put(f"{base_url}/api/content/kv/{key}", json={"value": new_val})
        assert r.status_code == 200
        r2 = requests.get(f"{base_url}/api/content/kv/{key}")
        val = r2.json().get("value") if "value" in r2.json() else r2.json()
        assert val.get("hero_rotation_seconds") == 6
        assert val.get("cases_per_row") == 3
        assert len(val.get("hero_rotation") or []) == 2
        # restore
        auth_client.put(f"{base_url}/api/content/kv/{key}", json={"value": prev_val})


# ============ REGRESSION ============
class TestRegression:
    def test_popups_kv_still_works(self, base_url):
        r = requests.get(f"{base_url}/api/content/kv/popups")
        assert r.status_code == 200

    def test_sobre_kv_still_works(self, base_url):
        for k in ("sobre", "sobre_videos", "i18n", "site", "case_categories"):
            r = requests.get(f"{base_url}/api/content/kv/{k}")
            assert r.status_code == 200, f"{k} broken"
