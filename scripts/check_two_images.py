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
        print(f"\n{name}")
        print("Image size:", image.size)
        print("Image mode:", image.mode)

    print("Annotation:")
    print(label_path.read_text())
