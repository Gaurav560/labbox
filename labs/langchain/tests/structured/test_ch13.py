import json

import r
from fake_openai import Reply

CASES = [("60 crates of kanda for two weeks", {"crop": "onion", "crates": 60, "days": 14}),
         ("25 crates of tomatoes for five days", {"crop": "tomato", "crates": 25, "days": 5})]


def booking(want: dict) -> str:
    return f"Booking(crop={want['crop']!r}, crates={want['crates']}, days={want['days']})"


def filled(body: dict, want: dict) -> Reply:
    """The model fills in the form the way it was asked to: as a call of the tool Booking, or as JSON."""
    tools = [t["function"]["name"] for t in body.get("tools", [])]
    return Reply.tool("Booking", want) if "Booking" in tools and not body.get("response_format") else Reply(json.dumps(want))


def form_reached(body: dict) -> bool:
    """The model was told the form: as a schema, as a tool, or in words in the prompt, the way of the older output parsers."""
    words = json.dumps(body["messages"]).lower()
    return ((body.get("response_format") or {}).get("type") == "json_schema" or "Booking" in [t["function"]["name"] for t in body.get("tools", [])]
            or all(word in words for word in ("json", "crop", "crates", "days", "integer")))


def brackets(e: Exception) -> bool:
    """Booking() with brackets builds an empty booking, which Pydantic refuses."""
    return type(e).__name__ == "ValidationError" and "for Booking" in str(e) and "input_value={}" in str(e)


def test_extract_booking(fake):
    def check():
        from booking import Booking, extract_booking
        for message, want in CASES:
            fake.reset()
            fake.script = lambda b: filled(b, want)
            try:
                got = extract_booking(message)
            except Exception as e:  # noqa: BLE001
                if brackets(e):
                    return r.failed("extract_booking", "Booking() with brackets tries to make a booking without its fields. Hand over the class itself, Booking.")
                raise
            if not fake.chat_requests:
                more = " extract_booking returned None." if got is None else " You give back the reader itself. Ask it first: its invoke takes the message." if hasattr(got, "invoke") else ""
                return r.failed("extract_booking", "the model was never asked." + more, booking(want), repr(got)[:80])
            body = fake.chat_requests[-1]
            if len(fake.chat_requests) > 1:
                return r.failed("extract_booking", f"one message asked the model {len(fake.chat_requests)} times, and each time is paid for. Keep the Booking in a variable, print it if you like, and return it.", 1, len(fake.chat_requests))
            if not form_reached(body):
                return r.failed("extract_booking", "the model did not get the Booking schema. Make a second runnable from the model with with_structured_output, and invoke that one.",
                                booking(want), repr(got)[:200])
            if message not in " ".join(fake.texts(body, "user")):
                return r.failed("extract_booking", "the member's message did not reach the model.", message, fake.texts(body, "user"))
            if got is None:
                return r.failed("extract_booking", "the model filled in a Booking, but extract_booking returned None. Is the return missing?", booking(want), None)
            if not isinstance(got, Booking):
                why = " It stands in this dictionary, under the name parsed." if isinstance(got, dict) and "parsed" in got else ""
                return r.failed("extract_booking", "return the Booking object itself, so that the co-op's code can read its fields." + why, booking(want), repr(got)[:200])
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
        if other := r.no_agent(agent):
            return r.failed("booking_agent", f"booking_agent() gives back {other}. The form of the answer belongs into its response_format.", "an agent", type(agent).__name__)
        for message, want in CASES:
            fake.reset()
            # both strategies are fine: a Booking tool, or the provider's own structured output
            fake.script = lambda b: (Reply(json.dumps(want)) if b.get("response_format") else
                                     Reply.tool("Booking", want) if "Booking" in fake.tool_names(b) and len(fake.chat_requests) == 1 else Reply("Your crates are booked."))
            result = agent.invoke({"messages": [{"role": "user", "content": message}]})
            body = fake.chat_requests[0]
            if "Booking" not in fake.tool_names(body) and not body.get("response_format"):
                return r.failed("booking_agent", "this agent ends with plain text. Tell create_agent which form the answer must have: that is its response_format.", booking(want), "text: Your crates are booked.")
            if body.get("model") != "ai-chat":
                return r.failed("booking_agent", "the agent asks for a model that the lab does not have. The name is openai:ai-chat.", "ai-chat", body.get("model"))
            got = result.get("structured_response")
            if got is None:
                return r.failed("booking_agent", "the model filled in a Booking, but the run went on and ended with plain text. Booking is not one of the tools: it is the form of the "
                                "answer, so it belongs into response_format.", booking(want), "text: Your crates are booked.")
            if not isinstance(got, Booking) or (got.crop, got.crates, got.days) != tuple(want.values()):
                why = " Yours is a dictionary. Give response_format the class itself, not its schema." if isinstance(got, dict) else ""
                return r.failed("booking_agent", "the run must end with a Booking in result[\"structured_response\"]." + why, booking(want), repr(got))
        r.passed("booking_agent", "An agent whose last step is a typed object, ready for the co-op's code.")
    r.task("booking_agent", check)
