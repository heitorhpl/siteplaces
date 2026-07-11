"""Backend tests for iteration 17: Cases layout controls, Timeline38, Classic badge,
next projects, apply flow, auth-gated endpoints route ordering."""
import os
import pytest
import requests

BASE_URL = os.environ.get("REACT_APP_BACKEND_URL").rstrip("/")
API = f"{BASE_URL}/api"


@pytest.fixture(scope="module")
def s():
    return requests.Session()


# ---------- Content public endpoints ----------
def test_jobs_list(s):
    r = s.get(f"{API}/content/jobs", timeout=15)
    assert r.status_code == 200
    assert isinstance(r.json(), list)


def test_careers_videos_list(s):
    r = s.get(f"{API}/content/careers-videos", timeout=15)
    assert r.status_code == 200
    assert isinstance(r.json(), list)


def test_kv_timeline_38(s):
    r = s.get(f"{API}/content/kv/timeline_38", timeout=15)
    assert r.status_code == 200
    data = r.json()
    # Endpoint may return {value:{...}} or {...} directly
    obj = data.get("value") if isinstance(data, dict) and "value" in data else data
    assert isinstance(obj, dict)
    events = obj.get("events") or []
    assert isinstance(events, list)
    assert len(events) >= 5, f"expected >=5 events, got {len(events)}"
    years = [str(e.get("year")) for e in events]
    for y in ["1988", "1998", "2008", "2018", "2026"]:
        assert y in years, f"year {y} missing in {years}"


def test_kv_home_sections_has_classic_label(s):
    r = s.get(f"{API}/content/kv/home_sections", timeout=15)
    assert r.status_code == 200
    data = r.json()
    obj = data.get("value") if isinstance(data, dict) and "value" in data else data
    assert isinstance(obj, dict)
    assert obj.get("classic_label") == "Clássicos Places", f"got {obj.get('classic_label')!r}"


def test_cases_list_and_classics(s):
    r = s.get(f"{API}/content/cases", timeout=15)
    assert r.status_code == 200
    cases = r.json()
    assert isinstance(cases, list)
    assert len(cases) >= 8, f"expected >=8 cases, got {len(cases)}"
    slugs = {c.get("slug"): c for c in cases}
    for slug in ["level-home-resort", "vale-dos-guimaraes"]:
        assert slug in slugs, f"case {slug} not found"
        assert slugs[slug].get("is_classic") is True, f"{slug} not marked classic"


def test_case_detail_level_home_resort(s):
    r = s.get(f"{API}/content/cases/level-home-resort", timeout=15)
    assert r.status_code == 200
    c = r.json()
    assert c.get("slug") == "level-home-resort"
    assert c.get("is_classic") is True


# ---------- Apply flow ----------
def test_apply_submit(s):
    payload = {
        "name": "TEST_Candidate",
        "linkedin": "https://linkedin.com/in/test",
        "job_id": "test-job",
        "job_title": "TEST Role",
    }
    r = s.post(f"{API}/content/apply", json=payload, timeout=15)
    assert r.status_code in (200, 201), f"{r.status_code}: {r.text[:200]}"
    data = r.json()
    assert data.get("ok") is True
    assert "id" in data


# ---------- Auth gate probes (should NOT be 200 without token) ----------
def test_put_timeline_38_requires_auth(s):
    r = s.put(f"{API}/content/kv/timeline_38", json={"value": {"events": []}}, timeout=15)
    assert r.status_code in (401, 403), f"expected 401/403, got {r.status_code}"


def test_put_home_sections_requires_auth(s):
    r = s.put(f"{API}/content/kv/home_sections", json={"value": {}}, timeout=15)
    assert r.status_code in (401, 403), f"expected 401/403, got {r.status_code}"


def test_ai_generate_icon_requires_auth(s):
    r = s.post(f"{API}/ai/generate-icon", json={"prompt": "test"}, timeout=15)
    assert r.status_code in (401, 403), f"expected 401/403, got {r.status_code}"


def test_admin_applications_route_not_shadowed(s):
    # Probing PUT /api/admin/applications/{aid} should not be routed to
    # /api/admin/{coll}/{item_id} — but without auth we just expect 401/403.
    r = s.put(f"{API}/admin/applications/nonexistent", json={"status": "reviewed"}, timeout=15)
    assert r.status_code in (401, 403, 404), f"unexpected {r.status_code}: {r.text[:200]}"


# ---------- Client Area auth ----------
def test_client_login_and_me(s):
    r = s.post(
        f"{API}/client/auth/login",
        json={"email": "cliente.demo@places.com.br", "password": "Demo@2026"},
        timeout=15,
    )
    assert r.status_code == 200, f"login failed: {r.status_code} {r.text[:200]}"
    data = r.json()
    token = data.get("access_token") or data.get("token")
    # Login may set httpOnly cookie; check either cookie or token
    has_cookie = any("client_access_token" in c.name for c in s.cookies)
    assert token or has_cookie, f"no token or cookie set: {data}"

    headers = {"Authorization": f"Bearer {token}"} if token else {}
    r2 = s.get(f"{API}/client/auth/me", headers=headers, timeout=15)
    assert r2.status_code == 200, f"me failed: {r2.status_code} {r2.text[:200]}"
    me = r2.json()
    assert "email" in me or "client" in me or "id" in me
