import os

import r

URL, KEY = "http://gw/v1", "sk-lab-very-secret-123"
LIMIT = "PILOT_LIMIT_RS must be a positive whole number of rupees"


def attempt(env):
    """What settings_from_env does with this environment: (settings, None), (None, the message) or (None, another error)."""
    from settings import ConfigError, settings_from_env
    try:
        return settings_from_env(dict(env)), None
    except ConfigError as e:
        return None, str(e)
    except Exception as e:  # noqa: BLE001 - int("50k") and friends: said in the report
        return None, e


def shown(env):
    return "an empty environment" if not env else "{" + ", ".join(f"{k}: {'(the key)' if v == KEY else repr(v)}" for k, v in env.items()) + "}"


def test_settings_from_env():
    def check():
        from settings import Settings
        env = {"OPENAI_BASE_URL": URL, "OPENAI_API_KEY": KEY}
        s, message = attempt(env)
        if message:
            return r.failed("settings_from_env", "The two required variables are there and the others have defaults, so this must not raise an error.", "a Settings", str(message).replace(KEY, "(the key)"))
        if not isinstance(s, Settings):
            return r.failed("settings_from_env", "When there is no problem, return a Settings object.", "a Settings", type(s).__name__)
        if s.base_url != URL and s.base_url == os.environ.get("OPENAI_BASE_URL"):
            return r.failed("settings_from_env", "Your function reads the real environment (os.environ). Take the values from `env`, the dict that it gets: that is how a "
                            "check can try every case.", URL, s.base_url)
        if (s.base_url, s.api_key) != (URL, KEY):
            return r.failed("settings_from_env", "base_url comes from OPENAI_BASE_URL and api_key from OPENAI_API_KEY.", URL, s.base_url)
        if s.pilot_limit_rs != 50000 or not isinstance(s.pilot_limit_rs, int):
            return r.failed("settings_from_env", "Without PILOT_LIMIT_RS the limit is the number 50000.", 50000, repr(s.pilot_limit_rs))
        versions = ["v3", Settings.__dataclass_fields__["prompt_version"].default]  # a file from November 2026 says v1
        if s.prompt_version not in versions:
            return r.failed("settings_from_env", "Without PROMPT_VERSION the prompt version is the default.", versions[0], s.prompt_version)
        if s.db_path != "data/claimdesk.db":
            return r.failed("settings_from_env", "Without CLAIMDESK_DB the database is data/claimdesk.db.", "data/claimdesk.db", s.db_path)
        if KEY in repr(s):
            return r.failed("settings_from_env", "The key must never appear when settings are printed. The Settings class hides it with field(repr=False): keep that.")
        s, message = attempt({**env, "PILOT_LIMIT_RS": "30000", "PROMPT_VERSION": "v4", "CLAIMDESK_DB": "x.db"})
        if message:
            return r.failed("settings_from_env", "A limit of 30000 is right, so this must not raise an error.", "a Settings", str(message).replace(KEY, "(the key)"))
        if s.pilot_limit_rs == "30000":
            return r.failed("settings_from_env", "The environment holds only text. Make a number of the limit.", 30000, repr(s.pilot_limit_rs))
        got = (s.pilot_limit_rs, s.prompt_version, s.db_path)
        if got != (30000, "v4", "x.db"):
            return r.failed("settings_from_env", "When PILOT_LIMIT_RS, PROMPT_VERSION and CLAIMDESK_DB are given, use their values.", (30000, "v4", "x.db"), got)
        cases = [({}, "OPENAI_BASE_URL is not set; OPENAI_API_KEY is not set"),
                 ({"OPENAI_BASE_URL": URL, "OPENAI_API_KEY": ""}, "OPENAI_API_KEY is not set"),
                 ({"OPENAI_API_KEY": KEY, "PILOT_LIMIT_RS": "50k"}, "OPENAI_BASE_URL is not set; " + LIMIT),
                 ({**env, "PILOT_LIMIT_RS": "50k"}, LIMIT), ({**env, "PILOT_LIMIT_RS": "0"}, LIMIT),
                 ({**env, "PILOT_LIMIT_RS": "-5"}, LIMIT), ({**env, "PILOT_LIMIT_RS": "300.50"}, LIMIT)]
        for env, want in cases:
            s, message = attempt(env)
            if s is not None or message is None:
                return r.failed("settings_from_env", f"This environment has a problem, so raise ConfigError: {shown(env)}", want, "no error")
            if isinstance(message, Exception):
                return r.failed("settings_from_env", f"This environment should give a ConfigError, but your function stopped with {type(message).__name__}: {shown(env)}",
                                f"ConfigError: {want}", f"{type(message).__name__}: {message}".replace(KEY, "(the key)"))
            if KEY in message:
                return r.failed("settings_from_env", "The message shows the API key. Never put the value of a variable into a message.")
            if "50k" in message or "300.50" in message or "-5" in message:
                return r.failed("settings_from_env", "The message shows the value that was wrong. Never put the value of a variable into a message, one day it will be the "
                                "key. The two texts of the task are fixed, so use them exactly.", want, message)
            if message != want:
                mine, right = message.split("; "), want.split("; ")
                why = ("Every problem is there, but the order is another one: first the required variables, in the order of REQUIRED, then the limit."
                       if sorted(mine) == sorted(right) else "The two texts of the task are fixed, so use them exactly." if len(mine) == len(right)
                       else "One ConfigError names every problem, and between two of them stands '; '.")
                return r.failed("settings_from_env", f"{why} This was {shown(env)}", want, message)
        r.passed("settings_from_env", "One message with every problem, no secrets in it, and the same code on a laptop, in CI and in production.")
    r.task("settings_from_env", check)


