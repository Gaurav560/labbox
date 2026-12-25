"""Hidden check for one challenge: the next train. Here stand the inputs, a right function and the typical slips; common.py does the rest."""
import random

from common import Case, check


def right(timetable, now):
    return min([t for t in timetable if t >= now] or timetable, default=None)  # two digits each, so the texts are in the order of the day


def minutes(time):
    return int(time[:2]) * 60 + int(time[3:])


# ---------- what people typically get wrong ----------

def later(timetable, now):
    return sorted(t for t in timetable if t >= now)


def only_after(timetable, now):
    return min([t for t in timetable if t > now] or timetable, default=None)


def nothing_at_night(timetable, now):
    return min(later(timetable, now), default=None)


def first_that_fits(timetable, now):
    return next((t for t in timetable if t >= now), min(timetable, default=None))


def first_that_fits_or_first(timetable, now):
    return next((t for t in timetable if t >= now), timetable[0] if timetable else None)


def first_in_the_list(timetable, now):
    return min(later(timetable, now) or timetable[:1], default=None)


def latest_at_night(timetable, now):
    return min(later(timetable, now) or [max(timetable)]) if timetable else None


def nearest(timetable, now):
    return min(timetable, key=lambda t: abs(minutes(t) - minutes(now)), default=None)


def last_of_the_day(timetable, now):
    return max(later(timetable, now) or timetable, default=None)


def last_or_nothing(timetable, now):
    return max(later(timetable, now), default=None)


def always_the_earliest(timetable, now):
    return min(timetable, default=None)


def by_the_hour(timetable, now):
    return min([t for t in timetable if t[:2] >= now[:2]] or timetable, default=None)


def minutes_apart(timetable, now):
    return min([t for t in timetable if t[:2] >= now[:2] and t[3:] >= now[3:]] or timetable, default=None)


def numbered(number):
    """A function that puts the times in the order of a wrong number."""
    def wrong(timetable, now):
        ordered = sorted(sorted(timetable), key=lambda t: number(int(t[:2]), int(t[3:])))
        return next((t for t in ordered if number(int(t[:2]), int(t[3:])) >= number(int(now[:2]), int(now[3:]))), ordered[0] if ordered else None)
    return wrong


def midnight_is_nothing(timetable, now):
    best = None
    for t in timetable:
        if t >= now and (not best or minutes(t) < best):
            best = minutes(t)
    best = best or min(map(minutes, timetable), default=None)
    return None if best is None else f"{best // 60:02d}:{best % 60:02d}"


def own_timetable(timetable, now):
    return right(["06:45", "09:10", "18:30"], now)


ORDER = "Your numbers do not grow with the day: a later time must have a bigger one. An hour has 60 minutes, so 06:45 is 6 * 60 + 45."
SLIPS = [
    (only_after, "A train that leaves exactly now has not left yet. Ask with >=, and not with >."),
    (nothing_at_night, "When no train is left today, the next one is the first train of tomorrow: the earliest time in the timetable."),
    (first_that_fits, "Your function takes the first time in the list that fits, and the timetable can stand in any order. Of all that fit, the "
                      "earliest is the next train."),
    (first_that_fits_or_first, "Your function counts on a list that is in order, and the timetable can stand in any order."),
    (first_in_the_list, "timetable[0] is only the time that happens to stand first in the list. After the last train, look for the earliest of all."),
    (latest_at_night, "When nothing is left today, your function gives the latest train, and that one has just left. The first train of tomorrow is the "
                      "earliest in the timetable. (Position -1 is the end of a list.)"),
    (nearest, "That is the train that is closest to now, and it has left already."),
    (last_of_the_day, "That is the last one. Of all the trains that are still to come, the earliest is the next."),
    (last_or_nothing, "That is the last train of today. If your loop puts every train that fits over the one before, stop it at the first."),
    (always_the_earliest, "Your function gives the earliest train of the day, whatever the time is. If there is an else with a return in your loop, it "
                          "ends the function on the first lap. Only after the loop is it certain that no train is left."),
    (by_the_hour, "Your comparison looks at the hours alone. When it is 09:07, the train of 09:05 has left."),
    (minutes_apart, "Your comparison asks about the minutes on their own. At 09:55, the train of 10:05 is still to come, although 5 is less than 55."),
    (numbered(lambda h, m: h + m), ORDER),
    (numbered(lambda h, m: h * 100 + m * 60), ORDER),
    (numbered(lambda h, m: h * 60 + m * 60), ORDER),
    (midnight_is_nothing, "00:00 is 0 minutes after midnight, and Python counts 0 as false. Ask with is None whether you have found a train."),
    (own_timetable, "Your function looks at a timetable of its own, whatever it is given. Use the parameter."),
]


def look(fn, args, got, want) -> str:
    """What the answer itself shows."""
    timetable, now = args
    if want is None:
        return "An empty timetable has no train, and the answer for that is None itself."
    if isinstance(got, (list, tuple)):
        return "That is more than one thing. The answer is one time, as a text." if len(got) > 1 else "The time lies inside of a list. Give back the time itself."
    if isinstance(got, int) and not isinstance(got, bool) and got == minutes(want):
        return "That is the number of minutes since midnight. The answer is the time as it stands in the timetable, a text."
    if isinstance(got, str) and got == now and now not in timetable:
        return "That is now itself, and no train leaves at that time. When nothing is left today, take the earliest time in the timetable."
    if isinstance(got, str) and want in got:
        return "The time is right, and there is more around it. Give back the time alone, as it stands in the timetable."
    try:
        hours, mins = got.split(":")
        return "The right time, but hours and minutes need two digits each. The text from the timetable has them already." if (
            int(hours) * 60 + int(mins) == minutes(want)) else ""
    except (AttributeError, ValueError):
        return ""


def why(timetable, now) -> str:
    if not timetable:
        return "An empty timetable has no train, so the answer is None. Ask about that first."
    best = right(timetable, now)
    return ("That train leaves exactly now, so it can still be taken." if best == now else
            f"At {now} nothing is left for today, and {best} is the first train of tomorrow." if best < now else
            f"Of the trains that are still to come after {now}, {best} is the first.")


def case(*timetable, now):
    return Case(list(timetable), now, want=right(timetable, now), tip=why(timetable, now))


def thrown(times=40):
    """Small timetables from a die that always falls the same way. The minutes lie close together, and midnight is in it."""
    rng = random.Random(3)
    some = [f"{h:02d}:{m:02d}" for h in (0, 5, 9, 10, 18, 23) for m in (0, 5, 10, 45, 55, 59)]
    return [case(*rng.sample(some, rng.randint(1, 6)), now=rng.choice([*some, "00:00", "23:59"])) for _ in range(times)]


check("next_departure", "w02-next-train/trains.py", "next_departure", [
    case("06:45", "09:10", "18:30", now="08:00"),
    case("06:45", "09:10", "18:30", now="09:10"),
    case("18:30", "06:45", now="23:50"),
    case(now="10:00"),
    case("13:05", "07:30", "21:00", now="13:06"),
    case("21:00", "13:05", "07:30", now="06:00"),
    case("09:05", "09:12", "10:02", now="09:07"),
    case("09:50", "10:05", now="09:55"),
    case("09:59", "12:00", now="10:00"),
    case("05:10", "00:00", now="23:59"),
    case("00:00", "05:10", now="00:00"),
    case("12:30", now="12:31"),
    case("21:15", "08:20", "21:20", now="21:16"),
    *thrown(),
], slips=SLIPS, look=look, done="Solved. This goes wrong in real apps at the edges of the day: the train that leaves this very minute, and the hours after "
                                "the last one. Your function is right at both.")
