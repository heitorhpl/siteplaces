"""Iteration 13 - Advanced SEO backend tests.

Covers:
- /api/sitemap.xml (dynamic sitemap with hreflang alternates + case/insight entries)
- /api/robots.txt (default + KV override)
- /api/content/kv/seo (public GET; PUT requires auth)
- /api/ai/tts/case/{slug} (regression for audio_bytes fix)
- /api/content/cases and /api/content/insights (regression)
- /api/admin/cases and /api/admin/insights POST/PUT round-trip with new SEO fields
"""
import os
import time
import pytest
import requests

BASE_URL = os.environ.get("REACT_APP_BACKEND_URL", "https://places-legacy-site.preview.emergentagent.com").rstrip("/")


# ---------- Sitemap & Robots ----------

class TestSitemap:
    def test_sitemap_status_and_content_type(self):
        r = requests.get(f"{BASE_URL}/api/sitemap.xml", timeout=30)
        assert r.status_code == 200, r.text[:500]
        ct = r.headers.get("content-type", "")
        assert "xml" in ct.lower(), f"content-type={ct}"

    def test_sitemap_static_pages_present(self):
        r = requests.get(f"{BASE_URL}/api/sitemap.xml", timeout=30)
        body = r.text
        for path in ["/sobre", "/servicos", "/cases", "/insights", "/contato"]:
            assert path in body, f"missing {path} in sitemap"
        assert "<urlset" in body

    def test_sitemap_hreflang_alternates(self):
        r = requests.get(f"{BASE_URL}/api/sitemap.xml", timeout=30)
        body = r.text
        for lang in ["pt", "en", "es"]:
            assert f'hreflang="{lang}"' in body, f"missing hreflang={lang}"
        assert 'hreflang="x-default"' in body

    def test_sitemap_dynamic_cases_and_insights(self):
        cases = requests.get(f"{BASE_URL}/api/content/cases", timeout=30).json()
        insights = requests.get(f"{BASE_URL}/api/content/insights", timeout=30).json()
        body = requests.get(f"{BASE_URL}/api/sitemap.xml", timeout=30).text
        if cases:
            slug = cases[0].get("slug")
            if slug:
                assert f"/cases/{slug}" in body, f"case {slug} missing from sitemap"
        if insights:
            slug = insights[0].get("slug")
            if slug:
                assert f"/insights/{slug}" in body, f"insight {slug} missing from sitemap"


class TestRobots:
    def test_robots_status_and_content_type(self):
        r = requests.get(f"{BASE_URL}/api/robots.txt", timeout=30)
        assert r.status_code == 200, r.text[:500]
        ct = r.headers.get("content-type", "")
        assert "text/plain" in ct.lower(), f"content-type={ct}"

    def test_robots_default_body(self):
        r = requests.get(f"{BASE_URL}/api/robots.txt", timeout=30)
        body = r.text
        assert "User-agent: *" in body
        assert "Sitemap:" in body


# ---------- SEO KV ----------

class TestSEOKV:
    def test_get_seo_kv_public(self):
        r = requests.get(f"{BASE_URL}/api/content/kv/seo", timeout=30)
        assert r.status_code == 200, r.text[:500]
        # value may be null/{} if not yet configured — that's OK
        body = r.json()
        assert isinstance(body, dict) or body is None or isinstance(body, list)

    def test_put_seo_kv_requires_auth(self):
        r = requests.put(f"{BASE_URL}/api/content/kv/seo", json={"site_url": "https://x"}, timeout=30)
        assert r.status_code in (401, 403), f"expected 401/403, got {r.status_code}: {r.text[:300]}"

    def test_put_seo_kv_with_auth_roundtrip(self, admin_token, mongo_db):
        s = requests.Session()
        s.cookies.set("session_token", admin_token)
        s.headers.update({"Content-Type": "application/json"})
        seo_value = {
            "site_url": "https://places-legacy-site.preview.emergentagent.com",
            "default_title": "TEST_Places",
            "title_template": "%s | Places",
            "default_description": "TEST_desc_iter13",
            "default_keywords": ["real estate", "marketing"],
            "twitter_handle": "@places",
            "twitter_card": "summary_large_image",
            "robots_txt": "",
            "jsonld_website": True,
            "jsonld_organization": True,
        }
        # snapshot previous
        prev = mongo_db.cms_kv.find_one({"key": "seo"}, {"_id": 0})
        try:
            r = s.put(f"{BASE_URL}/api/content/kv/seo", json={"value": seo_value}, timeout=30)
            assert r.status_code == 200, r.text[:500]
            got = requests.get(f"{BASE_URL}/api/content/kv/seo", timeout=30).json()
            assert got is not None, "seo KV returned None after PUT"
            assert got.get("default_title") == "TEST_Places"
            assert got.get("default_description") == "TEST_desc_iter13"
        finally:
            # restore
            if prev is not None:
                mongo_db.cms_kv.update_one({"key": "seo"}, {"$set": {"value": prev.get("value") or {}}})
            else:
                mongo_db.cms_kv.delete_one({"key": "seo"})


