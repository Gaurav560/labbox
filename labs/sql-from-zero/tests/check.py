"""Live check for sql-from-zero (Safar, a bus ticket booking app).

Query tasks: run the learner's query from its file, read-only and at most 5 seconds, and compare the rows with a
reference query. A right answer is then tried once more with an extra row or two in the tables (inside a transaction
that is always taken back), so a number that was typed in, or a query that is right only for today's rows, does not
pass. When an answer is wrong and it is one of the mistakes beginners really make, the message names that mistake.
Tasks that change the database (chapters 9 to 13) are checked by reading the database's state.

Only the tasks in LABBOX_TASKS run (all of them when it is not set). The learner's files are mounted read-only.
Everything here works on Postgres 19 (this lab) and on 16 (a machine from before December 2026 that is still running: Check
judges it as it is, and it is rebuilt when its learner opens the lab next).
"""
import json
import os
import re
from collections import namedtuple
from datetime import date, datetime, time
from decimal import Decimal
from pathlib import Path

import psycopg

WS = Path("/check/workspace")
WANTED = {t for t in os.environ.get("LABBOX_TASKS", "").split(",") if t}
MAX_ROWS = 20000  # more rows than any right answer; a join that forgot its ON must not fill the checker's memory
RESTORE = "psql -f /workspace/restore.sql"  # puts the six tables back and keeps the learner's files

# file: the learner's query. ref: the reference query. ordered: the order matters. names: the column names the task asks
# for (None in the list: any name). wrong: (query, message) for the usual mistakes. empty: what to say when no row comes
# back. probes: (a change, message): the query must still be right after the change, which is always taken back. A message
# may be followed by a pattern: then it is only for a query whose text has it.
Q = namedtuple("Q", "file ref ordered names wrong empty probes", defaults=(False, None, (), None, ()))

# A trip that nobody has booked, for probes that need a free seat.
FREE_TRIP = "(SELECT t.id FROM trips t WHERE NOT EXISTS (SELECT 1 FROM bookings b WHERE b.trip_id = t.id) ORDER BY t.id LIMIT 1)"
SALES = "FROM bookings b JOIN trips t ON t.id = b.trip_id JOIN buses bu ON bu.id = t.bus_id"
SOLD = ("WITH sold AS (SELECT t.id, bu.seats, COUNT(b.id) AS confirmed FROM trips t JOIN buses bu ON bu.id = t.bus_id "
        "LEFT JOIN bookings b ON b.trip_id = t.id {only} GROUP BY t.id, bu.seats) SELECT COUNT(*) FROM sold WHERE {full}")
CONFIRMED, FULL = "AND b.status = 'confirmed'", "confirmed >= 0.9 * seats"
# The six tables' own column names: a learner's column with one of them is that column, and not a name of the learner's own.
COLUMNS = set("id name state from_city_id to_city_id distance_km operator kind seats route_id bus_id departs_at fare_paise phone email city_id "
              "trip_id passenger_id seat_no status booked_at amount_paise".split())
# What Postgres calls a column that has no name of its own.
NAMELESS = {"?column?", "count", "sum", "avg", "min", "max", "round", "coalesce", "case", "date", "date_trunc"}
REPORT = ("WITH t AS (SELECT route_id, COUNT(*) AS trips FROM trips t WHERE {november} GROUP BY route_id), "
          "b AS (SELECT t.route_id, COUNT(*) AS bookings, SUM(b.amount_paise) AS revenue FROM bookings b "
          "JOIN trips t ON t.id = b.trip_id WHERE {status} AND {november} GROUP BY t.route_id) "
          "SELECT r.id, f.name, c.name, t.trips, COALESCE(b.bookings, 0), COALESCE(b.revenue, 0) FROM routes r "
          "JOIN cities f ON f.id = r.from_city_id JOIN cities c ON c.id = r.to_city_id JOIN t ON t.route_id = r.id "
          "LEFT JOIN b ON b.route_id = r.id ORDER BY 6 DESC, r.id")
NOVEMBER = "t.departs_at >= '2026-11-01' AND t.departs_at < '2026-12-01'"
REPORT_LEFT = ("SELECT r.id, f.name, c.name, COUNT({trips}), COUNT({bookings}), COALESCE(SUM(b.amount_paise), 0) FROM routes r "
               "JOIN cities f ON f.id = r.from_city_id JOIN cities c ON c.id = r.to_city_id JOIN trips t ON t.route_id = r.id "
               "LEFT JOIN bookings b ON b.trip_id = t.id AND b.status = 'confirmed' WHERE " + NOVEMBER
               + " GROUP BY r.id, f.name, c.name ORDER BY 6 DESC, r.id")
ONE_JOIN_REPORT = ("SELECT r.id, f.name, c.name, COUNT({count}), COUNT(b.id), SUM(b.amount_paise) FROM routes r "
                   "JOIN cities f ON f.id = r.from_city_id JOIN cities c ON c.id = r.to_city_id "
                   "JOIN trips t ON t.route_id = r.id JOIN bookings b ON b.trip_id = t.id "
                   "WHERE b.status = 'confirmed' AND " + NOVEMBER + " GROUP BY r.id, f.name, c.name ORDER BY 6 DESC, r.id")
PER_DAY = ("SELECT t.departs_at::date, SUM(b.amount_paise), SUM(SUM(b.amount_paise)) OVER (ORDER BY {over}) FROM bookings b JOIN trips t ON t.id = "
           "b.trip_id WHERE b.status = 'confirmed'{also} GROUP BY 1")
BY_THE_MONEY = ("Your running total does not go from day to day, but from one amount of money to the next. Inside the OVER, sort by the day itself: "
                "the date of departure, written out.")
BEST = ("SELECT p.name, COUNT(*), SUM(b.amount_paise), {rank} OVER (ORDER BY SUM(b.amount_paise) DESC) FROM bookings b "
        "JOIN passengers p ON p.id = b.passenger_id {where} GROUP BY {by} ORDER BY 3 DESC{tie} LIMIT 5")
PAID_TOO = "The money of cancelled bookings is in these totals. Add up only the bookings whose status is 'confirmed'."
BEST_FIVE = BEST.format(rank="RANK()", where="WHERE b.status = 'confirmed'", by="p.id, p.name", tie=", p.id")
SAME_SPEND = ("Two passengers spent exactly the same, so they share a rank. ROW_NUMBER gives them different numbers; RANK "
              "gives them the same one.")
NOT_COUNTED = ("{was} is right today, but it does not come from counting: with one more %s for a moment, the answer should be "
               "{want}, and your query said {got}. Let COUNT(*) count the rows.")


# In Safar's data bus 1 always runs route 1, bus 2 route 2, and so on: a join on the wrong one of the two gives the right
# answer. This change puts half of the trips on another bus (half, so that the trips per bus change too).
OTHER_BUSES = "UPDATE trips SET bus_id = bus_id % 16 + 1 WHERE route_id <= 8"
BY_LUCK = ("Right today, but only by luck. In Safar's data bus 1 always runs route 1, bus 2 route 2, and so on, so bus_id and route_id "
           "hold the same number in every trip. We put half of the trips on another bus for a moment, and your answer went wrong. ")
WRONG_KEY = (OTHER_BUSES, BY_LUCK + "Look at your ON: a trip finds its bus by bus_id (t.bus_id = bu.id), and never by route_id.", r"route_id")


def by_bus(advice):
    return OTHER_BUSES, BY_LUCK + advice, r"bus_id"


# So far every booking was paid at exactly the trip's fare, so a sum of the fares gives the right answer too.
PAID_MORE = "UPDATE bookings SET amount_paise = amount_paise + 5000 WHERE id = (SELECT MIN(id) FROM bookings WHERE status = 'confirmed'{who})"
FARE_BY_LUCK = ("Right today, but only by luck: your query adds up fare_paise, the price of the trip, and so far every passenger paid "
                "exactly that. A fare can go up later, and what was paid does not change with it. Add up amount_paise, the money of "
                "the booking.")
FARE_ADDED = ("Your query adds up fare_paise, the price of a trip now. What the passengers paid stands in the bookings, and it stays the "
              "same when a fare changes: add up amount_paise.")
NOT_ADDED = ("Right today, but the money does not come from adding up: we let one passenger pay 50 rupees more for a moment, and your "
             "result did not follow. Let SUM add up amount_paise.")


def paid_more(who=""):
    """Two trial messages for one change: for a query that sums the fares, and for one with typed numbers."""
    change = PAID_MORE.format(who=who)
    return [(change, FARE_BY_LUCK, r"fare_paise"), (change, NOT_ADDED)]


def new_trip(when, route=1):
    return f"INSERT INTO trips (id, route_id, bus_id, departs_at, fare_paise) VALUES (99999001, {route}, 1, '{when}', 33000)"


NEW_BOOKING = ("INSERT INTO bookings (id, trip_id, passenger_id, seat_no, status, booked_at, amount_paise) "
               "VALUES (99999001, 99999001, 1, 1, 'confirmed', '2026-10-20 10:00', 33000)")
LONG_ROUTE = "INSERT INTO routes (id, from_city_id, to_city_id, distance_km) VALUES (99001, 1, 8, 1200)"
FEWER_SEATS = "UPDATE buses SET seats = 29 WHERE seats = 30"
VERY_LONG_ROUTE = "INSERT INTO routes (id, from_city_id, to_city_id, distance_km) VALUES (99001, 1, 8, 5000)"
SIXTH_OPERATOR = "UPDATE buses SET operator = 'Ajanta Travels' WHERE id = 16"
NEW_PASSENGER = "INSERT INTO passengers (id, name, phone, email, city_id) VALUES (99001, 'Test', '9800000000', NULL, 1)"


def free_seat(number, status):
    """One more booking, on a trip that nobody has booked."""
    return ("INSERT INTO bookings (id, trip_id, passenger_id, seat_no, status, booked_at, amount_paise) "
            f"SELECT {99999000 + number}, {FREE_TRIP}, 1, {number}, '{status}', now(), 33000")


ROUTE_ID_IN_ON = ("One of your ONs compares the city's id with the route's own id. So routes 9 to 16 find no city there, and they are gone. The two "
                  "cities of a route stand in from_city_id and to_city_id: each ON compares one of those with the id of its own city.")
EVERY_CITY = ("Every route is there eight times, once with each city, because nothing says which city belongs to one of its two ends. Each of the "
              "two joins needs a condition of its own: one with from_city_id, the other with to_city_id.")

