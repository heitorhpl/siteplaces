"""Tests for the Chatbot Marina feature: lead capture, chat, admin inbox, KV config."""
import os
import requests
import pytest

BASE_URL = os.environ.get("REACT_APP_BACKEND_URL", "https://places-legacy-site.preview.emergentagent.com").rstrip("/")
ADMIN_COOKIE = {"session_token": "TEST_SESSION_bc27f040c4be"}


@pytest.fixture(scope="module")
def created_lead_id():
    return {}


# ---------- KV config ----------
def test_get_chatbot_config_public():
    r = requests.get(f"{BASE_URL}/api/content/kv/chatbot_config", timeout=15)
    assert r.status_code == 200, r.text
    data = r.json()
    val = data.get("value") or data
    assert val.get("enabled") is True
    assert val.get("attendant_name") == "Marina"
    assert val.get("delay_seconds") == 20
    assert isinstance(val.get("script"), list) and len(val["script"]) >= 2
    assert val.get("whatsapp_number")


def test_put_chatbot_config_admin_persists():
    # Read current
    cur = requests.get(f"{BASE_URL}/api/content/kv/chatbot_config", timeout=15).json()
    val = cur.get("value") or cur
    original_delay = val.get("delay_seconds", 20)
    # Modify
    new_val = dict(val)
    new_val["delay_seconds"] = 5
    r = requests.put(
        f"{BASE_URL}/api/content/kv/chatbot_config",
        json={"value": new_val},
        cookies=ADMIN_COOKIE,
        timeout=15,
    )
    assert r.status_code == 200, r.text
    # Verify persisted
    r2 = requests.get(f"{BASE_URL}/api/content/kv/chatbot_config", timeout=15).json()
    v2 = r2.get("value") or r2
    assert v2.get("delay_seconds") == 5
    # Restore
    new_val["delay_seconds"] = original_delay
    requests.put(
        f"{BASE_URL}/api/content/kv/chatbot_config",
        json={"value": new_val},
        cookies=ADMIN_COOKIE,
        timeout=15,
    )


# ---------- Lead capture ----------
def test_create_chatbot_lead(created_lead_id):
    payload = {
        "name": "TEST_João Silva",
        "phone": "11999999999",
        "interest": "lançamento residencial",
        "page_url": "/pt-br",
        "conversation": [
            {"role": "bot", "text": "Como você se chama?"},
            {"role": "user", "text": "TEST_João Silva"},
            {"role": "bot", "text": "Qual seu WhatsApp?"},
            {"role": "user", "text": "11999999999"},
        ],
    }
    r = requests.post(f"{BASE_URL}/api/chatbot/lead", json=payload, timeout=15)
    assert r.status_code == 200, r.text
    data = r.json()
    assert data.get("ok") is True
    assert data.get("id")
    created_lead_id["id"] = data["id"]


def test_list_chatbot_leads_admin(created_lead_id):
    r = requests.get(f"{BASE_URL}/api/admin/chatbot-leads", cookies=ADMIN_COOKIE, timeout=15)
    assert r.status_code == 200, r.text
    items = r.json()
    assert isinstance(items, list)
    lid = created_lead_id.get("id")
    assert lid, "prior lead creation failed"
    found = next((x for x in items if x.get("id") == lid), None)
    assert found is not None, "lead not returned"
    assert found["name"] == "TEST_João Silva"
    assert found["phone"] == "11999999999"
    assert found["status"] == "new"
    assert found["is_deleted"] is False
    assert "_id" not in found  # ObjectId excluded


def test_list_chatbot_leads_requires_auth():
    r = requests.get(f"{BASE_URL}/api/admin/chatbot-leads", timeout=15)
    assert r.status_code in (401, 403)


def test_patch_chatbot_lead_status(created_lead_id):
    lid = created_lead_id["id"]
    r = requests.patch(
        f"{BASE_URL}/api/admin/chatbot-leads/{lid}",
        json={"status": "contacted"},
        cookies=ADMIN_COOKIE,
        timeout=15,
    )
    assert r.status_code == 200, r.text
    # verify
    items = requests.get(f"{BASE_URL}/api/admin/chatbot-leads", cookies=ADMIN_COOKIE, timeout=15).json()
    found = next((x for x in items if x.get("id") == lid), None)
    assert found["status"] == "contacted"


def test_delete_chatbot_lead_soft(created_lead_id):
    lid = created_lead_id["id"]
    r = requests.delete(
        f"{BASE_URL}/api/admin/chatbot-leads/{lid}",
        cookies=ADMIN_COOKIE,
        timeout=15,
    )
    assert r.status_code == 200, r.text
    # after delete, should not appear in list (soft)
    items = requests.get(f"{BASE_URL}/api/admin/chatbot-leads", cookies=ADMIN_COOKIE, timeout=15).json()
    assert not any(x.get("id") == lid for x in items)


# ---------- Chat with LLM ----------
def test_chatbot_chat_endpoint():
    r = requests.post(
        f"{BASE_URL}/api/chatbot/chat",
        json={"name": "João", "phone": "11999", "messages": [{"role": "user", "content": "Oi"}]},
        timeout=45,
    )
    assert r.status_code == 200, r.text
    data = r.json()
    assert "reply" in data
    assert isinstance(data["reply"], str)
    assert len(data["reply"]) > 0


def test_chatbot_chat_empty_messages_error():
    r = requests.post(f"{BASE_URL}/api/chatbot/chat", json={"messages": []}, timeout=15)
    assert r.status_code == 400
