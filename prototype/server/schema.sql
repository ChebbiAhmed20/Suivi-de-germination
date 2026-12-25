-- The data format shared by the vision, the server, the website and the AI advice.
-- SQLite on the PC; written so that it moves to PostgreSQL with few changes.
-- Times are UTC text (2026-12-24T08:30:12Z). "day" is the local date at the nursery.

-- 1. Customers, plants and orders ------------------------------------------------------------
CREATE TABLE customers (                     -- personal data: never in git, never sent to an online service
  id INTEGER PRIMARY KEY, name TEXT NOT NULL, phone TEXT NOT NULL, address TEXT, UNIQUE (name, phone)
);
CREATE TABLE crops (
  id INTEGER PRIMARY KEY, name TEXT NOT NULL UNIQUE,          -- the species: tomato, pepper...
  expected_rate REAL CHECK (expected_rate BETWEEN 0 AND 1),   -- share of cells expected to sprout
  expected_days INTEGER                                       -- days after sowing to reach it
);
CREATE TABLE orders (
  id TEXT PRIMARY KEY,                       -- CMD-2026-118
  qr_code TEXT NOT NULL UNIQUE,              -- one QR code per order, valid until it is delivered
  customer_id INTEGER NOT NULL REFERENCES customers(id),
  crop_id INTEGER NOT NULL REFERENCES crops(id), variety TEXT,
  seed_source TEXT NOT NULL CHECK (seed_source IN ('customer','nursery')),    -- who brought the seeds
  quantity INTEGER NOT NULL CHECK (quantity > 0),             -- number of plants the customer ordered
  seeds_planted INTEGER CHECK (seeds_planted > 0),            -- typed by the supervisor, one seed per cell: compared with the cells seen
  wanted TEXT,                                                -- what they want to receive, in their words
  sown_on TEXT NOT NULL, due_on TEXT, delivered_on TEXT,
  delivered_quantity INTEGER, score INTEGER CHECK (score BETWEEN 1 AND 5),    -- given by the supervisor at the end:
  closing_note TEXT, closed_by TEXT,                          -- what a later model can learn from
  expected_trays INTEGER NOT NULL CHECK (expected_trays > 0),
  fixed_positions INTEGER NOT NULL DEFAULT 1 -- 1 = trays stay in place until delivery (the normal case)
);

-- 2. What the camera did ---------------------------------------------------------------------
CREATE TABLE devices (id TEXT PRIMARY KEY, kind TEXT NOT NULL CHECK (kind IN ('phone','cart','sensor','pc')));
CREATE TABLE models (                        -- every version of the vision that ever counted
  version TEXT PRIMARY KEY, created_at TEXT, note TEXT
);
CREATE TABLE media (                         -- photos and videos: the file is elsewhere, only its address is here
  id TEXT PRIMARY KEY, kind TEXT NOT NULL CHECK (kind IN ('photo','video')),
  storage TEXT NOT NULL DEFAULT 'local',     -- local now, a cloud storage name later
  path TEXT NOT NULL, sha256 TEXT, bytes INTEGER,
  device_id TEXT REFERENCES devices(id), taken_at TEXT NOT NULL,
  use_for_training TEXT NOT NULL DEFAULT 'undecided' CHECK (use_for_training IN ('undecided','yes','no'))
);
CREATE TABLE passes (                        -- from one order's QR code to the next QR code
  id INTEGER PRIMARY KEY, order_id TEXT NOT NULL REFERENCES orders(id),
  device_id TEXT REFERENCES devices(id), day TEXT NOT NULL,
  started_at TEXT NOT NULL, ended_at TEXT, video_id TEXT REFERENCES media(id),
  status TEXT NOT NULL DEFAULT 'open' CHECK (status IN ('open','ok','to_check','checked','rejected')),
  problem TEXT                               -- "22 trays seen, 10 expected"
);
CREATE TABLE scans (                         -- one tray seen in one pass
  id TEXT PRIMARY KEY, pass_id INTEGER NOT NULL REFERENCES passes(id),
  position INTEGER NOT NULL,                 -- 1st, 2nd... tray after the QR code
  photo_id TEXT REFERENCES media(id), taken_at TEXT NOT NULL, UNIQUE (pass_id, position)
);

