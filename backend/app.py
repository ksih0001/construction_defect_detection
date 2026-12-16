"""Local HTTP service for construction-defect inspection.

The API contract is intentionally identical to the PCS-S01 front-end:
  GET  /              static front-end
  POST /api/register  /api/login  /api/logout
  GET  /api/me        /api/jobs   /api/jobs/<id>   /api/jobs/<id>/report
                       /api/jobs/<id>/photo/<photo-id>  /api/detector
  POST /api/jobs      /api/jobs/<id>/upload?name=<file>   /api/jobs/<id>/delete
"""
import argparse
from concurrent.futures import ThreadPoolExecutor
from http.cookies import SimpleCookie
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
import json
import logging
import os
from pathlib import Path
import shutil
from tempfile import SpooledTemporaryFile
import threading
import time
import webbrowser
from urllib.parse import parse_qs, urlsplit

from config import bind_address, detect_mode, model_path, public_hosts, web_dir
from detector import Detector
from reports import make_report
import storage as store
from storage import Problem, database

PUBLIC = {
    "index.html": "text/html; charset=utf-8",
    "app.js": "text/javascript; charset=utf-8",
    "scan.js": "text/javascript; charset=utf-8",
    "theme.css": "text/css; charset=utf-8",
    "facade.svg": "image/svg+xml",
    "detecta.svg": "image/svg+xml",
    "detecta-mark.svg": "image/svg+xml",
    "crack.jpg": "image/jpeg",
    "spalling.jpg": "image/jpeg",
    "corrosion.jpg": "image/jpeg",
}


class Handler(BaseHTTPRequestHandler):
    def log_message(self, *args):
        pass  # Do not write filenames or inspection IDs to terminal logs.

    def reply(self, data, mime="application/json", code=200, cookie=None, download=None):
        stream = hasattr(data, "read")
        if not stream and not isinstance(data, bytes):
            data = json.dumps(data).encode()
        self.send_response(code)
        self.send_header("Content-Type", mime)
        self.send_header("Cache-Control", "private, no-store")
        self.send_header("X-Content-Type-Options", "nosniff")
        self.send_header("Referrer-Policy", "no-referrer")
        self.send_header("Content-Security-Policy",
                         "default-src 'self'; img-src 'self' blob:; frame-ancestors 'none'; "
                         "base-uri 'none'; object-src 'none'")
        if cookie is not None:
            self.send_header("Set-Cookie",
                             f"{self.server.cookie}={cookie}; HttpOnly; SameSite=Strict; "
                             + ("Secure; " if self.server.public else "") +
                             f"Path=/; Max-Age={43200 if cookie else 0}")
        if download:
            self.send_header("Content-Disposition", f'attachment; filename="{download}"')
        length = data.seek(0, 2) if stream else len(data)
        if stream:
            data.seek(0)
        self.send_header("Content-Length", str(length))
        self.end_headers()
        if stream:
            shutil.copyfileobj(data, self.wfile)
        else:
            self.wfile.write(data)

    def body(self, photo=False):
        try:
            size = int(self.headers.get("Content-Length", 0))
            if not 0 < size <= (store.LIMIT if photo else 4096):
                raise Problem("size", 413)
            raw = self.rfile.read(size)
            if len(raw) != size:
                raise Problem("invalid")
            if photo:
                return raw
            obj = json.loads(raw)
            if not isinstance(obj, dict):
                raise Problem("fields")
            return obj
        except ValueError:
            raise Problem("fields") from None

    def route(self):
        post = self.command == "POST"
        host = self.headers.get("Host") or ""
        if host in (f"127.0.0.1:{self.server.server_port}",
                    f"localhost:{self.server.server_port}"):
            origin = "http://" + host
        elif host.lower() in self.server.public:
            origin = "https://" + host  # behind the hosting provider's HTTPS proxy
        else:
            raise Problem("origin", 403)
        if post and (self.headers.get("X-PCS") != "1"
                     or self.headers.get("Origin", origin) != origin):
            raise Problem("origin", 403)
        url = urlsplit(self.path)
        page = url.path.lstrip("/") or "index.html"
        if not post and page in PUBLIC:
            return self.reply((self.server.web / page).read_bytes(), PUBLIC[page])
        parts = page.split("/")
        if len(parts) < 2 or parts[0] != "api":
            raise Problem("missing", 404)
        cookies = SimpleCookie(self.headers.get("Cookie", ""))
        token = cookies[self.server.cookie].value if self.server.cookie in cookies else ""
        mode = self.server.detector.mode
        if post and page in ("api/register", "api/login"):
            new_token, name = store.authenticate(self.body(), page == "api/register")
            return self.reply({"name": name, "mode": mode}, cookie=new_token)
        with database() as db:
            user = store.current_user(db, token)
            if not post and page == "api/me":
                return self.reply({"name": user["fullname"] if user else None, "mode": mode})
            if post and page == "api/logout":
                db.execute("DELETE FROM sessions WHERE token=?", (store.digest(token),))
                db.commit()
                return self.reply({}, cookie="")
            if not user:
                raise Problem("login", 401)
            if not post and page == "api/detector":
                return self.reply(self.server.detector.describe())
            uid = user["id"]
            if page == "api/jobs":
                if post:
                    return self.reply({"id": store.new_job(uid, mode, self.body().get("total"))})
                return self.reply([
                    store.describe(db, dict(row), False)
                    for row in db.execute("""SELECT * FROM jobs WHERE owner=? AND created>?
                                             AND state!='uploading' ORDER BY created DESC""",
                                          (uid, time.time() - store.WEEK))
                ])
            if parts[1] != "jobs" or len(parts) < 3:
                raise Problem("missing", 404)
            key = parts[2]
            action = parts[3:]
            job = store.job_for(db, uid, key)
            if post and action == ["upload"]:
                filename = parse_qs(url.query).get("name", [""])[0]
                if store.add_photo(uid, key, filename, self.body(True)):
                    self.server.worker.submit(store.process_job, self.server.detector, key)
                return self.reply({"id": key})
            if not post and not action:
                return self.reply(store.describe(db, job))
            if post and action == ["delete"]:
                # Photos are removed with the job (ON DELETE CASCADE).
                db.execute("DELETE FROM jobs WHERE id=? AND owner=?", (key, uid))
                db.commit()
                return self.reply({})
            if not post and action == ["report"] and job["state"] == "done":
                with SpooledTemporaryFile(max_size=8 * 1024 ** 2) as stream:
                    make_report(db, store.describe(db, job), user["fullname"], stream)
                    return self.reply(stream, "application/pdf", download=f"Detecta-{key[:8]}.pdf")
            if not post and len(action) == 2 and action[0] == "photo":
                row = db.execute("SELECT preview FROM photos WHERE job=? AND id=?",
                                 (key, action[1])).fetchone()
                if row and row[0]:
                    return self.reply(row[0], "image/jpeg")
        raise Problem("missing", 404)

    def do_GET(self):
        try:
            self.route()
        except Problem as exc:
            self.reply({"error": str(exc)}, code=exc.code)
        except (ConnectionError, TimeoutError):
            pass
        except Exception:
            logging.exception("Request failed")
            self.reply({"error": "server"}, code=500)

    do_POST = do_GET


