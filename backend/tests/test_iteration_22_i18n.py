"""
Iteration 22 - Phase 1 i18n/SEO backend testing.
Tests: robots.txt, sitemap.xml, POST /api/leads (valid, invalid), GET /api/admin/leads auth.
"""
import os
import requests
import pytest

BASE_URL = os.environ.get("REACT_APP_BACKEND_URL", "https://places-legacy-site.preview.emergentagent.com").rstrip("/")


def test_robots_txt_preview():
    r = requests.get(f"{BASE_URL}/api/robots.txt", timeout=15)
    assert r.status_code == 200
    assert "Disallow: /" in r.text


def test_robots_head_200():
    r = requests.head(f"{BASE_URL}/api/robots.txt", timeout=15)
    assert r.status_code == 200


def test_sitemap_preview_empty_urlset():
    r = requests.get(f"{BASE_URL}/api/sitemap.xml", timeout=15)
    assert r.status_code == 200
    # In preview APP_ENV=preview → empty urlset
    assert "<urlset" in r.text
    # ensure no <url> children
    assert "<url>" not in r.text


def test_post_leads_valid_pt_pt():
    payload = {
        "name": "TEST_Lead_PT",
        "email": "TEST_lead_pt@example.com",
        "message": "Interessado em serviços",
        "locale": "pt-PT",
        "market": "PT",
        "utm_source": "test",
        "utm_medium": "cli",
        "utm_campaign": "iter22",
        "page_url": f"{BASE_URL}/pt-pt/contacto",
        "landing_page": f"{BASE_URL}/pt-pt",
    }
    r = requests.post(f"{BASE_URL}/api/leads", json=payload, timeout=20)
    assert r.status_code in (200, 201), r.text
    data = r.json()
    assert data.get("ok") is True
    assert "id" in data and isinstance(data["id"], str) and len(data["id"]) > 0


def test_post_leads_missing_email_and_phone_returns_400():
    payload = {
        "name": "TEST_NoContact",
        "message": "sem contato",
        "locale": "pt-BR",
        "market": "BR",
    }
    r = requests.post(f"{BASE_URL}/api/leads", json=payload, timeout=15)
    assert r.status_code == 400, f"expected 400, got {r.status_code}: {r.text}"


def test_post_leads_with_phone_only_valid():
    """If phone is provided without email, should still be accepted."""
    payload = {
        "name": "TEST_PhoneOnly",
        "phone": "+55 11 99999-9999",
        "message": "só telefone",
        "locale": "pt-BR",
        "market": "BR",
    }
    r = requests.post(f"{BASE_URL}/api/leads", json=payload, timeout=15)
    # accept 200/201; document if implementation requires email
    assert r.status_code in (200, 201), r.text


def test_admin_leads_requires_auth():
    r = requests.get(f"{BASE_URL}/api/admin/leads", timeout=15)
    assert r.status_code in (401, 403), f"expected 401/403 without token, got {r.status_code}"
