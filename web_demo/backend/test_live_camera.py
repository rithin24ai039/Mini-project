"""Real model integration tests. Only camera transport and the ledger path are substituted."""
import asyncio
import base64
import os
import unittest
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest.mock import patch

import cv2
import numpy as np
from fastapi.testclient import TestClient

if __package__:
    from . import inspection, live_camera
    from .check_tracking import IMAGES, NAMES
else:
    import inspection
    import live_camera
    from check_tracking import IMAGES, NAMES


class CameraTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        folder = TemporaryDirectory(dir=Path(__file__).parent)
        cls.addClassCleanup(folder.cleanup)
        ledger = inspection.Ledger(Path(folder.name) / "test.sqlite3", NAMES.values())
        with patch.object(inspection, "Ledger", return_value=ledger):
            if __package__:
                from . import main
            else:
                import main
        if main.ledger is not ledger:
            raise RuntimeError("Run camera tests in a separate Python process.")
        cls.api = main
        cls.client = TestClient(main.app)
        for path in sorted(IMAGES.glob("HDPE__*.jpg"))[:12]:
            frame = cv2.imread(str(path))
            if frame is not None and main.infer(frame)[0]:
                cls.image, cls.frame = path, frame
                break
        else:
            raise RuntimeError("No replay sample with a detection.")

    def tearDown(self):
        self.assertEqual(self.client.post("/camera/stop").status_code, 200)

    def start(self):
        result = self.client.post("/camera/start")
        self.assertEqual(result.status_code, 200, result.text)
        return result.json()["batch"]

    def await_frames(self, target):
        session = self.api.camera
        with session.changed:
            self.assertTrue(session.changed.wait_for(
                lambda: session.frames >= target or session.done.is_set(), timeout=30))
        status = self.client.get("/camera/status").json()
        self.assertTrue(status["running"], status)
        return status

    def upload(self):
        response = self.client.post("/predict", files={"file": ("sample.jpg", self.image.read_bytes(), "image/jpeg")})
        self.assertEqual(response.status_code, 200, response.text[:250])
        data = response.json()
        self.assertTrue(data["success"])
        self.assertTrue(base64.b64decode(data["annotated_image"]).startswith(b"\xff\xd8"))
        self.assertTrue(all("track_id" not in item for item in data["detections"]))

    def test_upload_validation(self):
        for data, mime, expected in [(b"", "image/jpeg", 400), (b"bad", "image/png", 400),
                                     (b"x", "text/plain", 400),
                                     (b"x" * (self.api.MAX_FILE_SIZE + 1), "image/jpeg", 413)]:
            response = self.client.post("/predict", files={"file": ("upload", data, mime)})
            self.assertEqual(response.status_code, expected)

    def test_camera_and_upload(self):
        original = live_camera.Session
        attempts = 0

        def replay(client, url):
            nonlocal attempts
            attempts += 1
            if attempts == 1:
                raise ValueError("Test transient snapshot failure")
            return self.frame.copy()

        with patch.object(self.api, "Session", side_effect=lambda url, fn: original(url, fn, replay)):
            first = self.start()
            self.assertEqual(first, self.start())
            status = self.await_frames(3)
            ids = {item["track_id"] for item in status["detections"]}
            self.assertTrue(ids, "No tracks on the real HDPE sample")
            self.assertGreaterEqual(status["prediction_count"], len(ids))
            self.assertTrue(status["best_three_frame_ids"])
            self.upload()
            later = self.await_frames(status["processed"] + 2)
            self.assertEqual(ids, {item["track_id"] for item in later["detections"]})
            rows = self.api.ledger.report(batch=first)["items"]
            self.assertEqual(len(rows), len(ids))
            self.assertTrue(all(row["verified"] is None for row in rows))
            asyncio.run(self.shared_stream())
            self.assertEqual(self.client.post("/camera/stop").status_code, 200)
            self.assertEqual(self.client.get("/camera/stream").status_code, 400)
            self.assertNotEqual(first, self.start())
            self.await_frames(2)

    async def shared_stream(self):
        session = self.api.camera
        a, b = session.stream(), session.stream()
        try:
            for stream in (a, b):
                part = await asyncio.wait_for(anext(stream), 5)
                jpeg = part.split(b"\r\n\r\n", 1)[1]
                self.assertIsNotNone(cv2.imdecode(np.frombuffer(jpeg, np.uint8), cv2.IMREAD_COLOR))
            self.assertEqual(session.status()["viewers"], 2)
        finally:
            await a.aclose()
            await b.aclose()
        self.assertEqual(session.status()["viewers"], 0)

    def test_camera_failure(self):
        def offline(client, url):
            raise ValueError("Test disconnected phone")

        session = live_camera.Session("unused", None, offline)
        with self.assertRaisesRegex(RuntimeError, "three times"):
            session.start()
        self.assertTrue(session.join())
        self.assertEqual(session.frames, 0)

    @unittest.skipUnless(os.getenv("EPR_TEST_PHONE") == "1", "Requires running IP Webcam")
    def test_phone(self):
        batches = set()
        persistent_pair = False
        for attempt in range(2):
            batches.add(self.start())
            status = self.await_frames(5)
            asyncio.run(self.shared_stream())
            for _ in range(100 if attempt == 0 else 10):
                if len(status["best_three_frame_ids"]) >= 2:
                    persistent_pair = True
                    break
                status = self.await_frames(status["processed"] + 1)
            persistent_pair |= len(status["best_three_frame_ids"]) >= 2
            print("Phone frames:", status["received"], "processed:", status["processed"],
                  "fps:", status["fps"], "peak YOLO boxes:", status["peak_predictions"],
                  "peak tracks:", status["peak_tracks"], "best IDs held for 3 frames:",
                  status["best_three_frame_ids"])
            self.assertEqual(self.client.post("/camera/stop").status_code, 200)
        self.assertEqual(len(batches), 2)
        self.upload()
        self.assertTrue(persistent_pair, "No two stable IDs. Keep two visible plastic items in view.")


if __name__ == "__main__":
    unittest.main(verbosity=2)