QUERIES = {
    # chapter 1: why databases exist
    "count_cities": Q("01-why-databases/q1.sql", "SELECT COUNT(*) FROM cities",
        wrong=[("SELECT COUNT(*) FROM routes", "16 is the number of routes. The cities are in the table called cities."),
               ("SELECT COUNT(*) FROM bookings", "That is the number of bookings, the example of the lesson. The cities are in the table called cities.")],
        probes=[("INSERT INTO cities (id, name, state) VALUES (99001, 'Test city', 'Test')", NOT_COUNTED % "city")]),
    "first_trips": Q("01-why-databases/q2.sql", "SELECT id, departs_at FROM trips ORDER BY id LIMIT 5", True,
        wrong=[("SELECT id, departs_at FROM trips ORDER BY id DESC LIMIT 5",
                "These are the last five trips: DESC sorts from the highest id down. The task wants the lowest ids, lowest first."),
               ("SELECT id, departs_at FROM trips ORDER BY departs_at LIMIT 5",
                "These five are the first by the time they leave. The task wants the five lowest ids: sort by id."),
               ("SELECT id, departs_at FROM trips ORDER BY departs_at, id LIMIT 5",
                "These five are the first by the time they leave. The task wants the five lowest ids: sort by id."),
               ("SELECT id, departs_at FROM trips", "That is every trip. Keep only the first five, with LIMIT.")],
        probes=[("UPDATE trips SET departs_at = departs_at + interval '5 minutes' WHERE id = 2",
                 "Right today, but the rows do not come from the table: we let trip 2 leave five minutes later for a moment, and your list did not "
                 "follow. Let SELECT read them from trips.")]),
    # chapter 2: asking for rows
    "q_paid_coffee": Q("02-asking-for-rows/q1.sql",
        "SELECT seat_no, passenger_id FROM bookings WHERE trip_id = 42 AND status = 'confirmed' ORDER BY seat_no", True,
        wrong=[("SELECT seat_no, passenger_id FROM bookings WHERE trip_id = 42",
                "The cancelled seats of trip 42 are in your list too. Keep only the bookings whose status is 'confirmed'."),
               ("SELECT seat_no, passenger_id FROM bookings WHERE trip_id = 42 AND status = 'cancelled'",
                "These are the cancelled seats. The customer asks about the seats that are taken: status 'confirmed'."),
               ("SELECT seat_no, passenger_id FROM bookings WHERE status = 'confirmed'",
                "These are the confirmed seats of every trip. The customer asks about trip 42 only."),
               ("SELECT seat_no, passenger_id FROM bookings WHERE trip_id = 42 OR status = 'confirmed'",
                "OR keeps a row when one of the two conditions is true. Both must be true here: use AND."),
               ("SELECT seat_no, passenger_id FROM bookings WHERE trip_id = 7 AND status = 'confirmed'",
                "These are the seats of trip 7, the trip of the worked example. The customer asks about trip 42.")],
        probes=[("UPDATE bookings SET status = 'cancelled' WHERE trip_id = 42 AND seat_no = 2",
                 "Right today, but your query does not look the seats up by trip and status: with seat 2 given back for a moment, your list did not "
                 "follow. Let WHERE find the rows.")]),
    "q_count_refunds": Q("02-asking-for-rows/q2.sql", "SELECT COUNT(*) FROM bookings WHERE status = 'cancelled'",
        names=["cancelled"],
        wrong=[("SELECT COUNT(*) FROM bookings", "That counts every booking. Count only those whose status is 'cancelled'."),
               ("SELECT COUNT(*) FROM bookings WHERE status = 'confirmed'",
                "That counts the confirmed bookings. The report needs the cancelled ones.")],
        probes=[([free_seat(1, "cancelled"), free_seat(2, "confirmed")], NOT_COUNTED % "cancelled booking and one more confirmed one")]),
    # chapter 3: sorting and shaping
    "longest_routes": Q("03-sorting-and-shaping/q1.sql",
        "SELECT id, distance_km FROM routes ORDER BY distance_km DESC, id LIMIT 3", True,
        wrong=[("SELECT id, distance_km FROM routes ORDER BY distance_km DESC LIMIT 3",
                "Routes 9 and 10 are both 710 km, and your query does not say which of them comes first, so the database "
                "picked one. The task says: the lower id first. Add that second rule to ORDER BY."),
               ("SELECT id, distance_km FROM routes ORDER BY distance_km DESC, id DESC LIMIT 3",
                "The distances are right. For equal distances the task wants the lower id first, and yours has the higher one first."),
               ("SELECT id, distance_km FROM routes ORDER BY id LIMIT 3",
                "LIMIT stands in an inner query here, so it took three routes before anything was sorted: 1, 2 and 3. Sort all the routes first: "
                "ORDER BY and then LIMIT belong at the end of one and the same query.", r"\broutes\s+(?:(?:as\s+)?\w+\s+)?limit\s+\d+\s*\)"),
               ("SELECT id, distance_km FROM routes ORDER BY id LIMIT 3",
                "These are simply the first three routes of the table. Nothing in your query sorts them: ORDER BY comes in front of LIMIT.",
                r"^(?!.*\border\s+by\b)"),
               ("SELECT id, distance_km FROM routes ORDER BY id LIMIT 3",
                "Your first rule is the id, so these are simply routes 1, 2 and 3. No two routes share an id, and so the distance never decides "
                "anything. The distance comes first in ORDER BY, and the id after it, as the second rule.",
                r"order\s+by\s+(?:(?:\w+\.)?id|1)\b"),
               ("SELECT id, distance_km FROM routes ORDER BY id DESC LIMIT 3",
                "Your first rule is the id, so these are simply the routes with the highest ids. No two routes share an id, and so the distance "
                "never decides anything. The distance comes first in ORDER BY, and the id after it, as the second rule.",
                r"order\s+by\s+(?:(?:\w+\.)?id|1)\b"),
               ("SELECT id, distance_km FROM routes ORDER BY distance_km LIMIT 3",
                "These are short routes: without DESC, ORDER BY starts with the smallest. The task wants the longest."),
               ("SELECT id, distance_km FROM routes WHERE distance_km >= 710",
                "Four rows: routes 9 and 10 are equally long, 710 km, and your query keeps both. The task wants exactly three routes. Sort by the "
                "distance and then by the id, and keep the first three of that list with LIMIT."),
               ("SELECT MIN(id), distance_km FROM routes GROUP BY distance_km ORDER BY distance_km DESC LIMIT 3",
                "Each distance is there only once, so route 16 is missing: it is as long as route 15, and both belong in the list. Take every route "
                "by itself, without GROUP BY and without DISTINCT."),
               ("SELECT id, distance_km FROM routes ORDER BY distance_km, id LIMIT 3",
                "These are the shortest routes: without DESC, ORDER BY starts with the smallest. The task wants the longest."),
               ("SELECT id, distance_km FROM routes", "That is every route. Keep only the first three, with LIMIT.")],
        probes=[("UPDATE routes SET distance_km = distance_km WHERE id IN (9, 15)",
                 "Your three routes are right today, but only by luck: some routes are equally long, and your ORDER BY does "
                 "not say which comes first. Add the second rule from the task: the lower id first."),
                (["INSERT INTO routes (id, from_city_id, to_city_id, distance_km) VALUES (99001, 8, 1, 1200)",
                  "INSERT INTO routes (id, from_city_id, to_city_id, distance_km) VALUES (99002, 1, 8, 1200)"],
                 "Right today, but only by luck. Your second rule is about a city, and the task asks for the lower id of the route. We added two "
                 "equally long routes for a moment, and yours came in the other order.", r"order\s+by[^;]*_city_id"),
                (LONG_ROUTE, "Right for today's routes only. We added a longer one for a moment, and it did not come up in your list. Do not type "
                 "ids or distances: ORDER BY and LIMIT find the three longest routes each time.")]),
    "distinct_operators": Q("03-sorting-and-shaping/q2.sql", "SELECT DISTINCT operator FROM buses ORDER BY operator", True,
        wrong=[("SELECT operator FROM buses",
                "DISTINCT stands behind the column here, and there it is only a new name for it. It belongs right after SELECT, in front of the "
                "column.",
                r"\boperator\s+(?:as\s+)?distinct\b"),
               ("SELECT operator FROM buses",
                "Every bus gave its operator's name, so the names repeat. Each name should come once: that is what DISTINCT does."),
               ("SELECT COUNT(DISTINCT operator) FROM buses",
                "That is how many operators there are. The task asks for their names, each in a row of its own.")],
        probes=[(SIXTH_OPERATOR, "Right for today's five operators only. We gave one bus to a sixth one for a moment, and your list was no longer "
                 "right. Let SELECT DISTINCT find the names in buses: no typed names, no ids and no LIMIT.")]),
    # chapter 4: text, numbers, dates and NULL
    "night_trips": Q("04-text-dates-null/q1.sql",
        "SELECT id, departs_at FROM trips WHERE departs_at >= '2026-11-15 21:00' AND departs_at < '2026-11-16' "
        "ORDER BY departs_at, id", True,
        wrong=[("SELECT id, departs_at FROM trips WHERE departs_at >= '2026-11-15 21:00'",
                "That is every trip from 21:00 on 15 November on, the following days too. Say where the 15th ends as well."),
               ("SELECT id, departs_at FROM trips WHERE departs_at >= '2026-11-15' AND departs_at < '2026-11-16'",
                "That is the whole of 15 November. The task wants only the trips that leave at 21:00 or later."),
               ("SELECT id, departs_at FROM trips WHERE departs_at >= '2026-11-15 09:00' AND departs_at < '2026-11-16'",
                "Your list begins at 9 in the morning. 9 in the evening is 21:00 on a 24-hour clock."),
               ("SELECT id, departs_at FROM trips WHERE departs_at >= '2026-11-15 22:00' AND departs_at < '2026-11-16'",
                "The three trips at 21:30 are missing. The hour of every moment from 21:00 to 21:59 is 21, so it has to be 21 or more, and not more "
                "than 21."),
               ("SELECT id, departs_at FROM trips WHERE departs_at >= '2026-11-15 21:00' AND departs_at < '2026-11-15 22:00'",
                "These are only the trips from 21:00 to 21:59. Later buses of that day belong in the list, too."),
               ("SELECT id, departs_at FROM trips WHERE extract(hour FROM departs_at) >= 21",
                "These are the night trips of the whole month. The task wants only those of 15 November.")],
        empty="No trip matches. A text with only a date, '2026-11-15', means exactly midnight. A stretch of time needs two limits: "
              "from when, and until when.",
        probes=[(new_trip("2026-11-15 21:00"),
                 "Right for today's trips, but a bus that leaves at exactly 21:00 would be missing from your list. "
                 "\"At 21:00 or later\" includes 21:00 itself."),
                (new_trip("2026-11-16 00:00"),
                 "Right for today's trips, but a bus that leaves at midnight, 00:00 on 16 November, would be in your list. "
                 "That is the next day: your range must stop just before it."),
                (new_trip("2026-12-15 22:00"),
                 "Right for today's trips, but a bus on 15 December would be in your list too. Compare with the complete date.")]),
    "missing_emails": Q("04-text-dates-null/q2.sql", "SELECT COUNT(*) FROM passengers WHERE email IS NULL",
        wrong=[("SELECT COUNT(email) FROM passengers",
                "That counts the passengers who do have an email. The team wants the others."),
               ("SELECT COUNT(*) FROM passengers", "That counts every passenger. Count only those whose email is missing."),
               ("SELECT COUNT(email) FROM passengers WHERE email IS NULL",
                "Your WHERE is right: it keeps the passengers without an email. But COUNT(email) counts only the emails that are there, "
                "and these passengers have none, so it says 0. Count the rows instead, with COUNT(*).",
                r"count\s*\(\s*(\w+\.)?email\s*\).*\bis\s+null\b"),
               ("SELECT COUNT(*) FROM passengers WHERE email = ''",
                "'NULL' in quotes is a text of four letters, and no passenger has that as email. A missing email is NULL, without quotes, and it has "
                "its own test: IS NULL.", r"'\s*null\s*'"),
               ("SELECT COUNT(*) FROM passengers WHERE email = ''",
                "No passenger has an empty text as email. A missing email is NULL, and NULL has its own test: IS NULL.", r"''"),
               ("SELECT COUNT(*) FROM passengers WHERE email = ''",
                "Your query counts nobody. A missing email is NULL, and a comparison with NULL is never true, also with a NOT in front of it. NULL "
                "has its own test: IS NULL.")],
        probes=[("INSERT INTO passengers (id, name, phone, email, city_id) VALUES (99002, 'Test', '9800000000', NULL, 1), "
                 "(99003, 'Test', '9800000001', 'test@example.com', 1)", NOT_COUNTED % "passenger without an email and one more with an email")]),
    # chapter 5: joins
    "route_names": Q("05-joins/q1.sql",
        "SELECT r.id, f.name, t.name FROM routes r JOIN cities f ON f.id = r.from_city_id "
        "JOIN cities t ON t.id = r.to_city_id ORDER BY r.id", True, [None, "from_city", "to_city"],
        wrong=[("SELECT r.id, c.name, c.name FROM routes r JOIN cities c ON c.id = r.from_city_id",
                "Both names are the city where the route starts. The city it goes to needs a join of its own, with its own "
                "alias, on to_city_id."),
               ("SELECT r.id, c.name, c.name FROM routes r JOIN cities c ON c.id = r.to_city_id",
                "Both names are the city the route goes to. The city where it starts needs a join of its own, with its own "
                "alias, on from_city_id."),
               ("SELECT r.id, t.name, f.name FROM routes r JOIN cities f ON f.id = r.from_city_id JOIN cities t ON t.id = r.to_city_id",
                "The two cities are swapped: route 1 starts in Pune and goes to Mumbai. from_city_id is where a route starts."),
               ("SELECT r.id, c.name, c.name FROM routes r JOIN cities c ON c.id = r.from_city_id OR c.id = r.to_city_id",
                "Every route is there twice, once with each of its cities, because one join with OR matches both. Both names belong in one row: "
                "join cities two times, each time with an alias and an ON of its own."),
               ("SELECT id, c.name, c.name FROM routes JOIN cities c USING (id)",
                "Here every route gets the city that has the same id as the route itself: route 1 gets city 1, and routes 9 to 16 find none. The "
                "cities of a route stand in from_city_id and to_city_id. Compare those two with the city's id, each in an ON of its own."),
               ("SELECT r.id, f.name, t.name FROM routes r JOIN cities f ON f.id = r.id JOIN cities t ON t.id = r.to_city_id", ROUTE_ID_IN_ON),
               ("SELECT r.id, f.name, t.name FROM routes r JOIN cities f ON f.id = r.from_city_id JOIN cities t ON t.id = r.id", ROUTE_ID_IN_ON),
               ("SELECT r.id, f.name, t.name FROM routes r JOIN cities f ON f.id = r.from_city_id CROSS JOIN cities t", EVERY_CITY),
               ("SELECT r.id, f.name, t.name FROM routes r JOIN cities t ON t.id = r.to_city_id CROSS JOIN cities f", EVERY_CITY)],
        empty="No rows. Look at each ON. One join cannot match from_city_id and to_city_id together: no route starts and ends in the same city. "
              "So join cities two times, and let each ON use the alias of its own join.",
        probes=[(LONG_ROUTE, "Right for today's 16 routes only. We added one for a moment, and your list was no longer right. The task asks for "
                 "every route: no LIMIT, no condition on the id, and no typed rows."),
                ("UPDATE cities SET name = 'Test city' WHERE id = 1",
                 "Right today, but the names do not all come from the table cities. We gave Pune another name for a moment, and your list still said "
                 "Pune. Let both joins read the names.")]),
    "never_booked": Q("05-joins/q2.sql",
        "SELECT p.id, p.name FROM passengers p LEFT JOIN bookings b ON b.passenger_id = p.id WHERE b.id IS NULL ORDER BY p.id",
        True,
        wrong=[("SELECT p.id, p.name FROM passengers p LEFT JOIN bookings b ON b.passenger_id = p.id AND b.status = 'confirmed' "
                "WHERE b.id IS NULL",
                "Your list also has passengers who booked and cancelled later. They did book. Leave the status out: you are "
                "looking for passengers without any booking."),
               ("SELECT p.id, p.name FROM passengers p LEFT JOIN bookings b ON b.passenger_id = p.id",
                "Your join is right: it keeps everybody, the passengers without a booking too. Now keep only those. They have NULL on the booking's "
                "side, and a WHERE can ask for that."),
               ("SELECT p.id, p.name FROM passengers p JOIN bookings b ON b.passenger_id = p.id",
                "These are the passengers who did book, one row for each booking. The task wants the others: those with NULL on the booking's side."),
               ("SELECT id, name FROM passengers",
                "That is every passenger. In the ON, IS NULL only decides which bookings match, and the LEFT JOIN keeps everybody. The test belongs in a "
                "WHERE, after the join.", r"\bis\s+null\b"),
               ("SELECT id, name FROM passengers", "That is every passenger. Keep only those who have no booking.")],
        empty=[("No rows. The inner query returns the ids of the bookings, and a booking's id says nothing about a passenger. Who booked stands in "
                "the column passenger_id.", r"\(\s*select\s+(?:distinct\s+)?(?:\w+\.)?id\s+from\s+(?:public\.)?bookings\b"),
               ("No rows. After a LEFT JOIN, a passenger without a booking still has one row, with NULL on the booking's side, and COUNT(*) counts "
                "that row, too. COUNT with a column of bookings does not count a NULL, so it gives 0.", r"\bhaving\s+count\s*\(\s*\*\s*\)"),
               ("No rows. The query inside NOT EXISTS is the same for every passenger, because it never looks at the passenger outside. It has to "
                "ask for bookings of that one passenger: compare passenger_id with the id of the passenger outside.", r"\bnot\s+exists\b"),
               ("No rows. Every passenger has an id, so that one is never NULL. The NULLs stand on the booking's side: test a column of bookings.",
                r"\bpassengers\s+(?:as\s+)?(\w+)\b.*\bwhere\s+\1\.id\s+is\s+null\b|\bwhere\s+passengers\.id\s+is\s+null\b"),
               ("No rows. Does your join keep a passenger who has no booking? A plain JOIN drops them. LEFT JOIN keeps every row of the table in "
                "front of it, so passengers must stand there, and the ON compares the booking's passenger_id with the passenger's id. Then such a "
                "passenger has NULL on the booking's side.",)],
        probes=[(NEW_PASSENGER,
                 "Right today, but a new passenger who has not booked yet does not show up in your list. Let the query find "
                 "them, with a LEFT JOIN from passengers to bookings.")]),
    # chapter 6: totals
    "q_revenue_by_outlet": Q("06-totals/q1.sql",
        f"SELECT bu.operator, SUM(b.amount_paise) {SALES} WHERE b.status = 'confirmed' GROUP BY bu.operator ORDER BY 2 DESC",
        True, ["operator", "revenue_paise"],
        wrong=[(f"SELECT bu.operator, SUM(b.amount_paise) {SALES} GROUP BY bu.operator", PAID_TOO),
               (f"SELECT bu.operator, SUM(b.amount_paise) {SALES} WHERE b.status = 'confirmed' GROUP BY bu.id, bu.operator",
                "That is one row for each bus. Finance wants one row for each operator: group by the operator alone."),
               (f"SELECT bu.operator, COUNT(*) {SALES} WHERE b.status = 'confirmed' GROUP BY bu.operator",
                "That is the number of bookings. Revenue is money: add up amount_paise with SUM."),
               (f"SELECT bu.operator, SUM(t.fare_paise) {SALES} WHERE b.status = 'confirmed' GROUP BY bu.operator", FARE_ADDED),
               (f"SELECT bu.operator, SUM(b.amount_paise) / 100 {SALES} WHERE b.status = 'confirmed' GROUP BY bu.operator",
                "These are rupees. The column is called revenue_paise, and finance wants paise: leave the division out."),
               (f"SELECT bu.operator, AVG(b.amount_paise) {SALES} WHERE b.status = 'confirmed' GROUP BY bu.operator",
                "That is what one booking brings on average. Revenue is all the money together: add it up with SUM."),
               ("SELECT bu.operator, SUM(b.amount_paise) FROM bookings b CROSS JOIN buses bu WHERE b.status = 'confirmed' GROUP BY bu.operator",
                "Every bus was given the money of every trip, so these totals are far too big. Look at the ON of buses: it has to compare the bus's "
                "id with the bus_id of the trip."),
               ("SELECT bu.operator, SUM(b.amount_paise) FROM bookings b JOIN trips t ON t.id = b.id JOIN buses bu ON bu.id = t.bus_id "
                "WHERE b.status = 'confirmed' GROUP BY bu.operator",
                "Your ON compares the trip's id with the booking's own id. Those two numbers have nothing to do with each other. A booking names its "
                "trip in trip_id."),
               ("SELECT bu.operator, SUM(b.amount_paise) FROM bookings b JOIN trips t ON t.id = b.trip_id JOIN buses bu ON bu.id = t.id "
                "WHERE b.status = 'confirmed' GROUP BY bu.operator",
                "Your ON compares the bus's id with the trip's own id. Those two numbers have nothing to do with each other. A trip names its bus in "
                "bus_id.")],
        probes=[WRONG_KEY, *paid_more()]),
    "q_top_item": Q("06-totals/q2.sql",
        "SELECT t.route_id, COUNT(*) FROM bookings b JOIN trips t ON t.id = b.trip_id WHERE b.status = 'confirmed' "
        "GROUP BY t.route_id ORDER BY 2 DESC LIMIT 1", True,
        wrong=[("SELECT t.route_id, COUNT(*) FROM bookings b JOIN trips t ON t.id = b.trip_id GROUP BY t.route_id ORDER BY 2 DESC LIMIT 1",
                "The route is right, but its number counts cancelled bookings too. Count only the confirmed ones."),
               ("SELECT t.route_id, COUNT(*) FROM bookings b JOIN trips t ON t.id = b.trip_id WHERE b.status = 'confirmed' "
                "GROUP BY t.route_id ORDER BY 2 LIMIT 1",
                "That is the quietest route: without DESC, the smallest count comes first."),
               ("SELECT t.route_id, COUNT(*) FROM bookings b JOIN trips t ON t.id = b.trip_id WHERE b.status = 'confirmed' GROUP BY t.route_id",
                "That is every route with its count. Keep only the top one: sort by the count, then LIMIT."),
               ("SELECT t.route_id, COUNT(*) FROM trips t GROUP BY t.route_id ORDER BY 2 DESC LIMIT 1",
                "That counts trips. Busiest means the most confirmed bookings, so the bookings have to be joined in."),
               ("SELECT t.route_id, SUM(b.amount_paise) FROM bookings b JOIN trips t ON t.id = b.trip_id WHERE b.status = 'confirmed' "
                "GROUP BY t.route_id ORDER BY 2 DESC LIMIT 1",
                "That is the route that earned the most money. Busiest means the most confirmed bookings: count them."),
               ("SELECT t.route_id, COUNT(*) FROM bookings b JOIN trips t ON t.id = b.trip_id WHERE b.status = 'confirmed' "
                "GROUP BY t.route_id ORDER BY 1 DESC LIMIT 1",
                "Your list is sorted by the route's number, so its first row is only the route with the highest number. Sort by the count, the "
                "largest first.", r"order\s+by"),
               ("SELECT t.route_id, COUNT(*) FROM bookings b JOIN trips t ON t.id = b.trip_id WHERE b.status = 'confirmed' "
                "GROUP BY t.route_id ORDER BY 1 LIMIT 1",
                "Your list is sorted by the route's number, so its first row is only the route with the lowest number. Sort by the count, the "
                "largest first.", r"order\s+by")],
        probes=[by_bus("The task asks for the busiest route: group by route_id, not by bus_id."),
                ("UPDATE bookings SET status = 'cancelled' WHERE trip_id IN (SELECT id FROM trips WHERE route_id = 8)",
                 "Route {was} is right today, but your query does not find it by counting: with all bookings of route {was} cancelled for a "
                 "moment, the busiest route is {want}, and your query said {got}. Let it count the bookings of every route, sort, and "
                 "keep the first.")]),
    # chapter 7: subqueries and CTEs
    "above_average": Q("07-subqueries-and-ctes/q1.sql",
        "SELECT id, distance_km FROM routes WHERE distance_km > (SELECT AVG(distance_km) FROM routes) ORDER BY id", True,
        wrong=[("SELECT id, distance_km FROM routes WHERE distance_km < (SELECT AVG(distance_km) FROM routes)",
                "These are the routes that are shorter than the average. The task wants the longer ones."),
               ("SELECT id, distance_km FROM routes", "That is every route. Keep those whose distance is above the average.")],
        empty="No route passes your condition. Compare each distance with the average of all routes, and let a query of its own, in brackets, work "
              "that average out. (HAVING does not help here: with GROUP BY id every group is one route, and its average is its own distance.)",
        probes=[("INSERT INTO routes (id, from_city_id, to_city_id, distance_km) SELECT 99001, 1, 8, ROUND(AVG(distance_km)) FROM routes",
                 "Right today, but only by luck: no route is exactly as long as the average. We added one for a moment, and it came up in your list. "
                 "It is not longer than the average. Compare without the = sign.", r">=|<="),
                (VERY_LONG_ROUTE, "Right today, but only by luck. With DISTINCT, the average takes each distance once, although two routes share it. "
                 "We added one very long route for a moment, and your average moved too far. Every route counts: leave DISTINCT out.",
                 r"\bdistinct\b"),
                (VERY_LONG_ROUTE, "Right today, but only by luck. Yours is the average of the trips: a route counts as often as it runs, and a new "
                 "one does not count at all. We added one very long route for a moment, and your average did not move. Take the average of the table "
                 "routes alone.", r"\btrips\b"),
                (VERY_LONG_ROUTE, "Right today, but your query does not work out the average of all routes. We added one very long route for a "
                 "moment: the average moved, and your list was no longer right. Did you type the number? Let a subquery work out AVG(distance_km) "
                 "from the table routes each time.")]),
    "almost_full": Q("07-subqueries-and-ctes/q2.sql", SOLD.format(only=CONFIRMED, full=FULL),
        wrong=[(SOLD.format(only="", full=FULL),
                "That counts cancelled seats as sold, so the buses look fuller than they were. Count only confirmed bookings."),
               (SOLD.format(only=CONFIRMED, full="confirmed > 0.9 * seats"),
                "Close: a bus that is exactly 90% full is missing. \"At least\" includes the 90% itself, so use >=."),
               (SOLD.format(only=CONFIRMED, full="confirmed / seats >= 0.9"),
                "confirmed / seats divides whole numbers, so 28 / 30 gives 0 (chapter 3). Compare confirmed with 0.9 * seats instead."),
               (SOLD.format(only=CONFIRMED, full="true"), "That counts every trip. Keep only those at least 90% full."),
               (SOLD.format(only=CONFIRMED, full="false"),
                "0: no trip passes your condition. A trip is at least 90% full when its confirmed bookings are at least 0.9 times the seats of its "
                "bus."),
               (SOLD.format(only=CONFIRMED, full="confirmed >= seats * 90 / 100"),
                "For a bus with 45 seats the limit is 40.5 bookings. Yours is 40: it has lost what stands behind the point, as in every division of "
                "whole numbers (chapter 3). And 40 of 45 is only 89%. Multiply the seats by 0.9, and round nothing."),
               (SOLD.format(only=CONFIRMED, full=FULL + " AND confirmed < seats"),
                "The trips that were completely full are missing. They were at least 90% full, too."),
               (SOLD.format(only=CONFIRMED, full=FULL).replace("SELECT COUNT(*)", "SELECT SUM(confirmed)"),
                "That adds up the passengers of these trips. The task asks how many trips they are: the main query counts rows, with COUNT(*)."),
               (SOLD.replace("COUNT(b.id)", "COUNT(DISTINCT b.passenger_id)").format(only=CONFIRMED, full=FULL),
                "Your step counts every passenger once, although some booked two seats on the same trip. Each confirmed booking is a seat that is "
                "taken: count the bookings, without DISTINCT."),
               (SOLD.replace("bu.id = t.bus_id", "bu.id = t.id").format(only=CONFIRMED, full=FULL),
                "Your ON compares the bus's id with the trip's own id. Those two numbers have nothing to do with each other. A trip names its bus in "
                "bus_id."),
               (SOLD.replace("bu.id = t.bus_id", "true").format(only=CONFIRMED, full=FULL),
                "Your first step pairs every trip with every bus. Look at the ON of buses: it has to compare the bus's id with the bus_id of the "
                "trip.")],
        probes=[("UPDATE bookings SET status = 'cancelled' WHERE trip_id = (SELECT b.trip_id FROM bookings b JOIN trips t ON t.id = b.trip_id "
                 "JOIN buses bu ON bu.id = t.bus_id WHERE b.status = 'confirmed' GROUP BY b.trip_id, bu.seats "
                 "HAVING COUNT(*) >= 0.95 * bu.seats ORDER BY b.trip_id LIMIT 1)",
                 "{was} is right today, but it does not come from counting: with one full trip cancelled for a moment, the answer "
                 "should be {want}, and your query said {got}. Let the query count the trips."),
                WRONG_KEY,
                (FEWER_SEATS, "Right today, but only by luck. We gave the buses with 30 seats only 29 for a moment, and your query then counted "
                 "trips with 26 passengers. 26 of 29 is 89.7%, and that is not yet 90%. Compare without ROUND.", r"\bround\b"),
                (FEWER_SEATS, "{was} is right today, but the numbers of seats in your query are typed. We gave the buses with 30 seats only 29 for a "
                 "moment: the answer should be {want}, and your query said {got}. Work the limit out from the column seats.")]),
    # chapter 8: window functions
    "rank_operators": Q("08-window-functions/q1.sql",
        "SELECT bu.operator, SUM(b.amount_paise), RANK() OVER (ORDER BY SUM(b.amount_paise) DESC) "
        f"{SALES} WHERE b.status = 'confirmed' GROUP BY bu.operator ORDER BY 3", True, ["operator", "revenue_paise", "rank"],
        wrong=[(f"SELECT bu.operator, SUM(b.amount_paise), RANK() OVER (ORDER BY SUM(b.amount_paise)) {SALES} "
                "WHERE b.status = 'confirmed' GROUP BY bu.operator",
                "Rank 1 went to the operator with the least revenue. Inside the OVER, sort the revenue from the largest down."),
               (f"SELECT bu.operator, SUM(b.amount_paise), RANK() OVER () {SALES} WHERE b.status = 'confirmed' GROUP BY bu.operator",
                "Every operator has rank 1. PARTITION BY gives each of them a window of its own, and there it is alone. A league table is one window "
                "with all of them in it: leave PARTITION BY out, and sort inside the OVER.", r"partition\s+by"),
               (f"SELECT bu.operator, SUM(b.amount_paise), RANK() OVER () {SALES} WHERE b.status = 'confirmed' GROUP BY bu.operator",
                "Every operator has rank 1, because for your OVER they are all equal. Inside it, say what to sort by: the sum of the money itself, "
                "from the largest down. (A name in single quotes is only a text, and it is the same in every row.)"),
               (f"SELECT bu.operator, SUM(b.amount_paise), RANK() OVER (ORDER BY SUM(b.amount_paise) DESC) {SALES} GROUP BY bu.operator", PAID_TOO),
               (f"SELECT bu.operator, SUM(t.fare_paise), RANK() OVER (ORDER BY SUM(t.fare_paise) DESC) {SALES} "
                "WHERE b.status = 'confirmed' GROUP BY bu.operator", FARE_ADDED),
               (f"SELECT bu.operator, SUM(b.amount_paise), RANK() OVER (ORDER BY SUM(b.amount_paise) DESC) {SALES} "
                "WHERE b.status = 'confirmed' GROUP BY bu.id, bu.operator",
                "That is one row for each bus. The league table has one row for each operator: group by the operator alone."),
               (f"SELECT bu.operator, SUM(b.amount_paise), RANK() OVER (ORDER BY bu.operator) {SALES} WHERE b.status = 'confirmed' GROUP BY "
                "bu.operator",
                "Your ranks go by the name, from A to Z. Inside the OVER, sort by the sum of the money, from the largest down."),
               (f"SELECT bu.operator, SUM(b.amount_paise), RANK() OVER (ORDER BY COUNT(*) DESC) {SALES} WHERE b.status = 'confirmed' GROUP BY "
                "bu.operator",
                "Rank 1 went to the operator with the most bookings. The task ranks by the money: inside the OVER, sort by the sum of "
                "amount_paise.")],
        probes=[WRONG_KEY, *paid_more(),
                (SIXTH_OPERATOR, "Right today, but only by luck. NTILE(5) divides the rows into five groups, and with five operators each group has "
                 "one row. We gave one bus to a sixth operator for a moment, and then two of them were number 1. RANK() counts who is ahead.",
                 r"\bntile\b"),
                (SIXTH_OPERATOR, "Right for today's five operators only. We gave one bus to a sixth one for a moment, and your league table was no "
                 "longer right. It has a row for every operator: no LIMIT, and no typed names.")]),
    "running_total": Q("08-window-functions/q2.sql",
        "SELECT t.departs_at::date, SUM(b.amount_paise), SUM(SUM(b.amount_paise)) OVER (ORDER BY t.departs_at::date) "
        "FROM bookings b JOIN trips t ON t.id = b.trip_id WHERE b.status = 'confirmed' GROUP BY 1 ORDER BY 1",
        True, ["day", "revenue_paise", "running_total"],
        wrong=[("SELECT t.departs_at::date, SUM(b.amount_paise), SUM(SUM(b.amount_paise)) OVER (ORDER BY t.departs_at::date) "
                "FROM bookings b JOIN trips t ON t.id = b.trip_id GROUP BY 1", PAID_TOO),
               ("SELECT t.departs_at::date, SUM(b.amount_paise), SUM(SUM(b.amount_paise)) OVER () "
                "FROM bookings b JOIN trips t ON t.id = b.trip_id WHERE b.status = 'confirmed' GROUP BY 1",
                "Every row shows the total of the whole month. To grow day by day, the window needs an ORDER BY inside the OVER, with the date itself."),
               ("SELECT t.departs_at::date, SUM(b.amount_paise), SUM(b.amount_paise) FROM bookings b JOIN trips t ON t.id = b.trip_id "
                "WHERE b.status = 'confirmed' GROUP BY 1",
                "Your running total is only the day's own revenue, in every row. It has to add up all the days so far: a SUM around the day's SUM, and an "
                "ORDER BY with the date inside the OVER. (PARTITION BY the date starts again on each day.)"),
               ("SELECT b.booked_at::date, SUM(b.amount_paise), SUM(SUM(b.amount_paise)) OVER (ORDER BY b.booked_at::date) "
                "FROM bookings b WHERE b.status = 'confirmed' GROUP BY 1",
                "These are the days on which people booked. The task wants the day the trip leaves: departs_at."),
               ("SELECT t.departs_at, SUM(b.amount_paise), SUM(SUM(b.amount_paise)) OVER (ORDER BY t.departs_at) "
                "FROM bookings b JOIN trips t ON t.id = b.trip_id WHERE b.status = 'confirmed' GROUP BY 1",
                "That is one row for each departure time. The task wants one row for each day: departs_at::date is the day without the time."),
               ("SELECT t.departs_at::date, SUM(t.fare_paise), SUM(SUM(t.fare_paise)) OVER (ORDER BY t.departs_at::date) "
                "FROM bookings b JOIN trips t ON t.id = b.trip_id WHERE b.status = 'confirmed' GROUP BY 1", FARE_ADDED),
               (PER_DAY.format(over="t.departs_at::date DESC", also=""),
                "Your running total goes backwards: it begins on 30 November. Inside the OVER the days have to go upwards, so leave DESC out there."),
               (PER_DAY.format(over="SUM(b.amount_paise) DESC", also=""), BY_THE_MONEY),
               (PER_DAY.format(over="SUM(b.amount_paise)", also=""), BY_THE_MONEY),
               (PER_DAY.format(over="t.departs_at::date", also=" AND t.departs_at <= '2026-11-30'"),
                "30 November is missing. A date alone means the first moment of that day, midnight (chapter 4), so your condition leaves out every "
                "trip of the last day. Ask for departs_at < '2026-12-01'.")],
        probes=paid_more()),
    # chapter 14: capstone
    "monthly_report": Q("14-capstone/q1.sql", REPORT.format(november=NOVEMBER, status="b.status = 'confirmed'"),
        True, [None, "from_city", "to_city", "trips", "bookings", "revenue_paise"],
        wrong=[(ONE_JOIN_REPORT.format(count="*"),
                "The trips column counts bookings: after the join there is one row for each booking, not for each trip. Count "
                "the trips in a step of their own."),
               (ONE_JOIN_REPORT.format(count="DISTINCT t.id"),
                "Trips that nobody booked are missing from your trips column: the inner join with bookings drops them. Count "
                "the trips in a step of their own."),
               (REPORT_LEFT.format(trips="*", bookings="b.id"),
                "The trips column counts bookings: after the join there is one row for each booking, not for each trip. Count "
                "the trips in a step of their own."),
               (REPORT_LEFT.format(trips="DISTINCT t.id", bookings="*"),
                "Your bookings column counts rows, and a trip that nobody booked has a row too, with NULLs on the side of the booking. COUNT(b.id) "
                "counts only the bookings that are there."),
               (REPORT.format(november=NOVEMBER, status="b.status = 'confirmed'").replace("f.name, c.name", "c.name, f.name"),
                "The two cities are swapped: route 16 starts in Bengaluru and goes to Pune. from_city_id is where a route starts."),
               (REPORT.format(november=NOVEMBER.replace("12-01", "11-30"), status="b.status = 'confirmed'"),
                "The trips of 30 November are missing. A text with only a date, '2026-11-30', means the first moment of that day, midnight. November "
                "goes on until December begins: departs_at < '2026-12-01'."),
               (REPORT.format(november="true", status="b.status = 'confirmed'"),
                "Trips outside November are in your report. Trip 481, for example, leaves on 1 December."),
               (REPORT.format(november=NOVEMBER, status="true"),
                "Cancelled bookings are in your report. Count only the confirmed ones, and only their money."),
               (REPORT.format(november=NOVEMBER, status="b.status = 'confirmed'").replace("SUM(b.amount_paise)", "SUM(t.fare_paise)"), FARE_ADDED)],
        probes=[by_bus("The report is about routes: count and match the trips by route_id, never by bus_id."),
                *paid_more(),
                ([new_trip("2026-12-05 09:00"), NEW_BOOKING],
                 "Right for today's trips, but a trip on 5 December would be counted too. The report is about November only: "
                 "departs_at needs an upper limit, in both steps."),
                ([new_trip("2026-10-31 09:00"), NEW_BOOKING],
                 "Right for today's trips, but a trip on 31 October would be counted too. The report is about November only: "
                 "departs_at needs a lower limit as well as an upper one, in both steps."),
                ([new_trip("2026-12-01 00:00"), NEW_BOOKING],
                 "Right for today's trips, but a bus that leaves at midnight, 00:00 on 1 December, would be counted too. That is the next month: the "
                 "range must stop just before it, with < and not with <= or BETWEEN, in both steps."),
                ([new_trip("2025-11-20 09:00"), NEW_BOOKING],
                 "Right for today's trips, but a trip in November 2025 would be counted too. Compare with complete dates, the year too, in both steps."),
                (["INSERT INTO routes (id, from_city_id, to_city_id, distance_km) VALUES (99001, 1, 8, 1200)",
                  new_trip("2026-11-20 09:00", route=99001)],
                 "Right for today's routes, but a route that ran in November without a single confirmed booking must be in the "
                 "report too, with 0 bookings and 0 revenue. LEFT JOIN keeps such a route, and COALESCE turns its NULLs into 0."),
                ("INSERT INTO routes (id, from_city_id, to_city_id, distance_km) VALUES (99001, 1, 8, 1200)",
                 "Right for today's routes, but a route that ran no trip at all in November would stand in your report too. The report has one row "
                 "for every route that ran: keep only the routes that your step with the trips knows, with a plain JOIN."),
                (["INSERT INTO routes (id, from_city_id, to_city_id, distance_km) SELECT 99010 - n, 1, 8, 1200 FROM generate_series(1, 8) AS n",
                  "INSERT INTO trips (id, route_id, bus_id, departs_at, fare_paise) SELECT 99999000 + n, 99010 - n, 1, '2026-11-20 09:00', 33000 "
                  "FROM generate_series(1, 8) AS n"],
                 "Right today, but only by luck: when two routes earn the same, your ORDER BY does not say which one comes first. Add the second "
                 "rule from the task: the lower route id first.")]),
    "top_passengers": Q("14-capstone/q2.sql", BEST.format(rank="RANK()", where="WHERE b.status = 'confirmed'", by="p.id, p.name", tie=", p.id"),
        True, ["name", "trips", "spent_paise", "rank"],
        wrong=[(BEST.format(rank="RANK()", where="WHERE b.status = 'confirmed'", by="p.name", tie=""),
                "Different passengers can have the same name, and your groups put them together. Group by the passenger's id as well."),
               (BEST.format(rank="RANK()", where="", by="p.id, p.name", tie=", p.id"), PAID_TOO),
               (BEST.format(rank="ROW_NUMBER()", where="WHERE b.status = 'confirmed'", by="p.id, p.name", tie=", p.id"),
                "Two passengers spent exactly the same, so they share a rank. Your RANK gives them two different ones, because its OVER has a second "
                "rule, and with that no two rows are equal any more. Inside the OVER, sort by the spend alone. The id belongs in the last ORDER BY.",
                r"^(?!.*row_number).*\brank\s*\("),
               (BEST.format(rank="ROW_NUMBER()", where="WHERE b.status = 'confirmed'", by="p.id, p.name", tie=", p.id"), SAME_SPEND),
               (BEST.format(rank="ROW_NUMBER()", where="WHERE b.status = 'confirmed'", by="p.id, p.name", tie=""), SAME_SPEND),
               (BEST_FIVE.replace(" LIMIT 5", ""), "That is every customer. Keep only the first five, with LIMIT."),
               (BEST_FIVE.replace("COUNT(*)", "COUNT(DISTINCT b.trip_id)"),
                "The column trips has their confirmed bookings. COUNT(DISTINCT trip_id) counts a trip only once, although a passenger may have "
                "booked two seats on it."),
               (BEST_FIVE.replace("SUM(b.amount_paise) DESC", "COUNT(*) DESC").replace("ORDER BY 3", "ORDER BY 2"),
                "These are the customers with the most trips. The task asks who spent the most money."),
               (BEST_FIVE.replace(" DESC", ""),
                "These are the customers who spent the least: without DESC, ORDER BY starts with the smallest."),
               (BEST_FIVE.replace("ORDER BY 3 DESC", "ORDER BY 3"),
                "These are the customers who spent the least. The last ORDER BY needs a DESC, too."),
               (BEST_FIVE.replace("(ORDER BY SUM(b.amount_paise) DESC)", "(ORDER BY SUM(b.amount_paise))"),
                "Rank 1 has to go to the customer who spent the most. Inside the OVER, sort the spend from the largest down.")],
        probes=[*paid_more(" AND passenger_id = 1219"),
                ("INSERT INTO bookings (id, trip_id, passenger_id, seat_no, status, booked_at, amount_paise) WITH spent AS (SELECT passenger_id, "
                 "SUM(amount_paise) AS total FROM bookings WHERE status = 'confirmed' GROUP BY passenger_id ORDER BY 2 DESC, 1 LIMIT 2) "
                 f"SELECT 99999001, {FREE_TRIP}, (SELECT passenger_id FROM spent ORDER BY total LIMIT 1), 1, 'confirmed', '2026-10-20 10:00', "
                 "(SELECT MAX(total) - MIN(total) FROM spent)",
                 "Right today, but only by luck. DENSE_RANK leaves no gap: with two customers in first place, it calls the next one 2nd. Two are "
                 "ahead of that one, so its place is the 3rd, and the 2nd is left out: that is how RANK counts.", r"dense_rank"),
                ("INSERT INTO bookings (id, trip_id, passenger_id, seat_no, status, booked_at, amount_paise) "
                 f"SELECT 99999001, {FREE_TRIP}, 1, 1, 'confirmed', '2026-10-20 10:00', "
                 "(SELECT SUM(amount_paise) FROM bookings WHERE passenger_id = 899 AND status = 'confirmed') "
                 "- (SELECT SUM(amount_paise) FROM bookings WHERE passenger_id = 1 AND status = 'confirmed')",
                 "Your five are right today, but only by luck: some passengers spent exactly the same, and your ORDER BY does not "
                 "say who comes first. Add the second rule from the task: the lower passenger id first.")]),
}

