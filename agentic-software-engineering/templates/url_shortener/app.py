import hashlib
import os
import sqlite3
from datetime import datetime, timezone
from urllib.parse import urlparse
from contextlib import contextmanager
from fastapi import FastAPI, HTTPException, Request
from fastapi.responses import RedirectResponse
from pydantic import BaseModel, Field, field_validator

DATABASE_PATH = os.getenv("DATABASE_PATH", "url_shortener.db")
app = FastAPI(title="URL Shortener API", version="1.0.0")

@contextmanager
def db():
    connection = sqlite3.connect(DATABASE_PATH)
    connection.row_factory = sqlite3.Row
    try:
        yield connection
        connection.commit()
    finally:
        connection.close()

def init_db():
    with db() as conn:
        conn.execute("""CREATE TABLE IF NOT EXISTS links (
            code TEXT PRIMARY KEY,
            original_url TEXT NOT NULL,
            created_at TEXT NOT NULL
        )""")
        conn.execute("""CREATE TABLE IF NOT EXISTS clicks (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            code TEXT NOT NULL,
            clicked_at TEXT NOT NULL,
            user_agent TEXT,
            FOREIGN KEY(code) REFERENCES links(code)
        )""")

@app.on_event("startup")
def startup():
    init_db()

class ShortenRequest(BaseModel):
    url: str
    custom_alias: str | None = Field(default=None, min_length=3, max_length=32)

    @field_validator("url")
    @classmethod
    def validate_url(cls, value):
        parsed = urlparse(value)
        if parsed.scheme not in ("http", "https") or not parsed.netloc:
            raise ValueError("Only absolute HTTP/HTTPS URLs are accepted")
        return value

    @field_validator("custom_alias")
    @classmethod
    def validate_alias(cls, value):
        if value is not None and not value.replace("-", "").replace("_", "").isalnum():
            raise ValueError("Alias may contain only letters, numbers, hyphens, and underscores")
        return value

def make_code(url: str) -> str:
    return hashlib.sha256(url.encode("utf-8")).hexdigest()[:7]

@app.get("/health")
def health():
    return {"status": "ok"}

@app.post("/shorten", status_code=201)
def shorten(payload: ShortenRequest, request: Request):
    code = payload.custom_alias or make_code(payload.url)
    now = datetime.now(timezone.utc).isoformat()
    with db() as conn:
        existing = conn.execute("SELECT original_url FROM links WHERE code = ?", (code,)).fetchone()
        if existing and existing["original_url"] != payload.url:
            raise HTTPException(status_code=409, detail="Short code already belongs to another URL")
        conn.execute("INSERT OR IGNORE INTO links(code, original_url, created_at) VALUES (?, ?, ?)",
                     (code, payload.url, now))
    base = str(request.base_url).rstrip("/")
    return {"code": code, "short_url": f"{base}/{code}", "original_url": payload.url}

@app.get("/{code}")
def redirect(code: str, request: Request):
    if code in ("docs", "openapi.json", "redoc", "health", "shorten"):
        raise HTTPException(status_code=404, detail="Short code not found")
    with db() as conn:
        link = conn.execute("SELECT original_url FROM links WHERE code = ?", (code,)).fetchone()
        if not link:
            raise HTTPException(status_code=404, detail="Short code not found")
        conn.execute("INSERT INTO clicks(code, clicked_at, user_agent) VALUES (?, ?, ?)",
                     (code, datetime.now(timezone.utc).isoformat(), request.headers.get("user-agent")))
    return RedirectResponse(link["original_url"], status_code=307)

@app.get("/analytics/{code}")
def analytics(code: str):
    with db() as conn:
        link = conn.execute("SELECT code FROM links WHERE code = ?", (code,)).fetchone()
        if not link:
            raise HTTPException(status_code=404, detail="Short code not found")
        row = conn.execute("SELECT COUNT(*) AS clicks, MIN(clicked_at) AS first_click, MAX(clicked_at) AS last_click FROM clicks WHERE code = ?", (code,)).fetchone()
    return {"code": code, "total_clicks": row["clicks"], "first_click": row["first_click"], "last_click": row["last_click"]}
