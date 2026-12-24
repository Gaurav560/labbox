-- Safar's six tables (cities, routes, buses, trips, passengers, bookings), exactly as the course starts with them:
-- a bus ticket booking app in November 2026. Every learner gets the same rows.
--
-- Run it whenever you want the original data back:
--
--   psql -f /workspace/restore.sql
--
-- What you changed in those six tables is thrown away, and so are the small tables and the views that you make in the
-- course (reviews, operators and the ones from the examples). Your own .sql files are not touched: run them again if you
-- want to repeat a change. The big searches table of chapter 12 stays as it is.
--
-- If it stops with "lock timeout", another psql still has a transaction open. Type ROLLBACK; there, then try again.
\set ON_ERROR_STOP on
\set QUIET on
BEGIN;
SET LOCAL client_min_messages TO warning;
SET LOCAL lock_timeout = '5s';
DROP TABLE IF EXISTS reviews, notes, bus_kinds, drivers, enquiries, bus_features, features CASCADE;
DROP TABLE IF EXISTS bookings, passengers, trips, buses, routes, cities CASCADE;
DROP TABLE IF EXISTS operators CASCADE;

CREATE TABLE cities (
  id    integer PRIMARY KEY,
  name  text NOT NULL UNIQUE,
  state text NOT NULL
);
INSERT INTO cities VALUES
  (1, 'Pune', 'Maharashtra'), (2, 'Mumbai', 'Maharashtra'), (3, 'Nagpur', 'Maharashtra'),
  (4, 'Kolhapur', 'Maharashtra'), (5, 'Panaji', 'Goa'), (6, 'Bengaluru', 'Karnataka'),
  (7, 'Hyderabad', 'Telangana'), (8, 'Chennai', 'Tamil Nadu');

CREATE TABLE routes (
  id           integer PRIMARY KEY,
  from_city_id integer NOT NULL REFERENCES cities(id),
  to_city_id   integer NOT NULL REFERENCES cities(id),
  distance_km  integer NOT NULL
);
INSERT INTO routes VALUES
  (1, 1, 2, 150), (2, 2, 1, 150), (3, 1, 4, 230), (4, 4, 1, 230), (5, 1, 5, 450), (6, 5, 1, 450),
  (7, 2, 5, 590), (8, 5, 2, 590), (9, 1, 3, 710), (10, 3, 1, 710), (11, 1, 7, 560), (12, 7, 1, 560),
  (13, 6, 8, 350), (14, 8, 6, 350), (15, 1, 6, 840), (16, 6, 1, 840);

CREATE TABLE buses (
  id       integer PRIMARY KEY,
  operator text NOT NULL,
  kind     text NOT NULL,
  seats    integer NOT NULL
);
INSERT INTO buses VALUES
  (1, 'Sahyadri Travels', 'AC sleeper', 30), (2, 'Sahyadri Travels', 'AC seater', 40),
  (3, 'Deccan Rides', 'AC sleeper', 30), (4, 'Deccan Rides', 'non-AC seater', 45),
  (5, 'Konkan Lines', 'AC seater', 40), (6, 'Konkan Lines', 'AC sleeper', 30),
  (7, 'Godavari Coaches', 'non-AC seater', 45), (8, 'Godavari Coaches', 'AC seater', 40),
  (9, 'Kaveri Travels', 'AC sleeper', 30), (10, 'Kaveri Travels', 'AC seater', 40),
  (11, 'Sahyadri Travels', 'AC seater', 40), (12, 'Deccan Rides', 'AC sleeper', 30),
  (13, 'Konkan Lines', 'non-AC seater', 45), (14, 'Godavari Coaches', 'AC sleeper', 30),
  (15, 'Kaveri Travels', 'non-AC seater', 45), (16, 'Sahyadri Travels', 'AC sleeper', 30);

