from pathlib import Path
from PIL import Image, ImageDraw

root = Path(r"C:\EPR_MRF_AI\datasets\Dataset-2")

samples = [
    ("PET", "PET215"),
    ("HDPE", "HDPE263"),
    ("PVC", "PVC094"),
    ("LDPE", "LDPE101"),
    ("PP", "PP246"),
    ("PS", "PS455"),
]

output = root / "inspection_previews"
output.mkdir(exist_ok=True)

for folder, name in samples:

    image_path = root / folder / folder / "images" / f"{name}.jpg"
    label_path = root / folder / folder / "labels" / f"{name}.txt"

    if not image_path.exists() or not label_path.exists():
        print(f"Missing image or label: {name}")
        continue

    image = Image.open(image_path).convert("RGB")
    width, height = image.size

    draw = ImageDraw.Draw(image)

    lines = label_path.read_text().strip().splitlines()

    for line in lines:

        values = line.split()

        class_id = values[0]
        coordinates = [float(v) for v in values[1:]]

        points = []

        for i in range(0, len(coordinates), 2):
            x = coordinates[i] * width
            y = coordinates[i + 1] * height
            points.append((x, y))

        if len(points) >= 2:
            draw.line(
                points + [points[0]],
                fill="red",
                width=max(3, width // 400)
            )

        radius = max(5, width // 150)

        for index, (x, y) in enumerate(points):

            if 0 <= x < width and 0 <= y < height:

                draw.ellipse(
                    (x-radius, y-radius, x+radius, y+radius),
                    fill="yellow",
                    outline="red",
                    width=2
                )

                draw.text(
                    (x + radius, y + radius),
                    str(index + 1),
                    fill="yellow",
                    stroke_width=2,
                    stroke_fill="black"
                )

    draw.rectangle(
        (0, 0, min(width, 500), 35),
        fill="black"
    )

    draw.text(
        (10, 10),
        f"{name} | Class ID: {class_id} | {width}x{height}",
        fill="white"
    )

    output_path = output / f"{name}_preview.jpg"
    image.save(output_path, quality=95)

    print(f"Saved: {output_path}")

print("\nAll previews generated.")