# Postgres's own words, and what a beginner should look at.
ADVICE = [
    (r'syntax error at or near "FROM"', "Look at what stands just before it: often a comma too many."),
    (r'syntax error at or near "(WHERE|ORDER|GROUP|HAVING|LIMIT)"', "Look at what stands just before it. The parts of a query have a "
     "fixed order: SELECT, FROM, WHERE, GROUP BY, HAVING, ORDER BY, LIMIT."),
    (r'^relation ".*" does not exist', "No table has that name: \\dt in psql lists them all."),
    (r"syntax error at end of input", "The query stops too early: something is missing at the end, or a bracket is not closed."),
    (r'syntax error at or near "SELECT"', "A query inside another query needs brackets around it: (SELECT ...). And if this is a second query of "
                                          "its own, keep only the one that answers the task."),
    (r"unterminated quoted string", "A single quote is opened and never closed."),
    (r'syntax error at or near "(EMPTY|BLANK|MISSING)"', "SQL has no such word. A value that is missing is NULL, and the test for it is IS NULL."),
    (r"must appear in the GROUP BY clause", "After GROUP BY there is one row for each group. Every column must be one that you group by, or stand "
                                            "inside a function such as SUM or COUNT. That goes for the inside of OVER, too."),
    (r"aggregate functions are not allowed in WHERE", "A condition on a count or a sum belongs in HAVING (chapter 6)."),
    (r"is ambiguous", "Two tables have a column with that name: write the table's alias in front of it."),
    (r"statement timeout", "It was still running after 5 seconds. The usual reason is a join whose ON is missing or wrong, so "
                           "that every row meets every other row."),
    (r"read-only transaction", "This file should only ask a question, with SELECT."),
    (r"timestamp without time zone ~~", "LIKE compares texts, and this column holds a date and a time. Say from when and until when, "
                                        "with >= and <."),
    (r"date/time field value out of range", "Write a date with the year first, then the month, then the day: '2026-11-15'."),
    (r"invalid input syntax for type (timestamp|date)", "A date and a time are written like this: '2026-11-15 21:00', the year first and "
                                                        "a colon in the time."),
    (r'^type "[^"]+" does not exist', "Between a column and a text stands a comparison, such as =."),
    (r"non-integer constant in (ORDER|GROUP) BY", "A name in single quotes is only a text. Write the column's name without quotes."),
    (r"for SELECT DISTINCT, ORDER BY expressions must appear in select list", "DISTINCT made one row out of several, and a column that is not in "
     "your SELECT has no single value there any more. Sort by a column that the SELECT returns."),
    (r'syntax error at or near "DISTINCT"', "DISTINCT stands right after the word SELECT, in front of the columns."),
    (r'syntax error at or near "(LEFT|RIGHT|INNER|FULL|CROSS|JOIN)"', "Look at what stands just before it. Every JOIN, with its ON, belongs right "
     "after FROM, and WHERE comes after all of them."),
    (r"specified more than once", "Two tables of this query have the same name. Give each of them an alias of its own, and write that in front of its "
     "columns."),
    (r"more than one row returned by a subquery", "The query in brackets stands where one value is needed, and it returns several rows. A function "
     "such as AVG, without GROUP BY, makes one value out of all of them."),
    (r"missing FROM-clause entry", "Nothing in the FROM of this query has that name. A table, or a step of your WITH, has to stand in FROM or in a "
     "JOIN before you can use its columns."),
    (r'syntax error at or near "OVER"', "In front of OVER stands a function with its round brackets, even when they are empty: RANK() OVER (...)."),
    (r"WITHIN GROUP is required", "RANK has nothing in its own brackets. What to rank by stands in the OVER behind it: RANK() OVER (ORDER BY ...)."),
]
# The names of the steps in a WITH.
STEP = re.compile(r'(?:\bwith|,)\s+"?(\w+)"?\s+as\s*\(', re.I)


