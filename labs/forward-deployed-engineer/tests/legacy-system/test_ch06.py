import threading
import time

import httpx
import r

POLICY = "DS-POL-40000"


def serve(busy_every):
    import policy_service
    server = policy_service.make_server(port=8081, busy_every=busy_every)
    threading.Thread(target=server.serve_forever, daemon=True).start()
    return server


class Client:
    """Answers with a list of status codes in turn (the last one again and again), and counts the calls."""
    def __init__(self, codes, body):
        self.codes, self.body, self.calls = list(codes), body, 0

    def get(self, url, timeout=None):
        self.calls += 1
        if self.calls > 50:
            raise r.TooLong("asked the busy system 50 times and did not stop. After the last of the `attempts` tries, the error must come out")
        code = self.codes.pop(0) if len(self.codes) > 1 else self.codes[0]
        return httpx.Response(code, text=self.body if code == 200 else "<error>busy</error>", request=httpx.Request("GET", url))


def test_fetch_policy():
    def check():
        import legacy
        server = serve(busy_every=0)
        try:
            got = legacy.fetch_policy(POLICY)
        finally:
            server.shutdown()
            server.server_close()
        want = {"policy_no": "DS-POL-40000", "holder": "M. Joshi", "vehicle_reg": "MH12EB4010", "vehicle": "two-wheeler",
                "start_date": "2026-04-27", "end_date": "2027-04-26", "sum_insured": 90000, "deductible": 1000}
        if got != want:
            if isinstance(got, dict) and "number" in got and "policy_no" in got:
                return r.failed("fetch_policy", "The dict has our names, and the old ones number, start and end still stand beside them. Each child gives one entry, under our name.",
                                want, got)
            if isinstance(got, dict) and "number" in got:
                return r.failed("fetch_policy", "The old system calls it <number>, <start> and <end>; Claimdesk uses policy_no, start_date and "
                                "end_date. Use TAGS.get(child.tag, child.tag) as the key.", want, got)
            if isinstance(got, dict) and got.get("sum_insured") == "90000":
                return r.failed("fetch_policy", "XML text is always a string: turn the tags in NUMBERS (sum_insured, deductible) into int.",
                                want, got)
            if isinstance(got, dict) and None in got:
                return r.failed("fetch_policy", "A tag that is not in TAGS keeps its own name. In your dict, such tags became the key None.", want, got)
            if isinstance(got, dict) and any(hasattr(v, "tag") for v in got.values()):
                return r.failed("fetch_policy", "Your values are whole XML elements. Take the text inside each of them.", want, got)
            why = "Parse the XML with ET.fromstring and make one key per child element."
            if isinstance(got, dict) and set(got) < set(want):
                missing = [k for k in want if k not in got]
                why = f"{', '.join(missing)} {'is' if len(missing) == 1 else 'are'} missing. Every child of <policy> becomes an entry, also those whose name stays the same."
                if list(got) == ["policy_no"]:
                    why = "Only the first child is there. Is the return inside the loop? It belongs behind it."
                elif list(got) == ["deductible"]:
                    why = "Only the last child is left. Is the dict made anew for every child? It is made once, above the loop."
            return r.failed("fetch_policy", why, want, got)
        if type(got["sum_insured"]) is not int or type(got["deductible"]) is not int:
            return r.failed("fetch_policy", "The values of the keys in NUMBERS are whole numbers: int, and not float.", "sum_insured 90000, deductible 1000",
                            f"sum_insured {got['sum_insured']!r}, deductible {got['deductible']!r}")
        want = {"policy_no": "40000", "holder": "X", "sum_insured": 5, "deductible": 0}
        got = legacy.parse_policy("<policy><number>40000</number><holder>X</holder><sum_insured>5</sum_insured><deductible>0</deductible></policy>")
        if got != want:
            return r.failed("fetch_policy", "Only the keys in NUMBERS hold numbers, all other values stay text. In this small policy the policy number is "
                            "40000, and it must stay the text '40000'.", want, got)
        r.passed("fetch_policy", "The old system's names stay at the edge: everything after this function speaks Claimdesk's names.")
    r.task("fetch_policy", check)


