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
CONFIRMED = "AND b.status = 'confirmed'"
REPORT = ("WITH t AS (SELECT route_id, COUNT(*) AS trips FROM trips t WHERE {november} GROUP BY route_id), "
          "b AS (SELECT t.route_id, COUNT(*) AS bookings, SUM(b.amount_paise) AS revenue FROM bookings b "
          "JOIN trips t ON t.id = b.trip_id WHERE {status} AND {november} GROUP BY t.route_id) "
          "SELECT r.id, f.name, c.name, t.trips, COALESCE(b.bookings, 0), COALESCE(b.revenue, 0) FROM routes r "
          "JOIN cities f ON f.id = r.from_city_id JOIN cities c ON c.id = r.to_city_id JOIN t ON t.route_id = r.id "
          "LEFT JOIN b ON b.route_id = r.id ORDER BY 6 DESC, r.id")
NOVEMBER = "t.departs_at >= '2026-11-01' AND t.departs_at < '2026-12-01'"
ONE_JOIN_REPORT = ("SELECT r.id, f.name, c.name, COUNT({count}), COUNT(b.id), SUM(b.amount_paise) FROM routes r "
                   "JOIN cities f ON f.id = r.from_city_id JOIN cities c ON c.id = r.to_city_id "
                   "JOIN trips t ON t.route_id = r.id JOIN bookings b ON b.trip_id = t.id "
                   "WHERE b.status = 'confirmed' AND " + NOVEMBER + " GROUP BY r.id, f.name, c.name ORDER BY 6 DESC, r.id")
BEST = ("SELECT p.name, COUNT(*), SUM(b.amount_paise), {rank} OVER (ORDER BY SUM(b.amount_paise) DESC) FROM bookings b "
        "JOIN passengers p ON p.id = b.passenger_id {where} GROUP BY {by} ORDER BY 3 DESC{tie} LIMIT 5")
PAID_TOO = "The money of cancelled bookings is in these totals. Add up only the bookings whose status is 'confirmed'."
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
NEW_PASSENGER = "INSERT INTO passengers (id, name, phone, email, city_id) VALUES (99001, 'Test', '9800000000', NULL, 1)"