# ---------- small helpers ----------

def report(task, passed, message, expected=None, actual=None):
    r = {"task": task, "passed": passed, "message": message}
    if expected is not None:
        r["expected"], r["actual"] = expected, actual
    print("@@RESULT " + json.dumps(r, default=str), flush=True)


class _Rollback(Exception):
    """Leaves a transaction and takes everything in it back."""


def read(file):
    path = WS / file
    return path.read_text(encoding="utf-8", errors="replace") if path.is_file() else ""


COMMENT = re.compile(r"--[^\n]*|/\*.*?\*/", re.S)
QUOTED = re.compile(r"'(?:[^']|'')*'|\"[^\"]*\"|\$(\w*)\$.*?\$\1\$", re.S)


def statements(sql):
    """The file's statements, without comments. A ; inside quotes or inside a comment does not end a statement."""
    out, cur, i = [], "", 0
    while i < len(sql):
        comment, quoted = COMMENT.match(sql, i), QUOTED.match(sql, i)
        if comment:
            cur, i = cur + " ", comment.end()
        elif quoted:
            cur, i = cur + quoted.group(0), quoted.end()
        else:
            if sql[i] == ";":
                out, cur = out + [cur.strip()], ""
            else:
                cur += sql[i]
            i += 1
    return [s for s in out + [cur.strip()] if s]


def main_query(sql):
    """The query without its texts and without everything in brackets: an ORDER BY inside OVER (...) is not the result's."""
    sql = re.sub(r"'(?:[^']|'')*'", "''", sql).strip()
    while sql.startswith("(") and closing(sql) == len(sql) - 1:  # the whole query stands in brackets: they belong to nobody
        sql = sql[1:-1].strip()
    while re.search(r"\([^()]*\)", sql):
        sql = re.sub(r"\([^()]*\)", " ", sql)
    return " ".join(sql.lower().split())


def closing(sql):
    """Where the bracket that opens the text is closed again."""
    depth = 0
    for i, sign in enumerate(sql):
        depth += (sign == "(") - (sign == ")")
        if not depth:
            return i
    return None


def run_line(file):
    folder, name = file.split("/")
    return f"cd /workspace/{folder} && psql -f {name}"


def first_line(e):
    return str(e).splitlines()[0].rstrip(".")


def norm(v):
    """Values compare by what they mean: 25 and 25.00 are the same answer, and so are a day and its midnight."""
    if isinstance(v, Decimal):
        return int(v) if v.is_finite() and v == v.to_integral_value() else float(v)
    if isinstance(v, datetime):
        return v.date().isoformat() if (v.hour, v.minute, v.second, v.microsecond) == (0, 0, 0, 0) else v.isoformat(" ")
    return v.isoformat() if isinstance(v, date) else v


def fetch(conn, sql):
    """(column names, rows) of one SELECT, inside the transaction that is open. At most MAX_ROWS + 1 rows are read."""
    if not re.match(r"[\s(]*(select|with|values|table)\b", sql, re.I):
        with conn.cursor() as cur:
            cur.execute(sql)
        raise ValueError("it is not a SELECT, so it gives no rows to compare")
    with conn.cursor(name="answer") as cur:
        cur.execute(sql)
        return [d.name for d in cur.description], [tuple(norm(v) for v in r) for r in cur.fetchmany(MAX_ROWS + 1)]


def ask(conn, sql, changes=()):
    """Run one query read-only, at most 5 seconds. `changes` are made first, and everything is taken back afterwards."""
    result = None
    try:
        with conn.transaction():
            with conn.cursor() as cur:
                # The plan (and so the order of equal rows) must be the one the learner sees in psql.
                cur.execute("SET LOCAL cursor_tuple_fraction = 1.0")
                cur.execute("SET LOCAL statement_timeout = '5s'")
                for change in changes:
                    cur.execute(change)
                cur.execute("SET TRANSACTION READ ONLY")
            result = fetch(conn, sql)
            raise _Rollback()
    except _Rollback:
        return result


def by_value(rows):
    return sorted(rows, key=str)


def short(rows):
    if not rows:
        return "no row"
    return json.dumps([list(r) for r in rows[:3]], default=str) + (" ..." if len(rows) > 3 else "")


def count_of(rows):
    return f"{len(rows)} row{'' if len(rows) == 1 else 's'}"


def sizes(want, got):
    """What stands under the message: the number of rows, or the rows from the first different one on."""
    if len(want) != len(got):
        return count_of(want), count_of(got)
    first = next((i for i, (a, b) in enumerate(zip(want, got)) if a != b), 0)
    return short(want[first:]), short(got[first:])


def broken(e):
    """The learner's tables are not what the course needs."""
    return (f"Safar's tables are not complete: {first_line(e)}. Put them back with {RESTORE} (your own files stay), then "
            "press Check again.")


# ---------- query tasks ----------

def asked_for(q, cols):
    """The names of the task's columns, from its reference query; None for a column that may have any name."""
    return [name or (None if col in NAMELESS else col) for name, col in zip(q.names or [None] * len(cols), cols)]


def task_order(cols, asked, got, want):
    """Where each column of the task stands in the learner's answer, when it is another order; None when nothing has to move. No task says
    in which order its columns come, so SELECT departs_at, id is as right as SELECT id, departs_at. The names tell which one is which."""
    mine = [c.lower() for c in cols]
    known = [a if mine.count(a) == 1 else None for a in asked]
    others = [i for i, c in enumerate(mine) if c not in known]
    if len(others) == known.count(None) < 2:
        order = [mine.index(a) if a else others[0] for a in known]
    elif len(mine) == 2 and got != want and [r[::-1] for r in got] == want:  # two names of the learner's own: the values tell
        order = [1, 0]
    else:
        return None
    return order if order != sorted(order) else None


def arranged(rows, order):
    return [tuple(row[i] for i in order) for row in rows] if order else rows


def slip(body, msg):
    """Mistakes that show in the query's own text, where Postgres's message points somewhere else. None: no such mistake."""
    if body.count("'") % 2:
        return ("A text in single quotes has no end here. Count the single quotes: every text and every date needs one in front of it and one "
                "behind it.")
    plain = re.sub(r"'(?:[^']|'')*'", "''", body)  # without the texts in single quotes
    named = re.search(r"\bas\s+'([^']*)'", body, re.I)
    if named and "syntax error" in msg:
        return f"A name after AS stands without quotes: AS {named.group(1)}. Single quotes are only for texts in the data."
    day = re.search(r'(?<![\w"])\d{4}-\d\d?-\d\d?', plain)
    if day:
        return (f"A date needs single quotes around it: '{day.group(0)}'. Without them Postgres reads {day.group(0)} as a calculation with "
                "two minus signs.")
    if "syntax error" in msg and re.search(r"\bcount\s*\*", plain, re.I):
        return "COUNT needs round brackets around the star: COUNT(*)."
    if "syntax error" in msg and re.search(r"\bselect\s+top\b", plain, re.I):
        return "TOP belongs to other databases. In Postgres, LIMIT and a number at the very end of the query keep that many rows."
    if "syntax error" in msg and re.search(r"\bselect\s+unique\b", plain, re.I):
        return "The word is DISTINCT. It stands right after SELECT, in front of the column."
    if 'near "AND"' in msg and re.search(r"\border\s+by\b.*\band\b", main_query(body)):
        return "Between two rules of an ORDER BY stands a comma, and not the word AND."
    if "at end of input" in msg and re.match(r"with\b", body, re.I) and "select" not in main_query(body):
        return "A WITH only prepares a step. Under it the main query is still missing: a SELECT that reads from the step."
    share, point = re.search(r"\b(\d+)\s*%", plain), re.search(r"(?<![\w.])(\d+),(\d+)(?![\w.,])", main_query(body))
    if "syntax error" in msg and share:
        return f"SQL has no per cent sign: between two numbers, % gives the rest of a division. Write {share.group(0)} as {int(share.group(1)) / 100}."
    if "syntax error" in msg and point and not re.search(r"\bin\b", body, re.I):
        return f"A decimal number has a point, and never a comma: {point.group(1)}.{point.group(2)}."
    where = re.search(r"\bwhere\b(.*?)(?:\bgroup by\b|\border by\b|\bhaving\b|\blimit\b|$)", main_query(body))
    if "syntax error" in msg and where and "," in where.group(1):
        return "Two conditions in a WHERE are joined with AND or with OR, and never with a comma."
    joins = len(re.findall(r"\bjoin\b", plain, re.I)) - len(re.findall(r"\b(?:cross|natural(?:\s+\w+)*)\s+join\b", plain, re.I))
    ons = len(re.findall(r"\bon\b|\busing\s*\(", plain, re.I))
    if "syntax error" in msg and joins > ons:
        return f"Every JOIN needs its own ON, right after the table's name. This query has {joins} JOIN and {ons} ON."
    return None


def query_error(file, body, e):
    msg = first_line(e)
    hint = (getattr(getattr(e, "diag", None), "message_hint", None) or "").strip()
    word = re.search(r'column "([^".]+)" does not exist', msg)
    name = re.escape(word.group(1)) if word else ""

    def behind(signs):
        return re.search(rf'(?:{signs})\s*"?{name}\b', body, re.I)
    # Behind = stands a text without its quotes, also when the query has a column of that name: status = cancelled, and AS cancelled.
    if word and not hint and behind(r"(?<![<>])=|<>|!=|\bi?like|\bin\s*\([^()]*?"):
        hint = f"If you meant the text {word.group(1)}, put it in single quotes: '{word.group(1)}'."
    elif word and re.search(rf'(?:\bas|\))\s+"?{name}"?\s*(?:,|\bfrom\b)', body, re.I):  # a name from the query's own SELECT
        hint = (f"{word.group(1)} is the name that your query gives to a column of its answer. The last ORDER BY knows it, when it stands there alone. "
                "WHERE, HAVING and the inside of OVER do not know it yet: write the calculation out again there.")
    elif word and not hint and behind(r"[<>]"):
        hint = f"If you meant the text {word.group(1)}, put it in single quotes: '{word.group(1)}'."
    elif word and not hint:
        hint = "No table in this query has a column with that name. In psql, \\d and the name of a table list its columns."
    far = re.search(r"column (\w+)\.(\w+) does not exist", msg)  # with an alias in front, Postgres writes the name without quotes
    if far and not hint:
        hint = f"The table behind {far.group(1)} has no column called {far.group(2)}. In psql, \\d and the name of a table list its columns."
    for pattern, advice in ADVICE:
        if re.search(pattern, msg):
            hint = advice
    if file.startswith("07") and "not allowed in WHERE" in msg:  # HAVING would lead away from this chapter's answer
        hint = ("WHERE looks at one row at a time, before there is any average. Work the average out in a query of its own, and put that query, in "
                "brackets, where the number would stand." if re.search(r"\bavg\s*\(", body, re.I) else
                "WHERE looks at one row at a time, before anything is counted. Let a first step count, with WITH and a GROUP BY, and compare that "
                "number in the main query.")
    steps = STEP.findall(body) if re.match(r"with\b", body, re.I) else []
    if steps and word and word.group(1) in steps:
        hint = (f"{word.group(1)} is a step of your WITH, and a step is a table, not a value. Read the value with a query in brackets, (SELECT ... "
                f"FROM {word.group(1)}), or join the step.")
    elif steps and re.match(r'relation "[^"]+" does not exist', msg):
        hint = f"No table has that name, and your WITH calls its step{'s' if len(steps) > 1 else ''} {' and '.join(steps)}."
    return f"{file} failed: {msg}. {slip(body, msg) or hint}".strip()


