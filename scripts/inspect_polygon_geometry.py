from pathlib import Path
from PIL import Image

root = Path(r"C:\EPR_MRF_AI\datasets\Dataset-2")

samples = [
    ("PET", "PET215"),
    ("HDPE", "HDPE263"),
]

for folder, name in samples:

    image_path = root / folder / folder / "images" / f"{name}.jpg"
    label_path = root / folder / folder / "labels" / f"{name}.txt"

    with Image.open(image_path) as image:
        width, height = image.size

    values = label_path.read_text().strip().split()
    class_id = values[0]
    coords = [float(v) for v in values[1:]]

    points = []

    for i in range(0, len(coords), 2):
        x = coords[i] * width
        y = coords[i + 1] * height
        points.append((x, y))

    print(f"\n========== {name} ==========")
    print("Class ID:", class_id)
    print("Image dimensions:", width, "x", height)

    for i, (x, y) in enumerate(points, start=1):
        print(
            f"Point {i}: ({x:.2f}, {y:.2f})",
            "| Inside image:",
            0 <= x <= width and 0 <= y <= height
        )

    xs = [p[0] for p in points]
    ys = [p[1] for p in points]

    print("Polygon bounding box:")
    print(
        f"Left={min(xs):.2f}, Top={min(ys):.2f}, "
        f"Right={max(xs):.2f}, Bottom={max(ys):.2f}"
    )

    print("Bounding box width:", round(max(xs) - min(xs), 2))
    print("Bounding box height:", round(max(ys) - min(ys), 2))