QUERIES = {
    # chapter 1: why databases exist
    "count_cities": Q("01-why-databases/q1.sql", "SELECT COUNT(*) FROM cities",
        wrong=[("SELECT COUNT(*) FROM routes", "16 is the number of routes. The cities are in the table called cities.")],
        probes=[("INSERT INTO cities (id, name, state) VALUES (99001, 'Test city', 'Test')", NOT_COUNTED % "city")]),
    "first_trips": Q("01-why-databases/q2.sql", "SELECT id, departs_at FROM trips ORDER BY id LIMIT 5", True,
        wrong=[("SELECT id, departs_at FROM trips ORDER BY id DESC LIMIT 5",
                "These are the last five trips: DESC sorts from the highest id down. The task wants the lowest ids, lowest first."),
               ("SELECT id, departs_at FROM trips ORDER BY departs_at LIMIT 5",
                "These five are the first by the time they leave. The task wants the five lowest ids: sort by id."),
               ("SELECT id, departs_at FROM trips ORDER BY departs_at, id LIMIT 5",
                "These five are the first by the time they leave. The task wants the five lowest ids: sort by id."),
               ("SELECT id, departs_at FROM trips", "That is every trip. Keep only the first five, with LIMIT.")]),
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
                "OR keeps a row when one of the two conditions is true. Both must be true here: use AND.")]),
    "q_count_refunds": Q("02-asking-for-rows/q2.sql", "SELECT COUNT(*) FROM bookings WHERE status = 'cancelled'",
        names=["cancelled"],
        wrong=[("SELECT COUNT(*) FROM bookings", "That counts every booking. Count only those whose status is 'cancelled'."),
               ("SELECT COUNT(*) FROM bookings WHERE status = 'confirmed'",
                "That counts the confirmed bookings. The report needs the cancelled ones.")],
        probes=[("INSERT INTO bookings (id, trip_id, passenger_id, seat_no, status, booked_at, amount_paise) "
                 f"SELECT 99999001, {FREE_TRIP}, 1, 1, 'cancelled', now(), 33000", NOT_COUNTED % "cancelled booking")]),
    # chapter 3: sorting and shaping
    "longest_routes": Q("03-sorting-and-shaping/q1.sql",
        "SELECT id, distance_km FROM routes ORDER BY distance_km DESC, id LIMIT 3", True,
        wrong=[("SELECT id, distance_km FROM routes ORDER BY distance_km DESC LIMIT 3",
                "Routes 9 and 10 are both 710 km, and your query does not say which of them comes first, so the database "
                "picked one. The task says: the lower id first. Add that second rule to ORDER BY."),
               ("SELECT id, distance_km FROM routes ORDER BY distance_km DESC, id DESC LIMIT 3",
                "The distances are right. For equal distances the task wants the lower id first, and yours has the higher one first."),
               ("SELECT id, distance_km FROM routes ORDER BY distance_km LIMIT 3",
                "These are short routes: without DESC, ORDER BY starts with the smallest. The task wants the longest."),
               ("SELECT id, distance_km FROM routes ORDER BY id LIMIT 3",
                "Your first rule is the id, so these are simply routes 1, 2 and 3. No two routes share an id, and so the distance never decides "
                "anything. The distance comes first in ORDER BY, and the id after it, as the second rule.",
                r"order\s+by\s+(?:(?:\w+\.)?id|1)\b"),
               ("SELECT id, distance_km FROM routes ORDER BY distance_km, id LIMIT 3",
                "These are the shortest routes: without DESC, ORDER BY starts with the smallest. The task wants the longest."),
               ("SELECT id, distance_km FROM routes", "That is every route. Keep only the first three, with LIMIT.")],
        probes=[("UPDATE routes SET distance_km = distance_km WHERE id IN (9, 15)",
                 "Your three routes are right today, but only by luck: some routes are equally long, and your ORDER BY does "
                 "not say which comes first. Add the second rule from the task: the lower id first.")]),
    "distinct_operators": Q("03-sorting-and-shaping/q2.sql", "SELECT DISTINCT operator FROM buses ORDER BY operator", True,
        wrong=[("SELECT operator FROM buses",
                "Every bus gave its operator's name, so the names repeat. Each name should come once: that is what DISTINCT does.")]),
    # chapter 4: text, numbers, dates and NULL
    "night_trips": Q("04-text-dates-null/q1.sql",
        "SELECT id, departs_at FROM trips WHERE departs_at >= '2026-11-15 21:00' AND departs_at < '2026-11-16' "
        "ORDER BY departs_at, id", True,
        wrong=[("SELECT id, departs_at FROM trips WHERE departs_at >= '2026-11-15 21:00'",
                "That is every trip from 21:00 on 15 November on, the following days too. Say where the 15th ends as well."),
               ("SELECT id, departs_at FROM trips WHERE departs_at >= '2026-11-15' AND departs_at < '2026-11-16'",
                "That is the whole of 15 November. The task wants only the trips that leave at 21:00 or later.")],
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
                "No passenger has an empty text as email. A missing email is NULL, and NULL has its own test: IS NULL.")],
        probes=[(NEW_PASSENGER, NOT_COUNTED % "passenger without an email")]),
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
                "join cities two times, each time with an alias and an ON of its own.")],
        empty="No rows. Look at each ON. One join cannot match from_city_id and to_city_id together: no route starts and ends in the same city. "
              "So join cities two times, and let each ON use the alias of its own join."),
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
        empty="No rows. Does your join keep a passenger who has no booking? A plain JOIN drops them. LEFT JOIN keeps every row of the table in "
              "front of it, so passengers must stand there, and the ON compares the booking's passenger_id with the passenger's id. Then such a "
              "passenger has NULL on the booking's side.",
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
               (f"SELECT bu.operator, SUM(t.fare_paise) {SALES} WHERE b.status = 'confirmed' GROUP BY bu.operator", FARE_ADDED)],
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
                "That counts trips. Busiest means the most confirmed bookings, so the bookings have to be joined in.")],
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
        probes=[("INSERT INTO routes (id, from_city_id, to_city_id, distance_km) VALUES (99001, 1, 8, 5000)",
                 "Right today, but your query does not work the average out from the routes. We added one very long route for a moment: the average "
                 "moved, and your list did not follow. Did you type the number? Let a subquery on routes work it out each time.")]),
    "almost_full": Q("07-subqueries-and-ctes/q2.sql", SOLD.format(only=CONFIRMED, full="confirmed >= 0.9 * seats"),
        wrong=[(SOLD.format(only="", full="confirmed >= 0.9 * seats"),
                "That counts cancelled seats as sold, so the buses look fuller than they were. Count only confirmed bookings."),
               (SOLD.format(only=CONFIRMED, full="confirmed > 0.9 * seats"),
                "Close: a bus that is exactly 90% full is missing. \"At least\" includes the 90% itself, so use >=."),
               (SOLD.format(only=CONFIRMED, full="confirmed / seats >= 0.9"),
                "confirmed / seats divides whole numbers, so 28 / 30 gives 0 (chapter 3). Compare confirmed with 0.9 * seats instead."),
               (SOLD.format(only=CONFIRMED, full="true"), "That counts every trip. Keep only those at least 90% full.")],
        probes=[("UPDATE bookings SET status = 'cancelled' WHERE trip_id = (SELECT b.trip_id FROM bookings b JOIN trips t ON t.id = b.trip_id "
                 "JOIN buses bu ON bu.id = t.bus_id WHERE b.status = 'confirmed' GROUP BY b.trip_id, bu.seats "
                 "HAVING COUNT(*) >= 0.95 * bu.seats ORDER BY b.trip_id LIMIT 1)",
                 "{was} is right today, but it does not come from counting: with one full trip cancelled for a moment, the answer "
                 "should be {want}, and your query said {got}. Let the query count the trips."),
                WRONG_KEY]),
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
                "WHERE b.status = 'confirmed' GROUP BY bu.operator", FARE_ADDED)],
        probes=[WRONG_KEY, *paid_more()]),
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
                "FROM bookings b JOIN trips t ON t.id = b.trip_id WHERE b.status = 'confirmed' GROUP BY 1", FARE_ADDED)],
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
                (["INSERT INTO routes (id, from_city_id, to_city_id, distance_km) VALUES (99001, 1, 8, 1200)",
                  new_trip("2026-11-20 09:00", route=99001)],
                 "Right for today's routes, but a route that ran in November without a single confirmed booking must be in the "
                 "report too, with 0 bookings and 0 revenue. LEFT JOIN keeps such a route, and COALESCE turns its NULLs into 0.")]),
    "top_passengers": Q("14-capstone/q2.sql", BEST.format(rank="RANK()", where="WHERE b.status = 'confirmed'", by="p.id, p.name", tie=", p.id"),
        True, ["name", "trips", "spent_paise", "rank"],
        wrong=[(BEST.format(rank="RANK()", where="WHERE b.status = 'confirmed'", by="p.name", tie=""),
                "Different passengers can have the same name, and your groups put them together. Group by the passenger's id as well."),
               (BEST.format(rank="RANK()", where="", by="p.id, p.name", tie=", p.id"), PAID_TOO),
               (BEST.format(rank="ROW_NUMBER()", where="WHERE b.status = 'confirmed'", by="p.id, p.name", tie=", p.id"), SAME_SPEND),
               (BEST.format(rank="ROW_NUMBER()", where="WHERE b.status = 'confirmed'", by="p.id, p.name", tie=""), SAME_SPEND)],
        probes=[*paid_more(" AND passenger_id = 1219"),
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
]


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
    sql = re.sub(r"'(?:[^']|'')*'", "''", sql)
    while re.search(r"\([^()]*\)", sql):
        sql = re.sub(r"\([^()]*\)", " ", sql)
    return " ".join(sql.lower().split())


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


def sizes(want, got):
    return (short(want), short(got)) if len(want) == len(got) else (f"{len(want)} rows", f"{len(got)} rows")


def broken(e):
    """The learner's tables are not what the course needs."""
    return (f"Safar's tables are not complete: {first_line(e)}. Put them back with {RESTORE} (your own files stay), then "
            "press Check again.")


# ---------- query tasks ----------

def slip(body, msg):
    """Mistakes that show in the query's own text, where Postgres's message points somewhere else. None: no such mistake."""
    plain = re.sub(r"'(?:[^']|'')*'", "''", body)  # without the texts in single quotes
    named = re.search(r"\bas\s+'([^']*)'", body, re.I)
    if named and "syntax error" in msg:
        return f"A name after AS stands without quotes: AS {named.group(1)}. Single quotes are only for texts in the data."
    day = re.search(r'(?<![\w"])\d{4}-\d\d?-\d\d?', plain)
    if day:
        return (f"A date needs single quotes around it: '{day.group(0)}'. Without them Postgres reads {day.group(0)} as a calculation with "
                "two minus signs.")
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
    if word and re.search(rf'(?:\bas|\))\s+"?{name}"?\s*(?:,|\bfrom\b)', body, re.I):  # a name from the query's own SELECT
        hint = (f"{word.group(1)} is the name that your query gives to a column of its answer. The last ORDER BY knows it, when it stands there alone. "
                "WHERE, HAVING and the inside of OVER do not know it yet: write the calculation out again there.")
    elif word and not hint and re.search(rf'(?:[=<>]|\bi?like|\bin\s*\([^()]*?)\s*"?{name}\b', body, re.I):  # behind a comparison: a text
        hint = f"If you meant the text {word.group(1)}, put it in single quotes: '{word.group(1)}'."
    elif word and not hint:
        hint = "No table in this query has a column with that name. In psql, \\d and the name of a table list its columns."
    for pattern, advice in ADVICE:
        if re.search(pattern, msg):
            hint = advice
    if file.startswith("07") and "not allowed in WHERE" in msg:  # HAVING would lead away from this chapter's answer
        hint = ("WHERE looks at one row at a time, before there is any average. Work the average out in a query of its own, and put that query, in "
                "brackets, where the number would stand.")
    return f"{file} failed: {msg}. {slip(body, msg) or hint}".strip()


def check_query(conn, task, q):
    file, text = q.file, read(q.file)
    found = statements(text)
    if not found or found == ["SELECT 1"]:
        return report(task, False, f"{file} has no query yet. Write it below the comment lines, then run it: {run_line(file)}")
    if re.search(r"^\s*safar[-=*!'(\"]*#", text, re.M):
        return report(task, False, f"{file} holds psql's prompt (safar=#) too. Keep only the query itself in the file.")
    if any(s.startswith("\\") for s in found):
        return report(task, False, f"{file} holds a psql command that starts with \\. Keep only the query itself in the file.")
    if len(found) > 1:
        cut = any(re.match(r"with\b", s, re.I) and "select" not in main_query(s) for s in found)  # a ; between WITH and its main query
        return report(task, False, f"{file} should hold one query, and it has {len(found)}. "
                      + ("A WITH and the main query under it are one query: no ; stands between them." if cut else "Keep the one that answers the task."))
    body = found[0]
    try:
        _, want = ask(conn, q.ref)
    except psycopg.errors.LockNotAvailable:
        raise
    except psycopg.Error as e:
        return report(task, False, broken(e))
    try:
        cols, got = ask(conn, body)
    except (psycopg.Error, ValueError) as e:
        return report(task, False, query_error(file, body, e))
    if len(cols) != len(want[0]):
        return report(task, False, f"{file} returns {len(cols)} column(s); the answer has {len(want[0])}.",
                      f"{len(want[0])} column(s)", f"{len(cols)} column(s): {', '.join(cols)}")
    if (got if q.ordered else by_value(got)) != (want if q.ordered else by_value(want)):
        return report(task, False, *explain(conn, q, body, want, got, cols))
    if q.names and any(n and n != c.lower() for n, c in zip(q.names, cols)):
        names = ", ".join(n for n in q.names if n)
        what = (f"The number is right. Only its name is missing: write AS {names} after it." if len(cols) == 1 else
                f"Every value is right. Only the names of the columns are not: the task asks for {names}. AS gives a column its name.")
        return report(task, False, what, ", ".join(n or c for n, c in zip(q.names, cols)), ", ".join(cols))
    if q.ordered and len(want) > 1 and "order by" not in main_query(body):
        return report(task, False, f"{file} gives the right rows, but only by luck: the result has no ORDER BY, and without one "
                      "Postgres may return rows in any order. Add the ORDER BY the task asks for.")
    luck = second_look(conn, q, body, want)
    if luck:
        return report(task, False, *luck)
    report(task, True, f"{len(got)} rows, all correct." if len(want) > 1 else "Correct.")


def shown(value):
    return "NULL" if value is None else value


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


def explain(conn, q, body, want, got, cols):
    """(message, expected, actual) for a wrong answer: the usual mistakes by name, everything else by its first difference."""
    if re.search(r"(=|<>|!=)\s*null\b", body, re.I):
        return (f"{q.file} compares with NULL using = or <>, which is never true. Use IS NULL or IS NOT NULL.", *sizes(want, got))
    if q.ordered and by_value(got) == by_value(want):
        first = next(i for i, (a, b) in enumerate(zip(got, want)) if a != b)
        return (f"{q.file} returns the right rows, in the wrong order. {about_order(body, want, got)}", short(want[first:]), short(got[first:]))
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
        return q.empty or no_rows(q.file, body), *sizes(want, got)
    if len(got) > MAX_ROWS:
        return (f"{q.file} returns more than {MAX_ROWS} rows; the answer has {len(want)}. Does every join have its ON?",
                f"{len(want)} rows", f"more than {MAX_ROWS} rows")
    if len(got) != len(want):
        joins = re.search(r"\bjoin\b|\bfrom\s+\w+(\s+\w+)?\s*,", body, re.I) and len(got) > 10 * len(want)
        if len(want) == len(want[0]) == 1:  # every task with one number counts something
            return (f"The task asks for one number, and {q.file} returns {len(got)} rows. If they are the right rows, let COUNT(*) count them.",
                    "one row", f"{len(got)} rows")
        ask_about = ("Does every join have the right ON, and does a WHERE keep only the rows you want?" if joins else
                     "Which rows are too many, or missing?")
        return (f"{q.file} returns {len(got)} row(s); the answer has {len(want)}. {ask_about}",
                f"{len(want)} rows", f"{len(got)} rows")
    if len(want[0]) > 1 and all(by_value(a) == by_value(b) for a, b in zip(got, want)):
        return "The values are right, but the columns stand in another order than the task asks for.", short(want), short(got)
    if len(want) == 1 and len(want[0]) == 1:
        if got[0][0] == 0 and re.search(r"'[^']+'", body):
            return (f"{q.file} answers 0: no row passes its conditions. A text must match letter for letter, so 'Cancelled' and 'canceled' "
                    "are not 'cancelled'.", short(want), short(got))
        return f"{q.file} answers {shown(got[0][0])}, and that is not the right number. Which rows does it count?", short(want), short(got)
    if not q.ordered:
        got, want = by_value(got), by_value(want)
    first = next(i for i, (a, b) in enumerate(zip(got, want)) if a != b)
    column = next(i for i, (a, b) in enumerate(zip(got[first], want[first])) if a != b)
    name = cols[column] if len(set(cols)) == len(cols) and cols[column] != "?column?" else f"column {column + 1}"
    return (f"Row {first + 1} of {q.file} is different: {name} should be {shown(want[first][column])}, and yours is {shown(got[first][column])}.",
            short(want[first:]), short(got[first:]))


def second_look(conn, q, body, today):
    """The query must stay right when the data changes a little. (message, expected, actual) when it does not."""
    for changes, message, *pattern in q.probes:
        if pattern and not re.search(pattern[0], body, re.I):
            continue
        changes = [changes] if isinstance(changes, str) else changes
        try:
            _, want = ask(conn, q.ref, changes)
            _, got = ask(conn, body, changes)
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


def open_elsewhere(conn):
    """Another psql has said BEGIN, and neither COMMIT nor ROLLBACK since."""
    return one(conn, "SELECT COUNT(*) FROM pg_stat_activity WHERE datname = current_database() AND pid <> pg_backend_pid() "
               "AND state LIKE 'idle in transaction%'") > 0


def not_yet(conn, file, what):
    """Why a change is not in the database: nothing written, still open, never committed, or not run."""
    found = statements(read(file))
    first = {s.split()[0].upper() for s in found}
    if open_elsewhere(conn):
        what += (" Another psql still has a transaction open, and nothing it changed is saved yet: type COMMIT; there to keep its "
                 "changes, or ROLLBACK; to drop them.")
    if not found:
        return f"{what} Write the SQL in {file}, below the comment lines, then run it: {run_line(file)}"
    if first & {"BEGIN", "START"} and not first & {"COMMIT", "END"}:
        return (f"{what} {file} says BEGIN but never COMMIT, so Postgres threw its changes away when psql closed. Add COMMIT; at the "
                "end and run it again.")
    return f"{what} {file} has SQL in it: run it, and read what psql answers: {run_line(file)}"


WHOLE = ("integer", "bigint", "smallint")


def reviews_table(conn):
    t, file = "reviews_table", "09-tables-and-constraints/reviews.sql"
    cols = columns(conn, "reviews")
    if not cols:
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
    for c in ("booking_id", "stars"):
        if cols[c].type not in WHOLE:
            return report(t, False, f"{c} should hold whole numbers, so its type is integer." + again, "integer", cols[c].type)
    fk = points_at(conn, "reviews", "booking_id")
    if fk != "bookings":
        return report(t, False, "booking_id should be a foreign key to bookings, so a review can only be about a real booking." + again,
                      "REFERENCES bookings(id)", fk or "no foreign key")
    for c in ("booking_id", "stars"):
        if cols[c].empty_ok:
            return report(t, False, f"{c} may be left empty now, and a review always has one: make it NOT NULL." + again,
                          "NOT NULL", "may be empty")
    if not cols["comment"].empty_ok:
        return report(t, False, "comment is optional: leave NOT NULL out for that column." + again, "may be empty", "NOT NULL")
    if not cols["created_at"].type.startswith("timestamp"):
        return report(t, False, "created_at should hold a day and a time: use the type timestamp." + again, "timestamp", cols["created_at"].type)
    if not cols["created_at"].filled_in:
        return report(t, False, "created_at should fill itself in: give it a DEFAULT (now())." + again, "DEFAULT now()", "no default")
    if cols["created_at"].empty_ok:
        return report(t, False, "created_at fills itself in, but somebody could still store NULL there: make it NOT NULL too." + again,
                      "NOT NULL", "may be empty")
    # The trial rows bring their own id, so Check does not use up the ids of the learner's table.
    booking = one(conn, "SELECT id FROM bookings b WHERE NOT EXISTS (SELECT 1 FROM reviews r WHERE r.booking_id = b.id) ORDER BY id LIMIT 1")
    trial = "INSERT INTO reviews (id, booking_id, stars) OVERRIDING SYSTEM VALUE VALUES (-1, %s, %s)"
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
        # Every rule of this kind on bookings: its columns, its words, and how it is taken out.
        cur.execute("SELECT array_agg(a.attname::text ORDER BY a.attname), COALESCE(MIN(pg_get_constraintdef(con.oid)), MIN(pg_get_indexdef(c.oid))), "
                    "CASE WHEN MIN(con.conname) IS NULL THEN 'DROP INDEX ' || quote_ident(c.relname) "
                    "ELSE 'ALTER TABLE bookings DROP CONSTRAINT ' || quote_ident(MIN(con.conname)) END "
                    "FROM pg_index i JOIN pg_class c ON c.oid = i.indexrelid JOIN pg_attribute a ON a.attrelid = i.indrelid AND a.attnum = ANY(i.indkey) "
                    "LEFT JOIN pg_constraint con ON con.conindid = c.oid AND con.contype = 'u' "
                    "WHERE i.indrelid = 'bookings'::regclass AND i.indisunique AND NOT i.indisprimary GROUP BY c.oid, c.relname ORDER BY c.oid")
        rules = cur.fetchall()
    if seat is None:
        return report(t, False, f"There is no confirmed booking left to try the rule on. Put the data back with {RESTORE}.")
    error = refused(conn, "INSERT INTO bookings (id, trip_id, seat_no, passenger_id, status, booked_at, amount_paise) "
                    "VALUES (99999001, %s, %s, %s, 'confirmed', now(), 100)", *seat)
    pair = [r for r in rules if r[0] == ["seat_no", "trip_id"]]
    if error is None:
        accepted = f"A second booking for trip {seat[0]}, seat {seat[1]}, by another passenger, was accepted"
        if rules and not pair:
            return report(t, False, f"{accepted}, although bookings has the rule {rules[0][1]}. The rule has to be about trip_id and seat_no, and "
                          f"about nothing else. Take yours out with {rules[0][2]}; in psql, correct your file and run it again.",
                          "UNIQUE (trip_id, seat_no)", rules[0][1])
        return report(t, False, not_yet(conn, file, f"{accepted}: the rule is not there yet."), "refused", "accepted")
    if error.sqlstate != "23505":
        return report(t, False, f"The second booking was refused, but not by a UNIQUE rule: {first_line(error)}.")
    if not pair:
        more = ", ".join(c for c in rules[0][0] if c not in ("trip_id", "seat_no"))
        return report(t, False, f"The second booking was refused, but your rule looks at {more} too: {rules[0][1]}. The task wants a rule about "
                      f"trip_id and seat_no, and about nothing else. Take yours out with {rules[0][2]}; in psql, correct your file and run it "
                      "again.", "UNIQUE (trip_id, seat_no)", rules[0][1])
    report(t, True, "Two bookings can never take the same seat on the same trip: the database itself refuses.")


def add_trip(conn):
    t, file = "add_trip", "10-changing-data/add_trip.sql"
    with conn.cursor() as cur:
        cur.execute("SELECT route_id, bus_id, departs_at::text, fare_paise FROM trips WHERE id = 481")
        row = cur.fetchone()
    if row is None:
        return report(t, False, not_yet(conn, file, "There is no trip 481 yet."))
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
        # own examples change route 13, which is fine): only a fare that went up by exactly 10% counts.
        cur.execute("SELECT COUNT(*) FROM trips t JOIN (VALUES " + ", ".join(f"({r}, {f})" for r, f in ORIGINAL_FARES.items())
                    + ") AS o(route_id, fare) ON o.route_id = t.route_id WHERE t.route_id <> 7 AND t.fare_paise = o.fare * 110 / 100")
        others = cur.fetchone()[0]
    late, early = fares.get(True, []), fares.get(False, [])
    if not late or not early:
        return report(t, False, f"Route 7 has no trips any more. Put the data back with {RESTORE}.")
    if late == early == [64900]:
        if others:
            return report(t, False, f"{others} trip(s) on other routes went up by 10%, and route 7 did not." + back, "route 7 only", "other routes")
        return report(t, False, not_yet(conn, file, "Route 7's fares from 20 November are still 64900 paise."), "71390", "64900")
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
        return report(t, False, f"{others} trip(s) on other routes went up by 10% too. Did the UPDATE's WHERE miss the route?" + back)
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
        return report(t, False, not_yet(conn, file, "Booking 936 is still confirmed on trip 42, and nothing is booked on trip 74 yet."))
    if old[1] == "confirmed":
        return report(t, False, "Trip 74 has the new booking, but booking 936 is still confirmed: the passenger now holds two seats." + back,
                      "936 cancelled", "936 confirmed")
    if old[1] != "cancelled":
        return report(t, False, f"Booking 936 has the status '{old[1]}'. {SPELLING}" + back, "cancelled", old[1])
    if not new:
        return report(t, False, "Booking 936 was cancelled, but no booking was made on trip 74: the passenger has no seat now." + back,
                      "a booking on trip 74", "none")
    if len(new) != 1 or new[0][1:4] != (398, 1, "confirmed"):
        return report(t, False, "Trip 74 should have one confirmed booking: passenger 398, seat 1." + back, "[398, seat 1, confirmed]",
                      json.dumps([list(r[1:4]) for r in new]))
    fare = one(conn, "SELECT fare_paise FROM trips WHERE id = 74")
    if new[0][4] != fare:
        return report(t, False, "The new booking's amount should be trip 74's fare." + back, str(fare), str(new[0][4]))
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
        return report(t, False, not_yet(conn, file, "Trip 100 still has its 38 confirmed bookings."), "0", "38")
    if confirmed:
        return report(t, False, f"Trip 100 still has {confirmed} confirmed booking(s).", "0", str(confirmed))
    other = [s for s in now if s != "cancelled"]
    if other:
        return report(t, False, f"{now[other[0]]} booking(s) on trip 100 have the status '{other[0]}'. {SPELLING}" + back, "cancelled", other[0])
    if one(conn, "SELECT COUNT(*) FROM bookings WHERE trip_id <> 100 AND status = 'confirmed'") < 10000:
        return report(t, False, "Bookings on other trips were cancelled too. Only trip 100 was called off." + back)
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


NO_SEARCHES = ("The table searches is missing. Only Reset lab, pressed while chapter 12 is open, builds it again. It also puts your files "
               "back to the start, so copy what you want to keep first.")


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
    return not_yet(conn, file, what + has_now(idx))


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
        return report(t, False, f"{good[0]} is there, but Postgres does not use it for a passenger's searches. Run ANALYZE searches; in psql, "
                      "then press Check again.")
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
    if not in_plan(conn, good, "SELECT * FROM searches WHERE from_city_id = 1 AND to_city_id = 2 AND travel_date = '2026-11-20'"):
        return report(t, False, f"{good[0]} is there, but Postgres does not use it for the trip search. Run ANALYZE searches; in psql, then "
                      "press Check again.")
    report(t, True, "The app's trip search now uses one index for all three conditions, instead of reading the whole table.")


# ---------- chapter 13: designing tables ----------

def operators_table(conn):
    t, file = "operators_table", "13-designing-tables/operators.sql"
    cols = columns(conn, "operators")
    if not cols:
        return report(t, False, not_yet(conn, file, "There is no table called operators yet."))
    again = " To make the table again: run DROP TABLE operators CASCADE; in psql, correct your file, and run it."
    if "id" not in cols or "name" not in cols:
        return report(t, False, "operators needs an id and a name column." + again, "id, name", ", ".join(cols))
    pk = primary_key(conn, "operators")
    if pk != "id":
        return report(t, False, "id should be the primary key of operators, so that buses can point at it." + again, "PRIMARY KEY on id",
                      pk or "no primary key")
    if not cols["id"].filled_in:
        return report(t, False, "The database should fill in the id by itself: GENERATED ALWAYS AS IDENTITY." + again, "filled in", "must be given")
    if cols["id"].type not in WHOLE:
        return report(t, False, "id should be a whole number, so its type is integer: the next task gives every bus the id of its operator, as a whole "
                      "number." + again, "integer", cols["id"].type)
    with conn.cursor() as cur:
        cur.execute("SELECT name FROM operators ORDER BY name")
        names = [r[0] for r in cur.fetchall()]
        cur.execute("SELECT DISTINCT operator FROM buses ORDER BY operator")
        want = [r[0] for r in cur.fetchall()]
    if not names:
        return report(t, False, "The table operators is there, but it is empty. Fill it from the operator names in buses. (Did psql answer duplicate key "
                      "value? Then your SELECT brings the same name several times, and it needs DISTINCT.)", json.dumps(want), "[]")
    if len(names) != len(set(names)):
        return report(t, False, "Some operators are in the table more than once. Each name belongs there exactly once: take the DISTINCT "
                      "names from buses, and make the name UNIQUE." + again, json.dumps(want), json.dumps(names))
    if names != want:
        lost, extra = sorted(set(want) - set(names)), sorted(set(names) - set(want))
        if len(lost) == len(extra) == 1:  # one typo, or an operator that was renamed after the move
            return report(t, False, f"operators has '{extra[0]}', but in buses the operator is called '{lost[0]}', and Check compares the two. "
                          f"One UPDATE puts it right: UPDATE operators SET name = '{lost[0]}' WHERE name = '{extra[0]}';",
                          json.dumps(want), json.dumps(names))
        return report(t, False, "operators should hold each operator name from buses exactly once." + again, json.dumps(want), json.dumps(names))
    # The trial row brings its own id, so Check does not use up the ids of the learner's table.
    error = refused(conn, "INSERT INTO operators (id, name) OVERRIDING SYSTEM VALUE VALUES (-1, %s)", names[0])
    if error is None or error.sqlstate != "23505":
        return report(t, False, f"A second '{names[0]}' was accepted. An operator's name must be UNIQUE." + again, "refused", "accepted")
    if cols["name"].empty_ok:
        return report(t, False, "An operator without a name would be accepted. Make name NOT NULL." + again, "NOT NULL", "may be empty")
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
        return report(t, False, not_yet(conn, file, "buses has no operator_id column yet."))
    if "operator" not in cols:
        return report(t, False, "The old operator column is gone from buses. Keep it for now: Check compares with it. "
                      f"{RESTORE} brings it back (then run operators.sql and operator_id.sql again).")
    fk = points_at(conn, "buses", "operator_id")
    if fk != "operators":
        out = "Take the column out with ALTER TABLE buses DROP COLUMN operator_id; in psql, "
        if re.search(r"\breferences\s+(?:public\.)?operators\b", " ".join(statements(read(file))), re.I):  # the file is right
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
          index_passenger, index_trip_search, operators_table, buses_operator_id]


def guarded(task, check, *args):
    """Run one check. A database that is locked or broken becomes a message, not a crash."""
    try:
        check(*args)
    except psycopg.errors.LockNotAvailable:
        report(task, False, "Check had to wait for another psql that has a transaction open (a BEGIN without its COMMIT or ROLLBACK). "
               "Finish it there with COMMIT; or ROLLBACK;, then press Check again.")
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
