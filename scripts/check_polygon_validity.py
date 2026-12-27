from pathlib import Path
import math

root = Path(r"C:\EPR_MRF_AI\datasets\Dataset-2")
classes = ["PET", "HDPE", "PVC", "LDPE", "PP", "PS"]

def cross(a, b, c):
    return ((b[0] - a[0]) * (c[1] - a[1])
            - (b[1] - a[1]) * (c[0] - a[0]))

def polygon_area(points):
    total = 0
    for i in range(4):
        x1, y1 = points[i]
        x2, y2 = points[(i + 1) % 4]
        total += x1 * y2 - x2 * y1
    return abs(total) / 2

for folder in classes:
    label_dir = root / folder / folder / "labels"

    total = 0
    convex = 0
    concave = 0
    self_crossing = 0
    zero_area = 0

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

            total += 1

            # Check whether opposite edges intersect
            c1 = cross(points[0], points[1], points[2])
            c2 = cross(points[0], points[1], points[3])
            c3 = cross(points[2], points[3], points[0])
            c4 = cross(points[2], points[3], points[1])

            crosses = (
                c1 * c2 < 0 and c3 * c4 < 0
            )

            if crosses:
                self_crossing += 1
                continue

            area = polygon_area(points)

            if area < 1e-9:
                zero_area += 1
                continue

            turns = [
                cross(points[i], points[(i + 1) % 4],
                      points[(i + 2) % 4])
                for i in range(4)
            ]

            positive = all(v > 1e-9 for v in turns)
            negative = all(v < -1e-9 for v in turns)

            if positive or negative:
                convex += 1
            else:
                concave += 1

    print(f"\n========== {folder} ==========")
    print("Total:", total)
    print("Convex polygons:", convex)
    print("Concave polygons:", concave)
    print("Self-crossing:", self_crossing)
    print("Zero-area:", zero_area)
