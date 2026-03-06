# TGStore — Family Vault on Telegram

Use Telegram as an **infinite, free BLOB store** for your family's photos and files.  
Built with **FastAPI + Telethon (MTProto) + MongoDB**.

```
Browser  →  FastAPI  →  MTProto  →  Telegram DC5 (Singapore)
         ←           ←  iter_download  ←
                  MongoDB (metadata only)
```

---

## Architecture

| Layer | Technology | Purpose |
|---|---|---|
| Protocol | Telethon (MTProto) | Bypasses Bot API 50 MB limit; up to 2 GB |
| Session | `StringSession` | No interactive SMS login on restarts |
| Upload | `upload_file(workers=4, part_size_kb=512)` | 4 parallel TCP streams, 512 KB chunks |
| Storage | Telegram Private Channel | Infinite headless BLOB store |
| Metadata | MongoDB (`motor` async driver) | Maps file names → `message_id` |
| Download | `iter_download` + `StreamingResponse` | Zero disk buffering on retrieval |
| Frontend | Vanilla JS SPA | Drag-drop, search, folder tree, previews |

---

## Setup (5 steps)

### Step 1 — Get Telegram API credentials

1. Go to **https://my.telegram.org** → Log In → **API development tools**
2. Create an app, copy `api_id` and `api_hash`

### Step 2 — Create a private storage channel

1. In Telegram, create a new **Private Channel** (not group)
2. Get its ID:
   - Forward any message from the channel to `@userinfobot`
   - The ID looks like `-1001234567890`

### Step 3 — Generate a StringSession

Run this **once on your local machine** (not the server):

```bash
pip install telethon
python generate_session.py
```

Enter your `api_id` and `api_hash`, verify via SMS, copy the long string output.

### Step 4 — Configure `.env`

```bash
cp .env.example .env
nano .env
```

Fill in:
```
TELEGRAM_API_ID=12345678
TELEGRAM_API_HASH=abcdef1234567890abcdef1234567890
TELEGRAM_STRING_SESSION=1BVtsOKABu...   ← from generate_session.py
TELEGRAM_STORAGE_CHANNEL=-1001234567890
MONGO_URI=mongodb://mongo:27017          ← use this for Docker
SECRET_KEY=your-random-64-char-string
ADMIN_USERNAME=yourname
ADMIN_PASSWORD=a-strong-password
```

### Step 5 — Run

**With Docker (recommended):**
```bash
docker compose up -d
```

**Without Docker:**
```bash
# Start MongoDB first
mongod --dbpath ./data/db &

# Install dependencies
cd backend && pip install -r requirements.txt cryptg

# Run
cd ..
uvicorn backend.main:app --host 0.0.0.0 --port 8000 --reload
```

Open **http://localhost:8000** in your browser.

---

## Hosting for your family

### Option A — Cloudflare Tunnel (free, no open ports)

```bash
# Install cloudflared
curl -L https://github.com/cloudflare/cloudflared/releases/latest/download/cloudflared-linux-amd64.deb -o cf.deb
sudo dpkg -i cf.deb

# Create a tunnel
cloudflared tunnel login
cloudflared tunnel create tgstore
cloudflared tunnel route dns tgstore yourdomain.com

# Start
cloudflared tunnel run --url http://localhost:8000 tgstore
```

### Option B — Nginx reverse proxy (VPS)

```nginx
server {
    listen 443 ssl;
    server_name files.yourfamily.com;

    ssl_certificate     /etc/letsencrypt/live/files.yourfamily.com/fullchain.pem;
    ssl_certificate_key /etc/letsencrypt/live/files.yourfamily.com/privkey.pem;

    # Increase for large file uploads
    client_max_body_size 2100m;
    proxy_read_timeout   600s;

    location / {
        proxy_pass         http://127.0.0.1:8000;
        proxy_set_header   Host $host;
        proxy_set_header   X-Real-IP $remote_addr;
        proxy_buffering    off;          # essential for streaming!
    }
}
```

```bash
certbot --nginx -d files.yourfamily.com
```

---

## API reference

| Method | Path | Description |
|---|---|---|
| `POST` | `/api/files/upload` | Upload file (multipart form) |
| `GET` | `/api/files/{id}` | Stream download file |
| `GET` | `/api/files?folder=/path` | List files in folder |
| `DELETE` | `/api/files/{id}` | Delete file |
| `GET` | `/api/folders?parent=/` | List sub-folders |
| `POST` | `/api/folders` | Create folder |
| `DELETE` | `/api/folders?path=/x` | Delete folder + contents |
| `GET` | `/api/search?q=term` | Search files by name |
| `GET` | `/health` | Health check |

---

## Performance tips

- **Install `cryptg`**: `pip install cryptg` — C-extension gives ~4× faster AES,
  dramatically improving upload/download speed
- **workers=4**: Already set in `telegram_client.py`; bump to 8 on fast connections
- **DC5 auto-selection**: Telethon auto-migrates files to the DC closest to you;
  for Indian users DC5 (Singapore) is typically selected automatically
- **Parallel uploads**: For large batches, open multiple browser tabs — each uses
  a separate TCP session to Telegram

---

## File size limits

| Source | Limit |
|---|---|
| Telegram Bot API | 50 MB |
| **Telethon MTProto (this project)** | **2 GB** |
| Available storage | Unlimited (Telegram stores for free) |

---

## Security note

- The `StringSession` string is equivalent to your Telegram login — **keep it secret**
- Add HTTP Basic Auth or OAuth in front of the app before sharing with family
- Consider using Cloudflare Access for zero-trust access control
