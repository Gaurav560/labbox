-- Chapter 6: every meter is fed by one 11 kV feeder, and every feeder belongs to one substation (200 feeders, 20
-- substations). The planner does not know that the two columns go together.
SET client_min_messages TO warning;
ALTER TABLE meters ADD COLUMN feeder_id integer, ADD COLUMN substation_id integer;
UPDATE meters SET feeder_id = 1 + (id * 7919) % 200;
UPDATE meters SET substation_id = 1 + (feeder_id - 1) / 10;
ALTER TABLE meters ALTER COLUMN feeder_id SET NOT NULL, ALTER COLUMN substation_id SET NOT NULL;
CREATE INDEX meters_feeder_idx ON meters (substation_id, feeder_id);
VACUUM ANALYZE meters;
ANALYZE;
-- A meter on feeder 41 that was installed yesterday and has never been recharged.
DELETE FROM recharges WHERE meter_id = (SELECT min(id) FROM meters WHERE feeder_id = 41);
UPDATE meters SET installed_on = '2026-11-28' WHERE id = (SELECT min(id) FROM meters WHERE feeder_id = 41);
ANALYZE recharges;
