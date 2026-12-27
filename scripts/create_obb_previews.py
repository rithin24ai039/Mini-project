from pathlib import Path
from PIL import Image, ImageDraw

root = Path(r"C:\EPR_MRF_AI\datasets\Dataset-2")
output = root / "obb_angle_inspection"
output.mkdir(parents=True, exist_ok=True)

samples = [
    ("PET", "PET033"),
    ("HDPE", "HDPE082"),
    ("PVC", "PVC134"),
    ("LDPE", "LDPE344"),
    ("PP", "PP306"),
    ("PS", "PS113"),
]

for folder, name in samples:

    image_dir = root / folder / folder / "images"
    label_path = root / folder / folder / "labels" / f"{name}.txt"

    matches = list(image_dir.glob(name + ".*"))

    if not matches or not label_path.exists():
        print("MISSING:", name)
        continue

    image = Image.open(matches[0]).convert("RGB")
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

    save_path = output / f"{name}_preview.jpg"
    image.save(save_path)

    print("CREATED:", save_path)

print("\nFinished generating previews.")