def check_query(conn, task, q):
    file, text, left = q.file, read(q.file), ""
    found = statements(text)
    if not found or found == ["SELECT 1"]:
        return report(task, False, f"{file} has no query yet. Write it below the comment lines, then run it: {run_line(file)}")
    if re.search(r"^\s*safar[-=*!'(\"]*#", text, re.M):
        return report(task, False, f"{file} holds psql's prompt (safar=#) too. Keep only the query itself in the file.")
    aside = re.findall(r"^[ \t]*(\\[^\n]*?)[ \t;]*$", COMMENT.sub("", text), re.M)  # commands of psql itself, such as \d routes
    if aside:
        found = statements(re.sub(r"^[ \t]*\\[^\n]*$", "", text, flags=re.M))
        left = f" One thing to tidy up: {aside[0]} is a command of psql, and not SQL. You can take it out of the file."
        if not found:
            return report(task, False, f"{file} holds only {aside[0]}, a command of psql, and no query yet. Write the query below the comment lines.")
    terminal = re.match(r"(psql|cd|cat|ls|git)\b", found[0])
    if terminal:
        return report(task, False, f"{file} holds a command for the terminal, {terminal.group(1)}. Such a command is typed at the $ prompt. Keep "
                      "only the query itself in the file.")
    if len(found) > 1:
        rest = next((s for s in found[1:] if re.match(r"(from|where|and|or|join|group\s+by|having|order\s+by|limit|fetch)\b", s, re.I)), None)
        if rest:  # a ; in the middle of the query
            return report(task, False, f"{file}: a ; ends the query, and one of yours stands too early. {' '.join(rest.split()[:2])} comes after it, "
                          "and belongs to the query, too. Keep only the ; at the very end.")
        about = None
        for n in range(len(found), max(0, len(found) - 6), -1):  # the last ones first: a first look at the data stands above the answer
            passed, message, *boxes = judged(conn, q, found[n - 1])
            if passed:
                where = "The last one is the answer" if n == len(found) else f"Number {n} is the answer"
                return report(task, True, f"{message} One thing to tidy up: {file} holds {len(found)} queries, and the task needs only one. {where}.")
            about = about or (message, *boxes)
        if any(re.match(r"with\b", s, re.I) and "select" not in main_query(s) for s in found):  # a ; between WITH and its main query
            return report(task, False, f"{file} should hold one query, and it has {len(found)}. A WITH and the main query under it are one query: no ; "
                          "stands between them.")
        message, *boxes = about
        return report(task, False, f"{message} (The file holds {len(found)} queries, and none of them is the answer yet. This is about the last one.)", *boxes)
    passed, message, *boxes = judged(conn, q, found[0])
    report(task, passed, message + (left if passed else ""), *boxes)


def judged(conn, q, body):
    """(passed, message) for one query, and behind them what was expected and what came, where that helps."""
    file = q.file
    try:
        ref_cols, want = ask(conn, q.ref)
    except psycopg.errors.LockNotAvailable:
        raise
    except psycopg.Error as e:
        return False, broken(e)
    try:
        cols, got = ask(conn, body)
    except (psycopg.Error, ValueError) as e:
        return False, query_error(file, body, e)
    asked = asked_for(q, ref_cols)
    if len(cols) != len(want[0]):
        names = "" if None in asked else f": {', '.join(asked[:-1])} and {asked[-1]}" if len(asked) > 1 else f": {asked[0]}"
        if len(want) == len(want[0]) == 1:  # every task with one number counts something
            names += ". The task asks for one number, a count, and nothing beside it"
        return (False, f"{file} returns {len(cols)} column(s); the answer has {len(want[0])}{names}.{comma(body, cols, asked)}",
                f"{len(want[0])} column(s)", f"{len(cols)} column(s): {', '.join(cols)}")
    order = task_order(cols, asked, got, want)
    if order:
        cols, got = [cols[i] for i in order], arranged(got, order)
    if (got if q.ordered else by_value(got)) != (want if q.ordered else by_value(want)):
        return False, *explain(conn, q, body, want, got, cols, asked)
    if q.names and any(n and n != c.lower() for n, c in zip(q.names, cols)):
        names = ", ".join(n for n in q.names if n)
        what = (f"The number is right. Only its name is missing: write AS {names} after it." if len(cols) == 1 and cols[0] in NAMELESS else
                f"The number is right, but its column is called {cols[0]}. The task asks for the name {names}." if len(cols) == 1 else
                f"Every value is right. Only the names of the columns are not: the task asks for {names}. AS gives a column its name.")
        return False, what, ", ".join(n or c for n, c in zip(q.names, cols)), ", ".join(cols)
    if q.ordered and len(want) > 1 and "order by" not in main_query(body):
        return (False, f"{file} gives the right rows, but only by luck: the result has no ORDER BY, and without one "
                "Postgres may return rows in any order. Add the ORDER BY the task asks for.")
    luck = second_look(conn, q, body, want, order)
    if luck:
        return False, *luck
    return True, f"{len(got)} rows, all correct." if len(want) > 1 else "Correct."


def comma(body, cols, asked):
    """Two columns without a comma between them are one column with a new name: SELECT id departs_at."""
    head = re.split(r"\bfrom\b", main_query(body))[0]
    for name in (a for a in asked if a and len(cols) < len(asked)):
        pair = re.search(rf"(?<![\w.])(?!select\b|distinct\b|as\b)([\w.]+)\s+{name}\b", head)
        if pair:
            return (f" Is a comma missing between {pair.group(1)} and {name}? Without it, {name} is only a new name for the first of the two.")
    return ""


def shown(value, other=None):
    """A value as a message names it. A text that stands where a number should be keeps its quotes: 1 and '1' look different then."""
    if value is None:
        return "NULL"
    return f"the text '{value}'" if isinstance(value, str) and isinstance(other, (int, float)) else value


def no_rows(file, body):
    """Nothing came back: name only the parts that this query really has."""
    plain = re.sub(r"'(?:[^']|'')*'", "''", body)
    parts = [p for p in ("WHERE", "HAVING", "ON") if re.search(rf"\b{p}\b", plain, re.I)]
    why = f": a condition in {' or '.join(parts)} lets nothing through." if parts else "."
    return f"{file} returns no rows{why}" + (" Text must match letter for letter, so 'Confirmed' is not 'confirmed'." if parts and "''" in plain else "")


def about_order(body, want, got):
    """Why the right rows stand in the wrong order: no ORDER BY, equal values without a second rule, or another rule."""
    if "order by" not in main_query(body):
        return "It has no ORDER BY, and then Postgres may return the rows in any order. Add the ORDER BY the task asks for."
    if any(a == b and len(set(a)) > 1 for a, b in zip(zip(*want), zip(*got))):  # one column agrees in every row: the sort is right
        return ("The first sort is right, but rows with equal values do not stand the way the task says. That is the job of a second column in "
                "ORDER BY, the tie-breaker (chapter 3).")
    return ("Look at your ORDER BY: is it the column the task names? By itself it goes from small to large and from A to Z, and with DESC the "
            "other way.")


def explain(conn, q, body, want, got, cols, asked):
    """(message, expected, actual) for a wrong answer: the usual mistakes by name, everything else by its first difference."""
    if re.search(r"(=|<>|!=)\s*null\b", body, re.I):
        return (f"{q.file} compares with NULL using = or <>, which is never true. Use IS NULL or IS NOT NULL.", *sizes(want, got))
    if q.ordered and by_value(got) == by_value(want):
        first = next(i for i, (a, b) in enumerate(zip(got, want)) if a != b)
        return (f"{q.file} returns the right rows, in the wrong order. {about_order(body, want, got)}", short(want[first:]), short(got[first:]))
    text = next((a for a in asked if a in COLUMNS and re.search(rf"\bselect\s+(?:distinct\s+)?[^()]*'{a}'", body, re.I)), None)
    if text:
        return (f"'{text}' in single quotes is only a text, and it is the same in every row. The name of a column stands without quotes: {text}.",
                *sizes(want, got))
    known = []
    for sql, message, *pattern in q.wrong:
        if pattern and not re.search(pattern[0], body, re.I | re.S):
            continue
        try:
            known.append((ask(conn, sql)[1], message))
        except psycopg.Error:
            continue
    # The same rows in the same order first; then the same rows in any order (the query may have no ORDER BY).
    for alike in (lambda a, b: a == b, lambda a, b: by_value(a) == by_value(b)):
        for rows, message in known:
            if rows and alike(rows, got):
                return message, *sizes(want, got)
    if not got:
        advice = [(q.empty,)] if isinstance(q.empty, str) else q.empty or ()  # one message, or several with a pattern each
        fits = [message for message, *pattern in advice if not pattern or re.search(pattern[0], body, re.I | re.S)]
        return fits[0] if fits else no_rows(q.file, body), *sizes(want, got)
    odd = [c for c in cols if c in COLUMNS and c not in asked]
    lost = [a for a in asked if a in COLUMNS and a not in [c.lower() for c in cols]]
    if odd and lost and not (odd == ["id"] and re.search(r"\bjoin\b", body, re.I)):  # behind a join, id may well be the one the task means
        return (f"{q.file} returns {' and '.join(odd)}, and the task asks for {' and '.join(lost)}.",
                ", ".join(a or "a number" for a in asked), ", ".join(cols))
    if len(got) > MAX_ROWS:
        return (f"{q.file} returns more than {MAX_ROWS} rows; the answer has {len(want)}. Does every join have its ON?",
                count_of(want), f"more than {MAX_ROWS} rows")
    if len(got) != len(want):
        joins = re.search(r"\bjoin\b|\bfrom\s+\w+(\s+\w+)?\s*,", body, re.I) and len(got) > 10 * len(want)
        if len(want) == len(want[0]) == 1:  # every task with one number counts something
            return (f"The task asks for one number, and {q.file} returns {len(got)} rows. If they are the right rows, let COUNT(*) count them.",
                    "one row", f"{len(got)} rows")
        ungrouped = "group by" not in " ".join(body.lower().split())
        folded = re.search(r"\b(count|sum|avg|min|max|string_agg|array_agg)\s*\(", body, re.I)
        if len(got) > len(want) and ungrouped and "GROUP BY" in q.ref:
            ask_about = "There is no GROUP BY in it, so nothing brings the rows that belong together into one."
        elif len(got) == 1 and ungrouped and folded:
            ask_about = f"Without a GROUP BY, {folded.group(1).upper()} makes one row out of the whole table."
        else:
            ask_about = ("Does every join have the right ON, and does a WHERE keep only the rows you want?" if joins else
                         "Which rows are too many, or missing?")
        return (f"{q.file} returns {len(got)} row(s); the answer has {len(want)}. {ask_about}",
                count_of(want), count_of(got))
    if len(want[0]) > 1 and all(by_value(a) == by_value(b) for a, b in zip(got, want)):
        first = next(i for i, (a, b) in enumerate(zip(zip(*got), zip(*want))) if a != b)
        return (f"The values are right, but they stand under the wrong names: your column {cols[first]} has what belongs in another one.",
                short(want), short(got))
    if q.ordered and len(want) == 1 and "order by" not in main_query(body) and re.search(r"\b(limit|fetch)\b", main_query(body)):
        return ("Your query keeps the first row, but it has no ORDER BY, so nothing says which row comes first. Sort by the count, the largest "
                "first, and then keep one.", short(want), short(got))
    if len(want) == 1 and len(want[0]) == 1:
        if not re.search(r"\bfrom\b", body, re.I):
            return f"{q.file} has no FROM, so your query reads no table at all, and there is nothing to count.", short(want), short(got)
        if got[0][0] == 0 and any(text not in ("confirmed", "cancelled") for text in re.findall(r"'([^']+)'", body)):
            return (f"{q.file} answers 0: no row passes its conditions. A text must match letter for letter, so 'Cancelled' and 'canceled' "
                    "are not 'cancelled'.", short(want), short(got))
        return f"{q.file} answers {shown(got[0][0])}, and that is not the right number. Which rows does it count?", short(want), short(got)
    if not q.ordered:
        got, want = by_value(got), by_value(want)
    first = next(i for i, (a, b) in enumerate(zip(got, want)) if a != b)
    column = next(i for i, (a, b) in enumerate(zip(got[first], want[first])) if a != b)
    name = cols[column] if len(set(cols)) == len(cols) and cols[column] != "?column?" else f"column {column + 1}"
    here, there = want[first][column], got[first][column]
    text = " Leave out what turns the number into a text: a text is sorted letter by letter, 1, 10, 11." if str(here) == str(there) else ""
    return (f"Row {first + 1} of {q.file} is different: {name} should be {shown(here, there)}, and yours is {shown(there, here)}.{text}",
            short(want[first:]), short(got[first:]))


def second_look(conn, q, body, today, order=None):
    """The query must stay right when the data changes a little. (message, expected, actual) when it does not."""
    for changes, message, *pattern in q.probes:
        if pattern and not re.search(pattern[0], body, re.I):
            continue
        changes = [changes] if isinstance(changes, str) else changes
        try:
            _, want = ask(conn, q.ref, changes)
            got = arranged(ask(conn, body, changes)[1], order)
        except psycopg.Error:
            continue  # the learner's own changes are in the way (an id that is taken, say): today's answer has to do
        if (got if q.ordered else by_value(got)) != (want if q.ordered else by_value(want)):
            values = {"was": today[0][0], "want": want[0][0], "got": got[0][0] if got else "nothing"}
            first = next((i for i, (a, b) in enumerate(zip(got, want)) if a != b), min(len(got), len(want)))
            return message.format(**values), short(want[first:]), short(got[first:])
    return None


# ---------- chapters 9 to 13: tasks that change the database, checked by its state ----------

def one(conn, sql, *args):
    with conn.cursor() as cur:
        cur.execute(sql, args or None)
        row = cur.fetchone()
        return row[0] if row else None


def refused(conn, sql, *args):
    """Try a statement inside a transaction that is always taken back; the error, or None when it was accepted."""
    try:
        with conn.transaction():
            with conn.cursor() as cur:
                cur.execute(sql, args or None)
                # A rule that is DEFERRABLE INITIALLY DEFERRED waits for the COMMIT, and here nothing is ever committed.
                cur.execute("SET CONSTRAINTS ALL IMMEDIATE")
            raise _Rollback()
    except _Rollback:
        return None
    except psycopg.errors.LockNotAvailable:
        raise
    except psycopg.Error as e:
        return e


def tried(conn, sql, *args):
    """The first value that an INSERT ... RETURNING gives, inside a transaction that is always taken back."""
    value = None
    try:
        with conn.transaction():
            value = one(conn, sql, *args)
            raise _Rollback()
    except _Rollback:
        return value


Column = namedtuple("Column", "type empty_ok filled_in")


def columns(conn, table):
    """{column: its type, may it be empty, does the database fill it in} of a table, or {} when there is no such table."""
    with conn.cursor() as cur:
        cur.execute("SELECT column_name, data_type, is_nullable = 'YES', is_identity = 'YES' OR column_default IS NOT NULL "
                    "FROM information_schema.columns WHERE table_schema = 'public' AND table_name = %s ORDER BY ordinal_position", (table,))
        return {r[0]: Column(*r[1:]) for r in cur.fetchall()}


def primary_key(conn, table):
    return one(conn, "SELECT string_agg(a.attname, ', ' ORDER BY a.attnum) FROM pg_index i JOIN pg_attribute a ON a.attrelid = i.indrelid "
               "AND a.attnum = ANY(i.indkey) WHERE i.indrelid = %s::regclass AND i.indisprimary", table)


def points_at(conn, table, column):
    """The table that a foreign key on this column points at, or None."""
    return one(conn, "SELECT c.confrelid::regclass::text FROM pg_constraint c JOIN pg_attribute a ON a.attrelid = c.conrelid "
               "AND c.conkey = ARRAY[a.attnum] WHERE c.conrelid = %s::regclass AND c.contype = 'f' AND a.attname = %s", table, column)


def fixed_default(conn, table, column):
    """The default of a column when it is one value for ever, such as 1, or the moment at which the table was made; else None."""
    text = one(conn, "SELECT column_default FROM information_schema.columns WHERE table_schema = 'public' AND table_name = %s AND column_name = %s",
               table, column) or ""
    worked_out = re.search(r"\(|\b(CURRENT_|LOCAL)", re.sub(r"\(\d\)|'(?:[^']|'')*'", "", text), re.I)
    return None if worked_out else text


def open_elsewhere(conn):
    """Another psql has said BEGIN, and neither COMMIT nor ROLLBACK since."""
    return one(conn, "SELECT COUNT(*) FROM pg_stat_activity WHERE datname = current_database() AND pid <> pg_backend_pid() "
               "AND state LIKE 'idle in transaction%'") > 0


def not_yet(conn, file, what, answer=""):
    """Why a change is not in the database: nothing written, still open, never committed, or not run. `answer`: what psql should say."""
    found = statements(read(file))
    first = {s.split()[0].upper() for s in found}
    if open_elsewhere(conn):
        what += (" Another psql still has a transaction open, and nothing it changed is saved yet: type COMMIT; there to keep its "
                 "changes, or ROLLBACK; to drop them.")
    if not found:
        return f"{what} Write the SQL in {file}, below the comment lines, then run it: {run_line(file)}"
    if any(re.match(r"(?:begin|start\s+transaction)\b.*\b(?:update|insert|delete|create|alter)\b", s, re.I | re.S) for s in found):
        return (f"{what} In {file} no ; stands behind BEGIN, so psql reads BEGIN and the line below it as one command, and refuses it. Write BEGIN; "
                "and run the file again.")
    if "ROLLBACK" in first and not first & {"COMMIT", "END"}:
        return (f"{what} {file} ends with ROLLBACK, and that throws every change away. (The worked example does it on purpose.) Write COMMIT; in its "
                "place, and run it again.")
    if first & {"BEGIN", "START"} and not first & {"COMMIT", "END"}:
        return (f"{what} {file} says BEGIN but never COMMIT, so Postgres threw its changes away when psql closed. Add COMMIT; at the "
                "end and run it again.")
    if answer:
        return f"{what} {file} has SQL in it: run it, and read what psql answers. {answer} The command: {run_line(file)}"
    return f"{what} {file} has SQL in it: run it, and read what psql answers: {run_line(file)}"


