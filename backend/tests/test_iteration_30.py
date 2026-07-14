"""Iteration 30 backend tests — contact_extras/presence_extended KV, /admin/translate,
translations shape for sobre KV, sobre_videos unlimited.
"""
import os
import pytest
import requests

BASE_URL = os.environ.get("REACT_APP_BACKEND_URL", "").rstrip("/")
SESSION = "TEST_SESSION_bc27f040c4be"


@pytest.fixture(scope="module")
def client():
    s = requests.Session()
    s.headers.update({"Content-Type": "application/json"})
    s.cookies.set("session_token", SESSION)
    return s


def _put_kv(client, key, value):
    r = client.put(f"{BASE_URL}/api/content/kv/{key}", json={"value": value})
    return r


# ---- KV: contact_extras ----
class TestContactExtrasKV:
    def test_put_contact_extras(self, client):
        payload = {"hero_title": "Vem conhecer", "hero_subtitle": "Café e estratégia", "success_title": "Aguardamos"}
        r = _put_kv(client, "contact_extras", payload)
        assert r.status_code == 200, r.text
        assert r.json().get("ok") is True

    def test_get_contact_extras(self, client):
        r = client.get(f"{BASE_URL}/api/content/kv/contact_extras")
        assert r.status_code == 200
        v = r.json()
        assert v["hero_title"] == "Vem conhecer"
        assert v["hero_subtitle"] == "Café e estratégia"
        assert v["success_title"] == "Aguardamos"


# ---- KV: presence_extended ----
class TestPresenceExtendedKV:
    def test_put_presence(self, client):
        payload = {"active": ["SP", "GO", "MG"], "past": ["RJ", "BA"], "international": ["Portugal", "Paraguai"]}
        r = _put_kv(client, "presence_extended", payload)
        assert r.status_code == 200, r.text

    def test_get_presence(self, client):
        r = client.get(f"{BASE_URL}/api/content/kv/presence_extended")
        assert r.status_code == 200
        v = r.json()
        assert v["past"] == ["RJ", "BA"]
        assert v["international"] == ["Portugal", "Paraguai"]
        assert "SP" in v["active"]


# ---- /admin/translate ----
class TestAdminTranslate:
    def test_translate_en_es(self, client):
        payload = {"fields": {"hero_title": "Vem tomar café"}, "target_langs": ["en", "es"], "context": "generic"}
        r = client.post(f"{BASE_URL}/api/admin/translate", json=payload)
        assert r.status_code == 200, r.text
        data = r.json()
        assert "en" in data and "es" in data
        assert "hero_title" in data["en"]
        assert "hero_title" in data["es"]
        # Best-effort content check: EN should mention coffee, ES should be different from PT
        en_val = (data["en"]["hero_title"] or "").lower()
        es_val = (data["es"]["hero_title"] or "").lower()
        assert en_val and es_val
        assert en_val != "vem tomar café"  # translation happened
        # EN should mention "coffee"
        assert "coffee" in en_val or "have" in en_val or "come" in en_val, f"Unexpected EN: {en_val}"


# ---- KV: sobre with translations overlay ----
class TestSobreKVTranslations:
    def test_put_get_sobre_with_translations(self, client):
        payload = {
            "pillars_eyebrow": "Nosso Método: <b>Construção</b> de Valor do Lugar",
            "pillars_title": "Quatro pilares",
            "translations": {"en": {"pillars_title": "Four pillars of Value Placemaking"}},
        }
        r = _put_kv(client, "sobre", payload)
        assert r.status_code == 200, r.text
        r2 = client.get(f"{BASE_URL}/api/content/kv/sobre")
        assert r2.status_code == 200
        v = r2.json()
        assert v["pillars_title"] == "Quatro pilares"
        assert v["translations"]["en"]["pillars_title"] == "Four pillars of Value Placemaking"


# ---- KV: sobre_videos unlimited (7+) ----
class TestSobreVideosUnlimited:
    def test_put_get_seven_videos(self, client):
        vids = [{"title": f"Video {i}", "url": f"https://youtu.be/{i}"} for i in range(7)]
        r = _put_kv(client, "sobre_videos", vids)
        assert r.status_code == 200
        r2 = client.get(f"{BASE_URL}/api/content/kv/sobre_videos")
        assert r2.status_code == 200
        got = r2.json()
        assert isinstance(got, list)
        assert len(got) == 7