-- One trip a day on every route, all of November 2026. Bus i runs route i. Times are India time.
CREATE TABLE trips (
  id         integer PRIMARY KEY,
  route_id   integer NOT NULL REFERENCES routes(id),
  bus_id     integer NOT NULL REFERENCES buses(id),
  departs_at timestamp NOT NULL,
  fare_paise integer NOT NULL
);
SELECT setseed(0.42) \g /dev/null
INSERT INTO trips
SELECT (d - 1) * 16 + r.id,
       r.id,
       r.id,
       timestamp '2026-11-01' + (d - 1) * interval '1 day'
         + (ARRAY[interval '06:30', interval '09:00', interval '13:15', interval '21:30', interval '22:45', interval '23:30'])
           [1 + (r.id % 6)],
       (r.distance_km * CASE b.kind WHEN 'AC sleeper' THEN 220 WHEN 'AC seater' THEN 160 ELSE 110 END / 100) * 100
FROM generate_series(1, 30) AS d
CROSS JOIN routes r
JOIN buses b ON b.id = r.id;

CREATE TABLE passengers (
  id      integer PRIMARY KEY,
  name    text NOT NULL,
  phone   text NOT NULL,
  email   text,
  city_id integer NOT NULL REFERENCES cities(id)
);
INSERT INTO passengers
SELECT g,
       (ARRAY['Asha', 'Ravi', 'Meera', 'Kabir', 'Priya', 'Dev', 'Sana', 'Arjun', 'Zoya', 'Ishaan', 'Nisha', 'Rohan',
              'Tara', 'Vikram', 'Anjali', 'Farhan', 'Kavya', 'Neel', 'Pooja', 'Siddharth'])[1 + (g * 7) % 20]
         || ' ' ||
       (ARRAY['Sharma', 'Patil', 'Iyer', 'Khan', 'Reddy', 'Desai', 'Nair', 'Joshi', 'Kulkarni', 'Rao', 'Gupta',
              'Menon', 'Shaikh', 'Pillai', 'Bose'])[1 + (g * 11) % 15],
       '98' || lpad(((g * 7919) % 100000000)::text, 8, '0'),
       CASE WHEN g % 7 = 0 THEN NULL ELSE 'p' || g || '@example.com' END,
       1 + (g * 13) % 8
FROM generate_series(1, 2000) AS g;

CREATE TABLE bookings (
  id           integer PRIMARY KEY,
  trip_id      integer NOT NULL REFERENCES trips(id),
  passenger_id integer NOT NULL REFERENCES passengers(id),
  seat_no      integer NOT NULL,
  status       text NOT NULL,
  booked_at    timestamp NOT NULL,
  amount_paise integer NOT NULL
);
-- A trip sells either every seat of its bus or none at all (about two trips in three sell out); about one booking
-- in eight is cancelled later.
INSERT INTO bookings (id, trip_id, passenger_id, seat_no, status, booked_at, amount_paise)
SELECT row_number() OVER (ORDER BY t.id, s),
       t.id,
       1 + floor(random() * 2000)::int,
       s,
       CASE WHEN random() < 0.125 THEN 'cancelled' ELSE 'confirmed' END,
       t.departs_at - (1 + floor(random() * 14)::int) * interval '1 day' - floor(random() * 1440)::int * interval '1 minute',
       t.fare_paise
FROM trips t
JOIN buses b ON b.id = t.bus_id
CROSS JOIN generate_series(1, 45) AS s
WHERE s <= b.seats AND random() < 0.55 + 0.25 * (t.route_id % 3) / 2.0;
ANALYZE cities, routes, buses, trips, passengers, bookings;
COMMIT;
\set QUIET off
SELECT 'Safar is back as it was on day one: ' || (SELECT COUNT(*) FROM trips) || ' trips, '
       || (SELECT COUNT(*) FROM passengers) || ' passengers, ' || (SELECT COUNT(*) FROM bookings) || ' bookings.'
\g (format=unaligned tuples_only=on)