-- 3. What the vision answered ----------------------------------------------------------------
CREATE TABLE results (                       -- a scan can be counted again by a newer model: nothing is overwritten
  id INTEGER PRIMARY KEY, scan_id TEXT NOT NULL REFERENCES scans(id),
  model_version TEXT NOT NULL REFERENCES models(version), created_at TEXT NOT NULL,
  is_current INTEGER NOT NULL DEFAULT 1,     -- the one the website shows
  counted INTEGER NOT NULL,                  -- 0 = the vision was not sure and did not count
  corners TEXT, lens REAL NOT NULL DEFAULT 0,                 -- 4 corners [[x,y]...] in the photo (straightened if lens is not 0)
  reason TEXT, rows INTEGER, cols INTEGER, low REAL, high REAL,   -- limits: empty below low, sprouted above high
  sprouted INTEGER, empty INTEGER, unsure INTEGER,            -- totals of the cells, corrections included (store.recount)
  UNIQUE (scan_id, model_version)
);
CREATE UNIQUE INDEX one_current ON results(scan_id) WHERE is_current = 1;
CREATE TABLE cells (
  result_id INTEGER NOT NULL REFERENCES results(id), row INTEGER NOT NULL, col INTEGER NOT NULL,
  score REAL, state TEXT NOT NULL CHECK (state IN ('sprouted','empty','unsure','cut')),
  PRIMARY KEY (result_id, row, col)
);
CREATE TABLE cell_labels (                   -- what a person says. Beats the model, and is what a next training learns from
  scan_id TEXT NOT NULL REFERENCES scans(id), row INTEGER NOT NULL, col INTEGER NOT NULL,
  rows INTEGER NOT NULL, cols INTEGER NOT NULL,                   -- size of the grid the person looked at
  state TEXT NOT NULL CHECK (state IN ('sprouted','empty','unsure')),
  by_user TEXT, at TEXT NOT NULL, PRIMARY KEY (scan_id, row, col)
);

-- 4. Sensors ---------------------------------------------------------------------------------
CREATE TABLE readings (                      -- one line per measure: a new kind of sensor needs no new column
  id INTEGER PRIMARY KEY, device_id TEXT NOT NULL REFERENCES devices(id),
  pass_id INTEGER REFERENCES passes(id),     -- empty for a sensor that stays in the greenhouse
  kind TEXT NOT NULL,                        -- air_temperature, air_humidity, plant_height (mm), light...
  value REAL NOT NULL, unit TEXT NOT NULL, measured_at TEXT NOT NULL
);
CREATE INDEX readings_pass ON readings(pass_id, kind);
CREATE INDEX readings_time ON readings(kind, measured_at);

-- 5. People ----------------------------------------------------------------------------------
CREATE TABLE alerts (id INTEGER PRIMARY KEY, order_id TEXT REFERENCES orders(id), kind TEXT NOT NULL,
  message TEXT NOT NULL, created_at TEXT NOT NULL, closed_at TEXT);
CREATE TABLE notes (id INTEGER PRIMARY KEY, order_id TEXT REFERENCES orders(id),              -- empty: a note on the round of this day
  day TEXT NOT NULL, author TEXT, text TEXT NOT NULL, at TEXT NOT NULL);

-- 6. Ready-made answers for the website and the AI advice ------------------------------------
CREATE VIEW tray_counts AS
SELECT s.id AS scan_id, s.pass_id, s.position, r.model_version, r.counted, r.reason,
       r.sprouted, r.empty, r.unsure, r.sprouted + r.empty + r.unsure AS visible
FROM scans s JOIN results r ON r.scan_id = s.id AND r.is_current = 1;

CREATE VIEW order_days AS                    -- one line per order and day: its last valid pass
                                             -- plants = sprouted, plus an estimate for the trays that were not counted
WITH last AS (
  SELECT order_id, day, MAX(id) AS pass_id FROM passes p WHERE status IN ('ok','checked')
  AND NOT EXISTS (SELECT 1 FROM scans s WHERE s.pass_id = p.id           -- wait until every photo has its result
                  AND NOT EXISTS (SELECT 1 FROM results r WHERE r.scan_id = s.id AND r.is_current = 1))
  GROUP BY order_id, day),
