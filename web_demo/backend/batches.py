"""SQLite production batches. All writes share the ledger's transaction."""
import json
import secrets
from datetime import datetime, timezone, timedelta
from decimal import Decimal, InvalidOperation
from pathlib import Path

if __package__:
    from .qr_service import encode_report, base_url
else:
    from qr_service import encode_report, base_url

IST = timezone(timedelta(hours=5, minutes=30))
NEXT = {"CREATED": "WEIGHED", "WEIGHED": "STORED", "STORED": "SEALED", "SEALED": "DISPATCHED"}


def now():
    return datetime.now(timezone.utc).isoformat()


def event(db, kind, operator, batch=None, item=None, **details):
    db.execute("""INSERT INTO batch_events(batch_id,item_id,at,operator,kind,details)
        VALUES(?,?,?,?,?,?)""", (batch, item, now(), operator, kind, json.dumps(details)))


def initialize(db, categories):
    # executescript starts BEGIN IMMEDIATE. The caller commits only after backfill.
    db.executescript(Path(__file__).with_suffix(".sql").read_text(encoding="utf-8-sig"))
    for category in categories:
        assemble(db, category)


def assemble(db, category):
    while True:
        rows = db.execute("""SELECT id,sorter FROM pending_items WHERE verified=?
            ORDER BY segregated,id LIMIT 25""", (category,)).fetchall()
        if len(rows) < 25:
            return
        created = now()
        day = datetime.fromisoformat(created).astimezone(IST).strftime("%Y%m%d")
        seq = db.execute("""SELECT COALESCE(MAX(seq),0)+1 FROM batches
            WHERE category=? AND local_day=?""", (category, day)).fetchone()[0]
        # Random suffix makes report URLs difficult to enumerate on a shared LAN.
        key = f"{category}-{day}-{seq:03d}-{secrets.token_hex(10)}"
        operator = rows[-1]["sorter"] or "system"
        db.executemany("INSERT INTO batch_items(item_id,batch_id,slot) VALUES(?,?,?)",
                       [(r["id"], key, i) for i, r in enumerate(rows, 1)])
        db.execute("""INSERT INTO batches(id,category,local_day,seq,created,operator,item_count,status)
            VALUES(?,?,?,?,?,?,25,'CREATED')""", (key, category, day, seq, created, operator))
        event(db, "CREATED", operator, key, category=category, count=25)
        url, png = encode_report(key)
        db.execute("INSERT INTO batch_qr(batch_id,url,png) VALUES(?,?,?)", (key, url, png))
        event(db, "QR_GENERATED", operator, key, url=url)


def progress(db, categories):
    result = {c: {"pending": 0, "completed": 0} for c in categories}
    for category, n in db.execute("SELECT verified,COUNT(*) FROM pending_items GROUP BY verified"):
        if category in result:
            result[category]["pending"] = n
    for category, n in db.execute("SELECT category,COUNT(*) FROM batches GROUP BY category"):
        result[category]["completed"] = n
    return result


def get_batch(db, key):
    row = db.execute("SELECT * FROM batches WHERE id=?", (key,)).fetchone()
    if row is None:
        raise KeyError(key)
    return dict(row)


def report(db, key):
    data = get_batch(db, key)
    data["qr_url"] = db.execute("SELECT url FROM batch_qr WHERE batch_id=?", (key,)).fetchone()[0]
    data["label_current"] = data["qr_url"] == f"{base_url()}/batches/{key}"
    data["items"] = [dict(r) for r in db.execute("""SELECT i.id,i.category AS prediction,
        i.confidence,i.verified,i.reviewer,i.reviewed,i.sorter,i.segregated,b.bin_id
        FROM batch_items m JOIN items i ON i.id=m.item_id LEFT JOIN item_bins b ON b.item_id=i.id
        WHERE m.batch_id=? ORDER BY m.slot""", (key,))]
    data["weights"] = []
    for row in db.execute("SELECT * FROM batch_weights WHERE batch_id=? ORDER BY id", (key,)):
        weight = dict(measured=row["measured"], operator=row["operator"], unit="kg")
        for field in ("net", "gross", "tare"):
            grams = row[field + "_g"]
            weight[field] = grams / 1000 if grams is not None else None
        data["weights"].append(weight)
    data["weight"] = data["weights"][-1] if data["weights"] else None
    data["history"] = [
        {**dict(row), "details": json.loads(row["details"])}
        for row in db.execute("""SELECT id,at,operator,kind,item_id,details FROM batch_events
            WHERE batch_id=? OR item_id IN (SELECT item_id FROM batch_items WHERE batch_id=?)
            ORDER BY id""", (key, key))]
    data["next_status"] = NEXT.get(data["status"])
    return data


def grams(value):
    try:
        n = Decimal(str(value))
        if not n.is_finite() or n < 0 or n > 1000000 or n.as_tuple().exponent < -3:
            raise ValueError
        return int(n * 1000)
    except (ValueError, InvalidOperation):
        raise ValueError("Use non-negative kilograms with at most three decimal places.") from None


def transition(db, key, current, target, operator, note=""):
    if target != NEXT.get(current):
        raise ValueError("Invalid status transition. Refresh the report.")
    db.execute("UPDATE batches SET status=? WHERE id=?", (target, key))
    event(db, "STATUS_CHANGED", operator, key, previous=current, status=target, note=note)


def change(db, key, action, values):
    db.execute("BEGIN IMMEDIATE")
    current = get_batch(db, key)["status"]
    operator = values["operator"].strip()
    if not operator or len(operator) > 80:
        raise ValueError("Enter an operator ID (1-80 characters).")
    if action == "status":
        target = values["status"]
        if target == "WEIGHED":
            raise ValueError("Record a measured weight first.")
        transition(db, key, current, target, operator, values["note"].strip())
    elif action == "qr":
        old = db.execute("SELECT url FROM batch_qr WHERE batch_id=?", (key,)).fetchone()[0]
        url, png = encode_report(key)
        if url != old:
            db.execute("UPDATE batch_qr SET url=?,png=? WHERE batch_id=?", (url, png, key))
            event(db, "QR_REISSUED", operator, key, previous=old, url=url)
    elif action == "weight":
        if current == "DISPATCHED":
            raise ValueError("Dispatched batches are closed.")
        net, gross, tare = (values[k] for k in ("net", "gross", "tare"))
        if gross is not None or tare is not None:
            if gross is None or tare is None or net is not None:
                raise ValueError("Enter either net weight alone or both gross and tare.")
            gross, tare = grams(gross), grams(tare)
            net = gross - tare
        else:
            net = grams(net)
        if net <= 0:
            raise ValueError("Measured net weight must be positive.")
        db.execute("""INSERT INTO batch_weights(batch_id,net_g,gross_g,tare_g,measured,operator)
            VALUES(?,?,?,?,?,?)""", (key, net, gross, tare, now(), operator))
        event(db, "WEIGHT_RECORDED" if current == "CREATED" else "WEIGHT_CORRECTED",
              operator, key, net_g=net, gross_g=gross, tare_g=tare)
        if current == "CREATED":
            transition(db, key, current, "WEIGHED", operator)
    else:
        raise ValueError("Unknown operation.")
    return report(db, key)