def server_at(port=0, mode=None, weights=None, web=None):
    server = ThreadingHTTPServer((bind_address(), port), Handler)
    server.public = public_hosts()
    server.cookie = "pcs_" + str(server.server_port)
    server.web = Path(web).resolve() if web else web_dir()
    server.detector = Detector(weights=weights, mode=mode)
    store.prepare()
    server.worker = ThreadPoolExecutor(max_workers=1)
    with database() as db:
        for row in db.execute("SELECT id FROM jobs WHERE state='processing'"):
            server.worker.submit(store.process_job, server.detector, row["id"])
    return server


def main():
    parser = argparse.ArgumentParser(description="Construction defect inspection backend")
    parser.add_argument("--port", type=int, default=int(os.environ.get("PORT", 8765)))
    parser.add_argument("--no-browser", action="store_true")
    parser.add_argument("--mode", choices=("auto", "rules", "yolo", "hybrid"),
                        default=None, help="detection mode (default: PCS_MODE or auto)")
    parser.add_argument("--model", default=None, help="path to an Ultralytics .pt file")
    parser.add_argument("--web", default=None, help="path to the static front-end directory")
    args = parser.parse_args()

    try:
        server = server_at(args.port, args.mode, args.model, args.web)
    except OSError as exc:
        if getattr(exc, "winerror", None) != 10048 and exc.errno not in (98, 48):
            raise
        server = server_at(0, args.mode, args.model, args.web)

    url = f"http://127.0.0.1:{server.server_port}"
    print(f"\nDetecta backend  |  {server.detector.mode}  |  {url}\nPress Ctrl+C to stop.\n",
          flush=True)
    stop = threading.Event()

    def sweep():
        while not stop.wait(600):
            store.cleanup()

    threading.Thread(target=sweep, daemon=True).start()
    if not args.no_browser:
        threading.Timer(0.6, webbrowser.open, args=[url]).start()
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        pass
    finally:
        stop.set()
        server.server_close()
        server.worker.shutdown(wait=True)


if __name__ == "__main__":
    main()
