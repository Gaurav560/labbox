import json

import r
from fake_openai import Reply
from openai import OpenAI, OpenAIError
from pydantic import ValidationError

FIELDS = {"policy_no": "DS-POL-40000", "vehicle_reg": "MH12AB1234", "incident_date": "2026-10-03", "incident_type": "accident",
          "amount_rs": 12500, "photos_attached": True}


class NoAnswer:
    """A client whose every call ends in a TimeoutError."""
    def __getattr__(self, name):
        return self

    def __call__(self, *args, **kwargs):
        raise TimeoutError("no answer in time")


def test_extract_claim(fake):
    def check():
        import extract
        fake.script = lambda b: Reply(json.dumps(FIELDS))
        email = "My Activa MH12AB1234 was hit on 3 October 2026. Policy DS-POL-40000. Rs 12,500. Photos attached."
        try:
            got = extract.extract_claim(email)
        except AttributeError as e:
            if "'NoneType' object has no attribute 'chat'" not in str(e):
                raise
            raise r.Told("nobody passed a client here, so `openai` is None, and None cannot call a model. In that case make one with client().") from e
        if not fake.chat_requests:
            return r.failed("extract_claim", "extract_claim did not call the model.")
        req = fake.chat_requests[-1]
        rf = req.get("response_format") or {}
        if rf.get("type") != "json_schema" or not (rf.get("json_schema") or {}).get("strict"):
            return r.failed("extract_claim", "Send response_format=RESPONSE_FORMAT: a strict JSON schema, so the model must answer with exactly these fields.",
                            "json_schema, strict", rf)
        if fake.texts(req, "system") != [extract.SYSTEM] or email not in " ".join(fake.texts(req, "user")):
            return r.failed("extract_claim", "Send two messages: SYSTEM as the system message, and the email's text as the user message.",
                            ["system: SYSTEM", "user: the email"], [f"{m.get('role')}: {str(m.get('content'))[:40]}..." for m in req.get("messages", [])])
        if req.get("model") != "ai-chat" or req.get("temperature") != 0:
            return r.failed("extract_claim", "Ask for MODEL with temperature=0, as in chapter 8.", {"model": "ai-chat", "temperature": 0},
                            {"model": req.get("model"), "temperature": req.get("temperature")})
        if not isinstance(got, extract.ClaimFields) or got.amount_rs != 12500 or got.policy_no != "DS-POL-40000":
            return r.failed("extract_claim", "Return ClaimFields.model_validate_json(message.content): an object, not the JSON text.",
                            "ClaimFields(amount_rs=12500, ...)", repr(got)[:300])
        extract.extract_claim(email, OpenAI(base_url=fake.base_url, api_key="the-client-that-was-passed"))
        if not fake.headers[-1].get("authorization", "").endswith("the-client-that-was-passed"):
            return r.failed("extract_claim", "When somebody passes a client as `openai`, extract_claim must use that one. Only when nobody passes one, make it with "
                            "client().")
        no_field = json.dumps({k: v for k, v in FIELDS.items() if k != "amount_rs"})
        for said, what in [("Sorry, I cannot help with that.", "When the model answers \"Sorry, I cannot help with that.\""),
                           (no_field, "When amount_rs is missing in the model's answer")]:
            fake.script = lambda b, said=said: Reply(said)
            try:
                got = extract.extract_claim(email)
            except ValidationError:
                continue
            except ValueError as e:  # json.JSONDecodeError
                return r.failed("extract_claim", f"{what}, extract_claim raises {type(e).__name__}. The next task waits for pydantic's ValidationError. "
                                "ClaimFields.model_validate_json(text) reads the JSON and checks it in one step, and raises that one.", "ValidationError", type(e).__name__)
            return r.failed("extract_claim", f"{what}, extract_claim has to raise pydantic's ValidationError, so that the next task can deal with it. Yours gave "
                            "something back. Let ClaimFields.model_validate_json check the text, and do not catch its error here.", "ValidationError", repr(got)[:200])
        r.passed("extract_claim", "A free-form email in, six typed fields out, checked against the same model the schema came from.")
    r.task("extract_claim", check)


def test_safe_extract(fake):
    def check():
        import extract

        def read(*client):
            try:
                return extract.safe_extract("A claim email, long enough to read.", *client)
            except (ValidationError, OpenAIError, TimeoutError) as e:
                raise r.Told(f"safe_extract let this error out: {type(e).__name__}. In a batch, one bad email would stop all the others like this. Catch the "
                             "error inside safe_extract, and give back None and the reason.") from e
        fake.script = lambda b: Reply(json.dumps(FIELDS))
        fields, problem = read()
        if problem is not None or fields is None:
            return r.failed("safe_extract", "When the model answers well, return (fields, None).", "(fields, None)", (fields, problem))
        fake.script = lambda b: Reply("Sorry, I cannot help with that.")
        fields, problem = read()
        if str(problem).endswith(": JSONDecodeError"):
            return r.failed("safe_extract", "extract_claim reads the JSON with json.loads, which raises an error of its own. ClaimFields.model_validate_json "
                            "reads and checks in one step, and raises ValidationError.", (None, "the answer did not match the claim fields"), (fields, problem))
        if str(problem).endswith(": ValidationError"):
            return r.failed("safe_extract", "The ValidationError landed in the wrong place: Python takes the first except that fits, and Exception fits everything. "
                            "Put the except for ValidationError first.", (None, "the answer did not match the claim fields"), (fields, problem))
        if fields is not None or problem != "the answer did not match the claim fields":
            return r.failed("safe_extract", "An answer that is not the claim JSON raises ValidationError: catch it and return None with this reason, word for word.",
                            (None, "the answer did not match the claim fields"), (fields, problem))
        fake.script = lambda b: Reply(json.dumps({k: v for k, v in FIELDS.items() if k != "amount_rs"}))
        fields, problem = read()
        if fields is not None or problem != "the answer did not match the claim fields":
            return r.failed("safe_extract", "A JSON answer with a field missing must not pass: the same ValidationError, the same reason.",
                            (None, "the answer did not match the claim fields"), (fields, problem))
        broken = OpenAI(base_url="http://127.0.0.1:9/v1", api_key="x", max_retries=0, timeout=2)
        before = len(fake.chat_requests)
        fields, problem = read(broken)
        if len(fake.chat_requests) > before:
            return r.failed("safe_extract", "safe_extract was given a client, and the call went to another one. Hand the client on: extract_claim(email_text, openai).")
        if fields is not None or problem != "the model call failed: APIConnectionError":
            return r.failed("safe_extract", "When the gateway cannot be reached, return None and \"the model call failed: \" with the name of the error's class "
                            "(not its text) instead of raising.", (None, "the model call failed: APIConnectionError"), (fields, problem))
        fields, problem = read(NoAnswer())
        if fields is not None or problem != "the model call failed: TimeoutError":
            return r.failed("safe_extract", "This time the call fails with another error, a TimeoutError. The reason has to hold the name of the error that really "
                            "came.", (None, "the model call failed: TimeoutError"), (fields, problem))
        r.passed("safe_extract", "One unreadable email can no longer stop a batch of five hundred: it is set aside with its reason.")
    r.task("safe_extract", check, after=("extract_claim", "extract_claim"))
