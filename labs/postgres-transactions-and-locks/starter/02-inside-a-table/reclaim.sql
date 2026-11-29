-- Chapter 2: the firmware reports in meters.diagnostics are no longer needed (the meter vendor keeps them now).
-- Run it from this folder with:  psql -f reclaim.sql

-- TODO (task toast_size): remove the diagnostics column, then give its space back to the disk.
--   Check the sizes of meters (main table, TOAST, total) before and after.