def test_retry_busy():
    def check():
        import legacy
        xml = '<policy><number>DS-POL-1</number><holder>X</holder><sum_insured>5</sum_insured><deductible>1</deductible></policy>'
        waits = []
        real_sleep = time.sleep
        time.sleep = waits.append
        if hasattr(legacy, "sleep"):  # from time import sleep
            legacy.sleep = waits.append
        try:
            c = Client([503, 503, 200], xml)
            try:
                got = legacy.fetch_with_retry("DS-POL-1", attempts=3, wait=0.2, client=c)
            except httpx.HTTPStatusError:
                return r.failed("retry_busy", f"The old system was busy twice (503), and your function gave up after {c.calls} "
                                f"{'try' if c.calls == 1 else 'tries'}. Catch that error, wait, and try again: with attempts=3 there are up to three "
                                "tries." + (" If you do catch it: e.response.status_code is the number 503, not a text." if c.calls == 1 else ""), "3 calls and the policy", f"{c.calls} {'call' if c.calls == 1 else 'calls'}, then HTTPStatusError")
            except httpx.ConnectError:
                return r.failed("retry_busy", "fetch_with_retry was given a client, and it asked for the policy without it. Hand the client on to "
                                "fetch_policy.")
            if c.calls != 3 or not isinstance(got, dict) or got.get("policy_no") != "DS-POL-1":
                return r.failed("retry_busy", "Busy, busy, then the answer: fetch_with_retry should try three times and return the policy.",
                                "3 calls and the policy", f"{c.calls} calls, {got!r}")
            if len(waits) == 3:
                return r.failed("retry_busy", "Three tries have two waits between them. The first try comes at once, without a wait in front of it.", [0.2, 0.4], waits)
            if [round(w, 3) for w in waits] != [0.2, 0.4]:
                return r.failed("retry_busy", "With wait=0.2 the first wait is 0.2 seconds and the second is twice as long, 0.4. Use the wait "
                                "argument and time.sleep.", [0.2, 0.4], waits)
            waits.clear()
            c = Client([503, 503, 503, 200], xml)
            try:
                legacy.fetch_with_retry("DS-POL-1", attempts=4, wait=1, client=c)
            except httpx.HTTPStatusError:
                pass
            if c.calls != 4 or [round(w, 3) for w in waits] != [1, 2, 4]:
                return r.failed("retry_busy", "With attempts=4 and wait=1, and a system that is busy three times, there are four tries and waits of "
                                "1, 2 and 4 seconds. Use both arguments, not the numbers 3 and 0.2.", "4 tries, waits [1, 2, 4]",
                                f"{c.calls} tries, waits {waits}")
            waits.clear()
            c = Client([503, 503, 503], xml)
            try:
                legacy.fetch_with_retry("DS-POL-1", attempts=3, wait=0.2, client=c)
                return r.failed("retry_busy", "Busy three times: after the last try, raise the error so the caller knows it failed.",
                                "HTTPStatusError", "a return value")
            except httpx.HTTPStatusError:
                pass
            except Exception as e:  # noqa: BLE001
                return r.failed("retry_busy", "Busy three times: after the last try, the error of the old system itself comes out, the last httpx.HTTPStatusError, so that the "
                                f"caller can see the 503. Yours is another one, {type(e).__name__}. A plain raise inside the except passes the error on.", "HTTPStatusError", type(e).__name__)
            if c.calls != 3 or len(waits) != 2:
                return r.failed("retry_busy", "Three tries means two waits, and no wait after the last try.", "3 calls, 2 waits",
                                f"{c.calls} calls, {len(waits)} waits")
            c = Client([500, 200], xml)
            try:
                legacy.fetch_with_retry("DS-POL-1", attempts=3, wait=0.2, client=c)
                return r.failed("retry_busy", "A 500 is a real error, not \"busy\": raise it at once, retry only 503.", "HTTPStatusError", "retried")
            except httpx.HTTPStatusError:
                pass
            c = Client([404], xml)
            try:
                legacy.fetch_with_retry("DS-POL-404", attempts=3, wait=0.2, client=c)
            except LookupError:
                pass
            if c.calls != 1:
                return r.failed("retry_busy", "A policy that does not exist will not appear on a retry: LookupError should pass straight through.",
                                1, c.calls)
        finally:
            time.sleep = real_sleep
        r.passed("retry_busy", "Busy is temporary, so you wait a little longer each time; missing and broken are not, so you stop.")
    r.task("retry_busy", check, after=("fetch_policy", "parse_policy"))
