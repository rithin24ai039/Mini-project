"""Offline compatibility check using real Dataset 2 images. No inspection DB writes."""
import os
from pathlib import Path

os.environ["YOLO_AUTOINSTALL"] = "false"

import cv2
import numpy as np
import torch
from ultralytics import YOLO, __version__

ROOT = Path(__file__).resolve().parents[2] / "datasets" / "Dataset-2"
WEIGHTS = ROOT / "experiments/dataset2_yolo26n_obb_50/weights/best.pt"
IMAGES = ROOT / "unified-obb/images/train"
NAMES = dict(enumerate(("PET", "HDPE", "PVC", "LDPE", "PP", "PS")))


def main():
    device = 0 if torch.cuda.is_available() else "cpu"
    model = YOLO(str(WEIGHTS))
    print("Ultralytics", __version__, "device", device, model.task, model.names)
    if model.task != "obb" or model.names != NAMES:
        raise RuntimeError("Unexpected model task or class order.")
    try:
        import lap
    except ImportError as exc:
        raise SystemExit("ByteTrack requires lap>=0.5.12 in the project venv.") from exc
    print("lap", lap.__version__)
    from ultralytics.trackers.byte_tracker import BYTETracker
    from ultralytics.utils import YAML, IterableSimpleNamespace
    from ultralytics.utils.checks import check_yaml

    config = IterableSimpleNamespace(**YAML.load(check_yaml("bytetrack.yaml")))

    def predict(frame):
        result = model.predict(frame, imgsz=640, conf=0.25, device=device, verbose=False)[0]
        if result.obb is None:
            raise RuntimeError("No OBB result container.")
        return result.obb.cpu().numpy()

    samples = []
    for category, name in NAMES.items():
        for path in sorted(IMAGES.glob(name + "__*"))[:12]:
            frame = cv2.imread(str(path))
            if frame is None:
                continue
            boxes = predict(frame)
            tracks = BYTETracker(config).update(boxes)
            if any(int(row[7]) == category for row in tracks):
                print(name, path.name, "OBB track IDs", tracks[:, 5].astype(int).tolist())
                samples.append(cv2.resize(frame, (480, 480)))
                break
        else:
            raise RuntimeError(f"No matching tracked prediction in first 12 {name} samples.")

    # Controlled motion of real photographs, not a camera or accuracy benchmark.
    for left, right in zip(samples, samples[1:]):
        pair = np.hstack((left, right))
        tracker = BYTETracker(config)
        common = None
        for step in range(5):
            frame = cv2.warpAffine(pair, np.float32([[1, 0, step * 4], [0, 1, 0]]), (960, 480))
            boxes = predict(frame)
            if step == 3:
                tracker.update(boxes[:0])  # one missed observation
            tracks = tracker.update(boxes)
            current = set()
            for row in tracks:
                if len(row) != 9 or int(row[-1]) not in range(len(boxes)):
                    raise RuntimeError("Unexpected ByteTrack OBB output.")
                current.add((int(row[5]), int(row[0] >= 480)))
            common = current if common is None else common & current
        if {side for _, side in common} == {0, 1} and len({id_ for id_, _ in common}) >= 2:
            print("PASS: six classes and persistent IDs on both halves after a missed frame", sorted(common))
            return
    raise RuntimeError("Could not verify simultaneous persistent IDs on the paired photos.")


if __name__ == "__main__":
    main()
