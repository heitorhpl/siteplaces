"""
Iteration 11 backend tests:
- POST /api/ai/tts (text→mp3, lang/voice/speed, 400 on empty, truncation)
- GET /api/ai/tts/case/{slug}?lang=pt|en|es (with cache; 404 invalid slug)
- DELETE /api/admin/audio-cache/case/{slug} (auth required, returns invalidated)
- KV: new keys accepted (sobre_videos, testimonials, contact_extras, we_are_thumbnails, author_bios, remuneration_options)
- KV: branding accepts new fields testimonials_speed_seconds / blob_animation_speed_seconds
- Regression sanity for concierge-logs admin endpoints (GET list / stats / .csv / PATCH / DELETE)
"""
import os
import time
import uuid
import pytest
import requests

BASE = os.environ.get("REACT_APP_BACKEND_URL", "https://places-legacy-site.preview.emergentagent.com").rstrip("/")
API = f"{BASE}/api"


# ---------- TTS ----------
class TestTTS:
    def test_tts_post_returns_mpeg(self, api_client):
        r = api_client.post(f"{API}/ai/tts", json={"text": "Olá, este é um teste de narração em português.", "lang": "pt", "voice": "nova", "speed": 1.0}, timeout=120)
        assert r.status_code == 200, r.text[:300]
        assert r.headers.get("content-type", "").startswith("audio/mpeg")
        assert len(r.content) > 1000  # non-trivial MP3 binary

    def test_tts_post_empty_text_rejected(self, api_client):
        r = api_client.post(f"{API}/ai/tts", json={"text": "  "})
        assert r.status_code == 400

    def test_tts_post_truncates_long_text(self, api_client):
        # 5000 chars: server truncates to 4000 internally - should still return audio
        long = "Bom dia. " * 800
        r = api_client.post(f"{API}/ai/tts", json={"text": long, "lang": "pt"}, timeout=180)
        assert r.status_code == 200, r.text[:300]
        assert r.headers.get("content-type", "").startswith("audio/mpeg")


# ---------- TTS case (cached) ----------
class TestTTSCase:
    def test_tts_case_invalid_slug_404(self, api_client):
        r = api_client.get(f"{API}/ai/tts/case/this-slug-does-not-exist-xyz?lang=pt", timeout=60)
        assert r.status_code == 404

    def test_tts_case_pt_and_cache(self, api_client, auth_client):
        # Pick any seeded case slug dynamically (review_request references places-legacy-site
        # but actual seed uses different slugs)
        cases = api_client.get(f"{API}/content/cases", timeout=30).json()
        if not cases:
            pytest.skip("No cases seeded")
        slug = cases[0]["slug"]
        # ensure cache empty first
        auth_client.delete(f"{API}/admin/audio-cache/case/{slug}", timeout=30)

        # First call: should generate
        t0 = time.time()
        r1 = api_client.get(f"{API}/ai/tts/case/{slug}?lang=pt", timeout=180)
        first_ms = (time.time() - t0) * 1000
        assert r1.status_code == 200, r1.text[:300]
        assert r1.headers.get("content-type", "").startswith("audio/mpeg")
        assert len(r1.content) > 1000

        # Second call: should hit cache (much faster)
        t1 = time.time()
        r2 = api_client.get(f"{API}/ai/tts/case/{slug}?lang=pt", timeout=60)
        second_ms = (time.time() - t1) * 1000
        assert r2.status_code == 200
        assert r2.headers.get("content-type", "").startswith("audio/mpeg")
        # Cache should be faster than fresh OpenAI generation
        assert second_ms < first_ms, f"second call ({second_ms:.0f}ms) not faster than first ({first_ms:.0f}ms)"
        # cleanup
        auth_client.delete(f"{API}/admin/audio-cache/case/{slug}", timeout=30)

    def test_admin_audio_cache_invalidate_requires_auth(self, api_client):
        r = api_client.delete(f"{API}/admin/audio-cache/case/places-legacy-site")
        assert r.status_code in (401, 403)

    def test_admin_audio_cache_invalidate_ok(self, auth_client):
        r = auth_client.delete(f"{API}/admin/audio-cache/case/places-legacy-site", timeout=30)
        assert r.status_code == 200
        d = r.json()
        assert d.get("ok") is True
        assert "invalidated" in d
        assert isinstance(d["invalidated"], list)


# ---------- New KV keys ----------
NEW_KV_KEYS = [
    ("sobre_videos", {"items": [{"title": "TEST V", "poster": "https://x/y.jpg", "url": "https://x/y.mp4"}]}),
    ("testimonials", {"items": [{"name": "TEST T", "quote": "ok"}]}),
    ("contact_extras", {"map_embed": "<iframe src='...'></iframe>", "facade1": "https://x/1.jpg", "facade2": "https://x/2.jpg"}),
    ("we_are_thumbnails", {"items": ["https://x/1.jpg", "https://x/2.jpg", "https://x/3.jpg", "https://x/4.jpg"]}),
    ("author_bios", {"items": [{"name": "TEST Author", "role": "Founder", "bio": "x", "photo": "", "linkedin": ""}]}),
    ("remuneration_options", {"items": ["Fixo+variável", "Preço Fixo", "Variável"]}),
]


