import base64
import os
from contextlib import asynccontextmanager
from starlette.concurrency import run_in_threadpool
from threading import Lock
from uuid import uuid4
from fastapi import Query, Response
from pydantic import BaseModel

if __package__:
    from . import batch_api, dashboard
    from .inspection import Ledger
    from .live_camera import Session, new_tracker, track_items
else:
    import batch_api
    import dashboard
    from inspection import Ledger
    from live_camera import Session, new_tracker, track_items
from pathlib import Path
from fastapi.responses import StreamingResponse
import cv2
import numpy as np
import torch
from ultralytics import YOLO
from fastapi import FastAPI, File, HTTPException, UploadFile
from fastapi.staticfiles import StaticFiles
from fastapi.middleware.cors import CORSMiddleware


# --------------------------------------------------
# CONFIGURATION
# --------------------------------------------------

MODEL_PATH = Path(os.getenv("MODEL_PATH", "/tmp/epr-model/best.pt"))

def ensure_model():
    if MODEL_PATH.is_file():
        return
    import requests
    base = os.getenv("SUPABASE_URL", "").rstrip("/")
    key = os.getenv("SUPABASE_SERVICE_ROLE_KEY", "")
    bucket = os.getenv("MODEL_BUCKET", "models")
    object_path = os.getenv("MODEL_OBJECT", "best.pt")
    if not base or not key:
        raise RuntimeError("Configure SUPABASE_URL and SUPABASE_SERVICE_ROLE_KEY on Render.")
    MODEL_PATH.parent.mkdir(parents=True, exist_ok=True)
    response = requests.get(
        f"{base}/storage/v1/object/{bucket}/{object_path}",
        headers={"Authorization": f"Bearer {key}", "apikey": key},
        timeout=120,
    )
    response.raise_for_status()
    MODEL_PATH.write_bytes(response.content)


CONFIDENCE_THRESHOLD = 0.25
REVIEW_THRESHOLD = 0.50
MAX_FILE_SIZE = 10 * 1024 * 1024  # 10 MB
CAMERA_URL = os.getenv("EPR_CAMERA_URL", "")

camera = None
# --------------------------------------------------
# APPLICATION
# --------------------------------------------------

@asynccontextmanager
async def lifespan(app):
    try:
        async with batch_api.phone_server(ledger):
            yield
    finally:
        if camera is not None:
            camera.close()
            await run_in_threadpool(camera.join)


app = FastAPI(
    lifespan=lifespan,
    title="EPR MRF AI Inspection",
    description="AI-assisted plastic detection demonstration",
    version="1.0"
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_methods=["*"],
    allow_headers=["*"],
)

# --------------------------------------------------
# LOAD MODEL
# --------------------------------------------------

ensure_model()

DEVICE = 0 if torch.cuda.is_available() else "cpu"

print("Loading YOLO26n-OBB model...")
print(f"Selected device: {'CUDA GPU 0' if DEVICE == 0 else 'CPU'}")

model = YOLO(str(MODEL_PATH))

print("Model loaded successfully!")
print("Available classes:", model.names)


# --------------------------------------------------
# HOME / HEALTH CHECK
# --------------------------------------------------

ledger = Ledger(None, model.names.values())
batch_api.install(app, ledger)
model_lock = Lock()
camera_lock = Lock()
start_lock = Lock()


def infer(image, tracker=None):
    # Run YOLO inference
    with model_lock:
        results = model.predict(
            source=image, conf=CONFIDENCE_THRESHOLD, device=DEVICE, imgsz=640, verbose=False
        )

    result = results[0]
    detections = []

    # Extract oriented bounding boxes
    if result.obb is not None and len(result.obb) > 0:

        polygons = result.obb.xyxyxyxy.cpu().numpy()
        class_ids = result.obb.cls.cpu().numpy().astype(int)
        confidences = result.obb.conf.cpu().numpy()

        for polygon, class_id, confidence in zip(
            polygons, class_ids, confidences
        ):

            category = result.names[int(class_id)]
            confidence = float(confidence)

            detections.append({
                "category": category,
                "confidence": round(confidence * 100, 2),
                "review_required": confidence < REVIEW_THRESHOLD,
                "bounding_polygon": [
                    [round(float(x), 2), round(float(y), 2)]
                    for x, y in polygon
                ]
            })

    if tracker is not None:
        tracks = track_items(tracker, result.obb, detections)
        return tracks, result.plot(), len(detections)
    # Generate annotated image
    return detections, result.plot()


