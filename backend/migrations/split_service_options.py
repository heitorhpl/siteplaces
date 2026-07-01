"""One-off migration: split old `options` field on cms_services so that
remuneration terms (Preço Fixo/Fixo+variável/Variável) move to `remuneration`.

Run once via: cd /app/backend && python3 migrations/split_service_options.py
"""
import asyncio, os
from motor.motor_asyncio import AsyncIOMotorClient
from dotenv import load_dotenv

load_dotenv("/app/backend/.env")

REMUNERATION_MAP = {
    "preço fixo": "Preço Fixo",
    "preco fixo": "Preço Fixo",
    "fixo + variável": "Fixo + variável",
    "fixo + variavel": "Fixo + variável",
    "variável": "Variável",
    "variavel": "Variável",
}


def norm(s: str) -> str:
    return (s or "").strip().lower()


async def main():
    client = AsyncIOMotorClient(os.environ["MONGO_URL"])
    db = client[os.environ["DB_NAME"]]
    changed = 0
    async for svc in db.cms_services.find({}):
        opts = svc.get("options", []) or []
        existing_rem = list(svc.get("remuneration", []) or [])
        new_opts, new_rem = [], list(existing_rem)
        for opt in opts:
            if norm(opt) in REMUNERATION_MAP:
                canon = REMUNERATION_MAP[norm(opt)]
                if canon not in new_rem:
                    new_rem.append(canon)
            else:
                new_opts.append(opt)
        if new_opts != opts or new_rem != existing_rem:
            await db.cms_services.update_one(
                {"_id": svc["_id"]},
                {"$set": {"options": new_opts, "remuneration": new_rem}},
            )
            changed += 1
    print(f"Migrated {changed} service documents.")


if __name__ == "__main__":
    asyncio.run(main())
