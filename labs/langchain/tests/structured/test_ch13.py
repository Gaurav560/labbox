import json

import r
from fake_openai import Reply

CASES = [("60 crates of kanda for two weeks", {"crop": "onion", "crates": 60, "days": 14}),
         ("25 crates of tomatoes for five days", {"crop": "tomato", "crates": 25, "days": 5})]


def booking(want: dict) -> str:
    return f"Booking(crop={want['crop']!r}, crates={want['crates']}, days={want['days']})"


def brackets(e: Exception) -> bool:
    """Booking() with brackets builds an empty booking, which Pydantic refuses."""
    return type(e).__name__ == "ValidationError" and "for Booking" in str(e) and "input_value={}" in str(e)


def test_extract_booking(fake):
    def check():
        from booking import Booking, extract_booking
        for message, want in CASES:
            fake.reset()
            fake.script = lambda b: Reply(json.dumps(want))
            try:
                got = extract_booking(message)
            except Exception as e:  # noqa: BLE001
                if brackets(e):
                    return r.failed("extract_booking", "Booking() with brackets tries to make a booking without its fields. Hand over the class itself, Booking.")
                raise
            if not fake.chat_requests:
                return r.failed("extract_booking", "the model was never asked." + (" extract_booking returned None." if got is None else ""), booking(want), got)
            body = fake.chat_requests[-1]
            if (body.get("response_format") or {}).get("type") != "json_schema":
                return r.failed("extract_booking", "the model did not get the Booking schema. Make a second runnable from the model with with_structured_output, and invoke that one.",
                                booking(want), repr(got)[:200])
            if message not in " ".join(fake.texts(body, "user")):
                return r.failed("extract_booking", "the member's message did not reach the model.", message, fake.texts(body, "user"))
            if got is None:
                return r.failed("extract_booking", "the model filled in a Booking, but extract_booking returned None. Is the return missing?", booking(want), None)
            if not isinstance(got, Booking):
                return r.failed("extract_booking", "return the Booking object itself, so that the co-op's code can read its fields.", booking(want), repr(got)[:200])
            if (got.crop, got.crates, got.days) != tuple(want.values()):
                return r.failed("extract_booking", "return the Booking that the model filled in.", booking(want), repr(got))
        r.passed("extract_booking", "Free text in, a checked Python object out: the co-op's code can now book it without reading English.")
    r.task("extract_booking", check)


def test_booking_agent(fake):
    def check():
        from booking import Booking, booking_agent
        try:
            agent = booking_agent()
        except Exception as e:  # noqa: BLE001
            if brackets(e):
                return r.failed("booking_agent", "Booking() with brackets tries to make a booking without its fields. Hand over the class itself, Booking.")
            raise
        if agent is None:
            return r.failed("booking_agent", "booking_agent() returned None. Build the agent with create_agent and return it.")
        for message, want in CASES:
            fake.reset()
            # both strategies are fine: a Booking tool, or the provider's own structured output
            fake.script = lambda b: (Reply(json.dumps(want)) if b.get("response_format") else
                                     Reply.tool("Booking", want) if "Booking" in fake.tool_names(b) and len(fake.chat_requests) == 1 else Reply("Your crates are booked."))
            result = agent.invoke({"messages": [{"role": "user", "content": message}]})
            body = fake.chat_requests[0]
            if "Booking" not in fake.tool_names(body) and not body.get("response_format"):
                return r.failed("booking_agent", "this agent ends with plain text. Tell create_agent which form the answer must have: that is its response_format.", booking(want), "text: Your crates are booked.")
            got = result.get("structured_response")
            if got is None:
                return r.failed("booking_agent", "the model filled in a Booking, but the run went on and ended with plain text. Booking is not one of the tools: it is the form of the "
                                "answer, so it belongs into response_format.", booking(want), "text: Your crates are booked.")
            if not isinstance(got, Booking) or (got.crop, got.crates, got.days) != tuple(want.values()):
                return r.failed("booking_agent", "the run must end with a Booking in result[\"structured_response\"].", booking(want), repr(got))
        r.passed("booking_agent", "An agent whose last step is a typed object, ready for the co-op's code.")
    r.task("booking_agent", check)