def label_objects(image, items):
    for item in items:
        x, y = np.mean(item["bounding_polygon"], axis=0).astype(int)
        label = f"#{item['number']}"
        if "track_id" in item and item["review_required"]:
            label += " REVIEW"
        for color, width in [((0, 0, 0), 5), ((255, 255, 255), 2)]:
            cv2.putText(image, label, (int(x), int(y)), cv2.FONT_HERSHEY_SIMPLEX,
                        0.7, color, width, cv2.LINE_AA)


def save_objects(source, batch, image, items):
    if not items:
        return
    records = []
    for item in items:
        points = np.array(item["bounding_polygon"], dtype=np.int32)
        x, y, w, h = cv2.boundingRect(points)
        left, top = max(0, x-8), max(0, y-8)
        crop = image[top:y+h+8, left:x+w+8].copy()
        cv2.polylines(crop, [points - np.array([left, top], dtype=np.int32)],
                      True, (0, 220, 255), 2)
        scale = min(1, 240 / max(crop.shape[:2]))
        crop = cv2.resize(crop, (max(1, round(crop.shape[1]*scale)),
                                 max(1, round(crop.shape[0]*scale))))
        ok, jpeg = cv2.imencode(".jpg", crop)
        if not ok:
            raise RuntimeError("Could not save inspection thumbnail.")
        records.append((item, jpeg.tobytes()))
    ledger.record(source, batch, records)


class Decision(BaseModel):
    action: str
    operator: str
    category: str | None = None
    bin_id: str | None = None


@app.get("/inspections")
def inspections(offset: int = Query(0, ge=0), batch: str | None = None):
    return ledger.report(offset, batch)


@app.get("/dashboard/snapshot")
def dashboard_snapshot(response: Response):
    response.headers["Cache-Control"] = "no-store"
    return dashboard.snapshot(ledger, CONFIDENCE_THRESHOLD, REVIEW_THRESHOLD)


@app.get("/inspections/{item_id}/thumbnail")
def thumbnail(item_id: str):
    data = ledger.thumbnail(item_id)
    if data is None:
        raise HTTPException(404, "Unknown item.")
    return Response(data, media_type="image/jpeg")


@app.post("/inspections/{item_id}")
def decide(item_id: str, decision: Decision):
    try:
        changed = ledger.decide(item_id, decision.action, decision.operator, decision.category, decision.bin_id)
    except ValueError as error:
        raise HTTPException(400, str(error)) from error
    if not changed:
        raise HTTPException(409, "Item unavailable or already processed. Refresh the list.")
    return {"success": True}


@app.get("/health")
def health():
    try:
        with ledger.connect() as db:
            db.execute("SELECT 1")
        return {"status": "ok", "database": "connected", "model": "loaded"}
    except Exception as error:
        raise HTTPException(503, f"Health check failed: {error}") from error


@app.get("/")
def home():
    return {
        "message": "EPR MRF AI Inspection API is running",
        "model": "YOLO26n-OBB",
        "device": "GPU" if DEVICE == 0 else "CPU",
        "classes": model.names
    }


# --------------------------------------------------
# IMAGE DETECTION
# --------------------------------------------------

