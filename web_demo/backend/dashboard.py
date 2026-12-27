"""Consistent, read-only metadata for the local dashboard. No images in the snapshot."""
import json

ITEMS = """
SELECT i.id,i.source,i.batch,i.number,i.category,i.confidence,i.captured,i.verified,
       i.reviewed,i.reviewer,i.segregated,i.sorter,ib.bin_id,m.batch_id AS production_batch
FROM items i LEFT JOIN item_bins ib ON i.id=ib.item_id
LEFT JOIN batch_items m ON m.item_id=i.id ORDER BY i.rowid DESC
"""
BATCHES = """
SELECT b.id,b.category,b.created,b.item_count,b.status,b.operator,
       (SELECT net_g/1000.0 FROM batch_weights WHERE batch_id=b.id ORDER BY id DESC LIMIT 1) AS net_kg,
       (SELECT group_concat(DISTINCT ib.bin_id) FROM batch_items m
        JOIN item_bins ib ON ib.item_id=m.item_id WHERE m.batch_id=b.id) AS bins,
       e.at AS moved,e.details AS movement
FROM batches b LEFT JOIN batch_events e ON e.id=(
    SELECT id FROM batch_events WHERE batch_id=b.id AND kind='STATUS_CHANGED' ORDER BY id DESC LIMIT 1
) ORDER BY b.rowid DESC
"""
EVENTS = """
SELECT e.id,e.item_id,coalesce(e.batch_id,m.batch_id) AS batch_id,e.at,e.operator,e.kind,e.details
FROM batch_events e LEFT JOIN batch_items m ON e.item_id=m.item_id ORDER BY e.id DESC
"""


def snapshot(ledger, confidence, review):
    if __package__:
        from .batches import progress
    else:
        from batches import progress
    with ledger.connect() as db:
        db.execute("PRAGMA query_only=ON")
        db.execute("BEGIN")
        items = [dict(row) for row in db.execute(ITEMS)]
        records = [dict(row) for row in db.execute(BATCHES)]
        for row in records:
            row["note"] = json.loads(row.pop("movement") or "{}").get("note", "")
        events = [dict(row) for row in db.execute(EVENTS)]
        for row in events:
            row["details"] = json.loads(row["details"])
        return dict(items=items, batches=records, progress=progress(db, ledger.categories),
                    events=events, config=dict(confidence=confidence, review=review))
