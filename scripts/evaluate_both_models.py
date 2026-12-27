from pathlib import Path
import csv
import statistics
import yaml
import torch
from ultralytics import YOLO

ROOT = Path(r"C:\EPR_MRF_AI")
OUTPUT = ROOT / "evaluation_reports"

MODELS = [
    {
        "name": "Dataset 1 - Generic Plastic",
        "model": ROOT / "datasets" / "dataset-1" / "experiments"
                 / "dataset1_yolo26n_full30" / "weights" / "best.pt",
        "data": ROOT / "datasets" / "dataset-1" / "training" / "data.yaml",
        "task": "detect",
        "evaluation_name": "dataset1_evaluation",
        "note": "Separate validation set: 14 images. Small sample."
    },
    {
        "name": "Dataset 2 - Six Plastic Classes",
        "model": ROOT / "datasets" / "Dataset-2" / "experiments"
                 / "dataset2_yolo26n_obb_50" / "weights" / "best.pt",
        "data": ROOT / "datasets" / "Dataset-2" / "unified-obb" / "data.yaml",
        "task": "obb",
        "evaluation_name": "dataset2_evaluation",
        "note": "Validation uses the same 1,827 images used for training."
    }
]

CONFIDENCE_THRESHOLD = 0.25
IMAGE_SIZE = 640


def get_validation_path(data_file):
    with open(data_file, "r", encoding="utf-8") as file:
        config = yaml.safe_load(file)

    dataset_root = Path(config.get("path", data_file.parent))

    if not dataset_root.is_absolute():
        dataset_root = data_file.parent / dataset_root

    val_path = Path(config["val"])

    if not val_path.is_absolute():
        val_path = dataset_root / val_path

    if not val_path.exists():
        raise FileNotFoundError(
            f"Validation path not found: {val_path}"
        )

    return val_path


def evaluate_one(item):
    print("\n" + "=" * 65)
    print("Evaluating:", item["name"])
    print("=" * 65)

    if not item["model"].exists():
        raise FileNotFoundError(item["model"])

    if not item["data"].exists():
        raise FileNotFoundError(item["data"])

    model = YOLO(str(item["model"]))
    val_path = get_validation_path(item["data"])

    print("Model:", item["model"])
    print("Validation images:", val_path)
    print("Task:", item["task"])

    print("\nRunning validation and generating confusion matrix...")

    metrics = model.val(
        data=str(item["data"]),
        imgsz=IMAGE_SIZE,
        batch=8,
        device=0,
        workers=0,
        plots=True,
        project=str(OUTPUT),
        name=item["evaluation_name"],
        exist_ok=True,
        verbose=True
    )

    precision = float(metrics.box.mp)
    recall = float(metrics.box.mr)
    map50 = float(metrics.box.map50)
    map5095 = float(metrics.box.map)

    print("\nCalculating detection confidence...")
    print("Confidence threshold:", CONFIDENCE_THRESHOLD)

    predictions = model.predict(
        source=str(val_path),
        imgsz=IMAGE_SIZE,
        conf=CONFIDENCE_THRESHOLD,
        device=0,
        workers=0,
        stream=True,
        verbose=False
    )

    confidence_scores = []

    for result in predictions:
        if result.obb is not None:
            scores = result.obb.conf
        elif result.boxes is not None:
            scores = result.boxes.conf
        else:
            continue

        if scores is not None and len(scores) > 0:
            confidence_scores.extend(
                scores.detach().cpu().tolist()
            )

    if confidence_scores:
        average_confidence = statistics.mean(confidence_scores)
        median_confidence = statistics.median(confidence_scores)
        detection_count = len(confidence_scores)
    else:
        average_confidence = 0.0
        median_confidence = 0.0
        detection_count = 0

    report_dir = OUTPUT / item["evaluation_name"]
    report_dir.mkdir(parents=True, exist_ok=True)

    report_file = report_dir / "evaluation_report.txt"

    report = [
        item["name"],
        "=" * 55,
        f"Model: {item['model']}",
        f"Validation data: {val_path}",
        f"Evaluation task: {item['task']}",
        "",
        f"Precision: {precision * 100:.2f}%",
        f"Recall: {recall * 100:.2f}%",
        f"mAP50: {map50 * 100:.2f}%",
        f"mAP50-95: {map5095 * 100:.2f}%",
        "",
        f"Confidence threshold: {CONFIDENCE_THRESHOLD * 100:.0f}%",
        f"Detections counted: {detection_count}",
        f"Average detection confidence: {average_confidence * 100:.2f}%",
        f"Median detection confidence: {median_confidence * 100:.2f}%",
        "",
        "Evaluation limitation:",
        item["note"],
        "",
        f"Confusion matrix and plots: {report_dir}"
    ]

    report_file.write_text(
        "\n".join(report),
        encoding="utf-8"
    )

    print("\n".join(report))
    print("\nSaved report:", report_file)

    return {
        "Model": item["name"],
        "Precision (%)": round(precision * 100, 2),
        "Recall (%)": round(recall * 100, 2),
        "mAP50 (%)": round(map50 * 100, 2),
        "mAP50-95 (%)": round(map5095 * 100, 2),
        "Average confidence (%)": round(average_confidence * 100, 2),
        "Median confidence (%)": round(median_confidence * 100, 2),
        "Detections counted": detection_count,
        "Validation limitation": item["note"]
    }


def main():
    print("=" * 65)
    print("EPR MRF - BOTH MODEL EVALUATION")
    print("=" * 65)

    if not torch.cuda.is_available():
        raise RuntimeError("CUDA GPU is not available.")

    print("GPU:", torch.cuda.get_device_name(0))
    print("PyTorch:", torch.__version__)

    OUTPUT.mkdir(parents=True, exist_ok=True)

    results = []

    for item in MODELS:
        results.append(evaluate_one(item))

    csv_file = OUTPUT / "combined_model_evaluation.csv"

    with open(csv_file, "w", newline="", encoding="utf-8-sig") as file:
        writer = csv.DictWriter(
            file,
            fieldnames=results[0].keys()
        )
        writer.writeheader()
        writer.writerows(results)

    print("\n" + "=" * 65)
    print("BOTH MODEL EVALUATIONS COMPLETED")
    print("=" * 65)
    print("Combined report:", csv_file)
    print("All reports:", OUTPUT)


if __name__ == "__main__":
    main()
