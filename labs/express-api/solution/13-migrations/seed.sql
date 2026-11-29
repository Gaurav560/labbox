-- Hivelog's starting records (run with npm run seed, after the migrations).
INSERT INTO apiaries (id, name, village) VALUES
  (1, 'Manghar Ridge', 'Manghar'),
  (2, 'Bhilar Orchard', 'Bhilar'),
  (3, 'Tapola Lakeside', 'Tapola');

INSERT INTO hives (id, apiary_id, name, species, frames, status) VALUES
  (1, 1, 'MR-01', 'Apis cerana', 8, 'strong'),
  (2, 1, 'MR-02', 'Apis cerana', 6, 'strong'),
  (3, 1, 'MR-03', 'Apis mellifera', 9, 'weak'),
  (4, 2, 'BO-01', 'Apis mellifera', 10, 'strong'),
  (5, 2, 'BO-02', 'Apis cerana', 4, 'queenless'),
  (6, 3, 'TL-01', 'Apis cerana', 7, 'strong'),
  (7, 3, 'TL-02', 'Apis cerana', 5, 'weak');

INSERT INTO inspections (id, hive_id, inspected_on, brood_frames, queen_seen) VALUES
  (1, 1, '2026-11-02', 3, true),
  (2, 3, '2026-11-02', 1, true),
  (3, 5, '2026-11-02', 5, true),
  (4, 6, '2026-11-02', 1, true),
  (5, 3, '2026-11-05', 2, false),
  (6, 4, '2026-11-05', 4, true),
  (7, 1, '2026-11-09', 5, true),
  (8, 2, '2026-11-09', 1, false),
  (9, 6, '2026-11-09', 3, false),
  (10, 7, '2026-11-09', 5, true),
  (11, 4, '2026-11-12', 6, true),
  (12, 5, '2026-11-12', 2, false),
  (13, 2, '2026-11-16', 3, true),
  (14, 3, '2026-11-16', 5, true),
  (15, 7, '2026-11-16', 1, true),
  (16, 1, '2026-11-19', 2, true),
  (17, 5, '2026-11-19', 4, true),
  (18, 6, '2026-11-19', 6, true),
  (19, 3, '2026-11-23', 1, true),
  (20, 4, '2026-11-23', 3, true),
  (21, 1, '2026-11-26', 4, false),
  (22, 2, '2026-11-26', 6, true),
  (23, 6, '2026-11-26', 2, true),
  (24, 7, '2026-11-26', 4, true);

-- The ids above were given by hand, so move each table's id counter past them.
SELECT setval(pg_get_serial_sequence('apiaries', 'id'), (SELECT max(id) FROM apiaries));
SELECT setval(pg_get_serial_sequence('hives', 'id'), (SELECT max(id) FROM hives));
SELECT setval(pg_get_serial_sequence('inspections', 'id'), (SELECT max(id) FROM inspections));
