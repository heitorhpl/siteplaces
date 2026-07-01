"""
Iteration 12 backend tests:
- KV: 'certifications' whitelisted (GET returns null when unset; PUT requires auth; PUT then GET persists)
- Services split: 'options' contains only time terms, 'remuneration' contains only compensation terms
- TTS endpoints continue to work (POST /api/ai/tts; GET /api/ai/tts/case/{slug})
"""
import os
import pytest
import requests

BASE = os.environ.get("REACT_APP_BACKEND_URL", "https://places-legacy-site.preview.emergentagent.com").rstrip("/")
API = f"{BASE}/api"

TIME_TERMS = {"6 meses", "12 meses", "24 meses"}
REMUN_TERMS = {"Preço Fixo", "Fixo + variável", "Variável"}


# ---------- Certifications KV ----------
class TestCertificationsKV:
    def test_get_certifications_public(self, api_client):
        r = api_client.get(f"{API}/content/kv/certifications", timeout=30)
        assert r.status_code == 200, r.text[:200]
        # value is either null (fallback) or a dict/list
        val = r.json()
        assert val is None or isinstance(val, (dict, list))

    def test_put_certifications_requires_auth(self, api_client):
        r = api_client.put(f"{API}/content/kv/certifications", json={"value": {"items": []}})
        assert r.status_code in (401, 403)

    def test_put_certifications_persists(self, auth_client, api_client, mongo_db):
        existing = mongo_db.cms_kv.find_one({"key": "certifications"}, {"_id": 0}) or {}
        prev = existing.get("value")
        new_val = {"items": [
            {"name": "TEST_Google Partner", "description": "TEST desc", "logo": "https://x/g.png"},
            {"name": "TEST_RD Station", "description": "TEST desc 2", "logo": "https://x/rd.png"},
        ]}
        try:
            r = auth_client.put(f"{API}/content/kv/certifications", json={"value": new_val}, timeout=30)
            assert r.status_code == 200, r.text[:300]
            g = api_client.get(f"{API}/content/kv/certifications", timeout=30)
            assert g.status_code == 200
            assert g.json() == new_val
        finally:
            if prev is not None:
                auth_client.put(f"{API}/content/kv/certifications", json={"value": prev})
            else:
                mongo_db.cms_kv.delete_one({"key": "certifications"})


# ---------- Services split ----------
class TestServicesSplit:
    def test_services_returned(self, api_client):
        r = api_client.get(f"{API}/content/services", timeout=30)
        assert r.status_code == 200
        d = r.json()
        assert isinstance(d, list)
        assert len(d) > 0, "expected seeded services"

    def test_services_options_only_time_terms(self, api_client):
        d = api_client.get(f"{API}/content/services", timeout=30).json()
        bad = []
        for s in d:
            opts = s.get("options") or []
            for o in opts:
                if o not in TIME_TERMS:
                    bad.append((s.get("slug"), o))
        assert not bad, f"options field contains non-time terms: {bad}"

    def test_services_remuneration_only_compensation_terms(self, api_client):
        d = api_client.get(f"{API}/content/services", timeout=30).json()
        bad = []
        for s in d:
            rem = s.get("remuneration") or []
            for r in rem:
                if r not in REMUN_TERMS:
                    bad.append((s.get("slug"), r))
        assert not bad, f"remuneration field contains non-compensation terms: {bad}"

    def test_services_have_both_fields_where_expected(self, api_client):
        d = api_client.get(f"{API}/content/services", timeout=30).json()
        # at least some services should have both filled
        both = [s for s in d if (s.get("options") and s.get("remuneration"))]
        assert len(both) >= 5, f"expected at least 5 services with both options+remuneration, got {len(both)}"


# ---------- TTS regression ----------
class TestTTSRegression:
    def test_tts_post_ok(self, api_client):
        r = api_client.post(f"{API}/ai/tts", json={"text": "Teste iteração 12.", "lang": "pt"}, timeout=120)
        assert r.status_code == 200, r.text[:300]
        assert r.headers.get("content-type", "").startswith("audio/mpeg")
        assert len(r.content) > 500

    def test_tts_case_pt(self, api_client, auth_client):
        cases = api_client.get(f"{API}/content/cases", timeout=30).json()
        if not cases:
            pytest.skip("no cases seeded")
        slug = cases[0]["slug"]
        r = api_client.get(f"{API}/ai/tts/case/{slug}?lang=pt", timeout=180)
        assert r.status_code == 200, r.text[:300]
        assert r.headers.get("content-type", "").startswith("audio/mpeg")
        assert len(r.content) > 1000

    def test_tts_case_invalid_slug_404(self, api_client):
        r = api_client.get(f"{API}/ai/tts/case/definitely-not-a-slug-xyz-12?lang=pt", timeout=60)
        assert r.status_code == 404