class TestNewKVKeys:
    @pytest.mark.parametrize("key,value", NEW_KV_KEYS)
    def test_kv_get_public(self, api_client, key, value):
        r = api_client.get(f"{API}/content/kv/{key}")
        assert r.status_code == 200, f"{key}: {r.text[:200]}"

    @pytest.mark.parametrize("key,value", NEW_KV_KEYS)
    def test_kv_put_requires_auth(self, api_client, key, value):
        r = api_client.put(f"{API}/content/kv/{key}", json={"value": value})
        assert r.status_code in (401, 403), f"{key} should require auth, got {r.status_code}"

    @pytest.mark.parametrize("key,value", NEW_KV_KEYS)
    def test_kv_put_then_get_persists(self, auth_client, api_client, mongo_db, key, value):
        # snapshot existing
        existing = mongo_db.cms_kv.find_one({"key": key}, {"_id": 0}) or {}
        prev_value = existing.get("value")
        try:
            r = auth_client.put(f"{API}/content/kv/{key}", json={"value": value})
            assert r.status_code == 200, f"{key}: {r.text[:200]}"
            g = api_client.get(f"{API}/content/kv/{key}")
            assert g.status_code == 200
            assert g.json() == value
        finally:
            # restore
            if prev_value is not None:
                auth_client.put(f"{API}/content/kv/{key}", json={"value": prev_value})
            else:
                mongo_db.cms_kv.delete_one({"key": key})


# ---------- Branding new fields ----------
class TestBrandingNewFields:
    def test_branding_accepts_new_speed_fields(self, auth_client, api_client, mongo_db):
        existing = mongo_db.cms_kv.find_one({"key": "branding"}, {"_id": 0}) or {}
        prev = existing.get("value") or {}
        new_val = dict(prev)
        new_val["testimonials_speed_seconds"] = 42
        new_val["blob_animation_speed_seconds"] = 90
        new_val["marquee_speed_seconds"] = prev.get("marquee_speed_seconds", 30)
        try:
            r = auth_client.put(f"{API}/content/kv/branding", json={"value": new_val})
            assert r.status_code == 200, r.text[:300]
            g = api_client.get(f"{API}/content/kv/branding")
            data = g.json()
            assert data.get("testimonials_speed_seconds") == 42
            assert data.get("blob_animation_speed_seconds") == 90
            # existing fields preserved
            for k, v in prev.items():
                if k in ("testimonials_speed_seconds", "blob_animation_speed_seconds"):
                    continue
                assert data.get(k) == v, f"existing field {k} mutated"
        finally:
            auth_client.put(f"{API}/content/kv/branding", json={"value": prev})


# ---------- Concierge-logs regression ----------
class TestConciergeLogsRegression:
    def test_list(self, auth_client):
        r = auth_client.get(f"{API}/admin/concierge-logs?limit=5", timeout=30)
        assert r.status_code == 200
        assert isinstance(r.json(), list)

    def test_stats(self, auth_client):
        r = auth_client.get(f"{API}/admin/concierge-logs/stats", timeout=30)
        assert r.status_code == 200
        d = r.json()
        assert "total" in d and "by_status" in d and "by_phase" in d

    def test_csv(self, auth_client):
        r = auth_client.get(f"{API}/admin/concierge-logs.csv", timeout=30)
        assert r.status_code == 200
        assert "text/csv" in r.headers.get("content-type", "")
        assert r.text.startswith("created_at,status,")

    def test_patch_and_delete_lead(self, auth_client, mongo_db):
        lead_id = f"TEST_iter11_{uuid.uuid4().hex[:8]}"
        mongo_db.cms_concierge_logs.insert_one({
            "id": lead_id, "profile": "TEST_p", "development_type": "x",
            "phase": "y", "challenge": "z", "status": "new",
            "created_at": "2026-01-01T00:00:00+00:00", "is_deleted": False,
        })
        try:
            # PATCH
            r = auth_client.patch(f"{API}/admin/concierge-logs/{lead_id}", json={"status": "qualified", "notes": "ok"}, timeout=30)
            assert r.status_code == 200, r.text[:200]
            doc = mongo_db.cms_concierge_logs.find_one({"id": lead_id})
            assert doc.get("status") == "qualified"
            assert doc.get("notes") == "ok"
            # DELETE soft-deletes
            r2 = auth_client.delete(f"{API}/admin/concierge-logs/{lead_id}", timeout=30)
            assert r2.status_code == 200, r2.text[:200]
            doc = mongo_db.cms_concierge_logs.find_one({"id": lead_id})
            assert doc.get("is_deleted") is True
        finally:
            mongo_db.cms_concierge_logs.delete_one({"id": lead_id})
