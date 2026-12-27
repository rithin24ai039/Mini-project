"""One phone reader and one inference worker per inspection session."""
import asyncio
import logging
from threading import Condition, Event, Thread
from time import monotonic
from uuid import uuid4

import cv2
import numpy as np
import requests

log = logging.getLogger(__name__)


def new_tracker():
    # Prevent Ultralytics from installing packages during a camera request.
    try:
        import lap
    except ImportError as exc:
        raise RuntimeError("ByteTrack needs lap>=0.5.12. Run web_demo/start_live.ps1.") from exc
    from ultralytics.trackers.byte_tracker import BYTETracker
    from ultralytics.utils import YAML, IterableSimpleNamespace
    from ultralytics.utils.checks import check_yaml

    return BYTETracker(IterableSimpleNamespace(**YAML.load(check_yaml("bytetrack.yaml"))))


def track_items(tracker, boxes, items):
    """Match original OBB predictions by source index, including empty frames."""
    if boxes is None or len(boxes) != len(items):
        raise RuntimeError("Expected one oriented box per prediction.")
    visible = []
    for row in tracker.update(boxes.cpu().numpy()):
        if len(row) != 9 or not np.isfinite(row).all():
            raise RuntimeError("Unexpected ByteTrack OBB format.")
        index = int(row[-1])
        if not 0 <= index < len(items):
            raise RuntimeError("Invalid ByteTrack detection index.")
        item = items[index]
        item["number"] = item["track_id"] = int(row[5])
        visible.append(item)
    return visible


def snapshot(client, url):
    limit = 10 * 1024 * 1024
    deadline = monotonic() + 5
    with client.get(url, timeout=(2, 2), stream=True, allow_redirects=False,
                    headers={"Cache-Control": "no-cache"}) as response:
        if response.status_code != 200:
            raise ValueError(f"Camera returned HTTP {response.status_code}.")
        data = bytearray()
        for chunk in response.iter_content(32768):
            data.extend(chunk)
            if len(data) > limit or monotonic() > deadline:
                raise ValueError("Camera snapshot too large or too slow.")
    if not data.startswith(b"\xff\xd8"):
        raise ValueError("Expected a JPEG from /shot.jpg.")
    frame = cv2.imdecode(np.frombuffer(data, np.uint8), cv2.IMREAD_COLOR)
    if frame is None:
        raise ValueError("Unreadable camera JPEG.")
    return frame


class Session:
    def __init__(self, url, process, read=snapshot):
        self.batch = uuid4().hex
        self.url, self.process, self.read = url, process, read
        self.done = Event()
        self.changed = Condition()
        self.pending = None
        self.jpeg = None
        self.items = []
        self.frames = self.received = self.viewers = 0
        self.predictions = self.peak_predictions = self.peak_tracks = 0
        self.streaks = {}
        self.stable_ids = []
        self.error = self.warning = None
        self.first = self.last = self.idle_since = None
        self.workers = [Thread(target=fn, daemon=True, name=fn.__name__)
                        for fn in (self._capture, self._inspect)]

    def start(self):
        for worker in self.workers:
            worker.start()
        with self.changed:
            if not self.changed.wait_for(lambda: self.jpeg or self.done.is_set(), timeout=30):
                self.close("Timed out waiting for the first annotated frame.")
            if self.done.is_set():
                raise RuntimeError(self.error or "Camera stopped during startup.")

    def close(self, error=None):
        with self.changed:
            if not self.done.is_set():
                self.error = error
                self.done.set()
                self.changed.notify_all()

    def join(self, timeout=8):
        deadline = monotonic() + timeout
        for worker in self.workers:
            if worker.ident is not None:
                worker.join(max(0, deadline - monotonic()))
        return not any(worker.is_alive() for worker in self.workers)

    def _capture(self):
        failures = 0
        try:
            with requests.Session() as client:
                client.trust_env = False
                while not self.done.is_set():
                    started = monotonic()
                    with self.changed:
                        if self.idle_since and started - self.idle_since > 30:
                            self.close("No stream viewers for 30 seconds.")
                            return
                    try:
                        frame = self.read(client, self.url)
                    except (requests.RequestException, ValueError, cv2.error) as exc:
                        failures += 1
                        with self.changed:
                            self.warning = str(exc)
                        if failures >= 3:
                            self.close(f"Phone snapshot failed three times. {exc}")
                            return
                        self.done.wait(0.4 * failures)
                        continue
                    failures = 0
                    with self.changed:
                        self.warning = None
                        self.received += 1
                        self.pending = frame
                        self.changed.notify_all()
                    self.done.wait(max(0, 0.1 - (monotonic() - started)))
        except Exception as exc:
            log.exception("Camera acquisition failed")
            self.close(str(exc))

    def _inspect(self):
        seen = set()
        try:
            while True:
                with self.changed:
                    self.changed.wait_for(lambda: self.pending is not None or self.done.is_set())
                    if self.done.is_set():
                        return
                    frame, self.pending = self.pending, None
                image, items, predictions = self.process(frame, self.batch, seen)
                ok, encoded = cv2.imencode(".jpg", image, [cv2.IMWRITE_JPEG_QUALITY, 85])
                if not ok:
                    raise RuntimeError("Could not encode camera frame.")
                with self.changed:
                    if self.done.is_set():
                        return
                    self.jpeg, self.items = encoded.tobytes(), items
                    self.predictions = predictions
                    self.peak_predictions = max(self.peak_predictions, predictions)
                    self.peak_tracks = max(self.peak_tracks, len(items))
                    # Measure actual consecutive processed frames, independent of API polling.
                    self.streaks = {i["track_id"]: self.streaks.get(i["track_id"], 0) + 1
                                    for i in items}
                    stable = sorted(key for key, n in self.streaks.items() if n >= 3)
                    if len(stable) > len(self.stable_ids):
                        self.stable_ids = stable
                    self.frames += 1
                    self.last = monotonic()
                    if self.first is None:
                        self.first = self.idle_since = self.last
                    self.changed.notify_all()
        except Exception as exc:
            log.exception("Camera inspection failed")
            self.close(str(exc))

    def status(self):
        with self.changed:
            elapsed = self.last - self.first if self.frames > 1 else 0
            return dict(batch=self.batch, running=not self.done.is_set(),
                        received=self.received, processed=self.frames, viewers=self.viewers,
                        prediction_count=self.predictions, peak_predictions=self.peak_predictions,
                        peak_tracks=self.peak_tracks, best_three_frame_ids=self.stable_ids,
                        fps=round((self.frames - 1) / elapsed, 2) if elapsed else 0,
                        age_seconds=round(monotonic() - self.last, 2) if self.last else None,
                        error=self.error, warning=self.warning,
                        detections=[] if self.done.is_set() else self.items)

    async def stream(self):
        with self.changed:
            self.viewers += 1
            self.idle_since = None
        previous = 0
        try:
            while not self.done.is_set():
                with self.changed:
                    number, jpeg = self.frames, self.jpeg
                if number == previous:
                    await asyncio.sleep(0.03)
                    continue
                previous = number
                yield b"--frame\r\nContent-Type: image/jpeg\r\n\r\n" + jpeg + b"\r\n"
        finally:
            with self.changed:
                self.viewers -= 1
                if not self.viewers:
                    self.idle_since = monotonic()
