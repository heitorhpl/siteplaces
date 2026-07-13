"""
Iteration 26 — Backend regression for CMS Cases changes:
- is_hidden toggle via PUT /api/admin/cases/{id}
- section_styles (per-title colors + bullet color) persistence
- Rich HTML situation/solution/strategy/deliveries/results persistence & retrieval
- Backward compatibility: plain text situation still saves/loads
"""
import os
import copy
import pytest
import requests

BASE = os.environ["REACT_APP_BACKEND_URL"].rstrip("/")
SESSION = "TEST_SESSION_bc27f040c4be"
COOKIES = {"session_token": SESSION}


@pytest.fixture(scope="module")
def some_case():
    r = requests.get(f"{BASE}/api/content/cases")
    assert r.status_code == 200
    cases = r.json()
    assert len(cases) > 0
    # pick first
    return cases[0]


@pytest.fixture(scope="module")
def original_snapshot(some_case):
    # Deep copy for restoration
    return copy.deepcopy(some_case)


def test_get_case_by_slug(some_case):
    r = requests.get(f"{BASE}/api/content/cases/{some_case['slug']}")
    assert r.status_code == 200
    data = r.json()
    assert data["id"] == some_case["id"]


def test_toggle_is_hidden_persists(some_case, original_snapshot):
    cid = some_case["id"]
    payload = {**some_case, "is_hidden": True}
    r = requests.put(f"{BASE}/api/admin/cases/{cid}", json=payload, cookies=COOKIES)
    assert r.status_code == 200, r.text
    # Verify via GET
    r2 = requests.get(f"{BASE}/api/content/cases/{some_case['slug']}")
    assert r2.status_code == 200
    assert r2.json().get("is_hidden") is True

    # Toggle back
    payload2 = {**some_case, "is_hidden": False}
    r3 = requests.put(f"{BASE}/api/admin/cases/{cid}", json=payload2, cookies=COOKIES)
    assert r3.status_code == 200
    r4 = requests.get(f"{BASE}/api/content/cases/{some_case['slug']}")
    assert r4.json().get("is_hidden") in (False, None)


def test_section_styles_persist(some_case):
    cid = some_case["id"]
    styles = {
        "situation_color": "#8B00FF",
        "solution_color": "#00A86B",
        "strategy_color": "#FF0055",
        "deliveries_color": "#123456",
        "deliveries_bullet_color": "#00A86B",
        "results_color": "#333333",
    }
    payload = {**some_case, "section_styles": styles}
    r = requests.put(f"{BASE}/api/admin/cases/{cid}", json=payload, cookies=COOKIES)
    assert r.status_code == 200, r.text
    r2 = requests.get(f"{BASE}/api/content/cases/{some_case['slug']}")
    assert r2.status_code == 200
    ss = r2.json().get("section_styles") or {}
    for k, v in styles.items():
        assert ss.get(k) == v, f"Style {k} not persisted (got {ss.get(k)})"


def test_rich_html_situation_persists_and_backcompat(some_case, original_snapshot):
    cid = some_case["id"]
    rich = "<p>Hello <strong>world</strong></p><ul><li>Foo</li><li>Bar</li></ul>"
    payload = {**some_case, "situation": rich}
    r = requests.put(f"{BASE}/api/admin/cases/{cid}", json=payload, cookies=COOKIES)
    assert r.status_code == 200, r.text

    r2 = requests.get(f"{BASE}/api/content/cases/{some_case['slug']}")
    assert r2.status_code == 200
    body = r2.json()
    assert "<strong>world</strong>" in body["situation"]
    assert "<ul>" in body["situation"]

    # Backward compat: restore plain-text version and verify no coercion
    plain = "Texto plano sem tags — deve continuar funcionando."
    payload2 = {**some_case, "situation": plain}
    r3 = requests.put(f"{BASE}/api/admin/cases/{cid}", json=payload2, cookies=COOKIES)
    assert r3.status_code == 200
    r4 = requests.get(f"{BASE}/api/content/cases/{some_case['slug']}")
    assert r4.json()["situation"] == plain


def test_restore_original(some_case, original_snapshot):
    """Cleanup: restore the case to its original state."""
    cid = some_case["id"]
    r = requests.put(f"{BASE}/api/admin/cases/{cid}", json=original_snapshot, cookies=COOKIES)
    assert r.status_code == 200
