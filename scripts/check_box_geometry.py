from pathlib import Path
import math

root = Path(r"C:\EPR_MRF_AI\datasets\Dataset-2")
classes = ["PET", "HDPE", "PVC", "LDPE", "PP", "PS"]

for folder in classes:

    label_dir = root / folder / folder / "labels"

    total = 0
    rectangles = 0
    parallelograms = 0
    irregular = 0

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

            def length(v):
                return math.hypot(v[0], v[1])

            def dot(a, b):
                return a[0] * b[0] + a[1] * b[1]

            def cross(a, b):
                return a[0] * b[1] - a[1] * b[0]

            lengths = [length(v) for v in vectors]

            if min(lengths) < 1e-9:
                irregular += 1
                total += 1
                continue

            parallel_error = max(
                abs(cross(vectors[0], vectors[2])) /
                (lengths[0] * lengths[2]),
                abs(cross(vectors[1], vectors[3])) /
                (lengths[1] * lengths[3])
            )

            perpendicular_error = max(
                abs(dot(vectors[i], vectors[(i + 1) % 4])) /
                (lengths[i] * lengths[(i + 1) % 4])
                for i in range(4)
            )

            total += 1

            if parallel_error < 0.02 and perpendicular_error < 0.02:
                rectangles += 1
            elif parallel_error < 0.02:
                parallelograms += 1
            else:
                irregular += 1

    print(f"\n========== {folder} ==========")
    print("Total:", total)
    print("Rectangle-like:", rectangles)
    print("Parallelogram-like:", parallelograms)
    print("Irregular:", irregular)
