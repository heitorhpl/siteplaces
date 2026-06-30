"""Tests for new Concierge IA logging, admin lead inbox, and 'sobre' KV key."""
import os
import time
import requests
import pytest

BASE_URL = os.environ.get("REACT_APP_BACKEND_URL", "https://places-legacy-site.preview.emergentagent.com").rstrip("/")


# ----------------- KV: sobre key + existing KV keys ------------------
class TestKVSobre:
    def test_get_kv_sobre_public_no_auth(self, api_client):
        r = api_client.get(f"{BASE_URL}/api/content/kv/sobre")
        assert r.status_code == 200, r.text

    def test_put_kv_sobre_requires_auth(self, api_client):
        r = api_client.put(f"{BASE_URL}/api/content/kv/sobre", json={"value": {"hero_eyebrow": "test"}})
        assert r.status_code in (401, 403)

    def test_put_get_kv_sobre_with_auth(self, auth_client):
        marker = f"TEST_marker_{int(time.time())}"
        value = {
            "hero_eyebrow": "Sobre a Places",
            "hero_title_html": "Para quem <em>constrói cidade</em>",
            "manifesto_title_html": "Nosso <strong>manifesto</strong>",
            "pillars_eyebrow": "Pilares",
            "test_marker": marker,
        }
        r = auth_client.put(f"{BASE_URL}/api/content/kv/sobre", json={"value": value})
        assert r.status_code == 200, r.text
        # Roundtrip read
        rg = requests.get(f"{BASE_URL}/api/content/kv/sobre")
        assert rg.status_code == 200
        body = rg.json()
        assert body.get("test_marker") == marker
        assert body.get("hero_eyebrow") == "Sobre a Places"

    @pytest.mark.parametrize("key", ["branding", "analytics", "footer_config", "ecosystem", "presence_extended", "utm_templates"])
    def test_existing_kv_keys_get_200(self, api_client, key):
        r = api_client.get(f"{BASE_URL}/api/content/kv/{key}")
        assert r.status_code == 200, r.text

    def test_kv_unknown_key_404(self, api_client):
        r = api_client.get(f"{BASE_URL}/api/content/kv/__no_such_key__")
        assert r.status_code == 404

    def test_put_branding_requires_auth(self, auth_client):
        cur = requests.get(f"{BASE_URL}/api/content/kv/branding").json() or {}
        cur = cur if isinstance(cur, dict) else {}
        cur["test_touched_at"] = int(time.time())
        r = auth_client.put(f"{BASE_URL}/api/content/kv/branding", json={"value": cur})
        assert r.status_code == 200, r.text


# ----------------- public-config ------------------
class TestPublicConfig:
    def test_public_config_no_auth(self, api_client):
        r = api_client.get(f"{BASE_URL}/api/content/public-config")
        assert r.status_code == 200, r.text
        j = r.json()
        assert isinstance(j, dict)
        for k in ("branding", "analytics", "footer_config", "ecosystem"):
            assert k in j, f"missing {k} in public-config"


# ----------------- Content collections smoke ------------------
class TestContentCollectionsSmoke:
    @pytest.mark.parametrize("coll", ["cases", "insights", "services", "team", "clients", "history"])
    def test_get_collection(self, api_client, coll):
        r = api_client.get(f"{BASE_URL}/api/content/{coll}")
        assert r.status_code == 200, r.text
        assert isinstance(r.json(), list)


