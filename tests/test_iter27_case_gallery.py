"""Patch case 'level-home-resort' with a 24-item gallery block for Bug 1 testing.
Backs up + restores original content_blocks."""
import asyncio, os, uuid, json, sys
from datetime import datetime, timezone
from motor.motor_asyncio import AsyncIOMotorClient
from dotenv import load_dotenv
load_dotenv('/app/backend/.env')

SLUG = "level-home-resort"

UNSPLASH = [
    ("https://images.unsplash.com/photo-1497366216548-37526070297c?w=1200&h=800",   "landscape 1"),
    ("https://images.unsplash.com/photo-1494526585095-c41746248156?w=800&h=1200",   "portrait 1"),
    ("https://images.unsplash.com/photo-1493809842364-78817add7ffb?w=800&h=800",    "square 1"),
    ("https://images.unsplash.com/photo-1600585154340-be6161a56a0c?w=1600&h=900",   "landscape 2"),
    ("https://images.unsplash.com/photo-1600566753190-17f0baa2a6c3?w=800&h=1000",   "portrait 2"),
    ("https://images.unsplash.com/photo-1512917774080-9991f1c4c750?w=1200&h=800",   "landscape 3"),
    ("https://images.unsplash.com/photo-1613977257363-707ba9348227?w=800&h=1200",   "portrait 3"),
    ("https://images.unsplash.com/photo-1600607687939-ce8a6c25118c?w=1200&h=800",   "landscape 4"),
    ("https://images.unsplash.com/photo-1560448204-e02f11c3d0e2?w=1600&h=900",      "landscape 5"),
    ("https://images.unsplash.com/photo-1600607687644-c7171b42498f?w=800&h=1200",   "portrait 4"),
    ("https://images.unsplash.com/photo-1512917774080-9991f1c4c750?w=800&h=800",    "square 2"),
    ("https://images.unsplash.com/photo-1493809842364-78817add7ffb?w=1200&h=800",   "landscape 6"),
]
ITEMS = [{"src": UNSPLASH[i % len(UNSPLASH)][0], "alt": f"{UNSPLASH[i % len(UNSPLASH)][1]} #{i+1}", "kind": "image"} for i in range(24)]

# also test videos-only gallery — YouTube embeds
VIDEO_ITEMS = [
    {"src": f"https://www.youtube.com/watch?v=dQw4w9WgXcQ", "alt": f"video {i+1}", "kind": "video"} for i in range(6)
]

BLOCKS = [
    {"id": str(uuid.uuid4()), "type": "gallery", "items": ITEMS, "spacing_px": 24},
    {"id": str(uuid.uuid4()), "type": "gallery", "items": VIDEO_ITEMS, "spacing_px": 24},
]


async def seed():
    client = AsyncIOMotorClient(os.environ['MONGO_URL'])
    db = client[os.environ['DB_NAME']]
    prev = await db.cms_cases.find_one({"slug": SLUG}, {"_id": 0})
    if not prev:
        print("MISSING case", SLUG); return
    with open(f"/tmp/iter27_case_backup_{SLUG}.json", "w") as f:
        json.dump(prev, f, default=str)
    await db.cms_cases.update_one(
        {"slug": SLUG},
        {"$set": {"content_blocks": BLOCKS, "updated_at": datetime.now(timezone.utc).isoformat()}},
    )
    print(f"PATCHED case {SLUG} with 2 gallery blocks (24 imgs + 6 videos)")


async def cleanup():
    client = AsyncIOMotorClient(os.environ['MONGO_URL'])
    db = client[os.environ['DB_NAME']]
    try:
        with open(f"/tmp/iter27_case_backup_{SLUG}.json") as f:
            prev = json.load(f)
        await db.cms_cases.replace_one({"slug": SLUG}, prev)
        print("RESTORED", SLUG)
    except FileNotFoundError:
        print("No backup found for", SLUG)


if __name__ == "__main__":
    cmd = sys.argv[1] if len(sys.argv) > 1 else "seed"
    asyncio.run(seed() if cmd == "seed" else cleanup())
