"""Iteration 19 backend tests — case slug endpoint + regressions."""
import os
import requests
import pytest

BASE_URL = os.environ.get("REACT_APP_BACKEND_URL", "").rstrip("/")


@pytest.fixture(scope="module")
def s():
    ses = requests.Session()
    ses.headers.update({"Content-Type": "application/json"})
    return ses


# Backend: GET /api/content/cases/{slug}
class TestCaseBySlug:
    def test_get_case_by_valid_slug(self, s):
        r = s.get(f"{BASE_URL}/api/content/cases/level-home-resort", timeout=20)
        assert r.status_code == 200, r.text
        d = r.json()
        assert d.get("slug") == "level-home-resort"
        assert "title" in d or "name" in d

    def test_get_case_by_invalid_slug(self, s):
        r = s.get(f"{BASE_URL}/api/content/cases/nonexistent-slug-xyz-123", timeout=20)
        assert r.status_code == 404

    def test_cases_list_still_works(self, s):
        r = s.get(f"{BASE_URL}/api/content/cases", timeout=20)
        assert r.status_code == 200
        arr = r.json()
        assert isinstance(arr, list) and len(arr) > 0


# Regression: client area login
class TestClientAuth:
    def test_client_login_ok(self, s):
        r = s.post(
            f"{BASE_URL}/api/client/auth/login",
            json={"email": "cliente.demo@places.com.br", "password": "Demo@2026"},
            timeout=20,
        )
        assert r.status_code == 200, r.text
        # cookie set
        assert "client_access_token" in r.cookies or "client_access_token" in "".join(
            r.headers.get("set-cookie", "")
        )

    def test_client_me(self, s):
        # login first
        s.post(
            f"{BASE_URL}/api/client/auth/login",
            json={"email": "cliente.demo@places.com.br", "password": "Demo@2026"},
            timeout=20,
        )
        r = s.get(f"{BASE_URL}/api/client/auth/me", timeout=20)
        assert r.status_code == 200


# Regression: content collections
class TestContent:
    @pytest.mark.parametrize("coll", ["cases", "insights", "services", "team", "history", "jobs"])
    def test_content_collections(self, s, coll):
        r = s.get(f"{BASE_URL}/api/content/{coll}", timeout=20)
        assert r.status_code == 200

    def test_home_sections_kv(self, s):
        r = s.get(f"{BASE_URL}/api/content/kv/home_sections", timeout=20)
        assert r.status_code == 200

    def test_timeline_38_kv(self, s):
        r = s.get(f"{BASE_URL}/api/content/kv/timeline_38", timeout=20)
        assert r.status_code == 200
        d = r.json()
        assert "events" in d or isinstance(d, dict)
