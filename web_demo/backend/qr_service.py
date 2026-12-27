"""Encode only the configured report URL. Never trust the incoming Host header."""
import os
from urllib.parse import urlsplit

import cv2


def base_url():
    value = os.getenv("EPR_BASE_URL", "http://127.0.0.1:8000").strip().rstrip("/")
    url = urlsplit(value)
    if (url.scheme not in ("http", "https") or not url.hostname or url.username is not None
            or url.password is not None or url.path or url.query or url.fragment
            or not value.isascii() or len(value) > 160 or any(c.isspace() for c in value)):
        raise ValueError("EPR_BASE_URL must be an HTTP(S) origin without a path or credentials.")
    if url.port == 0:
        raise ValueError("Invalid report port.")
    return value


def encode_report(batch_id):
    url = f"{base_url()}/batches/{batch_id}"
    matrix = cv2.QRCodeEncoder.create().encode(url)
    bordered = cv2.copyMakeBorder(matrix, 4, 4, 4, 4, cv2.BORDER_CONSTANT, value=255)
    image = cv2.resize(bordered, None, fx=10, fy=10, interpolation=cv2.INTER_NEAREST)
    ok, png = cv2.imencode(".png", image)
    if not ok:
        raise RuntimeError("Could not encode the batch label.")
    return url, png.tobytes()
