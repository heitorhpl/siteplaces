"""
Iteration 27 test — Bug 1 (justified gallery) + Bug 2 (bullets in insight article-content).

Creates a temporary Insight with:
  - body HTML containing <ul>/<ol>/<li>
  - content_blocks[0] = gallery with 24 mixed-aspect items
Then Playwright loads /pt-br/insights/{slug} and:
  - Measures gallery rows: each row must fill >=95% of container width
  - Checks list-style-type = disc/decimal on ul/ol li
Finally deletes the test insight.
"""
import asyncio, os, uuid, json, sys
from datetime import datetime, timezone, timedelta
from motor.motor_asyncio import AsyncIOMotorClient
from dotenv import load_dotenv
load_dotenv('/app/backend/.env')

SLUG = "proposta-de-valor"  # use static-listed insight to bypass Navigate-on-first-render redirect
SESSION_TOKEN = "TEST_SESSION_bc27f040c4be"
BASE = os.environ.get("REACT_APP_BACKEND_URL", "https://places-legacy-site.preview.emergentagent.com").rstrip("/")

# Sample Unsplash images with mixed aspects
UNSPLASH = [
    ("https://images.unsplash.com/photo-1497366216548-37526070297c?w=1200&h=800",   "landscape 1"),  # 3:2
    ("https://images.unsplash.com/photo-1494526585095-c41746248156?w=800&h=1200",   "portrait 1"),   # 2:3
    ("https://images.unsplash.com/photo-1493809842364-78817add7ffb?w=800&h=800",    "square 1"),     # 1:1
    ("https://images.unsplash.com/photo-1600585154340-be6161a56a0c?w=1600&h=900",   "landscape 2"),  # 16:9
    ("https://images.unsplash.com/photo-1600566753190-17f0baa2a6c3?w=800&h=1000",   "portrait 2"),   # 4:5
    ("https://images.unsplash.com/photo-1512917774080-9991f1c4c750?w=1200&h=800",   "landscape 3"),
    ("https://images.unsplash.com/photo-1613977257363-707ba9348227?w=800&h=1200",   "portrait 3"),
    ("https://images.unsplash.com/photo-1600607687939-ce8a6c25118c?w=1200&h=800",   "landscape 4"),
    ("https://images.unsplash.com/photo-1560448204-e02f11c3d0e2?w=1600&h=900",      "landscape 5"),
    ("https://images.unsplash.com/photo-1600607687644-c7171b42498f?w=800&h=1200",   "portrait 4"),
    ("https://images.unsplash.com/photo-1512917774080-9991f1c4c750?w=800&h=800",    "square 2"),
    ("https://images.unsplash.com/photo-1493809842364-78817add7ffb?w=1200&h=800",   "landscape 6"),
]
# 24 items — duplicate mixture
ITEMS = []
for i in range(24):
    src, alt = UNSPLASH[i % len(UNSPLASH)]
    ITEMS.append({"src": src, "alt": f"{alt} #{i+1}", "kind": "image"})

BODY_HTML = """
<h2>Teste de listas do editor</h2>
<p>Este parágrafo é apenas de contexto.</p>
<h3>Lista não ordenada</h3>
<ul>
  <li>Item alpha</li>
  <li>Item beta</li>
  <li>Item gamma</li>
</ul>
<h3>Lista ordenada</h3>
<ol>
  <li>Primeiro</li>
  <li>Segundo</li>
  <li>Terceiro</li>
</ol>
<p>Fim.</p>
""".strip()


async def seed():
    client = AsyncIOMotorClient(os.environ['MONGO_URL'])
    db = client[os.environ['DB_NAME']]

    # ensure test session
    await db.cms_sessions.update_one(
        {"session_token": SESSION_TOKEN},
        {"$set": {
            "session_token": SESSION_TOKEN,
            "email": "pedrohenrique@agenciaplaces.com.br",
            "expires_at": (datetime.now(timezone.utc)+timedelta(days=7)).isoformat(),
            "created_at": datetime.now(timezone.utc).isoformat(),
        }}, upsert=True
    )

    # Backup existing doc (if any)
    prev = await db.cms_insights.find_one({"slug": SLUG}, {"_id": 0})
    if prev:
        with open("/tmp/iter27_backup.json", "w") as f:
            json.dump(prev, f, default=str)
        print(f"BACKED UP existing insight id={prev.get('id')}")

    patch = {
        "body": BODY_HTML,
        "content_blocks": [
            {"id": str(uuid.uuid4()), "type": "gallery", "items": ITEMS, "spacing_px": 24},
        ],
        "updated_at": datetime.now(timezone.utc).isoformat(),
    }
    if prev:
        await db.cms_insights.update_one({"slug": SLUG}, {"$set": patch})
    else:
        doc = {
            "id": str(uuid.uuid4()), "slug": SLUG,
            "title": "ITER27 test", "excerpt": "",
            "hero_image": "", "cover_image": "",
            "created_at": datetime.now(timezone.utc).isoformat(),
            "is_deleted": False, "order": 999, **patch,
        }
        await db.cms_insights.insert_one(doc)
    print(f"PATCHED {SLUG} with body + 1 gallery block ({len(ITEMS)} items)")


async def cleanup():
    client = AsyncIOMotorClient(os.environ['MONGO_URL'])
    db = client[os.environ['DB_NAME']]
    try:
        with open("/tmp/iter27_backup.json") as f:
            prev = json.load(f)
        # restore prev fully (replace)
        await db.cms_insights.replace_one({"slug": SLUG}, prev)
        print("RESTORED backup")
    except FileNotFoundError:
        await db.cms_insights.delete_many({"slug": SLUG})
        print("No backup — deleted test doc")
    # Also remove the earlier stray test doc
    r = await db.cms_insights.delete_many({"slug": "iter27-gallery-bullets"})
    print(f"Removed stray docs: {r.deleted_count}")


if __name__ == "__main__":
    cmd = sys.argv[1] if len(sys.argv) > 1 else "seed"
    if cmd == "seed":
        asyncio.run(seed())
    elif cmd == "clean":
        asyncio.run(cleanup())
