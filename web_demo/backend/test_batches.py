"""Batch acceptance tests using only temporary records and in-process HTTP."""
import os
import sqlite3
import unittest
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
from tempfile import TemporaryDirectory
from threading import Barrier
from unittest.mock import patch

import cv2
import numpy as np
from fastapi import FastAPI
from fastapi.testclient import TestClient

from . import batches, batch_api
from .inspection import Ledger

NAMES = ("PET", "HDPE", "PVC", "LDPE", "PP", "PS")


class BatchTests(unittest.TestCase):
    def setUp(self):
        temp = TemporaryDirectory(dir=Path(__file__).parent)
        self.addCleanup(temp.cleanup)
        self.path = Path(temp.name) / "test.sqlite3"
        self.ledger = Ledger(self.path, NAMES)
        self.number = 0
        app = FastAPI()
        batch_api.install(app, self.ledger)
        self.client = TestClient(app)
        self.addCleanup(self.client.close)

    def item(self, category="PET", source="camera", verify=True):
        self.number += 1
        record = dict(number=self.number, category="PET", confidence=82, bounding_polygon=[])
        self.ledger.record(source, "test-session", [(record, b"test")])
        key = record["id"]
        if verify:
            self.assertTrue(self.ledger.decide(key, "verify", "reviewer", category))
        return key

    def sort(self, key):
        return self.ledger.decide(key, "segregate", "sorter", bin_id="A-12")

    def fill(self, count, category="PET"):
        for _ in range(count):
            self.assertTrue(self.sort(self.item(category)))

    def progress(self, category="PET"):
        return self.client.get("/batches/progress").json()[category]

    def listing(self):
        return self.client.get("/batches").json()

    def create(self):
        self.fill(25)
        return "/batches/" + self.listing()[0]["id"]

    def test_threshold_carry_and_restart(self):
        self.fill(24)
        self.assertEqual(self.listing(), [])
        self.assertEqual(self.progress(), {"pending": 24, "completed": 0})
        last = self.item()
        self.assertTrue(self.sort(last))
        self.assertFalse(self.sort(last))
        self.assertEqual(self.progress(), {"pending": 0, "completed": 1})
        self.fill(5)
        reopened = Ledger(self.path, NAMES)
        with reopened.connect() as db:
            self.assertEqual(batches.progress(db, NAMES)["PET"], {"pending": 5, "completed": 1})
        self.assertEqual(len(self.listing()), 1)

    def test_mixed_and_six_independent_categories(self):
        self.fill(15)
        self.fill(10, "HDPE")
        self.assertEqual(self.listing(), [])
        self.fill(10)
        self.fill(15, "HDPE")
        for category in NAMES[2:]:
            self.fill(25, category)
        self.assertEqual({b["category"] for b in self.listing()}, set(NAMES))
        for category in NAMES:
            self.assertEqual(self.progress(category), {"pending": 0, "completed": 1})

    def test_exclusions_and_corrections(self):
        a = self.item(verify=False)
        self.assertFalse(self.sort(a))
        self.assertTrue(self.ledger.decide(a, "reject", "op"))
        self.assertFalse(self.sort(a))
        self.item()
        self.item(source="upload")
        self.assertEqual(self.progress()["pending"], 0)
        b = self.item()
        self.assertTrue(self.ledger.decide(b, "correct", "op", "PP"))
        self.assertFalse(self.ledger.decide(b, "segregate", "op", "PET"))
        self.assertTrue(self.sort(b))
        self.assertFalse(self.ledger.decide(b, "correct", "op", "PVC"))
        self.assertEqual(self.progress("PP")["pending"], 1)
        self.assertEqual(self.progress()["pending"], 0)
        self.fill(24, "PP")
        data = self.client.get("/batches/" + self.listing()[0]["id"]).json()
        self.assertTrue(all(r["verified"] == "PP" for r in data["items"]))
        self.assertTrue(any(e["item_id"] == b and e["kind"] == "CORRECTED" for e in data["history"]))
        self.assertEqual(data["items"][0]["prediction"], "PET")

    def test_upload_batch_and_qr(self):
        for _ in range(27):
            self.assertTrue(self.sort(self.item("HDPE", source="upload")))
        self.assertEqual(self.progress("HDPE"), {"pending": 2, "completed": 1})
        self.assertEqual(self.client.get("/batches/" + self.listing()[0]["id"] + "/qr").status_code, 200)

    def test_duplicate_session_track(self):
        self.item()
        self.number = 0
        with self.assertRaises(sqlite3.IntegrityError):
            self.item()

    def test_qr_scan_download_phone_and_missing(self):
        self.fill(50)
        labels = set()
        phone = TestClient(batch_api.phone_app(self.ledger))
        self.addCleanup(phone.close)
        for batch in self.listing():
            path = "/batches/" + batch["id"]
            png = self.client.get(path + "/qr?download=true")
            self.assertIn("attachment", png.headers["content-disposition"])
            image = cv2.imdecode(np.frombuffer(png.content, np.uint8), cv2.IMREAD_GRAYSCALE)
            url, _, _ = cv2.QRCodeDetector().detectAndDecode(image)
            self.assertEqual(url, batches.base_url() + path)
            labels.add(url)
            for _ in range(2):
                report = phone.get(url).json()
                self.assertEqual(report["id"], batch["id"])
                self.assertTrue(report["read_only"])
                self.assertEqual(len(report["items"]), 25)
                self.assertEqual(report["items"][0]["bin_id"], "A-12")
            self.assertIn("text/html", phone.get(url, headers={"Accept":"text/html"}).headers["content-type"])
            self.assertEqual(phone.get("/batch-report.js").status_code, 200)
            self.assertEqual(phone.get(path + "/download").json()["id"], batch["id"])
            self.assertEqual(phone.post(path + "/weight", json={}).status_code, 404)
            self.assertEqual(phone.get("/batches").status_code, 404)
        self.assertEqual(len(labels), 2)
        self.assertEqual(len(self.listing()), 2)
        for suffix in ("", "/download", "/qr", "/history"):
            self.assertEqual(self.client.get("/batches/missing" + suffix).status_code, 404)

    def test_reissue(self):
        path = self.create()
        with patch.dict(os.environ, EPR_BASE_URL="http://192.168.10.123:8001"):
            data = self.client.post(path + "/qr", json={"operator": "A"}).json()
            self.assertEqual(data["qr_url"], batches.base_url() + path)
            self.assertEqual(len(self.listing()), 1)

    def test_measurements_and_status(self):
        path = self.create()
        def post(action, **data):
            return self.client.post(path + "/" + action, json=dict(operator="A", **data))
        self.assertEqual(post("status", status="DISPATCHED").status_code, 400)
        for values in (dict(net=0), dict(net="1.2345"), dict(gross=1, tare=2), dict(tare=1),
                       dict(net=2, gross=3, tare=1), dict(net="NaN")):
            self.assertEqual(post("weight", **values).status_code, 400)
        self.assertEqual(post("weight", net="1.2").json()["status"], "WEIGHED")
        data = post("weight", gross="1.250", tare="0.150").json()
        self.assertEqual(data["weight"]["net"], 1.1)
        self.assertEqual(len(data["weights"]), 2)
        self.assertEqual(data["item_count"], 25)
        for status in ("STORED", "SEALED", "DISPATCHED"):
            self.assertEqual(post("status", status=status, note="test").json()["status"], status)
        self.assertEqual(post("weight", net=1).status_code, 400)
        events = self.client.get(path + "/history").json()
        self.assertEqual(sum(e["kind"] == "STATUS_CHANGED" for e in events), 4)
        self.assertIn("WEIGHT_CORRECTED", {e["kind"] for e in events})

    def test_membership_guards(self):
        self.fill(50)
        a, b = self.listing()
        extra = self.item()
        with self.ledger.connect() as db:
            first = db.execute("SELECT item_id FROM batch_items WHERE batch_id=?", (a["id"],)).fetchone()[0]
            for values in [(extra, a["id"], 26), (first, "other", 1), (first, b["id"], 2)]:
                with self.assertRaises(sqlite3.IntegrityError):
                    db.execute("INSERT INTO batch_items VALUES(?,?,?)", values)
            with self.assertRaises(sqlite3.IntegrityError):
                db.execute("DELETE FROM batch_items WHERE item_id=?", (first,))
            self.assertEqual(db.execute("PRAGMA foreign_key_check").fetchall(), [])

    def test_rollback_and_retry(self):
        self.fill(24)
        key = self.item()
        with patch.object(batches, "encode_report", side_effect=RuntimeError("QR error")):
            with self.assertRaises(RuntimeError):
                self.sort(key)
        self.assertEqual(self.listing(), [])
        self.assertEqual(self.progress()["pending"], 24)
        self.assertTrue(self.sort(key))
        self.assertEqual(len(self.listing()), 1)

    def test_concurrent_confirmations(self):
        self.fill(24)
        keys = [self.item() for _ in range(4)] * 2
        gate = Barrier(len(keys))
        def confirm(key):
            gate.wait(timeout=10)
            return self.sort(key)
        with ThreadPoolExecutor(max_workers=len(keys)) as pool:
            self.assertEqual(sum(pool.map(confirm, keys)), 4)
        self.assertEqual(self.progress(), {"pending": 3, "completed": 1})
        self.assertEqual(len(self.listing()), 1)


if __name__ == "__main__":
    unittest.main()
