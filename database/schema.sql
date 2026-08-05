-- Camping Trip Planner Database Schema
-- MVP: Regions table only

CREATE TABLE regions (
  id SERIAL PRIMARY KEY,
  name VARCHAR(100) NOT NULL,
  latitude DECIMAL(9,6) NOT NULL,
  longitude DECIMAL(9,6) NOT NULL,
  drive_time_hours DECIMAL(3,1) NOT NULL,
  state VARCHAR(2) NOT NULL,  -- 'OR' or 'WA'
  type VARCHAR(20) NOT NULL    -- 'national_forest' or 'state_forest'
);

-- Index on drive time for faster filtering
CREATE INDEX idx_drive_time ON regions(drive_time_hours);

-- Index on state for filtering by location
CREATE INDEX idx_state ON regions(state);
