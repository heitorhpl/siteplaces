import os
import time
import pytest
import requests
from pymongo import MongoClient
from datetime import datetime, timedelta, timezone

BASE_URL = os.environ.get("REACT_APP_BACKEND_URL", "https://places-legacy-site.preview.emergentagent.com").rstrip("/")
MONGO_URL = os.environ.get("MONGO_URL", "mongodb://localhost:27017")
DB_NAME = os.environ.get("DB_NAME", "test_database")
ADMIN_EMAIL = "pedrohenrique@agenciaplaces.com.br"


@pytest.fixture(scope="session")
def base_url():
    return BASE_URL


@pytest.fixture(scope="session")
def mongo_db():
    client = MongoClient(MONGO_URL)
    yield client[DB_NAME]
    client.close()


@pytest.fixture(scope="session")
def admin_token(mongo_db):
    """Insert a session directly into mongo to bypass Emergent OAuth for testing."""
    token = f"test_admin_session_{int(time.time())}"
    mongo_db.cms_users.update_one(
        {"email": ADMIN_EMAIL},
        {"$set": {
            "user_id": f"test-admin-{int(time.time())}",
            "email": ADMIN_EMAIL,
            "name": "Pedro Henrique",
            "picture": "https://via.placeholder.com/150",
            "is_admin": True,
            "role": "admin",
        },
         "$setOnInsert": {"created_at": datetime.now(timezone.utc).isoformat()}},
        upsert=True,
    )
    mongo_db.cms_sessions.insert_one({
        "session_token": token,
        "email": ADMIN_EMAIL,
        "expires_at": (datetime.now(timezone.utc) + timedelta(days=7)).isoformat(),
        "created_at": datetime.now(timezone.utc).isoformat(),
    })
    yield token
    mongo_db.cms_sessions.delete_one({"session_token": token})


@pytest.fixture
def api_client():
    s = requests.Session()
    s.headers.update({"Content-Type": "application/json"})
    return s


@pytest.fixture
def auth_client(admin_token):
    s = requests.Session()
    s.headers.update({"Authorization": f"Bearer {admin_token}", "Content-Type": "application/json"})
    return s