sums AS (
SELECT last.order_id, last.day, last.pass_id,
       CAST(julianday(last.day) - julianday(o.sown_on) AS INTEGER) AS age_days,
       COUNT(*) AS trays_seen, SUM(t.counted) AS trays_counted,
       SUM(t.sprouted) AS sprouted, SUM(t.unsure) AS unsure, SUM(t.visible) AS visible,
       o.quantity, CAST(ROUND(1.0 * SUM(t.sprouted) * COUNT(*) / NULLIF(SUM(t.counted), 0)) AS INTEGER) AS plants,
       1.0 * SUM(t.sprouted) / NULLIF(SUM(t.visible), 0) AS rate,
       MIN(t.model_version) AS model_version, COUNT(DISTINCT t.model_version) AS model_versions,
       (SELECT AVG(value) FROM readings WHERE pass_id = last.pass_id AND kind = 'air_temperature') AS air_temperature,
       (SELECT AVG(value) FROM readings WHERE pass_id = last.pass_id AND kind = 'air_humidity') AS air_humidity,
       (SELECT AVG(value) FROM readings WHERE pass_id = last.pass_id AND kind = 'plant_height') AS plant_height
FROM last JOIN orders o ON o.id = last.order_id JOIN tray_counts t ON t.pass_id = last.pass_id
GROUP BY last.pass_id)
SELECT *, MAX(quantity - plants, 0) AS plants_missing FROM sums;

CREATE VIEW order_changes AS                 -- the WHOLE ORDER today against the scan before (never one tray or one cell)
WITH d AS (SELECT order_days.*, LAG(day) OVER w AS previous_day, LAG(pass_id) OVER w AS previous_pass,
                  LAG(air_temperature) OVER w AS t0, LAG(air_humidity) OVER w AS h0
           FROM order_days WINDOW w AS (PARTITION BY order_id ORDER BY day)),
both_days AS (                               -- trays that keep their place: compare only those counted on both days
  SELECT d.pass_id, COUNT(*) AS trays, 1.0 * SUM(a.sprouted) / SUM(a.visible) - 1.0 * SUM(b.sprouted) / SUM(b.visible) AS change,
         SUM(a.sprouted) - SUM(b.sprouted) AS new_plants, SUM(a.model_version <> b.model_version) AS other_model
  FROM d JOIN orders o ON o.id = d.order_id
  JOIN tray_counts a ON a.pass_id = d.pass_id AND a.counted = 1
  JOIN tray_counts b ON b.pass_id = d.previous_pass AND b.counted = 1 AND (b.position = a.position)
  WHERE o.fixed_positions = 1 GROUP BY d.pass_id),
whole AS (                                   -- trays that move: only the whole order can be compared, if every tray was counted
  SELECT d.pass_id, d.trays_counted AS trays, d.rate - p.rate AS change, d.sprouted - p.sprouted AS new_plants,
         (d.model_versions > 1 OR p.model_versions > 1 OR d.model_version <> p.model_version) AS other_model
  FROM d JOIN order_days p ON p.pass_id = d.previous_pass JOIN orders o ON o.id = d.order_id
  WHERE o.fixed_positions = 0 AND d.trays_counted = d.trays_seen AND p.trays_counted = p.trays_seen)
SELECT d.order_id, d.day, d.age_days, d.pass_id, d.trays_seen, d.trays_counted, d.sprouted, d.unsure, d.visible, d.rate, d.quantity, d.plants, d.plants_missing,
       d.model_version, d.air_temperature, d.air_humidity, d.plant_height, d.previous_day,
       CASE WHEN d.previous_day IS NULL THEN d.plants ELSE x.new_plants END AS new_plants,
       x.change AS rate_change, x.trays AS trays_compared,
       d.air_temperature - d.t0 AS temperature_change, d.air_humidity - d.h0 AS humidity_change,
       x.other_model = 0 AS comparable       -- 1 = safe, 0 = another model counted that day, empty = nothing to compare
FROM d LEFT JOIN (SELECT * FROM both_days UNION ALL SELECT * FROM whole) x ON x.pass_id = d.pass_id;
