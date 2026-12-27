from pathlib import Path
from PIL import Image, ImageOps

root = Path(r"C:\EPR_MRF_AI\datasets\Dataset-2")

samples = [
    ("PET", "PET215"),
    ("HDPE", "HDPE263"),
]

for folder, name in samples:

    path = root / folder / folder / "images" / f"{name}.jpg"

    with Image.open(path) as image:

        print(f"\n========== {name} ==========")
        print("Original dimensions:", image.size)
        print("EXIF orientation:", image.getexif().get(274, "Not present"))

        corrected = ImageOps.exif_transpose(image)

        print("After EXIF correction:", corrected.size)
