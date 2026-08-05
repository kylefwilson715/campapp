-- Seed data for regions table
-- 16 camping regions within 5 hours of Portland, OR

INSERT INTO regions (name, latitude, longitude, drive_time_hours, state, type) VALUES
-- National Forests - Oregon
('Mount Hood National Forest', 45.227000, -121.839000, 1.5, 'OR', 'national_forest'),
('Willamette National Forest', 44.105000, -122.176000, 2.0, 'OR', 'national_forest'),
('Deschutes National Forest', 43.918000, -121.353000, 3.0, 'OR', 'national_forest'),
('Siuslaw National Forest', 44.300000, -123.900000, 2.0, 'OR', 'national_forest'),
('Umpqua National Forest', 43.300000, -122.400000, 3.5, 'OR', 'national_forest'),
('Ochoco National Forest', 44.300000, -120.100000, 4.0, 'OR', 'national_forest'),
('Rogue River-Siskiyou National Forest', 42.600000, -122.700000, 4.5, 'OR', 'national_forest'),

-- National Forests - Washington
('Gifford Pinchot National Forest', 46.166000, -121.814000, 2.5, 'WA', 'national_forest'),
('Olympic National Forest', 47.800000, -123.500000, 4.0, 'WA', 'national_forest'),
('Mount Baker-Snoqualmie National Forest', 47.200000, -121.600000, 3.5, 'WA', 'national_forest'),

-- State Forests - Oregon
('Tillamook State Forest', 45.539000, -123.289000, 1.0, 'OR', 'state_forest'),
('Clatsop State Forest', 46.000000, -123.500000, 1.5, 'OR', 'state_forest'),
('Santiam State Forest', 44.700000, -122.300000, 2.0, 'OR', 'state_forest'),
('Elliott State Forest', 43.400000, -124.000000, 4.0, 'OR', 'state_forest'),

-- State Forests - Washington
('Capitol Forest', 46.900000, -123.000000, 2.5, 'WA', 'state_forest'),
('Tahuya State Forest', 47.400000, -123.100000, 3.0, 'WA', 'state_forest');
