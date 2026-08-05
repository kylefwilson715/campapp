-- Migration 002: statewide national forest coverage
-- Adds a slug column (for USFS burn-ban lookups), backfills the existing
-- national forests, and inserts the six eastern OR/WA forests confirmed via
-- slug discovery (all Region 6, all returned 200).
--
-- Run once:  psql campapp < database/migration_002_statewide.sql

-- 1. Add the slug column (nullable — state forests don't have one).
ALTER TABLE regions ADD COLUMN IF NOT EXISTS slug VARCHAR(40);

-- 2. Backfill slugs for the existing national forests.
UPDATE regions SET slug = 'mthood'         WHERE name = 'Mount Hood National Forest';
UPDATE regions SET slug = 'willamette'      WHERE name = 'Willamette National Forest';
UPDATE regions SET slug = 'deschutes'       WHERE name = 'Deschutes National Forest';
UPDATE regions SET slug = 'siuslaw'         WHERE name = 'Siuslaw National Forest';
UPDATE regions SET slug = 'umpqua'          WHERE name = 'Umpqua National Forest';
UPDATE regions SET slug = 'ochoco'          WHERE name = 'Ochoco National Forest';
UPDATE regions SET slug = 'rogue-siskiyou'  WHERE name = 'Rogue River-Siskiyou National Forest';
UPDATE regions SET slug = 'giffordpinchot'  WHERE name = 'Gifford Pinchot National Forest';
UPDATE regions SET slug = 'olympic'         WHERE name = 'Olympic National Forest';
UPDATE regions SET slug = 'mbs'             WHERE name = 'Mount Baker-Snoqualmie National Forest';

-- 3. Insert the six new national forests (slug-confirmed via discovery).
--    Coordinates are each forest's representative center/HQ area; drive times
--    are rough from Portland. These are all 4+ hours — statewide, not weekend.
INSERT INTO regions (name, latitude, longitude, drive_time_hours, state, type, slug) VALUES
('Umatilla National Forest',          45.630000, -118.183000, 4.0, 'OR', 'national_forest', 'umatilla'),
('Fremont-Winema National Forest',    42.550000, -120.850000, 5.0, 'OR', 'national_forest', 'fremont-winema'),
('Wallowa-Whitman National Forest',   45.333000, -117.001000, 5.0, 'OR', 'national_forest', 'wallowa-whitman'),
('Malheur National Forest',           44.283000, -118.784000, 5.5, 'OR', 'national_forest', 'malheur'),
('Okanogan-Wenatchee National Forest',47.800000, -120.700000, 5.0, 'WA', 'national_forest', 'okanogan-wenatchee'),
('Colville National Forest',          48.550000, -117.650000, 7.0, 'WA', 'national_forest', 'colville');

-- 4. Verify
SELECT name, state, drive_time_hours, slug
FROM regions
WHERE type = 'national_forest'
ORDER BY drive_time_hours;
