from pathlib import Path
import math

root = Path(r"C:\EPR_MRF_AI\datasets\Dataset-2")
classes = ["PET", "HDPE", "PVC", "LDPE", "PP", "PS"]

for folder in classes:

    label_dir = root / folder / folder / "labels"
    deviations = []

    for file in label_dir.glob("*.txt"):
        for line in file.read_text().splitlines():

            values = line.split()
            if len(values) != 9:
                continue

            coords = list(map(float, values[1:]))
            points = [
                (coords[i], coords[i + 1])
                for i in range(0, 8, 2)
            ]

            vectors = [
                (
                    points[(i + 1) % 4][0] - points[i][0],
                    points[(i + 1) % 4][1] - points[i][1]
                )
                for i in range(4)
            ]

            lengths = [math.hypot(*v) for v in vectors]

            if min(lengths) < 1e-9:
                continue

            errors = []

            for i in range(4):
                a = vectors[i]
                b = vectors[(i + 1) % 4]

                cosine = (
                    (a[0] * b[0] + a[1] * b[1]) /
                    (lengths[i] * lengths[(i + 1) % 4])
                )

                cosine = max(-1, min(1, cosine))
                angle = math.degrees(math.acos(cosine))
                errors.append(abs(90 - angle))

            deviations.append(max(errors))

    print(f"\n========== {folder} ==========")
    print("Total:", len(deviations))
    print("0–2 degrees:", sum(x <= 2 for x in deviations))
    print("Above 2–5 degrees:", sum(2 < x <= 5 for x in deviations))
    print("Above 5–10 degrees:", sum(5 < x <= 10 for x in deviations))
    print("Above 10 degrees:", sum(x > 10 for x in deviations))
