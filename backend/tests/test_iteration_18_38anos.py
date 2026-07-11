"""Iteration 18: Timeline38 dedicated page + Certifications 3 categories + regression."""
import os
import requests
import pytest

BASE_URL = os.environ.get("REACT_APP_BACKEND_URL", "https://places-legacy-site.preview.emergentagent.com").rstrip("/")


@pytest.fixture(scope="module")
def api():
    s = requests.Session()
    s.headers.update({"Content-Type": "application/json"})
    return s


class TestCertifications:
    def test_certifications_returns_9_items_3_categories(self, api):
        r = api.get(f"{BASE_URL}/api/content/kv/certifications")
        assert r.status_code == 200
        data = r.json()
        assert isinstance(data, list), f"Expected list, got {type(data)}"
        assert len(data) == 9, f"Expected 9 items, got {len(data)}"
        cats = {item["category"] for item in data}
        assert cats == {"reconhecimento", "parceria", "certificacao"}, f"Categories: {cats}"
        by_cat = {c: [i for i in data if i["category"] == c] for c in cats}
        for c, items in by_cat.items():
            assert len(items) == 3, f"Category {c} has {len(items)} items"

    def test_reconhecimento_items(self, api):
        data = api.get(f"{BASE_URL}/api/content/kv/certifications").json()
        names = {i["name"] for i in data if i["category"] == "reconhecimento"}
        assert "Prêmio Master Imobiliário 2024" in names
        assert "Top of Mind Marketing Imobiliário" in names
        assert "Prêmio Master Real Estate" in names

    def test_parceria_items(self, api):
        data = api.get(f"{BASE_URL}/api/content/kv/certifications").json()
        names = {i["name"] for i in data if i["category"] == "parceria"}
        assert names == {"Google Partner", "RD Station Partner", "Meta Business Partner"}

    def test_certificacao_items(self, api):
        data = api.get(f"{BASE_URL}/api/content/kv/certifications").json()
        names = {i["name"] for i in data if i["category"] == "certificacao"}
        assert names == {"ABMI", "ADEMI", "ISO 9001"}


class TestTimeline38:
    def test_timeline_38_kv(self, api):
        r = api.get(f"{BASE_URL}/api/content/kv/timeline_38")
        assert r.status_code == 200
        data = r.json()
        assert data.get("enabled") is True
        events = data.get("events", [])
        assert len(events) == 5, f"Expected 5 events, got {len(events)}"
        years = [e.get("year") for e in events]
        assert years == ["1988", "1998", "2008", "2018", "2026"], f"Years: {years}"


class TestRouteOrdering:
    def test_content_jobs_public(self, api):
        r = api.get(f"{BASE_URL}/api/content/jobs")
        assert r.status_code == 200
        assert isinstance(r.json(), list)

    def test_content_careers_videos(self, api):
        r = api.get(f"{BASE_URL}/api/content/careers-videos")
        assert r.status_code == 200
        assert isinstance(r.json(), list)

    def test_admin_applications_requires_auth(self, api):
        r = api.get(f"{BASE_URL}/api/admin/applications")
        # Should require auth (401) not 404 (route missing)
        assert r.status_code in (401, 403, 405), f"Got {r.status_code}"

    def test_cases_kv(self, api):
        r = api.get(f"{BASE_URL}/api/content/kv/cases_config")
        assert r.status_code == 200
