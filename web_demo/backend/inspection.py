"""Single-station inspection history and short-lived camera tracks."""
import json
import sqlite3
from contextlib import closing, contextmanager
from datetime import datetime, timezone
from pathlib import Path
from uuid import uuid4


if __package__:
    from . import batches
else:
    import batches


def now():
    return datetime.now(timezone.utc).isoformat()


class Ledger:
    def __init__(self, path, categories):
        self.path = Path(path)
        self.categories = tuple(categories)
        with self.connect() as db:
            db.execute("""CREATE TABLE IF NOT EXISTS items (
                id TEXT PRIMARY KEY, source TEXT NOT NULL, batch TEXT NOT NULL,
                number INTEGER NOT NULL, category TEXT NOT NULL, confidence REAL NOT NULL,
                polygon TEXT NOT NULL, captured TEXT NOT NULL, thumbnail BLOB NOT NULL,
                verified TEXT, reviewer TEXT, reviewed TEXT, sorter TEXT, segregated TEXT,
                UNIQUE(batch, number), CHECK(segregated IS NULL OR verified IS NOT NULL)
            )""")
            batches.initialize(db, self.categories)

    @contextmanager
    def connect(self):
        with closing(sqlite3.connect(self.path, timeout=10)) as db, db:
            db.row_factory = sqlite3.Row
            db.execute("PRAGMA foreign_keys=ON")
            yield db

    def record(self, source, batch, items):
        with self.connect() as db:
            for item, thumbnail in items:
                item["id"] = uuid4().hex
                db.execute("""INSERT INTO items
                    (id, source, batch, number, category, confidence, polygon, captured, thumbnail)
                    VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)""",
                    (item["id"], source, batch, item["number"], item["category"],
                     item["confidence"], json.dumps(item["bounding_polygon"]), now(), thumbnail))

    def decide(self, item_id, action, operator, category=None, bin_id=None):
        operator = operator.strip()
        if not operator or len(operator) > 80:
            raise ValueError("Enter an operator name or ID (1–80 characters).")
        if action in ("verify", "correct"):
            if category not in self.categories:
                raise ValueError("Choose a valid category.")
        elif action not in ("reject", "segregate") or (action == "reject" and category is not None):
            raise ValueError("Invalid decision.")
        bin_id = (bin_id or "").strip()
        if len(bin_id) > 80:
            raise ValueError("Bin ID is too long.")
        with self.connect() as db:
            db.execute("BEGIN IMMEDIATE")
            row = db.execute("SELECT * FROM items WHERE id=?", (item_id,)).fetchone()
            if row is None:
                return False
            if action == "segregate":
                if category is not None and category != row["verified"]:
                    return False
                result = db.execute("""UPDATE items SET sorter=?, segregated=?
                    WHERE id=? AND verified IS NOT NULL AND segregated IS NULL""",
                    (operator, now(), item_id))
                if result.rowcount:
                    if bin_id:
                        db.execute("INSERT INTO item_bins VALUES(?,?)", (item_id, bin_id))
                    batches.event(db, "SEGREGATED", operator, item=item_id,
                                  category=row["verified"], bin_id=bin_id or None)
                    batches.assemble(db, row["verified"])
                return result.rowcount == 1
            elif action == "correct":
                result = db.execute("""UPDATE items SET verified=?, reviewer=?, reviewed=?
                    WHERE id=? AND verified IS NOT NULL AND verified<>? AND segregated IS NULL""",
                    (category, operator, now(), item_id, category))
            else:
                result = db.execute("""UPDATE items SET verified=?, reviewer=?, reviewed=?
                    WHERE id=? AND reviewed IS NULL""", (category, operator, now(), item_id))
            if result.rowcount:
                kind = "REJECTED" if action == "reject" else (
                    "CORRECTED" if action == "correct" or category != row["category"] else "VERIFIED")
                batches.event(db, kind, operator, item=item_id, prediction=row["category"],
                              previous=row["verified"], category=category, prior_reviewer=row["reviewer"],
                              prior_reviewed=row["reviewed"])
            return result.rowcount == 1

    def thumbnail(self, item_id):
        with self.connect() as db:
            row = db.execute("SELECT thumbnail FROM items WHERE id=?", (item_id,)).fetchone()
            return row[0] if row else None

    def report(self, offset=0, batch=None):
        with self.connect() as db:
            db.execute("BEGIN")
            counts = {name: dict(verified=0, segregated=0) for name in self.categories}
            for name, total, sorted_count in db.execute("""SELECT verified, COUNT(*),
                    COUNT(segregated) FROM items WHERE verified IS NOT NULL GROUP BY verified"""):
                counts[name] = dict(verified=total, segregated=sorted_count)
            rows = db.execute("""SELECT id, source, batch, number, category, confidence,
                captured, verified, reviewer, reviewed, sorter, segregated,
                (SELECT bin_id FROM item_bins WHERE item_id=items.id) AS bin_id,
                (SELECT batch_id FROM batch_items WHERE item_id=items.id) AS production_batch FROM items
                WHERE (? IS NULL OR batch=?) ORDER BY rowid DESC LIMIT 21 OFFSET ?""",
                (batch, batch, offset)).fetchall()
            return dict(counts=counts, items=[dict(row) for row in rows[:20]], more=len(rows)>20)


class Tracker:
    """Match nearby overlapping boxes one-to-one, tolerating brief missed frames."""
    def __init__(self):
        self.batch = uuid4().hex
        self.active = {}
        self.serial = 0

    def update(self, items):
        boxes = []
        for item in items:
            x, y = zip(*item["bounding_polygon"])
            boxes.append((min(x), min(y), max(x), max(y)))
        pairs = []
        for key, (old, missed) in self.active.items():
            a, b, c, d = old
            for i, (l, t, r, bottom) in enumerate(boxes):
                overlap = max(0, min(c, r)-max(a, l)) * max(0, min(d, bottom)-max(b, t))
                union = (c-a)*(d-b) + (r-l)*(bottom-t) - overlap
                if union > 0 and overlap / union >= 0.25:
                    pairs.append((overlap / union - missed * 0.03, key, i))
        matches, used = {}, set()
        for _, key, i in sorted(pairs, reverse=True):
            if key not in used and i not in matches:
                matches[i] = key
                used.add(key)
        self.active = {k: (box, missed+1) for k, (box, missed) in self.active.items()
                       if missed < 4 and k not in used}
        new = []
        for i, item in enumerate(items):
            if i not in matches:
                self.serial += 1
                matches[i] = self.serial
                new.append(item)
            item["number"] = matches[i]
            self.active[matches[i]] = (boxes[i], 0)
        return new
