import json

import r
from fake_openai import Reply

EMAIL = "Dear Sir, my Activa MH12AB1234 was hit near Swargate on 3 October 2026. Policy DS-POL-40000. Estimate Rs 12,500."


def fields(**change):
    base = {"policy_no": "DS-POL-40000", "vehicle_reg": "MH12AB1234", "incident_date": "2026-10-03", "incident_type": "accident",
            "amount_rs": 12500, "photos_attached": True}
    return json.dumps({**base, **change})


def post(client, fake, answer, email=EMAIL):
    fake.script = lambda b: Reply(answer)
    return client.post("/triage", json={"email": email})


def c_post(client, fake, answer):
    """The endpoint's answer as a dict. When it crashes, the message names the claim and the learner's own line."""
    try:
        got = post(client, fake, answer).json()
    except Exception as e:  # noqa: BLE001
        raise r.Told(f"{_said(answer)}: {r.explain(e)}") from e
    return got if isinstance(got, dict) else {"draft": got}


def _said(answer):
    """The fields of one case that differ from the clean claim, in words for a message."""
    if not answer.startswith("{"):
        return "An email that the model could not read"
    clean, case = json.loads(fields()), json.loads(answer)
    return "A claim with " + ", ".join(f"{k} {v}" for k, v in case.items() if v != clean[k])


def test_triage_endpoint(fake):
    def check():
        from fastapi.testclient import TestClient
        from app import app
        c = TestClient(app)
        res = post(c, fake, fields()).json()
        if isinstance(res.get("reasons"), str):
            return r.failed("triage_endpoint", "reasons is a list with one text for each reason, and an empty list for a clean claim. Yours is one text.", [], repr(res["reasons"]))
        if res.get("draft") != "pay" or res.get("reasons") != []:
            return r.failed("triage_endpoint", "A clean claim (policy in force, registration matching, Rs 12,500) should be drafted \"pay\" with no reasons.",
                            {"draft": "pay", "reasons": []}, res)
        six, read = json.loads(fields()), res.get("fields")
        if not isinstance(read, dict) or {k: read[k] for k in six if k in read} != six:
            return r.failed("triage_endpoint", "The draft also carries the six fields, as a dict, under \"fields\": the adjuster wants to see what was read.",
                            json.loads(fields()), res.get("fields"))
        more = [str(k) for k in read if k not in six]  # something of the learner's own beside the six fields does no harm
        for change, why in (({"amount_rs": 50000}, "Exactly Rs 50,000 is inside the pilot (\"50,000 or less\")."),
                            ({"incident_date": "2026-04-01"}, "The policy's first day, 2026-04-01, is covered."),
                            ({"incident_date": "2027-03-31"}, "The policy's last day, 2027-03-31, is covered."),
                            ({"incident_date": None}, "The email gives no date, so there is nothing to compare with the policy period."),
                            ({"vehicle_reg": None}, "The email gives no registration, so there is nothing to compare with the policy."),
                            ({"photos_attached": False}, "Missing photos are no reason to refer: the adjuster sees photos_attached and asks for them.")):
            answer = c_post(c, fake, fields(**change))
            if answer.get("draft") != "pay" or answer.get("reasons") != []:
                return r.failed("triage_endpoint", why + " This claim should be drafted \"pay\".", {"draft": "pay", "reasons": []},
                                {k: answer.get(k) for k in ("draft", "reasons")})
        cases = [(fields(amount_rs=50001), ["above the pilot limit"]),
                 (fields(incident_date="2026-03-31"), ["incident outside the policy period"]),
                 (fields(amount_rs=61000, vehicle_reg="MH14HJ5656"), ["registration does not match the policy", "above the pilot limit"]),
                 (fields(policy_no="DS-POL-40925", vehicle_reg="MH12LL6767", incident_date="2026-10-26"), ["incident outside the policy period"]),
                 (fields(policy_no=None, amount_rs=None), ["no policy number", "no amount"]),
                 (fields(policy_no="DS-POL-99999"), ["unknown policy"]),
                 (fields(policy_no="DS-POL-99999", amount_rs=75000), ["unknown policy", "above the pilot limit"])]
        for answer, want in cases:
            got = c_post(c, fake, answer)
            if got.get("draft") != "refer" or got.get("reasons") != want:
                return r.failed("triage_endpoint", f"{_said(answer)} should be referred with these reasons, in the order of the task's table.",
                                {"draft": "refer", "reasons": want}, {k: got.get(k) for k in ("draft", "reasons")})
            told, read = json.loads(answer), got.get("fields")
            other = [k for k in told if isinstance(read, dict) and k in read and read[k] != told[k]]
            if other:
                return r.failed("triage_endpoint", f"{_said(answer)} has the right reasons, but {other[0]} in \"fields\" is not what the email says. The adjuster has to see what was "
                                "read from the email, above all when the policy says something else.", told[other[0]], read[other[0]])
        got = c_post(c, fake, "I cannot read this.")
        want = ["could not read the email: the answer did not match the claim fields"]
        if got.get("draft") != "refer" or got.get("reasons") != want:
            return r.failed("triage_endpoint", "When safe_extract cannot read the email, refer it with one reason: \"could not read the email: \" and then the problem that "
                            "safe_extract reported.", {"draft": "refer", "reasons": want}, {k: got.get(k) for k in ("draft", "reasons")})
        r.passed("triage_endpoint", "A working demo on real cases: it pays the clean claim and refers every doubtful one, saying why."
                 + (f" (Beside the six fields, your \"fields\" also has {', '.join(more)}. The task did not ask for that, and it does no harm.)" if more else ""))
    r.task("triage_endpoint", check)


def test_input_guard(fake):
    def check():
        from fastapi.testclient import TestClient
        from pydantic import ValidationError
        from app import TriageIn, app
        try:
            TriageIn(email="help")
            guarded = False
        except ValidationError:
            guarded = True
        except TypeError as e:
            if "Unable to apply constraint" in str(e):
                return r.failed("input_guard", "gt, ge, lt and le compare numbers, and email is a text. Its length has two limits of its own: min_length and max_length.")
            raise
        c = TestClient(app)
        for email, why in (("", "an empty email"), ("help", "a one-word email"), ("x" * 8001, "an 8,001-character paste")):
            fake.reset()
            res = post(c, fake, fields(), email)
            if res.status_code != 422:
                return r.failed("input_guard", f"{why} reached the endpoint (status {res.status_code}). Give TriageIn.email its two limits, 20 and 8000 characters. "
                                "In Field they are called min_length and max_length.", 422, res.status_code)
            if fake.chat_requests:
                return r.failed("input_guard", f"{why} was sent to the model. The limits must stop it before any model call.")
        if post(c, fake, fields(), "Scooter stolen today").status_code != 200:
            return r.failed("input_guard", "An email of exactly 20 characters is allowed: at least 20.", 200, 422)
        if post(c, fake, fields(), "x" * 8000).status_code != 200:
            return r.failed("input_guard", "An email of exactly 8000 characters is allowed (max_length=8000).", 200, post(c, fake, fields(), "x" * 8000).status_code)
        if not guarded:
            return r.failed("input_guard", "The service refuses \"help\", but TriageIn(email=\"help\") alone still accepts it. The two limits belong to the field email of TriageIn: then "
                            "FastAPI refuses before your function starts, and nobody has to remember the question.", "ValidationError", "accepted")
        r.passed("input_guard", "Junk and giant pastes are refused at the door, for free, before a single token is spent.")
    r.task("input_guard", check)