WHOLE = ("integer", "bigint", "smallint")


def reviews_table(conn):
    t, file = "reviews_table", "09-tables-and-constraints/reviews.sql"
    cols = columns(conn, "reviews")
    if not cols:
        other = one(conn, "SELECT table_name FROM information_schema.tables WHERE table_schema = 'public' AND table_name LIKE '%%review%%' LIMIT 1")
        if other:
            return report(t, False, f"There is a table called {other}, and the task asks for the name reviews. ALTER TABLE {other} RENAME TO "
                          "reviews; in psql gives it that name. Correct your file, too.", "reviews", other)
        return report(t, False, not_yet(conn, file, "There is no table called reviews yet."))
    again = " To make the table again: run DROP TABLE reviews; in psql, correct your file, and run it."
    want = ["id", "booking_id", "stars", "comment", "created_at"]
    missing = [c for c in want if c not in cols]
    if missing:
        return report(t, False, f"reviews has no column {missing[0]}." + again, ", ".join(want), ", ".join(cols))
    pk = primary_key(conn, "reviews")
    if pk != "id":
        return report(t, False, "id should be the primary key of reviews." + again, "PRIMARY KEY on id", pk or "no primary key")
    if not cols["id"].filled_in:
        return report(t, False, "The database should fill in the id by itself: GENERATED ALWAYS AS IDENTITY." + again, "filled in", "must be given")
    if fixed_default(conn, "reviews", "id"):
        return report(t, False, "Every review would get the same id, because its default is one fixed value. The database should count on by itself: "
                      "GENERATED ALWAYS AS IDENTITY." + again, "GENERATED ALWAYS AS IDENTITY", f"DEFAULT {fixed_default(conn, 'reviews', 'id')}")
    for c in ("id", "booking_id", "stars"):
        if cols[c].type not in WHOLE:
            return report(t, False, f"{c} should hold whole numbers, so its type is integer." + again, "integer", cols[c].type)
    if cols["comment"].type not in ("text", "character varying", "character"):
        return report(t, False, "comment should hold a text, so its type is text." + again, "text", cols["comment"].type)
    fk = points_at(conn, "reviews", "booking_id")
    if fk != "bookings":
        return report(t, False, "booking_id should be a foreign key to bookings, so a review can only be about a real booking." + again,
                      "REFERENCES bookings(id)", fk or "no foreign key")
    # The trial rows bring their own id, so Check does not use up the ids of the learner's table.
    booking = one(conn, "SELECT id FROM bookings b WHERE NOT EXISTS (SELECT 1 FROM reviews r WHERE r.booking_id = b.id) ORDER BY id LIMIT 1")
    trial = "INSERT INTO reviews (id, booking_id, stars) OVERRIDING SYSTEM VALUE VALUES (-1, %s, %s)"
    for c, row in (("booking_id", (None, 4)), ("stars", (booking, None))):
        if cols[c].empty_ok and refused(conn, trial, *row) is None:  # a CHECK (stars IS NOT NULL) keeps NULL out just as well
            return report(t, False, f"{c} may be left empty now, and a review always has one: make it NOT NULL." + again,
                          "NOT NULL", "may be empty")
    if not cols["comment"].empty_ok:
        return report(t, False, "comment is optional: leave NOT NULL out for that column." + again, "may be empty", "NOT NULL")
    if not cols["created_at"].type.startswith("timestamp"):
        return report(t, False, "created_at should hold a day and a time: use the type timestamp." + again, "timestamp", cols["created_at"].type)
    if not cols["created_at"].filled_in:
        return report(t, False, "created_at should fill itself in: give it a DEFAULT (now())." + again, "DEFAULT now()", "no default")
    frozen = fixed_default(conn, "reviews", "created_at")
    if frozen:
        return report(t, False, "Every review would get the same time, because the default is one fixed moment. That happens to now() in quotes, "
                      "too: then it is a text, and Postgres works it out only once, when it makes the table. Write DEFAULT now(), without quotes."
                      + again, "DEFAULT now()", f"DEFAULT {frozen}")
    if cols["created_at"].empty_ok:
        return report(t, False, "created_at fills itself in, but somebody could still store NULL there: make it NOT NULL too." + again,
                      "NOT NULL", "may be empty")
    error = refused(conn, trial, booking, 4)
    if error is not None:
        return report(t, False, f"A normal review (booking {booking}, 4 stars) was refused: {first_line(error)}." + again, "accepted", "refused")
    for stars in (1, 5):
        if refused(conn, trial, booking, stars) is not None:
            return report(t, False, f"A review with {stars} star{'s' if stars > 1 else ''} was refused, and it is allowed: from 1 to 5, both "
                          "included. BETWEEN 1 AND 5 includes both ends; with comparisons they are >= 1 and <= 5." + again,
                          "accepted", "refused")
    if tried(conn, trial + " RETURNING created_at", booking, 4).time() == time(0):  # the default is current_date, a day without a time
        return report(t, False, "created_at fills in the day only, so every review seems to be written at midnight. now() gives the day and the "
                      "time." + again, "DEFAULT now()", "always 00:00")
    for stars in (0, 6):
        error = refused(conn, trial, booking, stars)
        if error is None or error.sqlstate != "23514":
            return report(t, False, f"A review with {stars} stars was accepted. The CHECK on stars must let 1 to 5 in, and nothing else." + again,
                          "refused", "accepted")
    report(t, True, "reviews is ready: real bookings only, 1 to 5 stars, ids and times filled in by the database.")


def one_seat_one_booking(conn):
    t, file = "one_seat_one_booking", "09-tables-and-constraints/one_seat.sql"
    with conn.cursor() as cur:
        # A seat that is taken, and another passenger who would like it.
        cur.execute("SELECT trip_id, seat_no, (SELECT MIN(p.id) FROM passengers p WHERE p.id <> b.passenger_id) FROM bookings b "
                    "WHERE status = 'confirmed' ORDER BY trip_id = 42 DESC, trip_id, seat_no LIMIT 1")
        seat = cur.fetchone()
        # And one on another trip: the rule has to hold for every trip.
        cur.execute("SELECT trip_id, seat_no, (SELECT MIN(p.id) FROM passengers p WHERE p.id <> b.passenger_id) FROM bookings b "
                    "WHERE status = 'confirmed' ORDER BY trip_id = 42, trip_id DESC, seat_no DESC LIMIT 1")
        elsewhere = cur.fetchone()
        # Every rule of this kind on bookings: its columns, its words, and how it is taken out.
        cur.execute("SELECT array_agg(a.attname::text ORDER BY a.attname), COALESCE(MIN(pg_get_constraintdef(con.oid)), MIN(pg_get_indexdef(c.oid))), "
                    "CASE WHEN MIN(con.conname) IS NULL THEN 'DROP INDEX ' || quote_ident(c.relname) "
                    "ELSE 'ALTER TABLE bookings DROP CONSTRAINT ' || quote_ident(MIN(con.conname)) END "
                    "FROM pg_index i JOIN pg_class c ON c.oid = i.indexrelid JOIN pg_attribute a ON a.attrelid = i.indrelid AND a.attnum = ANY(i.indkey) "
                    "LEFT JOIN pg_constraint con ON con.conindid = c.oid AND con.contype IN ('u', 'x') "
                    "WHERE i.indrelid = 'bookings'::regclass AND (i.indisunique OR i.indisexclusion) AND NOT i.indisprimary GROUP BY c.oid, "
                    "c.relname ORDER BY c.oid")
        rules = cur.fetchall()
        # An index on the two columns that is not UNIQUE: it finds a seat quickly, and it refuses nothing.
        cur.execute("SELECT c.relname FROM pg_index i JOIN pg_class c ON c.oid = i.indexrelid WHERE i.indrelid = 'bookings'::regclass AND NOT "
                    "i.indisunique AND NOT i.indisexclusion AND 2 <= (SELECT COUNT(*) FROM pg_attribute a WHERE a.attrelid = i.indrelid AND a.attnum "
                    "= ANY(i.indkey) AND a.attname IN ('trip_id', 'seat_no'))")
        plain_index = cur.fetchone()
    if seat is None:
        return report(t, False, f"There is no confirmed booking left to try the rule on. Put the data back with {RESTORE}.")
    sell = ("INSERT INTO bookings (id, trip_id, seat_no, passenger_id, status, booked_at, amount_paise) "
            "VALUES (99999001, %s, %s, %s, 'confirmed', now(), 100)")
    error = refused(conn, sell, *seat)
    pair = [r for r in rules if r[0] == ["seat_no", "trip_id"]]
    if error is None:
        accepted = f"A second booking for trip {seat[0]}, seat {seat[1]}, by another passenger, was accepted"
        if rules and not pair:
            return report(t, False, f"{accepted}, although bookings has the rule {rules[0][1]}. The rule has to be about trip_id and seat_no, and "
                          f"about nothing else. Take yours out with {rules[0][2]}; in psql, correct your file and run it again.",
                          "UNIQUE (trip_id, seat_no)", rules[0][1])
        if pair:
            return report(t, False, f"{accepted}. Your rule is there, but its WHERE leaves the confirmed bookings out: {pair[0][1]}. Take it out "
                          f"with {pair[0][2]}; in psql, correct your file and run it again.", "refused", "accepted")
        if plain_index:
            return report(t, False, f"{accepted}. You have an index on these columns, {plain_index[0]}, but it is not UNIQUE: it makes a search "
                          f"faster, and it refuses nothing. Take it out with DROP INDEX {plain_index[0]}; in psql, put the word UNIQUE into your "
                          "file, and run it again.", "refused", "accepted")
        return report(t, False, not_yet(conn, file, f"{accepted}: the rule is not there yet.", "After an ERROR, nothing has changed."),
                      "refused", "accepted")
    if error.sqlstate not in ("23505", "23P01"):  # 23P01: an EXCLUDE constraint, the big brother of UNIQUE
        return report(t, False, f"The second booking was refused, but not by a UNIQUE rule: {first_line(error)}.")
    if not pair:
        more = ", ".join(c for c in rules[0][0] if c not in ("trip_id", "seat_no"))
        return report(t, False, f"The second booking was refused, but your rule looks at {more} too: {rules[0][1]}. The task wants a rule about "
                      f"trip_id and seat_no, and about nothing else. Take yours out with {rules[0][2]}; in psql, correct your file and run it "
                      "again.", "UNIQUE (trip_id, seat_no)", rules[0][1])
    if elsewhere and refused(conn, sell, *elsewhere) is None:
        return report(t, False, f"Seat {seat[1]} of trip {seat[0]} is safe now, but a second booking for trip {elsewhere[0]}, seat {elsewhere[1]}, "
                      f"was accepted. Your rule holds only for some of the trips: {pair[0][1]}. Take it out with {pair[0][2]}; in psql, correct your "
                      "file and run it again.", "refused on every trip", f"accepted on trip {elsewhere[0]}")
    late = "INITIALLY DEFERRED" in pair[0][1]
    report(t, True, "Two bookings can never take the same seat on the same trip: the database itself refuses." + (
           " One thing to know: with INITIALLY DEFERRED your rule waits for the COMMIT. Without those words it speaks at once, at the INSERT." if late else ""))


def add_trip(conn):
    t, file = "add_trip", "10-changing-data/add_trip.sql"
    with conn.cursor() as cur:
        cur.execute("SELECT route_id, bus_id, departs_at::text, fare_paise FROM trips WHERE id = 481")
        row = cur.fetchone()
    if row is None:
        other = one(conn, "SELECT id FROM trips WHERE departs_at = '2026-12-01 09:00' ORDER BY id DESC LIMIT 1")
        if other and other <= 480:
            return report(t, False, f"You changed trip {other} itself, and that trip of November is lost now. A new trip is a new row, and INSERT "
                          f"adds one. {RESTORE} puts the old data back.", "a new trip 481", f"trip {other} changed")
        if other:
            return report(t, False, f"There is a new trip with the id {other}, and the task asks for the id 481. Take it out with DELETE FROM trips "
                          f"WHERE id = {other}; in psql, correct your file and run it again.", "481", str(other))
        return report(t, False, not_yet(conn, file, "There is no trip 481 yet.", "It must be INSERT 0 1. After an ERROR, nothing is stored."))
    want = (1, 1, "2026-12-01 09:00:00", 33000)
    if row != want:
        name = next(n for n, a, b in zip(("route_id", "bus_id", "departs_at", "fare_paise"), row, want) if a != b)
        return report(t, False, f"Trip 481 is there, but its {name} is not what the task asks for. Take it out with DELETE FROM trips "
                      "WHERE id = 481; in psql, correct your file and run it again.", json.dumps(want), json.dumps(row))
    report(t, True, "Trip 481, Pune to Mumbai on 1 December at 09:00, is on sale.")


# Every route's fare in paise, as restore.sql makes it (one fare per route).
ORIGINAL_FARES = {1: 33000, 2: 24000, 3: 50600, 4: 25300, 5: 72000, 6: 99000, 7: 64900, 8: 94400, 9: 156200,
                  10: 113600, 11: 89600, 12: 123200, 13: 38500, 14: 77000, 15: 92400, 16: 184800}


def raise_fares(conn):
    t, file = "raise_fares", "10-changing-data/raise_fares.sql"
    back = f" To start again: {RESTORE} puts the old fares back (trip 481 goes too, so run add_trip.sql again)."
    with conn.cursor() as cur:
        cur.execute("SELECT departs_at >= '2026-11-20', array_agg(DISTINCT fare_paise ORDER BY fare_paise) FROM trips WHERE route_id = 7 GROUP BY 1")
        fares = dict(cur.fetchall())
        # Other routes must not have had the 10% rise. Compared with each route's fare as the course starts (the lesson's
        # own examples change route 13, which is fine): only a fare that went up by exactly 10% counts, or that got the rise of
        # route 7 as a typed number (6490 more, or 71390).
        cur.execute("SELECT COUNT(*), COUNT(*) FILTER (WHERE t.fare_paise = o.fare * 110 / 100) FROM trips t JOIN (VALUES "
                    + ", ".join(f"({r}, {f})" for r, f in ORIGINAL_FARES.items())
                    + ") AS o(route_id, fare) ON o.route_id = t.route_id WHERE t.route_id <> 7 "
                    "AND t.fare_paise IN (o.fare * 110 / 100, o.fare + 6490, 71390)")
        others, tenth = cur.fetchone()
        how = "went up by 10%" if tenth == others else "got a new fare"
        cur.execute("SELECT COUNT(*) FROM bookings b JOIN trips t ON t.id = b.trip_id WHERE t.route_id = 7 AND b.amount_paise = 71390 "
                    "AND b.booked_at < '2026-12-01'")  # Safar's own bookings: one that the learner makes now pays the new fare, rightly
        paid = cur.fetchone()[0]
    late, early = fares.get(True, []), fares.get(False, [])
    if not late or not early:
        return report(t, False, f"Route 7 has no trips any more. Put the data back with {RESTORE}.")
    if late == early == [64900]:
        if others:
            return report(t, False, f"{others} trip(s) on other routes {how}, and route 7 did not." + back, "route 7 only", "other routes")
        cut = re.search(r"\(\s*(\d+)\s*/\s*(\d+)\s*\)|=\s*(\d+)\s*/\s*(\d+)\s*\*", " ".join(statements(read(file))))
        if cut:
            a, b = [int(n) for n in cut.groups() if n]
            if b and a % b:
                return report(t, False, f"Route 7's fares from 20 November are still 64900 paise, also if psql said UPDATE 11. Your file works out "
                              f"{a} / {b} first, and with whole numbers that is {a // b} (chapter 3). So the rise is lost before it reaches the "
                              "fare. Multiply the fare by 110 first, and divide by 100 after that.", "71390", "64900")
        return report(t, False, not_yet(conn, file, "Route 7's fares from 20 November are still 64900 paise.",
                                        "It must be UPDATE 11. Another number means that the WHERE finds other trips."), "71390", "64900")
    if early != [64900]:
        return report(t, False, "Fares before 20 November changed too. Only trips from 20 November should go up." + back,
                      "64900 before the 20th", ", ".join(map(str, early)))
    if 78529 in late:
        return report(t, False, "Route 7's fares from 20 November went up twice (78529 paise): the file ran two times." + back, "71390", "78529")
    if late == [64900, 71390]:
        return report(t, False, "Some of route 7's trips from 20 November went up, and some did not. Does your WHERE include 20 November "
                      "itself?" + back, "71390", "64900 and 71390")
    if late != [71390]:
        return report(t, False, "Route 7's fares from 20 November should be 10% higher than 64900." + back, "71390", ", ".join(map(str, late)))
    if others:
        return report(t, False, f"{others} trip(s) on other routes {how} too. Did the UPDATE's WHERE miss the route?" + back)
    if paid:
        return report(t, False, f"The new fares are right. But {paid} bookings of route 7 went up too, and those passengers have paid already: a new "
                      "fare is for seats that are sold from now on. Change only the table trips." + back,
                      "bookings as they were", f"{paid} bookings changed")
    sql = " ".join(statements(read(file)))
    if re.search(r"\bbus_id\s*=\s*7\b", sql, re.I) and "route_id" not in sql.lower():
        return report(t, False, "The fares are right now, but only by luck: your file looks for bus_id = 7, and today bus 7 runs route 7 on every "
                      "trip. On the day another bus helps out, the wrong fares go up. Write route_id = 7 in the file. You need not run it again: "
                      "press Check.", "route_id = 7", "bus_id = 7")
    report(t, True, "Route 7's 11 trips from 20 November went up by 10%, and no other route did.")


SPELLING = "The table spells it 'cancelled', with two l's, and every query looks for exactly that word."


