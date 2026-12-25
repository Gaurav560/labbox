import r
from pydantic import BaseModel


class Clock:
    def __init__(self):
        self.t = 100.0
        self.slept = []

    def now(self):
        return self.t

    def sleep(self, s):
        if round(s, 3) != 0:  # a sleep of nothing is no sleep
            self.slept.append(round(s, 3))
        self.t += s


def test_pacer():
    def check():
        from reliable import Pacer
        c = Clock()
        p = Pacer(20, clock=c.now, sleep=c.sleep)
        p.wait()
        if c.slept:
            return r.failed("pacer", "The first call never waits.", [], c.slept)
        c.t += 1.0
        p.wait()
        if not c.slept and p.last is None:
            return r.failed("pacer", "The second call came 1 second after the first one, and wait did not sleep: self.last is still None after the first call. Remember the time in "
                            "self.last. A name without self. is gone when wait ends.", [2.0], c.slept)
        if not c.slept:
            return r.failed("pacer", "20 a minute is one call every 3 seconds. This call came 1 second after the last one, and wait did not sleep. "
                            "Wait with self.sleep(...) and take the time from self.clock(), not from the time module.", [2.0], c.slept)
        if c.slept != [2.0]:
            return r.failed("pacer", "20 a minute is one call every 3 seconds: 1 second after a call, wait only the other 2.", [2.0], c.slept)
        c.t += 5.0
        p.wait()
        if c.slept != [2.0]:
            return r.failed("pacer", "5 seconds after the last call, no wait is needed.", [2.0], c.slept)
        p.wait()
        if c.slept != [2.0, 3.0]:
            return r.failed("pacer", "Right after a call, wait the whole gap. Remember the time AFTER sleeping as last.", [2.0, 3.0], c.slept)
        c.t += 0.5
        p.wait()
        if c.slept != [2.0, 3.0, 2.5]:
            return r.failed("pacer", "Measure from the moment the previous call really started (after its sleep).", [2.0, 3.0, 2.5], c.slept)
        c.t += 3.0
        p.wait()
        if c.slept != [2.0, 3.0, 2.5]:
            return r.failed("pacer", "Exactly 3 seconds after the last call the gap is over: do not sleep.", [2.0, 3.0, 2.5], c.slept)
        c = Clock()
        p = Pacer(30, clock=c.now, sleep=c.sleep)
        p.wait()
        p.wait()
        if c.slept != [2.0]:
            return r.failed("pacer", "With Pacer(30) the gap is 2 seconds, and the second call comes directly after the first. Use self.gap, not the number 3.", [2.0], c.slept)
        r.passed("pacer", "However long the batch is, it now stays under the limit, and it never waits longer than it must.")
    r.task("pacer", check)


class Fields(BaseModel):
    """A pydantic object like the real ClaimFields, so every way to turn one into a dict works here too."""
    policy_no: str
    text_len: int


def test_cache():
    def check():
        from reliable import cache_key, cached_extract
        calls = []

        def ok(text):
            calls.append(text)
            return Fields(policy_no="DS-POL-40000", text_len=len(text)), None

        cache = {}
        got = cached_extract("email one", cache, ok)
        if not calls:
            return r.failed("cache", "A new email is read with the function that comes in as extract, and your code did not call it. (safe_extract is only the one that is used "
                            "when nobody passes another.)", "1 call of extract", "0 calls")
        if not r.same(got, ({"policy_no": "DS-POL-40000", "text_len": 9}, None, True)) or len(calls) != 1:
            why = ""
            if len(calls) != 1:
                why = f" Your code called it {len(calls)} times for one email, and every call costs money."
            elif not isinstance(got, (tuple, list)) or len(got) != 3:
                why = " These are three things: the fields, the problem (None here), and whether a call was made."
            elif isinstance(got[0], str):
                why = " Your fields are a text (JSON). model_dump() gives the dict, model_dump_json() the text."
            elif hasattr(got[0], "model_dump"):
                why = " Your fields are still the pydantic object. model_dump() turns it into a dict."
            return r.failed("cache", "A new email: call extract once and return (fields.model_dump(), None, True)." + why,
                            ({"policy_no": "DS-POL-40000", "text_len": 9}, None, True), got)
        if cache.get(cache_key("email one")) != {"policy_no": "DS-POL-40000", "text_len": 9}:
            stored = cache.get(cache_key("email one"))
            why = " In the cache of your code stands something else there." if stored is not None else " It stands there under another key." if cache else \
                " The dict that came in as cache is still empty. It is the one that has to change, not a new one. (An empty dict counts as false in an `if`.)"
            return r.failed("cache", "Store the fields as a dict under cache_key(text, version)." + why, {"policy_no": "DS-POL-40000", "text_len": 9}, stored)
        got = cached_extract("email one", cache, ok)
        if len(calls) != 1:
            return r.failed("cache", "The same email again must come from the cache, but extract was called once more. Look into the cache first.",
                            "1 call in total", f"{len(calls)} calls")
        if not r.same(got, ({"policy_no": "DS-POL-40000", "text_len": 9}, None, False)):
            return r.failed("cache", "The same email again: return the stored fields, no problem (None), and False, because no model call was made.",
                            ({"policy_no": "DS-POL-40000", "text_len": 9}, None, False), got)
        cached_extract("email one", cache, ok, version="another version")
        if len(calls) != 2:
            return r.failed("cache", "A new prompt version must not reuse old answers: the key includes the version.")

        def broken(text):
            calls.append(text)
            return None, "the model call failed: RateLimitError"

        got = cached_extract("email two", cache, broken)
        if not r.same(got, (None, "the model call failed: RateLimitError", True)):
            return r.failed("cache", "A failed read returns (None, problem, True).", (None, "the model call failed: RateLimitError", True), got)
        n = len(calls)
        cached_extract("email two", cache, broken)
        if len(calls) != n + 1:
            return r.failed("cache", "Never store a failure: the next run must try that email again.")
        r.passed("cache", "A rerun costs nothing for emails already read, and failures get another chance.")
    r.task("cache", check)
