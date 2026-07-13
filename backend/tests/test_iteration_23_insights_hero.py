"""Iteration 23 — Insight rich blocks + Hero unlimited titles"""
import os, uuid, asyncio, requests, pytest
from datetime import datetime, timezone, timedelta
from motor.motor_asyncio import AsyncIOMotorClient

BASE = os.environ.get("REACT_APP_BACKEND_URL", "https://places-legacy-site.preview.emergentagent.com").rstrip("/")
MONGO_URL = os.environ.get("MONGO_URL", "mongodb://localhost:27017")
DB_NAME = os.environ.get("DB_NAME", "test_database")


@pytest.fixture(scope="module")
def session_token():
    token = f"TEST_SESSION_{uuid.uuid4().hex[:12]}"
    async def _seed():
        client = AsyncIOMotorClient(MONGO_URL)
        db = client[DB_NAME]
        await db.cms_sessions.insert_one({
            "session_token": token,
            "email": "pedrohenrique@agenciaplaces.com.br",
            "expires_at": (datetime.now(timezone.utc) + timedelta(days=7)).isoformat(),
            "created_at": datetime.now(timezone.utc).isoformat(),
        })
        client.close()
    asyncio.get_event_loop().run_until_complete(_seed())
    return token


@pytest.fixture
def admin_client(session_token):
    s = requests.Session()
    s.cookies.set("session_token", session_token)
    return s


def test_health_public_content():
    r = requests.get(f"{BASE}/api/content/insights", timeout=15)
    assert r.status_code == 200
    assert isinstance(r.json(), list)


def test_admin_auth_required():
    r = requests.get(f"{BASE}/api/admin/users", timeout=15)
    assert r.status_code == 401


def test_create_insight_with_all_6_block_types(admin_client):
    slug = f"teste-blocks-{uuid.uuid4().hex[:6]}"
    blocks = [
        {"id": "ib_1", "type": "richtext", "spacing_px": 24, "html": "<p>Um <b>parágrafo</b> formatado.</p>"},
        {"id": "ib_2", "type": "youtube", "spacing_px": 24, "url": "https://www.youtube.com/watch?v=dQw4w9WgXcQ", "caption": "Vídeo"},
        {"id": "ib_3", "type": "image", "spacing_px": 32, "src": "https://images.unsplash.com/photo-1497366216548-37526070297c?w=1200", "alt": "sala", "caption": ""},
        {"id": "ib_4", "type": "colored_list", "spacing_px": 24, "color_key": "yellow", "title": "Aprendizados", "items": ["a", "b", "c"]},
        {"id": "ib_5", "type": "quote", "spacing_px": 40, "text": "Uma frase marcante.", "author": "Autor"},
        {"id": "ib_6", "type": "audio", "spacing_px": 24, "src": "https://file-examples.com/storage/fef1b3c9f0f0a06d4d1e5a8/2017/11/file_example_MP3_700KB.mp3", "title": "Narração"},
    ]
    payload = {
        "slug": slug, "title": "TEST_Rich Blocks Insight", "topic": "Estratégia",
        "author": "Bot Test", "role": "QA", "year": 2026, "readMin": 4,
        "cover": "https://images.unsplash.com/photo-1497366216548-37526070297c?w=1200",
        "excerpt": "Testing blocks", "body": "<p>Body</p>",
        "keyLearnings": ["k1"], "content_blocks": blocks,
    }
    r = admin_client.post(f"{BASE}/api/admin/insights", json=payload, timeout=20)
    assert r.status_code in (200, 201), f"{r.status_code}: {r.text[:400]}"
    created = r.json()
    assert created.get("slug") == slug

    # Verify persistence
    r2 = requests.get(f"{BASE}/api/content/insights", timeout=15)
    assert r2.status_code == 200
    found = next((i for i in r2.json() if i["slug"] == slug), None)
    assert found is not None, "Newly-created insight not found in public listing"
    cb = found.get("content_blocks") or []
    assert len(cb) == 6, f"Expected 6 blocks, got {len(cb)}"
    types = [b["type"] for b in cb]
    assert types == ["richtext", "youtube", "image", "colored_list", "quote", "audio"]
    assert cb[3]["color_key"] == "yellow"
    assert cb[3]["items"] == ["a", "b", "c"]

    # Cleanup
    admin_client.delete(f"{BASE}/api/admin/insights/{created['id']}", timeout=15)


def test_hero_rotation_6_titles(admin_client):
    # Read current
    cur = requests.get(f"{BASE}/api/content/kv/home_sections", timeout=15).json() or {}
    original_rotation = cur.get("hero_rotation", [])

    rotation6 = [{"title_html": f"Title <em>{i}</em>", "subtitle": f"Sub {i}"} for i in range(6)]
    payload = {"value": {**cur, "hero_rotation": rotation6, "hero_rotation_seconds": 6, "cases_per_row": 2}}
    r = admin_client.put(f"{BASE}/api/content/kv/home_sections", json=payload, timeout=15)
    assert r.status_code in (200, 201), f"{r.status_code}: {r.text[:300]}"

    got = requests.get(f"{BASE}/api/content/kv/home_sections", timeout=15).json()
    assert len(got.get("hero_rotation", [])) == 6
    assert got["hero_rotation"][0]["subtitle"] == "Sub 0"
    assert got["hero_rotation"][5]["subtitle"] == "Sub 5"

    # Restore
    admin_client.put(f"{BASE}/api/content/kv/home_sections",
                     json={"value": {**cur, "hero_rotation": original_rotation}}, timeout=15)