def move_booking(conn):
    t, file = "move_booking", "11-transactions/move_booking.sql"
    back = f" To try again from the start: {RESTORE} puts the bookings back."
    with conn.cursor() as cur:
        cur.execute("SELECT trip_id, status FROM bookings WHERE id = 936")
        old = cur.fetchone()
        cur.execute("SELECT id, passenger_id, seat_no, status, amount_paise FROM bookings WHERE trip_id = 74 ORDER BY id")
        new = cur.fetchall()
    if old is None:
        return report(t, False, "Booking 936 has been deleted. It should stay in the table, cancelled, so everybody can see what "
                      "happened." + back)
    if old[0] != 42:
        return report(t, False, "You moved booking 936 itself to another trip, so nothing shows any more that a seat on trip 42 was given "
                      "back. Keep 936 where it was, cancelled, and add a new booking for trip 74." + back)
    if old[1] == "confirmed" and not new:
        return report(t, False, not_yet(conn, file, "Booking 936 is still confirmed on trip 42, and nothing is booked on trip 74 yet.",
                                        "The last line must be COMMIT."))
    if old[1] == "confirmed":
        glued = next((s for s in statements(read(file)) if re.match(r"begin\s+(update|insert)\b", s, re.I)), None)
        return report(t, False, "Trip 74 has the new booking, but booking 936 is still confirmed: the passenger now holds two seats."
                      + (" In your file no ; stands behind BEGIN, so psql read BEGIN and the first change as one command, and refused both. Put "
                         "the ; there." if glued else "") + back,
                      "936 cancelled", "936 confirmed")
    if old[1] != "cancelled":
        return report(t, False, f"Booking 936 has the status '{old[1]}'. {SPELLING}" + back, "cancelled", old[1])
    if not new:
        there = one(conn, "SELECT trip_id FROM bookings WHERE id = 12006")
        return report(t, False, (f"Booking 936 was cancelled, but the new booking is on trip {there}, and the task asks for trip 74." if there else
                                 "Booking 936 was cancelled, but no booking was made on trip 74: the passenger has no seat now.") + back,
                      "a booking on trip 74", f"a booking on trip {there}" if there else "none")
    if len(new) != 1 or new[0][1:4] != (398, 1, "confirmed"):
        return report(t, False, "Trip 74 should have one confirmed booking: passenger 398, seat 1." + back, "[398, seat 1, confirmed]",
                      json.dumps([list(r[1:4]) for r in new]))
    left = one(conn, "SELECT COUNT(*) FROM bookings WHERE trip_id = 42 AND id <> 936 AND status = 'confirmed'")
    if left < 30:  # 34 at the start; the lesson's own examples may cost one or two of them
        return report(t, False, f"The other passengers of trip 42 lost their seats too: only {left} of 34 bookings beside 936 are still confirmed. "
                      "The WHERE of the UPDATE has to name this one booking: id = 936." + back, "34 other confirmed bookings", str(left))
    if new[0][0] != 12006:
        return report(t, False, f"The new booking has the id {new[0][0]}, and the task asks for 12006. Correct the id in your file." + back, "12006",
                      str(new[0][0]))
    fare = one(conn, "SELECT fare_paise FROM trips WHERE id = 74")
    if new[0][4] != fare:
        return report(t, False, "The new booking's amount should be trip 74's fare. Let the database copy it: take the values of the INSERT from a "
                      "SELECT on trip 74, as the worked example does with trip 5." + back, str(fare), str(new[0][4]))
    made = one(conn, "SELECT booked_at::date::text FROM bookings WHERE trip_id = 74 AND booked_at < '2026-11-20'")  # older than this course
    if made:
        return report(t, False, f"The new booking says that it was made on {made}. The task asks for the time now, and now() gives it. (booked_at of "
                      "booking 936 is the time of the old one.)" + back, "now()", made)
    if re.search(r"(?<!\d)113600(?!\d)", " ".join(statements(read(file)))):
        return report(t, False, "The amount is right, but your file has it typed in, and one day such a number is typed wrong. Let the database copy "
                      "it: take the values of the INSERT from a SELECT on trip 74, as the worked example does with trip 5. The booking itself is "
                      "good as it is, so correct the file and press Check. You need not run it again.", "fare_paise, copied from trip 74", "113600, typed")
    # Both rows carry the number of the transaction that wrote them (the hidden column xmin). A SAVEPOINT gets a number of
    # its own, so a file that uses one is believed.
    if one(conn, "SELECT COUNT(DISTINCT xmin::text) FROM bookings WHERE id = 936 OR trip_id = 74") != 1 and "savepoint" not in read(file).lower():
        return report(t, False, "Both changes are there, but they were two separate steps: a crash between them would have left the "
                      "passenger without a seat. Put BEGIN; before the two statements and COMMIT; after them." + back,
                      "one transaction", "two transactions")
    report(t, True, "Passenger 398 moved from trip 42 to trip 74 in one step: never two seats, never none.")


def refund_trip(conn):
    t, file = "refund_trip", "11-transactions/refund_trip.sql"
    back = f" {RESTORE} brings the bookings back (then run move_booking.sql again as well)."
    with conn.cursor() as cur:
        cur.execute("SELECT status, COUNT(*) FROM bookings WHERE trip_id = 100 GROUP BY status")
        now = dict(cur.fetchall())
    total, confirmed = sum(now.values()), now.get("confirmed", 0)
    if total < 45:
        return report(t, False, f"{45 - total} of trip 100's 45 bookings were deleted. Cancel them instead, so the refunds stay on record." + back,
                      "45 bookings, all cancelled", f"{total} bookings")
    if confirmed == 38:
        sql = " ".join(statements(read(file)))
        if re.search(r"(?<![\w.])(?:\w+\.)?id\s*=\s*100\b", sql, re.I) and not re.search(r"\btrip_id\b", sql, re.I):
            return report(t, False, "Trip 100 still has its 38 confirmed bookings. Your file looks for id = 100, and in the table bookings that is "
                          "the booking with the number 100, one seat on another trip. A booking names its trip in trip_id." + back,
                          "trip_id = 100", "id = 100")
        return report(t, False, not_yet(conn, file, "Trip 100 still has its 38 confirmed bookings.",
                                        "It must be UPDATE 38. Another number means that the WHERE finds other bookings."), "0", "38")
    if confirmed:
        return report(t, False, f"Trip 100 still has {confirmed} confirmed booking(s).", "0", str(confirmed))
    other = [s for s in now if s != "cancelled"]
    if other:
        return report(t, False, f"{now[other[0]]} booking(s) on trip 100 have the status '{other[0]}'. {SPELLING}" + back, "cancelled", other[0])
    if one(conn, "SELECT COUNT(*) FROM bookings WHERE trip_id <> 100 AND status = 'confirmed'") < 10000:
        return report(t, False, "Bookings on other trips were cancelled too. Only trip 100 was called off." + back)
    changed = one(conn, "SELECT COUNT(*) FROM bookings b JOIN trips t ON t.id = b.trip_id WHERE b.trip_id = 100 AND b.amount_paise <> t.fare_paise")
    if changed:
        return report(t, False, f"The amount of {changed} booking(s) on trip 100 has changed. The refunds need to know what was paid, so change only "
                      "the status." + back, "amounts as they were", f"{changed} changed")
    report(t, True, "All 45 bookings of trip 100 are cancelled and still on record, and the other trips keep theirs.")


# ---------- chapter 12: indexes ----------

def index_columns(conn, table):
    """{index: its key columns in order} for the complete, usable indexes of a table."""
    with conn.cursor() as cur:
        cur.execute("SELECT c.relname, array_agg(a.attname::text ORDER BY k.n) FROM pg_index i JOIN pg_class c ON c.oid = i.indexrelid "
                    "CROSS JOIN LATERAL unnest(i.indkey) WITH ORDINALITY AS k(attnum, n) "
                    "JOIN pg_attribute a ON a.attrelid = i.indrelid AND a.attnum = k.attnum "
                    "WHERE i.indrelid = %s::regclass AND k.n <= i.indnkeyatts AND i.indisvalid AND i.indpred IS NULL GROUP BY 1", (table,))
        return dict(cur.fetchall())


def in_plan(conn, names, sql):
    with conn.cursor() as cur:
        cur.execute("EXPLAIN (FORMAT JSON) " + sql)
        plan = json.dumps(cur.fetchone()[0])
    return any(f'"{n}"' in plan for n in names)


SEARCHES_BACK = ("Only Reset lab, pressed while chapter 12 is open, builds it again. It also puts your files back to the start, so copy what you want "
                 "to keep first.")
NO_SEARCHES = f"The table searches is missing. {SEARCHES_BACK}"


def listed(idx):
    return "; ".join(f"{n} ({', '.join(c)})" for n, c in idx.items()) or "no index"


def has_now(idx):
    """What the learner has made so far, for the message: every index but the primary key's."""
    mine = {n: c for n, c in idx.items() if c != ["id"]}
    return f" The table has {listed(mine)}." if mine else ""


INDEX_NAME = re.compile(r'\bcreate\s+(?:unique\s+)?index\s+(?:concurrently\s+)?(?:if\s+not\s+exists\s+)?(?!on\b)"?(\w+)"?\s+on\b', re.I)


def no_index(conn, file, what, idx):
    """Why the index is missing. When the one that the file names is in the table, on other columns, it has to go first."""
    for name in INDEX_NAME.findall(" ".join(statements(read(file)))):
        made = one(conn, "SELECT substring(indexdef FROM '\\(.*') FROM pg_indexes WHERE tablename = 'searches' AND indexname = %s", name.lower())
        if made:
            return (f"{what} Your index {name} is there, but on {made}. Take it out with DROP INDEX {name}; in psql, correct your file, and "
                    f"run it again: {run_line(file)}")
        elsewhere = one(conn, "SELECT tablename FROM pg_indexes WHERE schemaname = 'public' AND indexname = %s", name.lower())
        if elsewhere:
            return (f"{what} Your index {name} is there, but on the table {elsewhere}. The searches stand in the table searches. Take the index out "
                    f"with DROP INDEX {name}; in psql, correct your file, and run it again: {run_line(file)}")
    return not_yet(conn, file, what + has_now(idx), "It must be CREATE INDEX. After an ERROR, there is no index.")


def index_passenger(conn):
    t, file = "index_passenger", "12-indexes/passenger_index.sql"
    if one(conn, "SELECT to_regclass('searches')") is None:
        return report(t, False, NO_SEARCHES)
    idx = index_columns(conn, "searches")
    good = [n for n, cols in idx.items() if cols[0] == "passenger_id"]
    if not good:
        return report(t, False, no_index(conn, file, "No index on searches starts with passenger_id yet.", idx),
                      "an index on (passenger_id)", listed(idx))
    if not in_plan(conn, good, "SELECT * FROM searches WHERE passenger_id = 1042"):
        kind = one(conn, "SELECT substring(indexdef FROM 'USING ([a-z]+)') FROM pg_indexes WHERE tablename = 'searches' AND indexname = %s", good[0])
        return report(t, False, f"{good[0]} is there, but Postgres does not use it for a passenger's searches. "
                      + ("Run ANALYZE searches; in psql, then press Check again." if kind == "btree" else
                         f"It is an index of another kind, {kind}, and that kind does not fit this question. Take it out with DROP INDEX {good[0]}; "
                         "in psql, leave the word USING out of your file, and run it again."))
    report(t, True, "One passenger's 1,000 searches now come through the index, instead of from all two million rows.")


def index_trip_search(conn):
    t, file = "index_trip_search", "12-indexes/trip_search_index.sql"
    if one(conn, "SELECT to_regclass('searches')") is None:
        return report(t, False, NO_SEARCHES)
    want = {"from_city_id", "to_city_id", "travel_date"}
    idx = index_columns(conn, "searches")
    good = [n for n, cols in idx.items() if set(cols[:3]) == want]
    if not good:
        single = [n for n, c in idx.items() if len(c) == 1 and c[0] in want]
        what = "No index starts with from_city_id, to_city_id and travel_date yet."
        message = (what + " One index per column is not the same: the search needs all three together, in one index. Take the single ones out "
                   f"with DROP INDEX {', '.join(single)}; in psql, correct your file, and run it again." if len(single) > 1
                   else no_index(conn, file, what, idx))
        return report(t, False, message, "one index on all three columns", listed(idx))
    last = [n for n in good if idx[n][2] == "travel_date"]
    if not last:
        return report(t, False, f"{good[0]} ({', '.join(idx[good[0]])}) is right for the search for one day. But the managers ask for a whole week "
                      "as well, and the searches of one week do not stand side by side in it. The rule of the last step: first the columns with =, "
                      f"then the one with the range. So travel_date belongs at the end. Take the index out with DROP INDEX "
                      f"{good[0]}; in psql, correct your file, and run it again: {run_line(file)}",
                      "travel_date as the last of the three", ", ".join(idx[good[0]]))
    good = last
    if not in_plan(conn, good, "SELECT * FROM searches WHERE from_city_id = 1 AND to_city_id = 2 AND travel_date = '2026-11-20'"):
        return report(t, False, f"{good[0]} is there, but Postgres does not use it for the trip search. Run ANALYZE searches; in psql, then "
                      "press Check again.")
    report(t, True, "The app's trip search now uses one index for all three conditions, instead of reading the whole table.")


# The third task gives the question as the app sends it, and a goal: how many pages Postgres may read for it. Pages are the same on a quiet and on
# a busy computer. The example of the task comes first, then cities and days that the lesson does not name.
WEEKEND = ("SELECT passenger_id, travel_date, searched_at FROM searches WHERE from_city_id = {} AND to_city_id = {} "
           "AND travel_date BETWEEN '2026-{}' AND '2026-{}' ORDER BY searched_at DESC LIMIT 50")
WEEKENDS = [((1, 2, "11-20", "11-22"), "20 to 22 November"), ((8, 3, "12-04", "12-06"), "4 to 6 December"), ((5, 1, "11-01", "11-03"), "1 to 3 November"),
            ((2, 7, "12-13", "12-15"), "13 to 15 December"), ((6, 4, "11-27", "11-29"), "27 to 29 November")]
OTHER_SCREENS = ["SELECT * FROM searches WHERE passenger_id = 1042",
                 "SELECT * FROM searches WHERE from_city_id = 1 AND to_city_id = 2 AND travel_date = '2026-11-20'"]
MOST_PAGES = 100
SEARCHES = 2_000_000  # setup/12.sh


def measured(conn, sql):
    """(the steps of the plan that Postgres really ran, the outermost first; the pages it read, from its own memory or from outside)."""
    with conn.cursor() as cur:
        cur.execute("EXPLAIN (ANALYZE, BUFFERS, TIMING OFF, FORMAT JSON) " + sql)
        steps = [cur.fetchone()[0][0]["Plan"]]
    for step in steps:
        steps += step.get("Plans", [])
    return steps, steps[0]["Shared Hit Blocks"] + steps[0]["Shared Read Blocks"]


def reading(steps):
    """The step that reads the table, and how many rows it fetched from there."""
    scan = next((s for s in steps if s.get("Relation Name") == "searches"), steps[-1])
    rows = scan["Heap Fetches"] if scan["Node Type"] == "Index Only Scan" else scan["Actual Rows"] + scan.get("Rows Removed by Filter", 0)
    return scan, round(rows)


def for_nothing(conn, steps):
    """What this plan does for nothing, in words that somebody finds in the plan as well."""
    (scan, fetched), shown = reading(steps), round(steps[0]["Actual Rows"])
    lost = scan.get("Rows Removed by Filter", 0)
    if scan["Node Type"] == "Seq Scan":
        return "No index helps with this question, so it read the whole table."
    if any(s["Node Type"] == "Sort" for s in steps):
        return (f"It fetched {fetched:,} searches from the table{f', kept the {fetched - lost:,} that fit' if lost else ''}, sorted them by their time, and then "
                f"showed {shown}. It can stop early only when it meets the newest ones first.")
    if lost:
        blind = [c for c in ("from_city_id", "to_city_id", "travel_date") if c in scan.get("Filter", "")]
        riding = one(conn, "SELECT string_agg(a.attname, ', ') FROM pg_index i JOIN pg_class c ON c.oid = i.indexrelid CROSS JOIN LATERAL unnest(i.indkey) "
                     "WITH ORDINALITY AS k(attnum, n) JOIN pg_attribute a ON a.attrelid = i.indrelid AND a.attnum = k.attnum "
                     "WHERE k.n > i.indnkeyatts AND c.relname = %s", scan.get("Index Name")) or ""
        return (f"It begins with the newest search and stops after {shown}: good. But on the way it fetched {lost:,} searches from the table for nothing, "
                f"because it saw only there that their {' or their '.join(blind)} did not fit."
                + (" (A column behind INCLUDE is only carried along. Postgres tests it in the index only when the index holds every column that the question "
                   "names.)" if set(riding.split(", ")) & set(blind) else ""))
    return (f"It fetches only searches that it shows: good. But the searches of one route do not stand together in the index {scan.get('Index Name')}, so it "
            "read a long stretch of the index to find them.")


