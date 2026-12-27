-- Loaded once per Ledger initialization inside a write transaction.
BEGIN IMMEDIATE;
CREATE TABLE IF NOT EXISTS batches (
    id TEXT PRIMARY KEY NOT NULL,
    category TEXT NOT NULL CHECK(category IN ('PET','HDPE','PVC','LDPE','PP','PS')),
    local_day TEXT NOT NULL,
    seq INTEGER NOT NULL CHECK(seq > 0),
    created TEXT NOT NULL, operator TEXT NOT NULL,
    item_count INTEGER NOT NULL CHECK(item_count=25),
    status TEXT NOT NULL CHECK(status IN ('CREATED','WEIGHED','STORED','SEALED','DISPATCHED')),
    UNIQUE(category, local_day, seq)
);
CREATE TABLE IF NOT EXISTS batch_items (
    item_id TEXT PRIMARY KEY NOT NULL REFERENCES items(id),
    batch_id TEXT NOT NULL REFERENCES batches(id) DEFERRABLE INITIALLY DEFERRED,
    slot INTEGER NOT NULL CHECK(slot BETWEEN 1 AND 25 AND typeof(slot)='integer'),
    UNIQUE(batch_id, slot)
);
CREATE TABLE IF NOT EXISTS item_bins (
    item_id TEXT PRIMARY KEY NOT NULL REFERENCES items(id), bin_id TEXT NOT NULL
);
CREATE TABLE IF NOT EXISTS batch_qr (
    batch_id TEXT PRIMARY KEY NOT NULL REFERENCES batches(id),
    url TEXT NOT NULL UNIQUE, png BLOB NOT NULL
);
CREATE TABLE IF NOT EXISTS batch_weights (
    id INTEGER PRIMARY KEY, batch_id TEXT NOT NULL REFERENCES batches(id),
    net_g INTEGER NOT NULL CHECK(net_g>0), gross_g INTEGER, tare_g INTEGER,
    measured TEXT NOT NULL, operator TEXT NOT NULL,
    CHECK((gross_g IS NULL AND tare_g IS NULL) OR
          (gross_g IS NOT NULL AND tare_g IS NOT NULL AND tare_g>=0 AND gross_g-tare_g=net_g))
);
CREATE TABLE IF NOT EXISTS batch_events (
    id INTEGER PRIMARY KEY, batch_id TEXT REFERENCES batches(id),
    item_id TEXT REFERENCES items(id), at TEXT NOT NULL, operator TEXT NOT NULL,
    kind TEXT NOT NULL, details TEXT NOT NULL,
    CHECK(batch_id IS NOT NULL OR item_id IS NOT NULL)
);
CREATE INDEX IF NOT EXISTS event_batch ON batch_events(batch_id,id);
CREATE INDEX IF NOT EXISTS event_item ON batch_events(item_id,id);
CREATE INDEX IF NOT EXISTS weight_batch ON batch_weights(batch_id,id);
CREATE INDEX IF NOT EXISTS sorted_category ON items(verified,segregated,id)
    WHERE source='camera' AND segregated IS NOT NULL;
-- Refresh only the eligibility rules for existing stations.
DROP VIEW IF EXISTS pending_items;
DROP TRIGGER IF EXISTS check_batch_size;
CREATE VIEW pending_items AS
    SELECT i.id,i.verified,i.sorter,i.segregated FROM items i
    WHERE i.source IN ('camera','upload') AND i.reviewed IS NOT NULL AND i.verified IS NOT NULL
      AND i.segregated IS NOT NULL AND NOT EXISTS
      (SELECT 1 FROM batch_items m WHERE m.item_id=i.id);

-- Insert the 25 child rows first. The deferred foreign key requires their parent by commit.
CREATE TRIGGER IF NOT EXISTS check_batch_size BEFORE INSERT ON batches
BEGIN
    SELECT CASE WHEN (SELECT COUNT(*) FROM batch_items m JOIN items i ON i.id=m.item_id
       WHERE m.batch_id=NEW.id AND i.source IN ('camera','upload') AND i.reviewed IS NOT NULL
       AND i.verified=NEW.category AND i.segregated IS NOT NULL)<>25
       THEN RAISE(ABORT,'Expected 25 eligible items of the same category') END;
END;
CREATE TRIGGER IF NOT EXISTS fixed_batch BEFORE UPDATE OF id,category,local_day,seq,created,operator,item_count ON batches
BEGIN SELECT RAISE(ABORT,'Fixed batch identity'); END;
CREATE TRIGGER IF NOT EXISTS fixed_sorted BEFORE UPDATE ON items WHEN OLD.segregated IS NOT NULL
BEGIN SELECT RAISE(ABORT,'Segregated records are final'); END;
CREATE TRIGGER IF NOT EXISTS fixed_members BEFORE UPDATE ON batch_items
BEGIN SELECT RAISE(ABORT,'Fixed membership'); END;
CREATE TRIGGER IF NOT EXISTS keep_members BEFORE DELETE ON batch_items
BEGIN SELECT RAISE(ABORT,'Fixed membership'); END;
CREATE TRIGGER IF NOT EXISTS fixed_events BEFORE UPDATE ON batch_events
BEGIN SELECT RAISE(ABORT,'Append-only history'); END;
CREATE TRIGGER IF NOT EXISTS keep_events BEFORE DELETE ON batch_events
BEGIN SELECT RAISE(ABORT,'Append-only history'); END;
CREATE TRIGGER IF NOT EXISTS fixed_weights BEFORE UPDATE ON batch_weights
BEGIN SELECT RAISE(ABORT,'Append-only measurements'); END;
CREATE TRIGGER IF NOT EXISTS keep_weights BEFORE DELETE ON batch_weights
BEGIN SELECT RAISE(ABORT,'Append-only measurements'); END;