# ----------------- Concierge IA: logging + endpoint behavior ------------------
class TestConciergeIA:
    def test_concierge_returns_json_with_services(self, api_client):
        payload = {
            "profile": "Incorporadora",
            "development_type": "Residencial alto padrão",
            "phase": "Lançamento",
            "challenge": "Acelerar VGV nos primeiros 60 dias",
            "location": "São Paulo",
        }
        r = api_client.post(f"{BASE_URL}/api/ai/concierge", json=payload, timeout=45)
        assert r.status_code == 200, r.text
        j = r.json()
        assert "services" in j and isinstance(j["services"], list) and len(j["services"]) >= 1
        # caseTags / insightTopics / cta / reasoning all should be present (allowing empty if LLM omits)
        for k in ("caseTags", "insightTopics", "cta", "reasoning"):
            assert k in j, f"missing {k} in concierge response"

    def test_concierge_persists_to_mongo(self, api_client, mongo_db):
        marker = f"TEST_challenge_{int(time.time())}"
        payload = {
            "profile": "TEST_Construtora",
            "development_type": "Condomínio horizontal",
            "phase": "Sustentação",
            "challenge": marker,
            "location": "TEST_Curitiba",
        }
        r = api_client.post(f"{BASE_URL}/api/ai/concierge", json=payload, timeout=45)
        assert r.status_code == 200
        # Should persist a row in cms_concierge_logs with our marker
        doc = mongo_db.cms_concierge_logs.find_one({"challenge": marker})
        assert doc is not None, "Concierge call was not logged in cms_concierge_logs"
        assert doc.get("phase") == "Sustentação"
        assert doc.get("location") == "TEST_Curitiba"
        assert doc.get("status") == "new"
        assert "created_at" in doc
        assert "services" in doc and isinstance(doc["services"], list)
        assert doc.get("source") in ("llm", "fallback")
        # cleanup
        mongo_db.cms_concierge_logs.delete_one({"id": doc.get("id")})

    def test_concierge_accepts_optional_contact_fields(self, api_client, mongo_db):
        marker = f"TEST_contact_{int(time.time())}"
        payload = {
            "profile": "Incorporadora",
            "development_type": "Loteamento",
            "phase": "Pré-lançamento",
            "challenge": marker,
            "location": "Rio de Janeiro",
            "contact_name": "Fulano de Tal",
            "contact_email": "fulano@example.com",
            "contact_phone": "+55 11 99999-9999",
        }
        r = api_client.post(f"{BASE_URL}/api/ai/concierge", json=payload, timeout=45)
        assert r.status_code == 200
        doc = mongo_db.cms_concierge_logs.find_one({"challenge": marker})
        assert doc is not None
        assert doc.get("contact_name") == "Fulano de Tal"
        assert doc.get("contact_email") == "fulano@example.com"
        assert doc.get("contact_phone") == "+55 11 99999-9999"
        mongo_db.cms_concierge_logs.delete_one({"id": doc.get("id")})