CASES = [("T-1", "a scooter", "2026-11-02", "pay"), ("T-2", "a van", "2026-11-03", "refer"), ("T-3", "a bike", "2026-11-04", "pay")]


def test_smoke_test():
    def check():
        from smoke import SMOKE, smoke_test
        seen = []

        def good(email, received_on):
            seen.append((email, received_on))
            want = {c[1]: c[3] for c in SMOKE + CASES}.get(email)
            return {"draft": want, "reasons": [] if want == "pay" else ["above the pilot limit"]}

        got = smoke_test(good)
        if seen != [(c[1], c[2]) for c in SMOKE]:
            return r.failed("smoke_test", "Call run(email, received_on) once for every case, in order.", [(c[1][9:25] + "...", c[2]) for c in SMOKE],
                            [tuple(v if len(str(v)) < 12 else str(v)[9:25] + "..." for v in call) for call in seen])
        if not r.same(got, []):
            return r.failed("smoke_test", "Every draft is right here, so return an empty list. A claim that is paid has an empty list of reasons, and an empty list is a list.", [], got)
        seen.clear()
        if not r.same(smoke_test(good, CASES), []) or [e for e, _ in seen] != ["a scooter", "a van", "a bike"]:
            return r.failed("smoke_test", "Use the cases that are passed in. SMOKE is only the default.", ["a scooter", "a van", "a bike"], [e if len(str(e)) < 12 else str(e)[9:25] + "..." for e, _ in seen])

        def wrong(email, received_on):
            return {"draft": "refer", "reasons": ["above the pilot limit"]}

        want = ["T-1: expected pay, got refer", "T-3: expected pay, got refer"]
        got = smoke_test(wrong, CASES)
        if not r.same(got, want):
            return r.failed("smoke_test", "Here every claim is referred, and T-1 and T-3 should be paid.", want, got)

        def broken(email, received_on):
            if email == "a scooter":
                raise TimeoutError("slow")
            return {"draft": "pay"} if email == "a van" else {"draft": "pay", "reasons": "fine"}

        want = ["T-1: crashed (TimeoutError)", "T-2: no reasons list", "T-3: no reasons list"]
        try:
            got = smoke_test(broken, CASES)
        except TimeoutError:
            return r.failed("smoke_test", "When run raises an exception, the smoke test must not stop: note the crash and try the next case.", want, "the smoke test crashed too")
        if not r.same(got, want):
            lines = got if isinstance(got, (list, tuple)) else []
            for line, reason in zip(want, [
                "For T-1, run raises TimeoutError(\"slow\"). In the brackets stands the name of the exception, type(e).__name__, not its text.",
                'For T-2, the result has no "reasons" at all, and the wrong draft too. One text for each case: the first line of the table that fits, so no reasons list.',
                'For T-3, "reasons" is the text "fine". A text is not a list.',
            ]):
                own = [x for x in lines if str(x).startswith(line[:3])]
                if not own:
                    reason += f" Your list has no text about {line[:3]}. Every case that fails gets one, also after a crash."
                if own != [line]:
                    return r.failed("smoke_test", reason, want, got)
            return r.failed("smoke_test", "Three cases failed here, so the list has three texts, in the order of the cases.", want, got)
        import smoke
        old = "" if hasattr(smoke, "ask") else (" (Your smoke.py is from before 24 December 2026. It does not print the drafts, and with a wrong key it says "
                                                "\"expected pay, got refer\".)")
        r.passed("smoke_test", 'Anyone at Deccan Shield can now ask "is it working?" and get a yes or no within seconds.' + old)
    r.task("smoke_test", check)