@app.post("/predict")
def predict(file: UploadFile = File(...)):

    allowed_types = {"image/jpeg", "image/png", "image/webp"}

    if file.content_type not in allowed_types:
        raise HTTPException(
            status_code=400,
            detail="Please upload a JPG, PNG or WEBP image."
        )

    contents = file.file.read(MAX_FILE_SIZE + 1)

    if not contents:
        raise HTTPException(status_code=400, detail="Uploaded file is empty.")

    if len(contents) > MAX_FILE_SIZE:
        raise HTTPException(
            status_code=413,
            detail="Image is too large. Maximum allowed size is 10 MB."
        )

    # Decode uploaded image
    image_array = np.frombuffer(contents, np.uint8)
    image = cv2.imdecode(image_array, cv2.IMREAD_COLOR)

    if image is None:
        raise HTTPException(
            status_code=400,
            detail="Could not read the uploaded image."
        )

    try:
        detections, annotated_image = infer(image)
        batch = uuid4().hex
        for number, item in enumerate(detections, 1):
            item["number"] = number
        label_objects(annotated_image, detections)

        success, encoded_image = cv2.imencode(
            ".jpg", annotated_image
        )

        if not success:
            raise RuntimeError("Could not encode annotated image.")

        image_base64 = base64.b64encode(
            encoded_image.tobytes()
        ).decode("utf-8")

        save_objects("upload", batch, image, detections)
        return {
            "success": True,
            "batch": batch,
            "model": "YOLO26n-OBB",
            "device": "GPU" if DEVICE == 0 else "CPU",
            "image_width": int(image.shape[1]),
            "image_height": int(image.shape[0]),
            "total_detections": len(detections),
            "detections": detections,
            "annotated_image": image_base64,
            "disclaimer": (
                "Predictions are visual estimates, not chemical "
                "verification of plastic material."
            )
        }

    except HTTPException:
        raise

    except Exception as error:
        raise HTTPException(
            status_code=500,
            detail=f"Detection failed: {str(error)}"
        )


app.mount('/app', StaticFiles(directory=str(Path(__file__).resolve().parents[1] / "frontend"), html=True), name='frontend')
# --------------------------------------------------
# LIVE CAMERA
# --------------------------------------------------

def camera_processor():
    if model.task != "obb" or model.names != dict(enumerate(("PET", "HDPE", "PVC", "LDPE", "PP", "PS"))):
        raise RuntimeError("Unexpected plastic model task or category order.")
    tracker = new_tracker()

    def process(frame, batch, seen):
        items, annotated, prediction_count = infer(frame, tracker)
        fresh = [item for item in items if item["track_id"] not in seen]
        save_objects("camera", batch, frame, fresh)
        seen.update(item["track_id"] for item in fresh)
        label_objects(annotated, items)
        return annotated, items, prediction_count

    return process


@app.post("/camera/start")
def start_camera():
    global camera
    # Serialize starts, but allow Stop while waiting for the first frame.
    if not CAMERA_URL:
        raise HTTPException(503, "Hosted phone camera URL is not configured. Use browser camera upload or configure a reachable camera endpoint.")
    with start_lock:
        with camera_lock:
            if camera and not camera.done.is_set():
                return dict(success=True, batch=camera.batch, message="Camera is already running.")
            if camera and not camera.join(timeout=0):
                raise HTTPException(409, "Previous camera session is still stopping. Retry shortly.")
            try:
                session = Session(CAMERA_URL, camera_processor())
            except Exception as exc:
                raise HTTPException(503, f"ByteTrack unavailable. {exc}") from exc
            camera = session
        try:
            session.start()
        except RuntimeError as exc:
            session.close(str(exc))
            session.join()
            raise HTTPException(503, str(exc)) from exc
        return dict(success=True, batch=session.batch, message="Phone camera connected. ByteTrack active.")


@app.get("/camera/status")
def camera_status():
    with camera_lock:
        return camera.status() if camera else dict(running=False, batch=None, detections=[])


@app.get("/camera/stream")
def camera_stream():
    with camera_lock:
        session = camera
        if not session or session.done.is_set() or not session.frames:
            raise HTTPException(400, "Start the camera first.")
    return StreamingResponse(session.stream(), media_type="multipart/x-mixed-replace; boundary=frame",
                             headers={"Cache-Control": "no-store"})


@app.post("/camera/stop")
def stop_camera():
    with camera_lock:
        session = camera
        if session:
            session.close()
    if session and not session.join():
        raise HTTPException(503, "Camera is stopping. Retry Stop shortly.")
    return dict(success=True, message="Phone camera stopped.")
