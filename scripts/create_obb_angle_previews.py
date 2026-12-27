from pathlib import Path
from PIL import Image, ImageDraw
import math

root = Path(r"C:\EPR_MRF_AI\datasets\Dataset-2")
output = root / "obb_angle_inspection"
output.mkdir(exist_ok=True)

samples = [
    ("PET", "PET033"),
    ("HDPE", "HDPE082"),
    ("PVC", "PVC134"),
    ("LDPE", "LDPE344"),
    ("PP", "PP306"),
    ("PS", "PS113"),
]

for folder, name in samples:

    image_path = root / folder / folder / "images" / f"{name}.jpg"
    label_path = root / folder / folder / "labels" / f"{name}.txt"

    if not image_path.exists() or not label_path.exists():
        print("Missing:", name)
        continue

    image = Image.open(image_path).convert("RGB")
    draw = ImageDraw.Draw(image)

    for line in label_path.read_text().splitlines():

        values = line.split()
        if len(values) != 9:
            continue

        coords = list(map(float, values[1:]))

        points = [
            (round(coords[i] * image.width),
             round(coords[i + 1] * image.height))
            for i in range(0, 8, 2)
        ]

        draw.line(points + [points[0]], fill="red", width=4)

        for x, y in points:
            draw.ellipse((x-5, y-5, x+5, y+5), fill="yellow")

    image.save(output / f"{name}_preview.jpg")
    print("Created:", output / f"{name}_preview.jpg")
