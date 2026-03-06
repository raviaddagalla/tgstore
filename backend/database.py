"""
MongoDB metadata layer.

Schema:
  files collection:
    _id          : ObjectId
    name         : str       — original filename
    folder_path  : str       — e.g. "/Family/2024/Goa Trip"
    size         : int       — bytes
    mime_type    : str
    uploaded_by  : str
    uploaded_at  : datetime
    tg_message_id: int       — Telegram message ID in storage channel
    tg_file_id   : str       — Telegram file_id (serialised)
    tg_access_hash: str      — needed for re-download
    tg_dc_id     : int       — data-centre the file lives on
    thumbnail    : str|None  — base64 thumbnail for images

  folders collection:
    path         : str  (unique index)
    created_at   : datetime
    created_by   : str
"""

from datetime import datetime, UTC
from motor.motor_asyncio import AsyncIOMotorClient, AsyncIOMotorDatabase
from bson import ObjectId
from typing import Optional
from backend.config import get_settings

_client: Optional[AsyncIOMotorClient] = None


def get_db() -> AsyncIOMotorDatabase:
    return _client[get_settings().mongo_db_name]


async def connect_db():
    global _client
    cfg = get_settings()
    _client = AsyncIOMotorClient(cfg.mongo_uri)
    db = _client[cfg.mongo_db_name]

    # Indexes
    await db.files.create_index("folder_path")
    await db.files.create_index("uploaded_at")
    await db.files.create_index("tg_message_id", unique=True)
    await db.folders.create_index("path", unique=True)
    print("✅  MongoDB connected")


async def disconnect_db():
    if _client:
        _client.close()


# ─── File helpers ─────────────────────────────────────────────────────────────

async def insert_file(meta: dict) -> str:
    meta["uploaded_at"] = datetime.now(UTC)
    result = await get_db().files.insert_one(meta)
    return str(result.inserted_id)


async def get_file(file_id: str) -> Optional[dict]:
    doc = await get_db().files.find_one({"_id": ObjectId(file_id)})
    if doc:
        doc["id"] = str(doc.pop("_id"))
    return doc


async def list_files(folder_path: str) -> list[dict]:
    cursor = get_db().files.find(
        {"folder_path": folder_path}
    ).sort("uploaded_at", -1)
    docs = []
    async for doc in cursor:
        doc["id"] = str(doc.pop("_id"))
        docs.append(doc)
    return docs


async def delete_file(file_id: str) -> Optional[dict]:
    doc = await get_db().files.find_one_and_delete({"_id": ObjectId(file_id)})
    if doc:
        doc["id"] = str(doc.pop("_id"))
    return doc


async def search_files(query: str) -> list[dict]:
    cursor = get_db().files.find(
        {"name": {"$regex": query, "$options": "i"}}
    ).sort("uploaded_at", -1).limit(50)
    docs = []
    async for doc in cursor:
        doc["id"] = str(doc.pop("_id"))
        docs.append(doc)
    return docs


# ─── Folder helpers ───────────────────────────────────────────────────────────

async def ensure_folder(path: str, created_by: str = "system"):
    await get_db().folders.update_one(
        {"path": path},
        {"$setOnInsert": {"path": path, "created_at": datetime.now(UTC), "created_by": created_by}},
        upsert=True,
    )


async def list_folders(parent: str = "/") -> list[dict]:
    """Return immediate children of parent folder."""
    # Match paths that are exactly one level deeper than parent
    prefix = parent.rstrip("/") + "/"
    cursor = get_db().folders.find({"path": {"$regex": f"^{prefix}[^/]+$"}})
    docs = []
    async for doc in cursor:
        doc.pop("_id", None)
        docs.append(doc)
    return docs


async def delete_folder(path: str) -> int:
    """Delete folder and all files inside it. Returns count of deleted files."""
    result = await get_db().files.delete_many(
        {"folder_path": {"$regex": f"^{path}"}}
    )
    await get_db().folders.delete_many({"path": {"$regex": f"^{path}"}})
    return result.deleted_count
