"""SQLite storage: accounts, sessions, batches and background analysis."""
from contextlib import contextmanager
from hashlib import pbkdf2_hmac, sha256
import hmac
import json
import logging
from pathlib import Path
import secrets
import sqlite3
import time
import unicodedata

from config import database_path

DATABASE = database_path()
WEEK = 7 * 86400
LIMIT = 20 * 1024 * 1024


class Problem(Exception):
    def __init__(self, message, code=400):
        super().__init__(message)
        self.code = code


@contextmanager
def database():
    conn = sqlite3.connect(DATABASE, timeout=30)
    conn.row_factory = sqlite3.Row
    conn.execute("PRAGMA foreign_keys=ON")
    try:
        with conn:
            yield conn
    finally:
        conn.close()


def prepare():
    Path(DATABASE).parent.mkdir(exist_ok=True, parents=True)
    with database() as db:
        db.executescript("""
        CREATE TABLE IF NOT EXISTS users(
            id INTEGER PRIMARY KEY, username TEXT UNIQUE, fullname TEXT, salt BLOB, digest BLOB);
        CREATE TABLE IF NOT EXISTS sessions(
            token TEXT PRIMARY KEY, owner INTEGER REFERENCES users, expires REAL);
        CREATE TABLE IF NOT EXISTS jobs(
            id TEXT PRIMARY KEY, owner INTEGER REFERENCES users, created REAL, mode TEXT,
            total INTEGER, size INTEGER DEFAULT 0, state TEXT DEFAULT 'uploading');
        CREATE INDEX IF NOT EXISTS user_jobs ON jobs(owner, created);
        CREATE TABLE IF NOT EXISTS photos(
            id INTEGER PRIMARY KEY, job TEXT REFERENCES jobs ON DELETE CASCADE, name TEXT,
            raw BLOB, preview BLOB, status TEXT DEFAULT 'pending', width INTEGER, height INTEGER,
            findings TEXT DEFAULT '[]');
        CREATE INDEX IF NOT EXISTS job_photos ON photos(job);
        """)
    cleanup()


def cleanup():
    now = time.time()
    with database() as db:
        db.execute("DELETE FROM sessions WHERE expires<=?", (now,))
        db.execute("DELETE FROM jobs WHERE created<=? OR (state='uploading' AND created<?)",
                   (now - WEEK, now - 3600))


def digest(token):
    return sha256(token.encode()).hexdigest()


def authenticate(values, register):
    if not isinstance(values, dict) or any(not isinstance(v, str) for v in values.values()):
        raise Problem("fields")
    user = unicodedata.normalize("NFKC", values.get("username", "")).strip().casefold()
    name = values.get("fullname", "").strip()
    password = values.get("password", "")
    if not 2 <= len(user) <= 64 or not user.isprintable() or not 8 <= len(password) <= 128:
        raise Problem("fields")
    with database() as db:
        if register:
            if not name.isprintable() or not 1 <= len(name) <= 60:
                raise Problem("fields")
            if password != values.get("confirm"):
                raise Problem("mismatch")
            salt = secrets.token_bytes(16)
            hashed = pbkdf2_hmac("sha256", password.encode(), salt, 600000)
            try:
                uid = db.execute(
                    "INSERT INTO users(username,fullname,salt,digest) VALUES (?,?,?,?)",
                    (user, name, salt, hashed),
                ).lastrowid
            except sqlite3.IntegrityError:
                raise Problem("taken", 409) from None
        else:
            row = db.execute("SELECT * FROM users WHERE username=?", (user,)).fetchone()
            salt = row["salt"] if row else secrets.token_bytes(16)
            hashed = pbkdf2_hmac("sha256", password.encode(), salt, 600000)
            if not row or not hmac.compare_digest(row["digest"], hashed):
                raise Problem("credentials", 403)
            uid, name = row["id"], row["fullname"]
        token = secrets.token_urlsafe(32)
        db.execute("INSERT INTO sessions VALUES (?,?,?)",
                   (digest(token), uid, time.time() + 43200))
    return token, name


def current_user(db, token):
    return db.execute("""SELECT users.id,fullname FROM sessions JOIN users ON owner=users.id
                         WHERE token=? AND expires>?""", (digest(token), time.time())).fetchone()


def job_for(db, uid, job_id):
    row = db.execute("SELECT * FROM jobs WHERE id=? AND owner=? AND created>?",
                     (job_id, uid, time.time() - WEEK)).fetchone()
    if not row:
        raise Problem("missing", 404)
    return dict(row)


def describe(db, job, details=True):
    rows = db.execute("""SELECT id,name,status,width,height,findings FROM photos
                         WHERE job=? ORDER BY id""", (job["id"],))
    photos = [dict(row) for row in rows]
    labels = set()
    for photo in photos:
        photo["findings"] = json.loads(photo["findings"])
        labels.update(item["label"] for item in photo["findings"])
    job["labels"] = sorted(labels)
    job["processed"] = sum(photo["status"] != "pending" for photo in photos)
    job["skipped"] = sum(photo["status"] not in ("ok", "pending") for photo in photos)
    if details:
        job["photos"] = photos
    return job


def new_job(uid, mode, count):
    if type(count) is not int or not 1 <= count <= 200:
        raise Problem("limit")
    key = secrets.token_hex(12)
    with database() as db:
        db.execute("INSERT INTO jobs(id,owner,created,mode,total) VALUES (?,?,?,?,?)",
                   (key, uid, time.time(), mode, count))
    return key


def add_photo(uid, key, filename, data):
    if (not filename.isprintable() or len(filename) > 255
            or not filename.lower().endswith((".jpeg", ".jpg", ".png"))):
        raise Problem("format")
    if not 0 < len(data) <= LIMIT:
        raise Problem("size")
    with database() as db:
        db.execute("BEGIN IMMEDIATE")
        job = job_for(db, uid, key)
        if job["state"] != "uploading":
            raise Problem("closed", 409)
        if job["size"] + len(data) > 1024 ** 3:
            raise Problem("size")
        db.execute("INSERT INTO photos(job,name,raw) VALUES (?,?,?)", (key, filename, data))
        count = db.execute("SELECT count(*) FROM photos WHERE job=?", (key,)).fetchone()[0]
        ready = count == job["total"]
        db.execute("UPDATE jobs SET size=size+?,state=? WHERE id=?",
                   (len(data), "processing" if ready else "uploading", key))
        return ready


def process_job(detector, key):
    with database() as db:
        job = db.execute("SELECT mode FROM jobs WHERE id=?", (key,)).fetchone()
        if not job:
            return
        if job["mode"] != detector.mode:
            db.execute("UPDATE photos SET status='error',raw=NULL WHERE job=? AND status='pending'",
                       (key,))
        while True:
            row = db.execute("SELECT id,raw FROM photos WHERE job=? AND status='pending' LIMIT 1",
                             (key,)).fetchone()
            if not row:
                break
            try:
                status, width, height, found, preview = detector.analyze(row["raw"])
            except Exception:
                logging.exception("Photo analysis failed")
                status, width, height, found, preview = "error", 0, 0, [], None
            db.execute("""UPDATE photos SET raw=NULL, preview=?, status=?, width=?, height=?,
                          findings=? WHERE id=? AND job=?""",
                       (preview, status, width, height, json.dumps(found), row["id"], key))
            db.commit()
        db.execute("UPDATE jobs SET state='done' WHERE id=?", (key,))
