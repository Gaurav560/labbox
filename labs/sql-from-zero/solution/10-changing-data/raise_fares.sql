-- raise_fares (task raise_fares): Godavari Coaches raises its fares by 10% on route 7, for trips that leave on
--   or after 20 November 2026. Nothing else changes. Count those trips first, and run this file only once.
-- Run it in the terminal, at the $ prompt:
--   cd /workspace/10-changing-data && psql -f raise_fares.sql

UPDATE trips
SET fare_paise = fare_paise * 110 / 100
WHERE route_id = 7 AND departs_at >= '2026-11-20';