def index_weekend(conn):
    t = "index_weekend"
    kind = one(conn, "SELECT relkind FROM pg_class WHERE oid = to_regclass('searches')")
    if kind is None:
        return report(t, False, NO_SEARCHES)
    if kind in ("v", "m"):
        what = "a view" if kind == "v" else "a materialized view, a stored answer that knows nothing of the next search"
        return report(t, False, f"searches is {what} now, and no longer the table. The task leaves the table as it is. {SEARCHES_BACK}", "the table searches",
                      "a view" if kind == "v" else "a materialized view")
    rows = one(conn, "SELECT COUNT(*) FROM searches")
    if rows < SEARCHES * 0.99:
        return report(t, False, f"searches holds only {rows:,} of its two million searches. A question about a small table is always fast, but the app has lost "
                      f"all the others. {SEARCHES_BACK}", "2,000,000 searches", f"{rows:,} searches")
    settled, most = False, 0
    try:
        for n, (values, days) in enumerate(WEEKENDS):
            steps, pages = measured(conn, WEEKEND.format(*values))
            if pages > MOST_PAGES and not settled:
                # Postgres does this by itself in the background, about once a minute: it renews the statistics, and the list of the pages that an
                # Index Only Scan need not look at. The answer must not depend on whether it has come to it already.
                settled = True
                try:
                    conn.execute("VACUUM (ANALYZE) searches")
                except psycopg.Error:
                    pass  # another psql holds the table: then the first plan stands
                steps, pages = measured(conn, WEEKEND.format(*values))
            fetched = reading(steps)[1]
            if pages <= MOST_PAGES < fetched:  # many rows on few pages: so somebody has put the table in another order
                return report(t, False, f"Postgres reads only {pages} pages now, but it still fetches {fetched:,} searches to show 50. They stand side by side only "
                              "because the whole table was put in a new order, once (CLUSTER does that). Tomorrow's searches come to its end, in no such order. "
                              f"The task leaves the table as it is, and an index alone can do it. {SEARCHES_BACK}", "the table as it was",
                              "the table in a new order")
            if pages > MOST_PAGES:
                return too_many_pages(conn, t, n, f"With from_city_id = {values[0]}, to_city_id = {values[1]} and {days}", steps, pages)
            most = max(most, pages)
    except (psycopg.errors.UndefinedColumn, psycopg.errors.UndefinedFunction, psycopg.errors.InvalidTextRepresentation) as e:
        return report(t, False, f"The app's question stops with an error now: {first_line(e)}. The task leaves the table as it is. {SEARCHES_BACK}")
    report(t, True, f"For every route and all the days that Check tried, Postgres reads at most {most} pages, and not 2,386: it meets the newest search first, "
           f"and stops after 50.{idle_indexes(conn)}")


def too_many_pages(conn, t, n, asked, steps, pages):
    """The message for a question that still reads too many pages: which one, why, and what to do with the first try."""
    file, boxes = "12-indexes/weekend_index.sql", (f"at most {MOST_PAGES} pages", f"{pages:,} pages")
    what, sql = f"{asked}, Postgres reads {pages:,} pages, and {MOST_PAGES} is the most.", " ".join(statements(read(file)))
    with conn.cursor() as cur:
        cur.execute("SELECT c.relname, i.indrelid::regclass::text, i.indpred IS NOT NULL, i.indisvalid FROM pg_index i JOIN pg_class c ON c.oid = i.indexrelid "
                    "WHERE c.relnamespace = 'public'::regnamespace AND NOT i.indisprimary ORDER BY c.oid")
        there = {name: rest for name, *rest in cur.fetchall()}
    mine = [name for name in dict.fromkeys(name.lower() for name in INDEX_NAME.findall(sql)) if name in there]
    if not mine and (not sql or re.search(r"\bindex\s+(?:concurrently\s+)?on\b", sql, re.I)):  # made at the prompt, or without a name of its own
        needed = {s.get("Index Name") for screen in OTHER_SCREENS for s in measured(conn, screen)[0]}
        mine = [name for name, (table, *_) in there.items() if table == "searches" and name not in needed]
    if not mine and sql and not re.search(r"\bcreate\s+(?:unique\s+)?index\b", sql, re.I):
        return report(t, False, f"{what} Nothing in {file} makes an index. The app's question and the table stay as they are, so the help has to come from an "
                      "index.", *boxes)
    if not mine:
        return report(t, False, not_yet(conn, file, what, "It must be CREATE INDEX. After an ERROR, there is no index."), *boxes)
    elsewhere = next((name for name in mine if there[name][0] != "searches"), None)
    unfinished = next((name for name in mine if not there[name][2]), None)
    some = next((name for name, (table, part, _) in there.items() if part and table == "searches"), None) if n else None
    if elsewhere:
        what += f" Your index {elsewhere} is on the table {there[elsewhere][0]}, and the app asks the table searches."
    elif unfinished:
        what += f" Your index {unfinished} was never finished, so Postgres does not use it."
    elif some:
        what = (f"The question of the task is fast enough now, but the app asks for other routes and other days, too. {what} Your index {some} has a WHERE, so "
                "only some of the searches are in it.")
        mine = [some]
    else:
        what += " " + for_nothing(conn, steps)
    report(t, False, f"{what} Take your try out with DROP INDEX {', '.join(mine)}; in psql, change your file, and run it again: {run_line(file)}", *boxes)


def idle_indexes(conn):
    """One sentence about the indexes that none of the chapter's three screens uses: the answer is right with them, and they cost something."""
    used = {s.get("Index Name") for screen in [*OTHER_SCREENS, WEEKEND.format(*WEEKENDS[0][0])] for s in measured(conn, screen)[0]}
    with conn.cursor() as cur:
        cur.execute("SELECT c.relname FROM pg_index i JOIN pg_class c ON c.oid = i.indexrelid WHERE i.indrelid = 'searches'::regclass AND NOT i.indisprimary ORDER BY 1")
        idle = [name for (name,) in cur.fetchall() if name not in used]
    if not idle:
        return ""
    return (f" One thing to tidy up: none of the three screens of this chapter uses {' or '.join(idle)}. An index costs space, and time with every new search. "
            f"DROP INDEX {', '.join(idle)}; takes {'it' if len(idle) == 1 else 'them'} away.")


# ---------- chapter 13: designing tables ----------

def operators_table(conn):
    t, file = "operators_table", "13-designing-tables/operators.sql"
    cols = columns(conn, "operators")
    if not cols:
        other = one(conn, "SELECT table_name FROM information_schema.tables WHERE table_schema = 'public' AND lower(table_name) LIKE '%operator%' "
                    "LIMIT 1")
        if other:
            quoted = other if re.fullmatch(r"[a-z_]+", other) else f'"{other}"'
            return report(t, False, f"There is a table called {quoted}, and the task asks for the name operators. ALTER TABLE {quoted} RENAME TO "
                          "operators; in psql gives it that name. Correct your file, too.", "operators", quoted)
        return report(t, False, not_yet(conn, file, "There is no table called operators yet."))
    if one(conn, "SELECT relkind = 'v' FROM pg_class WHERE oid = to_regclass('public.operators')"):
        return report(t, False, "operators is a view: a query with a name, and it stores nothing. buses need a real table to point at. Run DROP VIEW "
                      "operators CASCADE; in psql, write a CREATE TABLE in your file, and run it.", "a table", "a view")
    again = " To make the table again: run DROP TABLE operators CASCADE; in psql, correct your file, and run it."
    if "id" not in cols or "name" not in cols:
        return report(t, False, "operators needs an id and a name column." + again, "id, name", ", ".join(cols))
    pk = primary_key(conn, "operators")
    if pk != "id":
        return report(t, False, "id should be the primary key of operators, so that buses can point at it." + again, "PRIMARY KEY on id",
                      pk or "no primary key")
    if not cols["id"].filled_in:
        return report(t, False, "The database should fill in the id by itself: GENERATED ALWAYS AS IDENTITY." + again, "filled in", "must be given")
    if fixed_default(conn, "operators", "id"):
        return report(t, False, "Every operator would get the same id, because its default is one fixed value. The database should count on by "
                      "itself: GENERATED ALWAYS AS IDENTITY." + again, "GENERATED ALWAYS AS IDENTITY", f"DEFAULT "
                      f"{fixed_default(conn, 'operators', 'id')}")
    if cols["id"].type not in WHOLE:
        return report(t, False, "id should be a whole number, so its type is integer: the next task gives every bus the id of its operator, as a whole "
                      "number." + again, "integer", cols["id"].type)
    with conn.cursor() as cur:
        cur.execute("SELECT name FROM operators ORDER BY name")
        names = [r[0] for r in cur.fetchall()]
        cur.execute("SELECT DISTINCT operator FROM buses ORDER BY operator")
        want = [r[0] for r in cur.fetchall()]
    if not names:
        return report(t, False, "The table operators is there, but it is empty. Fill it from the operator names in buses. (What did psql answer to "
                      "your INSERT? \"duplicate key value\": the SELECT brings the same name several times, and it needs DISTINCT. \"is of type "
                      "integer\": the INSERT has to "
                      "say that the names go into the column name.)", json.dumps(want), "[]")
    if len(names) != len(set(names)):
        return report(t, False, "Some operators are in the table more than once. Each name belongs there exactly once: take the DISTINCT "
                      "names from buses, and make the name UNIQUE." + again, json.dumps(want), json.dumps(names))
    if names != want:
        lost, extra = sorted(set(want) - set(names)), sorted(set(names) - set(want))
        if len(lost) == len(extra) == 1:  # one typo, or an operator that was renamed after the move
            return report(t, False, f"operators has '{extra[0]}', but in buses the operator is called '{lost[0]}', and Check compares the two. "
                          f"One UPDATE puts it right: UPDATE operators SET name = '{lost[0]}' WHERE name = '{extra[0]}';",
                          json.dumps(want), json.dumps(names))
        if extra and not lost:
            return report(t, False, f"operators also holds '{extra[0]}', and no bus belongs to such an operator. DELETE FROM operators WHERE name = "
                          f"'{extra[0]}'; in psql takes it out again.", json.dumps(want), json.dumps(names))
        if lost and not extra:
            return report(t, False, f"These operators are missing: {', '.join(lost)}. The SELECT behind your INSERT has to read all the buses."
                          + again,
                          json.dumps(want), json.dumps(names))
        if set(names) <= {r[0] for r in conn.execute("SELECT DISTINCT kind FROM buses").fetchall()}:
            return report(t, False, "These are the kinds of bus, as in the worked example. The operators' names stand in another column of buses: "
                          "operator."
                          + again, json.dumps(want), json.dumps(names))
        return report(t, False, "operators should hold each operator name from buses exactly once." + again, json.dumps(want), json.dumps(names))
    # The trial row brings its own id, so Check does not use up the ids of the learner's table.
    error = refused(conn, "INSERT INTO operators (id, name) OVERRIDING SYSTEM VALUE VALUES (-1, %s)", names[0])
    if error is None or error.sqlstate != "23505":
        return report(t, False, f"A second '{names[0]}' was accepted. An operator's name must be UNIQUE." + again, "refused", "accepted")
    if refused(conn, "INSERT INTO operators (id, name) OVERRIDING SYSTEM VALUE VALUES (-1, NULL)") is None:
        return report(t, False, "An operator without a name would be accepted. Make name NOT NULL." + again, "NOT NULL", "may be empty")
    counter = one(conn, "SELECT pg_get_serial_sequence('public.operators', 'id')")
    if counter and one(conn, "SELECT COUNT(*) FROM operators WHERE id = (SELECT last_value + CASE WHEN is_called THEN 1 ELSE 0 END "
                       f"FROM {counter})"):
        return report(t, False, "Your INSERT brings the ids along, and the table's own counter does not know them: the next new operator would get "
                      "an id that is taken. The database fills the id in by itself when the INSERT names only the column name." + again, "the "
                      "database gives the ids", "the INSERT gives them")
    sql = " ".join(statements(read(file)))
    if len([n for n in want if f"'{n}'" in sql]) > 2:
        return report(t, False, "The names in your table are right, but your file has them typed in. With a thousand operators nobody can do that, "
                      "and one typo makes a new operator. Let a query find them: INSERT INTO operators (name), and after it a SELECT on buses instead "
                      "of VALUES. Your table is good as it is, so correct the file and press Check. You need not run it again.",
                      "a SELECT finds the names", "typed names")
    report(t, True, f"{len(names)} operators, each stored once.")


def buses_operator_id(conn):
    t, file = "buses_operator_id", "13-designing-tables/operator_id.sql"
    if not columns(conn, "operators"):
        return report(t, False, "Make the operators table first: that is the task before this one (operators.sql).")
    cols = columns(conn, "buses")
    if "operator_id" not in cols:
        other = [c for c in cols if "operator" in c and c != "operator"]
        if other:
            return report(t, False, f"buses has a new column called {other[0]}, and the task asks for operator_id. ALTER TABLE buses RENAME COLUMN "
                          f"{other[0]} TO operator_id; in psql gives it that name. Correct your file, too.", "operator_id", other[0])
        if "operator_id" in columns(conn, "operators"):
            return report(t, False, "The column operator_id is in the table operators. It belongs in buses: every bus names its operator there. Take "
                          "it out with ALTER TABLE operators DROP COLUMN operator_id; in psql, correct your file, and run it.", "buses.operator_id",
                          "operators.operator_id")
        return report(t, False, not_yet(conn, file, "buses has no operator_id column yet."))
    if "operator" not in cols:
        return report(t, False, "The old operator column is gone from buses. Keep it for now: Check compares with it. "
                      f"{RESTORE} brings it back (then run operators.sql and operator_id.sql again).")
    fk = points_at(conn, "buses", "operator_id")
    if points_at(conn, "buses", "operator") == "operators":  # with this one, no operator can be renamed
        name = one(conn, "SELECT c.conname FROM pg_constraint c JOIN pg_attribute a ON a.attrelid = c.conrelid AND c.conkey = ARRAY[a.attnum] "
                   "WHERE c.conrelid = 'buses'::regclass AND c.contype = 'f' AND a.attname = 'operator'")
        return report(t, False, "The old text column operator has a foreign key to operators. It belongs at the new column operator_id, and only "
                      f"there: as it is, nobody can rename an operator. In psql, take it away: ALTER TABLE buses DROP CONSTRAINT "
                      f"{name}{'' if fk == 'operators' else ', DROP COLUMN operator_id'}; "
                      "Then correct your file" + ("." if fk == "operators" else ", and run it."), "a foreign key at operator_id", "a foreign key at "
                      "operator")
    if fk != "operators":
        out = "Take the column out with ALTER TABLE buses DROP COLUMN operator_id; in psql, "
        if cols["operator_id"].type not in WHOLE:
            return report(t, False, f"operator_id is of type {cols['operator_id'].type}. It holds the id of an operator, and that is a whole number: "
                          "integer. " + out
                          + "correct your file, and run it.", "integer REFERENCES operators(id)", cols["operator_id"].type)
        if re.search(r"\boperator_id\b(?:\s*\)|[^;,()]*)\s*references\s+(?:public\.)?operators\b", " ".join(statements(read(file))), re.I): 
                     # the file is right
            return report(t, False, "operator_id does not point at operators any more. When you drop the table operators with CASCADE, the foreign key "
                          f"goes with it. Your file is right as it is. {out}then run the file again: {run_line(file)}",
                          "REFERENCES operators(id)", fk or "no foreign key")
        return report(t, False, "operator_id should be a foreign key to operators, so a bus can only point at a real one. " + out
                      + "correct your file, and run it.", "REFERENCES operators(id)", fk or "no foreign key")
    empty = one(conn, "SELECT COUNT(*) FROM buses WHERE operator_id IS NULL")
    if empty:
        return report(t, False, f"{empty} of the 16 buses have no operator_id yet. Fill it in by matching the operator's name, with "
                      "UPDATE ... FROM operators.", "0", str(empty))
    wrong = one(conn, "SELECT COUNT(*) FROM buses b JOIN operators o ON o.id = b.operator_id WHERE o.name <> b.operator")
    renamed = one(conn, "SELECT MIN(o.name) FROM operators o WHERE o.name NOT IN (SELECT operator FROM buses) AND "
                        "(SELECT COUNT(DISTINCT b.operator) FROM buses b WHERE b.operator_id = o.id) = 1")
    if wrong and renamed:
        return report(t, False, f"The operator '{renamed}' has another name in the old text column of buses, and Check compares the two. Renaming "
                      "in one row works, as you see. Now give it back the old name, with an UPDATE on operators.", "0", str(wrong))
    if wrong:
        return report(t, False, f"{wrong} of the buses point at the wrong operator. The UPDATE's WHERE has to match the operator's name "
                      "with the bus's own operator.", "0", str(wrong))
    if cols["operator_id"].empty_ok:
        return report(t, False, "Every bus is filled in; now make operator_id NOT NULL, so a new bus can never miss it.", "NOT NULL", "may be empty")
    report(t, True, "Every bus points at its operator by id. Renaming an operator now changes one row.")


WRITES = [reviews_table, one_seat_one_booking, add_trip, raise_fares, move_booking, refund_trip,
          index_passenger, index_trip_search, index_weekend, operators_table, buses_operator_id]


def guarded(task, check, *args):
    """Run one check. A database that is locked or broken becomes a message, not a crash."""
    try:
        check(*args)
    except psycopg.errors.LockNotAvailable:
        report(task, False, "Check had to wait for another psql that has a transaction open (a BEGIN without its COMMIT or ROLLBACK). "
               "Finish it there with COMMIT; or ROLLBACK;, then press Check again.")
    except psycopg.errors.QueryCanceled:
        report(task, False, "The database did not answer within 30 seconds: the computer is very busy just now. That says nothing about your work. Wait a "
               "moment, then press Check again.")
    except psycopg.Error as e:
        report(task, False, broken(e))


try:
    conn = psycopg.connect(host="db", user="postgres", password="labpass", dbname="safar", connect_timeout=5, autocommit=True,
                           options="-c lock_timeout=4s -c statement_timeout=30s")
except Exception as e:
    for t in sorted(WANTED) or sorted(QUERIES) + [w.__name__ for w in WRITES]:
        report(t, False, f"The database did not answer. Wait a few seconds, then press Check again. ({first_line(e)})")
    raise SystemExit(0)

for task, q in QUERIES.items():
    if not WANTED or task in WANTED:
        guarded(task, check_query, conn, task, q)

for check in WRITES:
    if not WANTED or check.__name__ in WANTED:
        guarded(check.__name__, check, conn)
