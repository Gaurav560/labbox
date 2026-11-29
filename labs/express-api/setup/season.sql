-- Chapter 21: two seasons of harvests, loaded on top of hivelog.sql. Tapola Lakeside gave no honey in 2026.
INSERT INTO harvests (id, hive_id, harvested_on, kg) VALUES
  (1, 1, '2025-05-02', 7.00),
  (2, 3, '2025-05-02', 9.50),
  (3, 6, '2025-04-25', 11.00),
  (4, 7, '2025-04-25', 6.00),
  (5, 4, '2025-11-04', 10.00),
  (6, 2, '2025-12-31', 2.00),
  (7, 1, '2026-04-12', 6.50),
  (8, 2, '2026-04-12', 5.00),
  (9, 4, '2026-04-18', 12.50),
  (10, 5, '2026-04-18', 3.25),
  (11, 1, '2026-05-20', 8.25),
  (12, 4, '2026-05-24', 14.00),
  (13, 1, '2026-10-30', 4.00);
SELECT setval(pg_get_serial_sequence('harvests', 'id'), (SELECT max(id) FROM harvests));

-- Each hive's honey_kg is the total of its harvests (chapter 12 keeps the two in step).
UPDATE hives SET honey_kg = (SELECT coalesce(sum(kg), 0) FROM harvests WHERE harvests.hive_id = hives.id);
