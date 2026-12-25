import r



def claim(decided_at):
    """A whole row, as in the export: there, the status of an open claim is pending."""
    return {"claim_id": "DS-26-10999", "received_at": "2026-08-03 10:00", "decided_at": decided_at, "vehicle": "car", "amount_rs": "20000", "channel": "email",
            "status": "approved" if decided_at else "pending"}


OPEN, TWO_DAYS, HALF = claim(""), claim("2026-08-05 10:00"), claim("2026-08-03 22:00")
HOUR, AT_ONCE = claim("2026-08-03 11:00"), claim("2026-08-03 10:00")


def test_baseline_days():
    def check():
        from baseline import baseline_days, days_to_decide, load_claims
        try:
            days_to_decide(OPEN)
        except ValueError as e:
            if "''" in str(e):  # strptime got the empty text
                return r.failed("baseline_days", "A claim with an empty decided_at is still open. There is no time in it that strptime could read, so "
                                "look for that case first, and return None for it.")
            raise
        if days_to_decide(OPEN) is not None:
            return r.failed("baseline_days", "A claim with an empty decided_at is still open: days_to_decide should return None for it, "
                            "so it is left out of the average instead of counting as 0 days.", None, days_to_decide(OPEN))
        got = days_to_decide(TWO_DAYS)
        if got is None:
            return r.failed("baseline_days", "From 3 August 10:00 to 5 August 10:00 is 2 days, and days_to_decide gave back None for this decided claim. "
                            "Does it `return` the days? (print only shows them.)", 2.0, got)
        if got == -2.0:
            return r.failed("baseline_days", "The number is right, except for its sign. Take the earlier moment away from the later one: decided minus received.", 2.0, got)
        if abs(got - 2.0) > 1e-9:
            return r.failed("baseline_days", "From 3 August 10:00 to 5 August 10:00 is 2 days. Turn both strings into datetimes with "
                            "datetime.strptime(text, FMT) and divide the difference's total_seconds() by 86400.", 2.0, got)
        if abs((days_to_decide(HALF) or 0) - 0.5) > 1e-9:
            return r.failed("baseline_days", "12 hours should be 0.5 days: use total_seconds() / 86400, not .days (which drops the hours).",
                            0.5, days_to_decide(HALF))
        if abs((days_to_decide(HOUR) or 0) - 1 / 24) > 1e-6:
            return r.failed("baseline_days", "A claim decided after one hour took 1/24 of a day, 0.0417. days_to_decide keeps the whole fraction. Only the "
                            "average, in baseline_days, is rounded.", round(1 / 24, 4), days_to_decide(HOUR))
        got = baseline_days([TWO_DAYS, HALF, OPEN])
        if got == 12.5:
            return r.failed("baseline_days", "baseline_days gives 12.5 for three other claims, too. It has to work with the claims that it gets as its "
                            "argument.", 1.2, got)
        if got not in (1.2, 1.3):
            return r.failed("baseline_days", "The average of 2 days and 0.5 days, with the open claim left out, is 1.25, rounded to 1.2. "
                            "Skip the None values before dividing, and round to 1 decimal place.", 1.2, got)
        if (got := baseline_days([TWO_DAYS, AT_ONCE])) != 1.0:
            return r.failed("baseline_days", "One claim took 2 days, and one was decided in the minute in which it came: 0.0 days. That claim has a decision, so "
                            "it counts, and the average is 1.0. An `if days:` leaves it out, because 0.0 counts as False. Ask `is not None`.", 1.0, got)
        got = baseline_days(load_claims())
        if got != 12.5:
            return r.failed("baseline_days", "On Deccan Shield's real export the average should be 12.5 days.", 12.5, got)
        r.passed("baseline_days", "12.5 days is the number every later chapter is measured against. Without it, \"faster\" means nothing.")
    r.task("baseline_days", check)


def test_adjuster_hours():
    def check():
        from baseline import adjuster_hours, load_claims
        claims = load_claims()
        got = adjuster_hours(claims)
        if got != 10.8:
            if got == round(len(claims) * 35 / 60, 1):
                return r.failed("adjuster_hours", "That is the hours for the whole quarter. Divide by the 13 weeks first: claims per week is "
                                "len(claims) / weeks.", 10.8, got)
            if got == round(len(claims) / 13 * 35, 1):
                return r.failed("adjuster_hours", "These are the minutes of one week. An hour has 60 of them.", 10.8, got)
            if got == round(len(claims) // 13 * 35 / 60, 1):
                return r.failed("adjuster_hours", "240 claims over 13 weeks is 18.46 claims a week. `//` throws the fraction away and makes 18 of it. `/` "
                                "keeps it.", 10.8, got)
            if got is None:
                return r.failed("adjuster_hours", "The function gave back nothing. Its answer needs a `return`; print only shows it.", 10.8, got)
            return r.failed("adjuster_hours", "240 claims over 13 weeks is 18.5 claims a week; at 35 minutes each that is 10.8 hours, "
                            "rounded to 1 decimal place.", 10.8, got)
        if adjuster_hours(claims[:26], minutes_per_claim=60, weeks=2) != 13.0:
            return r.failed("adjuster_hours", "Use the minutes_per_claim and weeks arguments, not fixed numbers: 26 claims over 2 weeks at 60 "
                            "minutes is 13.0 hours a week.", 13.0, adjuster_hours(claims[:26], minutes_per_claim=60, weeks=2))
        r.passed("adjuster_hours", "Hours of people's time are what a customer feels, and pays for. You can now say what the problem costs.")
    r.task("adjuster_hours", check)
