"""Run from backend/: .venv/bin/python -m unittest discover -s tests -v"""
from http.cookiejar import CookieJar
from io import BytesIO
from pathlib import Path
from tempfile import TemporaryDirectory
import json
import sys
import threading
import time
import types
import unittest
from unittest.mock import patch
from urllib.error import HTTPError
from urllib.request import HTTPCookieProcessor, Request, build_opener

from PIL import Image

from app import server_at
from config import WEB
from detector import Detector
from reports import make_report
import storage as store


class _Value:
    def __init__(self, value):
        self.value = value

    def item(self):
        return self.value


class _Coordinates:
    def __init__(self, values):
        self.values = values

    def __getitem__(self, index):
        return self

    def tolist(self):
        return self.values


class _FakeBox:
    cls = _Value(0)
    conf = _Value(0.91)
    xyxy = _Coordinates([10, 20, 110, 120])


class _FakeYOLO:
    names = {0: "crack"}

    def __init__(self, path):
        self.path = path

    def predict(self, **kwargs):
        return [types.SimpleNamespace(boxes=[_FakeBox()])]


class InspectionTests(unittest.TestCase):
    def setUp(self):
        folder = TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        root = Path(folder.name)
        patcher = patch.object(store, "DATABASE", root / "test.db")
        patcher.start()
        self.addCleanup(patcher.stop)
        store.prepare()
        self.detector = Detector(root / "no-model.pt", mode="rules")
        self.account = {
            "username": "Example", "fullname": "Test Engineer",
            "password": "SamplePassword", "confirm": "SamplePassword",
        }

    def register(self):
        token, _ = store.authenticate(self.account, True)
        with store.database() as db:
            return store.current_user(db, token)["id"]

    def test_accounts(self):
        self.register()
        with self.assertRaisesRegex(store.Problem, "taken"):
            store.authenticate(self.account, True)
        with self.assertRaisesRegex(store.Problem, "credentials"):
            store.authenticate(dict(self.account, password="wrong-pass"), False)
        token, name = store.authenticate(dict(self.account, username="EXAMPLE"), False)
        self.assertEqual(name, self.account["fullname"])
        with store.database() as db:
            self.assertIsNotNone(store.current_user(db, token))
            db.execute("UPDATE sessions SET expires=0")
            self.assertIsNone(store.current_user(db, token))

    def test_detector_modes_and_validation(self):
        self.assertEqual(self.detector.mode, "rules")
        self.assertEqual(self.detector.analyze(b"broken")[0], "invalid")
        for side, expected in [(40, "small"), (300, "blur")]:
            buffer = BytesIO()
            Image.new("RGB", (side, side), "gray").save(buffer, format="PNG")
            self.assertEqual(self.detector.analyze(buffer.getvalue())[0], expected)
        with self.assertRaisesRegex(RuntimeError, "YOLO mode"):
            Detector(Path("/nonexistent/model.pt"), mode="yolo")

    def test_batch_report_ownership_and_expiry(self):
        owner = self.register()
        other, _ = store.authenticate(dict(self.account, username="other"), True)
        job_id = store.new_job(owner, "rules", 3)
        for index, label in enumerate(("Crack", "Spalling", "Corrosion")):
            data = (WEB / (label.lower() + ".jpg")).read_bytes()
            self.assertEqual(store.add_photo(owner, job_id, "现场照片.jpg", data), index == 2)
        store.process_job(self.detector, job_id)
        with store.database() as db:
            other_id = store.current_user(db, other)["id"]
            with self.assertRaisesRegex(store.Problem, "missing"):
                store.job_for(db, other_id, job_id)
            job = store.describe(db, store.job_for(db, owner, job_id))
            self.assertEqual(job["state"], "done")
            self.assertEqual(job["labels"], ["Corrosion", "Crack", "Spalling"])
            self.assertEqual(db.execute("SELECT count(raw) FROM photos").fetchone()[0], 0)
            report = BytesIO()
            make_report(db, job, self.account["fullname"], report)
            self.assertTrue(report.getvalue().startswith(b"%PDF-"))
            db.execute("UPDATE jobs SET created=?", (time.time() - store.WEEK - 1,))
            with self.assertRaisesRegex(store.Problem, "missing"):
                store.job_for(db, owner, job_id)
        store.cleanup()
        with store.database() as db:
            self.assertEqual(db.execute("SELECT count(*) FROM photos").fetchone()[0], 0)

    def test_yolo_mapping_and_hybrid_fallback(self):
        root = Path(store.DATABASE).parent
        weights = root / "fake-model.pt"
        weights.write_bytes(b"fake")
        fake_module = types.ModuleType("ultralytics")
        fake_module.YOLO = _FakeYOLO
        sample = (WEB / "crack.jpg").read_bytes()

        with patch.dict(sys.modules, {"ultralytics": fake_module}):
            yolo = Detector(weights, mode="yolo")
            self.assertEqual(yolo.rule_labels, ())
            status, _, _, findings, _ = yolo.analyze(sample)
            self.assertEqual(status, "ok")
            self.assertEqual([f["label"] for f in findings], ["Crack"])
            self.assertEqual([f["source"] for f in findings], ["model"])

            hybrid = Detector(weights, mode="hybrid")
            self.assertEqual(hybrid.rule_labels, ("Spalling", "Corrosion"))
            _, _, _, findings, _ = hybrid.analyze(sample)
            self.assertTrue(any(f["label"] == "Crack" and f["source"] == "model"
                                for f in findings))
            self.assertTrue(all(f["source"] == "rules"
                                for f in findings if f["label"] != "Crack"))

    def test_http_contract(self):
        server = server_at(0, mode="rules")
        thread = threading.Thread(target=server.serve_forever, daemon=True)
        thread.start()

        def stop_server():
            server.shutdown()
            server.server_close()
            thread.join(timeout=5)

        self.addCleanup(stop_server)
        opener = build_opener(HTTPCookieProcessor(CookieJar()))
        base = f"http://127.0.0.1:{server.server_port}"

        def call(path, data=None):
            headers = {"X-PCS": "1", "Origin": base} if data is not None else {}
            body = json.dumps(data).encode() if data is not None else None
            request = Request(base + path, data=body, headers=headers)
            with opener.open(request, timeout=10) as response:
                return response.status, response.read()

        self.assertEqual(call("/")[0], 200)
        status, body = call("/api/me")
        self.assertEqual((status, json.loads(body)["name"]), (200, None))
        _, body = call("/api/register", self.account)
        self.assertEqual(json.loads(body)["mode"], "rules")
        _, body = call("/api/me")
        self.assertEqual(json.loads(body)["name"], self.account["fullname"])
        _, body = call("/api/jobs", {"total": 1})
        job_id = json.loads(body)["id"]
        _, body = call(f"/api/jobs/{job_id}")
        self.assertEqual(json.loads(body)["state"], "uploading")
        self.assertEqual(call(f"/api/jobs/{job_id}/delete", {})[0], 200)
        with self.assertRaises(HTTPError) as gone:
            call(f"/api/jobs/{job_id}")
        self.assertEqual(gone.exception.code, 404)
        _, body = call("/api/jobs")
        self.assertEqual(json.loads(body), [])


if __name__ == "__main__":
    unittest.main()
