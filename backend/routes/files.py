"""
File & folder REST API routes.

POST   /api/files/upload          — upload a file (stream → Telegram)
GET    /api/files/{file_id}        — download a file (stream ← Telegram)
GET    /api/files                  — list files in a folder
DELETE /api/files/{file_id}        — delete file
GET    /api/folders                — list sub-folders
POST   /api/folders                — create folder
DELETE /api/folders                — delete folder + contents
GET    /api/search                 — search files by name
"""

import mimetypes
from typing import Optional

from fastapi import APIRouter, UploadFile, File, Form, HTTPException, Query, Depends
from fastapi.responses import StreamingResponse

from backend import database as db
from backend import telegram_client as tg
from backend.config import get_settings

router = APIRouter(prefix="/api")


# ─── Upload ───────────────────────────────────────────────────────────────────

@router.post("/files/upload")
async def upload_file(
    file: UploadFile = File(...),
    folder_path: str = Form(default="/"),
    uploaded_by: str = Form(default="family"),
):
    cfg = get_settings()

    # Validate size from content-length if provided
    # FastAPI UploadFile doesn't reliably provide size
    file_size = 0
    if "content-length" in file.headers:
        try:
            file_size = int(file.headers["content-length"])
        except:
            file_size = 0

    if file_size and file_size > cfg.max_file_size_bytes:
        raise HTTPException(413, f"File exceeds {cfg.max_file_size_mb} MB limit")

    # Ensure the target folder exists in MongoDB
    await db.ensure_folder(folder_path, created_by=uploaded_by)

    data = await file.read()

    async def _once():
        yield data

    tg_meta = await tg.upload_stream(
        async_iter=_once(),
        filename=file.filename,
        file_size=len(data),
        caption=f"{folder_path}/{file.filename}",
    )

    file_id = await db.insert_file({
        "name": file.filename,
        "folder_path": folder_path,
        "size": len(data),
        "mime_type": tg_meta["mime_type"],
        "uploaded_by": uploaded_by,
        **tg_meta,
    })

    return {"id": file_id, "name": file.filename, "folder_path": folder_path, **tg_meta}


# ─── Download ─────────────────────────────────────────────────────────────────

@router.get("/files/{file_id}")
async def download_file(file_id: str):
    meta = await db.get_file(file_id)
    if not meta:
        raise HTTPException(404, "File not found")

    mime = meta.get("mime_type") or "application/octet-stream"
    filename = meta["name"]

    async def _gen():
        async for chunk in tg.download_stream(meta["tg_message_id"]):
            yield bytes(chunk)

    headers = {
        "Content-Disposition": f'inline; filename="{filename}"',
        "Cache-Control": "private, max-age=3600",
    }
    if meta.get("size"):
        headers["Content-Length"] = str(meta["size"])

    return StreamingResponse(_gen(), media_type=mime, headers=headers)


# ─── List files ───────────────────────────────────────────────────────────────

@router.get("/files")
async def list_files(folder: str = Query(default="/")):
    files = await db.list_files(folder)
    return {"files": files, "folder": folder}


# ─── Delete file ──────────────────────────────────────────────────────────────

@router.delete("/files/{file_id}")
async def delete_file(file_id: str):
    meta = await db.delete_file(file_id)
    if not meta:
        raise HTTPException(404, "File not found")
    try:
        await tg.delete_message(meta["tg_message_id"])
    except Exception:
        pass  # message may already be gone; metadata already deleted
    return {"deleted": file_id}


# ─── Folders ──────────────────────────────────────────────────────────────────

@router.get("/folders")
async def list_folders(parent: str = Query(default="/")):
    folders = await db.list_folders(parent)
    return {"folders": folders, "parent": parent}


@router.post("/folders")
async def create_folder(path: str = Form(...), created_by: str = Form(default="family")):
    await db.ensure_folder(path, created_by=created_by)
    return {"path": path, "created": True}


@router.delete("/folders")
async def delete_folder(path: str = Query(...)):
    count = await db.delete_folder(path)
    return {"path": path, "files_deleted": count}


# ─── Search ───────────────────────────────────────────────────────────────────

@router.get("/search")
async def search(q: str = Query(..., min_length=1)):
    results = await db.search_files(q)
    return {"results": results, "query": q}