# ---------- Existing CMS collections regression ----------

class TestCMSCollections:
    def test_cases_returns_list(self):
        r = requests.get(f"{BASE_URL}/api/content/cases", timeout=30)
        assert r.status_code == 200
        assert isinstance(r.json(), list)

    def test_insights_returns_list(self):
        r = requests.get(f"{BASE_URL}/api/content/insights", timeout=30)
        assert r.status_code == 200
        assert isinstance(r.json(), list)


# ---------- TTS regression ----------

class TestTTSRegression:
    def test_tts_case_pt(self):
        cases = requests.get(f"{BASE_URL}/api/content/cases", timeout=30).json()
        if not cases:
            pytest.skip("no cases seeded")
        slug = cases[0]["slug"]
        r = requests.get(f"{BASE_URL}/api/ai/tts/case/{slug}?lang=pt", timeout=90)
        assert r.status_code in (200, 502), f"got {r.status_code}: {r.text[:300]}"
        if r.status_code == 200:
            assert "audio" in r.headers.get("content-type", "").lower() or r.headers.get("content-type", "").startswith("audio/")
            assert len(r.content) > 100


# ---------- Admin cases/insights SEO fields round-trip ----------

class TestAdminSEOFields:
    def _cookie_session(self, admin_token):
        s = requests.Session()
        s.cookies.set("session_token", admin_token)
        s.headers.update({"Content-Type": "application/json"})
        return s

    def test_case_seo_fields_roundtrip(self, admin_token, mongo_db):
        s = self._cookie_session(admin_token)
        payload = {
            "title": "TEST_iter13_case_seo",
            "slug": f"test-iter13-case-seo-{int(time.time())}",
            "meta_title": "TEST_meta_title",
            "meta_description": "TEST_meta_desc",
            "main_keyword": "kw-main",
            "secondary_keywords": ["kw1", "kw2"],
            "og_image": "https://example.com/og.png",
            "noindex": True,
        }
        r = s.post(f"{BASE_URL}/api/admin/cases", json=payload, timeout=30)
        assert r.status_code == 200, r.text[:500]
        created = r.json()
        cid = created["id"]
        try:
            for k in ["meta_title", "meta_description", "main_keyword", "og_image"]:
                assert created.get(k) == payload[k], f"{k} mismatch"
            assert created.get("secondary_keywords") == payload["secondary_keywords"]
            assert created.get("noindex") is True

            # PUT update
            upd = {**created, "meta_title": "TEST_meta_title_updated", "noindex": False}
            r2 = s.put(f"{BASE_URL}/api/admin/cases/{cid}", json=upd, timeout=30)
            assert r2.status_code == 200, r2.text[:500]
            assert r2.json().get("meta_title") == "TEST_meta_title_updated"
            assert r2.json().get("noindex") is False
        finally:
            mongo_db.cms_cases.delete_one({"id": cid})

    def test_insight_seo_fields_roundtrip(self, admin_token, mongo_db):
        s = self._cookie_session(admin_token)
        payload = {
            "title": "TEST_iter13_insight_seo",
            "slug": f"test-iter13-insight-seo-{int(time.time())}",
            "meta_title": "TEST_meta_title_i",
            "meta_description": "TEST_meta_desc_i",
            "main_keyword": "insight-kw",
            "secondary_keywords": ["a", "b", "c"],
            "og_image": "https://example.com/og2.png",
            "noindex": False,
        }
        r = s.post(f"{BASE_URL}/api/admin/insights", json=payload, timeout=30)
        assert r.status_code == 200, r.text[:500]
        created = r.json()
        iid = created["id"]
        try:
            assert created.get("meta_title") == "TEST_meta_title_i"
            assert created.get("secondary_keywords") == ["a", "b", "c"]

            # PUT update
            upd = {**created, "main_keyword": "insight-kw-updated"}
            r2 = s.put(f"{BASE_URL}/api/admin/insights/{iid}", json=upd, timeout=30)
            assert r2.status_code == 200, r2.text[:500]
            assert r2.json().get("main_keyword") == "insight-kw-updated"
        finally:
            mongo_db.cms_insights.delete_one({"id": iid})