# ----------------- Concierge admin endpoints ------------------
class TestConciergeAdminEndpoints:

    @pytest.fixture
    def seeded_lead(self, api_client, mongo_db):
        marker = f"TEST_lead_{int(time.time())}"
        payload = {
            "profile": "TEST_Incorporadora",
            "development_type": "Mixed-use",
            "phase": "Lançamento",
            "challenge": marker,
            "location": "TEST_Floripa",
        }
        api_client.post(f"{BASE_URL}/api/ai/concierge", json=payload, timeout=45)
        doc = mongo_db.cms_concierge_logs.find_one({"challenge": marker})
        assert doc is not None
        yield {"id": doc["id"], "challenge": marker}
        mongo_db.cms_concierge_logs.delete_one({"id": doc["id"]})

    def test_list_logs_requires_auth(self, api_client):
        r = api_client.get(f"{BASE_URL}/api/admin/concierge-logs")
        assert r.status_code == 401

    def test_list_logs_newest_first(self, auth_client, seeded_lead):
        r = auth_client.get(f"{BASE_URL}/api/admin/concierge-logs")
        assert r.status_code == 200, r.text
        items = r.json()
        assert isinstance(items, list) and len(items) >= 1
        # newest-first: created_at descending
        ts = [it.get("created_at") for it in items if it.get("created_at")]
        assert ts == sorted(ts, reverse=True)
        # seeded item present
        assert any(it.get("id") == seeded_lead["id"] for it in items)

    def test_list_logs_filter_status_new(self, auth_client, seeded_lead):
        r = auth_client.get(f"{BASE_URL}/api/admin/concierge-logs?status=new")
        assert r.status_code == 200
        items = r.json()
        assert all(it.get("status") == "new" for it in items)
        assert any(it.get("id") == seeded_lead["id"] for it in items)

    def test_list_logs_filter_status_all_includes_others(self, auth_client):
        r = auth_client.get(f"{BASE_URL}/api/admin/concierge-logs?status=all")
        assert r.status_code == 200
        assert isinstance(r.json(), list)

    def test_list_logs_q_keyword(self, auth_client, seeded_lead):
        r = auth_client.get(f"{BASE_URL}/api/admin/concierge-logs?q={seeded_lead['challenge']}")
        assert r.status_code == 200
        items = r.json()
        assert len(items) >= 1
        assert any(it.get("id") == seeded_lead["id"] for it in items)

    def test_stats_endpoint(self, auth_client, seeded_lead):
        r = auth_client.get(f"{BASE_URL}/api/admin/concierge-logs/stats")
        assert r.status_code == 200, r.text
        j = r.json()
        assert "total" in j and isinstance(j["total"], int) and j["total"] >= 1
        assert "by_status" in j and isinstance(j["by_status"], dict)
        assert "by_phase" in j and isinstance(j["by_phase"], list)

    def test_stats_requires_auth(self, api_client):
        r = api_client.get(f"{BASE_URL}/api/admin/concierge-logs/stats")
        assert r.status_code == 401

    def test_patch_log_updates_status_and_notes(self, auth_client, seeded_lead, mongo_db):
        r = auth_client.patch(
            f"{BASE_URL}/api/admin/concierge-logs/{seeded_lead['id']}",
            json={"status": "contacted", "notes": "Contatado via WhatsApp", "contact_name": "Updated Name"},
        )
        assert r.status_code == 200, r.text
        # Verify persistence
        doc = mongo_db.cms_concierge_logs.find_one({"id": seeded_lead["id"]})
        assert doc.get("status") == "contacted"
        assert doc.get("notes") == "Contatado via WhatsApp"
        assert doc.get("contact_name") == "Updated Name"

    def test_patch_log_invalid_id_404(self, auth_client):
        r = auth_client.patch(
            f"{BASE_URL}/api/admin/concierge-logs/__no_such_id__",
            json={"status": "contacted"},
        )
        assert r.status_code == 404

    def test_patch_log_requires_auth(self, api_client, seeded_lead):
        r = api_client.patch(f"{BASE_URL}/api/admin/concierge-logs/{seeded_lead['id']}", json={"status": "contacted"})
        assert r.status_code == 401

    def test_delete_log_soft_deletes(self, auth_client, mongo_db, api_client):
        # Create lead inline so we control deletion
        marker = f"TEST_del_{int(time.time())}"
        api_client.post(f"{BASE_URL}/api/ai/concierge", json={
            "profile": "X", "development_type": "Y", "phase": "Lançamento",
            "challenge": marker, "location": "Z",
        }, timeout=45)
        doc = mongo_db.cms_concierge_logs.find_one({"challenge": marker})
        assert doc is not None
        lid = doc["id"]
        # DELETE
        r = auth_client.delete(f"{BASE_URL}/api/admin/concierge-logs/{lid}")
        assert r.status_code == 200, r.text
        # Soft-deleted flag set in mongo
        d2 = mongo_db.cms_concierge_logs.find_one({"id": lid})
        assert d2.get("is_deleted") is True
        # GET list does not include it
        rl = auth_client.get(f"{BASE_URL}/api/admin/concierge-logs?status=all")
        assert all(it.get("id") != lid for it in rl.json())
        # cleanup
        mongo_db.cms_concierge_logs.delete_one({"id": lid})

    def test_delete_log_requires_auth(self, api_client, seeded_lead):
        r = api_client.delete(f"{BASE_URL}/api/admin/concierge-logs/{seeded_lead['id']}")
        assert r.status_code == 401

    def test_csv_export_returns_text_csv(self, auth_client, seeded_lead):
        r = auth_client.get(f"{BASE_URL}/api/admin/concierge-logs.csv")
        assert r.status_code == 200, r.text
        assert "text/csv" in r.headers.get("content-type", "")
        cd = r.headers.get("content-disposition", "")
        assert "attachment" in cd and "concierge-leads.csv" in cd
        body = r.text
        # Header row present
        assert "created_at" in body and "contact_email" in body and "challenge" in body
        # Our seeded marker should appear in the CSV body
        assert seeded_lead["challenge"] in body

    def test_csv_requires_auth(self, api_client):
        r = api_client.get(f"{BASE_URL}/api/admin/concierge-logs.csv")
        assert r.status_code == 401
